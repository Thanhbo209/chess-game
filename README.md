# chess-game

## Playing a game in Python

Run from the repository root. Row zero is rank eight, so `Position(6, 4)` is e2.

```python
from src.domain.board.position import Position
from src.domain.games.game import Game

game = Game()
e2, e4 = Position(6, 4), Position(4, 4)
print([str(square) for square in game.get_legal_moves(e2)])
move = game.make_move(e2, e4)
print(game.current_turn, game.status, game.history)
```

- Use `game.make_move()` for play so turn, history, castling rights and draw counts stay in sync. Illegal moves raise `InvalidMoveError`.
- Castle by moving the king two files. For en passant, move the pawn to the empty capture square. The game moves the rook or removes the captured pawn automatically.
- Promotion defaults to a queen. To choose a different piece, import `PieceType` from `src.domain.pieces.chess_piece` and pass `promotion=PieceType.KNIGHT`, `PieceType.ROOK` or `PieceType.BISHOP`.
- Read `game.status`, `game.is_game_over` and `game.winner` for the result. Call `game.reset()` to restart.
- For a puzzle, use `Game.from_position(board, turn, ...)` with one king per side. It uses the supplied board and starts a new history. The optional arguments are `castling_rights` (a set of `WK`, `WQ`, `BK`, `BQ`), `en_passant_target` and `halfmove_clock`. All rights default to absent.

## Draws

Import `GameStatus` from `src.domain.games.move`. Check `game.claimable_draws` for threefold repetition and the 50-move rule. Pass an available status to `game.claim_draw(reason)`. To claim based on an intended move, use `game.claim_draw(reason, (origin, destination))`. The game checks that move without recording it. Use `game.agree_draw()` once both players have moved and agreed.

Stalemate, fivefold repetition, the 75-move limit and standard insufficient-material positions end play automatically. Material detection covers bare kings, a single bishop or knight against a bare king, and bishops confined to one square color. Unusual dead positions caused by permanently blocked pieces are outside this material check.

## Tests

Run `python -m unittest discover -v` from the repository root.
