# src/domain/ai/evaluation.py
from src.domain.board.position import Position
from src.domain.games.game import Game
from src.domain.pieces.chess_piece import Color, PieceType

PIECE_VALUES: dict[PieceType, float] = {
    PieceType.PAWN: 1.0,
    PieceType.KNIGHT: 3.0,
    PieceType.BISHOP: 3.0,
    PieceType.ROOK: 5.0,
    PieceType.QUEEN: 9.0,
    PieceType.KING: 0.0,
}

MATE_SCORE = 100_000.0


def evaluate_white_perspective(game: Game) -> float:
    if game.is_game_over:
        winner = game.winner
        if winner is None:
            return 0.0
        return MATE_SCORE if winner == Color.WHITE else -MATE_SCORE

    score = 0.0
    for row in range(8):
        for col in range(8):
            piece = game.board.get_piece(Position(row, col))
            if piece is None:
                continue
            value = PIECE_VALUES[piece.piece_type]
            score += value if piece.color == Color.WHITE else -value
    return score
