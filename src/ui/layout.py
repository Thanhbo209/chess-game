"""Pixel geometry shared by drawing and hit testing. Rebuilt only on resize."""

import pygame as pg

from src.domain.ai.difficulty import DifficultyLevel
from src.domain.board.position import Position
from src.domain.games.clock import TIME_CONTROLS
from src.domain.pieces.chess_piece import Color

from . import theme as t
from .match import PROMOTIONS, Match

MIN_SIZE = (840, 620)
DEFAULT_SIZE = (1110, 820)


def columns(rect: pg.Rect, count: int, gap: int) -> list[pg.Rect]:
    step = (rect.w + gap) / count
    return [pg.Rect(rect.x + round(i * step), rect.y,
                    round((i + 1) * step) - round(i * step) - gap, rect.h)
            for i in range(count)]


class Layout:
    def __init__(self, size: tuple[int, int]) -> None:
        self.size = size
        w, h = size
        self.scale = min(2.25, max(0.88, min(h / 810, w / 1110) ** 0.76))
        p = self.px
        gap = p(t.GAP)
        margin = p(t.PAD)
        bar = p(44)
        strip = bar + p(t.MD)
        # Width constrains the panel first. Extra width on widescreen monitors
        # becomes symmetric margins once the board is height-limited.
        side = min(p(412), max(p(344), round((w - 2 * margin - gap) * 0.34)))
        self.cell_size = max(1, min(w - side - gap - 2 * margin, h - strip * 2 - 2 * margin) // 8)
        edge = self.cell_size * 8
        x, y = (w - edge - gap - side) // 2, (h - edge) // 2
        self.board = pg.Rect(x, y, edge, edge)
        self.top_player = pg.Rect(x, y - strip, edge, bar)
        self.bottom_player = pg.Rect(x, self.board.bottom + p(t.MD), edge, bar)
        # Short boards in a narrow, tall window still get a usable sidebar.
        height = max(edge, min(h - 2 * (margin + strip), p(550)))
        self.panel = pg.Rect(self.board.right + gap, (h - height) // 2, side, height)
        self.pad = p(t.PAD)
        self.inner = self.panel.inflate(-2 * self.pad, -2 * self.pad)
        self.header = pg.Rect(self.panel.x, self.panel.y - strip, side, bar)
        self.footer = pg.Rect(self.panel.x, self.panel.bottom + p(t.MD), side, bar)
        self.library = pg.Rect(self.header.right - p(142), self.header.y, p(142), bar)
        self.back = pg.Rect(self.header.x, self.header.y, bar, bar)
        self.fullscreen = pg.Rect(self.footer.right - bar, self.footer.y, bar, bar)
        self.paste_setup = pg.Rect(self.footer.x, self.footer.y, side - strip, bar)
        self.copy_fen, self.copy_pgn = columns(self.paste_setup, 2, p(t.SM))
        self._setup()
        self._match()
        self._library()
        self._dialog()

    def px(self, value: float) -> int:
        return round(value * self.scale)

    def cell(self, pos: Position, flipped: bool) -> pg.Rect:
        col = 7 - pos.col if flipped else pos.col
        row = 7 - pos.row if flipped else pos.row
        n = self.cell_size
        return pg.Rect(self.board.x + col * n, self.board.y + row * n, n, n)

    def square_at(self, point: tuple[int, int], flipped: bool) -> Position | None:
        if not self.board.collidepoint(point):
            return None
        col = (point[0] - self.board.x) // self.cell_size
        row = (point[1] - self.board.y) // self.cell_size
        return Position(7 - row, 7 - col) if flipped else Position(row, col)

    def row(self, y: int, height: int) -> pg.Rect:
        return pg.Rect(self.inner.left, y, self.inner.w, height)

    def _setup(self) -> None:
        p, area = self.px, self.inner
        self.start = self.row(area.bottom - p(46), p(46))
        self.modes = dict(zip((True, False), columns(self.row(area.y, p(42)), 2, p(4)), strict=True))
        # Distribute surplus height across the selectable rows and section gaps.
        space = self.start.y - self.modes[True].bottom
        gap = max(p(8), (space - p(420)) // 6)
        self.control, self.rated = columns(self.row(self.start.y - gap - p(42), p(42)), 2, p(8))
        colors = self.row(self.control.y - gap - p(72), p(42))
        self.sides = dict(zip((Color.WHITE, None, Color.BLACK), columns(colors, 3, p(6)), strict=True))
        top = self.modes[True].bottom + gap + p(29)
        self.difficulty = self.row(top, colors.y - p(30) - gap - top)
        step = self.difficulty.h / 4
        self.levels = {level: self.row(top + round(i * step), round((i + 1) * step) - round(i * step))
                       for i, level in enumerate(DifficultyLevel)}
        step = self.difficulty.h / len(TIME_CONTROLS)
        self.times = {name: self.row(top + round(i * step), int(step))
                      for i, name in enumerate(TIME_CONTROLS)}

    def _match(self) -> None:
        p, area = self.px, self.inner
        bottom = self.start
        middle = self.row(bottom.y - p(8 + 38), p(38))
        upper = self.row(middle.y - p(8 + 38), p(38))
        self.buttons = dict(zip(("undo", "draw", "flip"), columns(upper, 3, p(6)), strict=True))
        self.restart, self.castle, self.resign = columns(middle, 3, p(6))
        self.buttons["new"] = bottom
        self.again, self.review = columns(middle, 2, p(6))
        self.resume, self.return_button = middle, bottom
        self.nav = self.row(upper.y - p(12 + 38), p(38))
        self.navigation = dict(zip(("First", "Prev", "Next", "Last"),
                                   columns(self.nav, 4, p(4)), strict=True))
        self.playback = dict(zip(("First", "Prev", "Play", "Next", "Last"),
                                 columns(self.nav, 5, p(4)), strict=True))
        self.history = self.row(area.y + p(92), self.nav.top - area.y - p(100))
        self.row_height = p(32)
        self.rows = max(1, self.history.h // self.row_height)
        self.history.h = self.rows * self.row_height

    def max_scroll(self, count: int) -> int:
        return max(0, (count + 1) // 2 - self.rows)

    def _library(self) -> None:
        p = self.px
        w = min(self.size[0] - p(48), p(1060))
        h = min(self.size[1] - p(40), p(770))
        self.sheet = pg.Rect(0, 0, w, h)
        self.sheet.center = self.size[0] // 2, self.size[1] // 2
        r = self.sheet
        self.exit = pg.Rect(r.right - p(92), r.y, p(92), p(40))
        self.paste = self.exit.move(-p(188), 0)
        self.paste.w = p(176)
        self.older = self.exit.move(0, r.h - self.exit.h)
        self.newer = self.older.move(-p(104), 0)
        top = r.y + p(180)
        step = (self.older.y - p(16) - top) / 8
        self.slots = [pg.Rect(r.x, top + round(i * step), w, int(step)) for i in range(8)]

    def _dialog(self) -> None:
        p = self.px
        self.dialog = pg.Rect(0, 0, min(self.board.w, p(420)), p(204))
        self.dialog.center = self.board.center
        area = self.dialog.inflate(-p(40), -p(40))
        area.y = area.bottom - p(44)
        area.h = p(44)
        self.cancel, self.accept = columns(area, 2, p(12))
        self.choices = dict(zip(PROMOTIONS, columns(area.inflate(0, p(54)).move(0, -p(27)), 4, p(8)),
                                strict=True))


def enabled(name: str, match: Match) -> bool:
    if name == "resign":
        return not match.status.is_game_over
    if name == "undo":
        return match.can_undo
    if name == "draw":
        if match.preset:
            return not match.bot_turn and bool(match.claims)
        return not match.status.is_game_over and (bool(match.claims) or len(match.moves) >= 2)
    return True
