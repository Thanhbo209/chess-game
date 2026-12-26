import unittest

from src.domain.games.game import Game, InvalidMoveError
from src.domain.games.move import GameStatus
from src.domain.pieces.bishop import Bishop
from src.domain.pieces.chess_piece import Color, PieceType
from src.domain.pieces.king import King
from src.domain.pieces.knight import Knight
from src.domain.pieces.pawn import Pawn
from src.domain.pieces.queen import Queen
from src.domain.pieces.rook import Rook
from tests.movement_checks import SQUARES as SQ
from tests.game_helpers import board_with, play

WHITE, BLACK = Color.WHITE, Color.BLACK


class TestCastling(unittest.TestCase):
    def test_custom_position_requires_the_original_king_and_rook_for_rights(self) -> None:
        board = board_with(e1=King(WHITE), e8=King(BLACK), h1=Rook(BLACK))
        with self.assertRaises(ValueError):
            Game.from_position(board, castling_rights={"WK"})

    def test_both_sides_and_colors_move_original_rook_and_king(self) -> None:
        cases = (
            (WHITE, "WK", "e1", "g1", "h1", "f1"),
            (WHITE, "WQ", "e1", "c1", "a1", "d1"),
            (BLACK, "BK", "e8", "g8", "h8", "f8"),
            (BLACK, "BQ", "e8", "c8", "a8", "d8"),
        )
        for turn, right, start, end, corner, landing in cases:
            with self.subTest(right=right):
                board = board_with(e1=King(WHITE), e8=King(BLACK))
                rook = Rook(turn)
                board.place_piece(SQ[corner], rook)
                game = Game.from_position(board, turn, castling_rights={right})
                king = board.get_piece(SQ[start])
                before = board.board
                self.assertIn(SQ[end], game.get_legal_moves(SQ[start]))
                self.assertEqual(board.board, before)
                record = game.make_move(SQ[start], SQ[end])
                self.assertTrue(record.is_castling)
                self.assertIsNone(record.captured_piece_type)
                self.assertIs(board.get_piece(SQ[end]), king)
                self.assertIs(board.get_piece(SQ[landing]), rook)
                self.assertIsNone(board.get_piece(SQ[start]))
                self.assertIsNone(board.get_piece(SQ[corner]))
                self.assertFalse(game.castling_rights)
                self.assertEqual(game.halfmove_clock, 1)

    def test_castling_out_of_through_or_into_check_is_illegal(self) -> None:
        for attacker in ("e8", "f8", "g8"):
            with self.subTest(attacker=attacker):
                board = board_with(e1=King(WHITE), h1=Rook(WHITE), a8=King(BLACK))
                board.place_piece(SQ[attacker], Rook(BLACK))
                game = Game.from_position(board, castling_rights={"WK"})
                before = board.board
                self.assertNotIn(SQ["g1"], game.get_legal_moves(SQ["e1"]))
                with self.assertRaises(InvalidMoveError):
                    game.make_move(SQ["e1"], SQ["g1"])
                self.assertEqual(board.board, before)
                self.assertEqual(game.castling_rights, {"WK"})

    def test_queenside_b_file_must_be_empty_but_can_be_attacked(self) -> None:
        for blocked in (True, False):
            with self.subTest(blocked=blocked):
                board = board_with(e1=King(WHITE), a1=Rook(WHITE), h8=King(BLACK), b8=Rook(BLACK))
                if blocked:
                    board.place_piece(SQ["b1"], Knight(WHITE))
                game = Game.from_position(board, castling_rights={"WQ"})
                self.assertEqual(SQ["c1"] in game.get_legal_moves(SQ["e1"]), not blocked)

    def test_rook_or_king_returning_home_does_not_restore_rights(self) -> None:
        for sequence, rights in (
            ("h1h2 e8e7 h2h1 e7e8", {"WQ"}),
            ("e1e2 e8e7 e2e1 e7e8", set()),
        ):
            with self.subTest(sequence=sequence):
                board = board_with(e1=King(WHITE), h1=Rook(WHITE), a1=Rook(WHITE), e8=King(BLACK))
                game = Game.from_position(board, castling_rights={"WK", "WQ"})
                play(game, sequence)
                self.assertEqual(game.castling_rights, rights)
                self.assertNotIn(SQ["g1"], game.get_legal_moves(SQ["e1"]))

    def test_capturing_a_corner_rook_removes_its_right(self) -> None:
        board = board_with(e1=King(WHITE), a1=Rook(WHITE), a8=Rook(BLACK), e8=King(BLACK))
        game = Game.from_position(board, castling_rights={"WQ", "BQ"})
        record = game.make_move(SQ["a1"], SQ["a8"])
        self.assertEqual(record.captured_piece_type, PieceType.ROOK)
        self.assertEqual(game.castling_rights, frozenset())

    def test_castling_in_a_game_from_the_starting_position(self) -> None:
        game = Game()
        self.assertNotIn(SQ["g1"], game.get_legal_moves(SQ["e1"]))
        play(game, "e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 e1g1")
        self.assertTrue(game.history[-1].is_castling)
        self.assertEqual(game.castling_rights, {"BK", "BQ"})
        self.assertIsInstance(game.board.get_piece(SQ["f1"]), Rook)


class TestEnPassant(unittest.TestCase):
    def test_en_passant_as_only_legal_reply_prevents_stalemate(self) -> None:
        board = board_with(
            a1=King(WHITE), e5=Pawn(WHITE), c2=King(BLACK),
            b3=Queen(BLACK), e6=Pawn(BLACK), d5=Pawn(BLACK),
        )
        self.assertEqual(Game.from_position(board).status, GameStatus.STALEMATE)
        game = Game.from_position(board, en_passant_target=SQ["d6"])
        self.assertEqual(game.status, GameStatus.IN_PROGRESS)
        self.assertEqual(game.get_legal_moves(SQ["e5"]), [SQ["d6"]])
        self.assertTrue(game.make_move(SQ["e5"], SQ["d6"]).is_en_passant)

    def test_custom_en_passant_target_requires_an_opposing_pawn(self) -> None:
        board = board_with(e1=King(WHITE), e8=King(BLACK), e5=Pawn(WHITE))
        with self.assertRaises(ValueError):
            Game.from_position(board, en_passant_target=SQ["d6"])

    def test_both_colors_capture_the_pawn_on_the_adjacent_file(self) -> None:
        cases = (
            ("e2e4 a7a6 e4e5 d7d5", "e5", "d6", "d5"),
            ("a2a3 e7e5 a3a4 e5e4 d2d4", "e4", "d3", "d4"),
        )
        for sequence, start, end, captured in cases:
            with self.subTest(sequence=sequence):
                game = Game()
                play(game, sequence)
                self.assertEqual(game.en_passant_target, SQ[end])
                before = game.board.board
                pawn = game.board.get_piece(SQ[start])
                self.assertIn(SQ[end], game.get_legal_moves(SQ[start]))
                self.assertEqual(game.board.board, before)
                record = game.make_move(SQ[start], SQ[end])
                self.assertTrue(record.is_en_passant)
                self.assertEqual(record.captured_piece_type, PieceType.PAWN)
                self.assertIs(game.board.get_piece(SQ[end]), pawn)
                self.assertIsNone(game.board.get_piece(SQ[captured]))
                self.assertIsNone(game.en_passant_target)
                self.assertEqual(game.halfmove_clock, 0)

    def test_only_the_immediate_reply_can_capture_en_passant(self) -> None:
        game = Game()
        play(game, "e2e4 a7a6 e4e5 d7d5")
        with self.assertRaises(InvalidMoveError):
            game.make_move(SQ["e5"], SQ["f6"])
        self.assertEqual(game.en_passant_target, SQ["d6"])
        play(game, "g1f3 g8f6")
        self.assertIsNone(game.en_passant_target)
        with self.assertRaises(InvalidMoveError):
            game.make_move(SQ["e5"], SQ["d6"])

    def test_en_passant_cannot_expose_the_king_to_a_rook(self) -> None:
        board = board_with(
            a5=King(WHITE), b5=Pawn(WHITE), c7=Pawn(BLACK), h5=Rook(BLACK), h8=King(BLACK)
        )
        game = Game.from_position(board, BLACK)
        play(game, "c7c5")
        before = board.board
        self.assertNotIn(SQ["c6"], game.get_legal_moves(SQ["b5"]))
        with self.assertRaises(InvalidMoveError):
            game.make_move(SQ["b5"], SQ["c6"])
        self.assertEqual(board.board, before)

    def test_en_passant_can_remove_a_checking_pawn(self) -> None:
        board = board_with(e4=King(WHITE), e5=Pawn(WHITE), d7=Pawn(BLACK), h8=King(BLACK))
        game = Game.from_position(board, BLACK)
        play(game, "d7d5")
        self.assertEqual(game.status, GameStatus.CHECK)
        play(game, "e5d6")
        self.assertTrue(game.history[-1].is_en_passant)
        self.assertEqual(game.status, GameStatus.IN_PROGRESS)


class TestPromotion(unittest.TestCase):
    def test_all_promotion_choices_and_default_for_both_colors(self) -> None:
        choices = (
            (None, Queen), (PieceType.QUEEN, Queen), (PieceType.ROOK, Rook),
            (PieceType.BISHOP, Bishop), (PieceType.KNIGHT, Knight),
        )
        for turn, start, end in ((WHITE, "a7", "a8"), (BLACK, "a2", "a1")):
            for choice, expected in choices:
                with self.subTest(turn=turn, choice=choice):
                    board = board_with(e1=King(WHITE), e8=King(BLACK))
                    board.place_piece(SQ[start], Pawn(turn))
                    game = Game.from_position(board, turn)
                    record = game.make_move(SQ[start], SQ[end], promotion=choice)
                    promoted = board.get_piece(SQ[end])
                    self.assertIsInstance(promoted, expected)
                    self.assertEqual(record.color, turn)
                    self.assertEqual(record.piece_type, PieceType.PAWN)
                    self.assertEqual(record.promotion_piece_type, choice or PieceType.QUEEN)
                    self.assertEqual(game.is_in_check(), expected in (Queen, Rook))

    def test_capture_and_promotion_are_one_move(self) -> None:
        board = board_with(e1=King(WHITE), b7=Pawn(WHITE), a8=Rook(BLACK), e8=King(BLACK))
        game = Game.from_position(board, castling_rights={"BQ"}, halfmove_clock=80)
        record = game.make_move(SQ["b7"], SQ["a8"])
        self.assertIsInstance(board.get_piece(SQ["a8"]), Queen)
        self.assertEqual(record.captured_piece_type, PieceType.ROOK)
        self.assertEqual(record.promotion_piece_type, PieceType.QUEEN)
        self.assertEqual(game.history, (record,))
        self.assertEqual(game.halfmove_clock, 0)
        self.assertFalse(game.castling_rights)
        self.assertEqual(game.status, GameStatus.CHECK)

    def test_invalid_promotion_is_rejected_before_board_changes(self) -> None:
        board = board_with(e1=King(WHITE), a7=Pawn(WHITE), e8=King(BLACK))
        game = Game.from_position(board)
        before = board.board
        for choice in (PieceType.KING, PieceType.PAWN):
            with self.assertRaises(InvalidMoveError):
                game.make_move(SQ["a7"], SQ["a8"], choice)
        with self.assertRaises(InvalidMoveError):
            game.make_move(SQ["e1"], SQ["e2"], PieceType.QUEEN)
        self.assertEqual(board.board, before)
        self.assertEqual(game.history, ())
        self.assertEqual(game.current_turn, WHITE)
