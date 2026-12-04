"""터미널 또는 물리 버튼으로 게임을 조작하고 TFT 화면을 갱신한다."""

import argparse
from contextlib import ExitStack
import sys
from time import monotonic, sleep

from config import load_config
from game import Game
from renderer import Renderer
from inputs import ACTIONS, HELP_PAGES, ButtonInput, Controls


HELP = """Commands:
  start       Start a game from the title screen
  build N     Build a tower in lane N (1-based)
  upgrade N   Upgrade a tower in lane N
  repair      Repair the power station
  end         Resolve the current turn
  status      Show the battlefield
  new         Restart from the initial state
  menu        Return to the title (clears current game)
  help        Show how to play; back or Enter returns
  quit        Exit
"""


def show_status(game: Game) -> None:
    if game.state == "title":
        print("\n[Title] 1 / start: Play | 2 / help: How to play | quit: Exit")
        return
    if game.state in ("victory", "defeat"):
        print(f"\n[{game.state.upper()}] Turn {game.turn} | HP {game.health}")
        print("1 / new: Play again | 2 / menu: Main menu | quit: Exit")
        return
    print(f"\n[{game.state}] Turn {game.turn} | HP {game.health}/{game.config['max_health']}"
          f" | Energy {game.energy} | Actions {game.actions}")
    for lane, level in enumerate(game.towers):
        cells = []
        for cell in range(game.config["cells"]):
            enemies = [f"{enemy.kind[0].upper()}{enemy.health}"
                       for enemy in game.enemies if enemy.lane == lane and enemy.cell == cell]
            cells.append("/".join(enemies) or "--")
        print(f"Lane {lane + 1} T{level} | {' | '.join(cells)} | next: {game.upcoming[lane] or '-'}")
    print("N = normal, A = armored; number = HP. Power station is to the left.")


def play_battle(renderer, display, scenes, selected_lane, physical_buttons=False):
    durations = {"spawn": 0.35, "fire": 0.35, "destroy": 0.25, "move": 0.45, "hit": 0.35}
    for scene in scenes:
        display.show(renderer.draw_battle(scene, selected_lane, 0))
        started = monotonic()
        last_step = 0
        while True:
            if physical_buttons:
                display.read_buttons()
            elapsed = monotonic() - started
            progress = min(1.0, elapsed / durations[scene.phase])
            step = int(progress * 9)
            if scene.phase == "move" and step != last_step:
                display.show(renderer.draw_battle(scene, selected_lane, step / 9))
                last_step = step
            if progress >= 1:
                break
            sleep(0.01)


def run_game(game, display=None):
    renderer = Renderer() if display is not None else None
    selected_lane = 0
    selected_action = "build"
    message = ""
    showing_help = False
    help_page = 0
    print(HELP)

    while True:
        if showing_help:
            print("\n[How to play] Defend 3 lanes. Build/upgrade towers, repair, then end the turn.")
            print(f"Page {help_page + 1}/{HELP_PAGES}. next / prev: Page | back / Enter: Return")
        else:
            show_status(game)
        if display is not None:
            frame = renderer.draw_help(game.config, page=help_page) if showing_help else renderer.draw(game, selected_lane, message, selected_action)
            display.show(frame)
        try:
            parts = input("\n> ").strip().lower().split()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            return 0
        if not parts:
            showing_help = False
            continue
        command = parts[0]
        if command == "quit" and len(parts) == 1:
            return 0
        if showing_help:
            if len(parts) == 1 and command in ("back", "menu", "2"):
                showing_help = False
            elif len(parts) == 1 and command in ("next", "prev"):
                help_page = (help_page + (1 if command == "next" else -1)) % HELP_PAGES
            else:
                print("Type back or press Enter to return.")
            continue
        if len(parts) == 1 and game.state in ("title", "victory", "defeat"):
            if command == "1":
                command = "start"
            elif command == "2":
                command = "help" if game.state == "title" else "menu"
        if command in ("build", "upgrade") and len(parts) == 2:
            selected_action = command
            try:
                lane = int(parts[1]) - 1
            except ValueError:
                message = "Use a lane number, for example: build 1"
                print(message)
                continue
            if 0 <= lane < game.config["lanes"]:
                selected_lane = lane
            action = game.build if command == "build" else game.upgrade
            message = action(lane)
            print(message)
        elif len(parts) != 1:
            message = "Invalid command. Type help."
            print(message)
        elif command == "repair":
            selected_action = "repair"
            message = game.repair()
            print(message)
        elif command == "end":
            selected_action = "end"
            scenes = [] if display is not None else None
            events = game.end_turn(scenes=scenes)
            message = events[-1] if events else "Turn complete."
            print("\n".join(events))
            if scenes:
                play_battle(renderer, display, scenes, selected_lane)
        elif command in ("new", "start", "retry"):
            game.start()
            selected_lane = 0
            selected_action = "build"
            message = "New game."
        elif command == "help":
            showing_help = True
            help_page = 0
            print(HELP)
        elif command == "menu":
            game.return_to_title()
            selected_lane = 0
            selected_action = "build"
            message = ""
        elif command != "status":
            message = "Unknown command. Type help."
            print(message)


def run_buttons(game, display):
    controls = Controls(game)
    buttons = ButtonInput()
    renderer = Renderer()
    dirty = True
    print("Button mode: release all buttons first. A/center confirms, B opens the pause menu or goes back.", flush=True)
    print("Up/down: lane or menu. Left/right: action. Ctrl+C in this terminal exits.", flush=True)
    while True:
        if dirty:
            if controls.showing_help:
                frame = renderer.draw_help(game.config, buttons=True, page=controls.help_page)
            elif controls.paused:
                frame = renderer.draw_pause(game, controls.pause_menu)
            else:
                frame = renderer.draw(game, controls.lane, controls.message, ACTIONS[controls.action], controls.menu)
            display.show(frame)
            dirty = False
        key = buttons.update(display.read_buttons(), monotonic())
        if key is not None:
            dirty = controls.handle(key)
            print(f"{key}: {game.state}, lane {controls.lane + 1}, {ACTIONS[controls.action]} | {controls.message}", flush=True)
            if controls.scenes:
                play_battle(renderer, display, controls.scenes, controls.lane, physical_buttons=True)
                controls.scenes.clear()
                buttons = ButtonInput()
        sleep(0.01)


def main() -> int:
    parser = argparse.ArgumentParser(description="Last Power Station")
    parser.add_argument("--check", action="store_true", help="Validate config and show initial state without hardware")
    parser.add_argument("--tft", action="store_true", help="Draw game state on the TFT; commands are still entered in the terminal")
    parser.add_argument("--buttons", action="store_true", help="Use the TFT with physical joystick and buttons")
    parser.add_argument("--bgr", action="store_true", help="Use alternate panel red/blue order with --tft")
    parser.add_argument("--rotation", type=int, choices=(0, 180), default=180)
    args = parser.parse_args()
    use_tft = args.tft or args.buttons
    try:
        game = Game(load_config())
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if not use_tft or args.check:
        game.start()
    if args.check:
        show_status(game)
        return 0

    try:
        with ExitStack() as resources:
            display = None
            if use_tft:
                from hardware import Hardware
                display = resources.enter_context(Hardware(rotation=args.rotation, bgr=args.bgr, buttons=args.buttons))
                if args.buttons:
                    return run_buttons(game, display)
                print("TFT terminal mode. Enter commands in this terminal.")
            return run_game(game, display)
    except KeyboardInterrupt:
        print("\nGoodbye.")
        return 0
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Game failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
