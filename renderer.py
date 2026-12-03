"""메뉴 이미지를 표시하고 게임 상태를 도형과 글자로 그린다."""

from assets import load_screen

WIDTH = HEIGHT = 240
BACKGROUND = 0x0841
PANEL = 0x10A3
GRID = 0x4208
WHITE = 0xFFFF
MUTED = 0xAD55
BLUE = 0x249F
CYAN = 0x07FF
GREEN = 0x07E0
RED = 0xF986
YELLOW = 0xFFE0
LANE_Y = (56, 100, 144)
CELL_X = (76, 112, 148, 184)

# 임시 5×7 글꼴: 각 행의 다섯 비트가 글자 모양이다.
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
    def draw(self, game, selected_lane=0, message=""):
        if game.state in self.screens:
            return self.screens[game.state]
        if game.config["lanes"] != 3 or game.config["cells"] != 4:
            raise ValueError("The first TFT layout requires 3 lanes and 4 cells.")
        if type(selected_lane) is not int or not 0 <= selected_lane < 3:
            raise ValueError("Selected lane must be 0, 1, or 2.")
        self.clear()
        self._status(game)
        self._battlefield(game, selected_lane)
        self._footer(game, message)
        return bytes(self.buffer)

    def draw_help(self, config):
        self.clear()
        self.text(12, 12, "HOW TO PLAY", YELLOW, scale=2)
        lines = (
            f"DEFEND {config['lanes']} LANES FOR {len(config['waves'])} WAVES.",
            f"TAKE {config['actions_per_turn']} ACTIONS PER TURN.",
            "BUILD N: PLACE A TOWER IN LANE N",
            "UPGRADE N: STRENGTHEN THAT TOWER",
            "REPAIR: RESTORE STATION HEALTH",
            "END: SPAWN / FIRE / MOVE",
            "N: NORMAL, A: ARMORED ENEMY",
            "CLEAR ALL ENEMIES TO WIN.",
            "HP 0: DEFEAT. NEW: RESTART.",
        )
        for index, line in enumerate(lines):
            self.text(12, 45 + index * 17, line, max_width=216)
        self.text(12, 218, "BACK / ENTER: RETURN", YELLOW)
        return bytes(self.buffer)

    def _status(self, game):
        self.rectangle(0, 0, WIDTH, 41, PANEL)
        self.text(8, 4, "LAST POWER STATION")
        turn = f"TURN {game.turn}/{len(game.config['waves'])}"
        self.text(WIDTH - 8 - len(turn) * 6, 4, turn, YELLOW)
        self.text(8, 16, f"HP {game.health}", scale=2, max_width=76)
        self.text(94, 16, f"E {game.energy}", scale=2, max_width=68)
        self.text(170, 16, f"AP {game.actions}", scale=2, max_width=62)
        self.rectangle(8, 34, 224, 4, GRID)
        health = max(0, min(game.health, game.config["max_health"]))
        self.rectangle(8, 34, 224 * health // game.config["max_health"], 4, GREEN)

    def _battlefield(self, game, selected_lane):
        self.text(4, 45, "BASE", MUTED)
        self.text(40, 45, "TWR", MUTED)
        self.text(214, 45, "NEXT", MUTED)
        self.rectangle(8, 78, 18, 86, BLUE)
        self.rectangle(9, 64, 5, 16, BLUE)
        self.rectangle(19, 70, 5, 10, BLUE)
        for y in (97, 109, 121):
            self.rectangle(11, y, 4, 4, WHITE)
            self.rectangle(19, y, 4, 4, WHITE)

        upcoming = game.upcoming
        for lane, level in enumerate(game.towers):
            y = LANE_Y[lane]
            if lane == selected_lane:
                self.outline(35, y - 2, 203, 36, YELLOW)
            self.text(29, y + 12, lane + 1)
            self.outline(39, y + 3, 28, 26, GRID)
            if level:
                self.rectangle(47, y + 10, 10, 16, CYAN)
                self.rectangle(55, y + 13, 14, 4, CYAN)
                self.text(41, y + 5, level)
            for cell, x in enumerate(CELL_X):
                self.outline(x, y, 30, 32, GRID)
                self.text(x + 12, y + 12, cell + 1, MUTED)
            kind = upcoming[lane]
            color = RED if kind == "normal" else YELLOW if kind == "armored" else MUTED
            self.text(225, y + 12, kind[0] if kind else "-", color)

        for enemy in game.enemies:
            x, y = CELL_X[enemy.cell], LANE_Y[enemy.lane]
            color = RED if enemy.kind == "normal" else YELLOW
            self.rectangle(x + 3, y + 4, 24, 22, color)
            if enemy.kind == "armored":
                self.outline(x + 5, y + 6, 20, 18, WHITE)
            self.text(x + 6, y + 12, f"{enemy.kind[0]}{enemy.health}", BACKGROUND, max_width=20)
            maximum = game.config["enemies"][enemy.kind]["health"]
            health = max(0, min(enemy.health, maximum))
            self.rectangle(x + 3, y + 28, 24, 3, GRID)
            self.rectangle(x + 3, y + 28, 24 * health // maximum, 3, GREEN)

    def _footer(self, game, message):
        self.rectangle(0, 184, WIDTH, 56, PANEL)
        label = {"title": "START", "action": "READY", "battle": "BATTLE",
                 "victory": "VICTORY", "defeat": "DEFEAT"}[game.state]
        color = GREEN if game.state == "victory" else RED if game.state == "defeat" else WHITE
        self.text(8, 190, label, color, scale=2)
        first, second = game.config["upgrade_costs"]
        costs = f"BUILD {game.config['build_cost']}  UP {first}/{second}  FIX {game.config['repair_cost']}"
        self.text(8, 211, costs, MUTED, max_width=224)
        self.text(8, 226, message or "BUILD N / END / NEW", max_width=224)
