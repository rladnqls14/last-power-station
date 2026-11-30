"""자원 경계 조건과 전투 처리 순서를 검증한다."""

from copy import deepcopy
import unittest

from config import load_config, validate_config
from game import Enemy, Game


class GameTests(unittest.TestCase):
    def setUp(self):
        self.config = load_config()
        self.config["waves"] = [[None] * 3 for _ in range(12)]
        self.game = Game(self.config)
        self.game.start()

    def assert_unchanged(self, action):
        before = deepcopy(vars(self.game))
        action()
        self.assertEqual(vars(self.game), before)

    def test_build_and_upgrade_spend_one_action_and_exact_cost(self):
        self.game.energy = 20
        self.game.build(1)
        self.assertEqual((self.game.towers, self.game.energy, self.game.actions), ([0, 1, 0], 16, 1))
        self.game.upgrade(1)
        self.assertEqual((self.game.towers, self.game.energy, self.game.actions), ([0, 2, 0], 12, 0))

    def test_insufficient_energy_does_not_change_state(self):
        self.game.energy = 0
        self.assert_unchanged(lambda: self.game.build(0))
        self.game.towers[0] = 1
        self.assert_unchanged(lambda: self.game.upgrade(0))
        self.game.health = 5
        self.assert_unchanged(self.game.repair)

    def test_no_actions_blocks_all_paid_actions(self):
        self.game.actions = 0
        self.game.energy = 100
        self.game.health = 5
        self.game.towers[0] = 1
        self.assert_unchanged(lambda: self.game.build(1))
        self.assert_unchanged(lambda: self.game.upgrade(0))
        self.assert_unchanged(self.game.repair)

    def test_occupied_lane_cannot_be_built_twice(self):
        self.game.energy = 100
        self.game.towers[0] = 1
        self.assert_unchanged(lambda: self.game.build(0))

    def test_missing_or_max_level_tower_cannot_be_upgraded(self):
        self.assert_unchanged(lambda: self.game.upgrade(0))
        self.game.towers[0] = 3
        self.assert_unchanged(lambda: self.game.upgrade(0))

    def test_repair_caps_health_and_rejects_full_health(self):
        self.assert_unchanged(self.game.repair)
        self.game.health = 11
        self.game.repair()
        self.assertEqual((self.game.health, self.game.energy, self.game.actions), (12, 3, 1))

    def test_invalid_lanes_do_not_change_state(self):
        for lane in (-1, 3, "1", True):
            with self.subTest(lane=lane):
                self.assert_unchanged(lambda: self.game.build(lane))
                self.assert_unchanged(lambda: self.game.upgrade(lane))

    def test_only_nearest_enemy_in_same_lane_is_attacked(self):
        self.game.towers[0] = 1
        far = Enemy("normal", 0, 3, 3)
        near = Enemy("normal", 0, 1, 3)
        other = Enemy("normal", 1, 1, 3)
        self.game.enemies = [far, near, other]
        self.game.end_turn()
        self.assertEqual((far.health, near.health, other.health), (3, 1, 3))

    def test_destroyed_enemy_neither_moves_nor_damages_station(self):
        self.game.towers[0] = 1
        enemy = Enemy("normal", 0, 0, 2)
        self.game.enemies = [enemy]
        self.game.end_turn()
        self.assertEqual(self.game.enemies, [])
        self.assertEqual((self.game.health, enemy.cell), (12, 0))

    def test_arriving_enemy_damages_exactly_once(self):
        self.game.enemies = [Enemy("armored", 1, 0, 7)]
        self.game.end_turn()
        self.assertEqual((self.game.health, self.game.enemies), (8, []))
        self.game.end_turn()
        self.assertEqual(self.game.health, 8)

    def test_spawn_is_attacked_then_moves_on_same_turn(self):
        self.game.config["waves"][0][0] = "normal"
        self.game.towers[0] = 1
        self.game.end_turn()
        self.assertEqual(len(self.game.enemies), 1)
        self.assertEqual((self.game.enemies[0].health, self.game.enemies[0].cell), (1, 2))

    def test_early_turn_end_refreshes_actions_and_grants_energy_once(self):
        self.game.end_turn()
        self.assertEqual((self.game.turn, self.game.energy, self.game.actions), (2, 9, 2))

    def test_empty_battlefield_does_not_win_before_last_wave(self):
        self.game.end_turn()
        self.assertEqual(self.game.state, "action")

    def test_remaining_enemies_continue_after_turn_twelve_without_new_spawns(self):
        self.game.turn = 12
        self.game.enemies = [Enemy("normal", 0, 2, 3)]
        self.game.end_turn()
        self.assertEqual((self.game.state, self.game.turn, len(self.game.enemies)), ("action", 13, 1))
        self.assertEqual(self.game.upcoming, [None, None, None])
        self.game.end_turn()
        self.game.end_turn()
        self.assertEqual((self.game.state, self.game.health), ("victory", 10))

    def test_wins_after_last_enemy_is_destroyed(self):
        self.game.turn = 12
        self.game.towers[0] = 3
        self.game.enemies = [Enemy("normal", 0, 1, 3)]
        self.game.end_turn()
        self.assertEqual((self.game.state, self.game.enemies), ("victory", []))

    def test_defeat_takes_priority_over_empty_battlefield(self):
        self.game.turn = 12
        self.game.health = 1
        self.game.enemies = [Enemy("normal", 0, 0, 3)]
        self.game.end_turn()
        self.assertEqual((self.game.state, self.game.health, self.game.enemies), ("defeat", 0, []))

    def test_non_action_states_reject_commands(self):
        for state in ("title", "battle", "victory", "defeat"):
            with self.subTest(state=state):
                self.game.state = state
                self.assert_unchanged(lambda: self.game.build(0))
                self.assert_unchanged(lambda: self.game.upgrade(0))
                self.assert_unchanged(self.game.repair)
                self.assert_unchanged(self.game.end_turn)

    def test_restart_discards_previous_game_state(self):
        self.game.turn = 15
        self.game.health = 0
        self.game.energy = 100
        self.game.actions = 0
        self.game.state = "defeat"
        self.game.towers[1] = 3
        self.game.enemies.append(Enemy("armored", 2, 1, 7))
        self.game.start()
        fresh = Game(self.config)
        fresh.start()
        self.assertEqual(vars(self.game), vars(fresh))

    def test_games_do_not_share_config_or_mutable_state(self):
        other = Game(self.config)
        self.game.config["waves"][0][0] = "normal"
        self.game.towers[0] = 1
        self.assertEqual(other.config["waves"][0][0], None)
        self.assertEqual(other.towers, [0, 0, 0])


class ConfigTests(unittest.TestCase):
    def test_rejects_bad_wave_shape_and_unknown_enemy(self):
        for wave in (["normal"], ["unknown", None, None], [{}, None, None]):
            config = load_config()
            config["waves"][0] = wave
            with self.subTest(wave=wave), self.assertRaises(ValueError):
                validate_config(config)

    def test_rejects_missing_keys_invalid_counts_and_non_integer_values(self):
        for key, value in (("max_health", -1), ("actions_per_turn", True),
                           ("tower_damage", [2, 3]), ("waves", [])):
            config = load_config()
            config[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                validate_config(config)
        config = load_config()
        del config["build_cost"]
        with self.assertRaises(ValueError):
            validate_config(config)


if __name__ == "__main__":
    unittest.main()
