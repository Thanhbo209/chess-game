import unittest
from typing import ClassVar

from src.domain.board.board import Board
from src.domain.board.position import Position
from src.domain.pieces.bishop import Bishop
from src.domain.pieces.chess_piece import Color
from src.domain.pieces.pawn import Pawn


class TestBishopMovement(unittest.TestCase):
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

    @staticmethod
    def _expected_diagonals(origin: Position) -> set[tuple[int, int]]:
        coords: set[tuple[int, int]] = set()
        for dr in (-1, 1):
            for dc in (-1, 1):
                r, c = origin.row + dr, origin.col + dc
                while 0 <= r < 8 and 0 <= c < 8:
                    coords.add((r, c))
                    r += dr
                    c += dc
        return coords

    def test_bishop_on_empty_center_has_13_diagonal_moves_for_both_colors(self) -> None:
        center = Position(4, 4)  # e4
        expected = self._expected_diagonals(center)

        for color in (Color.WHITE, Color.BLACK):
            with self.subTest(color=color):
                board = Board()
                bishop = Bishop(color)
                board.place_piece(center, bishop)

                moves = bishop.get_moves(center, board)
                self.assertEqual(len(moves), 13)
                self.assertEqual(self._move_coords(moves), expected)

    def test_bishop_in_all_four_corners_has_7_moves_for_both_colors(self) -> None:
        for color in (Color.WHITE, Color.BLACK):
            for corner in self.CORNERS:
                with self.subTest(color=color, corner=corner):
                    board = Board()
                    bishop = Bishop(color)
                    board.place_piece(corner, bishop)

                    moves = bishop.get_moves(corner, board)
                    self.assertEqual(len(moves), 7)
                    self.assertEqual(
                        self._move_coords(moves),
                        self._expected_diagonals(corner),
                    )

    def test_bishop_stops_before_friendly_piece_for_both_colors(self) -> None:
        center = Position(4, 4)  # e4

        for color in (Color.WHITE, Color.BLACK):
            enemy_color = Color.BLACK if color == Color.WHITE else Color.WHITE
            with self.subTest(color=color):
                board = Board()
                bishop = Bishop(color)
                board.place_piece(center, bishop)
                board.place_piece(Position(2, 6), Pawn(color))       # g6 friendly
                board.place_piece(Position(6, 2), Pawn(color))       # c2 friendly
                board.place_piece(Position(2, 2), Pawn(enemy_color)) # c6 enemy

                coords = self._move_coords(bishop.get_moves(center, board))
                self.assertIn((3, 5), coords)
                self.assertNotIn((2, 6), coords)
                self.assertNotIn((1, 7), coords)

                self.assertIn((5, 3), coords)
                self.assertNotIn((6, 2), coords)
                self.assertNotIn((7, 1), coords)

                self.assertIn((3, 3), coords)
                self.assertIn((2, 2), coords)
                self.assertNotIn((1, 1), coords)

    def test_bishop_captures_enemy_and_stops_for_both_colors(self) -> None:
        center = Position(4, 4)  # e4

        for color in (Color.WHITE, Color.BLACK):
            enemy_color = Color.BLACK if color == Color.WHITE else Color.WHITE
            with self.subTest(color=color):
                board = Board()
                bishop = Bishop(color)
                board.place_piece(center, bishop)
                board.place_piece(Position(2, 6), Pawn(enemy_color))  # g6
                board.place_piece(Position(6, 6), Pawn(enemy_color))  # g2

                coords = self._move_coords(bishop.get_moves(center, board))
                self.assertIn((3, 5), coords)
                self.assertIn((2, 6), coords)
                self.assertNotIn((1, 7), coords)

                self.assertIn((5, 5), coords)
                self.assertIn((6, 6), coords)
                self.assertNotIn((7, 7), coords)

    def test_bishop_does_not_mutate_board_or_pieces(self) -> None:
        center = Position(4, 4)
        bishop = Bishop(Color.WHITE)
        enemy = Pawn(Color.BLACK)
        self.board.place_piece(center, bishop)
        self.board.place_piece(Position(2, 6), enemy)
        before = self.board.board

        moves = bishop.get_moves(center, self.board)
        self._assert_no_duplicates(moves)

        self.assertEqual(self.board.board, before)
        self.assertIs(self.board.get_piece(Position(2, 6)), enemy)


if __name__ == "__main__":
    unittest.main()