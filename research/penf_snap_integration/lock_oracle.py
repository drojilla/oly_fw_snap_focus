"""Independent R1–R4 reference for symbolic lock assignments and Snap shortcuts."""

from dataclasses import dataclass, field
from typing import NamedTuple

# Each row gives possible effects, exposure operation and Snap notice.
# The symbols name the test inputs, before context-dependent remapping.
ACTIONS = {
    ("hold", "ordinary"): ("E", "hold", None),
    ("toggle", "ordinary"): ("E", "toggle", None),
    ("focus", "ordinary"): ("F", None, "focus"),
    ("mixed", "ordinary"): ("EF", None, "button"),
    ("split", "ordinary"): ("EF", "hold", "focus"),
    ("split-toggle", "ordinary"): ("EF", "toggle", "focus"),
    ("navigation", "ordinary"): ("", None, None),
    ("outside", "ordinary"): ("", None, None),
    ("denied", "ordinary"): ("", None, None),
    ("hold", "alternate"): ("", None, None),
    ("focus", "alternate"): ("F", None, "focus"),
    ("hold", "target"): ("F", None, "focus"),  # Remapped custom key
}
UNKNOWN = ("EF", None, None)
PRESETS = (1000, 1500, 2000, 2500, 3500, 5000, None)
FN1 = 0x5C


class Assignment(NamedTuple):
    kind: str
    context: str = "ordinary"
    result: int = 0

    @property
    def effects(self):
        return ACTIONS.get(self[:2], UNKNOWN)[0]

    @property
    def unlock(self):
        return "F" in self.effects and self.context == "ordinary" and self.result == 0


def stamp_of(value):
    return value if type(value) is int and 0 < value < 2**32 else None


@dataclass
class Oracle:
    exposure: bool | None = False
    slot: int | None = None
    blocked: set = field(default_factory=set)
    keys: dict = field(default_factory=dict)  # key -> (down ID, assignment, owner)
    buttons: dict = field(default_factory=dict)  # virtual key -> (latest down ID, consumed)
    bindings: dict = field(default_factory=dict)  # persistent stock lookups by logical key
    assigned: bool = True
    context: str = "photo"
    row: int | None = None
    clear: bool = True
    outside: set = field(default_factory=set)  # keys whose press cannot witness photo cleanup
    distance: int | None = 2000
    status: str = "off"
    now: int = 0
    deadline: int | None = None
    pending: bool = False
    clock: int = 0

    @property
    def active(self):
        # A failed selection still owns MF until disabled or interrupted.
        return self.status in ("pending", "ready", "transfer_error", "timeout", "out_of_tolerance")

    @property
    def setup(self):
        return self.row is not None

    @property
    def eligible(self):
        return self.context == "photo" and not self.setup

    def enter(self, context):
        if context == "setup":
            if self.eligible:
                self.row = 0
            return
        self.row = None
        if context != "photo" or self.context != "photo":
            self.clear = False
            self.status, self.deadline = "off", None
        if context != "mode_pending" or self.context != "video":
            self.context = context

    def menu_edge(self, key, up, seq):
        """Track Up, OK and Menu locally, including releases after closing."""
        stamp = stamp_of(seq)
        if stamp:
            self.clock = max(self.clock, stamp)
        if up:
            del self.buttons[key]
        elif key not in self.buttons:
            self.buttons[key] = (stamp, True)
            self.row = (2, 0, 1)[self.row] if key == 0x34 else None

    def advance(self, now):
        if now < self.now:
            raise ValueError("Generated time moved backwards")
        self.now = now
        if self.deadline is not None and now >= self.deadline and self.status != "transfer_error":
            self.status = "timeout"

    def withdraw(self):
        self.pending = True
        self.clear = False
        self.row = None
        self.deadline = None
        if self.active:
            self.status = "unavailable"

    def shortcut(self, key, up, seq):
        """Only a settled photo context can claim a new shortcut or resolve an orphan up."""
        last, owned = self.buttons.get(key, (0, False))
        stamp = stamp_of(seq)
        if up and not owned and key in self.blocked:
            # An orphan up has no press to match, even in photo mode.
            self.buttons.pop(key, None)
            decision = self.edge(key, None, "up", seq, None, conflict=self.assigned and self.eligible)
            self.clock = max(self.clock, stamp or 0)
            return False, [decision]
        if up:
            if seq is None or (stamp and stamp > last):
                self.buttons.pop(key, None)
            self.clock = max(self.clock, stamp or 0)
            return owned, []
        if not stamp or stamp <= self.clock:
            return owned, []
        self.clock = stamp
        if last:
            self.buttons[key] = (stamp, owned)
            return owned, []
        claimed = self.assigned and self.eligible
        self.buttons[key] = (stamp, claimed)
        if claimed:
            if key == FN1:
                if self.status == "off":
                    self.status = "pending" if self.clear else "unavailable"
                else:
                    self.status = "off"
            else:
                self.distance = PRESETS[(PRESETS.index(self.distance) + 1) % len(PRESETS)]
                self.status = "pending" if self.active else "off"
            self.deadline = self.now + 100 if self.active else None
        return claimed, []

    def edge(self, key, supplied, op, seq, gen, conflict=False):
        old = self.keys.get(key)
        start, original, owner = old or (None, Assignment("navigation"), None)
        stamp = stamp_of(seq)
        if op == "up" and stamp and start and stamp < start:
            return owner == "snap", (), None, False
        # A continuation follows the origin of the press. Without an
        # owner only the current application can vouch for a release.
        if op == "down" or not old:
            if self.eligible:
                self.outside.discard(key)
            else:
                self.outside.add(key)
        photo_edge = key not in self.outside
        if op == "up":
            self.keys.pop(key, None)
            self.outside.discard(key)
        if supplied is None:
            supplied = self.bindings.get(key)
        if supplied is None and op != "down":
            supplied = original
        current = supplied or Assignment("unknown")
        # A proposed menu cannot vouch for a stock focus press. If it
        # could affect a live request, require independent reconciliation.
        escaped = self.setup and self.active and op == "down" and "F" in current.effects
        if not self.eligible and not photo_edge and not escaped:
            current = Assignment("outside")
        effects, action, notice = ACTIONS.get(current[:2], UNKNOWN)
        ordered = stamp is not None and stamp > self.clock
        expected = stamp if op == "down" else start
        matches = gen is None or (stamp_of(gen) is not None and gen == expected)
        reliable = matches and not conflict and not escaped and current[:2] in ACTIONS

        if old is None and op == "down" and ordered and reliable:
            blind = action == "toggle" and (self.exposure is None or self.slot is not None)
            snap = self.active and ("F" in effects or blind or current.kind == "denied")
            self.keys[key] = (seq, current, "snap" if snap else "stock")
            if self.active and blind:
                return True, (), None, True
            calls = ()
            if action:
                level = None if blind else action == "hold" or not self.exposure
                if level is not None:
                    calls = ("AEL1" if level else "AEL0",)
                self.exposure = None if current.result else level
                if action == "toggle":
                    self.slot = None
                elif not current.result:
                    self.slot = key
            stock_focus = "F" in effects and not self.active
            if stock_focus:
                if current.kind == "mixed":
                    self.exposure = self.slot = None
                self.blocked.add(key)
                calls += ("AFL1",)
            visible = snap and self.status in ("pending", "ready")
            return snap, calls, notice if visible else None, stock_focus

        same = current[:2] == original[:2]
        if owner in ("snap", "stock") and reliable and same:
            if op != "down" and ordered:
                calls = ()
                if op == "up":
                    if owner == "stock" and photo_edge:
                        self.blocked.discard(key)
                    if key == self.slot:
                        self.slot, self.exposure = None, None if current.result else False
                        calls = ("AEL0",)
                    if owner == "stock" and original.unlock:
                        calls += ("AFL0",)
                return owner == "snap", calls, None, bool(current.result and "AFL0" in calls)
            exact = stamp == start if op == "down" else gen == start and (not stamp or stamp > start)
            if owner == "snap" and exact:
                if op == "up" and self.slot == key:
                    self.exposure = self.slot = None
                return True, (), None, False

        possible = effects + original.effects
        if "E" in possible:
            self.exposure = self.slot = None
        if op != "up":
            self.keys[key] = (stamp, current, "uncertain")
        if (op == "up" and photo_edge and owner in ("uncertain", "stock")
                and ordered and matches and not conflict and same):
            self.blocked.discard(key)
            return False, (), None, False
        if "F" in possible:
            self.blocked.add(key)
        return False, (), None, "F" in possible
