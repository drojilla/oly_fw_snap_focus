"""Virtual MF lock inputs and edge ownership. No camera setters or resources."""

from dataclasses import dataclass, replace
from typing import NamedTuple

from snap_focus_calibration import PRESETS_MM
from snap_focus_controller import valid_switch_sequence
from snap_focus_notices import notice_asset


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
        if generation is not None and generation != self.generation:
            return None
        if self.advance(ms):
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
FIXED = 0xFC
CUSTOM = (0x50, 0x5C, 0x60, 0x68, 0x6C, 0x70, 0x74, 0x78, 0x7C, 0x80, 0x8C, 0x90, 0x94)
SOURCES = (*ARROWS, *CUSTOM, FIXED)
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
    generation: int | None
    binding: Binding
    consumed: bool = False
    release_afl: bool = False
    observed: bool = True
    photo: bool = True


class Locks:
    """One owner per key, one shared AEL slot and independent focus warnings."""

    def __init__(self):
        self.bindings = {}
        self.held = {}
        self.focus_keys = set()
        self.history = []
        self.latched = False
        self.slot = None
        self.notice = Notice()
        self.selection = 0

    def start(self):
        self.selection += 1
        self.notice.cancel()

    def sleep(self):
        self.held.clear()
        self.focus_keys.clear()
        # Model delivery of stock's sleep unlock. No synthetic setter.
        self.latched, self.slot = False, None
        self.notice.cancel()

    @property
    def conflicting(self):
        return bool(self.focus_keys)

    def mark_conflict(self, key):
        self.focus_keys.add(key)

    def _uncertain(self, key, prior, binding, route, edge, stamp, released, photo):
        # Stock may have run either assignment. Never replay a guessed unlock.
        routes = {route}
        if prior:
            routes.add(prior.binding.resolve(key))
        if routes.intersection(POSSIBLE_EXPOSURE):
            self.latched = self.slot = None
        focus = bool(routes.intersection(POSSIBLE_FOCUS))
        if edge != "up":
            self.held[key] = Press(stamp, binding, observed=False, photo=photo)
        if focus and not released:
            self.mark_conflict(key)
        return Decision(withdraw=focus and not released)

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

    def edge(self, key, binding, *, edge, sequence, generation, clock, active, status,
             session, ui_ms, conflict, eligible=True, setup=False):
        timed = self.notice.advance(ui_ms)
        prior = self.held.get(key)
        stamp = sequence if valid_switch_sequence(sequence) else None
        if edge == "up" and prior:
            # A numbered release before this press belongs to an older
            # generation. Keep the current owner and any pending cleanup.
            if stamp is not None and prior.generation is not None and stamp < prior.generation:
                return Decision(prior.consumed)
            del self.held[key]
        # A photo owner survives a context change. Conversely a press in
        # another application cannot certify cleanup when photo resumes.
        photo = prior.photo if prior and edge != "down" else eligible
        if binding is None and edge != "down":
            if prior:
                binding = prior.binding
            elif edge == "up":
                binding = Binding("other")
        if not isinstance(binding, Binding):
            binding = Binding(None)
        route = binding.resolve(key)
        if not eligible and not photo:
            # Stock may see AFL during setup, even before the first OK.
            # Navigation has already been claimed by the submenu.
            if (setup or active) and edge == "down" and route in POSSIBLE_FOCUS:
                return self._uncertain(key, prior, binding, route, edge, stamp, False, photo)
            binding, route = Binding("other"), "other"
        fresh = stamp is not None and stamp > clock
        expected = stamp if edge == "down" else prior.generation if prior else None
        current = generation is None or (valid_switch_sequence(generation) and generation == expected)
        consistent = current and not conflict and route != "unknown"
        if edge == "down" and prior is None and fresh and consistent:
            show = timed and active and status in ("pending", "ready")
            result = self._down(key, binding, route, sequence, active, show, photo)
            if result.notice:
                self.notice.show(ui_ms, (key, sequence, session, self.selection), result.notice)
            return result

        # A service result may change between calls. It is not an assignment.
        same = (prior is not None and prior.binding.resolve(key) == route
                and prior.binding == replace(binding, result=prior.binding.result))
        # A missing lookup after unbinding supplies no evidence of a
        # release. Require a matching stock press from the photo context.
        released = (edge == "up" and photo and fresh and current and not conflict
                    and same and not prior.consumed)
        if released:
            self.focus_keys.discard(key)
        continuation = edge in ("up", "repeat", "long")
        if same and consistent and prior.observed:
            if fresh and continuation:
                if edge == "up":
                    return self._release(key, prior, binding.result)
                return Decision(prior.consumed)
            # Without order only an exact identity can retain Snap ownership.
            replay = edge == "down" and stamp == prior.generation
            identified = continuation and generation is not None and (
                stamp is None or stamp > prior.generation)
            if prior.consumed and (replay or identified):
                if edge == "up" and self.slot == key:
                    self.latched = self.slot = None
                return Decision(True)

        return self._uncertain(key, prior, binding, route, edge, stamp, released, photo)


def cycle(distance, step):
    return PRESETS_MM[(PRESETS_MM.index(distance) + step) % len(PRESETS_MM)]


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


class LockInputs:
    """Common logical assignment boundary for the two virtual adapters."""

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
        return any(k in self.locks.bindings or k in self.locks.held for k in SHORTCUTS)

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
        if key in self.locks.held or (self.active and key in self.locks.bindings):
            possible_focus = binding.resolve(key) in POSSIBLE_FOCUS
            if possible_focus:
                self.locks.mark_conflict(key)
                self.focus_takeover()
        self.locks.bindings[key] = binding

    @property
    def lock_eligible(self):
        return self.photo_available and not self.setup_open

    @property
    def setup_open(self):
        return self.draft is not None

    def open_setup(self):
        """Only explicit entry opens the virtual submenu."""
        if self.photo_available and not self.setup_open:
            self.locks.notice.cancel()
            self.draft = Draft(self.active, self.distance, self.assigned)

    def _route_control(self, event, *, buttons, last, clock, sequence, delta, binding,
                       generation, now, ui_ms, focus_neutral, synthetic=False):
        """Return ownership, or None for a claimed OK or Fn action to apply."""
        if event in DIALS or event in RINGS:
            owned = self.setup_open and event in DIALS
            if valid_switch_sequence(sequence) and sequence > clock:
                self._lock_clock(sequence)
                if owned:
                    self.draft.edit(event, delta)
            return owned
        if event in SHUTTER and focus_neutral is not True and self.photo_available:
            self.focus_takeover()
        if event == MENU:
            self.locks.notice.cancel()
        key = event & ~1
        if key in SOURCES:
            decision = self._route_lock(key, binding, up=key != event, buttons=buttons,
                                        sequence=sequence, generation=generation, now=now, ui_ms=ui_ms)
            if decision is not None:
                return decision.consumed
        elif key not in SHUTTER and key not in MENU_KEYS:
            return False
        # Only the raw test adapter can request a synthetic shortcut press.
        if synthetic and event in SHORTCUTS:
            sequence = clock + 1
        owned = self._button_edge(key, key != event, sequence, buttons, last, clock)
        if owned is not None:
            return owned
        if self.setup_open and key in MENU_KEYS:
            buttons[key] = True
            if key in ARROWS:
                self.draft.edit(key)
            elif (key == OK and sequence is not None
                  and not (self.draft.assigned and self._shortcut_busy())):
                return None
            else:
                self.draft = None
            return True
        buttons[key] = key in SHORTCUTS and self.assigned and self.lock_eligible
        return None if buttons[key] else False

    def _route_lock(self, key, binding, *, up, buttons, sequence, generation, now, ui_ms):
        """Return None only when the adapter must handle a virtual control."""
        if buttons.get(key, False):
            # A menu arrow owns its up just like a claimed Fn shortcut.
            return None
        reserved = self.setup_open and key in ARROWS
        if binding is None:
            binding = self.locks.bindings.get(key)
        tracked = key in self.locks.held or (up and key in self.locks.focus_keys)
        if tracked or (not reserved and binding is not None):
            # A pass-through Fn edge must not shadow a later lock assignment.
            if buttons.get(key) is False:
                del buttons[key]
            return self.lock_edge(key, binding, edge="up" if up else "down", sequence=sequence,
                                  generation=generation, now=now, ui_ms=ui_ms)
        ordered = valid_switch_sequence(sequence)
        if reserved or (key in SHORTCUTS and (self.assigned or ordered)):
            return None
        # An unassigned stock key has no Snap owner. Do not invent a
        # timestamp or let a virtual menu hold shadow a later assignment.
        if up:
            buttons.pop(key, None)
        if ordered:
            self._lock_clock(sequence)
        return Decision()

    def _button_edge(self, key, up, sequence, buttons, last, clock):
        """Return ownership, or None for a new virtual press to dispatch."""
        owned = buttons.get(key, False)
        if sequence is None:
            if up:
                return buttons.pop(key, False)
            # Only a local menu press can take ownership without a stamp.
            if self.setup_open and key in MENU_KEYS and key not in buttons:
                return None
            return owned
        if (not valid_switch_sequence(sequence) or sequence <= last.get(key, 0)
                or (not up and sequence <= clock)):
            # A rejected navigation press must not escape to a stock assignment.
            return owned or (not up and self.setup_open and key in ARROWS)
        last[key] = sequence
        self._lock_clock(sequence)
        if up:
            return buttons.pop(key, False)
        return owned if key in buttons else None

    def lock_edge(self, key, binding, *, sequence, edge="down", generation=None,
                  now=None, ui_ms=0):
        active = self.active
        if type(key) is not int or key not in SOURCES:
            # No usable identity to retain. Require an independent witness.
            self.locks.latched = self.locks.slot = None
            self.focus_takeover()
            decision = Decision(withdraw=True)
            self.locks.history.append(decision)
            return decision
        status, session, clock, conflict = self._lock_context(key, now)
        eligible = self.lock_eligible
        # A concurrent clock failure disqualifies classification.
        conflict = conflict or (active and not self.active)
        decision = self.locks.edge(key, binding, edge=edge, sequence=sequence,
                                   generation=generation, clock=clock, active=active,
                                   status=status, session=session, ui_ms=ui_ms, eligible=eligible,
                                   setup=self.setup_open,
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
