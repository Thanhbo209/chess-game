"""Local chess board, player strips, move history and dialogs."""

import pygame as pg

from src.domain.ai.difficulty import DIFFICULTY_PRESETS
from src.domain.board.position import Position
from src.domain.pieces.chess_piece import Color, PieceType

from .graphics import (
    BG,
    CARD,
    DARK,
    GREEN,
    LIGHT,
    MUTED,
    TEXT,
    Canvas,
    icon,
    marker,
)
from .layout import (
    ACCEPT,
    BOARD,
    BOTTOM_PLAYER,
    BUTTONS,
    CANCEL,
    CELL,
    CHOICES,
    DIALOG,
    HISTORY,
    ROW_HEIGHT,
    ROWS,
    SIDEBAR,
    SIZE,
    TOP_PLAYER,
    cell,
    enabled,
    max_scroll,
    square_at,
)
from .match import DRAW_NAMES, MATERIAL, Match
from .setup import GameSetup, draw_setup

WHITE, BLACK = Color.WHITE, Color.BLACK


class View(Canvas):
    def __init__(self) -> None:
        super().__init__()
        self.scroll = 0
        self.preview = Match()
        self.corners = pg.Surface(BOARD.size, pg.SRCALPHA)
        self.corners.fill(BG)
        pg.draw.rect(self.corners, (0, 0, 0, 0), self.corners.get_rect(), border_radius=6)
        self.capture_images = {
            (color, kind): self.capture_image(color, kind)
            for color in Color for kind in PieceType if kind != PieceType.KING
        }

    def capture_image(self, color: Color, kind: PieceType) -> pg.Surface:
        """Outline dark pieces so their shapes stay visible on the charcoal background."""
        if color == WHITE:
            return self.sprite(color, kind, 26)
        sprite = self.sprite(color, kind, 78)
        outline = pg.mask.from_surface(sprite).to_surface(
            setcolor="#c4c1b9", unsetcolor=(0, 0, 0, 0)
        )
        image = pg.Surface((sprite.width + 6, sprite.height + 6), pg.SRCALPHA)
        for pos in ((0, 3), (6, 3), (3, 0), (3, 6), (1, 1), (5, 5), (1, 5), (5, 1)):
            image.blit(outline, pos)
        image.blit(sprite, (3, 3))
        return pg.transform.smoothscale(image, (image.width // 3, image.height // 3))

    def selection(self, setup: GameSetup) -> pg.Surface:
        self.surface.fill(BG)
        self.preview.flipped = setup.side == BLACK
        self.board(self.preview, False, interactive=False)
        top, bottom = self.preview.player_order
        preset = DIFFICULTY_PRESETS[setup.level]
        opponent = f"{preset.name}  ({preset.rating})" if setup.vs_bot else "Player 2"
        player = "You" if setup.vs_bot else "Player 1"
        for bar, color, name in ((TOP_PLAYER, top, opponent), (BOTTOM_PLAYER, bottom, player)):
            self.avatar(bar, color, False)
            self.text(name, bar.left + 62, bar.centery, 19, TEXT, True)
            side = color.value.title() if setup.side else "Random"
            self.text(side, bar.right - 2, bar.centery, 16, MUTED, anchor="midright")
        draw_setup(self, setup)
        return self.surface

    def draw(self, match: Match, dragging: bool = False) -> pg.Surface:
        self.surface.fill(BG)
        self.board(match, dragging, interactive=not match.bot_turn)
        top, bottom = match.player_order
        self.player(match, top, TOP_PLAYER)
        self.player(match, bottom, BOTTOM_PLAYER)
        self.sidebar(match)
        if dragging and match.selected:
            piece = match.game.board.get_piece(match.selected)
            if piece:
                self.piece(piece.color, piece.piece_type, CELL, *self.hover)
        if match.promotion or match.confirm:
            self.dialog(match)
        return self.surface

    def board(self, match: Match, dragging: bool, *, interactive: bool) -> None:
        self.box(BOARD.move(0, 3), "#22211f", 6)
        last = match.game.history[-1] if match.moves else None
        hover = square_at(self.hover, match.flipped) if interactive else None
        for row, pieces in enumerate(match.game.board.board):
            for col, piece in enumerate(pieces):
                pos = Position(row, col)
                rect = cell(pos, match.flipped)
                dark = (row + col) % 2
                fill = DARK if dark else LIGHT
                if last and pos in (last.from_pos, last.to_pos):
                    fill = "#baca44" if dark else "#f6f681"
                if pos == match.selected:
                    fill = "#b4ca3d" if dark else "#f3f457"
                if pos == match.checked:
                    fill = "#df7965"
                pg.draw.rect(self.surface, fill, rect)
                if pos == hover and (pos in match.targets or (
                    piece and piece.color == match.game.current_turn and not match.status.is_game_over
                )):
                    pg.draw.rect(self.surface, "#fffbcc", rect, 3)
                if piece and not (dragging and pos == match.selected):
                    self.piece(piece.color, piece.piece_type, CELL - 2, *rect.center)
                if pos in match.targets:
                    capture = piece is not None
                    if pos == match.game.en_passant_target and match.selected:
                        moving = match.game.board.get_piece(match.selected)
                        capture = bool(moving and moving.piece_type == PieceType.PAWN)
                    self.surface.blit(marker(capture), rect)
                ink = LIGHT if dark else "#627d44"
                if rect.left == BOARD.left:
                    self.text(str(8 - row), rect.left + 5, rect.top + 10, 13, ink, True)
                if rect.bottom == BOARD.bottom:
                    self.text(str(pos)[0], rect.right - 5, rect.bottom - 11, 13, ink,
                              True, anchor="midright")
        # Mask the four outside corners without adding seams between squares.
        self.surface.blit(self.corners, BOARD)

    def avatar(self, bar: pg.Rect, color: Color, active: bool) -> None:
        avatar = pg.Rect(bar.x, bar.y, bar.h, bar.h)
        if active:
            self.box(avatar.inflate(6, 6), GREEN, 8)
            self.box(avatar.inflate(2, 2), BG, 7)
        self.box(avatar, "#96b470" if color == WHITE else "#e5b267", 6)
        self.piece(color, PieceType.KNIGHT, 48, *avatar.center)

    def player(self, match: Match, color: Color, bar: pg.Rect) -> None:
        active = not match.status.is_game_over and color == match.game.current_turn
        self.avatar(bar, color, active)
        x = bar.left + 62
        taken = match.captures[color]
        lead = match.advantage(color)
        name_y = bar.y + 10 if taken or lead else bar.centery - 1
        self.text(match.player_name(color), x, name_y, 19, TEXT, True)
        enemy = BLACK if color == WHITE else WHITE
        previous = None
        for kind in sorted(taken, key=MATERIAL.__getitem__):
            if previous and kind != previous:
                x += 8
            image = self.capture_images[enemy, kind]
            self.surface.blit(image, image.get_rect(midleft=(x, bar.bottom - 10)))
            previous = kind
            x += 13
        if lead:
            self.text(f"+{lead}", x + (12 if taken else 0), bar.bottom - 11, 15, MUTED, True)

        if active:
            badge = pg.Rect(bar.right - 167, bar.y + 4, 167, 40)
            fill, ink = ("#f5f4f0", "#302e2b") if color == WHITE else ("#1c1b19", TEXT)
            self.box(badge, fill, 6)
            dot = "#da5543" if match.checked else "#83b347"
            pg.draw.circle(self.surface, dot, (badge.left + 17, badge.centery), 5)
            size = 14 if match.bot_failed else 16
            self.text(match.headline, badge.centerx + 8, badge.centery - 1, size, ink, True, "center")
        elif match.status.is_game_over:
            winner = match.game.winner
            score = "½" if winner is None else "1" if color == winner else "0"
            self.text(score, bar.right - 10, bar.centery, 24, TEXT, True, "midright")

    def sidebar(self, match: Match) -> None:
        self.box(SIDEBAR, CARD, 12)
        x, y = SIDEBAR.left, SIDEBAR.top
        self.piece(BLACK, PieceType.PAWN, 39, x + 30, y + 31)
        self.piece(WHITE, PieceType.PAWN, 40, x + 43, y + 36)
        self.text("vs Bot" if match.preset else "Local Play", x + 67, y + 32, 22, TEXT, True)
        self.surface.blit(icon("infinity", MUTED, 22), (SIDEBAR.right - 108, y + 23))
        self.text("Untimed", SIDEBAR.right - 19, y + 33, 15, MUTED, True, "midright")
        self.history(match)
        for name, label in (("undo", "Undo"), ("draw", "Claim" if match.claims else "Draw"),
                            ("flip", "Flip"), ("new", "New Game")):
            self.button(BUTTONS[name], label, name, name == "new", enabled(name, match))

    def history(self, match: Match) -> None:
        x, y = HISTORY.topleft
        pg.draw.rect(self.surface, "#201f1d", HISTORY)
        self.surface.blit(icon("history", GREEN, 19), (x + 20, y + 16))
        self.text("Moves", x + 50, y + 24, 17, TEXT, True)
        if not match.status.is_game_over:
            self.text(match.detail, HISTORY.right - 20, y + 24, 14, MUTED, anchor="midright")

        if not match.moves:
            cx, cy = HISTORY.center
            pg.draw.circle(self.surface, "#383933", (cx, cy - 16), 62)
            self.piece(BLACK, PieceType.ROOK, 65, cx - 38, cy - 11)
            self.piece(BLACK, PieceType.BISHOP, 69, cx + 37, cy - 15)
            self.piece(WHITE, PieceType.KNIGHT, 86, cx, cy - 15)
            title = "Bot to move" if match.bot_turn else "White plays first"
            self.text(title, cx, cy + 51, 19, TEXT, True, "center")
            tip = "Choose a highlighted square" if match.targets else "Click or drag a piece to begin"
            if match.bot_turn:
                tip = "Press R to try again" if match.bot_failed else "Waiting for the opening move"
            self.text(tip, cx, cy + 81, 15, MUTED, anchor="center")
            return

        count = (len(match.moves) + 1) // 2
        maximum = max_scroll(len(match.moves))
        self.scroll = min(self.scroll, maximum)
        start = maximum - self.scroll
        for row in range(start, min(start + ROWS, count)):
            line = pg.Rect(x, y + 51 + (row - start) * ROW_HEIGHT, HISTORY.w, ROW_HEIGHT)
            if row % 2 == 0:
                pg.draw.rect(self.surface, "#2b2a27", line)
            self.text(f"{row + 1}.", x + 49, line.centery, 15, MUTED, anchor="midright")
            for side in (0, 1):
                index = 2 * row + side
                if index >= len(match.moves):
                    continue
                column = x + 70 + side * 124
                latest = index == len(match.moves) - 1
                if latest:
                    self.box(pg.Rect(column - 9, line.y + 4, 112, ROW_HEIGHT - 8), "#455536", 5)
                self.text(match.moves[index], column, line.centery, 17, TEXT, latest)
        if maximum:
            track = ROW_HEIGHT * ROWS
            height = max(14, track * ROWS // count)
            offset = (track - height) * start // maximum
            self.box(pg.Rect(HISTORY.right - 7, y + 51 + offset, 4, height), "#76736d", 2)
        if match.status.is_game_over:
            self.text(match.headline, x + 18, HISTORY.bottom - 32, 19, GREEN, True)
            self.text(match.detail, HISTORY.right - 18, HISTORY.bottom - 32, 14, TEXT, anchor="midright")

    def dialog(self, match: Match) -> None:
        veil = pg.Surface(SIZE, pg.SRCALPHA)
        veil.fill((0, 0, 0, 160))
        self.surface.blit(veil, (0, 0))
        self.box(DIALOG, CARD, 14, "#575550")
        cx, y = DIALOG.centerx, DIALOG.top
        if match.promotion:
            self.text("Promote pawn", cx, y + 42, 25, TEXT, True, "center")
            for kind, rect in CHOICES.items():
                self.box(rect, GREEN if rect.collidepoint(self.hover) else LIGHT, 8)
                self.piece(match.game.current_turn, kind, 62, rect.centerx, rect.y + 35)
                self.text(kind.value.title(), rect.centerx, rect.y + 78, 14, BG, True, "center")
            return
        if match.claims:
            reason = min(match.claims, key=lambda item: item.value)
            title, note, action = "Claim a draw?", DRAW_NAMES[reason], "Claim draw"
        else:
            title, note, action = "Agree to a draw?", "Both players must agree to end the game.", "Agree"
        self.text(title, cx, y + 46, 25, TEXT, True, "center")
        self.text(note, cx, y + 89, 16, MUTED, anchor="center")
        self.button(CANCEL, "Cancel")
        self.button(ACCEPT, action, primary=True)
