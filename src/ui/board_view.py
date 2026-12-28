"""Chessboard, move feedback and player strips shared by setup, live play and replay."""

import time
from math import ceil

import pygame as pg

from src.domain.board.position import Position
from src.domain.pieces.chess_piece import Color, PieceType

from . import theme as t
from .graphics import Canvas, font, marker
from .match import MATERIAL, Match

WHITE, BLACK = Color.WHITE, Color.BLACK


class BoardRenderer:
    def __init__(self, canvas: Canvas) -> None:
        self.canvas = canvas
        self.previous: tuple[str, int] | None = None
        self.until = 0.0
        self.skip_slide = False

    def draw(self, match: Match, *, interactive: bool = False, dragging: bool = False,
             live: bool = False) -> None:
        c = self.canvas
        layout, p = c.layout, c.px
        n = layout.cell_size
        last = match.game.history[-1] if match.moves else None
        key = (match.game_id, len(match.moves))
        now = time.monotonic()
        if self.previous != key:
            slide = live and self.previous == (match.game_id, len(match.moves) - 1)
            self.until = now + 0.125 if slide and not self.skip_slide else 0
            self.skip_slide = False
            self.previous = key
        hover = layout.square_at(c.hover, match.flipped) if interactive else None
        moving: dict[Position, Position] = {}
        if last and self.until > now and not dragging and not match.selected:
            moving[last.to_pos] = last.from_pos
            if last.is_castling:
                row, col = last.to_pos.row, last.to_pos.col
                moving[Position(row, 3 if col == 2 else 5)] = Position(row, 0 if col == 2 else 7)
        for row, pieces in enumerate(match.game.board.board):
            for col, piece in enumerate(pieces):
                pos = Position(row, col)
                rect = layout.cell(pos, match.flipped)
                dark = (row + col) % 2
                fill = t.DARK if dark else t.LIGHT
                if last and pos in (last.from_pos, last.to_pos):
                    fill = t.LAST[dark]
                if pos == match.selected:
                    fill = t.SELECTED[dark]
                if pos == match.checked:
                    fill = t.ERROR
                pg.draw.rect(c.surface, fill, rect)
                if pos == hover and (pos in match.targets or (
                    piece and piece.color == match.game.current_turn and not match.status.is_game_over
                )):
                    pg.draw.rect(c.surface, t.WHITE_TILE, rect, p(2))
                if piece and pos not in moving and not (dragging and pos == match.selected):
                    c.piece(piece.color, piece.piece_type, n, *rect.center)
                if pos in match.targets:
                    capture = piece is not None
                    if pos == match.game.en_passant_target and match.selected:
                        attacker = match.game.board.get_piece(match.selected)
                        capture = bool(attacker and attacker.piece_type == PieceType.PAWN)
                    c.surface.blit(marker(capture, n), rect)
                ink = t.LIGHT if dark else t.DARK
                if rect.left == layout.board.left:
                    c.text(str(8 - row), rect.left + p(4), rect.top + p(9), t.COORD, ink, True)
                if rect.bottom == layout.board.bottom:
                    c.text(str(pos)[0], rect.right - p(4), rect.bottom - p(9), t.COORD, ink, True,
                           "midright")
        for dest, origin in moving.items():
            piece = match.game.board.get_piece(dest)
            if piece:
                start = pg.Vector2(layout.cell(origin, match.flipped).center)
                end = layout.cell(dest, match.flipped).center
                center = start.lerp(end, 1 - ((self.until - now) / 0.125) ** 2)
                c.piece(piece.color, piece.piece_type, n, round(center.x), round(center.y))

    def player(self, match: Match, color: Color, bar: pg.Rect, name: str,
               rating: int | None, *, active: bool = False, seconds: float | None = None,
               delta: int | None = None) -> None:
        c = self.canvas
        p = c.px
        avatar = pg.Rect(bar.x, bar.y, bar.h, bar.h)
        c.box(avatar, t.WHITE_TILE if color == BLACK else t.BLACK_TILE, t.BUTTON)
        c.piece(color, PieceType.KNIGHT, bar.h - p(2), *avatar.center)
        right = bar.right
        if seconds is not None:
            timer = pg.Rect(right - p(112), bar.y, p(112), bar.h)
            self._clock(timer, seconds, active)
            right = timer.left - p(12)
        if active:
            pg.draw.circle(c.surface, t.GREEN, (right - p(6), bar.centery), p(5))
            right -= p(22)
        x = avatar.right + p(12)
        captured = match.captures[color]
        lead = match.advantage(color)
        y = bar.top + p(10) if captured or lead else bar.centery
        rating_text = f"({rating})" if rating is not None else "Unrated"
        suffix = f" {delta:+}" if delta is not None else ""
        reserved = font(p(t.META)).size(rating_text + suffix)[0] + p(14)
        title = c.text(name, x, y, t.PLAYER, bold=True, limit=right - x - reserved)
        elo = c.text(rating_text, title.right + p(7), y, t.META, t.SECONDARY)
        if delta is not None:
            c.text(suffix, elo.right, y, t.META, t.GREEN_HOVER if delta >= 0 else t.WARNING)
        enemy = BLACK if color == WHITE else WHITE
        step = min(p(14), (right - x - p(48)) // max(1, len(captured)))
        for kind in sorted(captured, key=MATERIAL.__getitem__):
            c.piece(enemy, kind, p(24), x + p(10), bar.bottom - p(10), outline=enemy == BLACK)
            x += step
        if lead:
            c.text(f"+{lead}", x + (p(8) if captured else 0), bar.bottom - p(10), t.META, t.SECONDARY)

    def _clock(self, rect: pg.Rect, seconds: float, active: bool) -> None:
        c = self.canvas
        c.box(rect, t.ERROR if seconds < 10 else t.WHITE_TILE if active else t.BLACK_TILE, t.BUTTON)
        minutes, rest = divmod(ceil(seconds), 60)
        value = f"{minutes}:{rest:02}" if seconds >= 10 else f"{ceil(seconds * 10) / 10:.1f}"
        ink = t.BLACK_TILE if active and seconds >= 10 else t.TEXT
        # Place all digits on a fixed advance even when the font uses proportional figures.
        face = font(c.px(t.CLOCK), True)
        width = face.size("0")[0]
        widths = [width if char.isdigit() else face.size(char)[0] for char in value]
        left = rect.centerx - sum(widths) // 2
        for char, advance in zip(value, widths, strict=True):
            c.text(char, left + advance // 2, rect.centery, t.CLOCK, ink, True, "center")
            left += advance
