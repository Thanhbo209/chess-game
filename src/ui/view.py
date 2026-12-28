"""Compose setup, active game and replay from the same board and move list."""

import pygame as pg

from src.domain.ai.difficulty import DIFFICULTY_PRESETS, DifficultyLevel
from src.domain.pieces.chess_piece import Color
from src.storage.archive import Stats

from . import theme as t
from .board_view import BoardRenderer
from .graphics import Canvas
from .layout import enabled
from .library import Replay
from .match import DRAW_NAMES, Match
from .setup import GameSetup, draw_setup


class View(Canvas):
    def __init__(self, surface: pg.Surface) -> None:
        super().__init__(surface)
        self.scroll = 0
        self.preview = Match()
        self.board = BoardRenderer(self)

    def chrome(self, title: str, *, back: bool = False, setup: bool = False) -> None:
        layout = self.layout
        self.surface.fill(t.BG)
        self.box(layout.panel, t.CARD, t.PANEL)
        x = layout.header.x
        if back:
            self.button(layout.back, "", "close")
            x = layout.back.right + self.px(8)
        self.text(title, x, layout.header.centery, t.HEADING, bold=True)
        self.button(layout.library, "Library & stats", "history", size=t.META)
        if setup:
            self.button(layout.paste_setup, "Paste FEN / PGN", "import")
        else:
            self.button(layout.copy_fen, "Copy FEN", "copy", size=t.META)
            self.button(layout.copy_pgn, "Copy PGN", "copy", size=t.META)
        self.button(layout.fullscreen, "", "fullscreen")

    def selection(self, setup: GameSetup, stats: Stats) -> None:
        self.chrome("New game", back=setup.resumable, setup=True)
        self.preview.flipped = setup.side == Color.BLACK
        self.board.draw(self.preview)
        preset = DIFFICULTY_PRESETS[setup.level]
        top, bottom = self.preview.player_order
        self.board.player(self.preview, top, self.layout.top_player,
                          preset.name if setup.vs_bot else "Player 2", preset.rating if setup.vs_bot else None)
        self.board.player(self.preview, bottom, self.layout.bottom_player,
                          "You" if setup.vs_bot else "Player 1", stats.rating if setup.vs_bot else None)
        draw_setup(self, setup)

    def draw(self, match: Match, stats: Stats, dragging: bool = False,
             review: Replay | None = None) -> None:
        layout = self.layout
        mode = "vs Computer" if match.preset else "Local game"
        self.chrome("Game over" if match.status.is_game_over else mode)
        frame = review.frame if review else match
        frame.flipped = match.flipped
        self.board.draw(frame, live=not review, dragging=dragging,
                        interactive=not (match.bot_turn or review or match.status.is_game_over))
        for color, bar in zip(match.player_order, (layout.top_player, layout.bottom_player), strict=True):
            user = match.bottom == color
            name = "Player 1" if user else "Player 2"
            rating = None
            if match.preset:
                name = "You" if user else match.preset.name
                rating = stats.rating if user else match.preset.rating
            self.board.player(frame, color, bar, name, rating,
                              active=not match.status.is_game_over and color == match.game.current_turn,
                              seconds=match.clock.remaining[color] if match.clock.base else None,
                              delta=match.delta if user else None)
        ply = review.ply if review else len(match.moves)
        headline, detail = match.headline, match.detail
        if review:
            headline, detail = "Reviewing moves", f"{ply} of {len(match.moves)}"
        control = ("Rated  ·  " if match.rated else "") + match.clock.control
        if match.bot_failed:
            headline, detail = "Bot unavailable", "Press R to retry"
        self.history(match, ply, headline, detail, control)
        self.navigation(layout.navigation, ply, len(match.moves))
        for key, text in (("undo", "Undo"), ("draw", "Claim" if match.claims else "Draw"), ("flip", "Flip")):
            self.button(layout.buttons[key], text, key, active=enabled(key, match) and (not review or key == "flip"))
        if match.status.is_game_over:
            self.button(layout.again, "Play again", "restart")
            self.button(layout.review, "Replay", "play")
        else:
            self.button(layout.restart, "Restart", "restart", active=not review)
            self.button(layout.castle, "O-O-O", active=bool(match.long_castle) and not review)
            self.button(layout.resign, "Resign", "flag", active=not review)
        self.button(layout.start, "Return to game" if review else "New game",
                    "Last" if review else "new", primary=True)
        if dragging and match.selected:
            piece = match.game.board.get_piece(match.selected)
            if piece:
                self.piece(piece.color, piece.piece_type, layout.cell_size, *self.hover)
        if match.promotion or match.confirm:
            self.dialog(match)

    def replay(self, replay: Replay, stats: Stats) -> None:
        self.chrome("Replay")
        layout, frame, record = self.layout, replay.frame, replay.record
        self.board.draw(frame)
        length = len(replay.line.moves)
        for color, bar in zip(frame.player_order, (layout.top_player, layout.bottom_player), strict=True):
            name = replay.line.white if color == Color.WHITE else replay.line.black
            rating = None
            if record.level:
                preset = DIFFICULTY_PRESETS[DifficultyLevel(record.level)]
                name = "You" if color == frame.bottom else preset.name
                rating = stats.rating if color == frame.bottom else preset.rating
            time = None
            if record.control != "Untimed":
                times = record.remaining if replay.ply == length else record.times[replay.ply]
                time = times[color == Color.BLACK]
            if name == "?" or not record.level and record.source == "local":
                name = "Player 1" if color == frame.bottom else "Player 2"
            self.board.player(frame, color, bar, name, rating, seconds=time)
        title = "In progress" if replay.resumable else record.result
        reason = record.reason.replace("_", " ").capitalize()
        if replay.resumable:
            reason = "Resume from the latest move"
        self.history(frame, replay.ply, title, reason, record.control, replay.line.san)
        self.navigation(layout.playback, replay.ply, length, replay.playing)
        self.text(f"Position {replay.ply} of {length}", layout.inner.centerx, layout.buttons["draw"].centery,
                  t.META, t.SECONDARY, anchor="center")
        if replay.resumable:
            self.button(layout.resume, "Resume game", primary=True)
        self.button(layout.return_button, "Back to library")

    def navigation(self, buttons: dict[str, pg.Rect], ply: int, count: int, playing: bool = False) -> None:
        for name, rect in buttons.items():
            if name == "Play":
                self.button(rect, "", "pause" if playing else "play", active=count > 0)
            else:
                active = ply > 0 if name in ("First", "Prev") else ply < count
                self.button(rect, "", name, active=active)

    def history(self, match: Match, ply: int, title: str, detail: str, control: str,
                moves: tuple[str, ...] | None = None) -> None:
        layout, p = self.layout, self.px
        area = layout.inner
        self.text(title, area.x, area.y + p(12), t.SECTION, bold=True)
        self.text(detail, area.x, area.y + p(37), t.META, t.SECONDARY)
        self.text(control, area.right, area.y + p(12), t.META, t.SECONDARY, anchor="midright")
        y = area.y + p(57)
        pg.draw.line(self.surface, t.LINE, (area.x, y), (area.right, y))
        values = moves if moves is not None else match.moves
        fields = match.game.starting_fen.split()
        offset = int(fields[1] == "b")
        count = (len(values) + offset + 1) // 2
        maximum = layout.max_scroll(len(values) + offset)
        self.scroll = min(self.scroll, maximum)
        start = maximum - self.scroll
        num = p(48)
        width = (area.w - num - p(6)) // 2
        self.text("Move", area.x, y + p(18), 12, t.SECONDARY)
        for index, name in enumerate(("White", "Black")):
            self.text(name, area.x + num + width * index + p(10), y + p(18), 12, t.SECONDARY)
        if not values:
            hint = "Waiting for the opening move" if match.bot_turn else "No moves yet"
            self.text(hint, *layout.history.center, t.BODY, t.SECONDARY, anchor="center")
        for row in range(start, min(start + layout.rows, count)):
            line = layout.row(layout.history.top + (row - start) * layout.row_height, layout.row_height)
            if row % 2 == 0:
                self.box(line, t.BG, 0)
            self.text(f"{row + int(fields[5])}.", area.x + num - p(10), line.centery,
                      t.META, t.SECONDARY, anchor="midright")
            for side in (0, 1):
                index = 2 * row + side - offset
                if not 0 <= index < len(values):
                    continue
                rect = pg.Rect(area.x + num + width * side, line.top, width, line.h)
                current = index == ply - 1
                if current:
                    self.box(rect, t.TINT, 0)
                    pg.draw.rect(self.surface, t.GREEN, (rect.x, rect.y, p(3), rect.h))
                self.text(values[index], rect.x + p(10), rect.centery, t.BODY, bold=current)
        if maximum:
            height = max(p(12), layout.history.h * layout.rows // count)
            y = layout.history.y + (layout.history.h - height) * start // maximum
            self.box(pg.Rect(area.right - p(4), y, p(4), height), t.MUTED)

    def dialog(self, match: Match) -> None:
        layout, p = self.layout, self.px
        self.surface.fill(t.DIM, special_flags=pg.BLEND_RGB_MULT)
        self.box(layout.dialog, t.CARD, t.PANEL, t.LINE)
        cx, y = layout.dialog.centerx, layout.dialog.top
        if match.promotion:
            self.text("Promote pawn", cx, y + p(42), t.HEADING, bold=True, anchor="center")
            for kind, rect in layout.choices.items():
                self.box(rect, t.GREEN if rect.collidepoint(self.hover) else t.WHITE_TILE)
                self.piece(match.game.current_turn, kind, p(62), rect.centerx, rect.y + p(35))
                self.text(kind.value.title(), rect.centerx, rect.y + p(78), t.META, t.BG, True, "center")
            return
        if match.confirm == "resign":
            color = match.bottom if match.preset else match.game.current_turn
            title, note, action = "Resign game?", f"{color.value.title()} will lose this game.", "Resign"
        elif match.confirm == "restart":
            title, note, action = "Restart game?", "Start over with the same settings.", "Restart"
        elif match.claims:
            reason = min(match.claims, key=lambda item: item.value)
            title, note, action = "Claim a draw?", DRAW_NAMES[reason], "Claim draw"
        else:
            title, note, action = "Agree to a draw?", "Both players must agree to end the game.", "Agree"
        self.text(title, cx, y + p(46), t.HEADING, bold=True, anchor="center")
        self.text(note, cx, y + p(89), t.BODY, t.SECONDARY, anchor="center")
        self.button(layout.cancel, "Cancel")
        self.button(layout.accept, action, primary=True)
