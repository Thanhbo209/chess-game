"""One cancellable search at a time. Only the UI process can play a move."""

from multiprocessing import get_context
from multiprocessing.connection import Connection

from src.domain.ai.chess_ai import MoveCandidate
from src.domain.ai.difficulty import DifficultyLevel
from src.domain.ai.factory import create_ai
from src.domain.games.game import Game


def _choose(game: Game, level: DifficultyLevel, sender: Connection) -> None:
    with sender:
        sender.send(create_ai(level).choose_move(game))


class BotTurn:
    def __init__(self, game: Game, level: DifficultyLevel) -> None:
        # Spawn gives the bot a private snapshot, including on Windows.
        context = get_context("spawn")
        self.receiver, sender = context.Pipe(duplex=False)
        self.process = context.Process(target=_choose, args=(game, level, sender), daemon=True)
        try:
            self.process.start()
        except Exception:
            self.receiver.close()
            raise
        finally:
            sender.close()

    def poll(self) -> MoveCandidate | None:
        if not self.receiver.poll():
            if not self.process.is_alive():
                raise RuntimeError("Bot stopped before choosing a move")
            return None
        result: MoveCandidate | None = self.receiver.recv()
        if result is None:
            raise RuntimeError("Bot returned no move for an active turn")
        return result

    def close(self) -> None:
        self.receiver.close()
        if self.process.is_alive():
            self.process.terminate()
        self.process.join()
        self.process.close()
