"""Opt-in interaction model for PEN-F 3101. No input, display or lens I/O."""

from snap_focus_calibration import mount_profile, preset_mask
from snap_focus_controller import REFUSALS, SETTING_NOTICES, UNKNOWN_LEVELS, SnapFocusController
from snap_focus_locks import OK, DistancePicker, LockInputs
from snap_focus_model import LensSessions
from snap_focus_ui import restore_distance


# Logical UI events. Binding the two custom keys to Snap is a proposal.
FN1_PRESS, FN1_RELEASE = 0x5C, 0x5D
FN2_PRESS, FN2_RELEASE = 0x60, 0x61
LENS_NOTICES = (0x16, 0x17, 0x18)  # Down, setup and trouble all break continuity.
MODE_NOTICES = {0xAC: "mode_dial", 0x4C: "playback"}


class SnapFocusSession(LockInputs):
    """Coordinate a modeled mode change and an externally observed lens session."""

    def __init__(self, mode, *, preference=None, assigned=False):
        self.controller = SnapFocusController()
        super().__init__()
        self._sessions = LensSessions()
        self.last_consumed = False
        self._previous = None
        self._manual_sequence = None
        self.session = None
        self.manual = None
        self.mode = mode
        self.assigned = assigned is True
        self.photo = True
        self.distance = restore_distance(None)
        if preference is not None:
            self._restore = restore_distance(preference)
        self.notice = None

    @property
    def _held(self):
        return self.held

    @property
    def _key_clock(self):
        return self.key_clock

    @property
    def notice(self):
        return "unavailable" if self.locks.fault else self._notice

    @notice.setter
    def notice(self, value):
        self._notice = value

    @property
    def active(self):
        return self._previous is not None

    @property
    def photo_available(self):
        return self.photo and not self.controller.mode_pending

    def disable(self):
        self.close_editors()
        self.locks.notice.cancel()
        self.controller.disable()
        if self.active and self.mode == "MF":
            self.mode = self._previous
        self._previous = None
        self.notice = None

    def observe_time(self, now):
        """Apply an event tick and reconcile the mode before the next paint."""
        self.controller.observe_time(now)
        status = self.notice or self.controller.state(now)
        if status == "unavailable" and self.active:
            self.disable()
            self.notice = status
        if status not in ("pending", "ready"):
            self.locks.notice.cancel()
        return status

    def _lock_context(self, now):
        if now is None:
            now = self.controller._last_time
        elif self.active and (type(now) is not int or not 0 <= now <= 0xFFFFFFFF):
            self.focus_takeover()
        status = self.observe_time(now)
        if self.active and (self.mode != "MF" or not self.photo_available):
            self.focus_takeover()
        return status, self.session

    def _withdraw_input(self):
        self.manual = None
        self.disable()
        self.controller.manual_takeover()
        if self.locks.conflicting:
            self.focus_takeover()

    def focus_takeover(self, *, input_sequence=...):
        self._observation(input_sequence)
        interrupted = self.active or self.notice in REFUSALS
        self.disable()
        self.controller.focus_takeover()
        self.manual = None
        if interrupted:
            self.notice = "unavailable"

    @property
    def _mount_session(self):
        return self.session

    def _safety(self, levels, message, ordered):
        c = self.controller
        before = c.levels
        c.safety(levels, message)
        if message or c.levels != before or c.levels == UNKNOWN_LEVELS:
            self.manual = None
            self._manual_sequence = self.key_clock
            self.close_editors()
            self.locks.notice.cancel()
            if self.notice in SETTING_NOTICES:
                self.notice = c.refusal(check_support=True)
            elif self.active or (c.levels == UNKNOWN_LEVELS and self.notice in REFUSALS):
                reason = c._inactive
                self.disable()
                self.notice = reason if reason in REFUSALS else "unavailable"

    def reconcile_focus(self):
        if not self.locks.conflicting and self.controller.levels != UNKNOWN_LEVELS:
            self.controller.focus_reconciled()
            self._manual_sequence = self._key_clock

    def observe_lens(self, lens_id, profiles=..., *, input_sequence=..., remount=False):
        """Distinguish polling a stable ID from a known remount of the same lens."""
        if not self._observation(input_sequence):
            lens_id = None
        source, rows = mount_profile(lens_id, () if profiles is ... else profiles)
        # A plain poll preserves the mounted snapshot. Replacing the table
        # for the same identity requires another clearance and request.
        if remount or (profiles is not ... and lens_id == self.lens and
                       (rows != self.profiles or (source if rows else None) != self.source)):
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
            self._mount(lens_id, source, rows)
            self.controller.observe_lens(lens_id, session, available=preset_mask(rows), source=source)
        return session

    def observe_movement(self, target, sequence, *, now, input_sequence=...):
        """Only an independent input stamp can order a movement against keys."""
        if not self._observation(input_sequence):
            return False
        moved = self.controller.observe_movement(target, sequence, now=now)
        self.observe_time(now)
        if moved:
            self.locks.notice.cancel()
        return moved

    def sleep(self, *, inputs_drained=False):
        """Only an independently drained input queue permits reusing IDs."""
        self.mode_indication("sleep")
        if inputs_drained is True:
            self.locks.clock = 0

    def _movie_indication(self):
        self.mode_indication("movie")

    def mode_indication(self, reason, *, input_sequence=...):
        """Accept dial, bank, Myset, movie, playback or sleep before publication."""
        self._observation(input_sequence)
        self.disable()
        self.controller.mode_indication(reason)
        self.manual = None
        self._manual_sequence = self._key_clock
        if reason == "sleep":
            # A release may never arrive. No owner survives the transition.
            self._sleep_inputs()
            self.observe_lens(None)

    def manual_switch(self, session, sequence, engaged, *, controller_sequence=None):
        """Use a separate controller stamp when the input also orders lens events."""
        if not self._atomic(sequence):
            return
        if session is None or session != self.session:
            return
        self._manual_sequence = sequence

        if engaged is not False:
            self.close_editors()
        self.manual = (engaged if type(engaged) is bool and not self.controller.mode_pending
                       and not self.controller.focus_pending and self.controller.levels != UNKNOWN_LEVELS else None)
        if self.manual is False:
            self.controller.manual_clearance(session, sequence=controller_sequence)
            if self.locks.fault and self.photo_available:
                self.locks.fault = False
                self.notice = None
        if self.manual is not False:
            self.controller.manual_takeover()
        if self.manual is not False and self.active:
            self.disable()
            self.notice = "unavailable"

    def set_photo(self, enabled):
        self.close_editors()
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

    def key_event(self, event, *, now, deadline, sequence=None, calibration=..., tolerance=...,
                  binding=None, generation=None, edge=None, ui_ms=..., focus_neutral=None, delta=None,
                  controller_sequence=...):
        """Record ownership in last_consumed and return a modeled request, if any."""
        self.last_consumed = False
        if type(event) is not int:
            return None
        # Play has distinct button edges. Only a phase-free notice is modeled.
        stamp = self._level_stamp(sequence, generation, edge if event == 0x4C else None)
        if event in LENS_NOTICES:
            self.close_editors()
            self.observe_lens(None, input_sequence=stamp)
            return None
        if event in (0xE7, 0xE8):
            # Neither translated edge certifies the current switch level.
            self.manual_switch(self.session, stamp, None)
            return None
        if event in MODE_NOTICES:
            self.mode_indication(MODE_NOTICES[event], input_sequence=stamp)
            return None
        owned = self._route_control(
            event, edge=edge,
            sequence=sequence, delta=delta, binding=binding, generation=generation,
            now=now, ui_ms=ui_ms, focus_neutral=focus_neutral)
        self.last_consumed = owned is not False
        if isinstance(owned, DistancePicker):
            if owned.distance not in self.profiles:
                self.disable()
                self.notice = "unavailable"
                return None
            if owned.distance == self.distance:
                return None
            self._accept_distance(owned.distance)
            if not self.active:
                return None
        elif owned is not None:
            return None
        elif event == OK:
            draft, self.draft = self.draft, None
            changed = draft.distance != self.distance
            eligible = draft.distance in self.profiles
            if eligible or not changed:
                self.assigned = draft.assigned
            if not eligible and (changed or draft.enabled):
                self.disable()
                self.notice = "unavailable"
                return None
            if changed:
                self._accept_distance(draft.distance)
            if not draft.enabled:
                self.disable()
                return None
            if self.active and not changed:
                return None
        elif event == FN1_PRESS and (self.active or self.notice in REFUSALS):
            self.disable()
            return None

        request = self._start(fn1=event == FN1_PRESS, now=now, deadline=deadline,
                              sequence=sequence if controller_sequence is ... else controller_sequence,
                              calibration=calibration, tolerance=tolerance)
        # Only a successfully replaced live request keeps the strip open.
        if request and isinstance(owned, DistancePicker) and owned.kind == "strip":
            self.picker = owned
        return request

    def _start(self, *, fn1, now, deadline, sequence, calibration, tolerance):
        """Apply a selection after input routing and editor validation."""
        self.disable()
        if self.session is None or self.mode is None or self.manual is not False:
            self.notice = self.controller.refusal(check_support=fn1) or "unavailable"
            return None
        if self.distance not in self.profiles and not fn1:
            self.notice = "unavailable"
            return None
        profile = self.profiles.get(self.distance)
        if profile and calibration is not ... and calibration != profile:
            self.notice = "unavailable"
            return None
        # Pass the raw limits through begin. prepare_a3 validates both
        # before applying the row ceiling and the one-pulse floor.
        if tolerance is ... and profile:
            tolerance = profile.observed_deviation
        try:
            request = self.controller.begin(
                self.distance, profile, tolerance=tolerance, now=now, fn1=fn1,
                deadline=deadline, sequence=sequence,
            )
        except ValueError:
            reason = self.controller.state(now)
            self.notice = reason if reason in REFUSALS else "unavailable"
            return None
        self.locks.start()
        self._previous, self.mode = self.mode, "MF"
        return request

    def display(self, now, *, ui_ms=..., warning=False, focus_neutral=True):
        status = self.notice or self.controller.state(now)
        return self._display(status, ui_ms, warning, focus_neutral)
