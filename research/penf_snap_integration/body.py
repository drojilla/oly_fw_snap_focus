"""SF-016. Virtual photo controls and an isolated, volatile preference store."""

from dataclasses import dataclass
import json

from controls import (CHANGES, EVENTS, KEYS, LENS_NOTICES, MF_SWITCH, MOVIE_PRESS,
                      PLAY_PRESS, SLEEP_REQUEST)
from protocol import MODE_INDICATIONS, Op
from traces import Trace
from reference import LENS as SUPPORTED
from snap_focus_calibration import Calibration, PRESETS_MM, valid_preset
from snap_focus_controller import accepts_switch, valid_switch_sequence
from snap_focus_ui import encode_preference, restore_distance

MODES = ("S-AF", "C-AF", "MF", "S-AF + MF", "C-AF + TR")
BANKS = ("C1", "C2", "C3", "C4")
CONTEXTS = ("photo", "video", "playback", "hsl", "sleep")
FN1, FN2 = KEYS["CUSTOM_KEY"][1], KEYS["CUSTOM2_KEY"][1]
MENU, OK = KEYS["MENU_KEY"][1], KEYS["OK_KEY"][1]
UP, DOWN, LEFT, RIGHT = (KEYS[key + "_KEY"][1] for key in ("UP", "DOWN", "LEFT", "RIGHT"))
DIALS = (CHANGES["MAIN_DIAL"][1], CHANGES["SUB_DIAL"][1])
MODE_NOTICES = {CHANGES["MODE_DIAL"][0]: Op.MODE_DIAL, MOVIE_PRESS: Op.MOVIE,
                PLAY_PRESS: Op.PLAYBACK, SLEEP_REQUEST: Op.SLEEP}


def unique_pairs(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate preference key")
    return result


class DistanceStore:
    """One independent virtual record. No settings bank or filesystem operations."""

    def __init__(self, record=b""):
        self.record = record

    def save(self, distance):
        self.record = json.dumps(encode_preference(distance), sort_keys=True,
                                 separators=(",", ":"), allow_nan=False).encode("ascii")

    def read(self):
        try:
            if type(self.record) is not bytes or len(self.record) > 128:
                raise ValueError("Invalid preference length")
            value = json.loads(self.record.decode("ascii"), object_pairs_hook=unique_pairs)
        except ValueError:
            value = None
        return restore_distance(value)


@dataclass
class Draft:
    enabled: bool
    distance: int | None
    assigned: bool
    row: int = 0


class Body:
    """Standalone adapter. A false routing result leaves the event with stock."""

    def __init__(self, *, native=False, mode="S-AF", assigned=False, store=None):
        if mode not in MODES:
            raise ValueError("Unknown virtual focus mode")
        self.trace = Trace(native=native)
        self.store = store if store is not None else DistanceStore()
        self.mode = mode
        self.distance = self.store.read()
        self.assigned = assigned is True
        self.context = "photo"
        self.bank = self.previous = self.draft = None
        self.lens = None
        self.profiles = {}
        self.held = {}
        self.key_clock = self.switch_clock = 0
        self.clear_at_selection = None
        self.last_edge = {}

    @property
    def active(self):
        return self.previous is not None

    @property
    def status(self):
        return self.trace.state.name if self.trace.native else self.trace.oracle.status

    @property
    def photo_available(self):
        return self.context == "photo" and not self.trace.oracle.engine.mode_pending

    def _sync_mode(self):
        if self.status in ("off", "unavailable") and self.active:
            self.mode, self.previous = self.previous, None
            self.clear_at_selection = None

    def observe(self, op, *, input_sequence=None, **args):
        if op in (Op.START, Op.ATTACH, Op.SWITCH, Op.LOST):
            raise ValueError("Use selection or lens controls")
        self.trace.send(op, **args)
        # Only an explicit input timestamp shares the buttons' sequence.
        if valid_switch_sequence(input_sequence):
            self.key_clock = max(self.key_clock, input_sequence)
        if op in MODE_INDICATIONS or op == Op.PHOTO:
            self.draft = None
            self.switch_clock = self.key_clock
        if op == Op.SLEEP:
            # Releases may be lost during sleep. Keep the clock to reject stale presses.
            self.held.clear()
            self.last_edge.clear()
            self.lens = None
            self.profiles = {}
            self.switch_clock = 0
        self._sync_mode()

    def attach(self, lens, profiles=(), *, input_sequence=None):
        """A remount always opens a new session, even for the same lens label."""
        stamp = input_sequence if valid_switch_sequence(input_sequence) else 0
        self.key_clock = max(self.key_clock, stamp)
        self.draft = None
        self.switch_clock = self.key_clock if lens is not None else 0
        self.lens = lens
        self.profiles = {}
        if lens is None:
            self.trace.send(Op.LOST)
        else:
            self.trace.send(Op.ATTACH)
            if lens == SUPPORTED:
                for profile in profiles:
                    if (not isinstance(profile, Calibration) or profile.lens_id != lens
                            or not valid_preset(profile.preset_mm)
                            or type(profile.nominal_pulse) is not int
                            or not 0 <= profile.nominal_pulse <= 65535
                            or type(profile.observed_deviation) is not int
                            or not 0 <= profile.observed_deviation <= 65535):
                        continue
                    # Conflicting or duplicate profiles do not qualify a preset.
                    key = profile.preset_mm
                    self.profiles[key] = None if key in self.profiles else profile
        self._sync_mode()
        return self.trace.oracle.session

    def manual(self, session, engaged, *, sequence=None):
        """Only for independently observed levels, including explicit uncertainty."""
        if type(session) is not int or session != self.trace.oracle.session or not session:
            return
        if valid_switch_sequence(sequence):
            # Key and switch sequences are independent of controller ticks.
            if not accepts_switch(sequence, clear=engaged is False, latest=self.switch_clock,
                                  clear_at_selection=self.clear_at_selection):
                return
            self.switch_clock = max(self.switch_clock, sequence)
            self.key_clock = max(self.key_clock, sequence)
            value = int(engaged) if type(engaged) is bool else 2
            self.trace.send(Op.SWITCH, session=session, value=value)
        else:
            engaged = None
            self.trace.send(Op.SWITCH, session=session, seq=0, value=2)
        if engaged is not False:
            self.draft = None
        self._sync_mode()

    def select(self, distance):
        if not valid_preset(distance):
            raise ValueError("Unknown virtual preset")
        changed = distance != self.distance
        self.store.save(distance)
        self.distance = distance
        if changed and self.active:
            self.start()
        elif changed:
            self.observe(Op.DISABLE)

    def start(self):
        if not self.photo_available:
            return
        profile = self.profiles.get(self.distance)
        # One pulse and 100 ticks are synthetic test choices. A real adapter
        # would require separate evidence for both values.
        self.trace.begin(self.distance, deadline=self.trace.now + 101, tolerance=1,
                         calibration_session=self.trace.oracle.session if profile else 0,
                         target=profile.nominal_pulse if profile else 0)
        if self.status == "pending":
            self.clear_at_selection = self.switch_clock
            if not self.active:
                self.previous, self.mode = self.mode, "MF"
        self._sync_mode()

    def change_mode(self, mode, *, bank=None):
        if mode not in MODES or (bank is not None and bank not in BANKS):
            raise ValueError("Unknown virtual bank or mode")
        self.draft = None
        self.observe(Op.PHOTO if self.context == "photo" else Op.DISABLE)
        self.mode = mode
        if bank is not None:
            self.bank = bank

    def enter(self, context):
        if context not in CONTEXTS:
            raise ValueError("Unknown UI context")
        self.context = context
        self.draft = None
        if context in ("video", "playback", "sleep"):
            self.observe({"video": Op.MOVIE, "playback": Op.PLAYBACK, "sleep": Op.SLEEP}[context])
        elif context == "hsl":
            self.observe(Op.DISABLE)
        elif self.trace.oracle.engine.mode_pending:
            self.observe(Op.PHOTO)

    def restart(self):
        # Keep the sequence counter monotonic so a delayed callback from the
        # previous boot cannot match an otherwise identical session.
        self.enter("sleep")
        self.enter("photo")
        self.mode, self.bank = "S-AF", None
        self.assigned = False
        self.distance = self.store.read()

    def open_setup(self):
        """Explicit proposed Snap submenu. Never intercept stock menu entry."""
        if self.photo_available and self.draft is None:
            self.draft = Draft(self.active, self.distance, self.assigned)

    def _edit(self, key, delta):
        draft = self.draft
        if key == MENU:
            self.draft = None
        elif key == OK:
            self.draft = None
            self.assigned = draft.assigned
            begin = draft.enabled and not self.active
            if not draft.enabled:
                self.observe(Op.DISABLE)
            self.select(draft.distance)
            if begin:
                self.start()
        elif key in (UP, DOWN):
            draft.row = (draft.row + (1 if key == DOWN else -1)) % 3
        elif key in (LEFT, RIGHT, *DIALS):
            step = delta if key in DIALS else (1 if key == RIGHT else -1)
            if type(step) is not int or step not in (-1, 1):
                return False
            if draft.row == 0:
                draft.enabled = not draft.enabled
            elif draft.row == 1:
                draft.distance = cycle(draft.distance, step)
            else:
                draft.assigned = not draft.assigned
        else:
            return False
        return True

    def route(self, raw, *, delta=None, sequence=None):
        """Return ownership, including for a matching release after a mode change."""
        if type(raw) is not int:
            return False
        if raw in LENS_NOTICES:
            self.attach(None, input_sequence=sequence)
            return False
        if raw in MODE_NOTICES:
            # Stock retains the event. Never infer a bank, detent or new focus mode.
            self.observe(MODE_NOTICES[raw], input_sequence=sequence)
            return False
        if raw == MF_SWITCH:
            # A notification from either edge withdraws the previous clearance.
            # It remains available to stock handling in every context.
            self.manual(self.trace.oracle.session, None, sequence=sequence)
            return False
        if raw not in EVENTS:
            return False
        logical = EVENTS[raw][0]
        if sequence is None:
            sequence = self.key_clock + 1
        if type(sequence) is not int or sequence <= 0:
            return False
        if logical < 0xAC:
            key = logical & ~1
            owned = self.held.get(key, False)
            if sequence <= self.last_edge.get(key, 0):
                return owned
            if logical != key:
                self.last_edge[key] = sequence
                self.key_clock = max(self.key_clock, sequence)
                return self.held.pop(key, False)
            if sequence <= self.key_clock:
                return owned
            self.key_clock = self.last_edge[key] = sequence
            if key in self.held:
                return owned
            self.held[key] = self._press(key, delta)
            return self.held[key]
        if sequence <= self.key_clock:
            return False
        self.key_clock = sequence
        return self._press(logical, delta)

    def _press(self, key, delta):
        if not self.photo_available:
            return False
        if self.draft is not None:
            return self._edit(key, delta)
        if not self.assigned:
            return False
        if key == FN1:
            if self.active or self.status == "unavailable":
                self.observe(Op.DISABLE)
            else:
                self.start()
        elif key == FN2:
            self.select(cycle(self.distance, 1))
        else:
            return False
        return True


def cycle(distance, step):
    return PRESETS_MM[(PRESETS_MM.index(distance) + step) % len(PRESETS_MM)]
