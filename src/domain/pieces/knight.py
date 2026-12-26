from __future__ import annotations

from typing import TYPE_CHECKING

from src.domain.board.position import Position

if TYPE_CHECKING:
    from src.domain.board.board import Board
from .chess_piece import KNIGHT_OFFSETS, ChessPiece, PieceType


class Knight(ChessPiece):
    @property
    def piece_type(self) -> PieceType:
        return PieceType.KNIGHT

    def get_moves(self, position: Position, board: Board) -> list[Position]:
        return self._step_moves(position, board, KNIGHT_OFFSETS)