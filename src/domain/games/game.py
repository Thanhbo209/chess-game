from __future__ import annotations

from src.domain.board.board import Board
from src.domain.board.position import Position
from src.domain.pieces.chess_piece import ChessPiece, Color

from .move import Move


class InvalidMoveError(ValueError):
    """Raised when a requested move violates turn or movement rules."""

class Game:
    def __init__(self, board: Board | None = None) -> None:
        self._board: Board = board if board is not None else Board()
        self._current_turn: Color = Color.WHITE
        self._history: list[Move] = []
        self.start_game()

    @property
    def board(self) -> Board:
        return self._board

    @property
    def current_turn(self) -> Color:
        return self._current_turn

    @property
    def history(self) -> tuple[Move, ...]:
        return tuple(self._history)

    def reset(self) -> None:
        return self.start_game()

    def start_game(self) -> None:
        self._board.initialize_board()
        self._current_turn = Color.WHITE
        self._history.clear()

    def make_move(self, current_pos: Position, destination: Position) -> Move:
        if not isinstance(current_pos, Position) or not isinstance(destination, Position):
            raise TypeError("Current postion and destination must be Position instances") 

        if current_pos == destination:
            raise InvalidMoveError("Cannot move a piece to its current square")

        piece = self._board.get_piece(current_pos)
        if piece is None:
            raise InvalidMoveError(f"No piece at {current_pos}") 

        if piece.color != self._current_turn:
            raise InvalidMoveError(
                f"It is {self._current_turn.name}'s turn; cannot move {piece.color.name} piece"
            )

        target_piece = self._board.get_piece(destination)
        if target_piece is not None and target_piece.color == self._current_turn:
            raise InvalidMoveError(f"Cannot capture friendly piece at {destination}")

        legal_targets = piece.get_moves(current_pos, self._board)
        if destination not in legal_targets:
            raise InvalidMoveError(
                f"{piece.piece_type.name} cannot move from {current_pos} to {destination}"
            )

        record = self._commit_move(current_pos, destination, piece, target_piece)
        self._switch_turn()
        return record

    def _commit_move(
        self,
        current_pos: Position,
        destination: Position,
        current_piece: ChessPiece,
        target: ChessPiece | None
    ) -> Move:
        self._board.remove_piece(current_pos)
        if target is not None:
            self._board.remove_piece(destination)
        self._board.place_piece(destination, current_piece)

        record = Move(
            move_number=len(self._history) + 1,
            color=current_piece.color,
            piece_type=current_piece.piece_type,
            from_pos=current_pos,
            to_pos=destination,
            captured_piece_type=target.piece_type if target else None
        )
        self._history.append(record)
        return record

    def _switch_turn(self) -> None:
        self._current_turn = (
            Color.BLACK if self._current_turn == Color.WHITE else Color.WHITE
        )
