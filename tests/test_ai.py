import random
import unittest

from src.domain.ai.chess_ai import MoveCandidate
from src.domain.ai.difficulty import DifficultyLevel
from src.domain.ai.evaluation import MATE_SCORE, evaluate_white_perspective
from src.domain.ai.factory import create_ai
from src.domain.ai.move_generator import clone_game, generate_candidate_moves
from src.domain.ai.strategies import MinimaxAI
from src.domain.games.game import Game
from src.domain.games.move import GameStatus
from src.domain.pieces.chess_piece import Color, PieceType
from src.domain.pieces.king import King
from src.domain.pieces.pawn import Pawn
from src.domain.pieces.queen import Queen
from src.domain.pieces.rook import Rook
from tests.game_helpers import board_with, play
from tests.movement_checks import SQUARES as SQ

WHITE, BLACK = Color.WHITE, Color.BLACK
CYCLE = "g1f3 g8f6 f3g1 f6g8"


class TestGameCloning(unittest.TestCase):
    def test_clone_preserves_position_and_can_capture_en_passant_independently(self) -> None:
        game = Game()
        play(game, "e2e4 a7a6 e4e5 d7d5")
        before = game.board.board
        clone = clone_game(game)
        self.assertIsNot(clone.board, game.board)
        for pos in SQ.values():
            original = game.board.get_piece(pos)
            copied = clone.board.get_piece(pos)
            if original is None:
                self.assertIsNone(copied)
            else:
                self.assertIsNot(original, copied)
                self.assertIsInstance(copied, type(original))
                self.assertEqual(copied.color, original.color)
        self.assertEqual(game.history, clone.history)
        self.assertEqual(clone.en_passant_target, SQ["d6"])
        play(clone, "e5d6")
        self.assertTrue(clone.history[-1].is_en_passant)
        self.assertIsNone(clone.board.get_piece(SQ["d5"]))
        self.assertEqual(game.board.board, before)
        self.assertEqual(game.en_passant_target, SQ["d6"])
        self.assertEqual(game.current_turn, WHITE)
        self.assertEqual(len(game.history), 4)

    def test_clone_keeps_partial_castling_rights_and_clock(self) -> None:
        game = Game()
        play(game, "h2h3 g8f6 h1h2")
        clone = clone_game(game)
        self.assertIsInstance(clone.castling_rights, frozenset)
        self.assertEqual(clone.castling_rights, {"WQ", "BK", "BQ"})
        self.assertEqual(clone.halfmove_clock, 2)
        self.assertEqual(clone.current_turn, BLACK)
        self.assertEqual(clone.status, GameStatus.IN_PROGRESS)
        play(clone, "f6g8")
        self.assertEqual(clone.halfmove_clock, 3)
        self.assertEqual(game.halfmove_clock, 2)

    def test_repetition_counts_survive_cloning_without_being_shared(self) -> None:
        game = Game()
        play(game, CYCLE)
        clone = clone_game(game)
        play(clone, CYCLE)
        self.assertIn(GameStatus.DRAW_THREEFOLD_REPETITION, clone.claimable_draws)
        self.assertFalse(game.claimable_draws)
        another = clone_game(clone)
        play(another, CYCLE)
        self.assertFalse(another.is_game_over)
        play(another, CYCLE)
        self.assertEqual(another.status, GameStatus.DRAW_FIVEFOLD_REPETITION)
        self.assertFalse(clone.is_game_over)
        clone.claim_draw(GameStatus.DRAW_THREEFOLD_REPETITION)
        self.assertEqual(clone_game(clone).status, GameStatus.DRAW_THREEFOLD_REPETITION)

    def test_clone_recalculates_checkmate_after_a_move(self) -> None:
        game = Game()
        play(game, "f2f3 e7e5 g2g4")
        clone = clone_game(game)
        play(clone, "d8h4")
        self.assertEqual(clone.status, GameStatus.CHECKMATE)
        self.assertEqual(evaluate_white_perspective(clone), -MATE_SCORE)
        self.assertEqual(game.status, GameStatus.IN_PROGRESS)


class TestChessAI(unittest.TestCase):
    def test_opening_candidates_are_unique_and_typed(self) -> None:
        moves = generate_candidate_moves(Game())
        self.assertEqual(len(moves), 20)
        self.assertEqual(len(set(moves)), 20)
        self.assertTrue(all(isinstance(move, MoveCandidate) for move in moves))

    def test_promotion_includes_four_distinct_choices(self) -> None:
        game = Game.from_position(board_with(e1=King(WHITE), e8=King(BLACK), a7=Pawn(WHITE)))
        promotions = [m for m in generate_candidate_moves(game) if m.origin == SQ["a7"]]
        choices = (PieceType.QUEEN, PieceType.ROOK, PieceType.BISHOP, PieceType.KNIGHT)
        self.assertCountEqual(promotions, [MoveCandidate(SQ["a7"], SQ["a8"], p) for p in choices])

    def test_move_ordering_recognizes_en_passant_on_an_empty_square(self) -> None:
        game = Game()
        play(game, "e2e4 a7a6 e4e5 d7d5")
        quiet = MoveCandidate(SQ["e5"], SQ["e6"])
        capture = MoveCandidate(SQ["e5"], SQ["d6"])
        bot = MinimaxAI(use_move_ordering=True)
        self.assertEqual(bot._ordered_moves(game, [quiet, capture]), [capture, quiet])

    def test_all_presets_choose_legal_moves_without_changing_the_game(self) -> None:
        opening = Game()
        checked = Game.from_position(board_with(e1=King(WHITE), e8=King(BLACK), e2=Rook(WHITE)), BLACK)
        self.assertTrue(checked.is_in_check())
        for game in (opening, checked):
            before = game.board.board
            history = game.history
            turn = game.current_turn
            status = game.status
            for level in DifficultyLevel:
                with self.subTest(turn=turn, level=level):
                    move = create_ai(level, random.Random(17)).choose_move(game)
                    if move is None:
                        self.fail("Bot returned no move in a playable position")
                    self.assertEqual(game.board.board, before)
                    self.assertEqual(game.history, history)
                    self.assertEqual(game.current_turn, turn)
                    self.assertEqual(game.status, status)
                    self.assertIn(move.destination, game.get_legal_moves(move.origin))

    def test_finished_games_have_no_ai_move(self) -> None:
        for square, expected in (("b7", GameStatus.CHECKMATE), ("b6", GameStatus.STALEMATE)):
            game = Game.from_position(
                board_with(a8=King(BLACK), c6=King(WHITE), **{square: Queen(WHITE)}), BLACK
            )
            self.assertEqual(game.status, expected)
            for level in DifficultyLevel:
                with self.subTest(level=level, result=expected):
                    self.assertIsNone(create_ai(level).choose_move(game))

    def test_greedy_captures_a_free_queen_for_either_color(self) -> None:
        for side, enemy in ((WHITE, BLACK), (BLACK, WHITE)):
            game = Game.from_position(
                board_with(a1=King(side), h8=King(enemy), d1=Rook(side), d5=Queen(enemy)), side
            )
            self.assertEqual(create_ai(DifficultyLevel.EASY).choose_move(game),
                             MoveCandidate(SQ["d1"], SQ["d5"]))

    def test_minimax_requires_positive_integer_depth(self) -> None:
        for depth in (0, -1, True):
            with self.subTest(depth=depth), self.assertRaises(ValueError):
                MinimaxAI(depth)

    def test_pruning_preserves_best_score_and_avoids_fools_mate(self) -> None:
        game = Game()
        play(game, "f2f3 e7e5")
        plain = MinimaxAI(depth=2, rng=random.Random(17))
        pruned = MinimaxAI(depth=2, use_alpha_beta=True, use_move_ordering=True,
                           rng=random.Random(17))
        for ai in (plain, pruned):
            move = ai.choose_move(game)
            if move is None:
                self.fail("Expected a legal move")
            self.assertNotEqual(move, MoveCandidate(SQ["g2"], SQ["g4"]))
            # Score the chosen move independently against every legal Black reply.
            child = game.clone()
            child.make_move(move.origin, move.destination, move.promotion)
            scores = []
            for reply in generate_candidate_moves(child):
                leaf = child.clone()
                leaf.make_move(reply.origin, reply.destination, reply.promotion)
                scores.append(evaluate_white_perspective(leaf))
            self.assertEqual(min(scores), 0.0)
        self.assertLess(pruned.nodes_visited, plain.nodes_visited)
