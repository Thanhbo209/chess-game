"""Standard chess FEN and single-game PGN. All imported moves use our Game rules."""

import io
import re
from dataclasses import dataclass
from datetime import date

import chess
import chess.pgn

from src.domain.board.board import Board
from src.domain.board.position import Position
from src.domain.games.game import Game
from src.domain.pieces.bishop import Bishop
from src.domain.pieces.chess_piece import Color, PieceType
from src.domain.pieces.king import King
from src.domain.pieces.knight import Knight
from src.domain.pieces.pawn import Pawn
from src.domain.pieces.queen import Queen
from src.domain.pieces.rook import Rook

PIECES = {chess.PAWN: Pawn, chess.KNIGHT: Knight, chess.BISHOP: Bishop,
          chess.ROOK: Rook, chess.QUEEN: Queen, chess.KING: King}
PROMOTIONS = {chess.QUEEN: PieceType.QUEEN, chess.ROOK: PieceType.ROOK,
              chess.BISHOP: PieceType.BISHOP, chess.KNIGHT: PieceType.KNIGHT}
RESULTS = ("1-0", "0-1", "1/2-1/2", "*")
SUFFIXES = {kind: chess.piece_symbol(index) for index, kind in PROMOTIONS.items()}


def square(index: int) -> Position:
    return Position(7 - chess.square_rank(index), chess.square_file(index))


def from_fen(fen: str) -> Game:
    parts = fen.split()
    if len(parts) != 6 or not parts[4].isdigit() or not parts[5].isdigit() or int(parts[5]) < 1:
        raise ValueError("Expected six FEN fields with a positive fullmove number")
    if parts[2] != "-" and not re.fullmatch("K?Q?k?q?", parts[2]):
        raise ValueError("Invalid castling rights")
    board = chess.Board(fen)
    if not board.is_valid() or "~" in fen:
        raise ValueError("Invalid standard chess position")
    position = Board()
    for index, piece in board.piece_map().items():
        color = Color.WHITE if piece.color else Color.BLACK
        position.place_piece(square(index), PIECES[piece.piece_type](color))
    keys = {"K": "WK", "Q": "WQ", "k": "BK", "q": "BQ"}
    rights = {keys[letter] for letter in board.castling_xfen() if letter != "-"}
    return Game.from_position(
        position, Color.WHITE if board.turn else Color.BLACK,
        castling_rights=rights,
        en_passant_target=square(board.ep_square) if board.ep_square is not None else None,
        halfmove_clock=board.halfmove_clock, fullmove_number=board.fullmove_number,
    )


def result_of(game: Game) -> str:
    if not game.is_game_over:
        return "*"
    return {Color.WHITE: "1-0", Color.BLACK: "0-1", None: "1/2-1/2"}[game.winner]


def export_pgn(game: Game, white: str = "White", black: str = "Black",
               time_control: str = "-", played: str | None = None) -> str:
    pgn = chess.pgn.Game()
    if game.starting_fen != chess.STARTING_FEN:
        pgn.headers.update(FEN=game.starting_fen, SetUp="1")
    pgn.headers.update(Event="Local Chess", Site="Local", White=white, Black=black,
                       Date=played or date.today().strftime("%Y.%m.%d"),
                       Result=result_of(game), TimeControl=time_control)
    if game.is_game_over:
        pgn.headers["Termination"] = "time forfeit" if "TIMEOUT" in game.status.name else "normal"
        pgn.headers["EndReason"] = game.status.name
    node: chess.pgn.GameNode = pgn
    for move in game.history:
        suffix = SUFFIXES[move.promotion_piece_type] if move.promotion_piece_type else ""
        uci = f"{move.from_pos}{move.to_pos}{suffix}"
        node = node.add_main_variation(chess.Move.from_uci(uci))
    return str(pgn)


@dataclass(frozen=True)
class GameLine:
    start: str
    moves: tuple[chess.Move, ...]
    san: tuple[str, ...]
    white: str
    black: str
    result: str
    played: str

    def game_at(self, ply: int) -> Game:
        if not 0 <= ply <= len(self.moves):
            raise ValueError("Replay position is out of range")
        game = from_fen(self.start)
        for move in self.moves[:ply]:
            game.make_move(square(move.from_square), square(move.to_square),
                           PROMOTIONS.get(move.promotion))
        return game


def _validate_movetext(text: str) -> None:
    """The PGN reader intentionally skips unknown tokens. Reject silent data loss."""
    body = "\n".join(line for line in text.splitlines() if not chess.pgn.TAG_REGEX.match(line))
    body = re.sub(r"\{[^}]*\}|;[^\n]*|^%[^\n]*", " ", body, flags=re.MULTILINE)
    end = 0
    finished = False
    depth = 0
    for token in chess.pgn.MOVETEXT_REGEX.finditer(body):
        gap = body[end:token.start()]
        if finished or not re.fullmatch(r"[\s+#.]*(?:\d+\.+\s*)?", gap):
            raise ValueError("Unexpected PGN text")
        item = token.group()
        if item == "(":
            depth += 1
        elif item == ")":
            depth -= 1
        elif item in RESULTS and not depth:
            finished = True
        if depth < 0 or item.startswith("{"):
            raise ValueError("Malformed PGN annotation")
        end = token.end()
    if depth or body[end:].strip() not in ("", "+", "#"):
        raise ValueError("Incomplete PGN")


def read_pgn(text: str) -> GameLine:
    """Read one main line. Ignore comments, analysis variations and annotations."""
    text = text.strip()
    _validate_movetext(text)
    stream = io.StringIO(text)
    pgn = chess.pgn.read_game(stream)
    if pgn is None or pgn.errors or pgn.headers.is_chess960() or pgn.headers.variant() != chess.Board:
        raise ValueError("Invalid or unsupported PGN")
    if chess.pgn.read_game(stream) is not None:
        raise ValueError("Import one game at a time")
    start = pgn.headers.get("FEN", chess.STARTING_FEN)
    board = chess.Board(start)
    moves = tuple(pgn.mainline_moves())
    if not moves and not text.lstrip().startswith("["):
        raise ValueError("No chess moves found")
    san = []
    for move in moves:
        if not board.is_legal(move):
            raise ValueError("Illegal PGN move")
        san.append(board.san(move))
        board.push(move)
    result = pgn.headers["Result"]
    if result not in RESULTS:
        raise ValueError("Invalid game result")
    line = GameLine(start, moves, tuple(san), pgn.headers["White"], pgn.headers["Black"],
                    result, pgn.headers["Date"])
    actual = result_of(line.game_at(len(moves)))
    if actual != "*" and result not in (actual, "*"):
        raise ValueError("PGN result disagrees with final position")
    return line
