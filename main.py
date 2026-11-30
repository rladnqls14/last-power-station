"""콘솔에서 규칙을 실행하고 확인하는 개발용 진입점."""

import argparse

from config import load_config
from game import Game


HELP = """Commands:
  build N     Build a tower in lane N (1-based)
  upgrade N   Upgrade a tower in lane N
  repair      Repair the power station
  end         Resolve the current turn
  status      Show the battlefield
  new         Restart from the initial state
  help        Show commands
  quit        Exit
"""


def show_status(game: Game) -> None:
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Last Power Station - console foundation")
    parser.add_argument("--check", action="store_true", help="Validate config, show initial state, and exit")
    args = parser.parse_args()
    try:
        game = Game(load_config())
    except (OSError, ValueError) as error:
        parser.error(str(error))
    game.start()
    print("Last Power Station - console prototype (TFT integration pending)")
    show_status(game)
    if args.check:
        return 0
    print(HELP)

    while True:
        try:
            parts = input("\n> ").strip().lower().split()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            return 0
        if not parts:
            continue
        command = parts[0]
        if command in ("build", "upgrade") and len(parts) == 2:
            try:
                lane = int(parts[1]) - 1
            except ValueError:
                print("Use a lane number, for example: build 1")
                continue
            action = game.build if command == "build" else game.upgrade
            print(action(lane))
        elif len(parts) != 1:
            print("Invalid command. Type help.")
            continue
        elif command == "repair":
            print(game.repair())
        elif command == "end":
            print("\n".join(game.end_turn()))
        elif command == "new":
            game.start()
        elif command == "help":
            print(HELP)
        elif command == "quit":
            return 0
        elif command != "status":
            print("Unknown command. Type help.")
            continue
        show_status(game)


if __name__ == "__main__":
    raise SystemExit(main())
