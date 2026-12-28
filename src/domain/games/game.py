from __future__ import annotations

from collections import Counter
from collections.abc import Set  # noqa: PYI025
from copy import deepcopy

from src.domain.board.board import Board
from src.domain.board.position import Position
from src.domain.pieces.bishop import Bishop
from src.domain.pieces.chess_piece import ChessPiece, Color, PieceType
from src.domain.pieces.knight import Knight
from src.domain.pieces.queen import Queen
from src.domain.pieces.rook import Rook

from .move import ALL_RIGHTS, CASTLES, GameStatus, Move
from .move_validator import MoveValidator

PROMOTION_CLASSES: dict[PieceType, type[ChessPiece]] = {
    PieceType.QUEEN: Queen,
    PieceType.ROOK: Rook,
    PieceType.BISHOP: Bishop,
    PieceType.KNIGHT: Knight,
}

PositionKey = tuple[
    tuple[tuple[Color, PieceType] | None, ...], Color, frozenset[str], Position | None
]


class InvalidMoveError(ValueError):
    """Raised when a requested move violates turn or movement rules."""


class Game:
    def __init__(
        self,
        board: Board | None = None,
        validator: MoveValidator | None = None,
    ) -> None:
        self._board = board if board is not None else Board()
        self._validator = validator if validator is not None else MoveValidator()
        self._history: list[Move] = []
        self._position_counts: Counter[PositionKey] = Counter()
        self.start_game()

    def clone(self) -> Game:
        """Copy the current game, including its history and repetition counts."""
        return deepcopy(self)

    @classmethod
    def from_position(
        cls,
        board: Board,
        turn: Color = Color.WHITE,
        *,
        castling_rights: Set[str] = frozenset(),
        en_passant_target: Position | None = None,
        halfmove_clock: int = 0,
        fullmove_number: int = 1,
    ) -> Game:
        """Start a fresh history from a supplied position, e.g. an endgame puzzle."""
        if not isinstance(turn, Color) or not ALL_RIGHTS.issuperset(castling_rights):
            raise ValueError("Invalid turn or castling rights")
        if type(halfmove_clock) is not int or halfmove_clock < 0:
            raise ValueError("The halfmove clock must be a non-negative integer")
        if type(fullmove_number) is not int or fullmove_number < 1:
            raise ValueError("The fullmove number must be positive")
        for castle in CASTLES:
            if castle.right not in castling_rights:
                continue
            king = board.get_piece(castle.king_start)
            rook = board.get_piece(castle.rook_start)
            if (
                king is None or king.color != castle.color or king.piece_type != PieceType.KING
                or rook is None or rook.color != castle.color or rook.piece_type != PieceType.ROOK
            ):
                raise ValueError(f"Missing king or rook for {castle.right} castling")
        if en_passant_target is not None:
            expected_row = 2 if turn == Color.WHITE else 5
            if (
                not isinstance(en_passant_target, Position)
                or en_passant_target.row != expected_row
                or board.is_occupied(en_passant_target)
            ):
                raise ValueError("Invalid en passant target")
            pawn_row = 3 if turn == Color.WHITE else 4
            pawn = board.get_piece(Position(pawn_row, en_passant_target.col))
            if pawn is None or pawn.color == turn or pawn.piece_type != PieceType.PAWN:
                raise ValueError("Missing pawn for en passant")
        for color in Color:
            kings = sum(
                piece is not None and piece.color == color and piece.piece_type == PieceType.KING
                for row in board.board for piece in row
            )
            if kings != 1:
                raise ValueError(f"Expected one {color.value} king")
        game = cls()
        game._board = board
        game._begin(turn, frozenset(castling_rights), en_passant_target, halfmove_clock, fullmove_number)
        return game

    def _begin(
        self,
        turn: Color,
        rights: frozenset[str],
        target: Position | None,
        clock: int,
        fullmove: int = 1,
    ) -> None:
        self._current_turn = turn
        self._castling_rights = rights
        self._en_passant_target = target
        self._halfmove_clock = clock
        self._fullmove_number = fullmove
        self._winner: Color | None = None
        self._status: GameStatus | None = None
        self._history.clear()
        self._position_counts.clear()
        self._position_counts[self._position_key()] = 1
        self._starting_fen = self.to_fen()

    @property
    def starting_fen(self) -> str:
        return self._starting_fen

    @property
    def fullmove_number(self) -> int:
        return self._fullmove_number

    def to_fen(self) -> str:
        """Keep the passed square after every double push, even when no capture exists."""
        ranks = []
        for row in self.board.board:
            rank = ""
            empty = 0
            for piece in row:
                if piece is None:
                    empty += 1
                    continue
                if empty:
                    rank += str(empty)
                    empty = 0
                symbol = "N" if piece.piece_type == PieceType.KNIGHT else piece.piece_type.name[0]
                rank += symbol if piece.color == Color.WHITE else symbol.lower()
            ranks.append(rank + (str(empty) if empty else ""))
        turn = "w" if self.current_turn == Color.WHITE else "b"
        flags = {"WK": "K", "WQ": "Q", "BK": "k", "BQ": "q"}
        rights = "".join(flag for key, flag in flags.items() if key in self.castling_rights)
        return (f"{'/'.join(ranks)} {turn} {rights or '-'} {self.en_passant_target or '-'} "
                f"{self.halfmove_clock} {self.fullmove_number}")

    def reset(self) -> None:
        self.start_game()

    def start_game(self) -> None:
        self._board.initialize_board()
        self._begin(Color.WHITE, ALL_RIGHTS, None, 0)

    @property
    def board(self) -> Board:
        return self._board

    @property
    def current_turn(self) -> Color:
        return self._current_turn

    @property
    def history(self) -> tuple[Move, ...]:
        return tuple(self._history)

    @property
    def castling_rights(self) -> frozenset[str]:
        return self._castling_rights

    @property
    def en_passant_target(self) -> Position | None:
        return self._en_passant_target

    @property
    def halfmove_clock(self) -> int:
        return self._halfmove_clock

    def is_in_check(self) -> bool:
        return self._validator.is_in_check(self._board, self._current_turn)

    @property
    def status(self) -> GameStatus:
        if self._status is not None:
            return self._status
        checked = self.is_in_check()
        if not self._validator.has_any_legal_move(
            self._board, self._current_turn,
            castling_rights=self._castling_rights,
            en_passant_target=self._en_passant_target,
        ):
            return GameStatus.CHECKMATE if checked else GameStatus.STALEMATE
        if self._insufficient_material():
            return GameStatus.DRAW_INSUFFICIENT_MATERIAL
        if self._halfmove_clock >= 150:
            return GameStatus.DRAW_SEVENTY_FIVE_MOVE
        if self._position_counts[self._position_key()] >= 5:
            return GameStatus.DRAW_FIVEFOLD_REPETITION
        return GameStatus.CHECK if checked else GameStatus.IN_PROGRESS

    @property
    def is_game_over(self) -> bool:
        return self.status.is_game_over

    @property
    def winner(self) -> Color | None:
        if self._winner is not None:
            return self._winner
        if self.status != GameStatus.CHECKMATE:
            return None
        return Color.BLACK if self._current_turn == Color.WHITE else Color.WHITE

    def resign(self, color: Color) -> None:
        if self.is_game_over or not isinstance(color, Color):
            raise InvalidMoveError("Cannot resign in this position")
        self._winner = Color.BLACK if color == Color.WHITE else Color.WHITE
        self._status = GameStatus.RESIGNATION

    def flag_fall(self) -> None:
        """The side to move ran out of time. A bare king cannot win on time."""
        import chess

        if self.is_game_over:
            raise InvalidMoveError("The game has ended")
        opponent = Color.BLACK if self.current_turn == Color.WHITE else Color.WHITE
        if chess.Board(self.to_fen()).has_insufficient_material(opponent == Color.WHITE):
            self._status = GameStatus.DRAW_TIMEOUT
        else:
            self._winner = opponent
            self._status = GameStatus.TIMEOUT

    def get_legal_moves(self, origin: Position) -> list[Position]:
        piece = self._board.get_piece(origin)
        if piece is None or piece.color != self._current_turn or self.is_game_over:
            return []
        return self._validator.get_legal_moves(
            self._board, origin,
            castling_rights=self._castling_rights,
            en_passant_target=self._en_passant_target,
        )

    def make_move(
        self,
        current_pos: Position,
        destination: Position,
        promotion: PieceType | None = None,
    ) -> Move:
        if not isinstance(current_pos, Position) or not isinstance(destination, Position):
            raise TypeError("Current position and destination must be Position instances")
        if self.is_game_over:
            raise InvalidMoveError("The game has ended")
        if current_pos == destination:
            raise InvalidMoveError("Cannot move a piece to its current square")
        piece = self._board.get_piece(current_pos)
        if piece is None:
            raise InvalidMoveError(f"No piece at {current_pos}")
        if piece.color != self._current_turn:
            raise InvalidMoveError(f"It is {self._current_turn.name}'s turn")
        target = self._board.get_piece(destination)
        if target is not None and target.color == self._current_turn:
            raise InvalidMoveError(f"Cannot capture friendly piece at {destination}")
        if not self._validator.is_move_legal(
            self._board, current_pos, destination,
            castling_rights=self._castling_rights,
            en_passant_target=self._en_passant_target,
        ):
            raise InvalidMoveError(f"Illegal move from {current_pos} to {destination}")

        if piece.piece_type == PieceType.PAWN and destination.row in (0, 7):
            if promotion is None:
                promotion = PieceType.QUEEN
            if not isinstance(promotion, PieceType) or promotion not in PROMOTION_CLASSES:
                raise InvalidMoveError("Promote to a queen, rook, bishop, or knight")
        elif promotion is not None:
            raise InvalidMoveError("Only a pawn reaching the last rank can promote")

        return self._commit_move(current_pos, destination, piece, promotion)

    def _commit_move(
        self,
        origin: Position,
        destination: Position,
        piece: ChessPiece,
        promotion: PieceType | None,
    ) -> Move:
        pawn = piece.piece_type == PieceType.PAWN
        en_passant = pawn and destination == self._en_passant_target and origin.col != destination.col
        captured_at = Position(origin.row, destination.col) if en_passant else destination
        captured = self._board.get_piece(captured_at)
        placed = PROMOTION_CLASSES[promotion](piece.color) if promotion is not None else piece

        self._board.remove_piece(origin)
        if captured is not None:
            self._board.remove_piece(captured_at)
        self._board.place_piece(destination, placed)

        castling = piece.piece_type == PieceType.KING and abs(origin.col - destination.col) == 2
        for castle in CASTLES:
            if castling and destination == castle.king_end:
                rook = self._board.get_piece(castle.rook_start)
                assert rook is not None  # Already verified by the validator.
                self._board.remove_piece(castle.rook_start)
                self._board.place_piece(castle.rook_end, rook)
            if origin in (castle.king_start, castle.rook_start) or captured_at == castle.rook_start:
                self._castling_rights = self._castling_rights - {castle.right}

        self._en_passant_target = None
        if pawn and abs(origin.row - destination.row) == 2:
            self._en_passant_target = Position((origin.row + destination.row) // 2, origin.col)
        self._halfmove_clock = 0 if pawn or captured else self._halfmove_clock + 1
        record = Move(
            move_number=len(self._history) + 1,
            color=piece.color,
            piece_type=piece.piece_type,
            from_pos=origin,
            to_pos=destination,
            captured_piece_type=captured.piece_type if captured else None,
            promotion_piece_type=promotion,
            is_castling=castling,
            is_en_passant=en_passant,
        )
        self._history.append(record)
        if piece.color == Color.BLACK:
            self._fullmove_number += 1
        self._current_turn = Color.BLACK if piece.color == Color.WHITE else Color.WHITE
        self._position_counts[self._position_key()] += 1
        return record

    def _position_key(self) -> PositionKey:
        pieces = tuple(
            (piece.color, piece.piece_type) if piece is not None else None
            for row in self._board.board for piece in row
        )
        return pieces, self._current_turn, self._castling_rights, self._legal_en_passant_target()

    def _legal_en_passant_target(self) -> Position | None:
        # A double pawn push changes repetition only if it enables a legal capture.
        target = self._en_passant_target
        if target is None:
            return None
        row = target.row + (1 if self._current_turn == Color.WHITE else -1)
        for col in (target.col - 1, target.col + 1):
            if not 0 <= col < 8:
                continue
            origin = Position(row, col)
            pawn = self._board.get_piece(origin)
            if (
                pawn is not None
                and pawn.color == self._current_turn
                and pawn.piece_type == PieceType.PAWN
                and self._validator.is_move_legal(
                    self._board, origin, target, en_passant_target=target
                )
            ):
                return target
        return None

    def _insufficient_material(self) -> bool:
        """Detect bare kings, a lone minor, or bishops on a single square color."""
        minors = []
        for row, pieces in enumerate(self._board.board):
            for col, piece in enumerate(pieces):
                if piece is None or piece.piece_type == PieceType.KING:
                    continue
                if piece.piece_type not in (PieceType.BISHOP, PieceType.KNIGHT):
                    return False
                minors.append((piece.piece_type, (row + col) % 2))
        return len(minors) <= 1 or (
            all(kind == PieceType.BISHOP for kind, _ in minors)
            and len({square_color for _, square_color in minors}) == 1
        )

    def _draw_options(self) -> frozenset[GameStatus]:
        options = set()
        if self._halfmove_clock >= 100:
            options.add(GameStatus.DRAW_FIFTY_MOVE)
        if self._position_counts[self._position_key()] >= 3:
            options.add(GameStatus.DRAW_THREEFOLD_REPETITION)
        return frozenset(options)

    @property
    def claimable_draws(self) -> frozenset[GameStatus]:
        return frozenset() if self.is_game_over else self._draw_options()

    def claim_draw(
        self,
        reason: GameStatus,
        intended_move: tuple[Position, Position] | None = None,
    ) -> None:
        """Claim on the current position or announce a move without playing it."""
        if self.is_game_over:
            raise InvalidMoveError("The game has ended")
        preview = self
        if intended_move is not None:
            preview = self.clone()
            preview.make_move(*intended_move)
        if reason not in preview._draw_options():
            raise InvalidMoveError("This draw cannot be claimed")
        self._status = reason

    def agree_draw(self) -> None:
        """Record a draw after both players have agreed and each has moved."""
        if self.is_game_over or len(self._history) < 2:
            raise InvalidMoveError("Draw by agreement is unavailable")
        self._status = GameStatus.DRAW_AGREEMENT
