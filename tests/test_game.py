import unittest

from src.domain.board.board import Board
from src.domain.board.position import Position
from src.domain.games.game import Game, InvalidMoveError
from src.domain.pieces.chess_piece import Color, PieceType

BoardSignature = tuple[tuple[tuple[Color, PieceType] | None, ...], ...]

def board_signature(board: Board) -> BoardSignature:
    return tuple(
        tuple(
            None if piece is None else (piece.color, piece.piece_type)
            for piece in row
        )
        for row in board.board
    )

class TestChessGame(unittest.TestCase):
    def setUp(self) -> None:
        self.game = Game()

    @staticmethod
    def sq(notation: str) -> Position:
        cols = {"a": 0, "b": 1, "c": 2, "d": 3, "e": 4, "f": 5, "g": 6, "h": 7}
        col = cols[notation[0]]
        row = 8 - int(notation[1])
        return Position(row, col)

    def test_scenario_a_normal_gameplay(self) -> None:
        self.assertEqual(self.game.current_turn, Color.WHITE)

        self.game.make_move(self.sq("e2"), self.sq("e4"))
        self.assertEqual(self.game.current_turn, Color.BLACK)

        self.game.make_move(self.sq("e7"), self.sq("e5"))
        self.assertEqual(self.game.current_turn, Color.WHITE)

        self.game.make_move(self.sq("g1"), self.sq("f3"))
        self.assertEqual(self.game.current_turn, Color.BLACK)

        self.game.make_move(self.sq("b8"), self.sq("c6"))
        self.assertEqual(self.game.current_turn, Color.WHITE)
        self.assertEqual(len(self.game.history), 4)

    def test_scenario_b_invalid_moves_preserve_state(self) -> None:
        before_snapshot = board_signature(self.game.board)

        # Black moves first
        with self.assertRaises(InvalidMoveError):
            self.game.make_move(self.sq("e7"), self.sq("e5"))
        self.assertEqual(self.game.current_turn, Color.WHITE)

        # Empty square
        with self.assertRaises(InvalidMoveError):
            self.game.make_move(self.sq("e4"), self.sq("e5"))

        # Same square
        with self.assertRaises(InvalidMoveError):
            self.game.make_move(self.sq("e2"), self.sq("e2"))

        # Move onto friendly piece (e2 pawn onto d1/f1 or e1)
        with self.assertRaises(InvalidMoveError):
            self.game.make_move(self.sq("g1"), self.sq("e2"))

        # Outside board
        with self.assertRaises(TypeError):
            self.game.make_move(self.sq("e2"), "e9")  # type: ignore[arg-type]

        # White moves twice consecutively
        self.game.make_move(self.sq("e2"), self.sq("e4"))
        with self.assertRaises(InvalidMoveError):
            self.game.make_move(self.sq("d2"), self.sq("d4"))
        self.assertEqual(self.game.current_turn, Color.BLACK)
        self.assertEqual(len(self.game.history), 1)

        # Reset and verify initial state preserved
        self.game.reset()
        self.assertEqual(self.game.current_turn, Color.WHITE)
        self.assertEqual(self.game.history, ())
        self.assertEqual(board_signature(self.game.board), before_snapshot)

    def test_scenario_c_capture_updates_board_history_and_turn(self) -> None:
        self.game.make_move(self.sq("e2"), self.sq("e4"))
        self.game.make_move(self.sq("d7"), self.sq("d5"))
        record = self.game.make_move(self.sq("e4"), self.sq("d5"))

        self.assertIsNone(self.game.board.get_piece(self.sq("e4")))
        dest_piece = self.game.board.get_piece(self.sq("d5"))
        self.assertIsNotNone(dest_piece)
        self.assertEqual(dest_piece.color, Color.WHITE)  # type: ignore[union-attr]
        self.assertEqual(dest_piece.piece_type, PieceType.PAWN)  # type: ignore[union-attr]
        self.assertEqual(record.captured_piece_type, PieceType.PAWN)
        self.assertEqual(self.game.current_turn, Color.BLACK)

    def test_legal_move_queries_respect_turn_and_preserve_game_state(self) -> None:
        before = self.game.board.board
        self.assertEqual(self.game.get_legal_moves(self.sq("e7")), [])
        self.assertEqual(self.game.get_legal_moves(self.sq("e4")), [])
        self.assertCountEqual(
            self.game.get_legal_moves(self.sq("e2")), [self.sq("e3"), self.sq("e4")]
        )
        self.assertEqual(self.game.board.board, before)
        self.assertEqual(self.game.current_turn, Color.WHITE)
        self.assertEqual(self.game.history, ())

        self.game.make_move(self.sq("e2"), self.sq("e4"))
        self.assertEqual(self.game.get_legal_moves(self.sq("g1")), [])
        self.assertCountEqual(
            self.game.get_legal_moves(self.sq("e7")), [self.sq("e6"), self.sq("e5")]
        )

    def test_reject_ignored_check_then_allow_block(self) -> None:
        # The bishop on b5 checks the black king through c6 and d7.
        self.game.make_move(self.sq("e2"), self.sq("e4"))
        self.game.make_move(self.sq("d7"), self.sq("d5"))
        self.game.make_move(self.sq("f1"), self.sq("b5"))
        before = self.game.board.board
        blocking_pawn = self.game.board.get_piece(self.sq("c7"))
        history = self.game.history

        self.assertEqual(self.game.get_legal_moves(self.sq("a7")), [])
        self.assertEqual(self.game.get_legal_moves(self.sq("c7")), [self.sq("c6")])
        with self.assertRaises(InvalidMoveError):
            self.game.make_move(self.sq("a7"), self.sq("a6"))
        self.assertEqual(self.game.board.board, before)
        self.assertEqual(self.game.history, history)
        self.assertEqual(self.game.current_turn, Color.BLACK)

        record = self.game.make_move(self.sq("c7"), self.sq("c6"))
        self.assertEqual(self.game.history, history + (record,))
        self.assertEqual(record.move_number, 4)
        self.assertIsNone(record.captured_piece_type)
        self.assertEqual(self.game.current_turn, Color.WHITE)
        self.assertIsNone(self.game.board.get_piece(self.sq("c7")))
        self.assertIs(self.game.board.get_piece(self.sq("c6")), blocking_pawn)
