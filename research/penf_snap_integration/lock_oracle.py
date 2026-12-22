"""Symbolic stock service expectations, independent of both input adapters."""

from dataclasses import dataclass, field

EXPOSURE = {"hold", "toggle", "split", "mixed", "unknown"}
FOCUS = {"afl", "split", "mixed", "unknown"}


@dataclass
class Oracle:
    status: str
    assigned: bool
    clock: int
    draft: tuple | None = None
    distance: int = 2000
    live: dict = field(default_factory=dict)
    routes: dict = field(default_factory=dict)
    fault: bool = False
    focus_pending: bool = False
    warnings: set = field(default_factory=set)
    slot: int | None = None
    latched: bool | None = False

    def withdraw(self, key):
        self.warnings.add(key)
        self.focus_pending = True
        self.draft = None
        if self.status != "off":
            self.status = "unavailable"

    def deliver(self, key, route, seq, gen, phase):
        """Return ownership, ordered calls, notice kind and withdrawal."""
        prior = self.live.get(key)
        fresh = type(seq) is int and self.clock < seq <= 0xffffffff
        match = ((not prior and phase == "down" and gen == seq) or
                 (prior and phase in ("repeat", "long", "up") and gen == prior[0]))
        if not fresh or type(gen) is not int or not match:
            if self.slot is not None or route in EXPOSURE:
                self.latched = self.slot = None
            if route in FOCUS and phase == "down":
                self.withdraw(key)
            self.status, self.fault, self.draft = "unavailable", True, None
            self.live.clear()
            self.routes.clear()
            return False, (), None, True

        self.clock = seq
        if prior:
            owner = prior[1]
            current = self.routes[key]
            if current == "unknown" and route in EXPOSURE:
                self.slot = self.latched = None
            if phase != "up":
                return owner, (), None, current == "unknown"
            del self.live[key], self.routes[key]
            if current == "unknown":
                return owner, (), None, True
            calls = ()
            if self.slot == key:
                self.slot, self.latched = None, False
                calls = ("AEL0",)
            if not owner and current in FOCUS:
                calls += ("AFL0",)
            if not owner and current != "nonphoto":
                self.warnings.discard(key)
            return owner, calls, None, False

        active = self.status in ("pending", "ready", "transfer_error")
        exposure = route in EXPOSURE
        if self.draft:
            # Setup does not establish whether stock processed a possible AEL.
            if exposure:
                self.latched = self.slot = None
            route = "unknown" if route in FOCUS else "nonphoto"
        if route == "unknown":
            self.live[key], self.routes[key] = (gen, False), route
            if exposure:
                self.latched = self.slot = None
            self.withdraw(key)
            return False, (), None, True

        uncertain = route == "toggle" and (self.slot is not None or self.latched is None)
        owner = active and (route in FOCUS or route == "denied" or uncertain)
        self.live[key], self.routes[key] = (gen, owner), route
        if uncertain and active:
            self.focus_pending = True
            self.status, self.draft = "unavailable", None
            return True, (), None, True

        calls = ()
        if route in ("hold", "split"):
            calls = ("AEL1",)
            self.slot, self.latched = key, True
        elif route == "toggle":
            self.slot = None
            self.latched = None if uncertain else not self.latched
            if not uncertain:
                calls = ("AEL1" if self.latched else "AEL0",)
        if route in FOCUS and not active:
            self.withdraw(key)
            if route == "mixed":
                self.latched = self.slot = None
            return False, calls + ("AFL1",), None, True
        notice = None
        if route in FOCUS and self.status in ("pending", "ready"):
            notice = "button" if route == "mixed" else "focus"
        return owner, calls, notice, False
