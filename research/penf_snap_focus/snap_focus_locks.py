"""Virtual MF lock inputs and edge ownership. No camera setters or resources."""

from dataclasses import dataclass, replace
from typing import NamedTuple

from snap_focus_controller import valid_switch_sequence

# Setting 1509 IDs, cross-checked against the saved language probe.
TAGS = ("jpn enu deu fra esp chs cht kor ptg ita rus csy nld sve dan nor fin "
        "hrv slv hun plk ell sky trk lvi eti lth ukr srb tha bgr ind msl rom").split()
PENDING_TRANSLATION = {"focus": "icon-focus", "button": "icon-button"}
CATALOGUE = {mode: (tag, PENDING_TRANSLATION.copy()) for mode, tag in enumerate(TAGS)}
CATALOGUE[1] = ("enu", {"focus": "AFL blocked", "button": "Button blocked"})


def notice_asset(mode, tag, kind, *, fits=True):
    expected, messages = CATALOGUE.get(mode, (None, None)) if type(mode) is int else (None, None)
    if fits is True and messages and expected == tag and messages.get(kind):
        return messages[kind]
    return PENDING_TRANSLATION[kind]


class Notice:
    """One transient label on a separate monotonic millisecond clock."""

    def __init__(self):
        self.mode, self.tag = 1, "enu"
        self.last = self.owner = self.asset = self.until = None
        self.generation = 0

    def cancel(self):
        if self.asset:
            self.generation += 1
        self.asset = self.owner = self.until = None

    def language(self, mode, tag):
        self.cancel()
        self.mode, self.tag = mode, tag

    def advance(self, ms):
        if type(ms) is not int or ms < 0 or (self.last is not None and ms < self.last):
            self.cancel()
            return False
        self.last = ms
        if self.until is not None and ms >= self.until:
            self.cancel()
        return True

    def show(self, ms, owner, kind):
        if self.advance(ms):
            self.generation += 1
            self.owner, self.until = owner, ms + 1000
            self.asset = notice_asset(self.mode, self.tag, kind)

    def paint(self, ms, *, generation=None):
        if generation is not None and generation != self.generation:
            return None
        if self.advance(ms):
            return self.asset
        return None


# Logical IDs from the 3101 assignment experiment, including forced controls.
ARROWS = (0x34, 0x38, 0x3C, 0x40)
FIXED = 0xFC
CUSTOM = (0x50, 0x5C, 0x60, 0x68, 0x6C, 0x70, 0x74, 0x78, 0x7C, 0x80, 0x8C, 0x90, 0x94)
SOURCES = (*ARROWS, *CUSTOM, FIXED)
REMAP = (22, 84, 88, 106, 473, 605, 2000, 2111, 2134, 2247, 2268, 2351)
SHORTCUTS = (0x5C, 0x60)
FOCUS_ROUTES = ("focus", "mixed", "split")
POSSIBLE_FOCUS = (*FOCUS_ROUTES, "unknown")


@dataclass(frozen=True)
class Binding:
    """A supplied application decision, separate from the proposed Fn shortcuts.

    Numeric actions are resolved assignments. 'split' and 'mixed' are hypothetical.
    The ordinary toggle state belongs to stock. The virtual latch starts off.
    """
    action: int | str | None
    profile: int | None = None
    toggle: bool = False
    context: str = "ordinary"
    value: int = 2247
    override: bool = False
    current: bool = True
    mf: bool = True
    guard: bool = True
    result: int = 0
    exclusive: bool = True

    def resolve(self, key):
        if (type(key) is not int or key not in SOURCES or self.current is not True
                or self.mf is not True or self.exclusive is not True
                or type(self.value) is not int or type(self.override) is not bool
                or type(self.toggle) is not bool or type(self.guard) is not bool
                or type(self.result) is not int or self.result not in (0, 1)
                or self.context not in ("ordinary", "target", "alternate")):
            return "unknown"
        if (type(self.action) not in (str, int) or
                (self.profile is not None and
                 (type(self.profile) is not int or self.profile not in (0, 1, 2)))):
            return "unknown"
        if self.override:
            # The qualified arrow override selected navigation, action 33.
            return "other" if key in ARROWS and self.action == 33 else "unknown"
        if self.context == "target" and key in CUSTOM:
            if self.value not in REMAP or self.action not in ("other", 7, 9):
                return "unknown"
            return "focus"
        if self.action in ("mixed", "split", "other"):
            return self.action if self.context == "ordinary" else "unknown"
        if self.action == 9:
            return "focus"
        if self.action == 8 and self.context == "ordinary" and self.value in (46, 2247):
            return "toggle"
        if self.action != 7 or self.value != 2247 or self.profile is None:
            return "unknown"
        if self.profile == 2:
            return "focus" if self.guard or self.context != "ordinary" else "denied"
        if self.context != "ordinary":
            # The alternate handler skipped AFL. No AEL was established there.
            return "other"
        return "toggle" if self.toggle else "hold"


class Decision(NamedTuple):
    consumed: bool = False
    calls: tuple = ()
    notice: str | None = None
    withdraw: bool = False


@dataclass(frozen=True)
class Press:
    generation: int | None
    binding: Binding | None
    session: object
    selection: int
    consumed: bool
    release: tuple
    conflict: bool
    rejected: bool = False


class Locks:
    """Latch the down decision before recording any simulated service call."""

    def __init__(self):
        self.bindings = {}
        self.held = {}
        self._released = {}
        self.history = []
        self.latched = False
        self.notice = Notice()
        self.selection = 0

    def start(self):
        self.selection += 1
        self.notice.cancel()

    def sleep(self):
        self.held.clear()
        # Model delivery of stock's sleep unlock. No synthetic key-up or setter.
        self.latched = False
        self.notice.cancel()

    @property
    def conflicting(self):
        return any(press.conflict for press in self.held.values())

    def mark_conflict(self, key):
        if key in self.held:
            self.held[key] = replace(self.held[key], conflict=True)

    def _reject_press(self, key, binding, session, generation, possible_focus):
        # A later release on this key already closed the press, even if it
        # arrived first. A different key advancing the clock proves nothing.
        if generation is None or generation > self._released.get(key, 0):
            self.held[key] = Press(generation, binding, session, self.selection,
                                   True, (), possible_focus, rejected=True)
        return Decision(True, withdraw=True)

    def record_release(self, key, sequence):
        """Remember an ordered release even if no assignment was available."""
        self._released[key] = max(sequence, self._released.get(key, 0))

    def _release(self, key, prior, binding, sequence, generation, active):
        ordered = valid_switch_sequence(sequence)
        if ordered:
            self.record_release(key, sequence)
        if prior is None:
            return Decision()
        mismatch = (generation is not None and
                    (not valid_switch_sequence(generation) or generation != prior.generation))
        if prior.consumed and prior.generation is not None:
            if mismatch and (not valid_switch_sequence(generation) or generation > prior.generation):
                return Decision(True, withdraw=True)
            if mismatch or (ordered and sequence <= prior.generation):
                return Decision(True)
        # Stock receives every up for its own down. An earlier rejection
        # never owns a replacement's release, even without a timestamp.
        del self.held[key]
        if mismatch:
            return Decision(prior.consumed, withdraw=active or prior.conflict)
        original = prior.binding
        if binding is None:
            binding = original
        if not prior.release:
            changed = (isinstance(binding, Binding) and isinstance(original, Binding)
                       and (binding.action, binding.value, binding.override) !=
                       (original.action, original.value, original.override))
            return Decision(prior.consumed, withdraw=active and changed)
        # A contradictory lookup could now address the opposite service.
        if (not isinstance(binding, Binding) or binding.resolve(key) != original.resolve(key)
                or binding.action != original.action or binding.toggle != original.toggle
                or binding.context != original.context):
            return Decision(prior.consumed, withdraw=True)
        if "AEL0" in prior.release and binding.result == 0:
            self.latched = False
        return Decision(prior.consumed, prior.release, withdraw=binding.result != 0)

    def _replace_ael_slot(self):
        # The second hold overwrites slot 1 and a toggle clears it.
        # Neither changes who receives the first key's up or its AFL work.
        for key, press in self.held.items():
            if "AEL0" in press.release:
                remaining = tuple(call for call in press.release if call != "AEL0")
                self.held[key] = replace(press, release=remaining)

    def edge(self, key, binding, *, edge, sequence, generation, clock, active, status,
             session, ui_ms, conflict):
        timed = self.notice.advance(ui_ms)
        prior = self.held.get(key)
        if edge == "up":
            return self._release(key, prior, binding, sequence, generation, active)

        ordered = valid_switch_sequence(sequence)
        current = generation is None or (valid_switch_sequence(generation) and generation == sequence)
        fresh = ordered and sequence > clock
        if prior and prior.rejected and edge == "down" and fresh and current:
            del self.held[key]
            if binding is None:
                return Decision()
            prior = None
        route = binding.resolve(key) if isinstance(binding, Binding) else "unknown"
        possible_focus = route in POSSIBLE_FOCUS
        if edge not in ("down", "repeat", "long"):
            if possible_focus:
                self.mark_conflict(key)
            return Decision(active or bool(prior and prior.consumed),
                            withdraw=active or (possible_focus and prior is not None))
        if prior:
            # A different, newer press may have escaped the filter. Keep
            # the original up owner and require an independent focus check.
            if (edge == "down" and possible_focus and generation is not None
                    and prior.generation is not None
                    and (not valid_switch_sequence(generation) or generation > prior.generation)):
                self.mark_conflict(key)
                return Decision(True, withdraw=True)
            return Decision(prior.consumed)

        if not fresh and route == "other" and not conflict:
            return Decision()
        stamp = sequence if ordered else None
        unresolved = conflict or edge != "down" or not current or route == "unknown"
        toggle = route == "toggle" or (route == "split" and binding.toggle)
        # A hold request on another key proves slot ownership, not the
        # value returned by the shooting getter when the toggle runs.
        uncertain_toggle = toggle and (not fresh or self.latched is None or
                                       any("AEL0" in p.release for p in self.held.values()))
        if active and (not fresh or unresolved or uncertain_toggle):
            return self._reject_press(key, binding, session, stamp, possible_focus)

        consumed = active and route in (*FOCUS_ROUTES, "denied")
        withdraw = not active and possible_focus
        notice = None
        calls = ()
        release = ()
        if not unresolved and route in ("hold", "toggle", "split"):
            if toggle or binding.result == 0:
                self._replace_ael_slot()
            if uncertain_toggle:
                self.latched = None
            else:
                calls = ("AEL0" if toggle and self.latched else "AEL1",)
                if not toggle and binding.result == 0:
                    release = ("AEL0",)
        if not active and not unresolved and route in FOCUS_ROUTES:
            # Even an unpredictable split toggle can independently request AFL.
            calls += ("AFL1",)
            if binding.result == 0 and binding.context == "ordinary":
                release += ("AFL0",)
        if timed and active and route in FOCUS_ROUTES and status in ("pending", "ready"):
            notice = "button" if route == "mixed" else "focus"
        self.held[key] = Press(stamp, binding, session, self.selection, consumed, release, withdraw)
        if notice:
            self.notice.show(ui_ms, (key, sequence, session, self.selection), notice)
        if calls and calls[0].startswith("AEL") and binding.result == 0:
            self.latched = calls[0] == "AEL1"
        return Decision(consumed, calls, notice, withdraw)


class LockInputs:
    """Common logical assignment boundary for the two virtual adapters."""

    @property
    def assigned(self):
        return self._assigned

    @assigned.setter
    def assigned(self, enabled):
        if enabled is True and any(k in self.locks.bindings for k in SHORTCUTS):
            raise ValueError("A stock lock already owns a Snap shortcut")
        self._assigned = enabled is True

    def bind_lock(self, key, binding):
        if (type(key) is not int or key not in SOURCES or not isinstance(binding, Binding)
                or (self.assigned and key in SHORTCUTS)):
            raise ValueError("Invalid or conflicting stock assignment")
        if key in self.locks.held or (self.active and key in self.locks.bindings):
            possible_focus = binding.resolve(key) in POSSIBLE_FOCUS
            if possible_focus:
                self.locks.mark_conflict(key)
            if self.active or possible_focus:
                self.focus_takeover()
        self.locks.bindings[key] = binding

    def _route_lock(self, key, binding, *, up, buttons, setup=False, sequence, generation, now, ui_ms):
        """Return None only when the adapter must handle a virtual control."""
        reserved = setup or buttons.get(key, False)
        if binding is None:
            binding = self.locks.bindings.get(key)
        if key in self.locks.held or (not reserved and binding is not None):
            # A pass-through Fn edge must not shadow a later lock assignment.
            if buttons.get(key) is False:
                del buttons[key]
            return self.lock_edge(key, binding, edge="up" if up else "down", sequence=sequence,
                                  generation=generation, now=now, ui_ms=ui_ms)
        ordered = valid_switch_sequence(sequence)
        if up and ordered:
            self.locks.record_release(key, sequence)
        if reserved or (key in SHORTCUTS and (self.assigned or ordered)):
            return None
        # An unassigned stock key has no Snap owner. Do not invent a
        # timestamp or let a virtual menu hold shadow a later assignment.
        if up:
            buttons.pop(key, None)
        if ordered:
            self._lock_clock(sequence)
        return Decision()

    def lock_edge(self, key, binding, *, sequence, edge="down", generation=None,
                  now=None, ui_ms=0):
        active = self.active
        if type(key) is not int or key not in SOURCES:
            if active:
                self.focus_takeover()
            decision = Decision(active, withdraw=active)
            self.locks.history.append(decision)
            return decision
        status, session, clock, conflict, eligible = self._lock_context(key, now)
        prior = self.locks.held.get(key)
        if not eligible and (prior is None or prior.rejected):
            # A non-photo key belongs to its application, even if a photo
            # shortcut was configured for the same source.
            binding = Binding("other")
            conflict = False
        # A concurrent clock failure cannot turn this press into stock AFL.
        conflict = conflict or (active and not self.active)
        decision = self.locks.edge(key, binding, edge=edge, sequence=sequence,
                                   generation=generation, clock=clock, active=active,
                                   status=status, session=session, ui_ms=ui_ms,
                                   conflict=conflict or (eligible and self.assigned and key in SHORTCUTS))
        if valid_switch_sequence(sequence):
            self._lock_clock(sequence)
        if decision.withdraw:
            self.focus_takeover()
        self.locks.history.append(decision)
        return decision

    def _display_notice(self, ms, warning, focus_neutral):
        if focus_neutral is not True:
            self.focus_takeover()
        if warning:
            self.locks.notice.cancel()
        return self.locks.notice.paint(ms)
