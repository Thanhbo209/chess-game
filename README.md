<h1 align="center">Local Chess</h1>

<p align="center">
  <strong>Two players · One computer · No clock</strong><br>
  A desktop chess game built with Python and Pygame Community Edition.
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#controls">Controls</a> ·
  <a href="#chess-rules">Chess rules</a> ·
  <a href="#python-api">Python API</a> ·
  <a href="#tests">Tests</a>
</p>

![White to move with the queen selected on f3, captures above and below the board, and move history on the right](assets/gameplay.png)

*White is a pawn ahead. The ring on f8 shows that the queen can capture the bishop.*

## Quick start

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

## Controls

White moves first. **Click a piece, then its destination**, or drag and drop it. Dots show open destinations and rings mark captures. Yellow squares show the last move. A red square warns that the king is in check.

| Action | Control |
| --- | --- |
| Flip the board and both player rows | <kbd>F</kbd> |
| Undo one turn or withdraw a draw decision | <kbd>U</kbd> |
| Start a new game | <kbd>N</kbd> |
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

**Draws by agreement or claim.** Once both players have moved, they can agree to a draw. The **Draw** button changes to **Claim** when the current position qualifies for threefold repetition or the 50-move rule.

**Automatic draws.** Play ends at stalemate, fivefold repetition, the 75-move limit or insufficient material. Checkmate takes precedence over the move limit.

<details>
<summary>Which positions count as insufficient material?</summary>

The engine recognizes bare kings, a single bishop or knight against a bare king, and positions where the only pieces besides the kings are bishops on squares of the same color. It does not detect every dead position caused by permanently blocked pieces.

</details>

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
| [src/ui](src/ui) | Input, rendering, player rows, notation and sound |
| [assets](assets) | Piece artwork, move sound and gameplay preview |
| [tests](tests) | Engine and interface tests |

## Tests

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
