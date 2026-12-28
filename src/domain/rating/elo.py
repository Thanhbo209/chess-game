"""Practice Elo is relative to the fixed bots on this device."""

from dataclasses import dataclass


@dataclass(frozen=True)
class EloPolicy:
    provisional_games: int = 20
    provisional_k: int = 32
    established_k: int = 20

    def update(self, rating: int, games: int, opponent: int, score: float) -> int:
        if score not in (0.0, 0.5, 1.0) or games < 0:
            raise ValueError("Invalid score or game count")
        expected = 1 / (1 + 10 ** ((opponent - rating) / 400))
        k = self.provisional_k if games < self.provisional_games else self.established_k
        return round(rating + k * (score - expected))
