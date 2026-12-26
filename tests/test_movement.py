"""Phase 2 integration checks for ordinary moves and captures."""

from src.domain.board.board import Board
from src.domain.pieces.bishop import Bishop
from src.domain.pieces.chess_piece import Color
from src.domain.pieces.king import King
from src.domain.pieces.knight import Knight
from src.domain.pieces.pawn import Pawn
from src.domain.pieces.queen import Queen
from src.domain.pieces.rook import Rook
from tests.movement_checks import MovementTestCase, SIDES, SQUARES


class TestMovement(MovementTestCase):
    def test_twenty_exact_opening_moves_per_side(self) -> None:
        board = Board()
        board.initialize_board()
        for color, pawn_rank, targets, knight_moves in (
            (Color.WHITE, "2", "34", ["b1a3", "b1c3", "g1f3", "g1h3"]),
            (Color.BLACK, "7", "65", ["b8a6", "b8c6", "g8f6", "g8h6"]),
        ):
            with self.subTest(color=color):
                expected = knight_moves + [
                    file + pawn_rank + file + rank
                    for file in "abcdefgh"
                    for rank in targets
                ]
                actual = []
                for square, origin in SQUARES.items():
                    piece = board.get_piece(origin)
                    if piece is not None and piece.color == color:
                        for target in self.checked_moves(board, origin):
                            actual.append(square + str(target))
                self.assertCountEqual(actual, expected)

    def test_empty_board_destinations_from_every_square(self) -> None:
        # Check distances independently of the engine's direction tables.
        for origin in SQUARES.values():
            expected = {Rook: [], Bishop: [], Queen: [], Knight: [], King: []}
            for target in SQUARES.values():
                if origin == target:
                    continue
                rows = abs(origin.row - target.row)
                cols = abs(origin.col - target.col)
                if rows == 0 or cols == 0:
                    expected[Rook].append(target)
                    expected[Queen].append(target)
                if rows == cols:
                    expected[Bishop].append(target)
                    expected[Queen].append(target)
                if sorted((rows, cols)) == [1, 2]:
                    expected[Knight].append(target)
                if max(rows, cols) == 1:
                    expected[King].append(target)

            for piece_cls, targets in expected.items():
                for color in Color:
                    with self.subTest(piece=piece_cls.__name__, color=color, origin=origin):
                        board = Board()
                        board.place_piece(origin, piece_cls(color))
                        self.assertCountEqual(self.checked_moves(board, origin), targets)

    def test_sliding_pieces_stop_at_the_first_piece_in_each_direction(self) -> None:
        # From a1, each path has two blockers. Only the nearer one matters.
        for color, enemy in SIDES:
            occupants = {
                "a3": Pawn(color), "a4": Pawn(enemy),
                "c1": Pawn(enemy), "d1": Pawn(enemy),
                "c3": Pawn(enemy), "d4": Pawn(color),
            }
            for piece_cls, expected in (
                (Rook, "a2 b1 c1"),
                (Bishop, "b2 c3"),
                (Queen, "a2 b1 c1 b2 c3"),
            ):
                with self.subTest(piece=piece_cls.__name__, color=color):
                    self.assert_destinations(piece_cls(color), "a1", expected, occupants)
