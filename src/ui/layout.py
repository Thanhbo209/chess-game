"""Logical screen coordinates shared by drawing and input handling."""

import pygame as pg

from src.domain.board.position import Position

from .match import PROMOTIONS, Match

CELL = 80
MARGIN = 24
BAR_HEIGHT = 48
BAR_GAP = 12
BOARD = pg.Rect(MARGIN, 80, 8 * CELL, 8 * CELL)
TOP_PLAYER = pg.Rect(BOARD.x, BOARD.top - BAR_HEIGHT - BAR_GAP, BOARD.w, BAR_HEIGHT)
BOTTOM_PLAYER = pg.Rect(BOARD.x, BOARD.bottom + BAR_GAP, BOARD.w, BAR_HEIGHT)
SIDEBAR = pg.Rect(BOARD.right + MARGIN, BOARD.top, 328, BOARD.h)
SIZE = (SIDEBAR.right + MARGIN, BOARD.bottom + BOARD.top)

HISTORY = pg.Rect(SIDEBAR.x, SIDEBAR.y + 68, SIDEBAR.w, SIDEBAR.h - 210)
ROW_HEIGHT = 39
ROWS = (HISTORY.height - 92) // ROW_HEIGHT
BUTTONS = {
    "undo": pg.Rect(SIDEBAR.left + 16, HISTORY.bottom + 15, 89, 44),
    "draw": pg.Rect(SIDEBAR.left + 113, HISTORY.bottom + 15, 102, 44),
    "flip": pg.Rect(SIDEBAR.left + 223, HISTORY.bottom + 15, 89, 44),
    "new": pg.Rect(SIDEBAR.left + 16, SIDEBAR.bottom - 69, SIDEBAR.w - 32, 51),
}

DIALOG = pg.Rect(0, 0, 432, 210)
DIALOG.center = BOARD.center
CANCEL = pg.Rect(DIALOG.x + 28, DIALOG.y + 136, 180, 46)
ACCEPT = pg.Rect(DIALOG.x + 224, DIALOG.y + 136, 180, 46)
CHOICES = {
    kind: pg.Rect(DIALOG.x + 28 + 96 * i, DIALOG.y + 83, 88, 96)
    for i, kind in enumerate(PROMOTIONS)
}


def square_at(point: tuple[int, int], flipped: bool) -> Position | None:
    if not BOARD.collidepoint(point):
        return None
    col = (point[0] - BOARD.x) // CELL
    row = (point[1] - BOARD.y) // CELL
    return Position(7 - row, 7 - col) if flipped else Position(row, col)


def cell(pos: Position, flipped: bool) -> pg.Rect:
    col = 7 - pos.col if flipped else pos.col
    row = 7 - pos.row if flipped else pos.row
    return pg.Rect(BOARD.x + col * CELL, BOARD.y + row * CELL, CELL, CELL)


def enabled(name: str, match: Match) -> bool:
    if name == "undo":
        return match.can_undo
    if name == "draw":
        if match.preset:
            return not match.bot_turn and bool(match.claims)
        return not match.status.is_game_over and (bool(match.claims) or len(match.moves) >= 2)
    return True


def max_scroll(move_count: int) -> int:
    return max(0, (move_count + 1) // 2 - ROWS)
