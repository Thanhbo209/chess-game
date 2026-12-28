"""Regression tests for clocks, interchange, the local library and Practice Elo."""

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock

from src.domain.ai.chess_ai import MoveCandidate
from src.domain.ai.difficulty import DifficultyLevel
from src.domain.ai.evaluation import MATE_SCORE, evaluate_white_perspective
from src.domain.games.clock import ChessClock
from src.domain.games.game import Game, InvalidMoveError
from src.domain.games.move import GameStatus
from src.domain.games.notation import export_pgn, from_fen, read_pgn, result_of
from src.domain.pieces.chess_piece import Color, PieceType
from src.domain.rating.elo import EloPolicy
from src.storage.archive import Archive
from src.ui.library import Replay, import_record
from src.ui.match import Match
from tests.movement_checks import SQUARES as SQ
from tests.test_interface import play

CASTLES = "r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"
MATE = "1. f3 e5 2. g4 Qh4# 0-1"


class TestClock(unittest.TestCase):
    def test_increment_only_after_move_and_switch(self) -> None:
        now = Mock(return_value=0.0)
        clock = ChessClock("3+2", now)
        clock.start(Color.WHITE)
        now.return_value = 5.25
        self.assertFalse(clock.tick())
        self.assertEqual(clock.snapshot(), (174.75, 180))
        clock.finish_move(Color.WHITE)
        clock.start(Color.BLACK)
        now.return_value = 9.25
        clock.tick()
        self.assertEqual(clock.snapshot(), (176.75, 176))
        now.return_value = 200
        self.assertTrue(clock.tick())
        self.assertFalse(clock.tick())
        self.assertEqual(clock.snapshot(), (176.75, 0))

    def test_untimed_and_pause(self) -> None:
        match = Match()
        self.assertIsNone(match.clock.active)
        self.assertFalse(match.tick())
        match = Match(control="5+0")
        match.pause()
        remaining = match.clock.snapshot()
        match.tick()
        self.assertEqual(match.clock.snapshot(), remaining)
        match.resume()
        self.assertEqual(match.clock.active, Color.WHITE)

    def test_timeout_blocks_pending_move_and_stops_clock(self) -> None:
        match = Match(control="3+2")
        match.select(SQ["d2"])
        match.clock.now = lambda: match.clock.last + 180
        match.select(SQ["d4"])
        self.assertFalse(match.moves)
        self.assertEqual(match.status, GameStatus.TIMEOUT)
        self.assertEqual(match.game.winner, Color.BLACK)
        self.assertEqual(match.clock.snapshot(), (0, 180))
        self.assertIsNone(match.clock.active)
        self.assertIn('[Termination "time forfeit"]', match.pgn())
        self.assertEqual(read_pgn(match.pgn()).result, "0-1")
        with self.assertRaises(InvalidMoveError):
            match.game.make_move(SQ["d2"], SQ["d4"])

    def test_timeout_draw_against_bare_king(self) -> None:
        game = from_fen("7k/8/8/8/8/8/8/R3K3 w - - 0 1")
        game.flag_fall()
        self.assertEqual(game.status, GameStatus.DRAW_TIMEOUT)
        self.assertEqual(result_of(game), "1/2-1/2")
        self.assertEqual(evaluate_white_perspective(game), 0)

    def test_evaluator_uses_actual_winner_for_resignation_and_flag(self) -> None:
        game = Game()
        game.resign(Color.BLACK)
        self.assertEqual(evaluate_white_perspective(game), MATE_SCORE)
        game.reset()
        game.flag_fall()
        self.assertEqual(evaluate_white_perspective(game), -MATE_SCORE)

    def test_undo_restores_clock_pair(self) -> None:
        match = Match(control="3+2")
        play(match, "e2e4")
        times = match.clock.snapshot()
        play(match, "e7e5")
        match.undo()
        self.assertEqual(match.clock.snapshot(), times)
        self.assertEqual(match.clock.active, Color.BLACK)


class TestInterchange(unittest.TestCase):
    def test_fen_preserves_non_capturable_target_even_in_pgn(self) -> None:
        game = Game()
        game.make_move(SQ["e2"], SQ["e4"])
        fen = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"
        self.assertEqual(game.to_fen(), fen)
        self.assertEqual(read_pgn(export_pgn(from_fen(fen))).start, fen)

    def test_en_passant_and_move_counters(self) -> None:
        fen = "4k3/8/8/8/3pP3/8/8/4K3 b - e3 0 27"
        game = from_fen(fen)
        self.assertEqual(game.to_fen(), fen)
        move = game.make_move(SQ["d4"], SQ["e3"])
        self.assertTrue(move.is_en_passant)
        self.assertEqual(game.to_fen(), "4k3/8/8/8/8/4p3/8/4K3 w - - 0 28")
        pgn = export_pgn(game)
        self.assertIn("27... dxe3", pgn)
        self.assertEqual(read_pgn(pgn).game_at(1).to_fen(), game.to_fen())
        game.reset()
        self.assertEqual(game.to_fen(), Game().to_fen())

    def test_both_queenside_castles_and_replay(self) -> None:
        for turn, rank in (("w", "1"), ("b", "8")):
            with self.subTest(turn=turn):
                match = Match(game=from_fen(CASTLES.replace(" w ", f" {turn} ")))
                self.assertIsNotNone(match.long_castle)
                match.castle_long()
                self.assertEqual(match.moves, ["O-O-O"])
                self.assertEqual(match.game.board.get_piece(SQ["c" + rank]).piece_type, PieceType.KING)
                self.assertEqual(match.game.board.get_piece(SQ["d" + rank]).piece_type, PieceType.ROOK)
                self.assertIsNone(match.game.board.get_piece(SQ["a" + rank]))
                line = read_pgn(match.pgn())
                self.assertEqual(line.san, ("O-O-O",))
                self.assertEqual(line.game_at(1).to_fen(), match.game.to_fen())
                match.undo()
                self.assertEqual(match.game.to_fen(), line.start)
                self.assertIsNotNone(match.long_castle)

    def test_castle_unavailable_when_blocked_attacked_or_missing_rights(self) -> None:
        for game in (Game(), from_fen(CASTLES.replace("KQkq", "Kkq")),
                     from_fen("3rk3/8/8/8/8/8/8/R3K3 w Q - 0 1")):
            match = Match(game=game)
            self.assertIsNone(match.long_castle)
            match.castle_long()
            self.assertFalse(match.moves)

    def test_promotion_from_custom_start(self) -> None:
        game = from_fen("7k/P7/8/8/8/8/8/4K3 w - - 0 10")
        game.make_move(SQ["a7"], SQ["a8"], PieceType.KNIGHT)
        line = read_pgn(export_pgn(game))
        self.assertEqual(line.san, ("a8=N",))
        self.assertEqual(line.game_at(1).to_fen(), game.to_fen())
        self.assertEqual(line.result, "1/2-1/2")

    def test_mate_mainline_with_comments_and_variations(self) -> None:
        line = read_pgn("1. f3 {example} e5 (1... d5) 2. g4?? Qh4# 0-1")
        self.assertEqual(line.san, ("f3", "e5", "g4", "Qh4#"))
        self.assertEqual(line.game_at(4).status, GameStatus.CHECKMATE)
        self.assertEqual(line.game_at(0).to_fen(), Game().to_fen())
        with self.assertRaises(ValueError):
            line.game_at(5)

    def test_reject_invalid_positions_and_games(self) -> None:
        for text in ("", "hello", "[bad]", "1. e4 garbage", "1. e4 1-0 1... e5 *",
                     "8/8/8/8/8/8/8/8 w - - 0 1", CASTLES[:-1] + "0",
                     CASTLES.replace("KQkq", "QQ"), MATE + "\n\n" + MATE,
                     MATE.replace("0-1", "1-0")):
            with self.subTest(text=text), self.assertRaises(ValueError):
                import_record(text)


class TestEloAndLibrary(unittest.TestCase):
    def setUp(self) -> None:
        self.archive = Archive()
        self.addCleanup(self.archive.close)

    def test_elo_expected_score_and_k_boundary(self) -> None:
        policy = EloPolicy()
        self.assertGreater(policy.update(1000, 0, 1500, 1), policy.update(1000, 0, 600, 1))
        self.assertEqual(policy.update(1000, 0, 1000, 0.5), 1000)
        self.assertEqual(policy.update(1000, 0, 1200, 0.5), 1008)
        self.assertEqual(policy.update(1000, 19, 1000, 0), 984)
        self.assertEqual(policy.update(1000, 20, 1000, 0), 990)
        self.assertEqual(EloPolicy(provisional_k=40).update(1000, 0, 1000, 1), 1020)

    def test_rated_black_win_persisted_once_across_restarts(self) -> None:
        match = Match(difficulty=DifficultyLevel.MEDIUM, bottom=Color.BLACK, rated=True)
        match.game.resign(Color.WHITE)
        match.refresh()
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "games.sqlite3"
            for _ in range(2):
                db = Archive(path)
                try:
                    self.assertEqual(db.save(match.record()), 24)
                    self.assertEqual(db.stats().rating, 1024)
                    self.assertEqual(db.stats().peak, 1024)
                    self.assertEqual(db.stats().rated_games, 1)
                    self.assertEqual(db.stats().wins, 1)
                    self.assertEqual(len(db.recent()), 1)
                    self.assertEqual(db.recent()[0]["elo_before"], 1000)
                    self.assertEqual(db.load(match.game_id), match.record())
                finally:
                    db.close()

    def test_casual_loss_local_draw_and_import_excluded_from_elo(self) -> None:
        match = Match(difficulty=DifficultyLevel.HARD, bottom=Color.BLACK)
        match.confirm = "resign"
        match.accept()
        self.assertIsNone(self.archive.save(match.record()))
        local = Match(rated=True)
        self.assertFalse(local.rated)
        play(local, "e2e4 e7e5")
        local.confirm = "draw"
        local.accept()
        self.archive.save(local.record())
        imported = import_record(MATE)
        self.archive.save(imported)
        with self.assertRaises(ValueError):
            self.archive.save(replace(imported, rated=True, level="easy"))
        stats = self.archive.stats()
        self.assertEqual((stats.rating, stats.rated_games), (1000, 0))
        self.assertEqual((stats.losses, stats.played, stats.local_games), (1, 1, 1))

    def test_rated_resume_keeps_bot_side_clock_and_no_takebacks(self) -> None:
        match = Match(difficulty=DifficultyLevel.HARD, control="3+2", rated=True)
        play(match, "d2d4")
        match.pause()
        self.assertIsNone(self.archive.save(match.record()))
        self.assertEqual(self.archive.stats().played, 0)
        replay = Replay(self.archive.load(match.game_id))
        self.assertEqual(replay.ply, 0)
        resumed = replay.resume(Mock())
        self.assertTrue(resumed.bot_turn)
        self.assertTrue(resumed.rated)
        self.assertEqual(resumed.game_id, match.game_id)
        self.assertEqual(resumed.clock.snapshot(), match.clock.snapshot())
        self.assertEqual(resumed.clock.active, Color.BLACK)
        self.assertEqual(resumed.times, match.times)
        resumed.undo()
        self.assertEqual(resumed.moves, ["d4"])
        resumed.confirm = "resign"
        resumed.accept()
        self.assertLess(self.archive.save(resumed.record()), 0)
        self.assertEqual(self.archive.stats().losses, 1)
        self.assertEqual(len(self.archive.recent()), 1)

    def test_replay_controls_leave_original_and_rating_alone(self) -> None:
        replay = Replay(import_record(MATE))
        replay.command("Next")
        self.assertEqual(replay.ply, 1)
        replay.command("Last")
        self.assertEqual(replay.frame.status, GameStatus.CHECKMATE)
        replay.command("Prev")
        self.assertFalse(replay.frame.game.is_game_over)
        replay.command("First")
        replay.command("Play")
        replay.next_step = 0
        self.assertTrue(replay.tick())
        self.assertEqual(replay.ply, 1)
        self.assertFalse(replay.resumable)
        with self.assertRaises(ValueError):
            replay.resume(Mock())
        self.assertEqual(self.archive.stats().rating, 1000)

    def test_import_fen_continues_unrated_and_preserves_history(self) -> None:
        replay = Replay(import_record(CASTLES))
        match = replay.resume(Mock())
        match.castle_long()
        self.assertFalse(match.rated)
        self.assertEqual(match.source, "import")
        self.assertEqual(match.moves, ["O-O-O"])
        match.undo()
        self.assertEqual(match.game.to_fen(), CASTLES)

    def test_rated_draw_and_replay_cannot_score_twice(self) -> None:
        match = Match(difficulty=DifficultyLevel.MEDIUM, rated=True)
        for _ in range(2):
            play(match, "g1f3")
            match.play_bot_move(MoveCandidate(SQ["g8"], SQ["f6"]))
            play(match, "f3g1")
            match.play_bot_move(MoveCandidate(SQ["f6"], SQ["g8"]))
        match.confirm = "draw"
        match.accept()
        self.assertEqual(match.status, GameStatus.DRAW_THREEFOLD_REPETITION)
        self.assertEqual(self.archive.save(match.record()), 8)
        record = self.archive.load(match.game_id)
        self.assertFalse(Replay(record).resumable)
        self.archive.save(record)
        stats = self.archive.stats()
        self.assertEqual((stats.draws, stats.rated_games, stats.rating), (1, 1, 1008))
