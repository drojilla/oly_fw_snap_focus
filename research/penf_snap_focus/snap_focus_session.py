"""Opt-in interaction model for PEN-F 3101. No input, display or lens I/O."""

from snap_focus_calibration import PRESETS_MM
from snap_focus_controller import SnapFocusController
from snap_focus_model import LensSessions
from snap_focus_ui import display_snap, restore_distance


# Logical UI events. Binding the two custom keys to Snap is a proposal.
FN1_PRESS, FN1_RELEASE = 0x5C, 0x5D
FN2_PRESS, FN2_RELEASE = 0x60, 0x61


class SnapFocusSession:
    """Coordinate a modeled mode change and an externally observed lens session."""

    def __init__(self, mode, *, preference=None, assigned=False):
        self.controller = SnapFocusController()
        self._sessions = LensSessions()
        self._held = set()
        self._key_sequences = {}
        self._previous = None
        self._manual_sequence = None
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
        self.controller.disable()
        if self.active:
            self.mode = self._previous
        self._previous = None
        self.notice = None

    def observe_lens(self, lens_id):
        """Pass None on loss, even between two sightings of the same identity."""
        session = self._sessions.observe(lens_id)
        if session != self.session:
            interrupted = self.active
            self.disable()
            if interrupted:
                self.notice = "unavailable"
            self.session = session
            self.manual = None
            self._manual_sequence = None
            self.controller.observe_lens(lens_id, session)
        return session

    def sleep(self):
        self.disable()
        # A release may never arrive. Retain sequence numbers across wake.
        self._held.clear()
        self.observe_lens(None)

    def manual_switch(self, session, sequence, engaged):
        """Accept only an independently qualified level for this session."""
        if session is None or session != self.session:
            return
        if type(sequence) is not int:
            self.manual = None
        else:
            if self._manual_sequence is not None and sequence <= self._manual_sequence:
                # A subsequent clear level cannot hide an intervening takeover.
                if engaged is False or not self.controller.interruption_applies(sequence):
                    return
            else:
                self._manual_sequence = sequence
            self.manual = engaged if type(engaged) is bool else None
        if self.manual is not False and self.active:
            self.disable()
            self.notice = "unavailable"

    def set_photo(self, enabled):
        self.photo = enabled is True
        if not self.photo:
            self.disable()

    def external_mode(self, mode):
        """A new bank or an independently confirmed takeover owns the mode."""
        self.disable()
        self.mode = mode

    def key_event(self, event, *, now, deadline, sequence, calibration=None, tolerance=None):
        """Consume assigned press edges and return a modeled request, if any."""
        if (type(event) is not int or event not in (FN1_PRESS, FN1_RELEASE, FN2_PRESS, FN2_RELEASE)
                or type(sequence) is not int):
            return None
        # A release only affects its own held key. A press can change the
        # active request, so it must follow the latest event on either key.
        if event in (FN1_RELEASE, FN2_RELEASE):
            press = event - 1
            if press not in self._key_sequences or sequence > self._key_sequences[press]:
                self._key_sequences[press] = sequence
                self._held.discard(press)
            return None
        if self._key_sequences and sequence <= max(self._key_sequences.values()):
            return None
        self._key_sequences[event] = sequence
        if event in self._held:
            return None
        self._held.add(event)
        if not self.assigned or not self.photo:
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
        if (self.session is None or self.manual is not False or self.mode is None
                or sequence <= self._manual_sequence):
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
        self._previous, self.mode = self.mode, "MF"
        return request

    def display(self, now):
        status = self.notice or self.controller.state(now)
        if status == "unavailable" and self.active:
            self.disable()
            self.notice = status
        return display_snap(self.distance, status)
