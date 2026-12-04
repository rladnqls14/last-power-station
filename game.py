"""장치에 의존하지 않는 게임 상태, 행동, 턴 처리."""

from copy import deepcopy
from dataclasses import dataclass

from config import validate_config


@dataclass
class Enemy:
    kind: str
    lane: int
    cell: int
    health: int


@dataclass
class BattleScene:
    game: "Game"
    phase: str
    marks: tuple


class Game:
    def __init__(self, config: dict):
        validate_config(config)
        self.config = deepcopy(config)
        self._reset("title")

    def _reset(self, state: str) -> None:
        self.state = state
        self.turn = 1
        self.health = self.config["max_health"]
        self.energy = self.config["initial_energy"]
        self.actions = self.config["actions_per_turn"]
        self.towers = [0] * self.config["lanes"]
        self.enemies: list[Enemy] = []

    def start(self) -> None:
        self._reset("action")

    def return_to_title(self) -> None:
        self._reset("title")

    @property
    def upcoming(self) -> list[str | None]:
        if self.turn <= len(self.config["waves"]):
            return list(self.config["waves"][self.turn - 1])
        return [None] * self.config["lanes"]

    # 행동 조건 확인과 자원 변경
    def _action_error(self, cost: int, lane: int | None = None) -> str | None:
        if self.state != "action":
            return "Start a new game before taking an action."
        if lane is not None and (type(lane) is not int or not 0 <= lane < len(self.towers)):
            return "Invalid lane."
        if self.actions <= 0:
            return "No actions left. End the turn."
        if self.energy < cost:
            return "Not enough energy."
        return None

    def _spend(self, cost: int) -> None:
        self.energy -= cost
        self.actions -= 1

    def build(self, lane: int) -> str:
        cost = self.config["build_cost"]
        if error := self._action_error(cost, lane):
            return error
        if self.towers[lane] != 0:
            return "This lane already has a tower."
        self._spend(cost)
        self.towers[lane] = 1
        return f"Built a tower in lane {lane + 1}."

    def upgrade(self, lane: int) -> str:
        if error := self._action_error(0, lane):
            return error
        level = self.towers[lane]
        if level == 0:
            return "Build a tower first."
        if level == len(self.config["tower_damage"]):
            return "This tower is already at maximum level."
        cost = self.config["upgrade_costs"][level - 1]
        if error := self._action_error(cost, lane):
            return error
        self._spend(cost)
        self.towers[lane] += 1
        return f"Upgraded lane {lane + 1} to level {level + 1}."

    def repair(self) -> str:
        cost = self.config["repair_cost"]
        if error := self._action_error(cost):
            return error
        if self.health == self.config["max_health"]:
            return "The power station is already at full health."
        self._spend(cost)
        self.health = min(self.config["max_health"], self.health + self.config["repair_amount"])
        return "Repaired the power station."

    # 출현 → 공격 → 처치 → 이동 → 피해 → 승패
    def end_turn(self, *, scenes=None) -> list[str]:
        if self.state != "action":
            return ["Start a new game before ending a turn."]
        self.state = "battle"
        events = []

        # 표시용 복사본만 저장한다. 연출에서 전투를 다시 계산하지 않는다.
        def record(phase, marks=()):
            if scenes is not None:
                scenes.append(BattleScene(deepcopy(self), phase, tuple(marks)))

        spawned = []
        for lane, kind in enumerate(self.upcoming):
            if kind is not None:
                self.enemies.append(Enemy(kind, lane, self.config["cells"] - 1,
                                          self.config["enemies"][kind]["health"]))
                events.append(f"Lane {lane + 1}: {kind} appeared.")
                spawned.append((lane, self.config["cells"] - 1))
        if spawned:
            record("spawn", spawned)

        shots = []
        for lane, level in enumerate(self.towers):
            targets = [enemy for enemy in self.enemies if enemy.lane == lane and enemy.health > 0]
            if level > 0 and targets:
                target = min(targets, key=lambda enemy: enemy.cell)
                damage = self.config["tower_damage"][level - 1]
                target.health = max(0, target.health - damage)
                events.append(f"Lane {lane + 1}: tower dealt {damage} damage to {target.kind}.")
                shots.append((lane, target.cell, damage))
        if shots:
            record("fire", shots)

        destroyed = []
        for enemy in self.enemies:
            if enemy.health <= 0:
                events.append(f"Lane {enemy.lane + 1}: {enemy.kind} destroyed.")
                destroyed.append((enemy.lane, enemy.cell))
        self.enemies = [enemy for enemy in self.enemies if enemy.health > 0]
        if destroyed:
            record("destroy", destroyed)
        if self.enemies:
            record("move")

        survivors = []
        hits = []
        for enemy in self.enemies:
            enemy.cell -= 1
            if enemy.cell < 0:
                damage = self.config["enemies"][enemy.kind]["damage"]
                self.health = max(0, self.health - damage)
                events.append(f"Lane {enemy.lane + 1}: power station took {damage} damage.")
                hits.append((enemy.lane, damage))
            else:
                survivors.append(enemy)
        self.enemies = survivors
        if hits:
            record("hit", hits)

        if self.health <= 0:
            self.state = "defeat"
            events.append("Defeat. The power station was destroyed.")
        elif self.turn >= len(self.config["waves"]) and not self.enemies:
            self.state = "victory"
            events.append("Victory. The power station survived.")
        else:
            self.turn += 1
            self.energy += self.config["energy_per_turn"]
            self.actions = self.config["actions_per_turn"]
            self.state = "action"
        return events
