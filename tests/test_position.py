import unittest
from dataclasses import FrozenInstanceError

from src.domain.board.position import Position


class TestPosition(unittest.TestCase):
    def test_valid_position(self) -> None:
        pos = Position(1, 2)
        self.assertEqual(pos.row, 1)
        self.assertEqual(pos.col, 2)
        self.assertEqual(pos.pos, "c7")
        self.assertEqual(str(pos), "c7")

    def test_minimum_coordinates(self) -> None:
        pos = Position(0, 0)
        self.assertEqual(pos.pos, "a8")
        self.assertEqual(str(pos), "a8")

    def test_maximum_coordinates(self) -> None:
        pos = Position(7, 7)
        self.assertEqual(pos.pos, "h1")
        self.assertEqual(str(pos), "h1")

    def test_out_of_bounds_raises_value_error(self) -> None:
        invalid_coords = [(-1, 0), (8, 0), (0, -1), (0, 8)]
        for row, col in invalid_coords:
            with self.subTest(row=row, col=col):  # noqa: SIM117
                with self.assertRaises(ValueError):
                    Position(row, col)

    def test_invalid_types_raise_type_error(self) -> None:
        invalid_inputs = [(1.5, 2), ("1", 2), (True, 2), (None, 2)]
        for row, col in invalid_inputs:
            with self.subTest(row=row, col=col):  # noqa: SIM117
                with self.assertRaises(TypeError):
                    Position(row, col)  # type: ignore[arg-type]

    def test_equality(self) -> None:
        pos1 = Position(3, 4)
        pos2 = Position(3, 4)
        diff_row = Position(4, 4)
        diff_col = Position(3, 5)

        self.assertEqual(pos1, pos2)
        self.assertNotEqual(pos1, diff_row)
        self.assertNotEqual(pos1, diff_col)
    
    def test_immutability(self) -> None:
        pos = Position(2, 3)

        with self.assertRaises(FrozenInstanceError):
            pos.row = 4  # type: ignore[misc]

        with self.assertRaises(FrozenInstanceError):
            pos.col = 4  # type: ignore[misc]

        with self.assertRaises((FrozenInstanceError, AttributeError)):
            pos.pos = "a1"  # type: ignore[misc]

if __name__ == "__main__":
    unittest.main()