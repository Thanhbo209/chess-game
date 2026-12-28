"""SQLite game library. One player profile per database, with fixed bot ratings."""

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from src.domain.ai.difficulty import DIFFICULTY_PRESETS, DifficultyLevel
from src.domain.rating.elo import EloPolicy


@dataclass(frozen=True)
class SavedGame:
    game_id: str
    pgn: str
    result: str
    reason: str
    level: str
    human: str
    rated: bool
    control: str
    times: list[tuple[float, float]]
    remaining: tuple[float, float]
    plies: int
    source: str = "local"


@dataclass(frozen=True)
class Stats:
    rating: int
    peak: int
    rated_games: int
    wins: int
    draws: int
    losses: int
    local_games: int

    @property
    def played(self) -> int:
        return self.wins + self.draws + self.losses


class Archive:
    def __init__(self, path: Path | str = ":memory:", policy: EloPolicy | None = None) -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.policy = policy or EloPolicy()
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS games (
                id TEXT PRIMARY KEY, updated TEXT NOT NULL, pgn TEXT NOT NULL,
                result TEXT NOT NULL, reason TEXT NOT NULL, level TEXT NOT NULL,
                human TEXT NOT NULL, rated INTEGER NOT NULL, control TEXT NOT NULL,
                times TEXT NOT NULL, remaining TEXT NOT NULL, plies INTEGER NOT NULL,
                source TEXT NOT NULL, score REAL, elo_before INTEGER, elo_after INTEGER
            );
            CREATE TABLE IF NOT EXISTS profile (
                id INTEGER PRIMARY KEY CHECK (id=1), elo INTEGER, peak INTEGER, games INTEGER
            );
            INSERT OR IGNORE INTO profile VALUES(1, 1000, 1000, 0);
        """)

    def close(self) -> None:
        self.db.close()

    def save(self, record: SavedGame) -> int | None:
        """Atomically save a match and award its rated result at most once."""
        bot = DIFFICULTY_PRESETS[DifficultyLevel(record.level)] if record.level else None
        if record.rated and (bot is None or record.source != "local"):
            raise ValueError("Only locally played bot games can be rated")
        if record.result not in ("1-0", "0-1", "1/2-1/2", "*") or record.human not in ("white", "black"):
            raise ValueError("Invalid result or player side")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            old = self.db.execute("SELECT * FROM games WHERE id=?", (record.game_id,)).fetchone()
            if old and old["elo_after"] is not None:
                return old["elo_after"] - old["elo_before"]
            if old and (old["rated"], old["level"], old["human"], old["source"]) != (
                record.rated, record.level, record.human, record.source
            ):
                raise ValueError("A saved game's participants and rating mode cannot change")
            score = before = after = None
            if bot and record.result != "*":
                win = "1-0" if record.human == "white" else "0-1"
                score = 0.5 if record.result == "1/2-1/2" else float(record.result == win)
                if record.rated:
                    profile = self.db.execute("SELECT * FROM profile").fetchone()
                    before = profile["elo"]
                    after = self.policy.update(before, profile["games"], bot.rating, score)
                    self.db.execute("UPDATE profile SET elo=?, peak=max(peak,?), games=games+1",
                                    (after, after))
            self.db.execute("""
                INSERT OR REPLACE INTO games
                VALUES (?, strftime('%Y-%m-%d %H:%M:%f','now','localtime'), ?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (record.game_id, record.pgn, record.result, record.reason, record.level,
                  record.human, int(record.rated), record.control, json.dumps(record.times),
                  json.dumps(record.remaining), record.plies, record.source, score, before, after))
            return None if after is None else after - before

    def stats(self) -> Stats:
        profile = self.db.execute("SELECT * FROM profile").fetchone()
        totals = self.db.execute("""
            SELECT count(*) FILTER (WHERE score=1), count(*) FILTER (WHERE score=0.5),
                   count(*) FILTER (WHERE score=0), count(*) FILTER (WHERE level='')
            FROM games WHERE source='local' AND result != '*'
        """).fetchone()
        return Stats(profile["elo"], profile["peak"], profile["games"], *totals)

    def recent(self, offset: int = 0, limit: int = 8) -> list[sqlite3.Row]:
        return self.db.execute("""
            SELECT id,updated,result,reason,level,human,rated,control,plies,elo_before,elo_after,source
            FROM games ORDER BY updated DESC,rowid DESC LIMIT ? OFFSET ?
        """, (limit, offset)).fetchall()

    def load(self, game_id: str) -> SavedGame:
        row = self.db.execute("SELECT * FROM games WHERE id=?", (game_id,)).fetchone()
        if row is None:
            raise KeyError(game_id)
        return SavedGame(row["id"], row["pgn"], row["result"], row["reason"], row["level"],
                         row["human"], bool(row["rated"]), row["control"],
                         [(w, b) for w, b in json.loads(row["times"])],
                         tuple(json.loads(row["remaining"])), row["plies"], row["source"])
