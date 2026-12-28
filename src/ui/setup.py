"""New-game choices. The live match stays intact until Start Game is pressed."""

import random
from dataclasses import dataclass

import pygame as pg

from src.domain.ai.difficulty import DIFFICULTY_PRESETS, DifficultyLevel
from src.domain.pieces.chess_piece import Color, PieceType

from .graphics import CARD, GREEN, LIGHT, MUTED, TEXT, Canvas, icon
from .layout import SIDEBAR

X, Y = SIDEBAR.x + 16, SIDEBAR.y
MODES = {
    True: pg.Rect(X, Y + 66, 144, 48),
    False: pg.Rect(X + 152, Y + 66, 144, 48),
}
LEVELS = {
    level: pg.Rect(X, Y + 164 + i * 67, 296, 59)
    for i, level in enumerate(DifficultyLevel)
}
SIDES = {
    side: pg.Rect(X + i * 101, Y + 480, 94, 65)
    for i, side in enumerate((Color.WHITE, None, Color.BLACK))
}
START = pg.Rect(X, Y + 566, 296, 53)
BACK = pg.Rect(SIDEBAR.right - 52, Y + 14, 36, 36)
BADGES = {
    DifficultyLevel.BEGINNER: (PieceType.PAWN, "#93ba75"),
    DifficultyLevel.EASY: (PieceType.KNIGHT, "#77aabe"),
    DifficultyLevel.MEDIUM: (PieceType.ROOK, "#d9a05e"),
    DifficultyLevel.HARD: (PieceType.QUEEN, "#ac8fd1"),
}


@dataclass
class GameSetup:
    vs_bot: bool = True
    level: DifficultyLevel = DifficultyLevel.EASY
    side: Color | None = Color.WHITE
    resumable: bool = False

    def choose_side(self) -> Color:
        return self.side or random.choice((Color.WHITE, Color.BLACK))

    def click(self, point: tuple[int, int]) -> None:
        for vs_bot, rect in MODES.items():
            if rect.collidepoint(point):
                self.vs_bot = vs_bot
        if self.vs_bot:
            for level, rect in LEVELS.items():
                if rect.collidepoint(point):
                    self.level = level
        for side, rect in SIDES.items():
            if rect.collidepoint(point):
                self.side = side

    def key(self, key: int) -> None:
        if key == pg.K_TAB:
            self.vs_bot = not self.vs_bot
        elif pg.K_1 <= key <= pg.K_4 and self.vs_bot:
            self.level = list(DifficultyLevel)[key - pg.K_1]
        elif key in (pg.K_w, pg.K_r, pg.K_b):
            self.side = {pg.K_w: Color.WHITE, pg.K_r: None, pg.K_b: Color.BLACK}[key]


def option(canvas: Canvas, rect: pg.Rect, selected: bool) -> None:
    hover = rect.collidepoint(canvas.hover)
    fill = "#404f33" if selected else "#494844" if hover else "#343330"
    canvas.box(rect, fill, 8)
    if selected or hover:
        pg.draw.rect(canvas.surface, GREEN if selected else "#77756f", rect, 2 if selected else 1,
                     border_radius=8)


def draw_setup(canvas: Canvas, setup: GameSetup) -> None:
    canvas.box(SIDEBAR, CARD, 12)
    canvas.text("New Game", X + 2, Y + 30, 26, TEXT, True)
    if setup.resumable:
        canvas.text("×", *BACK.center, 30, TEXT if BACK.collidepoint(canvas.hover) else MUTED,
                    anchor="center")
    for vs_bot, rect in MODES.items():
        selected = setup.vs_bot == vs_bot
        option(canvas, rect, selected)
        color = GREEN if selected else MUTED
        name = "bot" if vs_bot else "players"
        canvas.surface.blit(icon(name, color, 23), (rect.left + 16, rect.centery - 11))
        canvas.text("vs Bot" if vs_bot else "2 Players", rect.left + 50, rect.centery - 1,
                    17, TEXT, True)

    if setup.vs_bot:
        canvas.text("Difficulty", X + 2, Y + 140, 16, TEXT, True)
        canvas.text("Practice Elo", START.right - 3, Y + 141, 14, MUTED, anchor="midright")
        for level, rect in LEVELS.items():
            selected = setup.level == level
            preset = DIFFICULTY_PRESETS[level]
            kind, color = BADGES[level]
            option(canvas, rect, selected)
            canvas.box(pg.Rect(X + 10, rect.y + 9, 41, 41), color, 7)
            canvas.piece(Color.WHITE, kind, 38, X + 30, rect.centery)
            canvas.text(level.value.title(), X + 64, rect.centery - 11, 17, TEXT, True)
            canvas.text(preset.name, X + 64, rect.centery + 11, 14, MUTED)
            canvas.text(str(preset.rating), rect.right - 16, rect.centery, 17,
                        GREEN if selected else TEXT, True, "midright")
    else:
        cx, cy = SIDEBAR.centerx, Y + 242
        pg.draw.circle(canvas.surface, "#393c31", (cx, cy), 74)
        canvas.piece(Color.BLACK, PieceType.KING, 102, cx + 28, cy - 4)
        canvas.piece(Color.WHITE, PieceType.QUEEN, 94, cx - 24, cy + 4)
        canvas.text("Play on one computer", cx, Y + 351, 20, TEXT, True, "center")
        canvas.text("White moves first. Press F to flip", cx, Y + 385, 15, MUTED, anchor="center")
        canvas.text("the board between turns.", cx, Y + 407, 15, MUTED, anchor="center")

    canvas.text("Play as" if setup.vs_bot else "Bottom side", X + 2, Y + 457, 16, TEXT, True)
    for side, rect in SIDES.items():
        option(canvas, rect, setup.side == side)
        center = rect.centerx, rect.y + 21
        pg.draw.circle(canvas.surface, "#aca99e", center, 12)
        pg.draw.circle(canvas.surface, LIGHT if side == Color.WHITE else "#181816", center, 11)
        if side is None:
            pg.draw.circle(canvas.surface, LIGHT, center, 11, draw_top_left=True, draw_bottom_left=True)
        label = side.value.title() if side else "Random"
        canvas.text(label, rect.centerx, rect.y + 47, 14, TEXT, True, "center")
    canvas.button(START, "Start Game", "play", primary=True)
