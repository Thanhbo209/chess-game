import unittest

from src.domain.games.game import Game, InvalidMoveError
from src.domain.games.move import GameStatus
from src.domain.games.move_validator import MoveValidator
from src.domain.pieces.bishop import Bishop
from src.domain.pieces.chess_piece import Color
from src.domain.pieces.king import King
from src.domain.pieces.knight import Knight
from src.domain.pieces.pawn import Pawn
from src.domain.pieces.queen import Queen
from src.domain.pieces.rook import Rook
from tests.movement_checks import SQUARES as SQ
from tests.game_helpers import board_with, play

WHITE, BLACK = Color.WHITE, Color.BLACK
CYCLE = "g1f3 g8f6 f3g1 f6g8"
THREEFOLD = GameStatus.DRAW_THREEFOLD_REPETITION
FIFTY = GameStatus.DRAW_FIFTY_MOVE


class TestGameEndings(unittest.TestCase):
    def test_fools_mate_ends_game_and_reset_clears_result(self) -> None:
        game = Game()
        play(game, "f2f3 e7e5 g2g4 d8h4")
        self.assertEqual(game.status, GameStatus.CHECKMATE)
        self.assertTrue(game.is_in_check())
        self.assertTrue(game.is_game_over)
        self.assertEqual(game.winner, BLACK)
        self.assertEqual(game.get_legal_moves(SQ["e1"]), [])
        history = game.history
        with self.assertRaises(InvalidMoveError):
            game.make_move(SQ["a2"], SQ["a3"])
        self.assertEqual(game.history, history)
        game.reset()
        self.assertEqual(game.status, GameStatus.IN_PROGRESS)
        self.assertIsNone(game.winner)

    def test_check_is_playable_and_can_be_blocked(self) -> None:
        game = Game()
        play(game, "e2e4 d7d5 f1b5")
        self.assertEqual(game.status, GameStatus.CHECK)
        self.assertFalse(game.is_game_over)
        play(game, "c7c6")
        self.assertEqual(game.status, GameStatus.IN_PROGRESS)

    def test_stalemate_is_a_draw_without_check(self) -> None:
        board = board_with(a8=King(BLACK), c6=King(WHITE), b5=Queen(WHITE))
        game = Game.from_position(board)
        play(game, "b5b6")
        self.assertFalse(game.is_in_check())
        self.assertEqual(game.status, GameStatus.STALEMATE)
        self.assertTrue(game.is_game_over)
        self.assertIsNone(game.winner)
        self.assertFalse(game.claimable_draws)

    def test_mate_takes_precedence_over_automatic_move_limit(self) -> None:
        board = board_with(a8=King(BLACK), c6=King(WHITE), b5=Queen(WHITE))
        game = Game.from_position(board, halfmove_clock=149)
        play(game, "b5b7")
        self.assertEqual(game.halfmove_clock, 150)
        self.assertEqual(game.status, GameStatus.CHECKMATE)
        self.assertEqual(game.winner, WHITE)

    def test_missing_king_cannot_be_treated_as_safe(self) -> None:
        board = board_with(a1=King(WHITE), g8=Knight(BLACK))
        with self.assertRaises(ValueError):
            Game.from_position(board)
        with self.assertRaises(ValueError):
            MoveValidator().is_in_check(board, BLACK)

    def test_insufficient_material(self) -> None:
        for extras in (
            {}, {"b1": Knight(WHITE)}, {"e6": Bishop(BLACK)},
            {"c1": Bishop(WHITE), "f8": Bishop(BLACK), "a3": Bishop(WHITE)},
        ):
            with self.subTest(extras=extras):
                game = Game.from_position(board_with(e1=King(WHITE), e8=King(BLACK), **extras))
                self.assertEqual(game.status, GameStatus.DRAW_INSUFFICIENT_MATERIAL)
                self.assertTrue(game.is_game_over)
                self.assertEqual(game.get_legal_moves(SQ["e1"]), [])

    def test_possible_mate_is_not_an_automatic_draw(self) -> None:
        for extras in (
            {"b1": Knight(WHITE), "g1": Knight(WHITE)},
            {"c1": Bishop(WHITE), "c8": Bishop(BLACK)},
            {"b1": Knight(WHITE), "c1": Bishop(WHITE)},
            {"a2": Pawn(WHITE)}, {"h8": Rook(BLACK)},
        ):
            with self.subTest(extras=extras):
                game = Game.from_position(board_with(e1=King(WHITE), e8=King(BLACK), **extras))
                self.assertFalse(game.is_game_over)

    def test_capture_of_last_pawn_leaves_bare_kings(self) -> None:
        game = Game.from_position(board_with(a1=King(WHITE), b2=Pawn(BLACK), h8=King(BLACK)))
        play(game, "a1b2")
        self.assertEqual(game.status, GameStatus.DRAW_INSUFFICIENT_MATERIAL)

    def test_draw_by_agreement_requires_both_players_to_have_moved(self) -> None:
        game = Game()
        play(game, "e2e4")
        with self.assertRaises(InvalidMoveError):
            game.agree_draw()
        play(game, "e7e5")
        game.agree_draw()
        self.assertEqual(game.status, GameStatus.DRAW_AGREEMENT)
        self.assertIsNone(game.winner)
        self.assertTrue(game.is_game_over)


class TestDrawClaims(unittest.TestCase):
    def test_initial_position_counts_toward_threefold_repetition(self) -> None:
        game = Game()
        play(game, CYCLE)
        self.assertFalse(game.claimable_draws)
        with self.assertRaises(InvalidMoveError):
            game.claim_draw(THREEFOLD)
        play(game, CYCLE)
        self.assertEqual(game.claimable_draws, {THREEFOLD})
        self.assertFalse(game.is_game_over)
        game.claim_draw(THREEFOLD)
        self.assertEqual(game.status, THREEFOLD)
        self.assertTrue(game.is_game_over)
        self.assertFalse(game.claimable_draws)
        with self.assertRaises(InvalidMoveError):
            game.make_move(SQ["e2"], SQ["e4"])

    def test_fivefold_repetition_is_automatic(self) -> None:
        game = Game()
        for _ in range(4):
            self.assertFalse(game.is_game_over)
            play(game, CYCLE)
        self.assertEqual(game.status, GameStatus.DRAW_FIVEFOLD_REPETITION)
        self.assertTrue(game.is_game_over)

    def test_announced_move_claim_does_not_play_the_move(self) -> None:
        game = Game()
        play(game, CYCLE + " g1f3 g8f6 f3g1")
        before = game.board.board
        history = game.history
        with self.assertRaises(InvalidMoveError):
            game.claim_draw(THREEFOLD, (SQ["f6"], SQ["h5"]))
        self.assertFalse(game.is_game_over)
        game.claim_draw(THREEFOLD, (SQ["f6"], SQ["g8"]))
        self.assertEqual(game.status, THREEFOLD)
        self.assertEqual(game.history, history)
        self.assertEqual(game.board.board, before)
        self.assertEqual(game.current_turn, BLACK)

    def test_castling_rights_distinguish_otherwise_identical_positions(self) -> None:
        board = board_with(e1=King(WHITE), h1=Rook(WHITE), e8=King(BLACK))
        game = Game.from_position(board, castling_rights={"WK"})
        cycle = "h1h2 e8e7 h2h1 e7e8"
        play(game, cycle)
        play(game, cycle)
        self.assertNotIn(THREEFOLD, game.claimable_draws)
        play(game, cycle)
        self.assertIn(THREEFOLD, game.claimable_draws)

    def test_only_legal_en_passant_changes_repetition(self) -> None:
        for pinned in (False, True):
            with self.subTest(pinned=pinned):
                board = board_with(
                    e1=King(WHITE), e5=Pawn(WHITE), d5=Pawn(BLACK), a8=King(BLACK),
                    g1=Knight(WHITE), g8=Knight(BLACK),
                )
                if pinned:
                    board.place_piece(SQ["e8"], Rook(BLACK))
                game = Game.from_position(board, en_passant_target=SQ["d6"])
                self.assertEqual(SQ["d6"] in game.get_legal_moves(SQ["e5"]), not pinned)
                play(game, CYCLE)
                play(game, CYCLE)
                self.assertEqual(THREEFOLD in game.claimable_draws, pinned)

    def test_fifty_moves_is_a_claim_at_100_halfmoves(self) -> None:
        board = board_with(e1=King(WHITE), h1=Rook(WHITE), e8=King(BLACK))
        game = Game.from_position(board, halfmove_clock=99)
        self.assertFalse(game.claimable_draws)
        play(game, "h1h2")
        self.assertEqual(game.claimable_draws, {FIFTY})
        self.assertFalse(game.is_game_over)
        game.claim_draw(FIFTY)
        self.assertEqual(game.status, FIFTY)
        self.assertTrue(game.is_game_over)

    def test_seventy_five_moves_ends_game_automatically(self) -> None:
        board = board_with(e1=King(WHITE), h1=Rook(WHITE), e8=King(BLACK))
        game = Game.from_position(board, halfmove_clock=149)
        play(game, "h1h2")
        self.assertEqual(game.status, GameStatus.DRAW_SEVENTY_FIVE_MOVE)
        self.assertTrue(game.is_game_over)

    def test_pawn_move_and_capture_reset_the_clock(self) -> None:
        for move in ("a2a3", "h1h5"):
            with self.subTest(move=move):
                board = board_with(
                    e1=King(WHITE), e8=King(BLACK), h1=Rook(WHITE), a2=Pawn(WHITE), h5=Knight(BLACK)
                )
                game = Game.from_position(board, halfmove_clock=149)
                play(game, move)
                self.assertEqual(game.halfmove_clock, 0)
                self.assertFalse(game.is_game_over)
                self.assertFalse(game.claimable_draws)

    def test_reset_clears_claims_clock_target_history_and_rights_changes(self) -> None:
        game = Game()
        play(game, CYCLE + " " + CYCLE)
        game.claim_draw(THREEFOLD)
        game.reset()
        play(game, CYCLE)
        self.assertFalse(game.claimable_draws)
        play(game, "h2h3 g8f6 h1h2 d7d5")
        self.assertEqual(game.en_passant_target, SQ["d6"])
        self.assertNotIn("WK", game.castling_rights)
        game.reset()
        self.assertEqual(game.castling_rights, {"WK", "WQ", "BK", "BQ"})
        self.assertEqual(game.halfmove_clock, 0)
        self.assertIsNone(game.en_passant_target)
        self.assertEqual(game.history, ())
        self.assertEqual(game.status, GameStatus.IN_PROGRESS)
