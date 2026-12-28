"""State shared by mouse, keyboard and rendering. Chess rules live in Game."""

from collections.abc import Callable

from src.domain.ai.chess_ai import MoveCandidate
from src.domain.ai.difficulty import DIFFICULTY_PRESETS, DifficultyLevel
from src.domain.board.position import Position
from src.domain.games.game import Game
from src.domain.games.move import GameStatus, Move
from src.domain.pieces.chess_piece import Color, PieceType

LETTERS = {
    PieceType.KING: "K", PieceType.QUEEN: "Q", PieceType.ROOK: "R",
    PieceType.BISHOP: "B", PieceType.KNIGHT: "N", PieceType.PAWN: "",
}
PROMOTIONS = (PieceType.QUEEN, PieceType.ROOK, PieceType.BISHOP, PieceType.KNIGHT)
MATERIAL = {
    PieceType.PAWN: 1, PieceType.KNIGHT: 3, PieceType.BISHOP: 3,
    PieceType.ROOK: 5, PieceType.QUEEN: 9, PieceType.KING: 0,
}
DRAW_NAMES = {
    GameStatus.STALEMATE: "Stalemate",
    GameStatus.DRAW_INSUFFICIENT_MATERIAL: "Insufficient material",
    GameStatus.DRAW_FIFTY_MOVE: "50-move rule",
    GameStatus.DRAW_THREEFOLD_REPETITION: "Threefold repetition",
    GameStatus.DRAW_SEVENTY_FIVE_MOVE: "75-move rule",
    GameStatus.DRAW_FIVEFOLD_REPETITION: "Fivefold repetition",
    GameStatus.DRAW_AGREEMENT: "By agreement",
}


def disambiguation(game: Game, origin: Position, dest: Position, kind: PieceType) -> str:
    """Use file, rank or both when another legal move has the same notation."""
    if kind in (PieceType.PAWN, PieceType.KING):
        return ""
    others = []
    for row, pieces in enumerate(game.board.board):
        for col, other in enumerate(pieces):
            if other is None or other.color != game.current_turn or other.piece_type != kind:
                continue
            square = Position(row, col)
            if square != origin and dest in game.get_legal_moves(square):
                others.append(square)
    if not others:
        return ""
    if all(other.col != origin.col for other in others):
        return str(origin)[0]
    if all(other.row != origin.row for other in others):
        return str(origin)[1]
    return str(origin)


def notation(move: Move, qualifier: str, status: GameStatus) -> str:
    if move.is_castling:
        result = "O-O" if move.to_pos.col == 6 else "O-O-O"
    else:
        result = LETTERS[move.piece_type] + qualifier
        if move.captured_piece_type:
            if move.piece_type == PieceType.PAWN:
                result += str(move.from_pos)[0]
            result += "x"
        result += str(move.to_pos)
        if move.promotion_piece_type:
            result += "=" + LETTERS[move.promotion_piece_type]
    return result + {GameStatus.CHECK: "+", GameStatus.CHECKMATE: "#"}.get(status, "")


class Match:
    def __init__(
        self,
        on_move: Callable[[], None] | None = None,
        *,
        difficulty: DifficultyLevel | None = None,
        bottom: Color = Color.WHITE,
    ) -> None:
        self.on_move = on_move
        self.game = Game()
        self.flipped = bottom == Color.BLACK
        self.preset = DIFFICULTY_PRESETS[difficulty] if difficulty is not None else None
        self.bot_color = self.player_order[0] if self.preset else None
        self.moves: list[str] = []
        self.selected: Position | None = None
        self.targets: list[Position] = []
        self.promotion: Position | None = None
        self.confirm: str | None = None
        self.refresh()

    def refresh(self) -> None:
        self.cancel()
        self.bot_failed = False
        self.status = self.game.status
        self.claims = self.game.claimable_draws
        self.checked = (
            self.game.board.find_king(self.game.current_turn)
            if self.game.is_in_check() else None
        )
        self.captures: dict[Color, list[PieceType]] = {color: [] for color in Color}
        for move in self.game.history:
            if move.captured_piece_type:
                self.captures[move.color].append(move.captured_piece_type)
        self.material = {color: 0 for color in Color}
        for row in self.game.board.board:
            for piece in row:
                if piece is not None:
                    self.material[piece.color] += MATERIAL[piece.piece_type]

    @property
    def player_order(self) -> tuple[Color, Color]:
        """Players from the top of the screen to the bottom."""
        return (Color.WHITE, Color.BLACK) if self.flipped else (Color.BLACK, Color.WHITE)

    def advantage(self, color: Color) -> int:
        return self.material[color] - min(self.material.values())

    @property
    def bot_turn(self) -> bool:
        return not self.status.is_game_over and self.game.current_turn == self.bot_color

    @property
    def can_undo(self) -> bool:
        return any(move.color != self.bot_color for move in self.game.history)

    def player_name(self, color: Color) -> str:
        if self.preset is None:
            return color.value.title()
        if color == self.bot_color:
            return f"{self.preset.name}  ({self.preset.rating})"
        return f"You  ·  {color.value.title()}"

    @property
    def headline(self) -> str:
        if self.status == GameStatus.CHECKMATE:
            return "Black wins" if self.game.current_turn == Color.WHITE else "White wins"
        if self.status.is_game_over:
            return "Draw"
        if self.bot_turn:
            return "Bot error · R to retry" if self.bot_failed else "Thinking..."
        player = self.game.current_turn.value.title()
        return player + (" in check" if self.status == GameStatus.CHECK else " to move")

    @property
    def detail(self) -> str:
        if self.status == GameStatus.CHECKMATE:
            return "Checkmate"
        if self.status in DRAW_NAMES:
            return DRAW_NAMES[self.status]
        return f"Move {len(self.moves) // 2 + 1}"

    def cancel(self) -> None:
        self.selected = None
        self.targets = []
        self.promotion = None
        self.confirm = None

    def select(self, square: Position) -> None:
        if self.status.is_game_over or self.bot_turn or self.promotion or self.confirm:
            return
        piece = self.game.board.get_piece(square)
        if square in self.targets:
            assert self.selected is not None
            moving = self.game.board.get_piece(self.selected)
            if moving and moving.piece_type == PieceType.PAWN and square.row in (0, 7):
                self.promotion = square
            else:
                self._move(self.selected, square)
        elif piece and piece.color == self.game.current_turn and square != self.selected:
            self.selected = square
            self.targets = self.game.get_legal_moves(square)
        else:
            self.cancel()

    def promote(self, kind: PieceType) -> None:
        if self.selected and self.promotion and kind in PROMOTIONS:
            self._move(self.selected, self.promotion, kind)

    def play_bot_move(self, move: MoveCandidate) -> None:
        if not self.bot_turn:
            raise ValueError("The bot cannot move on a human turn")
        self._move(move.origin, move.destination, move.promotion)

    def _move(self, origin: Position, dest: Position, promotion: PieceType | None = None) -> None:
        piece = self.game.board.get_piece(origin)
        assert piece is not None
        qualifier = disambiguation(self.game, origin, dest, piece.piece_type)
        record = self.game.make_move(origin, dest, promotion)
        self.refresh()
        self.moves.append(notation(record, qualifier, self.status))
        if self.on_move is not None:
            self.on_move()

    def undo(self) -> None:
        # Replaying restores castling, en passant and repetition counts together.
        if not self.can_undo:
            return
        if self.status in (
            GameStatus.DRAW_AGREEMENT, GameStatus.DRAW_THREEFOLD_REPETITION,
            GameStatus.DRAW_FIFTY_MOVE,
        ):
            keep = self.game.history
        else:
            keep = self.game.history[:-1]
            if self.game.history[-1].color == self.bot_color:
                keep = keep[:-1]
        game = Game()
        for move in keep:
            game.make_move(move.from_pos, move.to_pos, move.promotion_piece_type)
        self.game = game
        self.moves = self.moves[:len(keep)]
        self.refresh()

    def accept(self) -> None:
        if self.confirm == "draw":
            if self.claims:
                self.game.claim_draw(min(self.claims, key=lambda reason: reason.value))
            elif self.preset is None:
                self.game.agree_draw()
        self.refresh()
