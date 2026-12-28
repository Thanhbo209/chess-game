from __future__ import annotations

import random

from src.domain.ai.chess_ai import ChessAI
from src.domain.ai.difficulty import DIFFICULTY_PRESETS, DifficultyLevel
from src.domain.ai.strategies import GreedyAI, MinimaxAI, RandomAI


def create_ai(level: DifficultyLevel, rng: random.Random | None = None) -> ChessAI:
    preset = DIFFICULTY_PRESETS[level]
    if level == DifficultyLevel.BEGINNER:
        return RandomAI(rng=rng)
    if level == DifficultyLevel.EASY:
        return GreedyAI(rng=rng)
    return MinimaxAI(
        depth=preset.depth,
        use_alpha_beta=preset.use_alpha_beta,
        use_move_ordering=preset.use_move_ordering,
        rng=rng,
    )