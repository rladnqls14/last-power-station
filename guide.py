"""기존 게임 그림과 도식으로 일시정지 메뉴와 다섯 장의 설명을 그린다."""

from assets import ASSET_DIR, Image, read_png
from functools import lru_cache
from inputs import HELP_PAGES


LABELS = (
    "일시정지", "계속 플레이", "게임 방법", "메인메뉴", "진행 중인 게임은 초기화됩니다",
    "조작 방법", "설치와 강화", "에너지와 수리", "전투 순서", "출현 예고와 목표",
    "레인 선택", "행동 선택", "선택 실행", "메뉴 / 뒤로", "설치", "강화",
    "한 턴에 행동", "턴 종료 시 에너지", "수리 비용", "체력 회복", "출현", "공격", "이동", "피격",
    "턴 종료를 선택하면 자동 진행", "일반형", "중장갑형", "이번 턴에 나올 적",
    "마지막 적까지 막으면 승리", "발전소 체력이 0이면 패배", "페이지", "뒤로", "이동 / 선택", "수리",
)
BG, PANEL, MUTED = 0x0841, 0x10A3, 0xAD55
CYAN, GOLD, RED, GREEN = 0x07FF, 0xFFE0, 0xF986, 0x07E0


@lru_cache(maxsize=1)
def load_labels():
    atlas = read_png((ASSET_DIR / "ui_labels.png").read_bytes(), size=(224, 22 * len(LABELS)))
    return {label: Image(224, 22, atlas.rgba[i * 224 * 22 * 4:(i + 1) * 224 * 22 * 4])
            for i, label in enumerate(LABELS)}


class Guide:
    def __init__(self, renderer):
        self.r = renderer
        self.labels = load_labels()

    def label(self, name, x, y):
        self.r.sprite(self.labels[name], x, y)

    def arrow(self, x, y, direction="right", length=20, color=CYAN):
        r = self.r
        sign = -1 if direction == "left" else 1
        r.rectangle(min(x, x + sign * length), y - 1, length, 3, color)
        for i in range(6):
            r.rectangle(x + sign * (length - i), y - i, 1, i * 2 + 1, color)

    def heart(self, x, y, color=RED):
        r = self.r
        r.circle(x + 5, y + 5, 5, color)
        r.circle(x + 13, y + 5, 5, color)
        for i in range(10):
            r.rectangle(x + i, y + 6 + i, 19 - i * 2, 1, color)

    def pause(self, game, selection):
        if selection not in range(3):
            raise ValueError("Invalid pause menu selection.")
        r = self.r
        r.clear(BG)
        r.outline(5, 5, 230, 230, CYAN)
        self.label("일시정지", 16, 12)
        r.text(16, 40, f"HP {game.health}   E {game.energy}   TURN {game.turn}", MUTED)
        for i, name in enumerate(("계속 플레이", "게임 방법", "메인메뉴")):
            y = 59 + i * 43
            r.rectangle(16, y, 208, 35, PANEL)
            r.outline(16, y, 208, 35, GOLD if i == selection else MUTED)
            self.label(name, 51, y + 6)
            if i == selection:
                self.arrow(25, y + 17, length=13, color=GOLD)
        if selection == 2:
            self.label("진행 중인 게임은 초기화됩니다", 12, 184)
        else:
            self.label("이동 / 선택", 16, 184)
        r.text(16, 215, "UP/DOWN  A:OK  B:RESUME", CYAN)
        return bytes(r.buffer)

    def draw(self, config, page=0, buttons=False):
        if page not in range(HELP_PAGES):
            raise ValueError("Invalid help page.")
        r = self.r
        r.clear(BG)
        self.label(LABELS[5 + page], 10, 7)
        r.text(202, 14, f"{page + 1}/{HELP_PAGES}", GOLD)
        r.rectangle(8, 32, 224, 1, CYAN)
        if page == 0:
            self._controls()
        elif page == 1:
            self._towers(config)
        elif page == 2:
            self._repair(config)
        elif page == 3:
            self._battle()
        else:
            self._goal(config)
        r.rectangle(8, 205, 224, 1, CYAN)
        if buttons:
            self.arrow(27, 220, "left", 14)
            self.arrow(35, 220, length=14)
            self.label("페이지", 58, 209)
            r.text(164, 218, "B", GOLD)
            self.label("뒤로", 178, 209)
        else:
            r.text(10, 218, "PREV/NEXT: PAGE  BACK: RETURN", CYAN)
        return bytes(r.buffer)

    def _controls(self):
        r = self.r
        r.rectangle(40, 52, 18, 70, PANEL)
        r.rectangle(14, 78, 70, 18, PANEL)
        r.circle(49, 87, 12, CYAN)
        r.circle(49, 87, 8, BG)
        r.rectangle(48, 44, 3, 21, GOLD)
        r.rectangle(48, 109, 3, 21, GOLD)
        for i in range(5):
            r.rectangle(49 - i, 44 + i, i * 2 + 1, 1, GOLD)
            r.rectangle(49 - i, 129 - i, i * 2 + 1, 1, GOLD)
        self.arrow(29, 87, "left", 17)
        self.arrow(69, 87, length=17)
        self.label("레인 선택", 106, 41)
        for i in range(3):
            r.outline(110, 65 + i * 13, 109, 10, GOLD if i == 1 else MUTED)
        self.label("행동 선택", 106, 107)
        r.sprite(r.towers[0], 109, 133)
        self.arrow(145, 146, length=16)
        r.sprite(r.towers[1], 174, 133)
        r.circle(21, 168, 10, GOLD)
        r.text(19, 165, "A", BG)
        r.text(36, 165, "/ O", CYAN)
        self.label("선택 실행", 70, 157)
        r.circle(21, 192, 10, CYAN)
        r.text(19, 189, "B", BG)
        self.label("메뉴 / 뒤로", 70, 181)

    def _towers(self, config):
        r = self.r
        for i, x in enumerate((15, 95, 175)):
            r.sprite(r.towers[i], x, 56, (48, 42))
            r.text(x + 8, 105, f"LV{i + 1}", GOLD)
            r.text(x + 4, 126, f"ATK {config['tower_damage'][i]}", CYAN)
            cost = config['build_cost'] if i == 0 else config['upgrade_costs'][i - 1]
            r.text(x + 8, 146, f"E{cost}", GOLD)
        self.arrow(67, 78, length=20)
        self.arrow(147, 78, length=20)
        self.label("설치", 24, 33)
        self.label("강화", 126, 33)
        self.label("한 턴에 행동", 21, 175)
        for i in range(config['actions_per_turn']):
            r.circle(150 + i * 20, 185, 6, CYAN)

    def _repair(self, config):
        r = self.r
        self.label("턴 종료 시 에너지", 10, 38)
        r.text(160, 45, f"+{config['energy_per_turn']}E", GOLD, scale=2)
        r.circle(38, 99, 22, PANEL)
        r.text(21, 91, f"E{config['repair_cost']}", GOLD, scale=2)
        self.arrow(72, 100, length=38)
        self.heart(132, 88)
        r.text(162, 93, f"+{config['repair_amount']}", GREEN, scale=2)
        self.label("수리 비용", 10, 125)
        self.label("체력 회복", 129, 125)
        r.rectangle(16, 160, 208, 17, PANEL)
        r.rectangle(18, 162, 204, 13, GREEN)
        r.text(89, 165, f"HP {config['max_health']}", BG)
        self.label("수리", 16, 181)
        r.text(60, 188, "1 AP", CYAN)

    def _battle(self):
        r = self.r
        for x, y in ((10, 39), (126, 39), (10, 112), (126, 112)):
            r.rectangle(x, y, 104, 67, PANEL)
        for number, (label, x, y) in enumerate((("출현", 19, 38), ("공격", 135, 38), ("이동", 19, 111), ("피격", 135, 111)), 1):
            r.text(x, y + 8, number, GOLD)
            self.label(label, x + 13, y)
        r.sprite(r.enemies['normal'], 70, 69)
        self.arrow(26, 83, length=32)
        r.sprite(r.towers[0], 132, 69)
        r.rectangle(163, 81, 25, 2, GOLD)
        r.sprite(r.enemies['normal'], 193, 69)
        r.sprite(r.enemies['normal'], 71, 142)
        self.arrow(62, 155, "left", 35)
        self.heart(144, 144)
        r.text(176, 151, "-HP", RED)
        self.label("턴 종료를 선택하면 자동 진행", 12, 181)

    def _goal(self, config):
        r = self.r
        self.label("이번 턴에 나올 적", 10, 36)
        for kind, x, color, label in (("normal", 52, CYAN, "일반형"), ("armored", 178, GOLD, "중장갑형")):
            r.circle(x, 83, 22, color)
            r.circle(x, 83, 20, PANEL)
            sprite = r.enemies[kind]
            r.sprite(sprite, x - sprite.width // 2, 70)
            r.text(x + 24, 88, "X1", color)
            self.label(label, x - 30, 105)
            r.text(x - 30, 132, f"HP {config['enemies'][kind]['health']}", color)
        r.text(12, 154, f"{len(config['waves'])} WAVES + CLEAR", GOLD)
        self.label("마지막 적까지 막으면 승리", 12, 164)
        self.label("발전소 체력이 0이면 패배", 12, 184)
