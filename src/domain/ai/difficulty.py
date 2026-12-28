# src/domain/ai/difficulty.py
from dataclasses import dataclass
from enum import Enum


class DifficultyLevel(str, Enum):
    BEGINNER = "beginner"
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"

@dataclass(frozen=True)
class DifficultyPreset:
    level: DifficultyLevel
    name: str
    rating: int
    depth: int
    use_alpha_beta: bool = False
    use_move_ordering: bool = False

DIFFICULTY_PRESETS: dict[DifficultyLevel, DifficultyPreset] = {
    DifficultyLevel.BEGINNER: DifficultyPreset(
        level=DifficultyLevel.BEGINNER, name="Random Bot", rating=600, depth=0
    ),
    DifficultyLevel.EASY: DifficultyPreset(
        level=DifficultyLevel.EASY, name="Greedy Bot", rating=900, depth=1
    ),
    DifficultyLevel.MEDIUM: DifficultyPreset(
        level=DifficultyLevel.MEDIUM, name="Minimax Bot", rating=1200, depth=2
    ),
    DifficultyLevel.HARD: DifficultyPreset(
        level=DifficultyLevel.HARD,
        name="Alpha-Beta Bot",
        rating=1500,
        depth=3,
        use_alpha_beta=True,
        use_move_ordering=True,
    ),
}