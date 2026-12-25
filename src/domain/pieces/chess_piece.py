from abc import ABC, abstractmethod
from enum import Enum
from typing import TYPE_CHECKING

# Avoids circular imports if Board imports ChessPiece
if TYPE_CHECKING:
    from ..board import Board
    from ..board.position import Position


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
    def get_moves(self, position: "Position", board: "Board") -> list["Position"]:
        """Return all valid target positions for this piece."""
        ...