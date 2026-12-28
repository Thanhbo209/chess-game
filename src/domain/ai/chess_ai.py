# src/domain/ai/chess_ai.py
from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.domain.board.position import Position
from src.domain.games.game import Game
from src.domain.pieces.chess_piece import PieceType


@dataclass(frozen=True)
class MoveCandidate:
    origin: Position
    destination: Position
    promotion: PieceType | None = None


class ChessAI(ABC):
    @abstractmethod
    def choose_move(self, game: Game) -> MoveCandidate | None:
        """Return a legal candidate move, or None if the game has no legal moves."""