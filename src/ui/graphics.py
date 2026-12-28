"""Shared drawing primitives, colors and cached Pygame assets."""

from functools import lru_cache
from pathlib import Path

import pygame as pg

from src.domain.pieces.chess_piece import Color, PieceType

from .layout import CELL, SIZE

PIECES = Path(__file__).resolve().parents[2] / "assets" / "pieces"

BG = "#302e2b"
CARD = "#262522"
LINE = "#393835"
TEXT = "#f7f7f6"
MUTED = "#b8b7b4"
GREEN = "#a7d963"
LIGHT = "#ebecd0"
DARK = "#779556"


@lru_cache(maxsize=32)
def font(size: int, bold: bool = False) -> pg.font.Font:
    path = pg.font.match_font("segoeui,dejavusans,arial", bold=bold)
    if path:
        # Some Windows installations resolve Segoe UI to its Light variant.
        regular = Path(path).with_name("segoeui.ttf")
        if not bold and regular.exists():
            path = str(regular)
        return pg.font.Font(path, size)
    return pg.font.SysFont(None, size + 3, bold)


def piece_images() -> dict[tuple[Color, PieceType], pg.Surface]:
    return {
        (color, kind): pg.image.load(str(PIECES / f"{color.value}_{kind.value}.png")).convert_alpha()
        for color in Color for kind in PieceType
    }


@lru_cache(maxsize=2)
def marker(capture: bool) -> pg.Surface:
    image = pg.Surface((320, 320), pg.SRCALPHA)
    pg.draw.circle(image, (25, 35, 10, 85 if capture else 66),
                   (160, 160), 152 if capture else 42, 22 if capture else 0)
    return pg.transform.smoothscale(image, (CELL, CELL))


@lru_cache(maxsize=32)
def icon(name: str, color: str, size: int) -> pg.Surface:
    # Supersample line icons for smooth edges at small sizes.
    img = pg.Surface((96, 96), pg.SRCALPHA)

    def stroke(*points: tuple[int, int]) -> None:
        pg.draw.lines(img, color, False, [(x * 4, y * 4) for x, y in points], 7)

    if name == "new":
        stroke((4, 12), (20, 12))
        stroke((12, 4), (12, 20))
    elif name == "flip":
        stroke((3, 10), (3, 7), (6, 4), (20, 4), (16, 8))
        stroke((20, 4), (16, 1))
        stroke((21, 14), (21, 17), (18, 20), (4, 20), (8, 16))
        stroke((4, 20), (8, 23))
    elif name == "undo":
        stroke((9, 4), (3, 10), (9, 16))
        stroke((3, 10), (15, 10), (19, 12), (21, 15), (21, 21))
    elif name == "draw":
        stroke((4, 9), (20, 9))
        stroke((4, 15), (20, 15))
    elif name == "history":
        for y in (5, 12, 19):
            pg.draw.circle(img, color, (14, y * 4), 6)
            stroke((8, y), (22, y))
    elif name == "bot":
        pg.draw.rect(img, color, (13, 26, 70, 57), 7, border_radius=13)
        stroke((12, 7), (12, 3))
        pg.draw.circle(img, color, (48, 10), 7)
        for x in (35, 61):
            pg.draw.circle(img, color, (x, 54), 6)
        for x in (1, 23):
            stroke((x, 12), (x, 15))
    elif name == "players":
        pg.draw.circle(img, color, (35, 29), 17, 7)
        stroke((1, 21), (1, 18), (4, 15), (13, 15), (16, 18), (16, 21))
        stroke((16, 3), (19, 5), (19, 10), (16, 12))
        stroke((19, 15), (22, 17), (23, 21))
    elif name == "play":
        pg.draw.polygon(img, color, [(20, 8), (87, 48), (20, 88)])
    elif name == "infinity":
        stroke((12, 12), (8, 8), (5, 8), (2, 10), (2, 14), (5, 16), (8, 16),
               (16, 8), (19, 8), (22, 10), (22, 14), (19, 16), (16, 16), (12, 12))
    return pg.transform.smoothscale(img, (size, size))


class Canvas:
    def __init__(self) -> None:
        self.surface = pg.Surface(SIZE).convert()
        self.images = piece_images()
        self.sprites: dict[tuple[Color, PieceType, int], pg.Surface] = {}
        self.hover = (-1, -1)

    def sprite(self, color: Color, kind: PieceType, size: int) -> pg.Surface:
        key = color, kind, size
        if key not in self.sprites:
            image = self.images[color, kind]
            bounds = image.get_bounding_rect(min_alpha=25)
            scale = size / 256 if kind == PieceType.KING else size / 232
            target = (round(bounds.width * scale), round(bounds.height * scale))
            self.sprites[key] = pg.transform.smoothscale(image.subsurface(bounds), target)
        return self.sprites[key]

    def piece(self, color: Color, kind: PieceType, size: int, x: int, y: int) -> None:
        sprite = self.sprite(color, kind, size)
        self.surface.blit(sprite, sprite.get_rect(center=(x, y)))

    def text(self, value: str, x: int, y: int, size: int = 16, color: str = TEXT,
             bold: bool = False, anchor: str = "midleft") -> None:
        img = font(size, bold).render(value, True, color)
        self.surface.blit(img, img.get_rect(**{anchor: (x, y)}))

    def box(self, rect: pg.Rect, fill: str, radius: int, border: str | None = None) -> None:
        pg.draw.rect(self.surface, fill, rect, border_radius=radius)
        if border:
            pg.draw.rect(self.surface, border, rect, 1, border_radius=radius)

    def button(self, rect: pg.Rect, label: str, name: str = "", primary: bool = False,
               active: bool = True) -> None:
        hovering = rect.collidepoint(self.hover) and active
        if primary:
            self.box(rect.move(0, 4), "#58852e", 8)
            self.box(rect, "#97cb56" if hovering else "#80ad42", 8)
        else:
            self.box(rect, "#555450" if hovering else "#403f3b" if active else LINE, 7)
        color = TEXT if active else "#979591"
        size = 20 if primary else 15
        gap = 27 if name else 0
        width = font(size, True).size(label)[0] + gap
        x = rect.centerx - width // 2
        if name:
            self.surface.blit(icon(name, color, 19), (x, rect.centery - 9))
        if primary:
            self.text(label, x + gap, rect.centery + 1, size, "#608332", True)
        self.text(label, x + gap, rect.centery - 1, size, color, True)
