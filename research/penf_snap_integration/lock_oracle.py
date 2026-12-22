"""Independent R1–R4 reference for successful virtual setters, using symbolic inputs."""

from dataclasses import dataclass, field

# A row gives the possible effects, the exposure operation and the Snap notice.
# Unlisted assignments are unknown. Only the tested arrow override is navigation.
ACTIONS = {
    "hold": ("E", "hold", None),
    "toggle": ("E", "toggle", None),
    "focus": ("F", None, "focus"),
    "mixed": ("EF", None, "button"),
    "split": ("EF", "hold", "focus"),
    "split-toggle": ("EF", "toggle", "focus"),
    "navigation": ("", None, None),
}


@dataclass
class Oracle:
    exposure: bool | None = False
    slot: int | None = None
    blocked: set = field(default_factory=set)
    keys: dict = field(default_factory=dict)  # key -> (down ID, assignment, owner)

    def edge(self, key, kind, op, seq, gen, clock, active, conflict=False):
        old = self.keys.get(key)
        start, original, owner = old or (None, "navigation", None)
        if op == "up":
            self.keys.pop(key, None)
        if kind is None and op != "down":
            kind = original
        effects, action, notice = ACTIONS.get(kind, ("EF", None, None))
        stamp = seq if type(seq) is int and 0 < seq < 2**32 else None
        ordered = stamp is not None and stamp > clock
        expected = stamp if op == "down" else start
        matches = gen is None or (type(gen) is int and gen == expected)
        reliable = matches and not conflict and kind in ACTIONS

        if old is None and op == "down" and ordered and reliable:
            self.blocked.discard(key)
            blind = action == "toggle" and (self.exposure is None or self.slot is not None)
            snap = active and ("F" in effects or blind)
            self.keys[key] = (seq, kind, "snap" if snap else "stock")
            if active and blind:
                return True, (), None, True
            calls = ()
            if action or (kind == "mixed" and not active):
                self.slot = key if action == "hold" else None
                self.exposure = None if blind or not action else action == "hold" or not self.exposure
                if self.exposure is not None:
                    calls = ("AEL1" if self.exposure else "AEL0",)
            if "F" in effects and not active:
                self.blocked.add(key)
                calls += ("AFL1",)
            return snap, calls, notice if snap else None, key in self.blocked

        if owner in ("snap", "stock") and reliable and kind == original:
            if op != "down" and ordered:
                calls = ()
                if op == "up":
                    self.blocked.discard(key)
                    if key == self.slot:
                        self.slot, self.exposure, calls = None, False, ("AEL0",)
                    if owner == "stock" and "F" in effects:
                        calls += ("AFL0",)
                return owner == "snap", calls, None, False
            exact = stamp == start if op == "down" else gen == start and (not stamp or stamp > start)
            if owner == "snap" and exact:
                if op == "up" and self.slot == key:
                    self.exposure = self.slot = None
                return True, (), None, False

        possible = effects + ACTIONS.get(original, ("EF",))[0]
        if "E" in possible:
            self.exposure = self.slot = None
        if op != "up":
            self.keys[key] = (stamp, kind, "uncertain")
        if op == "up" and ordered and matches and not conflict and original == kind:
            self.blocked.discard(key)
            return False, (), None, False
        if "F" in possible:
            self.blocked.add(key)
        return False, (), None, "F" in possible
