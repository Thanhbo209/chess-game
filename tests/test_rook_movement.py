import unittest
from typing import ClassVar

from src.domain.board.board import Board
from src.domain.board.position import Position
from src.domain.pieces.chess_piece import Color
from src.domain.pieces.pawn import Pawn
from src.domain.pieces.rook import Rook


class TestRookMovement(unittest.TestCase):
    CORNERS: ClassVar[tuple[Position, ...]] = (
        Position(0, 0),  # a8
        Position(0, 7),  # h8
        Position(7, 0),  # a1
        Position(7, 7),  # h1
    )

    def setUp(self) -> None:
        self.board = Board()

    def _assert_no_duplicates(self, moves: list[Position]) -> None:
        coords = [(pos.row, pos.col) for pos in moves]
        self.assertEqual(
            len(coords),
            len(set(coords)),
            f"Duplicate move positions detected: {coords}",
        )

    def _move_coords(self, moves: list[Position]) -> set[tuple[int, int]]:
        self._assert_no_duplicates(moves)
        return {(pos.row, pos.col) for pos in moves}

    def test_rook_on_empty_center_for_both_colors(self) -> None:
        center = Position(4, 4)  # e4
        expected = {
            (0, 4), (1, 4), (2, 4), (3, 4), (5, 4), (6, 4), (7, 4),
            (4, 0), (4, 1), (4, 2), (4, 3), (4, 5), (4, 6), (4, 7),
        }

        for color in (Color.WHITE, Color.BLACK):
            with self.subTest(color=color):
                board = Board()
                rook = Rook(color)
                board.place_piece(center, rook)

                moves = rook.get_moves(center, board)
                self.assertEqual(len(moves), 14)
                self.assertEqual(self._move_coords(moves), expected)

    def test_rook_in_all_four_corners_for_both_colors(self) -> None:
        for color in (Color.WHITE, Color.BLACK):
            for corner in self.CORNERS:
                with self.subTest(color=color, corner=corner):
                    board = Board()
                    rook = Rook(color)
                    board.place_piece(corner, rook)

                    expected = {
                        (r, corner.col) for r in range(8) if r != corner.row
                    } | {
                        (corner.row, c) for c in range(8) if c != corner.col
                    }

                    moves = rook.get_moves(corner, board)
                    self.assertEqual(len(moves), 14)
                    self.assertEqual(self._move_coords(moves), expected)

    def test_rook_stops_before_friendly_piece_for_both_colors(self) -> None:
        center = Position(4, 4)

        for color in (Color.WHITE, Color.BLACK):
            enemy_color = Color.BLACK if color == Color.WHITE else Color.WHITE
            with self.subTest(color=color):
                board = Board()
                rook = Rook(color)
                board.place_piece(center, rook)
                board.place_piece(Position(4, 6), Pawn(color))
                board.place_piece(Position(2, 4), Pawn(color))
                # Ensure a nearby enemy doesn't confuse color checks
                board.place_piece(Position(6, 4), Pawn(enemy_color))

                coords = self._move_coords(rook.get_moves(center, board))
                self.assertIn((4, 5), coords)
                self.assertNotIn((4, 6), coords)
                self.assertNotIn((4, 7), coords)

                self.assertIn((3, 4), coords)
                self.assertNotIn((2, 4), coords)
                self.assertNotIn((1, 4), coords)

    def test_rook_captures_enemy_and_stops_for_both_colors(self) -> None:
        center = Position(4, 4)

        for color in (Color.WHITE, Color.BLACK):
            enemy_color = Color.BLACK if color == Color.WHITE else Color.WHITE
            with self.subTest(color=color):
                board = Board()
                rook = Rook(color)
                board.place_piece(center, rook)
                board.place_piece(Position(4, 6), Pawn(enemy_color))
                board.place_piece(Position(6, 4), Pawn(enemy_color))

                coords = self._move_coords(rook.get_moves(center, board))
                self.assertIn((4, 5), coords)
                self.assertIn((4, 6), coords)
                self.assertNotIn((4, 7), coords)

                self.assertIn((5, 4), coords)
                self.assertIn((6, 4), coords)
                self.assertNotIn((7, 4), coords)

    def test_rook_does_not_mutate_board_or_pieces(self) -> None:
        center = Position(4, 4)
        rook = Rook(Color.WHITE)
        enemy = Pawn(Color.BLACK)
        self.board.place_piece(center, rook)
        self.board.place_piece(Position(4, 6), enemy)
        before = self.board.board

        moves = rook.get_moves(center, self.board)
        self._assert_no_duplicates(moves)

        self.assertEqual(self.board.board, before)
        self.assertIs(self.board.get_piece(Position(4, 6)), enemy)


if __name__ == "__main__":
    unittest.main()