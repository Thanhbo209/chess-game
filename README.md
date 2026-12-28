<h1 align="center">Local Chess</h1>

<p align="center">
  <strong>Local two-player chess · Four AI opponents · Practice Elo</strong><br>
  Play against the clock, save your games and replay them move by move.
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#choose-a-mode">Choose a mode</a> ·
  <a href="#controls">Controls</a> ·
  <a href="#library-and-replay">Library and replay</a> ·
  <a href="#chess-rules">Chess rules</a> ·
  <a href="#chess-ai">Chess AI</a> ·
  <a href="#python-api">Python API</a> ·
  <a href="#tests">Tests</a>
</p>

![White to move with the queen selected on f3, captures above and below the board, and move history on the right](assets/gameplay.png)

*White is a pawn ahead. The ring on f8 shows that the queen can capture the bishop.*

## Quick start

Launch the desktop app to play against a bot or a friend. To use a bot in your own Python script, see the [AI example](#try-a-bot-reply).

Install **Python 3.11 or newer**. The [dependencies](requirements.txt) include pygame-ce for the interface and chess for notation and timeout material checks. The app uses Python’s built-in SQLite support and includes all piece images and the [move sound](assets/sounds/move.wav).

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

- **vs Computer** — Pick a difficulty and play as White, Black or Random. Your pieces start at the bottom. When you play Black, the bot makes the opening move.
- **Local Multiplayer** — Share the computer and choose which color starts at the bottom. Both seats are unrated.

Click **Start Game** or press <kbd>Enter</kbd>. In the selector, <kbd>Tab</kbd> switches modes, <kbd>1</kbd> through <kbd>4</kbd> choose difficulty, and <kbd>W</kbd>, <kbd>R</kbd> or <kbd>B</kbd> select White, Random or Black. If you opened the selector during a match, press <kbd>Esc</kbd> to resume it.

**Time control** offers Untimed, 3+2, 5+0, 10+0 and 15+10. Click the clock against the computer, select a row in local multiplayer, or press <kbd>T</kbd> to cycle through the options. In 3+2, each player gets three minutes plus two seconds after each completed move. The clock runs during bot search and promotion. Opening New Game or the library pauses it. Running out of time loses the game unless the opponent has insufficient mating material, in which case the game is drawn.

**Casual** is the default. Click it or press <kbd>E</kbd> to switch to **Rated** against a bot. Rated games disable undo. Resigning or losing on time counts as a loss. Two-player games are always casual.

### Practice Elo

One profile on this computer starts at **1000**. Only completed rated bot games change it. The bot ratings stay fixed, so this score measures practice against these presets and has no FIDE or online calibration.

The [Elo policy](src/domain/rating/elo.py) compares your actual score (1 for a win, ½ for a draw, 0 for a loss) with your expected score. The first 20 rated games use K = 32, then K = 20. At 1000, a win over the 1200 bot gains 24 points, a draw gains 8 and a loss costs 8.

## Controls

White moves first. **Click a piece, then its destination**, or drag and drop it. Dots show open destinations and rings mark captures. Yellow squares show the last move. A red square warns that the king is in check.

| Action | Control |
| --- | --- |
| Toggle desktop fullscreen | <kbd>F11</kbd> or the expand icon |
| Step through the current game's history | <kbd>←</kbd> · <kbd>→</kbd> |
| Jump to the starting position or return to live play | <kbd>Home</kbd> · <kbd>End</kbd> |
| Flip the board and both player rows | <kbd>F</kbd> |
| Undo one local move, return to your last decision against a bot, or withdraw a draw decision | <kbd>U</kbd> |
| Open the New Game selector | <kbd>N</kbd> |
| Open Library & Stats | <kbd>L</kbd> |
| Castle queenside when legal | <kbd>C</kbd> or **O-O-O** |
| Copy the current position as FEN | <kbd>Ctrl</kbd> + <kbd>C</kbd> |
| Copy the full game as PGN | <kbd>Ctrl</kbd> + <kbd>Shift</kbd> + <kbd>C</kbd> |
| Import one position or game | <kbd>Ctrl</kbd> + <kbd>V</kbd> or drop a file |
| Agree to a draw or claim an available draw | <kbd>D</kbd> |
| Promote to queen, rook, bishop or knight | <kbd>Q</kbd> · <kbd>R</kbd> · <kbd>B</kbd> · <kbd>N</kbd> |
| Cancel a selection or close a dialog | <kbd>Esc</kbd> or right-click |
| Confirm a new game, resignation or draw | <kbd>Enter</kbd> |
| Review earlier moves | Scroll over the **Moves** panel |

Each player’s row shows the pieces they captured. A score such as **+3** means that player has three more points of material on the board. The score accounts for promotions. The move list uses algebraic notation, with `+` for check and `#` for checkmate.

**Review during play.** Use the arrows beneath the moves to inspect earlier positions. The live clock and computer keep running. Press <kbd>End</kbd> or **Return to game** to play again. Open the library for a paused replay.

**Restart** asks for confirmation before opening another game with the same settings and starting position. At the end of a game, choose **Play again**, **Replay** or **New game**.

## Library and replay

Open **Library & Stats** to see your current and peak Practice Elo, rated count, bot wins, draws, losses, win rate and completed local games. Each rated result includes the new rating and point change. Casual bot games contribute to the win rate. Imports contribute to neither ratings nor statistics.

The app saves moves, clock readings and results in `~/.local-chess/games.sqlite3` under your home folder. It also saves remaining time when you leave a match or quit normally. Close the app before copying this file for backup.

![Replay of a timed game with the twelfth half-move selected](assets/replay.png)

Select a saved game. Step with <kbd>←</kbd> and <kbd>→</kbd>, jump with <kbd>Home</kbd> and <kbd>End</kbd>, or toggle autoplay with <kbd>Space</kbd>. Replay is read-only. **Resume game** or <kbd>Enter</kbd> continues an unfinished game from its latest position, even when reviewing an earlier move. <kbd>Esc</kbd> goes back.

### FEN and PGN

- **Copy FEN** copies all six fields of the displayed position, including the turn, castling rights, en passant target and counters. FEN alone cannot restore earlier repetition history.
- **Copy PGN** copies the full game, including its result and any custom starting position. Paste it into a text file to share it.
- **Paste FEN / PGN** accepts a standard position or a single game. You can also drop a UTF-8 `.fen` or `.pgn` file up to 1 MB onto the window. Replay follows the main line and skips analysis variations and comments. Unfinished imports continue as untimed, unrated two-player games.

## Chess rules

The game checks king safety before accepting a move. It detects checkmate and stalemate and plays a short wooden tap after each completed move. If no audio device is available, play continues silently.

| Special move | How to play it |
| --- | --- |
| Short castling (`O-O`) | Move the king from e1 to g1 or e8 to g8. The rook moves automatically. |
| Long castling (`O-O-O`) | Move the king from e1 to c1 or e8 to c8. The a-file rook moves to d1 or d8. The shortcut is enabled only when legal. |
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

The [Practice Elo](#practice-elo) section explains how these fixed ratings affect your score.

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
- Use `game.to_fen()` to save a position. Import `from_fen`, `export_pgn` and `read_pgn` from [notation](src/domain/games/notation.py). For example, `read_pgn(export_pgn(game)).game_at(0)` returns the starting position.
- Use `Game.from_position(board, turn)` to start a new history from a board with one king per side. Optional arguments include `castling_rights` (a set of `WK`, `WQ`, `BK`, `BQ`), `en_passant_target` and `halfmove_clock`. Custom positions start without castling rights unless specified.
- Pass a status from `game.claimable_draws` to `game.claim_draw(reason)`. To claim based on an intended move, use `game.claim_draw(reason, (origin, destination))`. The engine checks the move without recording it. Use `game.agree_draw()` for mutual agreement.

</details>

## Desktop rendering and artwork

Resize the window from 840 × 620, maximize it, or press <kbd>F11</kbd>. Pygame draws directly on the window surface. The [layout](src/ui/layout.py) computes square sizes, sidebar bounds and hit targets together. The [renderer](src/ui/graphics.py) keeps the SVG sources in memory, caches sprites at their target sizes and renders fonts at the current pixel density.

- [Chessnut](assets/chessnut) by Alexis Luengas, distributed under [Apache 2.0](assets/chessnut/LICENSE.txt). See the [original SVGs](https://github.com/lichess-org/lila/tree/master/public/piece/chessnut) and [asset credits](https://github.com/lichess-org/lila/blob/master/COPYING.md).
- [Inter 4.1](https://github.com/rsms/inter/releases/tag/v4.1) Regular and SemiBold by the Inter Project Authors, distributed under the [SIL Open Font License 1.1](assets/fonts/LICENSE.txt).

## Project structure

| Path | Responsibility |
| --- | --- |
| [main.py](main.py) | Launches the desktop game |
| [src/domain/board](src/domain/board) | Board state, coordinates and piece placement |
| [src/domain/pieces](src/domain/pieces) | Movement patterns for the six piece types |
| [src/domain/games](src/domain/games) | Legal moves, history, special moves and game results |
| [src/domain/ai](src/domain/ai) | Bot strategies, move generation, evaluation and difficulty presets |
| [src/domain/rating](src/domain/rating) | Configurable Practice Elo calculation |
| [src/storage](src/storage) | SQLite games, statistics and rating history |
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

[Responsive UI tests](tests/test_responsive_ui.py) exercise 1024 × 768, 1280 × 720, 1366 × 768, 1920 × 1080, 2560 × 1440 and 3840 × 2160, plus the minimum window size. They cover native drawing, both orientations, fullscreen switching, live review, cached sprites and resizing during a bot search.
