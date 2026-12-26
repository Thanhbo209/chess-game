import unittest
from collections import Counter
from typing import ClassVar

from src.domain.board.board import Board
from src.domain.board.position import Position
from src.domain.pieces.bishop import Bishop
from src.domain.pieces.chess_piece import ChessPiece, Color, PieceType
from src.domain.pieces.king import King
from src.domain.pieces.knight import Knight
from src.domain.pieces.pawn import Pawn
from src.domain.pieces.queen import Queen
from src.domain.pieces.rook import Rook


class TestBoard(unittest.TestCase):
    EXPECTED_BACK_RANK: ClassVar[tuple[type[ChessPiece], ...]] = (
        Rook,
        Knight,
        Bishop,
        Queen,
        King,
        Bishop,
        Knight,
        Rook,
    )

    EXPECTED_COUNTS_PER_COLOR: ClassVar[dict[PieceType, int]] = {
        PieceType.PAWN: 8,
        PieceType.ROOK: 2,
        PieceType.KNIGHT: 2,
        PieceType.BISHOP: 2,
        PieceType.QUEEN: 1,
        PieceType.KING: 1,
    }

    def setUp(self) -> None:
        self.board = Board()

    # --- Board creation ---

    def test_board_has_64_squares(self) -> None:
        grid = self.board.board
        self.assertEqual(len(grid), 8)
        for row in grid:
            self.assertEqual(len(row), 8)

    def test_board_is_initially_empty(self) -> None:
        for row in range(8):
            for col in range(8):
                pos = Position(row, col)
                self.assertIsNone(self.board.get_piece(pos))
                self.assertFalse(self.board.is_occupied(pos))

    def test_board_instances_are_independent(self) -> None:
        other_board = Board()
        pos = Position(0, 0)
        self.board.place_piece(pos, Rook(Color.BLACK))

        self.assertTrue(self.board.is_occupied(pos))
        self.assertFalse(other_board.is_occupied(pos))

    # --- Placement and retrieval ---

    def test_place_and_retrieve_returns_original_instance(self) -> None:
        pos = Position(3, 4)
        queen = Queen(Color.WHITE)

        self.board.place_piece(pos, queen)
        retrieved = self.board.get_piece(pos)

        self.assertIs(retrieved, queen)

    def test_place_on_occupied_position_raises_value_error(self) -> None:
        pos = Position(0, 3)
        queen = Queen(Color.BLACK)
        self.board.place_piece(pos, queen)

        with self.assertRaises(ValueError):
            self.board.place_piece(pos, King(Color.WHITE))

        self.assertIs(self.board.get_piece(pos), queen)

    def test_invalid_piece_or_position_raises_type_error(self) -> None:
        valid_pos = Position(0, 0)
        valid_piece = Pawn(Color.WHITE)

        for bad_piece in (None, "pawn", 42, PieceType.PAWN):
            with self.subTest(bad_piece=bad_piece):  # noqa: SIM117
                with self.assertRaises(TypeError):
                    self.board.place_piece(valid_pos, bad_piece)  # type: ignore[arg-type]

        for bad_pos in (None, (0, 0), "a8", 0):
            with self.subTest(bad_pos=bad_pos):
                with self.assertRaises(TypeError):
                    self.board.place_piece(bad_pos, valid_piece)  # type: ignore[arg-type]
                with self.assertRaises(TypeError):
                    self.board.get_piece(bad_pos)  # type: ignore[arg-type]
                with self.assertRaises(TypeError):
                    self.board.is_occupied(bad_pos)  # type: ignore[arg-type]
                with self.assertRaises(TypeError):
                    self.board.remove_piece(bad_pos)  # type: ignore[arg-type]

    # --- Removal and occupancy ---

    def test_occupancy_before_and_after_placement_and_removal(self) -> None:
        pos = Position(4, 4)
        knight = Knight(Color.WHITE)

        self.assertFalse(self.board.is_occupied(pos))

        self.board.place_piece(pos, knight)
        self.assertTrue(self.board.is_occupied(pos))

        self.assertIsNone(self.board.remove_piece(pos))
        self.assertFalse(self.board.is_occupied(pos))
        self.assertIsNone(self.board.get_piece(pos))

        self.board.place_piece(pos, knight)
        self.assertIs(self.board.get_piece(pos), knight)

    def test_remove_from_empty_square_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            self.board.remove_piece(Position(2, 2))

    # --- Initialization and reset ---

    def test_standard_starting_configuration(self) -> None:
        self.board.initialize_board()

        for col, expected_cls in enumerate(self.EXPECTED_BACK_RANK):
            black_back = self.board.get_piece(Position(0, col))
            black_pawn = self.board.get_piece(Position(1, col))
            white_pawn = self.board.get_piece(Position(6, col))
            white_back = self.board.get_piece(Position(7, col))

            self.assertIsInstance(black_back, expected_cls)
            self.assertEqual(black_back.color, Color.BLACK)  # type: ignore[union-attr]

            self.assertIsInstance(black_pawn, Pawn)
            self.assertEqual(black_pawn.color, Color.BLACK)  # type: ignore[union-attr]

            self.assertIsInstance(white_pawn, Pawn)
            self.assertEqual(white_pawn.color, Color.WHITE)  # type: ignore[union-attr]

            self.assertIsInstance(white_back, expected_cls)
            self.assertEqual(white_back.color, Color.WHITE)  # type: ignore[union-attr]

        for row in range(2, 6):
            for col in range(8):
                self.assertIsNone(self.board.get_piece(Position(row, col)))

    def test_starting_piece_counts_by_color_and_type(self) -> None:
        self.board.initialize_board()

        pieces = [
            piece
            for row in self.board.board
            for piece in row
            if piece is not None
        ]

        white_pieces = [p for p in pieces if p.color == Color.WHITE]
        black_pieces = [p for p in pieces if p.color == Color.BLACK]

        self.assertEqual(len(white_pieces), 16)
        self.assertEqual(len(black_pieces), 16)
        self.assertEqual(
            Counter(p.piece_type for p in white_pieces),
            self.EXPECTED_COUNTS_PER_COLOR,
        )
        self.assertEqual(
            Counter(p.piece_type for p in black_pieces),
            self.EXPECTED_COUNTS_PER_COLOR,
        )

    def test_starting_pieces_are_independent_instances(self) -> None:
        self.board.initialize_board()
        pieces = [
            piece
            for row in self.board.board
            for piece in row
            if piece is not None
        ]
        unique_ids = {id(piece) for piece in pieces}
        self.assertEqual(len(unique_ids), 32)

    def test_reset_restores_modified_board_and_keeps_others_unchanged(self) -> None:
        other_board = Board()
        other_board.initialize_board()
        other_board.remove_piece(Position(0, 0))

        self.board.initialize_board()
        self.board.remove_piece(Position(7, 4))
        self.board.place_piece(Position(4, 4), Queen(Color.WHITE))

        self.board.reset()

        self.assertIsInstance(self.board.get_piece(Position(7, 4)), King)
        self.assertIsNone(self.board.get_piece(Position(4, 4)))
        self.assertIsNone(other_board.get_piece(Position(0, 0)))

    def test_repeated_initialization_produces_valid_starting_board(self) -> None:
        self.board.initialize_board()
        self.board.initialize_board()

        pieces = [
            piece
            for row in self.board.board
            for piece in row
            if piece is not None
        ]
        self.assertEqual(len(pieces), 32)

    # --- Encapsulation ---

    def test_external_modifications_cannot_corrupt_board(self) -> None:
        pos = Position(0, 0)
        rook = Rook(Color.BLACK)
        self.board.place_piece(pos, rook)
        snapshot = self.board.board
        self.assertIs(snapshot[0][0], rook)

        snapshot[0][0] = Queen(Color.WHITE)
        self.assertIs(self.board.get_piece(pos), rook)

        snapshot.clear()
        self.assertEqual(len(self.board.board), 8)
        self.assertIs(self.board.get_piece(pos), rook)


if __name__ == "__main__":
    unittest.main()
