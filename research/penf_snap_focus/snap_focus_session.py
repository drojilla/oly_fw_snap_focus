"""Opt-in interaction model for PEN-F 3101. No input, display or lens I/O."""

from snap_focus_controller import SnapFocusController, accepts_switch, valid_switch_sequence
from snap_focus_locks import OK, LockInputs, Locks, cycle
from snap_focus_model import LensSessions
from snap_focus_ui import display_snap, restore_distance


# Logical UI events. Binding the two custom keys to Snap is a proposal.
FN1_PRESS, FN1_RELEASE = 0x5C, 0x5D
FN2_PRESS, FN2_RELEASE = 0x60, 0x61
LENS_NOTICES = (0x16, 0x17, 0x18)  # Down, setup and trouble all break continuity.
MODE_NOTICES = {0xAC: "mode_dial", 0x50: "movie", 0x4C: "playback"}


class SnapFocusSession(LockInputs):
    """Coordinate a modeled mode change and an externally observed lens session."""

    def __init__(self, mode, *, preference=None, assigned=False):
        self.controller = SnapFocusController()
        self.locks = Locks()
        self._sessions = LensSessions()
        self._held = {}
        self._key_sequences = {}
        self._key_clock = 0
        self.last_consumed = False
        self._previous = None
        self._manual_sequence = None
        self._clear_at_selection = None
        self.session = None
        self.manual = None
        self.mode = mode
        self.assigned = assigned is True
        self.photo = True
        self.draft = None
        self.distance = restore_distance(preference)
        self.notice = None

    @property
    def active(self):
        return self._previous is not None

    @property
    def photo_available(self):
        return self.photo and not self.controller.mode_pending

    def disable(self):
        self.locks.notice.cancel()
        self.controller.disable()
        if self.active and self.mode == "MF":
            self.mode = self._previous
        self._previous = None
        self._clear_at_selection = None
        self.notice = None

    def _lock_context(self, key, now):
        if now is None:
            now = self.controller._last_time
        elif self.active and (type(now) is not int or not 0 <= now <= 0xFFFFFFFF):
            self.focus_takeover()
        status = self.notice or self.controller.state(now)
        if status == "unavailable" and self.active:
            self.disable()
            self.notice = status
        if status not in ("pending", "ready"):
            self.locks.notice.cancel()
        if self.active and (self.mode != "MF" or not self.photo_available):
            self.focus_takeover()
        return status, self.session, self._key_clock, key in self._held

    def _lock_clock(self, sequence):
        self._key_clock = max(self._key_clock, sequence)

    def focus_takeover(self, *, input_sequence=None):
        self.draft = None
        if valid_switch_sequence(input_sequence):
            self._key_clock = max(self._key_clock, input_sequence)
        interrupted = self.active or self.notice == "unavailable"
        self.disable()
        self.controller.focus_takeover()
        self.manual = None
        if interrupted:
            self.notice = "unavailable"

    def reconcile_focus(self):
        if not self.locks.conflicting:
            self.controller.focus_reconciled()
            self._manual_sequence = self._key_clock

    def observe_lens(self, lens_id, *, input_sequence=None, remount=False):
        """Distinguish polling a stable ID from a known remount of the same lens."""
        if valid_switch_sequence(input_sequence):
            self._key_clock = max(self._key_clock, input_sequence)
        if remount:
            self._sessions.invalidate()
        session = self._sessions.observe(lens_id)
        if session != self.session:
            self.draft = None
            interrupted = self.active
            self.disable()
            if interrupted:
                self.notice = "unavailable"
            self.session = session
            self.manual = None
            self._manual_sequence = self._key_clock if session is not None else None
            self.controller.observe_lens(lens_id, session)
        return session

    def observe_movement(self, target, sequence, *, now, input_sequence=...):
        """Record a current lens observation in the same source order as selection."""
        if input_sequence is ...:
            input_sequence = sequence
        if valid_switch_sequence(input_sequence):
            self._lock_clock(input_sequence)
        moved = self.controller.observe_movement(target, sequence, now=now)
        if moved:
            self.locks.notice.cancel()
        return moved

    def sleep(self, *, inputs_drained=False):
        """Only an independently drained input queue permits reusing IDs."""
        self.mode_indication("sleep")
        if inputs_drained is True:
            self._key_clock = 0

    def mode_indication(self, reason, *, input_sequence=None):
        """Accept dial, bank, Myset, movie, playback or sleep before publication."""
        self.draft = None
        if valid_switch_sequence(input_sequence):
            self._key_clock = max(self._key_clock, input_sequence)
        self.disable()
        self.controller.mode_indication(reason)
        self.manual = None
        self._manual_sequence = self._key_clock
        if reason == "sleep":
            # A release may never arrive. No owner survives the transition.
            self._held.clear()
            self._key_sequences.clear()
            self.locks.sleep()
            self.observe_lens(None)

    def manual_switch(self, session, sequence, engaged, *, controller_sequence=None):
        """Use a separate controller stamp when the input also orders lens events."""
        if session is None or session != self.session:
            return
        if valid_switch_sequence(sequence):
            if not accepts_switch(sequence, clear=engaged is False, latest=self._manual_sequence,
                                  clear_at_selection=self._clear_at_selection):
                return
            self._manual_sequence = max(self._manual_sequence or 0, sequence)
            self._key_clock = max(self._key_clock, sequence)
        else:
            # Uncertainty revokes clearance without claiming the next source ID.
            engaged = None
        if engaged is not False:
            self.draft = None
        self.manual = (engaged if type(engaged) is bool and not self.controller.mode_pending
                       and not self.controller.focus_pending else None)
        if self.manual is False:
            self.controller.manual_clearance(session, sequence=controller_sequence)
        if self.manual is not False:
            self.controller.manual_takeover()
        if self.manual is not False and self.active:
            self.disable()
            self.notice = "unavailable"

    def set_photo(self, enabled):
        self.draft = None
        if enabled is not True:
            self.photo = False
            self.mode_indication("movie")
        elif not self.photo or self.controller.mode_pending:
            self.photo = True
            self.external_mode(self.mode)

    def external_mode(self, mode):
        """A new bank or an independently confirmed takeover owns the mode."""
        self.draft = None
        self.disable()
        self.mode = mode
        if self.photo:
            self.controller.photo_mode()
            self.manual = None
            self._manual_sequence = self._key_clock

    def key_event(self, event, *, now, deadline, sequence, calibration=None, tolerance=None,
                  binding=None, generation=None, ui_ms=..., focus_neutral=None, delta=None):
        """Record ownership in last_consumed and return a modeled request, if any."""
        self.last_consumed = False
        if type(event) is not int:
            return None
        if event in LENS_NOTICES:
            self.draft = None
            self.observe_lens(None, input_sequence=sequence)
            return None
        if event in (0xE7, 0xE8):
            # Neither translated edge certifies the current switch level.
            if valid_switch_sequence(sequence):
                self._lock_clock(sequence)
            self.manual_switch(self.session, sequence, None)
            return None
        # A movie transition has priority. Only an explicit shortcut context
        # can distinguish the same logical source acting as an assignment.
        if event in MODE_NOTICES and (event != 0x50 or binding is None):
            self.mode_indication(MODE_NOTICES[event], input_sequence=sequence)
            return None
        owned = self._route_control(
            event, buttons=self._held, last=self._key_sequences, clock=self._key_clock,
            sequence=sequence, delta=delta, binding=binding, generation=generation,
            now=now, ui_ms=ui_ms, focus_neutral=focus_neutral)
        self.last_consumed = owned is not False
        if owned is not None:
            return None
        if event == OK:
            draft, self.draft = self.draft, None
            changed = draft.distance != self.distance
            self.assigned, self.distance = draft.assigned, draft.distance
            if not draft.enabled:
                self.disable()
                return None
            if self.active and not changed:
                return None
        elif event == FN1_PRESS and (self.active or self.notice == "unavailable"):
            self.disable()
            return None
        elif event == FN2_PRESS:
            self.distance = cycle(self.distance, 1)
            self.notice = None
            if not self.active:
                return None

        # A failed selection invalidates the previous request, including ready.
        self.disable()
        if self.session is None or self.manual is not False or self.mode is None:
            self.notice = "unavailable"
            return None
        try:
            request = self.controller.begin(
                self.distance, calibration, tolerance=tolerance, now=now,
                deadline=deadline, sequence=sequence,
            )
        except ValueError:
            self.notice = "unavailable"
            return None
        self._clear_at_selection = self._manual_sequence
        self.locks.start()
        self._previous, self.mode = self.mode, "MF"
        return request

    def display(self, now, *, ui_ms=None, warning=False, focus_neutral=True):
        notice = self._display_notice(ui_ms, warning, focus_neutral)
        status = self.notice or self.controller.state(now)
        if status == "unavailable" and self.active:
            self.disable()
            self.notice = status
        if status not in ("pending", "ready"):
            self.locks.notice.cancel()
        return display_snap(self.distance, status, notice=notice)
