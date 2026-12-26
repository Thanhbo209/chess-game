from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum

ORTHOGONAL_DIRS = ((-1, 0), (1, 0), (0, -1), (0, 1))
DIAGONAL_DIRS = ((-1, -1), (-1, 1), (1, -1), (1, 1))
KNIGHT_OFFSETS = (
    (-2, -1), (-2, 1), (-1, -2), (-1, 2),
    (1, -2), (1, 2), (2, -1), (2, 1),
)
KING_OFFSETS = ORTHOGONAL_DIRS + DIAGONAL_DIRS

from typing import TYPE_CHECKING

from src.domain.board.position import Position

if TYPE_CHECKING:
    from src.domain.board.board import Board


class Color(Enum):
    WHITE = "white"
    BLACK = "black"

class PieceType(Enum):
    PAWN = "pawn"
    KNIGHT = "knight"
    BISHOP = "bishop"
    ROOK = "rook"
    QUEEN = "queen"
    KING = "king"

class ChessPiece(ABC):
    color: Color

    def __init__(self, color: Color) -> None:
        if not isinstance(color, Color):
            raise TypeError("color must be a Color enum member")
        self._color: Color = color

    @property
    def color(self) -> Color:
        return self._color

    @property
    @abstractmethod
    def piece_type(self) -> PieceType:
        pass

    @property
    def image_name(self) -> str:
        """Derives the PNG filename automatically from color and piece_type."""
        return f"{self.color.value}_{self.piece_type.value}.png"

    @abstractmethod
    def get_moves(self, position: Position, board: Board) -> list[Position]:
        """Return all valid target positions for this piece."""
        ...

    def _ray_moves(
        self, 
        position: Position, 
        board: Board, 
        directions: tuple[tuple[int, int], ...]
    ) -> list[Position]:
        moves: list[Position] = []

        for dr, dc in directions:
            row, col = position.row + dr, position.col + dc

            while 0 <= row < 8 and 0 <= col < 8:
                target = Position(row, col)
                occupant = board.get_piece(target)

                if occupant is None:
                    moves.append(target)
                else:
                    if occupant.color != self.color:
                        moves.append(target)
                    break

                row += dr
                col += dc
        return moves

    def _step_moves(
        self,
        position: Position,
        board: Board,
        offsets: tuple[tuple[int, int], ...],
    ) -> list[Position]:
        moves: list[Position] = []

        for dr, dc in offsets:
            row, col = position.row + dr, position.col + dc
            if 0 <= row < 8 and 0 <= col < 8:
                target = Position(row, col)
                occupant = board.get_piece(target)
                if occupant is None or occupant.color != self.color:
                    moves.append(target)
        return moves
