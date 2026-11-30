"""게임 수치와 출현표를 읽고 기본 형식을 확인한다."""

import json
from pathlib import Path


def load_config(path: str | Path | None = None) -> dict:
    source = Path(path) if path is not None else Path(__file__).with_name("config.json")
    with source.open(encoding="utf-8") as stream:
        config = json.load(stream)
    validate_config(config)
    return config


def validate_config(config: dict) -> None:
    if not isinstance(config, dict):
        raise ValueError("The config must be a JSON object.")

    required = {
        "lanes", "cells", "max_health", "initial_energy", "energy_per_turn",
        "actions_per_turn", "build_cost", "upgrade_costs", "tower_damage",
        "repair_cost", "repair_amount", "enemies", "waves",
    }
    if missing := required - config.keys():
        raise ValueError(f"Missing config keys: {', '.join(sorted(missing))}")

    for key in ("lanes", "cells", "max_health", "actions_per_turn", "build_cost",
                "repair_cost", "repair_amount", "initial_energy", "energy_per_turn"):
        minimum = 0 if key in ("initial_energy", "energy_per_turn") else 1
        if type(config[key]) is not int or config[key] < minimum:
            raise ValueError(f"{key} must be an integer >= {minimum}.")

    for key, count in (("tower_damage", 3), ("upgrade_costs", 2)):
        values = config[key]
        if (not isinstance(values, list) or len(values) != count
                or any(type(value) is not int or value <= 0 for value in values)):
            raise ValueError(f"{key} must contain {count} positive integers.")

    enemies = config["enemies"]
    if not isinstance(enemies, dict) or set(enemies) != {"normal", "armored"}:
        raise ValueError("enemies must define normal and armored.")
    for kind, stats in enemies.items():
        if (not isinstance(stats, dict)
                or any(type(stats.get(key)) is not int or stats[key] <= 0
                       for key in ("health", "damage"))):
            raise ValueError(f"Invalid enemy stats: {kind}")

    waves = config["waves"]
    if not isinstance(waves, list) or len(waves) != 12:
        raise ValueError("waves must contain exactly 12 turns.")
    for number, wave in enumerate(waves, 1):
        if not isinstance(wave, list) or len(wave) != config["lanes"]:
            raise ValueError(f"Turn {number} must have one entry per lane.")
        if any(kind is not None and (not isinstance(kind, str) or kind not in enemies)
               for kind in wave):
            raise ValueError(f"Unknown enemy in turn {number}.")
