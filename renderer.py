"""배경과 투명 스프라이트 위에 게임 수치와 선택 상태를 그린다."""

from assets import load_screen, load_sprite
from math import isqrt
from guide import Guide
from inputs import ACTIONS

WIDTH = HEIGHT = 240
BACKGROUND = 0x0841
PANEL = 0x10A3
GRID = 0x4208
WHITE = 0xFFFF
MUTED = 0xAD55
CYAN = 0x07FF
GREEN = 0x07E0
RED = 0xF986
YELLOW = 0xFFE0
LANE_Y = (73, 111, 148)
CELL_X = (84, 114, 144, 174)
CELL_WIDTH = 30
PREVIEW_X = 221
BUTTON_X = (4, 65, 125, 185)

# 5×7 글꼴: 각 행의 다섯 비트가 글자 모양이다.
FONT = {
    " ": (0, 0, 0, 0, 0, 0, 0),
    "A": (14, 17, 17, 31, 17, 17, 17),
    "B": (30, 17, 17, 30, 17, 17, 30),
    "C": (14, 17, 16, 16, 16, 17, 14),
    "D": (30, 17, 17, 17, 17, 17, 30),
    "E": (31, 16, 16, 30, 16, 16, 31),
    "F": (31, 16, 16, 30, 16, 16, 16),
    "G": (14, 17, 16, 23, 17, 17, 15),
    "H": (17, 17, 17, 31, 17, 17, 17),
    "I": (14, 4, 4, 4, 4, 4, 14),
    "J": (7, 2, 2, 2, 18, 18, 12),
    "K": (17, 18, 20, 24, 20, 18, 17),
    "L": (16, 16, 16, 16, 16, 16, 31),
    "M": (17, 27, 21, 21, 17, 17, 17),
    "N": (17, 25, 25, 21, 19, 19, 17),
    "O": (14, 17, 17, 17, 17, 17, 14),
    "P": (30, 17, 17, 30, 16, 16, 16),
    "Q": (14, 17, 17, 17, 21, 18, 13),
    "R": (30, 17, 17, 30, 20, 18, 17),
    "S": (15, 16, 16, 14, 1, 1, 30),
    "T": (31, 4, 4, 4, 4, 4, 4),
    "U": (17, 17, 17, 17, 17, 17, 14),
    "V": (17, 17, 17, 17, 17, 10, 4),
    "W": (17, 17, 17, 21, 21, 21, 10),
    "X": (17, 17, 10, 4, 10, 17, 17),
    "Y": (17, 17, 10, 4, 4, 4, 4),
    "Z": (31, 1, 2, 4, 8, 16, 31),
    "0": (14, 17, 19, 21, 25, 17, 14),
    "1": (4, 12, 4, 4, 4, 4, 14),
    "2": (14, 17, 1, 2, 4, 8, 31),
    "3": (30, 1, 1, 14, 1, 1, 30),
    "4": (2, 6, 10, 18, 31, 2, 2),
    "5": (31, 16, 16, 30, 1, 1, 30),
    "6": (14, 16, 16, 30, 17, 17, 14),
    "7": (31, 1, 2, 4, 8, 8, 8),
    "8": (14, 17, 17, 14, 17, 17, 14),
    "9": (14, 17, 17, 15, 1, 1, 14),
    "/": (1, 2, 2, 4, 8, 8, 16),
    "-": (0, 0, 0, 31, 0, 0, 0),
    "+": (0, 4, 4, 31, 4, 4, 0),
    ":": (0, 4, 4, 0, 4, 4, 0),
    ".": (0, 0, 0, 0, 0, 12, 12),
    "!": (4, 4, 4, 4, 4, 0, 4),
    "?": (14, 17, 1, 2, 4, 0, 4),
    "'": (4, 4, 8, 0, 0, 0, 0),
}


class Renderer:
    def __init__(self):
        self.buffer = bytearray(WIDTH * HEIGHT * 2)
        self.screens = {name: load_screen(name) for name in ("title", "victory", "defeat")}
        self.battle_background = load_screen("battle_background")
        # 네 이동 칸을 조금 줄여 오른쪽에 출현 예고 공간을 확보한다.
        background = bytearray(self.battle_background)
        for y in range(68, 181):
            for x in range(120):
                source = (y * WIDTH + 84 + x * 150 // 120) * 2
                target = (y * WIDTH + 84 + x) * 2
                background[target:target + 2] = self.battle_background[source:source + 2]
        self.battle_background = bytes(background)
        self.towers = [load_sprite(f"tower_{level}") for level in (1, 2, 3)]
        self.enemies = {kind: load_sprite(f"enemy_{kind}") for kind in ("normal", "armored")}
        self.guide = Guide(self)

    def clear(self, color=BACKGROUND):
        self.buffer[:] = color.to_bytes(2, "big") * (WIDTH * HEIGHT)

    def rectangle(self, x, y, width, height, color):
        left, top = max(0, x), max(0, y)
        right, bottom = min(WIDTH, x + width), min(HEIGHT, y + height)
        if left >= right or top >= bottom:
            return
        row = color.to_bytes(2, "big") * (right - left)
        for screen_y in range(top, bottom):
            start = (screen_y * WIDTH + left) * 2
            self.buffer[start:start + len(row)] = row

    def outline(self, x, y, width, height, color):
        self.rectangle(x, y, width, 1, color)
        self.rectangle(x, y + height - 1, width, 1, color)
        self.rectangle(x, y, 1, height, color)
        self.rectangle(x + width - 1, y, 1, height, color)

    def circle(self, x, y, radius, color):
        for dy in range(-radius, radius + 1):
            half_width = isqrt(radius * radius - dy * dy)
            self.rectangle(x - half_width, y + dy, half_width * 2 + 1, 1, color)

    def sprite(self, image, x, y, size=None):
        width, height = size or (image.width, image.height)
        if width < 1 or height < 1:
            raise ValueError("Sprite size must be positive.")
        for screen_y in range(max(0, y), min(HEIGHT, y + height)):
            for screen_x in range(max(0, x), min(WIDTH, x + width)):
                source_y = (screen_y - y) * image.height // height
                source_x = (screen_x - x) * image.width // width
                source = (source_y * image.width + source_x) * 4
                red, green, blue, alpha = image.rgba[source:source + 4]
                if alpha == 0:
                    continue
                target = (screen_y * WIDTH + screen_x) * 2
                if alpha < 255:
                    background = int.from_bytes(self.buffer[target:target + 2], "big")
                    old = ((background >> 11) * 255 // 31,
                           ((background >> 5) & 63) * 255 // 63, (background & 31) * 255 // 31)
                    red, green, blue = ((value * alpha + before * (255 - alpha) + 127) // 255
                                        for value, before in zip((red, green, blue), old))
                color = ((red & 0xF8) << 8) | ((green & 0xFC) << 3) | (blue >> 3)
                self.buffer[target:target + 2] = color.to_bytes(2, "big")

    def text(self, x, y, value, color=WHITE, scale=1, max_width=None):
        if type(scale) is not int or scale < 1:
            raise ValueError("Text scale must be a positive integer.")
        value = str(value).upper().replace("\n", " ")
        available = WIDTH - x if max_width is None else max_width
        limit = max(0, available // (6 * scale))
        if len(value) > limit:
            value = value[:limit - 3] + "..." if limit >= 3 else value[:limit]
        for index, character in enumerate(value):
            for row, bits in enumerate(FONT.get(character, FONT["?"])):
                for column in range(5):
                    if bits & (1 << (4 - column)):
                        self.rectangle(x + (index * 6 + column) * scale,
                                       y + row * scale, scale, scale, color)

    # 상태 표시는 게임 데이터를 읽기만 하며 게임 규칙을 실행하지 않는다.
    def draw(self, game, selected_lane=0, message="", selected_action="build", menu_selection=None):
        if game.state in self.screens:
            if menu_selection is None:
                return self.screens[game.state]
            if menu_selection not in (0, 1):
                raise ValueError("Menu selection must be 0 or 1.")
            self.buffer[:] = self.screens[game.state]
            rectangles = ((50, 133, 140, 32), (50, 171, 140, 31)) if game.state == "title" else ((43, 143, 158, 34), (43, 179, 158, 33))
            x, y, width, height = rectangles[menu_selection]
            self.outline(x - 1, y - 1, width + 2, height + 2, CYAN)
            self.outline(x - 2, y - 2, width + 4, height + 4, CYAN)
            for row in range(9):
                self.rectangle(x - 13, y + height // 2 - 4 + row, 9 - abs(4 - row) * 2, 1, CYAN)
            return bytes(self.buffer)
        if game.config["lanes"] != 3 or game.config["cells"] != 4:
            raise ValueError("The first TFT layout requires 3 lanes and 4 cells.")
        if type(selected_lane) is not int or not 0 <= selected_lane < 3:
            raise ValueError("Selected lane must be 0, 1, or 2.")
        if selected_action not in ACTIONS:
            raise ValueError("Unknown selected action.")
        self.buffer[:] = self.battle_background
        self._status(game)
        self._battlefield(game, selected_lane)
        self._spawn_preview(game)
        self._footer(game, selected_lane, message, selected_action)
        return bytes(self.buffer)

    def draw_help(self, config, buttons=False, page=0):
        return self.guide.draw(config, page, buttons)

    def draw_pause(self, game, selection=0):
        return self.guide.pause(game, selection)

    # 실제 전투에서 저장한 상태를 그리며 이동 보간과 효과만 덧붙인다.
    def draw_battle(self, scene, selected_lane=0, progress=0.0):
        progress = max(0.0, min(1.0, progress))
        labels = {"spawn": "ENEMIES INCOMING", "fire": "TOWERS FIRE",
                  "destroy": "ENEMY DESTROYED", "move": "ENEMIES ADVANCE", "hit": "STATION HIT"}
        self.buffer[:] = self.battle_background
        self._status(scene.game)
        self._battlefield(scene.game, selected_lane, progress if scene.phase == "move" else 0)
        self._spawn_preview(scene.game)
        self.rectangle(5, 182, 230, 10, BACKGROUND)
        self.text(8, 184, labels[scene.phase], max_width=224)
        self.rectangle(4, 194, 232, 41, PANEL)
        self.text(12, 209, "RESOLVING TURN", YELLOW)
        self.text(12, 223, "CONTROLS RESUME AFTER BATTLE", MUTED)
        if scene.phase == "spawn":
            for lane, cell in scene.marks:
                self.outline(CELL_X[cell], LANE_Y[lane], 30, 31, CYAN)
        elif scene.phase == "fire":
            for lane, cell, damage in scene.marks:
                x, y = CELL_X[cell] + 15, LANE_Y[lane] + 16
                self.rectangle(77, y - 1, x - 77, 3, YELLOW)
                self.circle(78, y, 4, WHITE)
                self.outline(x - 13, y - 12, 26, 25, RED)
                self.text(x - 8, y - 24, f"-{damage}", YELLOW)
        elif scene.phase == "destroy":
            for lane, cell in scene.marks:
                x, y = CELL_X[cell] + 15, LANE_Y[lane] + 16
                self.circle(x, y, 9, YELLOW)
                self.circle(x, y, 5, RED)
                self.rectangle(x - 12, y, 25, 1, WHITE)
                self.rectangle(x, y - 12, 1, 25, WHITE)
        elif scene.phase == "hit":
            self.outline(3, 69, 40, 110, RED)
            self.outline(4, 70, 38, 108, RED)
            for lane, damage in scene.marks:
                self.rectangle(7, LANE_Y[lane] + 8, 32, 11, BACKGROUND)
                self.text(10, LANE_Y[lane] + 10, f"-{damage}", RED)
        return bytes(self.buffer)

    def _status(self, game):
        self.text(30, 7, "HP")
        self.text(29, 17, f"{game.health}/{game.config['max_health']}", max_width=32)
        self.text(91, 6, "E", YELLOW)
        self.text(89, 16, game.energy, scale=2 if game.energy < 100 else 1, max_width=30)
        self.text(154, 6, "AP")
        self.text(156, 16, game.actions, scale=2 if game.actions < 10 else 1, max_width=24)
        self.text(207, 6, "TURN", YELLOW, max_width=28)
        self.text(204, 21, f"{game.turn}/{len(game.config['waves'])}", max_width=30)
        self.rectangle(9, 26, 48, 3, GRID)
        health = max(0, min(game.health, game.config["max_health"]))
        self.rectangle(9, 26, 48 * health // game.config["max_health"], 3, GREEN)
        self.rectangle(5, 37, 230, 11, BACKGROUND)
        wave = f"NEXT WAVE {game.turn}/{len(game.config['waves'])}"
        if game.turn > len(game.config["waves"]):
            wave = "ALL WAVES SENT"
        if game.state == "battle":
            wave = f"BATTLE - TURN {game.turn}"
        self.text(8, 39, wave, MUTED, max_width=224)

    def _battlefield(self, game, selected_lane, movement=0):
        for lane, level in enumerate(game.towers):
            y = LANE_Y[lane]
            if lane == selected_lane:
                self.outline(48, y - 1, 157, 32, YELLOW)
            if level:
                self.sprite(self.towers[level - 1], 51, y + 4)
                self.rectangle(74, y + 1, 7, 9, BACKGROUND)
                self.text(75, y + 2, level, CYAN)
            else:
                self.rectangle(62, y + 12, 9, 2, MUTED)
                self.rectangle(66, y + 8, 2, 10, MUTED)

        for enemy in game.enemies:
            x, y = CELL_X[enemy.cell], LANE_Y[enemy.lane]
            x -= round(CELL_WIDTH * movement)
            sprite = self.enemies[enemy.kind]
            self.sprite(sprite, x + (CELL_WIDTH - sprite.width) // 2, y + 5)
            maximum = game.config["enemies"][enemy.kind]["health"]
            health = max(0, min(enemy.health, maximum))
            self.rectangle(x + 3, y + 1, 26, 4, BACKGROUND)
            self.rectangle(x + 4, y + 2, 24, 2, GRID)
            self.rectangle(x + 4, y + 2, 24 * health // maximum, 2, GREEN)

    def _spawn_preview(self, game):
        self.rectangle(207, 57, 32, 123, BACKGROUND)
        if game.state == "battle":
            self.text(209, 59, "WAIT", MUTED)
            return
        self.text(209, 59, "NEXT", MUTED)
        for lane, kind in enumerate(game.upcoming):
            y = LANE_Y[lane]
            color = CYAN if kind == "normal" else YELLOW if kind == "armored" else GRID
            self.circle(PREVIEW_X, y + 11, 11, color)
            self.circle(PREVIEW_X, y + 11, 9, PANEL)
            if kind:
                icon = self.enemies[kind]
                width = max(1, icon.width * 16 // max(icon.width, icon.height))
                height = max(1, icon.height * 16 // max(icon.width, icon.height))
                self.sprite(icon, PREVIEW_X - width // 2, y + 11 - height // 2, (width, height))
            else:
                self.text(PREVIEW_X - 2, y + 8, "-", MUTED)
            self.text(PREVIEW_X - 5, y + 24, f"X{int(kind is not None)}", WHITE if kind else MUTED)

    def _footer(self, game, selected_lane, message, selected_action):
        self.rectangle(5, 182, 230, 10, BACKGROUND)
        self.text(8, 184, message or "READY - BUILD N / END", max_width=224)
        level = game.towers[selected_lane]
        upgrade = "--" if level == 0 else "MAX" if level >= len(game.config["tower_damage"]) else f"E{game.config['upgrade_costs'][level - 1]}"
        costs = (f"E{game.config['build_cost']}", upgrade,
                 "FULL" if game.health >= game.config["max_health"] else f"E{game.config['repair_cost']}", "FREE")
        for index, (x, cost) in enumerate(zip(BUTTON_X, costs)):
            color = YELLOW if ACTIONS[index] == selected_action else MUTED
            self.rectangle(x, 194, 51, 9, BACKGROUND)
            self.text(x + 6, 195, cost, color, max_width=42)
            if ACTIONS[index] == selected_action:
                self.outline(x, 205, 51, 29, YELLOW)
