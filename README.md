<h1 align="center">Local Chess</h1>

<p align="center">
  <strong>Local two-player chess · Four AI opponents</strong><br>
  Share the board with a friend or practice against a bot at your own pace.
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#choose-a-mode">Choose a mode</a> ·
  <a href="#controls">Controls</a> ·
  <a href="#chess-rules">Chess rules</a> ·
  <a href="#chess-ai">Chess AI</a> ·
  <a href="#python-api">Python API</a> ·
  <a href="#tests">Tests</a>
</p>

![White to move with the queen selected on f3, captures above and below the board, and move history on the right](assets/gameplay.png)

*White is a pawn ahead. The ring on f8 shows that the queen can capture the bishop.*

## Quick start

Launch the desktop app to play against a bot or a friend. To use a bot in your own Python script, see the [AI example](#try-a-bot-reply).

Install **Python 3.11 or newer**. The game uses [pygame-ce 2.5.9](requirements.txt) and includes all piece images and the [move sound](assets/sounds/move.wav).

```sh
git clone https://github.com/Thanhbo209/chess-game.git
cd chess-game
```

If you already have the project, open a terminal in its root folder and choose your platform below.

### Windows · PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

After setup, double-click [play.bat](play.bat) to start another game.

### macOS and Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

## Choose a mode

![New Game screen with the Easy bot selected and White at the bottom](assets/game-setup.png)

- **vs Bot** — Pick a difficulty and play as White, Black or Random. Your pieces start at the bottom. When you play Black, the bot makes the opening move.
- **2 Players** — Share the computer and choose which color starts at the bottom.

Click **Start Game** or press <kbd>Enter</kbd>. In the selector, <kbd>Tab</kbd> switches modes, <kbd>1</kbd> through <kbd>4</kbd> choose difficulty, and <kbd>W</kbd>, <kbd>R</kbd> or <kbd>B</kbd> select White, Random or Black. If you opened the selector during a match, press <kbd>Esc</kbd> to resume it.

Bot games are casual. Practice Elo labels describe the presets and no player rating is recorded.

## Controls

White moves first. **Click a piece, then its destination**, or drag and drop it. Dots show open destinations and rings mark captures. Yellow squares show the last move. A red square warns that the king is in check.

| Action | Control |
| --- | --- |
| Flip the board and both player rows | <kbd>F</kbd> |
| Undo one local move, return to your last decision against a bot, or withdraw a draw decision | <kbd>U</kbd> |
| Open the New Game selector | <kbd>N</kbd> |
| Agree to a draw or claim an available draw | <kbd>D</kbd> |
| Promote to queen, rook, bishop or knight | <kbd>Q</kbd> · <kbd>R</kbd> · <kbd>B</kbd> · <kbd>N</kbd> |
| Cancel a selection or close a dialog | <kbd>Esc</kbd> or right-click |
| Confirm a new game or draw | <kbd>Enter</kbd> |
| Review earlier moves | Scroll over the **Moves** panel |

Each player’s row shows the pieces they captured. A score such as **+3** means that player has three more points of material on the board. The score accounts for promotions. The move list uses algebraic notation, with `+` for check and `#` for checkmate.

## Chess rules

The game checks king safety before accepting a move. It detects checkmate and stalemate and plays a short wooden tap after each completed move. If no audio device is available, play continues silently.

| Special move | How to play it |
| --- | --- |
| Castling | Move the king two squares toward the rook. The rook moves automatically. |
| En passant | On the immediate reply to a two-square pawn advance, move your eligible pawn diagonally to the empty square the opposing pawn crossed. |
| Promotion | Move a pawn to the last rank, then choose its new piece in the dialog. |

**Draws by agreement or claim.** Two local players can agree to a draw after both have moved. In either mode, **Claim** becomes available on your turn when the current position qualifies for threefold repetition or the 50-move rule.

**Automatic draws.** Play ends at stalemate, fivefold repetition, the 75-move limit or insufficient material. Checkmate takes precedence over the move limit.

<details>
<summary>Which positions count as insufficient material?</summary>

The engine recognizes bare kings, a single bishop or knight against a bare king, and positions where the only pieces besides the kings are bishops on squares of the same color. It does not detect every dead position caused by permanently blocked pieces.

</details>

## Chess AI

**Phase 6** adds four difficulty presets to the Python engine. Each bot can play either color. A search depth of one means looking at one move by one player. At depth two, the bot also considers the opponent’s reply.

| Difficulty | Bot | Depth | Practice Elo | How it chooses |
| --- | --- | ---: | ---: | --- |
| `BEGINNER` | Random | — | 600 | Gives every legal move an equal chance. |
| `EASY` | Greedy | 1 | 900 | Scores the position immediately after each move. |
| `MEDIUM` | Minimax | 2 | 1200 | Chooses the best outcome it can guarantee against the opponent’s strongest reply. |
| `HARD` | Alpha-Beta | 3 | 1500 | Searches one move deeper and skips branches that cannot improve the decision. |

Practice Elo values are fixed difficulty labels. They have not been calibrated against human players. Player ratings, saved rating history and rated or casual practice sessions are still planned.

### Try a bot reply

Run this example from the repository root. White opens with **e4**, then the Medium bot chooses Black’s reply. Change `DifficultyLevel.MEDIUM` to try another preset.

```python
from src.domain.ai.difficulty import DifficultyLevel
from src.domain.ai.factory import create_ai
from src.domain.board.position import Position
from src.domain.games.game import Game

game = Game()
game.make_move(Position(6, 4), Position(4, 4))  # e2 to e4
bot = create_ai(DifficultyLevel.MEDIUM)
reply = bot.choose_move(game)

if reply is not None:
    print(f"Black plays {reply.origin} to {reply.destination}")
    game.make_move(reply.origin, reply.destination, reply.promotion)
```

Calling `choose_move()` leaves the game untouched. It returns an immutable [MoveCandidate](src/domain/ai/chess_ai.py) with the origin, destination and optional promotion choice, or `None` when the game is over. Only `game.make_move()` plays the chosen move.

### How the bots search

1. **Collect legal moves.** The [move generator](src/domain/ai/move_generator.py) uses the same legality checks as the desktop game. It expands each promotion into four choices, so a knight promotion and a queen promotion are separate candidates.
2. **Simulate on a copy.** [Game.clone()](src/domain/games/game.py) copies the complete game, including turn, castling rights, en passant target, halfmove clock, move history and repetition counts. A move in one branch cannot change a sibling branch or the live board.
3. **Evaluate the position.** The [evaluator](src/domain/ai/evaluation.py) scores White’s material minus Black’s. Pawns are worth 1, knights and bishops 3, rooks 5 and queens 9. A White win by checkmate scores +100,000, a Black win scores −100,000 and a draw scores 0.
4. **Compare replies.** [Minimax](src/domain/ai/strategies.py) maximizes White’s score and minimizes Black’s. The Hard preset enables Alpha-Beta pruning and examines captures, including en passant, and promotions first. The search tracks its work in `nodes_visited`.

<details>
<summary>Why Alpha-Beta needs special care when moves appear tied</summary>

After <strong>1. f3 e5</strong>, White can lose immediately with <strong>2. g4 Qh4#</strong>. A search that stops a branch early may only know that the move is no better than its current favorite. The move could be much worse. Alpha-Beta keeps the first best move to avoid picking a losing move from an apparent tie.

In the [depth-two regression test](tests/test_ai.py), both searches avoid <strong>g4</strong>. The test independently scores each chosen move against every legal Black reply and checks that pruning visits fewer positions. The two bots can choose different moves with the same score.

</details>

### Configure a search

The [preset registry](src/domain/ai/difficulty.py) stores the bot names, ratings and search settings. The [factory](src/domain/ai/factory.py) builds a strategy for a given level. For reproducible random choices, pass a seeded `random.Random` instance as `rng` to `create_ai()`.

For experiments, `MinimaxAI` accepts a positive integer `depth`, `use_alpha_beta` and `use_move_ordering`. Deeper searches take longer because each branch copies the full game.

## Python API

The chess engine runs independently of Pygame. From the repository root, try this opening move. Coordinates start at the upper left with `a8` at `Position(0, 0)`.

```python
from src.domain.board.position import Position
from src.domain.games.game import Game

game = Game()
e2, e4 = Position(6, 4), Position(4, 4)

print([str(square) for square in game.get_legal_moves(e2)])  # ['e3', 'e4']
game.make_move(e2, e4)
print(game.current_turn.name)  # BLACK
```

<details>
<summary>Game state, custom positions and draw claims</summary>

- Use `game.make_move()` to keep turns, history, castling rights and repetition counts in sync. Illegal moves raise `InvalidMoveError`.
- The Python API promotes to a queen by default. Import `PieceType` from `src.domain.pieces.chess_piece` and pass `promotion=PieceType.KNIGHT` to choose a knight.
- Read `game.history`, `game.status`, `game.is_game_over` and `game.winner`. Call `game.reset()` to restart.
- Use `Game.from_position(board, turn)` to start a new history from a board with one king per side. Optional arguments include `castling_rights` (a set of `WK`, `WQ`, `BK`, `BQ`), `en_passant_target` and `halfmove_clock`. Custom positions start without castling rights unless specified.
- Pass a status from `game.claimable_draws` to `game.claim_draw(reason)`. To claim based on an intended move, use `game.claim_draw(reason, (origin, destination))`. The engine checks the move without recording it. Use `game.agree_draw()` for mutual agreement.

</details>

## Project structure

| Path | Responsibility |
| --- | --- |
| [main.py](main.py) | Launches the desktop game |
| [src/domain/board](src/domain/board) | Board state, coordinates and piece placement |
| [src/domain/pieces](src/domain/pieces) | Movement patterns for the six piece types |
| [src/domain/games](src/domain/games) | Legal moves, history, special moves and game results |
| [src/domain/ai](src/domain/ai) | Bot strategies, move generation, evaluation and difficulty presets |
| [src/ui](src/ui) | Input, rendering, player rows, notation and sound |
| [assets](assets) | Piece artwork, move sound and gameplay preview |
| [tests](tests) | Engine, AI and interface tests |

## Tests

To run just the [AI tests](tests/test_ai.py), use Python 3.11 or newer from the project root. These tests run without Pygame.

```sh
python -m unittest tests.test_ai -v
```

The AI suite covers all four presets, legal replies to check, checkmate and stalemate, all four promotions, en passant, independent clones, draw history and the Alpha-Beta comparison.

Run the full suite from the repository root using the environment created above.

**Windows**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
```

**macOS and Linux**

```sh
.venv/bin/python -m unittest discover -v
```

The interface tests use SDL’s dummy video and audio drivers. Install the dependencies first so the Pygame tests run alongside the engine tests.
