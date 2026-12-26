from __future__ import annotations

from typing import TYPE_CHECKING

from src.domain.board.position import Position

if TYPE_CHECKING:
    from src.domain.board.board import Board
from .chess_piece import ChessPiece, Color, PieceType


class Pawn(ChessPiece):
    @property
    def piece_type(self) -> PieceType:
        return PieceType.PAWN

    def get_moves(self, position: Position, board: Board) -> list[Position]:
        direction = -1 if self.color == Color.WHITE else 1
        start_row = 6 if self.color == Color.WHITE else 1
        moves: list[Position] = []

        # Single forward step
        one_row = position.row + direction
        if 0 <= one_row < 8:
            one_step = Position(one_row, position.col)
            if board.get_piece(one_step) is None:
                moves.append(one_step)

                # Double forward step (requires both squares clear)
                two_row = position.row + 2 * direction
                if position.row == start_row and 0 <= two_row < 8:
                    two_step = Position(two_row, position.col)
                    if board.get_piece(two_step) is None:
                        moves.append(two_step)

        # Diagonal captures
        for dc in (-1, 1):
            cap_col = position.col + dc
            if 0 <= one_row < 8 and 0 <= cap_col < 8:
                target = Position(one_row, cap_col)
                occupant = board.get_piece(target)
                if occupant is not None and occupant.color != self.color:
                    moves.append(target)

        return moves