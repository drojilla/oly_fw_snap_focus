"""Virtual MF lock inputs and edge ownership. No camera setters or resources."""

from dataclasses import dataclass, replace
from typing import NamedTuple

from snap_focus_calibration import PRESETS_MM
from snap_focus_controller import SafetySnapshot, UNKNOWN_LEVELS, valid_switch_sequence
from snap_focus_notices import notice_asset
from snap_focus_ui import display_snap


class Notice:
    """One transient label on a separate UI clock in milliseconds."""

    def __init__(self):
        self.mode, self.tag = 1, "enu"
        self.fits = True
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
        if ms is ...:
            # An omitted key timestamp shares the most recent simulated UI tick.
            ms = self.last or 0
        if type(ms) is not int or ms < 0:
            self.cancel()
            return False
        if self.last is not None and ms < self.last:
            # A reset or wrap retires the old label. A new down can use this tick.
            self.cancel()
        self.last = ms
        if self.until is not None and ms >= self.until:
            self.cancel()
        return True

    def show(self, ms, owner, kind):
        if self.advance(ms):
            self.generation += 1
            self.owner, self.until = owner, self.last + 1000
            self.asset = notice_asset(self.mode, self.tag, kind, fits=self.fits)

    def paint(self, ms, *, generation=None):
        """Evaluate visibility without advancing or cancelling the UI timer."""
        if generation is not None and generation != self.generation:
            return None
        if ms is ...:
            ms = self.last
        if type(ms) is int and self.until is not None and self.last <= ms < self.until:
            return self.asset
        return None


# Logical IDs from the 3101 assignment experiment, including forced controls.
ARROWS = (0x34, 0x38, 0x3C, 0x40)
UP, DOWN, LEFT, RIGHT = ARROWS
SHUTTER = (0x2C, 0x30)
DIALS = (0xAD, 0xAE)
RINGS = (0xAF, 0xB0)
OK, MENU = 0x44, 0x48
MENU_KEYS = (*ARROWS, OK, MENU)
SETUP_KEYS = (*MENU_KEYS, *DIALS)
FIXED = 0xFC
MOVIE = 0x50
CUSTOM = (MOVIE, 0x5C, 0x60, 0x68, 0x6C, 0x70, 0x74, 0x78, 0x7C, 0x80, 0x8C, 0x90, 0x94)
SOURCES = (*ARROWS, *CUSTOM, FIXED)
CONTROLS = frozenset((*SOURCES, *SETUP_KEYS, *SHUTTER))
REMAP = (22, 84, 88, 106, 473, 605, 2000, 2111, 2134, 2247, 2268, 2351)
SHORTCUTS = (0x5C, 0x60)
FOCUS_ROUTES = ("focus", "mixed", "split")
POSSIBLE_FOCUS = (*FOCUS_ROUTES, "unknown")
POSSIBLE_EXPOSURE = ("hold", "toggle", "split", "mixed", "unknown")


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
    generation: int
    binding: Binding | None
    consumed: bool = False
    release_afl: bool = False
    observed: bool = True
    photo: bool = True


class Locks:
    """One owner per key, one shared AEL slot and independent focus warnings."""

    def __init__(self):
        self.bindings = {}
        self.held = {}
        self.rec_generation = None  # Identifies stock continuations without owning REC.
        self.focus_keys = set()
        self.clock = 0
        self.fault = False
        self.last_decision = None
        self.latched = False
        self.slot = None
        self.notice = Notice()
        self.selection = 0

    def start(self):
        self.selection += 1
        self.notice.cancel()

    def sleep(self):
        self.held.clear()
        self.rec_generation = None
        self.focus_keys.clear()
        # Model delivery of stock's sleep unlock. No synthetic setter.
        self.latched, self.slot = False, None
        self.notice.cancel()

    @property
    def conflicting(self):
        return bool(self.focus_keys)

    def mark_conflict(self, key):
        self.focus_keys.add(key)

    def accept(self, sequence, *, key=None, edge=None, generation=None):
        """C1–C2. Validate the entire input before committing its single clock."""
        if not valid_switch_sequence(sequence) or sequence <= self.clock:
            return False
        if key is not None:
            if type(key) is not int or key not in CONTROLS or not valid_switch_sequence(generation):
                return False
            prior = self.held.get(key)
            if edge == "down":
                if prior or generation != sequence:
                    return False
            elif edge not in ("repeat", "long", "up") or not prior or generation != prior.generation:
                return False
        elif edge is not None or generation is not None:
            return False
        self.clock = sequence
        return True

    def reject(self, key=None, binding=None, edge=None):
        """C4. No inference, pending cleanup or remembered ownership."""
        if binding is None and type(key) is int and key in self.held:
            binding = self.held[key].binding
        if self.slot is not None:
            self.latched = self.slot = None
        if isinstance(binding, Binding):
            route = binding.resolve(key)
            if route in POSSIBLE_EXPOSURE:
                self.latched = self.slot = None
            if type(key) is int and key in SOURCES and route in POSSIBLE_FOCUS and edge == "down":
                self.mark_conflict(key)
        self.held.clear()
        self.notice.cancel()
        self.fault = True
        return Decision(withdraw=True)

    def _uncertain(self, key, prior, binding, route, edge, stamp, photo):
        # Ambiguous assignments cannot certify cleanup or change the press owner.
        routes = {route}
        if prior:
            routes.add(prior.binding.resolve(key))
        if routes.intersection(POSSIBLE_EXPOSURE):
            self.latched = self.slot = None
        focus = bool(routes.intersection(POSSIBLE_FOCUS))
        if edge != "up":
            press = prior or Press(stamp, binding, photo=photo)
            self.held[key] = replace(press, observed=False, release_afl=False)
        if focus:
            self.mark_conflict(key)
        return Decision(bool(prior and prior.consumed), withdraw=focus)

    def _down(self, key, binding, route, sequence, active, show, photo):
        focus = route in FOCUS_ROUTES
        toggle = route == "toggle" or (route == "split" and binding.toggle)
        uncertain = toggle and (self.latched is None or self.slot is not None)
        consumed = active and (focus or route == "denied" or uncertain)
        stock_afl = focus and not active
        self.held[key] = Press(sequence, binding, consumed,
                               stock_afl and not binding.result and binding.context == "ordinary",
                               photo=photo)
        if active and uncertain:
            return Decision(True, withdraw=True)

        calls = ()
        if route in ("hold", "toggle", "split"):
            if not uncertain:
                calls = ("AEL0" if toggle and self.latched else "AEL1",)
            if toggle or not binding.result:
                self.slot = None if toggle else key
            self.latched = None if uncertain or binding.result else calls == ("AEL1",)
        if stock_afl:
            self.mark_conflict(key)
            calls += ("AFL1",)
            if route == "mixed":
                self.latched = self.slot = None
        notice = ("button" if route == "mixed" else "focus") if show and focus else None
        return Decision(consumed, calls, notice, stock_afl)

    def _release(self, key, prior, failed):
        calls = ()
        if self.slot == key:
            calls = ("AEL0",)
            self.slot = None
            self.latched = None if failed else False
        if prior.release_afl:
            calls += ("AFL0",)
        return Decision(prior.consumed, calls, withdraw=bool(prior.release_afl and failed))

    def edge(self, key, binding, *, edge, sequence=None, generation=None, active, status,
             session, ui_ms, conflict, eligible=True, setup=False):
        prior = self.held.get(key) if type(key) is int else None
        if type(key) is int and key == MOVIE and edge == "down":
            self.rec_generation = None
        # C4 needs the possible service even if validation fails.
        if binding is None and prior:
            binding = prior.binding
        if not isinstance(binding, Binding):
            binding = Binding(None)
        if (type(key) is not int or key not in SOURCES or (prior and prior.binding is None)
                or not self.accept(sequence, key=key, edge=edge, generation=generation)):
            return self.reject(key, binding, edge)
        timed = self.notice.advance(ui_ms)
        if edge == "up":
            del self.held[key]
        photo = prior.photo if prior else eligible
        route = binding.resolve(key)
        if not eligible and not photo:
            if (setup or active) and edge == "down" and route in POSSIBLE_FOCUS:
                return self._uncertain(key, prior, binding, route, edge, sequence, photo)
            if edge == "down" and route in POSSIBLE_EXPOSURE:
                # Outside settled photo dispatch, stock may have changed AEL.
                self.latched = self.slot = None
            binding, route = Binding("other"), "other"

        if not prior and not conflict and route != "unknown":
            show = timed and active and status in ("pending", "ready")
            result = self._down(key, binding, route, sequence, active, show, photo)
            if result.notice:
                self.notice.show(ui_ms, (key, sequence, session, self.selection), result.notice)
            return result
        # The service result can vary across the same assignment.
        if (prior and prior.observed and not conflict and route != "unknown"
                and prior.binding == replace(binding, result=prior.binding.result)):
            if edge == "up":
                if photo and not prior.consumed:
                    self.focus_keys.discard(key)
                return self._release(key, prior, binding.result)
            return Decision(prior.consumed)
        return self._uncertain(key, prior, binding, route, edge, sequence, photo)


def cycle(distance, step, available=PRESETS_MM, *, wrap=True):
    """Find the next eligible row. An unchanged value means no new request."""
    index = PRESETS_MM.index(distance)
    for _ in range(len(PRESETS_MM) - 1):
        index += step
        if not wrap and not 0 <= index < len(PRESETS_MM):
            break
        index %= len(PRESETS_MM)
        if PRESETS_MM[index] in available:
            return PRESETS_MM[index]
    return distance


@dataclass
class Draft:
    enabled: bool
    distance: int | None
    assigned: bool
    row: int = 0

    def edit(self, key, delta=None):
        if key in (UP, DOWN):
            self.row = (self.row + (1 if key == DOWN else -1)) % 3
            return
        step = delta if key in DIALS else (1 if key == RIGHT else -1)
        if type(step) is not int or step not in (-1, 1):
            return
        if self.row == 0:
            self.enabled = not self.enabled
        elif self.row == 1:
            self.distance = cycle(self.distance, step)
        else:
            self.assigned = not self.assigned


@dataclass
class DistancePicker:
    kind: str
    distance: int | None


class LockInputs:
    """One bounded press table and input clock for both host adapters."""

    def __init__(self):
        self.locks = Locks()
        self.lens = None
        self.profiles = {}
        self.source = None
        self._restore = ...
        self.live_strip = False  # Historical replay cycles on each Fn2 down.
        self.close_editors()

    def _mount(self, lens, source, rows):
        self.lens, self.profiles = lens, rows
        self.source = source if rows else None
        if lens is not None and self._restore in rows:
            self._accept_distance(self._restore)

    def _accept_distance(self, distance):
        # A newer confirmed choice also supersedes any deferred preference.
        self.distance = distance
        self._restore = ...

    def observe_safety(self, sample=None, *, sequence=None, generation=None, edge=None, message=0):
        """Stock-only atomic input, separate from translated button IDs.

        A complete sample attests to drain. Touch messages and escaped
        shooting invalidate both exposure knowledge and focus clearance.
        """
        stamp = self._level_stamp(sequence, generation, edge)
        ordered = self.locks.accept(stamp)
        levels = (sample.levels(self._mount_session)
                  if ordered and self.photo_available and isinstance(sample, SafetySnapshot)
                  else UNKNOWN_LEVELS)
        if type(message) is not int or message not in (0, 1, 2, 57, 58, 59, 69):
            message = 2
        if message == 69 and ordered and sample is None:
            levels = 0  # Invalidation only. No settings supplied by status 69.
        if levels == UNKNOWN_LEVELS or message in (2, 57, 58, 59):
            self.locks.latched = self.locks.slot = None
        self._safety(levels, message, ordered)
        if not ordered:
            # Classify the interrupted attempt before C4 discards it.
            return self._reject_input()
        return False

    def close_editors(self):
        self.draft = self.picker = None

    @property
    def availability(self):
        return tuple(mm in self.profiles for mm in PRESETS_MM)

    def open_distance_menu(self):
        """Virtual stock AF/MF row. Only a confirmed edit can apply a value."""
        if self.lock_eligible and not self.locks.fault:
            self.locks.notice.cancel()
            self.picker = DistancePicker("menu", self.distance)

    def _picker_action(self, key, delta):
        """Return a distance to apply, or consume navigation without applying it."""
        picker = self.picker
        if key in (MENU, OK):
            self.picker = None
            return picker if key == OK and picker.kind == "menu" else True
        step = delta if key in DIALS else (-1 if key in (UP, LEFT) else 1)
        if type(step) is int and step in (-1, 1):
            rows = self.profiles if picker.kind == "strip" else PRESETS_MM
            distance = cycle(picker.distance, step, rows, wrap=False)
            if distance != picker.distance:
                picker.distance = distance
                if picker.kind == "strip":
                    return picker
        return True

    def _picker_key(self, key):
        return self.picker is not None and (key in MENU_KEYS or key == DIALS[0])

    @property
    def held(self):
        return {key: press.consumed for key, press in self.locks.held.items()}

    @property
    def key_clock(self):
        return self.locks.clock

    def _reject_input(self, key=None, binding=None, edge=None):
        self.locks.reject(key, binding, edge)
        self._withdraw_input()
        return False

    @staticmethod
    def _level_stamp(sequence, generation, edge=None):
        # Ignore phase metadata at the caller for lens, MF and mode dial
        # changes. Deliver malformed warnings without order so C4 still runs.
        if (edge is not None or not valid_switch_sequence(sequence)
                or (generation is not None and
                    (not valid_switch_sequence(generation) or generation != sequence))):
            return None
        return sequence

    def _atomic(self, sequence):
        return self.locks.accept(sequence) or self._reject_input()

    def _observation(self, input_sequence):
        # Omission denotes a controller-only observation. Explicit None is
        # a delivered input without order and must fail closed.
        return input_sequence is ... or self._atomic(input_sequence)

    def _sleep_inputs(self):
        self.locks.sleep()

    @property
    def assigned(self):
        return self._assigned

    @assigned.setter
    def assigned(self, enabled):
        if enabled is True and self._shortcut_busy():
            raise ValueError("A stock lock already owns a Snap shortcut")
        self._assigned = enabled is True

    def _shortcut_busy(self):
        # A residual focus warning has no press owner. Assignment alone
        # cannot clear it or attest to stock focus having stopped.
        return any(k in self.locks.bindings or (k in self.locks.held and self.locks.held[k].binding)
                   for k in SHORTCUTS)

    def bind_lock(self, key, binding):
        """Register a stock lookup, or supply None after verified removal of an idle binding."""
        if (type(key) is not int or key not in SOURCES
                or (self.assigned and key in SHORTCUTS)):
            raise ValueError("Invalid or conflicting stock assignment")
        if binding is None:
            if key not in self.locks.bindings or key in self.locks.held:
                raise ValueError("Expected a registered stock assignment with no held press")
            del self.locks.bindings[key]
            return
        if not isinstance(binding, Binding):
            raise ValueError("Invalid stock assignment")
        if (key in self.locks.held or self.active) and binding.resolve(key) in POSSIBLE_FOCUS:
            self.locks.mark_conflict(key)
            self.focus_takeover()
        self.locks.bindings[key] = binding

    @property
    def lock_eligible(self):
        return self.photo_available and not self.setup_open

    @property
    def setup_open(self):
        return self.draft is not None or (self.picker is not None and self.picker.kind == "menu")

    def open_setup(self):
        """Only explicit entry opens the virtual submenu."""
        if self.lock_eligible and not self.locks.fault:
            self.locks.notice.cancel()
            self.picker = None
            self.draft = Draft(self.active, self.distance, self.assigned)

    def _button_edge(self, key, edge, sequence, generation, delta, focus_neutral, binding):
        if not self.locks.accept(sequence, key=key, edge=edge, generation=generation):
            return self._reject_input(key, binding, edge)
        if edge != "down":
            press = self.locks.held[key]
            if edge == "up":
                del self.locks.held[key]
            return press.consumed

        if key in SHUTTER:
            self.picker = None
        if key in SHUTTER and focus_neutral is not True and self.photo_available:
            self.focus_takeover()
        if key == MENU:
            self.locks.notice.cancel()
        reserved = (self.draft is not None and key in SETUP_KEYS) or self._picker_key(key)
        shortcut = (key in SHORTCUTS and self.assigned and self.lock_eligible
                    and not self.locks.fault)
        self.locks.held[key] = Press(generation, None, reserved or shortcut)
        if shortcut and key == SHORTCUTS[0]:
            self.picker = None
        if shortcut and key == SHORTCUTS[1]:
            if not self.live_strip:
                distance = cycle(self.distance, 1, self.profiles)
                return True if distance == self.distance else DistancePicker("cycle", distance)
            if self.picker is not None:
                self.picker = None
            elif self.active:
                self.picker = DistancePicker("strip", self.distance)
            return True
        if not reserved:
            return None if shortcut else False
        if self.picker is not None:
            return self._picker_action(key, delta)
        if key in ARROWS or key in DIALS:
            self.draft.edit(key, delta)
        elif key == OK and not (self.draft.assigned and self._shortcut_busy()):
            return None
        else:
            self.draft = None
        return True

    def _route_control(self, event, *, edge, sequence, delta, binding, generation,
                       now, ui_ms, focus_neutral):
        """Return ownership, a picker selection, or None for a setup OK or Fn action."""
        if event in RINGS or (event in DIALS and edge is None):
            if not self._atomic(self._level_stamp(sequence, generation, edge)):
                return False
            if self._picker_key(event):
                return self._picker_action(event, delta)
            if self.draft is not None and event in DIALS:
                self.draft.edit(event, delta)
                return True
            return False

        key = event if event in DIALS else event & ~1
        if key not in CONTROLS:
            return False
        prior = self.locks.held.get(key)
        # Use the current Movie registration on every edge, including release (0x51).
        if binding is None or key == MOVIE:
            binding = self.locks.bindings.get(key, binding)
        if event != key:
            if edge not in (None, "up"):
                return self._reject_input(key, binding, "up")
            edge = "up"
        elif edge is None:
            edge = "down"
        continuation = edge in ("repeat", "long", "up")
        if (key == MOVIE and continuation and valid_switch_sequence(generation)
                and generation == self.locks.rec_generation):
            # A registration after REC cannot turn its continuation into a lock.
            binding = None
        reserved = (self.setup_open or self.picker is not None) and key in ARROWS and edge == "down"
        lock = prior.binding is not None if prior and continuation else binding is not None
        if key in SOURCES and lock and not reserved:
            return self.lock_edge(key, binding, edge=edge, sequence=sequence,
                                  generation=generation, now=now, ui_ms=ui_ms).consumed
        if key == MOVIE:
            # Stock REC has no press record. A live shortcut still bars a second down.
            if prior is not None or (edge != "down" and not continuation):
                accepted = self._reject_input(key, binding, edge)
            else:
                accepted = self._atomic(sequence)
            if edge == "down":
                self.locks.rec_generation = (
                    generation if accepted and valid_switch_sequence(generation) else None)
                self._movie_indication()  # Keep the mode warning even on a C1 fault.
            return False
        return self._button_edge(key, edge, sequence, generation, delta, focus_neutral, binding)

    def lock_edge(self, key, binding, *, sequence=None, edge="down", generation=None,
                  now=None, ui_ms=...):
        active = self.active
        status, session = self._lock_context(now)
        eligible = self.lock_eligible
        conflict = ((active and not self.active)
                    or (eligible and self.assigned and key in SHORTCUTS))
        before = self.key_clock
        decision = self.locks.edge(key, binding, edge=edge, sequence=sequence,
                                   generation=generation, active=active, status=status,
                                   session=session, ui_ms=ui_ms, eligible=eligible,
                                   setup=self.setup_open, conflict=conflict)
        if self.key_clock == before:
            # Only a rejected edge can leave the input clock unchanged.
            self._withdraw_input()
        elif decision.withdraw:
            self.focus_takeover()
        self.locks.last_decision = decision
        return decision

    def observe_ui(self, ms, *, warning=False, focus_neutral=True):
        """Deliver a UI tick or an interruption independently of rendering."""
        self.locks.notice.advance(ms)
        if focus_neutral is not True:
            self.focus_takeover()
        if warning:
            self.locks.notice.cancel()

    def _display(self, status, ms, warning, focus_neutral):
        if focus_neutral is not True and self.active:
            status = "unavailable"
        notice = None if warning else self.locks.notice.paint(ms)
        return display_snap(self.distance, status, notice=notice, source=self.source)
