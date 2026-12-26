from __future__ import annotations

from typing import TYPE_CHECKING

from src.domain.board.position import Position

if TYPE_CHECKING:
    from src.domain.board.board import Board
from .chess_piece import KING_OFFSETS, ChessPiece, PieceType


class King(ChessPiece):
    @property
    def piece_type(self) -> PieceType:
        return PieceType.KING

    def get_moves(self, position: Position, board: Board) -> list[Position]:
        return self._step_moves(position, board, KING_OFFSETS)