import unittest
from typing import ClassVar

from src.domain.board.position import Position
from src.domain.pieces.bishop import Bishop
from src.domain.pieces.chess_piece import ChessPiece, Color, PieceType
from src.domain.pieces.king import King
from src.domain.pieces.knight import Knight
from src.domain.pieces.pawn import Pawn
from src.domain.pieces.queen import Queen
from src.domain.pieces.rook import Rook


class TestChessPiece(unittest.TestCase):
    PIECE_SPECS: ClassVar[tuple[tuple[type[ChessPiece], PieceType, str], ...]] = (
        (Pawn, PieceType.PAWN, "pawn"),
        (Knight, PieceType.KNIGHT, "knight"),
        (Bishop, PieceType.BISHOP, "bishop"),
        (Rook, PieceType.ROOK, "rook"),
        (Queen, PieceType.QUEEN, "queen"),
        (King, PieceType.KING, "king"),
    )

    COLOR_PREFIXES: ClassVar[dict[Color, str]] = {
        Color.WHITE: "white",
        Color.BLACK: "black",
    }

    def test_cannot_instantiate_abstract_chess_piece(self) -> None:
        with self.assertRaises(TypeError):
            ChessPiece(Color.WHITE)  # type: ignore[abstract]

    def test_all_pieces_and_colors(self) -> None:
        for piece_cls, expected_type, expected_name in self.PIECE_SPECS:
            for color, expected_prefix in self.COLOR_PREFIXES.items():
                with self.subTest(piece=piece_cls.__name__, color=color):
                    piece = piece_cls(color)

                    self.assertIsInstance(piece, ChessPiece)
                    self.assertEqual(piece.color, color)
                    self.assertEqual(piece.piece_type, expected_type)
                    self.assertEqual(
                        piece.image_name, f"{expected_prefix}_{expected_name}.png"
                    )

    def test_invalid_color_raises_type_error(self) -> None:
        invalid_colors = ("white", "BLACK", 0, None, True)
        for bad_color in invalid_colors:
            with self.subTest(bad_color=bad_color):  # noqa: SIM117
                with self.assertRaises(TypeError):
                    King(bad_color)  # type: ignore[arg-type]

    def test_color_property_is_read_only(self) -> None:
        king = King(Color.WHITE)
        with self.assertRaises(AttributeError):
            king.color = Color.BLACK  # type: ignore[misc]

    def test_get_moves_raises_not_implemented_error(self) -> None:
        dummy_pos = Position(0, 0)
        for piece_cls, _, _ in self.PIECE_SPECS:
            with self.subTest(piece=piece_cls.__name__):
                piece = piece_cls(Color.WHITE)
                with self.assertRaises(NotImplementedError):
                    piece.get_moves(dummy_pos, board=None)  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()