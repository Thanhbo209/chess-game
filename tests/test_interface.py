import os
import time
import unittest
from importlib.util import find_spec
from unittest.mock import Mock, patch

from src.domain.ai.chess_ai import MoveCandidate
from src.domain.ai.difficulty import DifficultyLevel
from src.domain.games.move import GameStatus
from src.domain.pieces.chess_piece import Color, PieceType
from src.ui.match import Match
from tests.movement_checks import SQUARES as SQ


def play(match: Match, sequence: str) -> None:
    for move in sequence.split():
        match.select(SQ[move[:2]])
        match.select(SQ[move[2:]])


class TestMatch(unittest.TestCase):
    def setUp(self) -> None:
        self.match = Match()

    def test_only_side_to_move_can_select_and_reselect(self) -> None:
        self.match.select(SQ["e7"])
        self.assertIsNone(self.match.selected)
        self.match.select(SQ["e2"])
        self.assertCountEqual(self.match.targets, [SQ["e3"], SQ["e4"]])
        self.match.select(SQ["g1"])
        self.assertCountEqual(self.match.targets, [SQ["f3"], SQ["h3"]])
        self.match.select(SQ["g1"])
        self.assertFalse(self.match.targets)
        play(self.match, "e2e5")
        self.assertEqual(self.match.moves, [])

    def test_captures_and_undo_restore_en_passant(self) -> None:
        play(self.match, "e2e4 a7a6 e4e5 d7d5 e5d6")
        self.assertEqual(self.match.moves[-1], "exd6")
        self.assertEqual(self.match.captures[Color.WHITE], [PieceType.PAWN])
        self.match.undo()
        self.assertFalse(self.match.captures[Color.WHITE])
        self.match.select(SQ["e5"])
        self.assertIn(SQ["d6"], self.match.targets)

    def test_castling_notation_and_undo(self) -> None:
        play(self.match, "e2e4 e7e5 g1f3 b8c6 f1c4 g8f6 e1g1")
        self.assertEqual(self.match.moves[-1], "O-O")
        self.match.undo()
        self.match.select(SQ["e1"])
        self.assertIn(SQ["g1"], self.match.targets)

    def test_knights_to_same_square_use_file_in_notation(self) -> None:
        play(self.match, "g1f3 a7a6 d2d3 a6a5 b1d2")
        self.assertEqual(self.match.moves[-1], "Nbd2")

    def test_check_and_checkmate(self) -> None:
        play(self.match, "e2e4 d7d5 f1b5")
        self.assertEqual(self.match.moves[-1], "Bb5+")
        self.assertEqual(self.match.checked, SQ["e8"])
        self.assertEqual(self.match.headline, "Black in check")
        self.match = Match()
        play(self.match, "f2f3 e7e5 g2g4 d8h4")
        self.assertEqual(self.match.moves[-1], "Qh4#")
        self.assertEqual(self.match.headline, "Black wins")
        self.assertEqual(self.match.detail, "Checkmate")
        self.match.select(SQ["e1"])
        self.assertIsNone(self.match.selected)
        self.match.undo()
        self.assertEqual(self.match.headline, "Black to move")

    def test_threefold_draw_claim_then_undo_keeps_last_move(self) -> None:
        play(self.match, "g1f3 g8f6 f3g1 f6g8 " * 2)
        self.assertIn(GameStatus.DRAW_THREEFOLD_REPETITION, self.match.claims)
        self.match.confirm = "draw"
        self.match.accept()
        self.assertEqual(self.match.detail, "Threefold repetition")
        self.match.undo()
        self.assertEqual(len(self.match.moves), 8)
        self.assertFalse(self.match.status.is_game_over)


@unittest.skipUnless(find_spec("pygame"), "Install requirements.txt to run Pygame tests")
class TestPygame(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        env = patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy", "SDL_AUDIODRIVER": "dummy"})
        env.start()
        cls.addClassCleanup(env.stop)
        from src.ui import graphics, layout, setup
        from src.ui.app import App, pg

        cls.pg = pg
        cls.layout = layout
        cls.menu = setup
        cls.addClassCleanup(pg.quit)
        cls.addClassCleanup(graphics.font.cache_clear)
        cls.app = App()

    def setUp(self) -> None:
        self.addCleanup(self.app.stop_search)
        self.app.stop_drag()
        self.app.setup = None
        self.app.match = Match(on_move=self.app.play_move_sound)
        self.app.view.scroll = 0
        self.app.view.hover = (-1, -1)

    def position(self, square: str) -> tuple[int, int]:
        return self.layout.cell(SQ[square], self.app.match.flipped).center

    def mouse(self, event_type: int, point: tuple[int, int], button: int = 1) -> None:
        rect = self.app.viewport()
        x, y = point
        width, height = self.layout.SIZE
        pixel = rect.x + x * rect.w // width, rect.y + y * rect.h // height
        self.app.handle(self.pg.event.Event(event_type, pos=pixel, button=button))

    def click(self, point: tuple[int, int]) -> None:
        self.mouse(self.pg.MOUSEBUTTONDOWN, point)
        self.mouse(self.pg.MOUSEBUTTONUP, point)

    def test_start_screen_previews_sides_and_requires_start(self) -> None:
        self.app.setup = self.menu.GameSetup()
        self.app.render()
        self.click(self.position("e2"))
        self.app.key(self.pg.K_ESCAPE)
        self.assertIsNotNone(self.app.setup)
        self.assertIsNone(self.app.match.selected)
        self.click(self.menu.MODES[False].center)
        self.click(self.menu.SIDES[Color.BLACK].center)
        self.app.render()
        self.assertTrue(self.app.view.preview.flipped)
        self.click(self.menu.START.center)
        self.assertIsNone(self.app.setup)
        self.assertTrue(self.app.match.flipped)
        self.assertIsNone(self.app.match.bot_color)
        play(self.app.match, "e2e4 e7e5")
        self.assertEqual(self.app.match.moves, ["e4", "e5"])

    def test_every_bot_preset_and_random_color(self) -> None:
        for level in DifficultyLevel:
            with self.subTest(level=level):
                self.app.key(self.pg.K_n)
                self.click(self.menu.MODES[True].center)
                self.click(self.menu.LEVELS[level].center)
                self.click(self.menu.SIDES[None].center)
                with patch("src.ui.setup.random.choice", return_value=Color.BLACK):
                    self.app.key(self.pg.K_RETURN)
                match = self.app.match
                self.assertEqual(match.preset.level, level)
                self.assertEqual(match.bot_color, Color.WHITE)
                self.assertTrue(match.flipped)
                self.assertTrue(match.bot_turn)
                self.assertFalse(match.can_undo)
                self.app.render()
                self.click(self.position("e2"))
                self.assertIsNone(match.selected)

    def test_bot_plays_opening_in_background_when_user_is_black(self) -> None:
        self.app.setup = self.menu.GameSetup()
        self.app.key(self.pg.K_1)
        self.app.key(self.pg.K_b)
        self.app.key(self.pg.K_RETURN)
        self.assertFalse(self.app.update_bot())
        self.assertIsNotNone(self.app.search)
        deadline = time.monotonic() + 10
        while not self.app.update_bot():
            if time.monotonic() > deadline:
                self.fail("The bot did not finish its opening move")
            time.sleep(0.01)
        self.assertIsNone(self.app.search)
        self.assertFalse(self.app.match.bot_failed)
        self.assertEqual(self.app.match.game.current_turn, Color.BLACK)
        self.assertEqual(len(self.app.match.moves), 1)
        self.assertFalse(self.app.match.can_undo)

    def test_flip_preserves_human_side_and_undo_takes_back_both_moves(self) -> None:
        self.app.setup = self.menu.GameSetup()
        self.app.key(self.pg.K_RETURN)
        play(self.app.match, "e2e4")
        self.app.key(self.pg.K_f)
        self.assertEqual(self.app.match.bot_color, Color.BLACK)
        self.assertTrue(self.app.match.bot_turn)
        self.click(self.position("e7"))
        self.assertIsNone(self.app.match.selected)
        with patch("src.ui.app.BotTurn") as worker:
            worker.return_value.poll.return_value = MoveCandidate(SQ["e7"], SQ["e5"])
            self.app.update_bot()
            self.app.update_bot()
            worker.return_value.close.assert_called_once()
        self.assertEqual(self.app.match.moves, ["e4", "e5"])
        self.assertFalse(self.layout.enabled("draw", self.app.match))
        self.app.key(self.pg.K_u)
        self.assertEqual(self.app.match.moves, [])
        self.assertFalse(self.app.match.bot_turn)

    def test_new_game_cancels_search_and_back_preserves_the_match(self) -> None:
        self.app.setup = self.menu.GameSetup()
        self.app.key(self.pg.K_RETURN)
        play(self.app.match, "d2d4")
        with patch("src.ui.app.BotTurn") as worker:
            self.app.update_bot()
            self.app.key(self.pg.K_n)
            worker.return_value.close.assert_called_once()
            self.app.key(self.pg.K_TAB)
            self.assertFalse(self.app.update_bot())
            self.app.key(self.pg.K_ESCAPE)
            self.assertTrue(self.app.match.bot_turn)
            self.assertEqual(self.app.match.moves, ["d4"])
            self.app.update_bot()
            self.app.key(self.pg.K_u)
            self.assertIsNone(self.app.search)
            self.assertEqual(self.app.match.moves, [])
            worker.return_value.poll.assert_not_called()

    def test_failed_search_can_retry(self) -> None:
        self.app.setup = self.menu.GameSetup(side=Color.BLACK)
        self.app.key(self.pg.K_RETURN)
        with patch("src.ui.app.BotTurn", side_effect=OSError("No worker")):
            self.assertTrue(self.app.update_bot())
            self.assertTrue(self.app.match.bot_failed)
        self.app.key(self.pg.K_r)
        self.assertFalse(self.app.match.bot_failed)

    def test_real_move_sound_loads_and_plays_on_dummy_device(self) -> None:
        sound = self.app.move_sound
        self.assertIsNotNone(sound)
        self.assertAlmostEqual(sound.get_length(), 0.3, places=2)
        self.pg.mixer.stop()
        self.click(self.position("e2"))
        self.assertFalse(self.pg.mixer.get_busy())
        self.click(self.position("e4"))
        self.assertGreater(sound.get_num_channels(), 0)

    def test_one_sound_per_move_and_none_on_rejection_or_undo(self) -> None:
        with patch.object(self.app, "move_sound", Mock()) as sound:
            self.click(self.position("e2"))
            self.click(self.position("e5"))
            sound.play.assert_not_called()
            self.mouse(self.pg.MOUSEBUTTONDOWN, self.position("e2"))
            self.mouse(self.pg.MOUSEMOTION, self.position("e4"))
            self.mouse(self.pg.MOUSEBUTTONUP, self.position("e4"))
            sound.play.assert_called_once_with()
            play(self.app.match, "d7d5 e4d5")
            self.assertEqual(sound.play.call_count, 3)
            self.app.key(self.pg.K_u)
            self.app.key(self.pg.K_n)
            self.app.key(self.pg.K_RETURN)
            self.assertEqual(sound.play.call_count, 3)

    def test_promotion_only_sounds_after_choice(self) -> None:
        play(self.app.match, "a2a4 h7h5 a4a5 h5h4 a5a6 h4h3 a6b7 h3g2")
        with patch.object(self.app, "move_sound", Mock()) as sound:
            play(self.app.match, "b7a8")
            sound.play.assert_not_called()
            self.app.key(self.pg.K_q)
            sound.play.assert_called_once_with()

    def test_audio_unavailable_does_not_block_play(self) -> None:
        from src.ui.app import load_move_sound

        with patch.object(self.pg.mixer, "init", side_effect=self.pg.error("no device")):
            self.assertIsNone(load_move_sound())
        with patch.object(self.app, "move_sound", None):
            play(self.app.match, "e2e4")
            self.assertEqual(self.app.match.moves, ["e4"])

    def test_claim_draw_dialog_renders_and_confirms(self) -> None:
        play(self.app.match, "g1f3 g8f6 f3g1 f6g8 " * 2)
        self.click(self.layout.BUTTONS["draw"].center)
        self.app.render()
        self.click(self.layout.ACCEPT.center)
        self.assertEqual(self.app.match.status, GameStatus.DRAW_THREEFOLD_REPETITION)

    def test_player_rows_flip_with_captures_and_stay_outside_board(self) -> None:
        play(self.app.match, "e2e4 d7d5 e4d5")
        match = self.app.match
        self.assertEqual(match.advantage(Color.WHITE), 1)
        self.assertEqual(match.advantage(Color.BLACK), 0)
        self.assertEqual(match.captures[Color.WHITE], [PieceType.PAWN])
        self.assertEqual(match.captures[Color.BLACK], [])
        top, bottom = self.layout.TOP_PLAYER, self.layout.BOTTOM_PLAYER
        self.assertLess(top.bottom, self.layout.BOARD.top)
        self.assertGreater(bottom.top, self.layout.BOARD.bottom)
        self.app.render()
        canvas = self.app.view.surface
        before_top = canvas.subsurface(top).copy()
        before_bottom = canvas.subsurface(bottom).copy()
        self.click(self.layout.BUTTONS["flip"].center)
        self.app.render()
        self.assertEqual(match.player_order, (Color.WHITE, Color.BLACK))
        for original, current in ((before_top, bottom), (before_bottom, top)):
            self.assertEqual(self.pg.image.tobytes(original, "RGB"),
                             self.pg.image.tobytes(canvas.subsurface(current), "RGB"))
        self.click(top.center)
        self.assertIsNone(match.selected)
        self.click(self.layout.BUTTONS["undo"].center)
        self.assertEqual(match.advantage(Color.WHITE), 0)
        self.assertEqual(match.captures[Color.WHITE], [])

    def test_material_accounts_for_promoted_pieces(self) -> None:
        match = self.app.match
        play(match, "a2a4 h7h5 a4a5 h5h4 a5a6 h4h3 a6b7 h3g2 b7a8")
        self.assertEqual(match.advantage(Color.WHITE), 0)
        self.app.key(self.pg.K_q)
        # The pawn captured a rook (+5) and became a queen (+8).
        self.assertEqual(match.advantage(Color.WHITE), 13)
        self.assertEqual(match.advantage(Color.BLACK), 0)
        self.app.render()

    def test_all_squares_map_in_both_orientations(self) -> None:
        for flipped in (True, False):
            for square in SQ.values():
                center = self.layout.cell(square, flipped).center
                self.assertEqual(self.layout.square_at(center, flipped), square)
            self.assertIsNone(self.layout.square_at(self.layout.BOARD.bottomright, flipped))

    def test_assets_and_legal_move_highlights(self) -> None:
        self.assertEqual(len(self.app.view.images), 12)
        self.app.render()
        canvas = self.app.view.surface
        before = canvas.copy()
        self.click(self.position("e2"))
        self.app.render()
        for square in ("e3", "e4"):
            point = self.position(square)
            self.assertNotEqual(before.get_at(point), canvas.get_at(point))
        self.assertEqual(before.get_at(self.position("e5")), canvas.get_at(self.position("e5")))
        self.click(self.position("e4"))
        self.assertEqual(self.app.match.moves, ["e4"])
        self.assertEqual(self.app.match.headline, "Black to move")

    def test_flipped_drag_and_invalid_drop(self) -> None:
        self.click(self.layout.BUTTONS["flip"].center)
        self.assertTrue(self.app.match.flipped)
        for dest in ("e5", "e4"):
            self.mouse(self.pg.MOUSEBUTTONDOWN, self.position("e2"))
            self.mouse(self.pg.MOUSEMOTION, self.position(dest))
            self.assertTrue(self.app.dragging)
            self.app.render()
            self.mouse(self.pg.MOUSEBUTTONUP, self.position(dest))
            self.assertFalse(self.app.dragging)
            if dest == "e5":
                self.assertFalse(self.app.match.moves)
        self.assertEqual(self.app.match.moves, ["e4"])

    def test_promotion_waits_for_choice_and_can_be_cancelled(self) -> None:
        play(self.app.match, "a2a4 h7h5 a4a5 h5h4 a5a6 h4h3 a6b7 h3g2")
        self.click(self.position("b7"))
        self.click(self.position("a8"))
        self.app.render()
        self.assertEqual(self.app.match.promotion, SQ["a8"])
        self.assertEqual(len(self.app.match.moves), 8)
        self.app.key(self.pg.K_ESCAPE)
        self.assertIsNone(self.app.match.promotion)
        play(self.app.match, "b7a8")
        self.click(self.layout.CHOICES[PieceType.KNIGHT].center)
        self.assertEqual(self.app.match.moves[-1], "bxa8=N")
        self.assertEqual(self.app.match.captures[Color.WHITE], [PieceType.PAWN, PieceType.ROOK])

    def test_draw_then_new_game_selection(self) -> None:
        self.click(self.layout.BUTTONS["draw"].center)
        self.assertIsNone(self.app.match.confirm)
        play(self.app.match, "d2d4 d7d5")
        self.click(self.layout.BUTTONS["draw"].center)
        self.app.render()
        self.click(self.layout.ACCEPT.center)
        self.assertEqual(self.app.match.status, GameStatus.DRAW_AGREEMENT)
        self.click(self.layout.BUTTONS["new"].center)
        self.assertIsNotNone(self.app.setup)
        self.click(self.menu.BACK.center)
        self.assertIsNone(self.app.setup)
        self.assertEqual(len(self.app.match.moves), 2)
        self.app.key(self.pg.K_n)
        self.app.key(self.pg.K_RETURN)
        self.assertFalse(self.app.match.moves)
        self.assertEqual(self.app.match.headline, "White to move")

    def test_history_scroll_and_undo(self) -> None:
        play(self.app.match, "g1f3 g8f6 f3g1 f6g8 " * 3 + " b1c3 b8c6 d2d4 d7d5 e2e4 e7e5")
        self.mouse(self.pg.MOUSEMOTION, self.layout.HISTORY.center)
        self.app.handle(self.pg.event.Event(self.pg.MOUSEWHEEL, y=3))
        self.assertEqual(self.app.view.scroll, 1)
        self.app.render()
        self.click(self.layout.BUTTONS["undo"].center)
        self.assertEqual(self.app.view.scroll, 0)
        self.assertEqual(self.app.match.moves[-1], "e4")
