from dataclasses import dataclass
from enum import Enum, auto

from src.domain.board.position import Position
from src.domain.pieces.chess_piece import Color, PieceType


class GameStatus(Enum):
    IN_PROGRESS = auto()
    CHECK = auto()
    CHECKMATE = auto()
    STALEMATE = auto()
    DRAW_INSUFFICIENT_MATERIAL = auto()
    DRAW_FIFTY_MOVE = auto()
    DRAW_THREEFOLD_REPETITION = auto()
    DRAW_SEVENTY_FIVE_MOVE = auto()
    DRAW_FIVEFOLD_REPETITION = auto()
    DRAW_AGREEMENT = auto()
    TIMEOUT = auto()
    DRAW_TIMEOUT = auto()
    RESIGNATION = auto()

    @property
    def is_game_over(self) -> bool:
        return self not in (GameStatus.IN_PROGRESS, GameStatus.CHECK)


@dataclass(frozen=True)
class Castle:
    """The king travels through the square where its rook will land."""

    right: str
    color: Color
    king_start: Position
    king_end: Position
    rook_start: Position
    rook_end: Position
    empty_squares: tuple[Position, ...]


def _castle(color: Color, kingside: bool) -> Castle:
    row = 7 if color == Color.WHITE else 0
    side = "K" if kingside else "Q"
    empty_cols = (5, 6) if kingside else (1, 2, 3)
    return Castle(
        right=color.name[0] + side,
        color=color,
        king_start=Position(row, 4),
        king_end=Position(row, 6 if kingside else 2),
        rook_start=Position(row, 7 if kingside else 0),
        rook_end=Position(row, 5 if kingside else 3),
        empty_squares=tuple(Position(row, col) for col in empty_cols),
    )


CASTLES = tuple(_castle(color, side) for color in Color for side in (True, False))
ALL_RIGHTS = frozenset(castle.right for castle in CASTLES)


@dataclass(frozen=True)
class Move:
    move_number: int
    color: Color
    piece_type: PieceType
    from_pos: Position
    to_pos: Position
    captured_piece_type: PieceType | None = None
    promotion_piece_type: PieceType | None = None
    is_castling: bool = False
    is_en_passant: bool = False
