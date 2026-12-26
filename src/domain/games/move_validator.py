from __future__ import annotations

from collections.abc import Iterator, Set

from src.domain.board.board import Board
from src.domain.board.position import Position
from src.domain.pieces.chess_piece import (
    DIAGONAL_DIRS,
    KING_OFFSETS,
    KNIGHT_OFFSETS,
    ORTHOGONAL_DIRS,
    ChessPiece,
    Color,
    PieceType,
)

from .move import CASTLES, Castle


class MoveValidator:
    def is_square_attacked(
        self,
        board: Board,
        target: Position,
        by_color: Color,
    ) -> bool:
        # 1. Pawn attacks (diagonal squares in the attacker's forward direction)
        pawn_origin_row = target.row + (1 if by_color == Color.WHITE else -1)
        if 0 <= pawn_origin_row < 8:
            for dc in (-1, 1):
                origin_col = target.col + dc
                if 0 <= origin_col < 8:
                    piece = board.get_piece(Position(pawn_origin_row, origin_col))
                    if piece is not None and piece.color == by_color and piece.piece_type == PieceType.PAWN:
                        return True

        # Knights and kings attack at fixed offsets, even when pinned.
        for kind, offsets in ((PieceType.KNIGHT, KNIGHT_OFFSETS), (PieceType.KING, KING_OFFSETS)):
            for dr, dc in offsets:
                r, c = target.row + dr, target.col + dc
                if 0 <= r < 8 and 0 <= c < 8:
                    piece = board.get_piece(Position(r, c))
                    if piece is not None and piece.color == by_color and piece.piece_type == kind:
                        return True

        # Orthogonal sliding attacks (Rook / Queen)
        if self._ray_attacked_by(board, target, by_color, ORTHOGONAL_DIRS, (PieceType.ROOK, PieceType.QUEEN)):
            return True

        # Diagonal sliding attacks (Bishop / Queen)
        return self._ray_attacked_by(
            board, target, by_color, DIAGONAL_DIRS, (PieceType.BISHOP, PieceType.QUEEN)
        )

    def is_in_check(self, board: Board, color: Color) -> bool:
        king_pos = board.find_king(color)
        if king_pos is None:
            raise ValueError(f"Missing {color.value} king")
        enemy = Color.BLACK if color == Color.WHITE else Color.WHITE
        return self.is_square_attacked(board, king_pos, enemy)

    @staticmethod
    def _ray_attacked_by(
        board: Board,
        target: Position,
        by_color: Color,
        directions: tuple[tuple[int, int], ...],
        attackers: tuple[PieceType, ...],
    ) -> bool:
        for dr, dc in directions:
            r, c = target.row + dr, target.col + dc
            while 0 <= r < 8 and 0 <= c < 8:
                piece = board.get_piece(Position(r, c))
                if piece is not None:
                    if piece.color == by_color and piece.piece_type in attackers:
                        return True
                    break  # Any intervening piece blocks the ray
                r += dr
                c += dc
        return False

    def is_move_legal(
        self,
        board: Board,
        origin: Position,
        destination: Position,
        *,
        castling_rights: Set[str] = frozenset(),
        en_passant_target: Position | None = None,
    ) -> bool:
        return destination in self._legal_moves(
            board, origin, castling_rights, en_passant_target, only=destination
        )

    def get_legal_moves(
        self,
        board: Board,
        origin: Position,
        *,
        castling_rights: Set[str] = frozenset(),
        en_passant_target: Position | None = None,
    ) -> list[Position]:
        return list(self._legal_moves(board, origin, castling_rights, en_passant_target))

    def has_any_legal_move(
        self,
        board: Board,
        color: Color,
        *,
        castling_rights: Set[str] = frozenset(),
        en_passant_target: Position | None = None,
    ) -> bool:
        for row, pieces in enumerate(board.board):
            for col, piece in enumerate(pieces):
                if piece is None or piece.color != color:
                    continue
                moves = self._legal_moves(
                    board, Position(row, col), castling_rights, en_passant_target
                )
                if next(moves, None) is not None:
                    return True
        return False

    def _legal_moves(
        self,
        board: Board,
        origin: Position,
        castling_rights: Set[str],
        en_passant_target: Position | None,
        only: Position | None = None,
    ) -> Iterator[Position]:
        piece = board.get_piece(origin)
        if piece is None:
            return

        for dest in piece.get_moves(origin, board):
            if only is not None and dest != only:
                continue
            target = board.get_piece(dest)
            if target is not None and target.piece_type == PieceType.KING:
                continue
            if self._safe_after_move(board, piece, origin, dest, dest):
                yield dest

        if en_passant_target is not None and only in (None, en_passant_target):  # noqa: SIM102
            if self._is_en_passant_move(
                board, origin, en_passant_target, piece.color, piece.piece_type
            ):
                captured_at = Position(origin.row, en_passant_target.col)
                if self._safe_after_move(board, piece, origin, en_passant_target, captured_at):
                    yield en_passant_target

        if piece.piece_type == PieceType.KING:
            for castle in CASTLES:
                if (
                    castle.right in castling_rights
                    and castle.color == piece.color
                    and origin == castle.king_start
                    and only in (None, castle.king_end)
                    and self._can_castle(board, castle)
                ):
                    yield castle.king_end

    def _safe_after_move(
        self,
        board: Board,
        piece: ChessPiece,
        origin: Position,
        destination: Position,
        captured_at: Position,
    ) -> bool:
        # For king safety only occupancy matters on the promotion square.
        captured = board.get_piece(captured_at)
        board.remove_piece(origin)
        if captured is not None:
            board.remove_piece(captured_at)
        board.place_piece(destination, piece)
        try:
            return not self.is_in_check(board, piece.color)
        finally:
            board.remove_piece(destination)
            board.place_piece(origin, piece)
            if captured is not None:
                board.place_piece(captured_at, captured)

    @staticmethod
    def _is_en_passant_move(
        board: Board,
        origin: Position,
        destination: Position,
        color: Color,
        piece_type: PieceType,
    ) -> bool:
        if piece_type != PieceType.PAWN:
            return False
        if origin.row != (3 if color == Color.WHITE else 4):
            return False
        direction = -1 if color == Color.WHITE else 1
        if destination.row != origin.row + direction or abs(destination.col - origin.col) != 1:
            return False
        if board.get_piece(destination) is not None:
            return False
        captured = board.get_piece(Position(origin.row, destination.col))
        return captured is not None and captured.color != color and captured.piece_type == PieceType.PAWN

    def _can_castle(self, board: Board, castle: Castle) -> bool:
        rook = board.get_piece(castle.rook_start)
        if rook is None or rook.color != castle.color or rook.piece_type != PieceType.ROOK:
            return False
        if any(board.is_occupied(square) for square in castle.empty_squares):
            return False
        enemy = Color.BLACK if castle.color == Color.WHITE else Color.WHITE
        path = (castle.king_start, castle.rook_end, castle.king_end)
        return not any(self.is_square_attacked(board, square, enemy) for square in path)
