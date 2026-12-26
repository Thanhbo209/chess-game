import unittest
from typing import ClassVar

from src.domain.board.board import Board
from src.domain.board.position import Position
from src.domain.pieces.chess_piece import Color
from src.domain.pieces.pawn import Pawn
from src.domain.pieces.queen import Queen


class TestQueenMovement(unittest.TestCase):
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
    def _expected_rays(origin: Position) -> set[tuple[int, int]]:
        coords: set[tuple[int, int]] = set()
        directions = (
            (-1, 0), (1, 0), (0, -1), (0, 1),
            (-1, -1), (-1, 1), (1, -1), (1, 1),
        )
        for dr, dc in directions:
            r, c = origin.row + dr, origin.col + dc
            while 0 <= r < 8 and 0 <= c < 8:
                coords.add((r, c))
                r += dr
                c += dc
        return coords

    def test_queen_on_empty_center_has_27_moves_for_both_colors(self) -> None:
        center = Position(4, 4)  # e4
        expected = self._expected_rays(center)

        for color in (Color.WHITE, Color.BLACK):
            with self.subTest(color=color):
                board = Board()
                queen = Queen(color)
                board.place_piece(center, queen)

                moves = queen.get_moves(center, board)
                self.assertEqual(len(moves), 27)
                self.assertEqual(self._move_coords(moves), expected)

    def test_queen_in_all_four_corners_has_21_moves_for_both_colors(self) -> None:
        for color in (Color.WHITE, Color.BLACK):
            for corner in self.CORNERS:
                with self.subTest(color=color, corner=corner):
                    board = Board()
                    queen = Queen(color)
                    board.place_piece(corner, queen)

                    moves = queen.get_moves(corner, board)
                    self.assertEqual(len(moves), 21)
                    self.assertEqual(
                        self._move_coords(moves),
                        self._expected_rays(corner),
                    )

    def test_queen_blockers_partition_orthogonal_and_diagonal_rays(self) -> None:
        center = Position(4, 4)  # e4

        for color in (Color.WHITE, Color.BLACK):
            enemy_color = Color.BLACK if color == Color.WHITE else Color.WHITE
            with self.subTest(color=color):
                board = Board()
                queen = Queen(color)
                board.place_piece(center, queen)
                # Orthogonal friendly blocker on e6; other rays stay open
                board.place_piece(Position(2, 4), Pawn(color))
                # Diagonal enemy capture on g6; h7 stays blocked
                board.place_piece(Position(2, 6), Pawn(enemy_color))

                coords = self._move_coords(queen.get_moves(center, board))
                # Blocked orthogonal ray
                self.assertIn((3, 4), coords)
                self.assertNotIn((2, 4), coords)
                self.assertNotIn((1, 4), coords)
                # Unrelated orthogonal ray unaffected
                self.assertIn((4, 0), coords)
                self.assertIn((4, 7), coords)
                # Diagonal capture & stop
                self.assertIn((3, 5), coords)
                self.assertIn((2, 6), coords)
                self.assertNotIn((1, 7), coords)

    def test_queen_does_not_mutate_board_or_pieces(self) -> None:
        center = Position(4, 4)
        queen = Queen(Color.WHITE)
        enemy = Pawn(Color.BLACK)
        self.board.place_piece(center, queen)
        self.board.place_piece(Position(4, 6), enemy)
        before = self.board.board

        moves = queen.get_moves(center, self.board)
        self._assert_no_duplicates(moves)

        self.assertEqual(self.board.board, before)
        self.assertIs(self.board.get_piece(Position(4, 6)), enemy)


if __name__ == "__main__":
    unittest.main()