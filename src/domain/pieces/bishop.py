from __future__ import annotations

from typing import TYPE_CHECKING

from src.domain.board.position import Position

if TYPE_CHECKING:
    from src.domain.board.board import Board
from .chess_piece import DIAGONAL_DIRS, ChessPiece, PieceType


class Bishop(ChessPiece):
    @property
    def piece_type(self) -> PieceType:
        return PieceType.BISHOP

    def get_moves(self, position: Position, board: Board) -> list[Position]:
        return self._ray_moves(position, board, DIAGONAL_DIRS)