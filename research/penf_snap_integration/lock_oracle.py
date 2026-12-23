"""Symbolic stock service expectations, independent of both input adapters."""

from dataclasses import dataclass, field
from typing import NamedTuple

EXPOSURE = {"hold", "toggle", "split", "mixed", "unknown"}
FOCUS = {"afl", "split", "mixed", "unknown"}
# Remap column in afl_assignments/README.md. Fixed and arrow keys keep
# the alternate profile lookup even in the target AF handler.
REMAPPED = {0x50, 0x5C, 0x60, 0x68, 0x6C, 0x70, 0x74, 0x78, 0x7C, 0x80, 0x8C, 0x90, 0x94}


def service(key, route, context, result):
    """Classify the symbolic fixtures using the 3101 assignment study."""
    if type(result) is not int or result not in (0, 1):
        return "unknown"
    if context == "ordinary":
        return route
    if context == "target" and key in REMAPPED:
        # Target AF remaps custom controls, even a normally unrelated action.
        return "afl" if route in ("hold", "afl", "denied", "other") else "unknown"
    if context in ("alternate", "target"):
        # The alternate handler bypasses the ordinary guard and has no AEL.
        return {"hold": "other", "afl": "afl", "denied": "afl"}.get(route, "unknown")
    return "unknown"


class Down(NamedTuple):
    assignment: tuple
    service: str
    photo: bool
    release_afl: bool
    uncertain: bool = False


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
    context: str = "photo"
    cleared: bool = True

    def enter(self, context):
        """A mode indication revokes clearance but preserves existing owners."""
        if context not in ("photo", "video", "mode_pending"):
            raise ValueError(context)
        self.context, self.draft, self.cleared = context, None, False
        self.status = "unavailable" if self.fault else "off"

    def withdraw(self, key=None):
        if key is not None:
            self.warnings.add(key)
        self.focus_pending = True
        self.cleared = False
        self.draft = None
        if self.status != "off":
            self.status = "unavailable"

    def deliver(self, key, route, seq, gen, phase, *, result=0, context="ordinary"):
        """Return ownership, ordered calls, notice kind and withdrawal."""
        assignment = route, context
        route = service(key, route, context, result)
        prior = self.live.get(key)
        fresh = type(seq) is int and self.clock < seq <= 0xffffffff
        match = ((not prior and phase == "down" and gen == seq) or
                 (prior and phase in ("repeat", "long", "up") and gen == prior[0]))
        if not fresh or type(gen) is not int or not match:
            if self.slot is not None or route in EXPOSURE:
                self.latched = self.slot = None
            if route in FOCUS and phase == "down":
                self.withdraw(key)
            self.cleared = False
            self.status, self.fault, self.draft = "unavailable", True, None
            self.live.clear()
            self.routes.clear()
            return False, (), None, True

        self.clock = seq
        photo = self.context == "photo" and self.draft is None
        if prior:
            owner = prior[1]
            down = self.routes[key]
            if phase == "up":
                del self.live[key], self.routes[key]
            if not photo and not down.photo:
                assignment, route = ("other", "ordinary"), "other"
            if down.uncertain or route == "unknown" or assignment != down.assignment:
                possible = {down.service, route}
                if possible & EXPOSURE:
                    self.slot = self.latched = None
                if possible & FOCUS:
                    self.withdraw(key)
                if phase != "up":
                    self.routes[key] = down._replace(uncertain=True)
                return owner, (), None, bool(possible & FOCUS)
            if phase != "up":
                return owner, (), None, False
            calls = ()
            if self.slot == key:
                self.slot, self.latched = None, None if result else False
                calls = ("AEL0",)
            if down.release_afl:
                calls += ("AFL0",)
                if result:
                    self.withdraw()
            if down.photo and not owner:
                self.warnings.discard(key)
            return owner, calls, None, down.release_afl and bool(result)

        active = self.status in ("pending", "ready", "transfer_error")
        if not photo and not (self.draft and route in FOCUS):
            # Only setup overlaps a possible photo AFL dispatch. A down in
            # video or during a mode change cannot witness photo cleanup.
            if route in EXPOSURE:
                self.latched = self.slot = None
            assignment, route = ("other", "ordinary"), "other"
        if route == "unknown" or (self.draft and route in FOCUS):
            self.live[key] = gen, False
            self.routes[key] = Down(assignment, route, photo, False, uncertain=True)
            if route in EXPOSURE:
                self.latched = self.slot = None
            self.withdraw(key)
            return False, (), None, True

        uncertain = route == "toggle" and (self.slot is not None or self.latched is None)
        owner = active and (route in FOCUS or route == "denied" or uncertain)
        self.live[key] = gen, owner
        cleanup = not owner and route in FOCUS and context == "ordinary" and result == 0
        self.routes[key] = Down(assignment, route, photo, cleanup)
        if uncertain and active:
            self.withdraw()
            return True, (), None, True

        calls = ()
        if route in ("hold", "split"):
            calls = ("AEL1",)
            if not result:
                self.slot = key
            self.latched = None if result else True
        elif route == "toggle":
            self.slot = None
            self.latched = None if uncertain else not self.latched
            if not uncertain:
                calls = ("AEL1" if self.latched else "AEL0",)
                if result:
                    self.latched = None
        if route in FOCUS and not active:
            self.withdraw(key)
            if route == "mixed":
                self.latched = self.slot = None
            return False, calls + ("AFL1",), None, True
        notice = None
        if route in FOCUS and self.status in ("pending", "ready"):
            notice = "button" if route == "mixed" else "focus"
        return owner, calls, notice, False
