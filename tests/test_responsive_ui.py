"""Exercise SDL's actual pixel surfaces, window events and input at desktop sizes."""

import os
import unittest
from unittest.mock import Mock, patch

from src.domain.ai.difficulty import DifficultyLevel
from src.domain.pieces.chess_piece import Color, PieceType
from src.ui import theme
from src.ui.app import App, pg
from src.ui.graphics import font, label
from src.ui.layout import MIN_SIZE
from src.ui.match import Match
from src.ui.setup import GameSetup
from tests.movement_checks import SQUARES
from tests.test_interface import play

SIZES = (MIN_SIZE, (1024, 768), (1280, 720), (1366, 768), (1920, 1080),
         (2560, 1440), (3840, 2160))


class TestResponsiveUI(unittest.TestCase):
    def setUp(self) -> None:
        env = patch.dict(os.environ, {"SDL_VIDEODRIVER": "dummy", "SDL_AUDIODRIVER": "dummy"})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(pg.quit)
        self.addCleanup(font.cache_clear)
        self.addCleanup(label.cache_clear)
        self.app = App()
        self.addCleanup(self.app.window.destroy)
        self.addCleanup(self.app.archive.close)
        self.addCleanup(self.app.stop_search)

    def resize(self, size: tuple[int, int]) -> None:
        self.app.window.size = size
        self.app.handle(pg.event.Event(pg.WINDOWSIZECHANGED, x=size[0], y=size[1]))

    def test_native_pixels_geometry_controls_and_board_orientation(self) -> None:
        app = self.app
        for size in SIZES:
            with self.subTest(size=size):
                self.resize(size)
                layout = app.layout
                self.assertEqual(layout.size, size)
                self.assertEqual(app.view.surface.size, size)
                self.assertIs(app.view.surface, app.window.get_surface())
                self.assertEqual(layout.board.w, layout.board.h)
                self.assertEqual(layout.cell_size * 8, layout.board.w)
                for bar in (layout.top_player, layout.bottom_player):
                    self.assertEqual((bar.left, bar.right), (layout.board.left, layout.board.right))
                self.assertLess(layout.board.right, layout.panel.left)
                self.assertLessEqual(layout.panel.w, layout.px(412))
                for rect in (layout.board, layout.top_player, layout.bottom_player,
                             layout.panel, layout.header, layout.footer, layout.sheet, layout.dialog):
                    self.assertTrue(app.view.surface.get_rect().contains(rect))
                for group in ((*layout.modes.values(), *layout.levels.values(), *layout.sides.values(),
                               layout.control, layout.rated, layout.start),
                              (*layout.buttons.values(), *layout.navigation.values(),
                               layout.restart, layout.castle, layout.resign, layout.history),
                              (*layout.playback.values(), layout.history, layout.resume, layout.return_button)):
                    for i, rect in enumerate(group):
                        self.assertTrue(layout.panel.contains(rect))
                        self.assertEqual(rect.collidelist(group[i + 1:]), -1)
                for flipped in (True, False):
                    for square in SQUARES.values():
                        cell = layout.cell(square, flipped)
                        self.assertEqual(layout.square_at(cell.center, flipped), square)
                        self.assertTrue(layout.board.contains(cell))
                app.setup = GameSetup(side=Color.BLACK, rated=True, control="15+10")
                app.render()
                app.setup.vs_bot = False
                app.render()
                app.setup = None
                app.match = Match(control="3+2", bottom=Color.BLACK)
                app.render()
                for square in ("e2", "e4"):
                    point = layout.cell(SQUARES[square], True).center
                    app.handle(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=point, button=1))
                    app.handle(pg.event.Event(pg.MOUSEBUTTONUP, pos=point, button=1))
                self.assertEqual(app.match.moves, ["e4"])
                app.render()
                app.open_library()
                app.render()
                app.press(layout.slots[0].center)
                app.render()
                app.back()
                app.back()

    def test_no_frame_scaling_and_reuse_of_font_and_sprite_caches(self) -> None:
        app = self.app
        app.render()
        assets = app.view.assets
        initial = assets.sprite(Color.WHITE, PieceType.KING, app.layout.cell_size)
        with patch.object(pg.transform, "smoothscale", side_effect=AssertionError("unexpected scaling")):
            app.render()
            app.render()
        self.assertIs(initial, assets.sprite(Color.WHITE, PieceType.KING, app.layout.cell_size))
        old = app.layout
        self.resize(old.size)
        self.assertIs(old, app.layout)
        self.resize((3840, 2160))
        self.assertFalse(assets.sprites)
        app.render()
        n = app.layout.cell_size
        large = assets.sprite(Color.WHITE, PieceType.KING, n)
        self.assertEqual(large.size, (n, n))
        self.assertEqual(large.get_at((0, 0)).a, 0)
        self.assertGreater(large.get_bounding_rect().h, n * 0.7)
        self.assertIsNot(large, initial)
        self.assertIs(font(16), font(16))
        self.assertGreater(app.layout.px(theme.BODY), old.px(theme.BODY))

    def test_resize_preserves_search_selection_and_match(self) -> None:
        app = self.app
        app.setup = None
        app.match = Match(difficulty=DifficultyLevel.EASY, rated=True, control="5+0")
        match = app.match
        match.select(SQUARES["e2"])
        self.resize((1280, 720))
        self.assertEqual(match.selected, SQUARES["e2"])
        match.select(SQUARES["e4"])
        app.search = worker = Mock()
        worker.poll.return_value = None
        fen = match.game.to_fen()
        self.resize((2560, 1440))
        app.render()
        app.update()
        self.assertIs(app.match, match)
        self.assertIs(app.search, worker)
        worker.close.assert_not_called()
        worker.poll.assert_called_once()
        self.assertEqual(match.game.to_fen(), fen)
        self.assertEqual(match.clock.active, Color.BLACK)
        self.assertTrue(match.rated)

    def test_review_does_not_replace_the_live_game_or_move_clock(self) -> None:
        app = self.app
        app.setup = None
        app.match = Match(control="3+2")
        play(app.match, "e2e4 e7e5 g1f3")
        original = app.match.game.to_fen()
        app.press(app.layout.navigation["First"].center)
        app.render()
        self.assertEqual(app.review.ply, 0)
        self.assertEqual(app.match.clock.active, Color.BLACK)
        app.key(pg.K_RIGHT)
        self.assertEqual(app.review.ply, 1)
        app.press(app.layout.buttons["undo"].center)
        self.resize((1366, 768))
        self.assertEqual(app.review.ply, 1)
        self.assertEqual(app.match.game.to_fen(), original)
        app.key(pg.K_END)
        self.assertIsNone(app.review)
        self.assertEqual(app.match.moves, ["e4", "e5", "Nf3"])

    def test_fullscreen_and_restart_confirmation(self) -> None:
        app = self.app
        app.setup = None
        app.match = Match(difficulty=DifficultyLevel.HARD, rated=True, control="5+0")
        initial = app.layout.size
        match = app.match
        app.key(pg.K_F11)
        app.render()
        self.assertTrue(app.fullscreen)
        app.key(pg.K_F11)
        app.render()
        self.assertEqual(app.layout.size, initial)
        self.assertIs(match, app.match)
        app.press(app.layout.restart.center)
        app.render()
        app.press(app.layout.cancel.center)
        self.assertIs(match, app.match)
        app.press(app.layout.restart.center)
        app.press(app.layout.accept.center)
        self.assertNotEqual(app.match.game_id, match.game_id)
        self.assertEqual(app.match.preset, match.preset)
        self.assertTrue(app.match.rated)
        self.assertEqual(app.match.clock.control, "5+0")

    def test_postgame_replay_and_rematch(self) -> None:
        app = self.app
        app.setup = None
        play(app.match, "f2f3 e7e5 g2g4 d8h4")
        app.update()
        app.render()
        app.press(app.layout.review.center)
        app.key(pg.K_END)
        self.assertEqual(app.replay.frame.game.to_fen(), app.match.game.to_fen())
        app.back()
        app.back()
        app.press(app.layout.again.center)
        self.assertFalse(app.match.moves)
        self.assertEqual(app.stats.local_games, 1)

    def test_ratings_follow_the_player_in_setup_play_and_replay(self) -> None:
        from dataclasses import replace

        app = self.app
        app.stats = replace(app.stats, rating=1123)
        app.setup = GameSetup(level=DifficultyLevel.MEDIUM, side=Color.BLACK)
        with patch.object(app.view, "text", wraps=app.view.text) as draw:
            for screen in ("setup", "play", "replay"):
                if screen == "play":
                    app.close_setup(start=True)
                    app.action("flip")
                elif screen == "replay":
                    app.match.confirm = "resign"
                    app.match.accept()
                    app.finished_click(app.layout.review.center)
                    app.stats = replace(app.stats, rating=1123)
                draw.reset_mock()
                app.render()
                labels = [call.args[0] for call in draw.call_args_list]
                for player, rating in (("You", "(1123)"), ("Minimax Bot", "(1200)")):
                    i = labels.index(player)
                    self.assertEqual(labels[i + 1], rating)
                    first, second = draw.call_args_list[i:i + 2]
                    self.assertEqual(first.args[2], second.args[2])
                    self.assertGreater(second.args[1], first.args[1])

    def test_closing_window_saves_and_stops_the_loop(self) -> None:
        self.app.setup = None
        play(self.app.match, "e2e4")
        pg.event.post(pg.event.Event(pg.WINDOWCLOSE))
        self.app.run()
        self.assertFalse(self.app.running)
        self.assertEqual(self.app.archive.load(self.app.match.game_id).plies, 1)
