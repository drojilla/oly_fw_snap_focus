"""B1–B4 expectation for symbolic host histories. No adapter or fixture imports."""

NAV = ("UP_KEY", "DOWN_KEY", "LEFT_KEY", "RIGHT_KEY", "OK_KEY", "MENU_KEY",
       "MAIN_DIAL", "SUB_DIAL")
FN = ("CUSTOM_KEY", "CUSTOM2_KEY")
DISTANCES = (1000, 1500, 2000, 2500, 3500, 5000, None)


class Oracle:
    def __init__(self, status):
        self.status, self.distance, self.assigned = status, 2000, True
        self.clock, self.draft = 12, None
        self.live, self.claimed, self.seen = {}, set(), set()

    def control(self, action):
        if action == "movement" and self.status == "ready":
            self.status = "pending"
        if action == "open":
            self.draft = [0, self.status != "off", self.distance, self.assigned]
        if action in ("close", "sleep"):
            self.draft = None
        if action == "sleep":
            self.live.clear()
            self.claimed.clear()
            self.seen.clear()
            self.status = "off"

    def press(self, key, edge, stamp, identity):
        # The producer identifies each physical press even in tests where
        # the adapters must infer it from untagged deliveries.
        fresh = type(stamp) is int and self.clock < stamp < 2**32
        if fresh:
            self.clock = stamp
        token = key, identity
        if edge == "up" and self.live.get(key) == identity:
            del self.live[key]
        if edge not in ("down", "turn") or token in self.seen:
            return token in self.claimed
        self.seen.add(token)
        if edge == "down":
            self.live[key] = identity
        menu = self.draft is not None
        if key in NAV and menu:
            self.claimed.add(token)
            if fresh or (stamp is None and not key.endswith("DIAL")):
                self.edit(key, fresh)
        if key in FN and not menu and self.assigned and fresh:
            self.claimed.add(token)
            if key == "CUSTOM_KEY":
                self.status = "pending" if self.status == "off" else "off"
            else:
                self.distance = DISTANCES[(DISTANCES.index(self.distance) + 1) % 7]
                if self.status == "ready":
                    self.status = "pending"
        return token in self.claimed

    def edit(self, key, fresh):
        row, enabled, mm, assigned = self.draft
        direction = -1 if key in ("UP_KEY", "LEFT_KEY") else 1
        if key in ("OK_KEY", "MENU_KEY"):
            self.draft = None
            if key == "OK_KEY" and fresh:
                if not enabled:
                    self.status = "off"
                elif self.status == "off" or mm != self.distance:
                    self.status = "pending"
                self.distance, self.assigned = mm, assigned
        elif key in ("UP_KEY", "DOWN_KEY"):
            self.draft[0] = (row + direction) % 3
        elif row == 1:
            self.draft[2] = DISTANCES[(DISTANCES.index(mm) + direction) % 7]
        else:
            self.draft[row + 1] = not self.draft[row + 1]
