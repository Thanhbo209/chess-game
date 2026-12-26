"""Task 10 tests for king location, attacks, and legal moves."""

import unittest
from unittest.mock import patch

from src.domain.board.board import Board
from src.domain.games.move_validator import MoveValidator
from src.domain.pieces.bishop import Bishop
from src.domain.pieces.chess_piece import Color
from src.domain.pieces.king import King
from src.domain.pieces.knight import Knight
from src.domain.pieces.pawn import Pawn
from src.domain.pieces.queen import Queen
from src.domain.pieces.rook import Rook
from tests.game_helpers import board_with
from tests.movement_checks import SIDES, SQUARES

WHITE, BLACK = Color.WHITE, Color.BLACK


class TestKingLocation(unittest.TestCase):
    def test_find_king_tracks_moves_removal_and_reset(self) -> None:
        board = Board()
        self.assertIsNone(board.find_king(WHITE))
        board.initialize_board()
        for color, start, target in ((WHITE, "e1", "d3"), (BLACK, "e8", "f6")):
            with self.subTest(color=color):
                self.assertEqual(board.find_king(color), SQUARES[start])
                board.remove_piece(SQUARES[start])
                self.assertIsNone(board.find_king(color))
                board.place_piece(SQUARES[target], King(color))
                self.assertEqual(board.find_king(color), SQUARES[target])

        board.reset()
        self.assertEqual(board.find_king(WHITE), SQUARES["e1"])
        self.assertEqual(board.find_king(BLACK), SQUARES["e8"])


class TestSquareAttacks(unittest.TestCase):
    def setUp(self) -> None:
        self.validator = MoveValidator()

    def test_attacks_on_an_empty_board(self) -> None:
        board = Board()
        for color in Color:
            for target in SQUARES.values():
                self.assertFalse(self.validator.is_square_attacked(board, target, color))

    def test_exact_attacks_for_each_piece_and_color(self) -> None:
        straight = "a4 b4 c4 d4 f4 g4 h4 e1 e2 e3 e5 e6 e7 e8"
        diagonal = "b1 c2 d3 f5 g6 h7 a8 b7 c6 d5 f3 g2 h1"
        for color, enemy in SIDES:
            cases = (
                (Pawn(color), "d5 f5" if color == WHITE else "d3 f3"),
                (Knight(color), "c3 c5 d2 d6 f2 f6 g3 g5"),
                (King(color), "d3 d4 d5 e3 e5 f3 f4 f5"),
                (Rook(color), straight),
                (Bishop(color), diagonal),
                (Queen(color), straight + " " + diagonal),
            )
            for piece, expected in cases:
                with self.subTest(color=color, piece=piece.piece_type):
                    board = board_with(e4=piece)
                    before = board.board
                    attacked = {
                        name for name, pos in SQUARES.items()
                        if self.validator.is_square_attacked(board, pos, color)
                    }
                    self.assertEqual(attacked, set(expected.split()))
                    self.assertFalse(any(
                        self.validator.is_square_attacked(board, pos, enemy)
                        for pos in SQUARES.values()
                    ))
                    self.assertEqual(board.board, before)

    def test_edge_pawns_do_not_wrap_to_the_opposite_file(self) -> None:
        for color, origin, target in ((WHITE, "a7", "b8"), (BLACK, "h2", "g1")):
            with self.subTest(color=color):
                board = board_with(**{origin: Pawn(color)})
                attacked = [
                    name for name, pos in SQUARES.items()
                    if self.validator.is_square_attacked(board, pos, color)
                ]
                self.assertEqual(attacked, [target])

    def test_sliding_attacks_stop_at_first_piece_of_either_color(self) -> None:
        cases = (
            (Rook, "a4", "a8"), (Queen, "a4", "a8"),
            (Bishop, "d4", "h8"), (Queen, "d4", "h8"),
        )
        for kind, blocker, beyond in cases:
            for color in Color:
                with self.subTest(piece=kind, blocker=color, target=beyond):
                    board = board_with(a1=kind(WHITE))
                    board.place_piece(SQUARES[blocker], Knight(color))
                    self.assertTrue(self.validator.is_square_attacked(board, SQUARES[blocker], WHITE))
                    self.assertFalse(self.validator.is_square_attacked(board, SQUARES[beyond], WHITE))

    def test_pinned_knight_still_attacks_king_destination(self) -> None:
        board = board_with(e1=King(WHITE), e2=Knight(WHITE), e8=Rook(BLACK), g5=King(BLACK))
        self.assertEqual(self.validator.get_legal_moves(board, SQUARES["e2"]), [])
        self.assertTrue(self.validator.is_square_attacked(board, SQUARES["f4"], WHITE))
        self.assertFalse(self.validator.is_move_legal(board, SQUARES["g5"], SQUARES["f4"]))


class TestLegalMoves(unittest.TestCase):
    def setUp(self) -> None:
        self.validator = MoveValidator()

    def test_check_only_applies_to_the_attacked_king(self) -> None:
        for color, enemy in SIDES:
            with self.subTest(color=color):
                board = board_with(e1=King(color), a8=King(enemy), e8=Rook(enemy))
                self.assertTrue(self.validator.is_in_check(board, color))
                self.assertFalse(self.validator.is_in_check(board, enemy))
                board.place_piece(SQUARES["e2"], Pawn(color))
                self.assertFalse(self.validator.is_in_check(board, color))

    def test_basic_illegal_moves_are_rejected(self) -> None:
        board = Board()
        board.initialize_board()
        before = board.board
        self.assertEqual(self.validator.get_legal_moves(board, SQUARES["e4"]), [])
        for origin, target in (
            ("e4", "e5"),  # Empty origin
            ("e2", "e2"),  # Same square
            ("g1", "e2"),  # Friendly piece
            ("e2", "e5"),  # Invalid pawn movement
            ("a1", "a4"),  # Blocked rook
        ):
            with self.subTest(origin=origin, target=target):
                self.assertFalse(self.validator.is_move_legal(board, SQUARES[origin], SQUARES[target]))
                self.assertEqual(board.board, before)

    def test_enemy_king_is_attacked_but_cannot_be_captured(self) -> None:
        board = board_with(a1=King(WHITE), e2=Queen(WHITE), e8=King(BLACK))
        self.assertTrue(self.validator.is_in_check(board, BLACK))
        self.assertFalse(self.validator.is_move_legal(board, SQUARES["e2"], SQUARES["e8"]))
        self.assertNotIn(SQUARES["e8"], self.validator.get_legal_moves(board, SQUARES["e2"]))

    def test_pinned_rook_can_slide_along_pin_and_capture_attacker(self) -> None:
        for color, enemy in SIDES:
            with self.subTest(color=color):
                board = board_with(e1=King(color), e2=Rook(color), e8=Rook(enemy), a8=King(enemy))
                before = board.board
                moves = self.validator.get_legal_moves(board, SQUARES["e2"])
                self.assertCountEqual([str(pos) for pos in moves], "e3 e4 e5 e6 e7 e8".split())
                self.assertEqual(board.board, before)

    def test_check_can_be_blocked_escaped_or_attacker_captured(self) -> None:
        board = board_with(e1=King(WHITE), b5=Bishop(WHITE), e8=Rook(BLACK), a8=King(BLACK))
        self.assertTrue(self.validator.is_in_check(board, WHITE))
        self.assertTrue(self.validator.is_move_legal(board, SQUARES["e1"], SQUARES["d1"]))
        moves = self.validator.get_legal_moves(board, SQUARES["b5"])
        self.assertCountEqual(moves, [SQUARES["e2"], SQUARES["e8"]])

    def test_blocking_one_attack_is_insufficient_in_double_check(self) -> None:
        board = board_with(
            e1=King(WHITE), b5=Bishop(WHITE), a8=King(BLACK), e8=Rook(BLACK), b4=Bishop(BLACK)
        )
        self.assertEqual(self.validator.get_legal_moves(board, SQUARES["b5"]), [])
        self.assertTrue(self.validator.is_move_legal(board, SQUARES["e1"], SQUARES["f1"]))

    def test_king_cannot_step_next_to_enemy_king(self) -> None:
        board = board_with(e1=King(WHITE), e3=King(BLACK))
        moves = self.validator.get_legal_moves(board, SQUARES["e1"])
        self.assertCountEqual(moves, [SQUARES["d1"], SQUARES["f1"]])

    def test_king_can_stand_in_front_of_a_pawn_but_not_on_its_diagonals(self) -> None:
        board = board_with(e1=King(WHITE), e3=Pawn(BLACK), a8=King(BLACK))
        moves = self.validator.get_legal_moves(board, SQUARES["e1"])
        self.assertCountEqual(moves, [SQUARES["d1"], SQUARES["e2"], SQUARES["f1"]])

    def test_opening_has_twenty_legal_moves_for_each_color(self) -> None:
        board = Board()
        board.initialize_board()
        before = board.board
        for color in Color:
            with self.subTest(color=color):
                total = 0
                for origin in SQUARES.values():
                    piece = board.get_piece(origin)
                    if piece is not None and piece.color == color:
                        total += len(self.validator.get_legal_moves(board, origin))
                self.assertEqual(total, 20)
                self.assertEqual(board.board, before)

    def test_king_cannot_retreat_along_a_newly_exposed_attack(self) -> None:
        board = board_with(e2=King(WHITE), a8=King(BLACK), e8=Rook(BLACK))
        # The king itself currently blocks the rook's view of e1.
        self.assertFalse(self.validator.is_square_attacked(board, SQUARES["e1"], BLACK))
        self.assertFalse(self.validator.is_move_legal(board, SQUARES["e2"], SQUARES["e1"]))

    def test_king_capture_simulation_restores_both_pieces(self) -> None:
        for defended in (False, True):
            with self.subTest(defended=defended):
                king, pawn = King(WHITE), Pawn(BLACK)
                board = board_with(e1=king, e2=pawn, a8=King(BLACK))
                if defended:
                    board.place_piece(SQUARES["e8"], Rook(BLACK))
                before = board.board
                legal = self.validator.is_move_legal(board, SQUARES["e1"], SQUARES["e2"])
                self.assertEqual(legal, not defended)
                self.assertEqual(board.board, before)
                self.assertIs(board.get_piece(SQUARES["e1"]), king)
                self.assertIs(board.get_piece(SQUARES["e2"]), pawn)

    def test_simulation_restores_board_if_check_detection_raises(self) -> None:
        board = board_with(e1=King(WHITE), e2=Pawn(BLACK), a8=King(BLACK))
        before = board.board
        error = RuntimeError("check detection failed")
        with patch.object(self.validator, "is_in_check", side_effect=error):
            with self.assertRaisesRegex(RuntimeError, "check detection failed"):
                self.validator.is_move_legal(board, SQUARES["e1"], SQUARES["e2"])
        self.assertEqual(board.board, before)
