"""Pygame event loop for game selection, local chess and bot play."""

import os
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame as pg

from src.domain.ai.difficulty import DifficultyLevel
from src.domain.board.position import Position
from src.domain.games.game import InvalidMoveError
from src.domain.pieces.chess_piece import Color, PieceType

from .bot import BotTurn
from .graphics import BG
from .layout import (
    ACCEPT,
    BUTTONS,
    CANCEL,
    CHOICES,
    HISTORY,
    SIZE,
    enabled,
    max_scroll,
    square_at,
)
from .match import LETTERS, PROMOTIONS, Match
from .setup import BACK, START, GameSetup
from .view import View


def load_move_sound() -> pg.mixer.Sound | None:
    try:
        pg.mixer.init(frequency=48000, buffer=512)
        path = Path(__file__).resolve().parents[2] / "assets" / "sounds" / "move.wav"
        return pg.mixer.Sound(str(path))
    except (pg.error, OSError):
        # Play remains available on computers without audio output.
        return None


class App:
    def __init__(self) -> None:
        pg.display.init()
        pg.font.init()
        width, height = pg.display.get_desktop_sizes()[0]
        scale = min(1, width * 0.95 / SIZE[0], height * 0.87 / SIZE[1])
        self.window = pg.display.set_mode(
            (int(SIZE[0] * scale), int(SIZE[1] * scale)), pg.RESIZABLE
        )
        pg.display.set_caption("Chess  |  New Game")
        self.view = View()
        pg.display.set_icon(self.view.sprite(Color.WHITE, PieceType.KNIGHT, 48))
        self.move_sound = load_move_sound()
        self.match = Match(on_move=self.play_move_sound)
        self.setup: GameSetup | None = GameSetup()
        self.search: BotTurn | None = None
        self.running = True
        self.pressed: Position | None = None
        self.down = (0, 0)
        self.deselect = False
        self.dragging = False

    def play_move_sound(self) -> None:
        if self.move_sound is not None:
            try:
                self.move_sound.play()
            except pg.error:
                self.move_sound = None

    def viewport(self) -> pg.Rect:
        return pg.Rect((0, 0), SIZE).fit(self.window.get_rect())

    def logical_point(self, point: tuple[int, int]) -> tuple[int, int]:
        area = self.viewport()
        return (
            (point[0] - area.x) * SIZE[0] // max(1, area.width),
            (point[1] - area.y) * SIZE[1] // max(1, area.height),
        )

    def render(self) -> None:
        canvas = (self.view.selection(self.setup) if self.setup
                  else self.view.draw(self.match, self.dragging))
        area = self.viewport()
        self.window.fill(BG)
        if area.size != SIZE:
            canvas = pg.transform.smoothscale(canvas, area.size)
        self.window.blit(canvas, area)
        pg.display.flip()

    def stop_drag(self) -> None:
        self.pressed = None
        self.dragging = False
        self.deselect = False

    def stop_search(self) -> None:
        if self.search is not None:
            self.search.close()
            self.search = None

    def update_bot(self) -> bool:
        """Poll without blocking the event loop. Return True when the UI changed."""
        match = self.match
        if self.setup or not match.bot_turn or match.bot_failed or not match.preset:
            return False
        try:
            if self.search is None:
                self.search = BotTurn(match.game, match.preset.level)
                return False
            move = self.search.poll()
            if move is None:
                return False
            match.play_bot_move(move)
            self.view.scroll = 0
        except (OSError, EOFError, RuntimeError, InvalidMoveError):
            match.bot_failed = True
        self.stop_search()
        return True

    def open_setup(self) -> None:
        self.stop_search()
        preset = self.match.preset
        side = self.match.player_order[1]
        if self.match.bot_color is not None:
            side = Color.WHITE if self.match.bot_color == Color.BLACK else Color.BLACK
        self.setup = GameSetup(
            vs_bot=preset is not None,
            level=preset.level if preset else DifficultyLevel.EASY,
            side=side,
            resumable=True,
        )
        pg.display.set_caption("Chess  |  New Game")

    def close_setup(self, *, start: bool) -> None:
        if not self.setup:
            return
        if start:
            self.match = Match(
                on_move=self.play_move_sound,
                difficulty=self.setup.level if self.setup.vs_bot else None,
                bottom=self.setup.choose_side(),
            )
            self.view.scroll = 0
        elif not self.setup.resumable:
            return
        self.setup = None
        mode = self.match.preset.name if self.match.preset else "Local play"
        pg.display.set_caption(f"Chess  |  {mode}")

    def action(self, name: str) -> None:
        if not enabled(name, self.match):
            return
        self.stop_drag()
        self.match.cancel()
        if name == "flip":
            self.match.flipped = not self.match.flipped
        elif name == "undo":
            self.stop_search()
            self.match.undo()
            self.view.scroll = 0
        elif name == "new":
            self.open_setup()
        else:
            self.match.confirm = name

    def press(self, point: tuple[int, int]) -> None:
        self.stop_drag()
        if self.setup:
            if START.collidepoint(point):
                self.close_setup(start=True)
            elif BACK.collidepoint(point):
                self.close_setup(start=False)
            else:
                self.setup.click(point)
            return
        if self.match.promotion:
            for kind, rect in CHOICES.items():
                if rect.collidepoint(point):
                    self.match.promote(kind)
            return
        if self.match.confirm:
            if CANCEL.collidepoint(point):
                self.match.cancel()
            elif ACCEPT.collidepoint(point):
                self.match.accept()
                self.view.scroll = 0
            return
        for name, rect in BUTTONS.items():
            if rect.collidepoint(point):
                self.action(name)
                return

        pos = square_at(point, self.match.flipped)
        if pos is None:
            self.match.cancel()
            return
        if pos in self.match.targets:
            self.view.scroll = 0
            self.match.select(pos)
            return
        self.deselect = pos == self.match.selected
        if not self.deselect:
            self.match.select(pos)
        if pos == self.match.selected:
            self.pressed = pos
            self.down = point

    def release(self, point: tuple[int, int]) -> None:
        if self.pressed is not None:
            pos = square_at(point, self.match.flipped)
            if pos in self.match.targets:
                self.match.select(pos)
                self.view.scroll = 0
            elif self.deselect and not self.dragging:
                self.match.cancel()
        self.stop_drag()

    def key(self, key: int) -> None:
        self.stop_drag()
        if self.setup:
            if key in (pg.K_RETURN, pg.K_KP_ENTER):
                self.close_setup(start=True)
            elif key == pg.K_ESCAPE:
                self.close_setup(start=False)
            else:
                self.setup.key(key)
        elif key == pg.K_ESCAPE:
            self.match.cancel()
        elif key == pg.K_r and self.match.bot_failed:
            self.match.bot_failed = False
        elif self.match.promotion:
            for kind in PROMOTIONS:
                if key == ord(LETTERS[kind].lower()):
                    self.match.promote(kind)
        elif self.match.confirm:
            if key == pg.K_RETURN:
                self.match.accept()
                self.view.scroll = 0
        else:
            command = {pg.K_f: "flip", pg.K_n: "new", pg.K_u: "undo", pg.K_d: "draw"}
            if key in command:
                self.action(command[key])

    def handle(self, event: pg.event.Event) -> None:
        if event.type == pg.QUIT:
            self.running = False
        elif event.type == pg.KEYDOWN:
            self.key(event.key)
        elif event.type == pg.WINDOWFOCUSLOST:
            self.stop_drag()
        elif event.type == pg.MOUSEWHEEL:
            if HISTORY.collidepoint(self.view.hover) and not (self.setup or self.match.confirm or self.match.promotion):
                maximum = max_scroll(len(self.match.moves))
                self.view.scroll = min(maximum, max(0, self.view.scroll + event.y))
        elif event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            point = self.logical_point(event.pos)
            self.view.hover = point
            if event.type == pg.MOUSEMOTION:
                if self.pressed and pg.Vector2(point).distance_to(self.down) > 5:
                    self.dragging = True
            elif event.type == pg.MOUSEBUTTONDOWN:
                if event.button == 1:
                    self.press(point)
                elif event.button == 3:
                    self.key(pg.K_ESCAPE)
            elif event.button == 1:
                self.release(point)

    def run(self) -> None:
        clock = pg.time.Clock()
        try:
            self.render()
            while self.running:
                events = pg.event.get()
                for event in events:
                    self.handle(event)
                if self.running and (self.update_bot() or events):
                    self.render()
                clock.tick(60)
        finally:
            self.stop_search()


def main() -> None:
    try:
        App().run()
    finally:
        pg.quit()
