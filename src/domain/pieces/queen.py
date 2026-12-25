from typing import TYPE_CHECKING

from .chess_piece import ChessPiece, PieceType

if TYPE_CHECKING:
    from ..board import Board
    from ..board.position import Position

class Queen(ChessPiece):
    @property
    def piece_type(self) -> PieceType:
        return PieceType.QUEEN

    def get_moves(self, position: "Position", board: "Board") -> list["Position"]:
        """Return all valid target positions for this piece."""
        raise NotImplementedError("Queen movement not implemented yet")