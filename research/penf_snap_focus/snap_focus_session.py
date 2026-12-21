"""Opt-in interaction model for PEN-F 3101. No input, display or lens I/O."""

from snap_focus_calibration import PRESETS_MM
from snap_focus_controller import SnapFocusController, accepts_switch, valid_switch_sequence
from snap_focus_locks import LockInputs, Locks, SOURCES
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
        self._held = set()
        self._key_sequences = {}
        self._key_clock = 0
        self._previous = None
        self._manual_sequence = None
        self._clear_at_selection = None
        self.session = None
        self.manual = None
        self.mode = mode
        self.assigned = assigned is True
        self.photo = True
        self.distance = restore_distance(preference)
        self.notice = None

    @property
    def active(self):
        return self._previous is not None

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
        if self.active and (self.mode != "MF" or not self.photo or self.controller.mode_pending):
            self.focus_takeover()
        return (status, self.session, self._key_clock, key in self._held,
                self.photo and not self.controller.mode_pending)

    def _lock_clock(self, sequence):
        self._key_clock = max(self._key_clock, sequence)

    def focus_takeover(self, *, input_sequence=None):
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
            interrupted = self.active
            self.disable()
            if interrupted:
                self.notice = "unavailable"
            self.session = session
            self.manual = None
            self._manual_sequence = self._key_clock if session is not None else None
            self.controller.observe_lens(lens_id, session)
        return session

    def observe_movement(self, target, sequence, *, now):
        """Record a current lens observation in the same source order as selection."""
        if type(sequence) is int:
            self._key_clock = max(self._key_clock, sequence)
        moved = self.controller.observe_movement(target, sequence, now=now)
        if moved:
            self.locks.notice.cancel()
        return moved

    def sleep(self):
        self.mode_indication("sleep")

    def mode_indication(self, reason, *, input_sequence=None):
        """Accept dial, bank, Myset, movie, playback or sleep before publication."""
        if valid_switch_sequence(input_sequence):
            self._key_clock = max(self._key_clock, input_sequence)
        self.disable()
        self.controller.mode_indication(reason)
        self.manual = None
        self._manual_sequence = self._key_clock
        if reason == "sleep":
            # A release may never arrive. Retain sequence numbers across wake.
            self._held.clear()
            self.locks.sleep()
            self.observe_lens(None)

    def manual_switch(self, session, sequence, engaged):
        """Accept only an independently qualified level for this session."""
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
        self.manual = (engaged if type(engaged) is bool and not self.controller.mode_pending
                       and not self.controller.focus_pending else None)
        if self.manual is False:
            self.controller.manual_clearance(session)
        if self.manual is not False and self.active:
            self.disable()
            self.notice = "unavailable"

    def set_photo(self, enabled):
        if enabled is not True:
            self.photo = False
            self.mode_indication("movie")
        elif not self.photo or self.controller.mode_pending:
            self.photo = True
            self.external_mode(self.mode)

    def external_mode(self, mode):
        """A new bank or an independently confirmed takeover owns the mode."""
        self.disable()
        self.mode = mode
        if self.photo:
            self.controller.photo_mode()
            self.manual = None
            self._manual_sequence = self._key_clock

    def key_event(self, event, *, now, deadline, sequence, calibration=None, tolerance=None,
                  binding=None, generation=None, ui_ms=0, focus_neutral=None):
        """Consume assigned press edges and return a modeled request, if any."""
        if type(event) is int and event in LENS_NOTICES:
            self.observe_lens(None, input_sequence=sequence)
            return None
        if type(event) is int and event in (0x2C, 0x30) and focus_neutral is not True:
            if self.photo and not self.controller.mode_pending:
                self.focus_takeover(input_sequence=sequence)
            return None
        if type(event) is int and event == 0x48:
            self.locks.notice.cancel()
        # A movie transition has priority. Only an explicit shortcut context
        # can distinguish the same logical source acting as an assignment.
        if type(event) is int and event in MODE_NOTICES and (event != 0x50 or binding is None):
            self.mode_indication(MODE_NOTICES[event], input_sequence=sequence)
            return None
        if type(event) is int and (event & ~1) in SOURCES:
            key = event & ~1
            if key in self.locks.held or (key not in self._held and
                                         (binding is not None or key in self.locks.bindings)):
                self.lock_edge(key, binding if binding is not None else self.locks.bindings.get(key),
                               edge="up" if key != event else "down", sequence=sequence,
                               generation=generation, now=now, ui_ms=ui_ms)
                return None
            if event != key:
                self._unbound_release(key, sequence)
        if (type(event) is not int or event not in (FN1_PRESS, FN1_RELEASE, FN2_PRESS, FN2_RELEASE)
                or type(sequence) is not int):
            return None
        # Releases only affect their own held key. A press must also follow
        # any lens observation known to share the input sequence.
        if event in (FN1_RELEASE, FN2_RELEASE):
            press = event - 1
            if press not in self._key_sequences or sequence > self._key_sequences[press]:
                self._key_sequences[press] = sequence
                self._key_clock = max(self._key_clock, sequence)
                self._held.discard(press)
            return None
        if sequence <= self._key_clock:
            return None
        self._key_clock = self._key_sequences[event] = sequence
        if event in self._held:
            return None
        self._held.add(event)
        if not self.assigned or not self.photo or self.controller.mode_pending:
            return None
        if event == FN1_PRESS and (self.active or self.notice == "unavailable"):
            self.disable()
            return None
        if event == FN2_PRESS:
            self.distance = PRESETS_MM[(PRESETS_MM.index(self.distance) + 1) % len(PRESETS_MM)]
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
