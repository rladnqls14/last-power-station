"""버튼의 접점 튐을 걸러내고 메뉴·레인·행동 선택을 게임에 연결한다."""


ACTIONS = ("build", "upgrade", "repair", "end")
HELP_PAGES = 5


class ButtonInput:
    def __init__(self, debounce=0.03):
        self.debounce = debounce
        self._candidate = None
        self._changed_at = 0.0
        self._armed = False

    # 시작 시와 매 입력 후 모든 버튼을 안정적으로 놓아야 다시 입력받는다.
    def update(self, pressed, now):
        pressed = frozenset(pressed)
        if len(pressed) > 1:
            self._armed = False
        if pressed != self._candidate:
            self._candidate = pressed
            self._changed_at = now
            return None
        if now - self._changed_at < self.debounce:
            return None
        if not pressed:
            self._armed = True
        elif self._armed:
            self._armed = False
            if len(pressed) == 1:
                return next(iter(pressed))
        return None


class Controls:
    def __init__(self, game):
        self.game = game
        self.lane = 0
        self.action = 0
        self.menu = 0
        self.showing_help = False
        self.paused = False
        self.pause_menu = 0
        self.help_page = 0
        self.message = ""
        self.scenes = []

    def _start(self):
        self.game.start()
        self.lane = self.action = self.menu = 0
        self.message = "SELECT LANE AND ACTION"
        self.paused = self.showing_help = False

    def _help(self):
        self.help_page = 0
        self.showing_help = True

    def handle(self, key):
        self.scenes.clear()
        confirm = key in ("a", "center")
        if self.showing_help:
            if key == "b":
                self.showing_help = False
                return True
            if key in ("left", "right") or confirm:
                self.help_page = (self.help_page + (-1 if key == "left" else 1)) % HELP_PAGES
                return True
            return False

        if self.paused:
            if key in ("up", "down"):
                self.pause_menu = (self.pause_menu + (1 if key == "down" else -1)) % 3
            elif key == "b" or (confirm and self.pause_menu == 0):
                self.paused = False
            elif confirm and self.pause_menu == 1:
                self._help()
            elif confirm and self.pause_menu == 2:
                self.game.return_to_title()
                self.paused = False
                self.menu = self.lane = self.action = 0
                self.message = ""
            else:
                return False
            return True

        if self.game.state in ("title", "victory", "defeat"):
            if key in ("up", "down"):
                self.menu = 1 - self.menu
            elif confirm:
                if self.menu == 0:
                    self._start()
                elif self.game.state == "title":
                    self._help()
                else:
                    self.game.return_to_title()
                    self.menu = 0
            elif key == "b" and self.game.state != "title":
                self.game.return_to_title()
                self.menu = 0
            else:
                return False
            return True

        if self.game.state != "action":
            return False
        if key in ("up", "down"):
            self.lane = (self.lane + (1 if key == "down" else -1)) % self.game.config["lanes"]
        elif key in ("left", "right"):
            self.action = (self.action + (1 if key == "right" else -1)) % len(ACTIONS)
        elif key == "b":
            self.paused = True
            self.pause_menu = 0
        elif confirm:
            action = ACTIONS[self.action]
            if action in ("build", "upgrade"):
                self.message = getattr(self.game, action)(self.lane)
            elif action == "repair":
                self.message = self.game.repair()
            else:
                events = self.game.end_turn(scenes=self.scenes)
                self.message = events[-1] if events else "Turn complete."
            if self.game.state in ("victory", "defeat"):
                self.menu = 0
        else:
            return False
        return True
