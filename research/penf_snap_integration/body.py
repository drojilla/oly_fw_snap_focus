"""SF-016. Virtual photo controls and an isolated, volatile preference store."""

import json

from controls import (CHANGES, EVENTS, KEYS, LENS_NOTICES, MF_SWITCH, MOVIE_PRESS,
                      MOVIE_RELEASE, PLAY_PRESS, SLEEP_REQUEST)
from protocol import MODE_INDICATIONS, Op
from traces import Trace
from reference import LENS as SUPPORTED
from snap_focus_calibration import mount_profile, preset_mask, valid_preset
from snap_focus_controller import REFUSALS, UNKNOWN_LEVELS, clock_failure
from snap_focus_locks import MOVIE, DistancePicker, LockInputs, cycle
from snap_focus_ui import encode_preference, restore_distance

MODES = ("S-AF", "C-AF", "MF", "S-AF + MF", "C-AF + TR")
BANKS = ("C1", "C2", "C3", "C4")
CONTEXTS = ("photo", "video", "playback", "hsl", "sleep")
FN1, FN2 = KEYS["CUSTOM_KEY"][1], KEYS["CUSTOM2_KEY"][1]
OK = KEYS["OK_KEY"][1]
MODE_NOTICES = {CHANGES["MODE_DIAL"][0]: Op.MODE_DIAL, PLAY_PRESS: Op.PLAYBACK,
                SLEEP_REQUEST: Op.SLEEP}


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


class Body(LockInputs):
    """Standalone adapter. A false routing result leaves the event with stock."""

    def __init__(self, *, native=False, mode="S-AF", assigned=False, store=None):
        if mode not in MODES:
            raise ValueError("Unknown virtual focus mode")
        self.trace = Trace(native=native)
        super().__init__()
        self.store = store if store is not None else DistanceStore()
        self.mode = mode
        self.distance = restore_distance(None)
        self._restore = self.store.read() if self.store.record else ...
        self.assigned = assigned is True
        self.context = "photo"
        self.bank = self.previous = None
        self.switch_clock = 0

    @property
    def active(self):
        return self.previous is not None

    @property
    def status(self):
        if self.locks.fault:
            return "unavailable"
        return self.trace.state.name if self.trace.native else self.trace.oracle.status

    @property
    def photo_available(self):
        return self.context == "photo" and not self.trace.oracle.engine.mode_pending

    def _sync_mode(self):
        if self.status not in ("pending", "ready"):
            self.locks.notice.cancel()
        if self.status in ("off", *REFUSALS) and self.active:
            self.close_editors()
            if self.mode == "MF":
                self.mode = self.previous
            self.previous = None

    def display(self, now=..., *, ui_ms=..., warning=False, focus_neutral=True):
        """Project the last event snapshot without submitting a TICK."""
        status = self.status
        if now is not ... and status in ("pending", "ready", "out_of_tolerance"):
            if self.trace.native:
                state = self.trace.state
                status = clock_failure(now, state.now, state.deadline) or status
            else:
                status = self.trace.oracle.engine.state(now)
        return self._display(status, ui_ms, warning, focus_neutral)

    def _lock_context(self, now):
        if now is not None and self.active:
            if type(now) is not int or not 0 <= now <= 0xFFFFFFFF:
                self.focus_takeover()
            else:
                self.observe(Op.TICK, now=now, seq=self.trace.oracle.last_seq)
        if self.active and (self.mode != "MF" or not self.photo_available):
            self.focus_takeover()
        return self.status, self.trace.oracle.session

    def _withdraw_input(self):
        self.close_editors()
        self.trace.send(Op.SWITCH, seq=None, value=2)
        if self.locks.conflicting:
            self.focus_takeover()
        self._sync_mode()

    def focus_takeover(self):
        self.observe(Op.AFL_ON, seq=None)

    @property
    def _mount_session(self):
        return self.trace.oracle.session or None

    def _safety(self, levels, message, ordered):
        c = self.trace.oracle.engine
        before = c.levels
        self.trace.send(Op.SAFETY, levels=levels, value=message, seq=... if ordered else None)
        if message or c.levels != before or c.levels == UNKNOWN_LEVELS:
            self.switch_clock = self.key_clock
            self.close_editors()
            self.locks.notice.cancel()
        self._sync_mode()

    def reconcile_focus(self):
        """A separate positive witness, never inferred from an unlock."""
        self.observe(Op.FOCUS_CLEAR)

    def observe(self, op, *, input_sequence=..., **args):
        if op in (Op.START, Op.ATTACH, Op.SWITCH, Op.LOST, Op.SAFETY):
            raise ValueError("Use selection or lens controls")
        if (not self._observation(input_sequence) and op not in MODE_INDICATIONS
                and op != Op.AFL_ON):
            return
        if op in (Op.DISABLE, Op.AFL_ON):
            self.close_editors()
        if op == Op.AFL_ON:
            args.setdefault("seq", None)
        if op == Op.FOCUS_CLEAR and self.locks.conflicting:
            return
        was_ready = self.status == "ready"
        self.trace.send(op, **args)
        if op == Op.MOVEMENT or (was_ready and self.status != "ready"):
            self.locks.notice.cancel()
        if op == Op.FOCUS_CLEAR and not self.trace.oracle.focus_pending:
            self.switch_clock = self.key_clock
        if op in MODE_INDICATIONS or op == Op.PHOTO:
            self.close_editors()
            self.switch_clock = self.key_clock
        if op == Op.SLEEP:
            # A bare sleep notice cannot prove that queued inputs are gone.
            self._sleep_inputs()
            self._mount(None, None, {})
            self.switch_clock = 0
        self._sync_mode()

    def attach(self, lens, profiles=(), *, input_sequence=..., controller_sequence=...):
        """A remount always opens a new session, even for the same lens label."""
        if not self._observation(input_sequence):
            lens, controller_sequence = None, None
        source, rows = mount_profile(lens, profiles)
        if lens is None:
            self.trace.send(Op.LOST, seq=controller_sequence)
        else:
            previous = self.trace.oracle.session
            self.trace.send(Op.ATTACH, seq=controller_sequence, value=preset_mask(rows),
                            sd=int(source == "SD" and bool(rows)))
            if previous and self.trace.oracle.session == previous:
                # This report predates the current mount.
                self._sync_mode()
                return previous
            if not self.trace.oracle.session:
                lens = None
        self.close_editors()
        self.switch_clock = self.key_clock if lens is not None else 0
        self._mount(lens, source, rows if lens is not None else {})
        self._sync_mode()
        return self.trace.oracle.session

    def manual(self, session, engaged, *, sequence=None, controller_sequence=...):
        """Supply controller_sequence only for an independently timestamped observation."""
        if not self._atomic(sequence):
            return
        if type(session) is not int or session != self.trace.oracle.session or not session:
            return
        self.switch_clock = sequence
        value = int(engaged) if type(engaged) is bool else 2
        self.trace.send(Op.SWITCH, session=session, value=value, seq=controller_sequence)
        if engaged is not False:
            self.close_editors()
        elif self.locks.fault and self.trace.oracle.clear and self.photo_available:
            self.locks.fault = False
            if self.status == "unavailable":
                self.trace.send(Op.DISABLE)
        self._sync_mode()

    def select(self, distance, *, enable=False):
        """While inactive, update the preference without dismissing Unavailable."""
        if not valid_preset(distance):
            raise ValueError("Unknown virtual preset")
        if distance not in self.profiles:
            self.reject_distance(distance)
            return
        changed = distance != self.distance
        # A usable fallback can start focus without replacing a deferred row.
        if changed:
            self.store.save(distance)
            self._accept_distance(distance)
        if enable or (changed and self.active):
            self.start()
        elif changed and self.status not in REFUSALS:
            self.observe(Op.DISABLE)

    def reject_distance(self, distance):
        # A rejected START retires any live attempt without submitting A3.
        self.close_editors()
        self.trace.begin(distance, value=2, calibration_session=0, target=0)
        self._sync_mode()

    def start(self, *, fn1=False):
        if not self.photo_available or self.locks.fault:
            return
        profile = self.profiles.get(self.distance)
        # The synthetic 100-tick deadline is independent of the row window.
        self.trace.begin(self.distance, value=int(fn1), deadline=self.trace.now + 101,
                         tolerance=profile.observed_deviation if profile else 0,
                         calibration_session=self.trace.oracle.session if profile else 0,
                         target=profile.nominal_pulse if profile else 0)
        if self.status == "pending":
            self.locks.start()
            if not self.active:
                self.previous, self.mode = self.mode, "MF"
        else:
            self.close_editors()
        self._sync_mode()

    def change_mode(self, mode, *, bank=None):
        if mode not in MODES or (bank is not None and bank not in BANKS):
            raise ValueError("Unknown virtual bank or mode")
        self.close_editors()
        self.observe(Op.PHOTO if self.context == "photo" else Op.DISABLE)
        self.mode = mode
        if bank is not None:
            self.bank = bank

    def enter(self, context, *, inputs_drained=False):
        if context not in CONTEXTS:
            raise ValueError("Unknown UI context")
        self.context = context
        self.close_editors()
        if context in ("video", "playback", "sleep"):
            self.observe({"video": Op.MOVIE, "playback": Op.PLAYBACK, "sleep": Op.SLEEP}[context])
            if context == "sleep" and inputs_drained is True:
                self.locks.clock = 0
        elif context == "hsl":
            self.observe(Op.DISABLE)
        elif self.trace.oracle.engine.mode_pending:
            self.observe(Op.PHOTO)

    def restart(self, *, inputs_drained=False):
        # Controller callback IDs remain monotonic even across an input reset.
        self.enter("sleep", inputs_drained=inputs_drained)
        self.enter("photo")
        self.mode, self.bank = "S-AF", None
        self.assigned = False
        self.distance = restore_distance(None)
        self._restore = self.store.read() if self.store.record else ...

    def _movie_indication(self):
        self.observe(Op.MOVIE, seq=None)

    def route(self, raw, *, delta=None, sequence=None, focus_neutral=None, binding=None,
              generation=None, edge=None, now=None, ui_ms=...):
        """Return ownership, including for a matching release after a mode change."""
        if type(raw) is not int:
            return False
        # Play and sleep are accepted only as phase-free indications.
        stamp = self._level_stamp(sequence, generation, edge if raw in (PLAY_PRESS, SLEEP_REQUEST) else None)
        if raw in LENS_NOTICES:
            self.attach(None, input_sequence=stamp, controller_sequence=None)
            return False
        if raw in (MOVIE_PRESS, MOVIE_RELEASE):
            logical = MOVIE + (raw == MOVIE_RELEASE)
        elif raw in MODE_NOTICES:
            # Stock retains the event. Never infer a bank, detent or new focus mode.
            self.observe(MODE_NOTICES[raw], input_sequence=stamp, seq=None)
            return False
        elif raw == MF_SWITCH:
            # A notification from either edge withdraws the previous clearance.
            # It remains available to stock handling in every context.
            self.manual(self.trace.oracle.session, None, sequence=stamp, controller_sequence=None)
            return False
        elif raw in EVENTS:
            logical = EVENTS[raw][0]
        else:
            return False
        owned = self._route_control(
            logical, edge=edge,
            sequence=sequence, delta=delta, binding=binding, generation=generation,
            now=now, ui_ms=ui_ms, focus_neutral=focus_neutral)
        if isinstance(owned, DistancePicker):
            if owned.distance in self.profiles:
                self.select(owned.distance)
            else:
                self.reject_distance(owned.distance)
            return True
        if owned is not None:
            return owned
        if logical == OK:
            draft, self.draft = self.draft, None
            changed = draft.distance != self.distance
            eligible = draft.distance in self.profiles
            if eligible or not changed:
                self.assigned = draft.assigned
            if not eligible and (changed or draft.enabled):
                self.reject_distance(draft.distance)
                return True
            begin = draft.enabled and not self.active
            if not draft.enabled:
                self.observe(Op.DISABLE)
            if eligible:
                self.select(draft.distance, enable=begin)
        elif logical == FN1:
            if self.active or self.status in REFUSALS:
                self.observe(Op.DISABLE)
            else:
                self.start(fn1=True)
        return True
