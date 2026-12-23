"""Independent expectations for photo keys and the three-row setup menu."""

from dataclasses import dataclass, field

DISTANCES = (300, 500, 1000, 2000, 3000, 5000, None)
NAVIGATION = {"UP_KEY", "DOWN_KEY", "LEFT_KEY", "RIGHT_KEY", "OK_KEY", "MENU_KEY"}
INACTIVE = ("off", "unavailable", "unsupported", "touch_shutter", "focus_bracketing")
SHORTCUTS = {"CUSTOM_KEY", "CUSTOM2_KEY"}


def step_mm(mm, step):
    return DISTANCES[(DISTANCES.index(mm) + step) % len(DISTANCES)]


@dataclass
class Oracle:
    status: str
    assigned: bool
    clock: int
    distance: int = 2000
    draft: tuple | None = None
    live: dict = field(default_factory=dict)
    fault: bool = False
    cleared: bool = True
    photo: bool = True
    available: tuple = DISTANCES
    strip_mode: bool = False
    mounted: bool = True
    source: str | None = "BIN"
    blocked: str | None = None
    settings: tuple | None = (0, 0)
    picker: tuple | None = None
    saved: tuple = ()  # Empty or the one deferred distance, including infinity.

    def observation(self, seq, *, touch, bracket, message=0, pending=False):
        assert self.clock < seq < 2**32
        self.clock = seq
        previous = self.settings
        self.settings = None if pending or message not in (0, 1) else (touch, bracket)
        self.blocked = ("unavailable" if self.settings is None else "touch_shutter" if touch in (1, 2)
                        else "focus_bracketing" if bracket else None)
        if self.settings != previous or pending or message:
            self.cleared = False
            self.picker = self.draft = None
            if self.status in ("touch_shutter", "focus_bracketing"):
                if self.settings is not None and self.mounted and not self.available:
                    self.status = "unsupported"
                else:
                    self.status = self.blocked or "off"
            elif self.status not in INACTIVE or (self.status != "off" and self.settings is None):
                self.status = self.blocked or "unavailable"

    def mount(self, sequence, builtin, *, sd=()):
        self.interrupt(sequence, sleep=False)
        self.mounted = True
        self.blocked = "unavailable"
        self.settings = None
        self.available = () if sd is None else sd or builtin
        self.source = ("SD" if sd else "BIN") if self.available else None
        if self.saved and self.saved[0] in self.available:
            self.distance, self.saved = self.saved[0], ()

    def navigate(self, key, delta):
        kind, mm = self.picker
        if key in ("MENU_KEY", "OK_KEY"):
            self.picker = None
            if key == "MENU_KEY" or kind == "strip":
                return
        else:
            step = -1 if key in ("LEFT_KEY", "UP_KEY") else delta
            rows = DISTANCES if kind == "menu" else self.available
            index = rows.index(mm) + step
            if not 0 <= index < len(rows):
                return
            mm = rows[index]
            self.picker = kind, mm
            if kind == "menu":
                return
        if mm not in self.available:
            self.picker = self.draft = None
            self.status = "unavailable"
        elif self.distance != mm:
            self.distance, self.saved = mm, ()
            if self.status not in INACTIVE:
                self.request()

    def open(self):
        if self.photo and not self.fault and self.draft is None:
            self.draft = (self.status not in INACTIVE, self.distance, self.assigned, 0)

    def request(self):
        self.status = self.blocked or (
            "pending" if self.cleared and self.distance in self.available else "unavailable")

    def interrupt(self, sequence, *, sleep):
        """A fresh sleep or lens notice discards edits and invalidates clearance."""
        assert self.clock < sequence < 2**32
        self.picker, self.available, self.source, self.mounted = None, (), None, False
        self.clock, self.draft, self.cleared = sequence, None, False
        interrupted = self.status not in INACTIVE
        self.status = "unavailable" if self.fault or (interrupted and not sleep) else "off"
        if sleep:
            self.photo = False
            self.live.clear()

    def valid(self, key, seq, gen, phase):
        if type(seq) is not int or not self.clock < seq < 2**32:
            return False
        if phase == "turn":
            return gen is None or (type(gen) is int and gen == seq)
        if type(gen) is not int:
            return False
        if phase == "down":
            return key not in self.live and seq == gen
        return (phase in ("up", "long", "repeat") and key in self.live
                and self.live[key][0] == gen)

    def deliver(self, key, seq, gen, phase, delta=1):
        if not self.valid(key, seq, gen, phase):
            self.live.clear()
            self.picker = None
            self.cleared = False
            self.status, self.draft, self.fault = "unavailable", None, True
            return False
        self.clock = seq
        if phase == "turn":
            if self.picker and key == "MAIN_DIAL":
                if type(delta) is int and abs(delta) == 1:
                    self.navigate(key, delta)
                return True
            if self.draft and key in ("MAIN_DIAL", "SUB_DIAL"):
                if type(delta) is int and abs(delta) == 1:
                    self.edit(key, delta)
                return True
            return False
        if phase != "down":
            return (self.live.pop(key) if phase == "up" else self.live[key])[1]

        if self.picker and key in NAVIGATION:
            snap = True
            self.navigate(key, 1)
        elif self.draft:
            snap = key in NAVIGATION
            if snap:
                self.edit(key, -1 if key == "LEFT_KEY" else 1)
        else:
            snap = self.photo and not self.fault and self.assigned and key in SHORTCUTS
            if self.picker and self.picker[0] == "menu":
                snap = False
            if key in ("1ST_RELEASE", "2ND_RELEASE"):
                self.picker = None
            if snap and key == "CUSTOM_KEY":
                self.picker = None
                if self.status == "off":
                    if self.mounted and not self.available and self.blocked != "unavailable":
                        self.status = "unsupported"
                    else:
                        self.request()
                else:
                    self.status = "off"
            elif snap and self.strip_mode:
                self.picker = (("strip", self.distance)
                               if not self.picker and self.status not in INACTIVE else None)
            elif snap and self.available:
                start = DISTANCES.index(self.distance)
                after = DISTANCES[start + 1:] + DISTANCES[:start + 1]
                chosen = next(mm for mm in after if mm in self.available)
                if chosen != self.distance:
                    self.distance, self.saved = chosen, ()
                    if self.status not in INACTIVE:
                        self.request()
        self.live[key] = (gen, snap)
        return snap

    def edit(self, key, delta):
        enabled, mm, assigned, row = self.draft
        if key in ("MENU_KEY", "OK_KEY"):
            if key == "OK_KEY":
                changed = mm != self.distance
                if changed and mm not in self.available:
                    self.status, self.draft = "unavailable", None
                    return
                self.assigned = assigned
                if changed:
                    self.distance, self.saved = mm, ()
                if not enabled:
                    self.status = "off"
                elif mm not in self.available:
                    self.status = "unavailable"
                elif self.status in INACTIVE or changed:
                    self.request()
            self.draft = None
            return
        if key in ("UP_KEY", "DOWN_KEY"):
            row = (row + (1 if key == "DOWN_KEY" else -1)) % 3
        elif row == 0:
            enabled = not enabled
        elif row == 1:
            mm = step_mm(mm, delta)
        else:
            assigned = not assigned
        self.draft = enabled, mm, assigned, row
