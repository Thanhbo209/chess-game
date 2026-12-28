"""Pygame event loop for game selection, local chess and bot play."""

import os
import sqlite3
import time
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_WINDOWS_DPI_AWARENESS", "permonitorv2")
import pygame as pg

from src.domain.ai.difficulty import DifficultyLevel
from src.domain.board.position import Position
from src.domain.games.game import InvalidMoveError
from src.domain.games.move import GameStatus
from src.domain.games.notation import from_fen
from src.domain.pieces.chess_piece import Color, PieceType
from src.storage.archive import Archive

from . import library
from . import theme as t
from .bot import BotTurn
from .layout import DEFAULT_SIZE, MIN_SIZE, Layout, enabled
from .match import LETTERS, PROMOTIONS, Match
from .setup import GameSetup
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
    def __init__(self, archive: Archive | None = None) -> None:
        pg.display.init()
        pg.font.init()
        width, height = pg.display.get_desktop_sizes()[0]
        factor = max(1.0, min(width / 1920, height / 1080) ** 0.8)
        size = tuple(max(low, min(round(target * factor), int(limit * 0.9)))
                     for low, target, limit in zip(MIN_SIZE, DEFAULT_SIZE, (width, height), strict=True))
        self.window = pg.Window("Chess  |  New game", size=size, resizable=True, allow_high_dpi=True)
        self.window.minimum_size = MIN_SIZE
        self.fullscreen = False
        self.view = View(self.window.get_surface())
        self.window.set_icon(self.view.assets.sprite(Color.WHITE, PieceType.KNIGHT, 48))
        self.review: library.Replay | None = None
        self.move_sound = load_move_sound()
        self.match = Match(on_move=self.play_move_sound)
        self.archive = archive if archive is not None else Archive()
        self.stats = self.archive.stats()
        self.last_saved: tuple[str, tuple[str, ...], GameStatus] | None = None
        self.library_page: int | None = None
        self.replay: library.Replay | None = None
        self.notice = ""
        self.notice_until = 0.0
        self.next_redraw = 0.0
        self.retry_at = 0.0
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

    @property
    def layout(self) -> Layout:
        return self.view.layout

    def resize(self) -> None:
        before = self.layout
        self.view.resize(self.window.get_surface())
        if self.layout is not before:
            self.stop_drag()
            self.follow_history()

    def toggle_fullscreen(self) -> None:
        if self.fullscreen:
            self.window.set_windowed()
        else:
            self.window.set_fullscreen(desktop=True)
        self.fullscreen = not self.fullscreen
        self.resize()

    def pixel_point(self, point: tuple[int, int]) -> tuple[int, int]:
        # SDL can report pointer coordinates in points on a high-DPI display.
        w, h = self.window.size
        width, height = self.layout.size
        return point[0] * width // max(1, w), point[1] * height // max(1, h)

    def render(self) -> None:
        if self.replay:
            self.view.replay(self.replay, self.stats)
        elif self.library_page is not None:
            library.draw_library(self.view, self.archive, self.library_page, self.stats)
        elif self.setup:
            self.view.selection(self.setup, self.stats)
        else:
            self.view.draw(self.match, self.stats, self.dragging, self.review)
        if self.notice:
            p = self.layout.px
            toast = pg.Rect(0, 0, min(p(480), self.layout.board.w), p(42))
            toast.midbottom = self.layout.board.centerx, self.layout.board.bottom - p(16)
            self.view.box(toast, t.CARD, t.BUTTON, t.LINE)
            self.view.text(self.notice, *toast.center, t.BODY, bold=True, anchor="center",
                           limit=toast.w - p(12))
        self.window.flip()

    def follow_history(self) -> None:
        line = self.replay or self.review
        self.view.scroll = 0
        if line:
            offset = int(line.line.start.split()[1] == "b")
            maximum = self.layout.max_scroll(len(line.line.moves) + offset)
            start = max(0, (line.ply + offset - 1) // 2 - self.layout.rows // 2)
            self.view.scroll = max(0, maximum - start)

    def navigate(self, action: str) -> None:
        if self.replay:
            self.replay.command(action)
        elif self.match.moves:
            self.match.cancel()
            if self.review is None:
                if action in ("Next", "Last"):
                    return
                self.review = library.Replay(self.match.record())
                self.review.command("Last")
            self.review.command(action)
            if self.review.ply == len(self.match.moves):
                self.review = None
        self.follow_history()

    def restart(self) -> None:
        match = self.match
        self.pause()
        self.review = None
        self.match = Match(self.play_move_sound, bottom=match.bottom, rated=match.rated,
                           difficulty=match.preset.level if match.preset else None,
                           control=match.clock.control, game=from_fen(match.game.starting_fen))
        self.match.source = match.source
        self.view.scroll = 0

    def accept(self) -> None:
        if self.match.confirm == "restart" and not self.match.tick():
            self.restart()
        else:
            self.match.accept()
        self.view.scroll = 0

    def notify(self, message: str) -> None:
        self.notice = message
        self.notice_until = time.monotonic() + 2.5

    def save(self, *, force: bool = False) -> None:
        match = self.match
        key = match.game_id, tuple(match.moves), match.status
        if not force and (key == self.last_saved or time.monotonic() < self.retry_at):
            return
        if (not match.moves and not match.status.is_game_over and match.source == "local"
                and not match.clock.base and (not self.last_saved or self.last_saved[0] != match.game_id)):
            return
        try:
            match.delta = self.archive.save(match.record())
            self.stats = self.archive.stats()
            self.last_saved = key
            self.retry_at = 0
        except sqlite3.Error:
            self.notify("Could not save game. Check disk space and permissions.")
            self.retry_at = time.monotonic() + 5

    def pause(self) -> None:
        self.stop_search()
        self.stop_drag()
        self.match.pause()
        self.save(force=True)

    def open_library(self) -> None:
        if self.library_page is None and not self.setup:
            self.pause()
        self.review = None
        self.library_page = 0
        self.replay = None

    def back(self) -> None:
        if self.replay:
            self.replay = None
            self.view.scroll = 0
        else:
            self.library_page = None
            if not self.setup:
                self.match.resume()

    def import_text(self, text: str) -> None:
        try:
            record = library.import_record(text)
            replay = library.Replay(record)
            self.open_library()
            self.archive.save(record)
            self.replay = replay
            self.follow_history()
            self.notice = ""
        except (ValueError, IndexError, KeyError, AssertionError):
            self.notify("Use a valid FEN position or one standard chess PGN.")
        except sqlite3.Error:
            self.notify("Could not save imported game.")

    def paste(self) -> None:
        try:
            self.import_text(pg.scrap.get_text() or "")
        except pg.error:
            self.notify("Clipboard unavailable. Drop a .fen or .pgn file instead.")

    def copy(self, *, pgn: bool) -> None:
        if self.replay:
            text = self.replay.record.pgn if pgn else self.replay.frame.game.to_fen()
        elif self.setup or self.library_page is not None:
            return
        else:
            position = self.review.frame if self.review else self.match
            text = self.match.pgn() if pgn else position.game.to_fen()
        try:
            pg.scrap.put_text(text)
            self.notify("Game copied as PGN" if pgn else "Position copied as FEN")
        except pg.error:
            self.notify("Clipboard unavailable.")

    def resume_replay(self) -> None:
        if self.replay and self.replay.resumable:
            self.match = self.replay.resume(self.play_move_sound)
            self.view.scroll = 0
            self.replay = self.library_page = self.setup = None
            self.set_caption()

    def library_click(self, point: tuple[int, int]) -> None:
        if self.replay:
            for action, rect in self.layout.playback.items():
                if rect.collidepoint(point):
                    self.navigate(action)
            if self.layout.resume.collidepoint(point):
                self.resume_replay()
            elif self.layout.return_button.collidepoint(point):
                self.back()
            return
        assert self.library_page is not None
        size = len(self.layout.slots)
        rows = self.archive.recent(self.library_page * size, size + 1)
        if self.layout.exit.collidepoint(point):
            self.back()
        elif self.layout.paste.collidepoint(point):
            self.paste()
        elif self.layout.newer.collidepoint(point) and self.library_page:
            self.library_page -= 1
        elif self.layout.older.collidepoint(point) and len(rows) > size:
            self.library_page += 1
        else:
            for row, rect in zip(rows, self.layout.slots, strict=False):
                if rect.collidepoint(point):
                    self.replay = library.Replay(self.archive.load(row["id"]))
                    self.follow_history()
                    break

    def stop_drag(self) -> None:
        self.view.pressed = None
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
        if self.setup or self.library_page is not None or match.confirm:
            return False
        if not match.bot_turn or match.bot_failed or not match.preset:
            return False
        try:
            if self.search is None:
                self.search = BotTurn(match.game, match.preset.level)
                return False
            move = self.search.poll()
            if move is None:
                return False
            self.review = None
            match.play_bot_move(move)
            self.view.scroll = 0
        except (OSError, EOFError, RuntimeError, InvalidMoveError):
            match.bot_failed = True
        self.stop_search()
        return True

    def open_setup(self) -> None:
        self.pause()
        preset = self.match.preset
        side = self.match.player_order[1]
        if self.match.bot_color is not None:
            side = Color.WHITE if self.match.bot_color == Color.BLACK else Color.BLACK
        self.review = None
        self.setup = GameSetup(
            vs_bot=preset is not None,
            level=preset.level if preset else DifficultyLevel.EASY,
            side=side,
            resumable=True,
            control=self.match.clock.control,
            rated=self.match.rated,
        )
        self.window.title = "Chess  |  New game"

    def close_setup(self, *, start: bool) -> None:
        if not self.setup:
            return
        if start:
            self.match = Match(
                on_move=self.play_move_sound,
                difficulty=self.setup.level if self.setup.vs_bot else None,
                bottom=self.setup.choose_side(),
                control=self.setup.control,
                rated=self.setup.rated,
            )
            self.view.scroll = 0
        elif not self.setup.resumable:
            return
        self.setup = None
        self.match.resume()
        self.set_caption()

    def set_caption(self) -> None:
        mode = self.match.preset.name if self.match.preset else "Local play"
        self.window.title = f"Chess  |  {mode}"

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

    def finished_click(self, point: tuple[int, int]) -> None:
        if self.layout.again.collidepoint(point):
            self.restart()
        elif self.layout.review.collidepoint(point):
            self.open_library()
            self.replay = library.Replay(self.match.record())
            self.follow_history()

    def press(self, point: tuple[int, int]) -> None:
        self.stop_drag()
        self.view.pressed = point
        layout = self.layout
        if self.library_page is not None and not self.replay:
            self.library_click(point)
            return
        if not (self.setup or self.replay):
            if self.match.promotion:
                for kind, rect in layout.choices.items():
                    if rect.collidepoint(point):
                        self.match.promote(kind)
                return
            if self.match.confirm:
                if layout.cancel.collidepoint(point):
                    self.match.cancel()
                elif layout.accept.collidepoint(point):
                    self.accept()
                return
        if layout.fullscreen.collidepoint(point):
            self.toggle_fullscreen()
            return
        if layout.library.collidepoint(point):
            if self.replay:
                self.back()
            else:
                self.open_library()
            return
        if self.setup and not self.replay:
            if layout.start.collidepoint(point):
                self.close_setup(start=True)
            elif layout.paste_setup.collidepoint(point):
                self.paste()
            elif layout.back.collidepoint(point) and self.setup.resumable:
                self.close_setup(start=False)
            else:
                self.setup.click(point, layout)
            return
        if layout.copy_fen.collidepoint(point) or layout.copy_pgn.collidepoint(point):
            self.copy(pgn=layout.copy_pgn.collidepoint(point))
            return
        if self.replay:
            self.library_click(point)
            return
        for action, rect in layout.navigation.items():
            if rect.collidepoint(point):
                self.navigate(action)
                return
        if self.review:
            if layout.start.collidepoint(point):
                self.navigate("Last")
            elif layout.buttons["flip"].collidepoint(point):
                self.action("flip")
            elif self.match.status.is_game_over:
                self.finished_click(point)
            return
        if self.match.status.is_game_over:
            self.finished_click(point)
        elif layout.castle.collidepoint(point):
            if self.match.long_castle:
                self.match.castle_long()
                self.view.scroll = 0
            return
        elif layout.restart.collidepoint(point):
            self.action("restart")
            return
        elif layout.resign.collidepoint(point):
            self.action("resign")
            return
        for name, rect in layout.buttons.items():
            if rect.collidepoint(point):
                self.action(name)
                return

        pos = self.layout.square_at(point, self.match.flipped)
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
            pos = self.layout.square_at(point, self.match.flipped)
            if pos in self.match.targets:
                self.view.board.skip_slide = self.dragging
                self.match.select(pos)
                self.view.scroll = 0
            elif self.deselect and not self.dragging:
                self.match.cancel()
        self.stop_drag()

    def key(self, key: int) -> None:
        self.stop_drag()
        actions = {pg.K_HOME: "First", pg.K_LEFT: "Prev", pg.K_RIGHT: "Next", pg.K_END: "Last"}
        if key == pg.K_F11 or (self.fullscreen and key == pg.K_ESCAPE and not (
            self.match.confirm or self.match.promotion or self.review or self.replay
        )):
            self.toggle_fullscreen()
        elif self.library_page is not None:
            if key in (pg.K_ESCAPE, pg.K_l):
                self.back()
            elif self.replay:
                if key in actions:
                    self.navigate(actions[key])
                elif key == pg.K_SPACE:
                    self.navigate("Play")
                elif key == pg.K_RETURN:
                    self.resume_replay()
        elif key == pg.K_l and not (self.match.confirm or self.match.promotion):
            self.open_library()
        elif self.setup:
            if key in (pg.K_RETURN, pg.K_KP_ENTER):
                self.close_setup(start=True)
            elif key == pg.K_ESCAPE:
                self.close_setup(start=False)
            else:
                self.setup.key(key)
        elif key in actions and not (self.match.confirm or self.match.promotion):
            self.navigate(actions[key])
        elif self.review:
            if key in (pg.K_ESCAPE, pg.K_RETURN):
                self.navigate("Last")
            elif key == pg.K_f:
                self.action("flip")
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
                self.accept()
        elif key == pg.K_c:
            self.match.castle_long()
            self.view.scroll = 0
        else:
            command = {pg.K_f: "flip", pg.K_n: "new", pg.K_u: "undo", pg.K_d: "draw"}
            if key in command:
                self.action(command[key])

    def handle(self, event: pg.event.Event) -> None:
        if event.type in (pg.QUIT, pg.WINDOWCLOSE):
            self.running = False
        elif event.type in (pg.WINDOWRESIZED, pg.WINDOWSIZECHANGED, pg.WINDOWDISPLAYCHANGED,
                           pg.WINDOWMAXIMIZED, pg.WINDOWRESTORED):
            self.resize()
        elif event.type == pg.KEYDOWN:
            modifiers = getattr(event, "mod", 0)
            if modifiers & pg.KMOD_CTRL and event.key == pg.K_v:
                self.paste()
            elif modifiers & pg.KMOD_CTRL and event.key == pg.K_c:
                self.copy(pgn=bool(modifiers & pg.KMOD_SHIFT))
            else:
                self.key(event.key)
        elif event.type == pg.DROPFILE:
            path = Path(event.file)
            try:
                if path.suffix.lower() not in (".pgn", ".fen") or path.stat().st_size > 1_000_000:
                    raise ValueError
                self.import_text(path.read_text(encoding="utf-8-sig"))
            except (ValueError, OSError):
                self.notify("Drop one UTF-8 .fen or .pgn file up to 1 MB.")
        elif event.type == pg.WINDOWFOCUSLOST:
            self.stop_drag()
        elif event.type == pg.MOUSEWHEEL:
            if self.layout.history.collidepoint(self.view.hover) and (
                self.replay or (self.library_page is None and not (self.setup or self.match.confirm or self.match.promotion))
            ):
                line = self.replay or self.review
                count = len(line.line.moves) if line else len(self.match.moves)
                fen = line.line.start if line else self.match.game.starting_fen
                maximum = self.layout.max_scroll(count + (fen.split()[1] == "b"))
                self.view.scroll = min(maximum, max(0, self.view.scroll + event.y))
        elif event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            point = self.pixel_point(event.pos)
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

    def update(self) -> bool:
        now = time.monotonic()
        redraw = bool(self.notice and now >= self.notice_until)
        if redraw:
            self.notice = ""
        if self.library_page is not None:
            if self.replay and self.replay.tick():
                self.follow_history()
                return True
            return redraw
        if self.setup:
            return redraw
        if self.match.tick():
            self.review = None
            redraw = True
        if self.match.status.is_game_over:
            self.stop_search()
            self.stop_drag()
        elif self.match.clock.active and now >= self.next_redraw:
            redraw = True
            self.next_redraw = now + 0.1
        moved = self.update_bot()
        previous = self.last_saved
        self.save()
        if self.view.board.until:
            redraw = True
            if now >= self.view.board.until:
                self.view.board.until = 0
        return redraw or moved or previous != self.last_saved

    def run(self) -> None:
        clock = pg.time.Clock()
        try:
            self.render()
            while self.running:
                events = pg.event.get()
                for event in events:
                    self.handle(event)
                if self.running and (self.update() or events):
                    self.render()
                clock.tick(60)
        finally:
            if self.library_page is None and not self.setup:
                self.pause()
            self.stop_search()


def main() -> None:
    archive = Archive(Path.home() / ".local-chess" / "games.sqlite3")
    try:
        App(archive).run()
    finally:
        archive.close()
        pg.quit()
