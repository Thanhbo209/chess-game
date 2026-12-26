from typing import ClassVar

from ..pieces.bishop import Bishop
from ..pieces.chess_piece import ChessPiece, Color, PieceType
from ..pieces.king import King
from ..pieces.knight import Knight
from ..pieces.pawn import Pawn
from ..pieces.queen import Queen
from ..pieces.rook import Rook
from .position import Position


class Board:
    BACK_RANK: ClassVar[tuple[type[ChessPiece], ...]] = (
        Rook,
        Knight,
        Bishop,
        Queen,
        King,
        Bishop,
        Knight,
        Rook,
    )

    def __init__(self) -> None:
        self._board: list[list[ChessPiece | None]] = self._create_empty_board()

    @staticmethod
    def _create_empty_board() -> list[list[ChessPiece | None]]:
        return [[None for _ in range(8)] for _ in range(8)]

    @staticmethod
    def _validate_position(position: Position) -> None:
        if not isinstance(position, Position):
            raise TypeError("position must be an instance of Position")

    @property
    def board(self) -> list[list[ChessPiece | None]]:
        """Return a copy of the grid that shares the original piece objects."""
        return [row.copy() for row in self._board]

    def get_piece(self, position: Position) -> ChessPiece | None:
        self._validate_position(position)
        return self._board[position.row][position.col]

    def is_occupied(self, position: Position) -> bool:
        return self.get_piece(position) is not None

    def place_piece(self, position: Position, piece: ChessPiece) -> None:
        if not isinstance(piece, ChessPiece):
            raise TypeError("piece must be an instance of ChessPiece")

        existing_piece = self.get_piece(position)
        if existing_piece is not None:
            raise ValueError(
                f"This position is occupied by a {existing_piece.piece_type.value}"
            )

        self._board[position.row][position.col] = piece

    def remove_piece(self, position: Position) -> None:
        if self.get_piece(position) is None:
            raise ValueError("The position is empty!")

        self._board[position.row][position.col] = None

    def initialize_board(self) -> None:
        self._board = self._create_empty_board()

        sides = (
            (0, 1, Color.BLACK),
            (7, 6, Color.WHITE),
        )

        for back_row, pawn_row, color in sides:
            for col, piece_cls in enumerate(self.BACK_RANK):
                self.place_piece(Position(back_row, col), piece_cls(color))
                self.place_piece(Position(pawn_row, col), Pawn(color))

    def reset(self) -> None:
        self.initialize_board()

    def find_king(self, color: Color) -> Position | None:
        for row in range(8):
            for col in range(8):
                piece = self._board[row][col]
                if piece is not None and piece.color == color and piece.piece_type == PieceType.KING:
                    return Position(row, col)

        return None


if __name__ == "__main__":
    board = Board()
    board.initialize_board()
    print(board.board)
