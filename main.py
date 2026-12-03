"""콘솔 명령으로 게임을 조작하고 선택적으로 TFT 화면을 갱신한다."""

import argparse
from contextlib import ExitStack
import sys

from config import load_config
from game import Game
from renderer import Renderer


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


def run_game(game, display=None):
    renderer = Renderer() if display is not None else None
    selected_lane = 0
    message = ""
    showing_help = False
    print(HELP)

    while True:
        if showing_help:
            print("\n[How to play] Defend 3 lanes. Build/upgrade towers, repair, then end the turn.")
            print("Survive all waves and clear every enemy. HP 0 means defeat. back / Enter: Return")
        else:
            show_status(game)
        if display is not None:
            frame = renderer.draw_help(game.config) if showing_help else renderer.draw(game, selected_lane, message)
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
            else:
                print("Type back or press Enter to return.")
            continue
        if len(parts) == 1 and game.state in ("title", "victory", "defeat"):
            if command == "1":
                command = "start"
            elif command == "2":
                command = "help" if game.state == "title" else "menu"
        if command in ("build", "upgrade") and len(parts) == 2:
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
            message = game.repair()
            print(message)
        elif command == "end":
            events = game.end_turn()
            message = events[-1] if events else "Turn complete."
            print("\n".join(events))
        elif command in ("new", "start", "retry"):
            game.start()
            selected_lane = 0
            message = "New game."
        elif command == "help":
            showing_help = True
            print(HELP)
        elif command == "menu":
            game.return_to_title()
            selected_lane = 0
            message = ""
        elif command != "status":
            message = "Unknown command. Type help."
            print(message)


def main() -> int:
    parser = argparse.ArgumentParser(description="Last Power Station")
    parser.add_argument("--check", action="store_true", help="Validate config and show initial state without hardware")
    parser.add_argument("--tft", action="store_true", help="Draw game state on the TFT; commands are still entered in the terminal")
    parser.add_argument("--bgr", action="store_true", help="Use alternate panel red/blue order with --tft")
    parser.add_argument("--rotation", type=int, choices=(0, 180), default=180)
    args = parser.parse_args()
    try:
        game = Game(load_config())
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if not args.tft or args.check:
        game.start()
    if args.check:
        show_status(game)
        return 0

    try:
        with ExitStack() as resources:
            display = None
            if args.tft:
                from hardware import Hardware
                display = resources.enter_context(Hardware(rotation=args.rotation, bgr=args.bgr))
                print("TFT game view. Enter commands in this terminal; physical buttons are not connected yet.")
            return run_game(game, display)
    except KeyboardInterrupt:
        print("\nGoodbye.")
        return 0
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Game failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
