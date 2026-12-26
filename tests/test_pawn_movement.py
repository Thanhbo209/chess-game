from src.domain.pieces.chess_piece import Color
from src.domain.pieces.knight import Knight
from src.domain.pieces.pawn import Pawn
from tests.movement_checks import MovementTestCase, SIDES


class TestPawnMovement(MovementTestCase):
    def test_forward_moves_on_every_file_and_rank(self) -> None:
        # Expected destination ranks, indexed from rank 1 through rank 8.
        cases = {
            Color.WHITE: ("2", "34", "4", "5", "6", "7", "8", ""),
            Color.BLACK: ("", "1", "2", "3", "4", "5", "56", "7"),
        }
        for color, ranks in cases.items():
            for file in "abcdefgh":
                for rank, targets in enumerate(ranks, start=1):
                    origin = f"{file}{rank}"
                    with self.subTest(color=color, origin=origin):
                        expected = " ".join(file + target for target in targets)
                        self.assert_destinations(Pawn(color), origin, expected)

    def test_double_move_requires_both_squares_to_be_empty(self) -> None:
        for color, origin, near, far in (
            (Color.WHITE, "d2", "d3", "d4"),
            (Color.BLACK, "d7", "d6", "d5"),
        ):
            for blocker in Color:
                with self.subTest(color=color, blocker=blocker):
                    self.assert_destinations(
                        Pawn(color), origin, "", {near: Knight(blocker)}
                    )
                    self.assert_destinations(
                        Pawn(color), origin, near, {far: Knight(blocker)}
                    )

    def test_starting_pawn_can_have_two_pushes_and_two_captures(self) -> None:
        for color, enemy in SIDES:
            origin, near, far = ("e2", "3", "4") if color == Color.WHITE else ("e7", "6", "5")
            with self.subTest(color=color):
                self.assert_destinations(
                    Pawn(color), origin, f"e{near} e{far} d{near} f{near}",
                    {"d" + near: Knight(enemy), "f" + near: Knight(enemy)},
                )

    def test_blocked_forward_move_does_not_prevent_diagonal_captures(self) -> None:
        for color, enemy in SIDES:
            origin = "e4" if color == Color.WHITE else "e6"
            with self.subTest(color=color):
                self.assert_destinations(
                    Pawn(color), origin, "d5 f5",
                    {"d5": Knight(enemy), "e5": Knight(enemy), "f5": Knight(enemy)},
                )

    def test_only_enemy_on_forward_diagonal_can_be_captured(self) -> None:
        for color, enemy in SIDES:
            origin = "e4" if color == Color.WHITE else "e6"
            behind = "d3" if color == Color.WHITE else "d7"
            with self.subTest(color=color):
                self.assert_destinations(
                    Pawn(color), origin, "e5 f5",
                    {"d5": Knight(color), "f5": Knight(enemy), behind: Knight(enemy)},
                )

    def test_edge_files_do_not_wrap_and_last_rank_is_reachable(self) -> None:
        for color, enemy in SIDES:
            start, end = ("7", "8") if color == Color.WHITE else ("2", "1")
            for file, adjacent, opposite in (("a", "b", "h"), ("h", "g", "a")):
                with self.subTest(color=color, file=file):
                    self.assert_destinations(
                        Pawn(color), file + start, f"{file}{end} {adjacent}{end}",
                        {adjacent + end: Knight(enemy), opposite + end: Knight(enemy)},
                    )
