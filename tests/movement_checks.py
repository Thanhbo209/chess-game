"""Shared assertions for Phase 2 movement, before king-safety filtering."""

import unittest

from src.domain.board.board import Board
from src.domain.board.position import Position
from src.domain.pieces.chess_piece import ChessPiece, Color


SQUARES = {str(Position(r, c)): Position(r, c) for r in range(8) for c in range(8)}
SIDES = ((Color.WHITE, Color.BLACK), (Color.BLACK, Color.WHITE))


class MovementTestCase(unittest.TestCase):
    def checked_moves(self, board: Board, origin: Position) -> list[Position]:
        """Check the move contract, including changes hidden by shared references."""
        piece = board.get_piece(origin)
        if piece is None:
            self.fail(f"No piece on {origin}")

        before = board.board
        colors = [(p, p.color) for row in before for p in row if p is not None]
        moves = piece.get_moves(origin, board)

        self.assertIsInstance(moves, list)
        for target in moves:
            self.assertIsInstance(target, Position)
        self.assertNotIn(origin, moves)
        self.assertEqual(len(moves), len(set(moves)), "Duplicate destinations")
        self.assertEqual(board.board, before, "Move generation changed the board")
        for original, color in colors:
            self.assertIs(original.color, color, "Move generation changed a piece's color")
        return moves

    def assert_destinations(
        self,
        piece: ChessPiece,
        origin: str,
        expected: str,
        occupants: dict[str, ChessPiece] | None = None,
    ) -> None:
        """Set up a small position and compare square names in any order."""
        board = Board()
        board.place_piece(SQUARES[origin], piece)
        for square, occupant in (occupants or {}).items():
            board.place_piece(SQUARES[square], occupant)
        moves = self.checked_moves(board, SQUARES[origin])
        self.assertCountEqual([str(target) for target in moves], expected.split())
