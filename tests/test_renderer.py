"""화면 버퍼 경계와 게임 상태를 바꾸지 않는 표시 처리를 검증한다."""

from contextlib import redirect_stdout
from copy import deepcopy
import io
import sys
import unittest
from unittest.mock import patch

from config import load_config
from assets import load_screen
from game import Enemy, Game
import main
from renderer import BLUE, CYAN, GREEN, RED, WHITE, YELLOW, Renderer


def pixel(frame, x, y):
    offset = (y * 240 + x) * 2
    return int.from_bytes(frame[offset:offset + 2], "big")


class RendererTests(unittest.TestCase):
    def setUp(self):
        self.game = Game(load_config())
        self.game.start()
        self.renderer = Renderer()

    def test_rgb565_rectangle_clips_and_keeps_frame_size(self):
        self.renderer.clear(0)
        self.renderer.rectangle(-2, -2, 4, 4, 0x1234)
        self.assertEqual(len(self.renderer.buffer), 115200)
        self.assertEqual(self.renderer.buffer[:4], b"\x12\x34\x12\x34")
        self.assertEqual(pixel(self.renderer.buffer, 2, 0), 0)
        self.renderer.rectangle(240, 240, 10, 10, WHITE)
        self.renderer.rectangle(0, 0, -5, 10, WHITE)
        self.assertEqual(len(self.renderer.buffer), 115200)

    def test_draw_is_read_only_and_returns_an_independent_snapshot(self):
        before = deepcopy(vars(self.game))
        first = self.renderer.draw(self.game)
        self.assertEqual(vars(self.game), before)
        self.game.health = 5
        changed = deepcopy(vars(self.game))
        second = self.renderer.draw(self.game)
        self.assertIsInstance(first, bytes)
        self.assertEqual(len(first), 115200)
        self.assertNotEqual(first, second)
        self.assertEqual(vars(self.game), changed)
        self.assertEqual(pixel(first, 231, 35), GREEN)

    def test_station_tower_and_both_enemy_types_are_visible(self):
        self.game.towers[0] = 2
        self.game.enemies = [Enemy("normal", 0, 1, 3), Enemy("armored", 2, 3, 7)]
        frame = self.renderer.draw(self.game)
        self.assertEqual(pixel(frame, 9, 90), BLUE)
        self.assertEqual(pixel(frame, 48, 80), CYAN)
        self.assertEqual(pixel(frame, 115, 61), RED)
        self.assertEqual(pixel(frame, 187, 149), YELLOW)

    def test_health_bar_and_enemy_health_bar_track_health(self):
        self.game.health = 6
        self.game.enemies = [Enemy("normal", 0, 0, 1)]
        frame = self.renderer.draw(self.game)
        self.assertEqual(pixel(frame, 8, 35), GREEN)
        self.assertNotEqual(pixel(frame, 231, 35), GREEN)
        self.assertEqual(pixel(frame, 79, 85), GREEN)
        self.assertNotEqual(pixel(frame, 102, 85), GREEN)

    def test_selected_lane_and_result_state_change_the_frame(self):
        self.assertNotEqual(self.renderer.draw(self.game, 0), self.renderer.draw(self.game, 1))
        self.game.state = "victory"
        victory = self.renderer.draw(self.game)
        self.game.state = "defeat"
        self.assertNotEqual(victory, self.renderer.draw(self.game))

    def test_text_clips_large_values_and_falls_back_for_unknown_glyphs(self):
        self.game.energy = 10 ** 20
        frame = self.renderer.draw(self.game, message="a long message " * 20)
        self.assertEqual(len(frame), 115200)
        self.renderer.clear()
        self.renderer.text(0, 0, "?")
        question = bytes(self.renderer.buffer)
        self.renderer.clear()
        self.renderer.text(0, 0, "한")
        self.assertEqual(bytes(self.renderer.buffer), question)
        with self.assertRaises(ValueError):
            self.renderer.text(0, 0, "A", scale=0)

    def test_incompatible_layout_is_rejected(self):
        self.game.config["cells"] = 5
        with self.assertRaises(ValueError):
            self.renderer.draw(self.game)


class FakeDisplay:
    def __init__(self):
        self.frames = []
        self.closed = False

    def show(self, frame):
        self.frames.append(frame)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.closed = True


class GameViewTests(unittest.TestCase):
    def test_title_help_start_and_menu_follow_image_buttons(self):
        game = Game(load_config())
        display = FakeDisplay()
        commands = ["build 1", "2", "back", "1", "build 1", "menu", "quit"]
        with patch("builtins.input", side_effect=commands), redirect_stdout(io.StringIO()):
            self.assertEqual(main.run_game(game, display), 0)
        self.assertEqual(display.frames[0], load_screen("title"))
        self.assertEqual(display.frames[0], display.frames[1])
        self.assertNotEqual(display.frames[1], display.frames[2])
        self.assertEqual(display.frames[0], display.frames[3])
        self.assertNotEqual(display.frames[3], display.frames[4])
        self.assertEqual(display.frames[-1], load_screen("title"))
        self.assertEqual((game.state, game.turn, game.towers), ("title", 1, [0, 0, 0]))

    def test_help_preserves_an_active_game(self):
        game = Game(load_config())
        game.start()
        game.build(1)
        before = deepcopy(vars(game))
        display = FakeDisplay()
        with patch("builtins.input", side_effect=["help", "end", "", "quit"]), redirect_stdout(io.StringIO()):
            main.run_game(game, display)
        self.assertEqual(vars(game), before)
        self.assertEqual(display.frames[0], display.frames[-1])
        self.assertEqual(display.frames[1], display.frames[2])

    def test_both_results_use_images_and_allow_retry_or_menu(self):
        for result in ("victory", "defeat"):
            config = load_config()
            if result == "victory":
                config["waves"] = [[None, None, None] for _ in config["waves"]]
            game = Game(config)
            game.start()
            while game.state == "action":
                game.end_turn()
            self.assertEqual(game.state, result)
            display = FakeDisplay()
            with patch("builtins.input", side_effect=["build 1", "2", "1", "quit"]), redirect_stdout(io.StringIO()):
                main.run_game(game, display)
            self.assertEqual(display.frames[0], load_screen(result))
            self.assertEqual(display.frames[1], load_screen(result))
            self.assertEqual(display.frames[2], load_screen("title"))
            self.assertEqual((game.state, game.turn, game.health), ("action", 1, config["max_health"]))
            # 결과 화면의 첫 번째 버튼은 타이틀을 거치지 않고 재시작한다.
            game.state = result
            with patch("builtins.input", side_effect=["1", "quit"]), redirect_stdout(io.StringIO()):
                main.run_game(game, FakeDisplay())
            self.assertEqual((game.state, game.turn, game.towers), ("action", 1, [0, 0, 0]))

    def test_terminal_commands_refresh_tft_and_restart_clears_objects(self):
        game = Game(load_config())
        game.start()
        display = FakeDisplay()
        commands = ["build 1", "end", "new", "quit"]
        with patch("builtins.input", side_effect=commands), redirect_stdout(io.StringIO()):
            self.assertEqual(main.run_game(game, display), 0)
        self.assertEqual(len(display.frames), 4)
        self.assertNotEqual(display.frames[0], display.frames[1])
        self.assertNotEqual(display.frames[1], display.frames[2])
        self.assertEqual((game.turn, game.towers, game.enemies), (1, [0, 0, 0], []))

    def test_check_does_not_open_hardware_even_with_tft_flag(self):
        with patch.object(sys, "argv", ["main.py", "--tft", "--check"]):
            with patch("hardware.Hardware", side_effect=AssertionError("No hardware in check mode")):
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(main.main(), 0)

    def test_ctrl_c_closes_the_display(self):
        display = FakeDisplay()
        with patch.object(sys, "argv", ["main.py", "--tft"]):
            with patch("hardware.Hardware", return_value=display):
                with patch("builtins.input", side_effect=KeyboardInterrupt), redirect_stdout(io.StringIO()):
                    self.assertEqual(main.main(), 0)
        self.assertTrue(display.closed)
        self.assertEqual(len(display.frames), 1)
        self.assertEqual(display.frames[0], load_screen("title"))


if __name__ == "__main__":
    unittest.main()
