from src.domain.pieces.chess_piece import Color
from src.domain.pieces.knight import Knight
from src.domain.pieces.pawn import Pawn
from tests.movement_checks import MovementTestCase, SIDES


class TestKnightMovement(MovementTestCase):
    def test_exactly_one_jump_from_center_edges_and_corners(self) -> None:
        cases = {
            "e4": "c3 c5 d2 d6 f2 f6 g3 g5",
            "a4": "b2 b6 c3 c5",
            "b2": "a4 c4 d1 d3",
            "a1": "b3 c2",
            "h1": "f2 g3",
            "a8": "b6 c7",
            "h8": "f7 g6",
        }
        for color in Color:
            for origin, expected in cases.items():
                with self.subTest(color=color, origin=origin):
                    self.assert_destinations(Knight(color), origin, expected)

    def test_jumps_over_surrounding_pieces(self) -> None:
        for color in Color:
            with self.subTest(color=color):
                neighbors = "d3 d4 d5 e3 e5 f3 f4 f5"
                self.assert_destinations(
                    Knight(color), "e4", "c3 c5 d2 d6 f2 f6 g3 g5",
                    {square: Pawn(color) for square in neighbors.split()},
                )

    def test_only_the_landing_square_determines_a_capture(self) -> None:
        for color, enemy in SIDES:
            with self.subTest(color=color):
                self.assert_destinations(
                    Knight(color), "a1", "c2", {"b3": Pawn(color), "c2": Pawn(enemy)}
                )
                self.assert_destinations(
                    Knight(color), "a1", "", {"b3": Pawn(color), "c2": Pawn(color)}
                )
