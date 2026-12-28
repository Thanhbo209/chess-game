"""Native-resolution drawing primitives. No screen-sized scaling or disk I/O per frame."""

from functools import lru_cache
from io import BytesIO
from pathlib import Path

import pygame as pg

from src.domain.pieces.chess_piece import Color, PieceType

from . import theme as t
from .layout import Layout

ASSETS = Path(__file__).resolve().parents[2] / "assets"
FONTS = [(ASSETS / "fonts" / f"Inter-{face}.ttf").read_bytes() for face in ("Regular", "SemiBold")]


@lru_cache(maxsize=64)
def font(size: int, bold: bool = False) -> pg.font.Font:
    return pg.font.Font(BytesIO(FONTS[bold]), size)


@lru_cache(maxsize=512)
def label(value: str, size: int, bold: bool, color: str) -> pg.Surface:
    return font(size, bold).render(value, True, color)


@lru_cache(maxsize=16)
def marker(capture: bool, size: int) -> pg.Surface:
    image = pg.Surface((size * 2, size * 2), pg.SRCALPHA)
    pg.draw.circle(image, t.MARKER, (size, size), round(size * (0.94 if capture else 0.25)),
                   round(size * 0.12) if capture else 0)
    return pg.transform.smoothscale(image, (size, size))


@lru_cache(maxsize=128)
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
    elif name in ("First", "Prev", "Next", "Last"):
        left = name in ("First", "Prev")
        a, b = (16, 9) if left else (8, 15)
        stroke((a, 5), (b, 12), (a, 19))
        if name in ("First", "Last"):
            x = 5 if left else 19
            stroke((x, 4), (x, 20))
    elif name == "pause":
        for x in (7, 14):
            pg.draw.rect(img, color, (x * 4, 16, 13, 64))
    elif name == "close":
        stroke((5, 5), (19, 19))
        stroke((5, 19), (19, 5))
    elif name == "check":
        stroke((4, 12), (10, 18), (21, 6))
    elif name == "fullscreen":
        for a, dx in ((4, 6), (20, -6)):
            for b, dy in ((4, 6), (20, -6)):
                stroke((a + dx, b), (a, b), (a, b + dy))
    elif name == "clock":
        pg.draw.circle(img, color, (48, 48), 39, 7)
        stroke((12, 6), (12, 12), (17, 15))
    elif name == "flag":
        stroke((5, 22), (5, 3), (12, 3), (15, 5), (21, 5), (21, 15),
               (15, 15), (12, 13), (5, 13))
    elif name == "copy":
        pg.draw.rect(img, color, (34, 32, 50, 56), 7, border_radius=8)
        stroke((5, 16), (3, 16), (3, 3), (15, 3), (15, 5))
    elif name == "import":
        stroke((4, 15), (4, 20), (20, 20), (20, 15))
        stroke((12, 2), (12, 15))
        stroke((6, 9), (12, 15), (18, 9))
    elif name == "restart":
        pg.draw.arc(img, color, (13, 13, 72, 72), -2.65, 2.52, 8)
        stroke((4, 2), (4, 8), (10, 8))
    return pg.transform.smoothscale(img, (size, size))


class Assets:
    def __init__(self) -> None:
        self.images: dict[tuple[Color, PieceType], bytes] = {}
        for color in Color:
            for kind in PieceType:
                letter = "N" if kind == PieceType.KNIGHT else kind.name[0]
                path = ASSETS / "chessnut" / f"{color.value[0]}{letter}.svg"
                self.images[color, kind] = path.read_bytes()
        self.sprites: dict[tuple[Color, PieceType, int, bool], pg.Surface] = {}

    def sprite(self, color: Color, kind: PieceType, size: int, outline: bool = False) -> pg.Surface:
        # One square SVG theme per Assets instance. Each size starts from vector data.
        key = color, kind, size, outline
        if key not in self.sprites:
            source = BytesIO(self.images[color, kind])
            n = size * (3 if outline else 2)
            image = pg.image.load_sized_svg(source, (n, n))
            if outline:
                mask = pg.mask.from_surface(image).to_surface(setcolor=t.WHITE_TILE, unsetcolor=None)
                under = pg.Surface((n, n), pg.SRCALPHA)
                d = max(2, n // 24)
                for offset in ((0, d), (0, -d), (d, 0), (-d, 0)):
                    under.blit(mask, offset)
                under.blit(image, (0, 0))
                image = under
            self.sprites[key] = pg.transform.smoothscale(image, (size, size))
        return self.sprites[key]


class Canvas:
    def __init__(self, surface: pg.Surface) -> None:
        self.assets = Assets()
        self.surface = surface
        self.layout = Layout(surface.size)
        self.hover = (-1, -1)
        self.pressed: tuple[int, int] | None = None

    def resize(self, surface: pg.Surface) -> None:
        self.surface = surface
        if self.layout.size != surface.size:
            self.layout = Layout(surface.size)
            self.assets.sprites.clear()
            self.pressed = None

    def px(self, size: float) -> int:
        return self.layout.px(size)

    def piece(self, color: Color, kind: PieceType, size: int, x: int, y: int,
              *, outline: bool = False) -> None:
        sprite = self.assets.sprite(color, kind, size, outline)
        self.surface.blit(sprite, sprite.get_rect(center=(x, y)), special_flags=pg.BLEND_ALPHA_SDL2)

    def text(self, value: str, x: int, y: int, size: int = t.BODY, color: str = t.TEXT,
             bold: bool = False, anchor: str = "midleft", *, limit: int | None = None) -> pg.Rect:
        pixels = self.px(size)
        if limit is not None:
            face = font(pixels, bold)
            if face.size(value)[0] > limit:
                value = value[:max(0, limit // max(1, pixels // 6))]
                while value and face.size(value + "…")[0] > limit:
                    value = value[:-1]
                value += "…"
        image = label(value, pixels, bold, color)
        rect = image.get_rect(**{anchor: (x, y)})
        self.surface.blit(image, rect)
        return rect

    def box(self, rect: pg.Rect, fill: str, radius: int = t.SMALL, border: str | None = None) -> None:
        pg.draw.rect(self.surface, fill, rect, border_radius=self.px(radius))
        if border:
            pg.draw.rect(self.surface, border, rect, max(1, self.px(1)), border_radius=self.px(radius))

    def fill(self, rect: pg.Rect, active: bool = True, primary: bool = False,
             selected: bool = False, flat: bool = False) -> str:
        if not active:
            return t.CARD
        if rect.collidepoint(self.hover):
            if self.pressed and rect.collidepoint(self.pressed):
                return t.GREEN_DOWN if primary else t.PRESSED
            return t.GREEN_HOVER if primary else t.HOVER
        if primary:
            return t.GREEN
        if selected:
            return t.TINT
        return t.CARD if flat else t.CONTROL

    def button(self, rect: pg.Rect, text: str, name: str = "", primary: bool = False,
               active: bool = True, *, selected: bool = False, size: int = t.BODY,
               flat: bool = False) -> None:
        self.box(rect, self.fill(rect, active, primary, selected, flat), t.BUTTON,
                 t.GREEN if selected and active else None)
        ink = t.MUTED if not active else t.INK if primary else t.TEXT
        if primary:
            size = t.SECTION
        weight = primary or selected
        gap = self.px(22) if name and text else 0
        width = font(self.px(size), weight).size(text)[0] + gap
        while size > 11 and width > rect.w - self.px(8):
            size -= 1
            width = font(self.px(size), weight).size(text)[0] + gap
        x = rect.centerx - width // 2
        if name:
            image = icon(name, ink, self.px(17 if text else 19))
            center = (x + self.px(8), rect.centery) if text else rect.center
            self.surface.blit(image, image.get_rect(center=center))
        if text:
            self.text(text, x + gap, rect.centery, size, ink, weight)
