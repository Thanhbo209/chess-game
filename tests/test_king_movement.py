from src.domain.pieces.chess_piece import Color
from src.domain.pieces.king import King
from src.domain.pieces.pawn import Pawn
from tests.movement_checks import MovementTestCase, SIDES


class TestKingMovement(MovementTestCase):
    def test_one_square_in_each_available_direction(self) -> None:
        cases = {
            "e4": "d3 d4 d5 e3 e5 f3 f4 f5",
            "a4": "a3 a5 b3 b4 b5",
            "a1": "a2 b1 b2",
            "h1": "g1 g2 h2",
            "a8": "a7 b7 b8",
            "h8": "g7 g8 h7",
        }
        for color in Color:
            for origin, expected in cases.items():
                with self.subTest(color=color, origin=origin):
                    self.assert_destinations(King(color), origin, expected)

    def test_can_capture_adjacent_enemies_but_cannot_land_on_allies(self) -> None:
        for color, enemy in SIDES:
            with self.subTest(color=color):
                self.assert_destinations(
                    King(color), "e4", "d3 d4 e3 e5 f3 f5",
                    {"d5": Pawn(color), "f4": Pawn(color),
                     "d4": Pawn(enemy), "f5": Pawn(enemy)},
                )

    def test_surrounded_by_allies_has_no_moves(self) -> None:
        for color in Color:
            with self.subTest(color=color):
                self.assert_destinations(
                    King(color), "a1", "", {s: Pawn(color) for s in ("a2", "b1", "b2")}
                )
