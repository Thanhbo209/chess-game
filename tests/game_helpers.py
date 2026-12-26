from src.domain.board.board import Board
from src.domain.games.game import Game
from src.domain.pieces.chess_piece import ChessPiece
from tests.movement_checks import SQUARES


def board_with(**pieces: ChessPiece) -> Board:
    """Build a position using square names, e.g. board_with(e1=King(WHITE))."""
    board = Board()
    for square, piece in pieces.items():
        board.place_piece(SQUARES[square], piece)
    return board


def play(game: Game, sequence: str) -> None:
    for move in sequence.split():
        game.make_move(SQUARES[move[:2]], SQUARES[move[2:]])
