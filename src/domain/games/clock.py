"""Monotonic two-player clock with Fischer increments, independent of Pygame."""

import time
from collections.abc import Callable

from src.domain.pieces.chess_piece import Color

TIME_CONTROLS = {"Untimed": (0, 0), "3+2": (180, 2), "5+0": (300, 0),
                 "10+0": (600, 0), "15+10": (900, 10)}


class ChessClock:
    def __init__(self, control: str, now: Callable[[], float] = time.monotonic) -> None:
        self.control = control
        self.base, self.increment = TIME_CONTROLS[control]
        self.remaining = {color: float(self.base) for color in Color}
        self.active: Color | None = None
        self.now = now
        self.last = now()

    def start(self, color: Color) -> None:
        self.active = color if self.base else None
        self.last = self.now()

    def tick(self) -> bool:
        if self.active is None:
            return False
        now = self.now()
        color = self.active
        self.remaining[color] = max(0.0, self.remaining[color] - (now - self.last))
        self.last = now
        if self.remaining[color] == 0:
            self.active = None
            return True
        return False

    def finish_move(self, color: Color) -> None:
        if self.base:
            self.remaining[color] += self.increment
        self.active = None

    def snapshot(self) -> tuple[float, float]:
        return self.remaining[Color.WHITE], self.remaining[Color.BLACK]

    def restore(self, values: tuple[float, float]) -> None:
        self.remaining[Color.WHITE], self.remaining[Color.BLACK] = values
        self.active = None
