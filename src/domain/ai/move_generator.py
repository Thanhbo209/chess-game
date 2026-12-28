# src/domain/ai/move_generator.py
from __future__ import annotations

from src.domain.ai.chess_ai import MoveCandidate
from src.domain.board.position import Position
from src.domain.games.game import Game
from src.domain.pieces.chess_piece import Color, PieceType

PROMOTION_CHOICES: tuple[PieceType, ...] = (
    PieceType.QUEEN,
    PieceType.ROOK,
    PieceType.BISHOP,
    PieceType.KNIGHT,
)


def clone_game(game: Game) -> Game:
    """Return an independent search position without resetting the board."""
    return game.clone()


def generate_candidate_moves(game: Game) -> list[MoveCandidate]:
    if game.status.is_game_over:
        return []

    turn = game.current_turn
    promo_row = 0 if turn == Color.WHITE else 7
    candidates: list[MoveCandidate] = []

    for row in range(8):
        for col in range(8):
            origin = Position(row, col)
            piece = game.board.get_piece(origin)
            if piece is None or piece.color != turn:
                continue
            for dest in game.get_legal_moves(origin):
                if piece.piece_type == PieceType.PAWN and dest.row == promo_row:
                    for promo in PROMOTION_CHOICES:
                        candidates.append(MoveCandidate(origin, dest, promo))
                else:
                    candidates.append(MoveCandidate(origin, dest, None))
    return candidates
