# src/domain/ai/strategies.py
from __future__ import annotations

import math
import random

from src.domain.ai.chess_ai import ChessAI, MoveCandidate
from src.domain.ai.evaluation import PIECE_VALUES, evaluate_white_perspective
from src.domain.ai.move_generator import clone_game, generate_candidate_moves
from src.domain.games.game import Game
from src.domain.pieces.chess_piece import Color, PieceType


def _apply_candidate(game: Game, move: MoveCandidate) -> Game:
    sim = clone_game(game)
    sim.make_move(move.origin, move.destination, move.promotion)
    return sim


class RandomAI(ChessAI):
    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng if rng is not None else random.Random()

    def choose_move(self, game: Game) -> MoveCandidate | None:
        moves = generate_candidate_moves(clone_game(game))
        if not moves:
            return None
        return self._rng.choice(moves)


class GreedyAI(ChessAI):
    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng if rng is not None else random.Random()

    def choose_move(self, game: Game) -> MoveCandidate | None:
        game = clone_game(game)
        moves = generate_candidate_moves(game)
        if not moves:
            return None

        maximizing = game.current_turn == Color.WHITE
        best_score = -math.inf if maximizing else math.inf
        best_moves: list[MoveCandidate] = []

        for move in moves:
            sim = _apply_candidate(game, move)
            score = evaluate_white_perspective(sim)
            if (maximizing and score > best_score) or (not maximizing and score < best_score):
                best_score = score
                best_moves = [move]
            elif score == best_score:
                best_moves.append(move)

        return self._rng.choice(best_moves)


class MinimaxAI(ChessAI):
    def __init__(
        self,
        depth: int = 2,
        *,
        use_alpha_beta: bool = False,
        use_move_ordering: bool = False,
        rng: random.Random | None = None,
    ) -> None:
        if type(depth) is not int or depth < 1:
            raise ValueError("Search depth must be a positive integer")
        self.depth = depth
        self.use_alpha_beta = use_alpha_beta
        self.use_move_ordering = use_move_ordering
        self._rng = rng if rng is not None else random.Random()
        self.nodes_visited = 0

    def choose_move(self, game: Game) -> MoveCandidate | None:
        self.nodes_visited = 0
        game = clone_game(game)
        moves = self._ordered_moves(game, generate_candidate_moves(game))
        if not moves:
            return None

        maximizing = game.current_turn == Color.WHITE
        alpha, beta = -math.inf, math.inf
        best_score = -math.inf if maximizing else math.inf
        best_moves: list[MoveCandidate] = []

        for move in moves:
            sim = _apply_candidate(game, move)
            score = self._search(sim, self.depth - 1, alpha, beta)

            if maximizing:
                if score > best_score:
                    best_score = score
                    best_moves = [move]
                elif score == best_score:
                    best_moves.append(move)
                if self.use_alpha_beta:
                    alpha = max(alpha, best_score)
            else:
                if score < best_score:
                    best_score = score
                    best_moves = [move]
                elif score == best_score:
                    best_moves.append(move)
                if self.use_alpha_beta:
                    beta = min(beta, best_score)

        # Avoid randomizing across pruned/non-exact ties when Alpha-Beta is active
        if self.use_alpha_beta:
            return best_moves[0]
        return self._rng.choice(best_moves)

    def _ordered_moves(self, game: Game, moves: list[MoveCandidate]) -> list[MoveCandidate]:
        if not self.use_move_ordering:
            return moves

        def priority(move: MoveCandidate) -> float:
            target = game.board.get_piece(move.destination)
            capture_val = PIECE_VALUES[target.piece_type] if target else 0.0
            if move.destination == game.en_passant_target:
                piece = game.board.get_piece(move.origin)
                if piece is not None and piece.piece_type == PieceType.PAWN:
                    capture_val = PIECE_VALUES[PieceType.PAWN]
            promo_val = PIECE_VALUES[move.promotion] if move.promotion else 0.0
            return -(capture_val + promo_val)

        return sorted(moves, key=priority)

    def _search(self, game: Game, depth: int, alpha: float, beta: float) -> float:
        self.nodes_visited += 1
        if depth <= 0 or game.status.is_game_over:
            return evaluate_white_perspective(game)

        moves = self._ordered_moves(game, generate_candidate_moves(game))
        if not moves:
            return evaluate_white_perspective(game)

        maximizing = game.current_turn == Color.WHITE
        if maximizing:
            value = -math.inf
            for move in moves:
                sim = _apply_candidate(game, move)
                value = max(value, self._search(sim, depth - 1, alpha, beta))
                if self.use_alpha_beta:
                    alpha = max(alpha, value)
                    if alpha >= beta:
                        break
            return value

        value = math.inf
        for move in moves:
            sim = _apply_candidate(game, move)
            value = min(value, self._search(sim, depth - 1, alpha, beta))
            if self.use_alpha_beta:
                beta = min(beta, value)
                if beta <= alpha:
                    break
        return value
