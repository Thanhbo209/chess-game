from dataclasses import dataclass

COLS = ("a", "b", "c", "d", "e", "f", "g", "h")

@dataclass(frozen=True)
class Position:
    row: int
    col: int

    def __post_init__(self) -> None:
        if (
            not isinstance(self.row, int)
            or isinstance(self.row, bool)
            or not isinstance(self.col, int)
            or isinstance(self.col, bool)
        ):
            raise TypeError("Row and column must be integers")

        if not (0 <= self.row <= 7) or not (0 <= self.col <= 7):
            raise ValueError("Row and column must be between 0 and 7")
        
    @property
    def pos(self) -> str:
        return f"{COLS[self.col]}{8 - self.row}"

    def __str__(self) -> str:
        return self.pos



if __name__ == "__main__":
    position = Position(1, 0)
    print(position.row)
    print(position.col)
    print(position.pos)
    print(position)