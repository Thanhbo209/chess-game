"""Local game library and read-only, main-line replay."""

import time
from collections.abc import Callable
from uuid import uuid4

import pygame as pg

from src.domain.ai.difficulty import DIFFICULTY_PRESETS, DifficultyLevel
from src.domain.games.notation import GameLine, from_fen, read_pgn, result_of
from src.domain.pieces.chess_piece import Color
from src.storage.archive import Archive, SavedGame, Stats

from . import theme as t
from .graphics import Canvas, icon
from .layout import columns
from .match import Match


def import_record(text: str) -> SavedGame:
    """External files always enter the library as unrated, local games."""
    text = text.strip().lstrip("\ufeff")
    if not text or len(text) > 1_000_000:
        raise ValueError("Expected one FEN position or PGN game")
    if text.split()[0].count("/") == 7:
        game = from_fen(text)
        match = Match(game=game)
        match.source = "import"
        return match.record()
    line = read_pgn(text)
    result = line.result
    if result == "*":
        result = result_of(line.game_at(len(line.moves)))
    return SavedGame(uuid4().hex, text, result, "IMPORTED", "", "white", False, "Untimed",
                     [], (0, 0), len(line.moves), "import")


class Replay:
    def __init__(self, record: SavedGame) -> None:
        self.record = record
        self.line: GameLine = read_pgn(record.pgn)
        self.playing = False
        self.next_step = 0.0
        self.seek(0)

    @property
    def resumable(self) -> bool:
        return self.record.result == "*"

    def seek(self, ply: int) -> None:
        self.ply = min(len(self.line.moves), max(0, ply))
        self.frame = Match(game=self.line.game_at(self.ply), bottom=Color(self.record.human))
        self.frame.moves = list(self.line.san[:self.ply])
        if self.ply == len(self.line.moves):
            self.playing = False

    def command(self, action: str) -> None:
        if action == "Play":
            if self.ply == len(self.line.moves):
                self.seek(0)
            self.playing = not self.playing and bool(self.line.moves)
            self.next_step = time.monotonic() + 0.75
        else:
            self.playing = False
            self.seek({"First": 0, "Prev": self.ply - 1, "Next": self.ply + 1,
                       "Last": len(self.line.moves)}[action])

    def tick(self) -> bool:
        if not self.playing or time.monotonic() < self.next_step:
            return False
        self.seek(self.ply + 1)
        self.next_step = time.monotonic() + 0.75
        return True

    def resume(self, on_move: Callable[[], None]) -> Match:
        if not self.resumable:
            raise ValueError("Finished games are read-only")
        record = self.record
        match = Match(
            on_move, game=self.line.game_at(len(self.line.moves)),
            bottom=Color(record.human), control=record.control, rated=record.rated,
            difficulty=DifficultyLevel(record.level) if record.level else None,
        )
        match.game_id = record.game_id
        match.source = record.source
        if record.source == "local":
            match.played = self.line.played
        match.moves = list(self.line.san)
        match.times = record.times or [(0.0, 0.0)] * (len(match.moves) + 1)
        match.clock.restore(record.remaining)
        match.resume()
        return match


def draw_library(canvas: Canvas, archive: Archive, page: int, stats: Stats) -> None:
    layout, p = canvas.layout, canvas.px
    sheet = layout.sheet
    canvas.surface.fill(t.BG)
    canvas.text("Library & stats", sheet.x, layout.exit.centery, t.HEADING, bold=True)
    canvas.button(layout.paste, "Paste FEN / PGN", "import")
    canvas.button(layout.exit, "Back")
    summary = pg.Rect(sheet.x, sheet.y + p(60), sheet.w, p(96))
    canvas.box(summary, t.CARD, t.PANEL)
    rate = f"{stats.wins / stats.played:.0%}" if stats.played else "—"
    details = (
        ("Practice Elo", str(stats.rating), f"Peak {stats.peak}   ·   {stats.rated_games} rated"),
        ("Computer games", str(stats.played), f"{stats.wins} wins   {stats.draws} draws   {stats.losses} losses"),
        ("Win rate", rate, "Against the computer"),
        ("Local games", str(stats.local_games), "Completed on this device"),
    )
    for i, (rect, (title, value, note)) in enumerate(zip(columns(summary, 4, 0), details, strict=True)):
        x = rect.x + p(16)
        if i:
            pg.draw.line(canvas.surface, t.LINE, (rect.x, rect.y + p(16)), (rect.x, rect.bottom - p(16)))
        canvas.text(title, x, rect.y + p(19), t.META, t.SECONDARY)
        canvas.text(value, x, rect.centery, t.HEADING, t.GREEN_HOVER if i == 0 else t.TEXT, True)
        canvas.text(note, x, rect.bottom - p(18), 12, t.SECONDARY, limit=rect.w - p(24))
    count = len(layout.slots)
    rows = archive.recent(page * count, count + 1)
    if not rows:
        canvas.text("No saved games yet", *sheet.center, t.SECTION, bold=True, anchor="center")
        canvas.text("Play a move or import a FEN position or PGN game.", sheet.centerx,
                    sheet.centery + p(28), t.BODY, t.SECONDARY, anchor="center")
    for row, rect in zip(rows, layout.slots, strict=False):
        canvas.box(rect, canvas.fill(rect, flat=True), 0)
        pg.draw.line(canvas.surface, t.LINE, rect.bottomleft, rect.bottomright)
        name = "Imported" if row["source"] == "import" else "Local multiplayer"
        if row["level"]:
            name = DIFFICULTY_PRESETS[DifficultyLevel(row["level"])].name
        result = row["result"]
        if result == "*":
            result = "In progress"
        elif result == "1/2-1/2":
            result = "Draw"
        elif row["level"]:
            win = "1-0" if row["human"] == "white" else "0-1"
            result = "You won" if result == win else "You lost"
        rating = "Rated" if row["rated"] else "Casual"
        if row["elo_after"] is not None:
            rating = f"{row['elo_after']}  ({row['elo_after'] - row['elo_before']:+})"
        x, y = rect.x + p(16), rect.centery
        canvas.text(row["updated"][:16], x, y, t.META, t.SECONDARY)
        x += round(rect.w * 0.19)
        canvas.text(name, x, y - (p(9) if row["level"] else 0), t.BODY, bold=True)
        if row["level"]:
            canvas.text("You as " + row["human"].title(), x, y + p(10), 12, t.SECONDARY)
        for frac, text in ((0.4, row["control"]), (0.51, f"{row['plies']} ply"),
                           (0.62, result), (0.78, rating)):
            ink = t.GREEN_HOVER if text == rating and row["rated"] else t.SECONDARY
            canvas.text(text, rect.x + round(rect.w * frac), y, t.META, t.TEXT if text == result else ink)
        arrow = icon("Next", t.SECONDARY, p(18))
        canvas.surface.blit(arrow, arrow.get_rect(center=(rect.right - p(24), y)))
    canvas.text("Select a game to review or resume. Drop a .pgn or .fen file to import.",
                sheet.x, layout.older.centery, t.META, t.SECONDARY)
    canvas.button(layout.newer, "Newer", active=page > 0)
    canvas.button(layout.older, "Older", active=len(rows) > count)
