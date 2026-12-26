from dataclasses import dataclass

from src.domain.board.position import Position
from src.domain.pieces.chess_piece import Color, PieceType


@dataclass(frozen=True)
class Move:
    move_number: int
    color: Color
    piece_type: PieceType
    from_pos: Position
    to_pos: Position
    captured_piece_type: PieceType | None = None
