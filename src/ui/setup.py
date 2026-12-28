"""Compact match configuration. Preview choices never change the live match."""

import random
from dataclasses import dataclass

import pygame as pg

from src.domain.ai.difficulty import DIFFICULTY_PRESETS, DifficultyLevel
from src.domain.games.clock import TIME_CONTROLS
from src.domain.pieces.chess_piece import Color, PieceType

from . import theme as t
from .graphics import Canvas, icon
from .layout import Layout

BADGES = dict(zip(DifficultyLevel, (PieceType.PAWN, PieceType.KNIGHT, PieceType.ROOK, PieceType.QUEEN),
                  strict=True))


@dataclass
class GameSetup:
    vs_bot: bool = True
    level: DifficultyLevel = DifficultyLevel.EASY
    side: Color | None = Color.WHITE
    resumable: bool = False
    control: str = "Untimed"
    rated: bool = False

    def choose_side(self) -> Color:
        return self.side or random.choice((Color.WHITE, Color.BLACK))

    def click(self, point: tuple[int, int], layout: Layout) -> None:
        if not self.vs_bot:
            for control, rect in layout.times.items():
                if rect.collidepoint(point):
                    self.control = control
        if self.vs_bot and layout.control.collidepoint(point):
            self.key(pg.K_t)
        elif layout.rated.collidepoint(point):
            self.key(pg.K_e)
        for vs_bot, rect in layout.modes.items():
            if rect.collidepoint(point):
                self.vs_bot = vs_bot
        if self.vs_bot:
            for level, rect in layout.levels.items():
                if rect.collidepoint(point):
                    self.level = level
        for side, rect in layout.sides.items():
            if rect.collidepoint(point):
                self.side = side

    def key(self, key: int) -> None:
        if key == pg.K_TAB:
            self.vs_bot = not self.vs_bot
        elif key == pg.K_t:
            choices = list(TIME_CONTROLS)
            self.control = choices[(choices.index(self.control) + 1) % len(choices)]
        elif key == pg.K_e and self.vs_bot:
            self.rated = not self.rated
        elif pg.K_1 <= key <= pg.K_4 and self.vs_bot:
            self.level = list(DifficultyLevel)[key - pg.K_1]
        elif key in (pg.K_w, pg.K_r, pg.K_b):
            self.side = {pg.K_w: Color.WHITE, pg.K_r: None, pg.K_b: Color.BLACK}[key]


def draw_setup(canvas: Canvas, setup: GameSetup) -> None:
    layout, p = canvas.layout, canvas.px
    area = layout.inner
    for bot, rect in layout.modes.items():
        canvas.button(rect, "vs Computer" if bot else "Local Multiplayer",
                      "bot" if bot else "players", selected=bot == setup.vs_bot, size=t.META)
    y = layout.difficulty.y - p(16)
    canvas.text("Difficulty" if setup.vs_bot else "Time control", area.x, y, t.BODY, bold=True)
    if setup.vs_bot:
        canvas.text("Practice Elo", area.right, y, t.META, t.SECONDARY, anchor="midright")
        for level, rect in layout.levels.items():
            selected = setup.level == level
            preset = DIFFICULTY_PRESETS[level]
            box = rect.inflate(0, -p(3))
            canvas.box(box, canvas.fill(box, selected=selected, flat=True),
                       t.SMALL, t.GREEN if selected else None)
            n = min(p(36), box.h - p(4))
            canvas.piece(Color.WHITE, BADGES[level], n, rect.x + p(24), rect.centery)
            x = rect.x + p(50)
            canvas.text(level.value.title(), x, rect.centery - p(9), t.BODY, bold=True)
            canvas.text(preset.name, x, rect.centery + p(9), 12, t.SECONDARY)
            canvas.text(str(preset.rating), rect.right - p(14), rect.centery, t.BODY,
                        t.GREEN_HOVER if selected else t.SECONDARY, selected, "midright")
    else:
        for control, rect in layout.times.items():
            selected = control == setup.control
            box = rect.inflate(0, -p(2))
            canvas.box(box, canvas.fill(box, selected=selected, flat=True),
                       t.SMALL, t.GREEN if selected else None)
            seconds, increment = TIME_CONTROLS[control]
            description = f"{seconds // 60} min" if seconds else "No clock"
            if increment:
                description += f" + {increment} sec per move"
            canvas.text(control, rect.x + p(12), rect.centery, t.BODY, bold=selected)
            canvas.text(description, rect.x + p(104), rect.centery, t.META, t.SECONDARY)
            if selected:
                mark = icon("check", t.GREEN_HOVER, p(18))
                canvas.surface.blit(mark, mark.get_rect(center=(rect.right - p(18), rect.centery)))
    canvas.text("Play as" if setup.vs_bot else "Bottom side", area.x,
                layout.sides[None].top - p(16), t.BODY, bold=True)
    for side, rect in layout.sides.items():
        selected = side == setup.side
        canvas.box(rect, canvas.fill(rect, selected=selected), t.BUTTON, t.GREEN if selected else None)
        center = rect.centerx - p(26), rect.centery
        pg.draw.circle(canvas.surface, t.SECONDARY, center, p(9))
        pg.draw.circle(canvas.surface, t.WHITE_TILE if side == Color.WHITE else t.BLACK_TILE, center, p(8))
        if side is None:
            pg.draw.circle(canvas.surface, t.WHITE_TILE, center, p(8),
                           draw_top_left=True, draw_bottom_left=True)
        canvas.text(side.value.title() if side else "Random", center[0] + p(14), center[1],
                    t.META, bold=selected)
    if setup.vs_bot:
        for rect, title in ((layout.control, "Time control"), (layout.rated, "Rating")):
            canvas.text(title, rect.x, rect.y - p(16), t.BODY, bold=True)
        canvas.button(layout.control, setup.control, "clock")
        canvas.button(layout.rated, "Rated" if setup.rated else "Casual",
                      "check" if setup.rated else "", selected=setup.rated)
    else:
        canvas.text("Press F to flip the board between turns.", area.centerx,
                    layout.control.centery - p(10), t.META, t.SECONDARY, anchor="center")
    canvas.button(layout.start, "Start game", "play", primary=True)
