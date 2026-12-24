"""Offline orchestration for a calibrated PEN-F Snap Focus session."""

from dataclasses import dataclass, field, replace

from snap_focus_calibration import PRESETS_MM, valid_preset
from snap_focus_model import (PositionCopy, PositionQuery, Selection, check_d1_queue, prepare_a3, readiness,
                              valid_pulse, valid_time)


# Ordered lab observations only. No setting setters or stock addresses.
UNKNOWN_LEVELS = 12
SETTING_NOTICES = ("touch_shutter", "focus_bracketing")
REFUSALS = ("unavailable", "unsupported", *SETTING_NOTICES)


@dataclass(frozen=True)
class SafetySnapshot:
    """A synchronous read on a known mount with independent exclusion evidence."""

    session: object
    current: tuple  # 427, 605, 864
    live: tuple
    count: int  # 1195
    covered: bool
    drained: bool  # Includes pending bracket lens requests, not inferred from count.
    excluded: bool  # Other brackets, AF, frame, touch, release and EVF pad.

    def levels(self, session):
        if (session is None or type(self.session) is not type(session) or self.session != session
                or self.covered is not True or self.drained is not True or self.excluded is not True
                or type(self.count) is not int or self.count != 0
                or any(type(row) is not tuple or len(row) != 3 or
                       any(type(n) is not int or not 0 <= n <= limit
                           for n, limit in zip(row, (2, 1, 1)))
                       for row in (self.current, self.live)) or self.current != self.live):
            return UNKNOWN_LEVELS
        touch, master, bracket = self.current
        return touch + 3 * master + 6 * bracket


def refusal(levels):
    if type(levels) is not int or not 0 <= levels < UNKNOWN_LEVELS:
        return "unavailable"
    if levels % 3 != 0:
        return "touch_shutter"
    if levels >= 6:
        return "focus_bracketing"
    return None


def valid_switch_sequence(sequence):
    """Only nonzero unsigned 32-bit source IDs can order a level observation."""
    return type(sequence) is int and 0 < sequence <= 0xFFFFFFFF


def clock_failure(now, last_event, deadline):
    """Project a live request at now without consuming a clock sample."""
    if not valid_time(now) or now < last_event:
        return "unavailable"
    if now >= deadline:
        return "timeout"
    return None


def accepts_switch(sequence, *, clear, latest, clear_at_selection):
    """A later clear cannot erase a takeover that may have spanned selection."""
    if latest is None or sequence > latest:
        return True
    boundary = latest if clear_at_selection is None else clear_at_selection
    return not clear and sequence >= boundary


@dataclass
class _Order:
    last: int

    def advance(self, sequence):
        if type(sequence) is not int or sequence <= self.last:
            return False
        self.last = sequence
        return True


@dataclass
class _CopySlot:
    acquired: int | None = None
    pulse: int | None = None


@dataclass(frozen=True, eq=False)
class _LiveQuery(PositionQuery):
    """Only controller-bound observations consume the single live copy slot."""

    order: _Order = field(repr=False)
    slot: _CopySlot = field(default_factory=_CopySlot, repr=False)

    def response_copied(self, acquired_sequence, copied_count, position, *, upper_count=None, reply=None):
        if not self.order.advance(acquired_sequence):
            return None
        sample = super().response_copied(acquired_sequence, copied_count, position,
                                         upper_count=upper_count, reply=reply)
        if self.slot.acquired is not None or sample is None:
            self.slot.pulse = None
            self.slot.acquired = acquired_sequence
            return None
        self.slot.acquired = acquired_sequence
        self.slot.pulse = sample.position
        return sample


class SnapFocusController:
    def __init__(self):
        self.available = 0
        self.source = None
        self.levels = UNKNOWN_LEVELS
        self.monitored = False
        self._lens_id = None
        self._lens_session = None
        self._needs_clearance = True
        self.mode_pending = False
        self.focus_pending = False
        self._target = None
        self._request_id = 0
        self.disable()

    def observe_lens(self, lens_id, lens_session, *, available=0, source="BIN"):
        """Apply the adapter's verified lens identity and session."""
        # An absent or malformed mount snapshot cannot enable any row.
        if (lens_id is None or lens_session is None
                or source not in ("BIN", "SD") or type(available) is not int or not 0 <= available < 128):
            available = 0
        source = source if available else None
        changed = (lens_id, lens_session, available, source) != (
            self._lens_id, self._lens_session, self.available, self.source)
        if lens_session is None or (changed and self._lens_session is not None):
            self._needs_clearance = True
        if changed:
            self.disable(unavailable=self._target is not None)
            self.available, self.source = available, source
            self.levels = UNKNOWN_LEVELS
            self._lens_id = lens_id
            self._lens_session = lens_session

    def manual_clearance(self, lens_session, *, sequence=None):
        """Only the adapter may attest to a fresh, independently ordered clear level."""
        if (not self.mode_pending and not self.focus_pending and self.levels != UNKNOWN_LEVELS
                and lens_session is not None
                and lens_session == self._lens_session):
            self.observe_sequence(sequence)
            self._needs_clearance = False

    def manual_takeover(self):
        """Disabling a selection cannot certify release of the manual switch."""
        self._needs_clearance = True
        if self._target is not None:
            self.disable(unavailable=True)

    def focus_takeover(self):
        """A possible AFL request is body-wide, independent of any callback IDs."""
        self.focus_pending = self._needs_clearance = True
        self.disable(unavailable=self._target is not None or self._inactive in REFUSALS)

    def focus_reconciled(self):
        """Independent stock cleanup still needs a subsequent switch observation."""
        if self.levels != UNKNOWN_LEVELS:
            self.focus_pending = False

    def safety(self, levels, message=0):
        """Apply one ordered observation. 1 denotes configuration change,
        2 escaped work. 69 retires the read until a coherent recheck.
        """
        self.monitored = True
        prior = self.levels
        active = self._target is not None
        work = type(message) is not int or message not in (0, 1, 69)
        if work or refusal(levels) == "unavailable" or self.mode_pending or self._lens_session is None:
            self.levels = UNKNOWN_LEVELS
            if work or active:
                self.focus_takeover()
            else:
                # Missing evidence alone neither creates nor clears a focus job.
                self._needs_clearance = True
                self.disable(unavailable=self._inactive in REFUSALS)
            return
        self.levels = UNKNOWN_LEVELS if message == 69 else levels
        if message or prior != self.levels:
            self._needs_clearance = True
            if active or (message == 69 and self._inactive in REFUSALS):
                self.disable(unavailable=True)
                self._inactive = refusal(self.levels) or "unavailable"
            elif self._inactive in SETTING_NOTICES:
                # Only a setting notice follows the live levels. Clearance
                # remains revoked even when the last warning disappears.
                self._inactive = self.refusal(check_support=True) or "off"

    def mode_indication(self, reason):
        """Withdraw immediately, before stock publishes any destination mode."""
        self.disable()
        self.mode_pending = self._needs_clearance = True
        self.levels = UNKNOWN_LEVELS
        if reason == "sleep":
            self.observe_lens(None, None)

    def photo_mode(self):
        """A settled photo mode still needs a newly verified clear level."""
        self.disable()
        self.mode_pending = False
        self._needs_clearance = True

    def disable(self, *, unavailable=False):
        if self._target is not None:
            self._target.selection.live = False
        self._inactive = "unavailable" if unavailable else "off"
        self._target = None
        self._transfer = None
        self._stop_sequence = None
        self._last_movement = None
        self._order = None
        self._retries = 0
        self._reset_query(None)
        self._last_time = None
        self._clock_failure = None

    def _reset_query(self, query):
        self._query = query
        self._query_finished = False
        self._callback_sequence = None
        self._enqueues = []
        self._feedback = None

    @property
    def confirmation_sequence(self):
        """Return the callback that established the current stopped position, if recorded."""
        if self._feedback is not None and self._feedback.stopped:
            return self._callback_sequence
        return None

    def interruption_applies(self, sequence):
        """Only a strictly later qualified stop can supersede movement."""
        if self._target is None or type(sequence) is not int:
            return False
        boundary = self._stop_sequence
        if boundary is None:
            boundary = self._target.submitted_sequence
        return sequence >= boundary

    def refusal(self, *, check_support):
        """Check live causes only. Preset and switch checks belong to a request."""
        if self.focus_pending or self.mode_pending or self._lens_session is None:
            return "unavailable"
        if check_support and not self.available and self.levels != UNKNOWN_LEVELS:
            return "unsupported"
        return refusal(self.levels)

    def begin(self, distance_mm, calibration, *, tolerance, now, deadline, sequence, fn1=False):
        """Invalidate the prior selection and prepare a new A3 command."""
        reason = self.refusal(check_support=fn1)
        if reason:
            self.disable(unavailable=True)
            self._inactive = reason
            raise ValueError(reason)
        blocked = (not valid_preset(distance_mm)
                   or not self.available & (1 << PRESETS_MM.index(distance_mm)))
        self.disable(unavailable=blocked or self._needs_clearance or not valid_pulse(tolerance))
        if blocked:
            raise ValueError("Preset unavailable on this mount")
        if self._needs_clearance:
            raise ValueError("Fresh manual clearance required for this lens session")
        self._request_id += 1
        encoded, self._target = prepare_a3(
            self._lens_id, self._lens_session, self._request_id, distance_mm,
            calibration, tolerance=tolerance, now=now, deadline=deadline,
            submitted_sequence=sequence,
        )
        self._order = _Order(sequence)
        self._last_time = now
        return encoded, self._target

    def _time_failure(self, now):
        if self._clock_failure is not None:
            return self._clock_failure
        if refusal(self.levels) or self.focus_pending or self.mode_pending:
            return "unavailable"
        return clock_failure(now, self._last_time, self._target.deadline)

    def observe_time(self, now):
        """Commit a delivery tick, including when its source ID is stale."""
        if self._target is None:
            return None
        failure = self._time_failure(now)
        if self._clock_failure is None and valid_time(now):
            self._clock_failure = failure
            if now >= self._last_time:
                self._last_time = now
        return failure

    def observe_sequence(self, sequence):
        """Record a reviewed event in the same source domain as submission."""
        return self._order is not None and self._order.advance(sequence)

    def _ordered(self, sequence, now):
        return (self._target is not None and not self.observe_time(now)
                and self.observe_sequence(sequence))

    def observe_a3_retry(self, target, sequence, *, now):
        """Bind an observed stock resubmission without issuing a command or extending time."""
        if (not self._ordered(sequence, now) or target is not self._target
                or self._transfer is not None):
            return None
        if self._retries == 2:
            self._transfer = target.transfer_completed(1, sequence)
            return None
        self._retries += 1
        # A stock retry may reuse all descriptor addresses. Give the adapter
        # a new immutable target so an old stop or callback cannot qualify it.
        self._request_id += 1
        target.selection.live = False
        self._target = replace(target, selection=Selection(), request_id=self._request_id,
                               submitted_sequence=sequence)
        return self._target

    def complete_a3(self, target, status, sequence, *, now):
        """Latch the first timely terminal completion for the exact active attempt."""
        if (self._ordered(sequence, now) and target is self._target
                and self._transfer is None):
            self._transfer = target.transfer_completed(status, sequence)

    def observe_stop(self, target, sequence, *, now):
        """Keep the first eligible stop slot free while the A3 result is pending."""
        if (not self._ordered(sequence, now) or target is not self._target
                or self._transfer is None or not self._transfer.succeeded):
            return None
        if self._stop_sequence is None:
            self._stop_sequence = sequence
        return target.motion_stopped(sequence)

    def observe_movement(self, target, sequence, *, now):
        """Revoke this attempt's stop and query without renewing the deadline."""
        if self._target is None:
            return False
        if target is self._target and (type(sequence) is not int or not valid_time(now)):
            # A known movement without usable timing cannot be ordered against a stop.
            self.disable(unavailable=True)
            return False
        self.observe_sequence(sequence)
        if self.observe_time(now) or target is not self._target or sequence < target.submitted_sequence:
            return False
        # Even a superseded movement rules out reusing an older immutable stop.
        if self._last_movement is None or sequence > self._last_movement:
            self._last_movement = sequence
        if not self.interruption_applies(sequence):
            return False
        self._stop_sequence = None
        self._reset_query(None)
        return True

    def activate_query(self, target, sequence, *, now):
        """Bind the D1/AD descriptor activation to the current A3."""
        if (not self._ordered(sequence, now) or target is not self._target
                or self._transfer is None or not self._transfer.succeeded):
            return None
        query = target.bind_query(self._transfer, sequence)
        self._reset_query(_LiveQuery(target, sequence, query.completed_sequence, self._order))
        return self._query

    def observe_enqueue(self, query, sequence, status, *, now):
        """Record a verified D1 producer return. Neither result completes the query."""
        if (type(status) is not int or status not in (0, 1)
                or not self._ordered(sequence, now) or query is None
                or query is not self._query or self._query_finished):
            return False
        self._enqueues.append(dict(sequence=sequence, status=status))
        return True

    def observe_timer_expiry(self, query, sequence, *, now):
        """Close a query on verified timer expiry while keeping the A3 deadline."""
        if (not self._ordered(sequence, now) or query is None
                or query is not self._query or self._query_finished):
            return False
        self._query_finished = True
        return True

    def complete_query(self, query, status, observation, *, now, stop=None, sequence=None):
        """Capture one timely terminal D1/AD callback for the current query."""
        if self._target is None or self.observe_time(now):
            return
        # A missing ID can only close the matching live query. Ordered
        # deliveries still advance the boundary even for a retired query.
        ordered_id = valid_switch_sequence(sequence)
        if ordered_id and not self.observe_sequence(sequence):
            return
        if query is None or query is not self._query or self._query_finished:
            return
        self._query_finished = True
        if (not ordered_id or not isinstance(observation, PositionCopy)
                or query.slot.pulse is None or query.slot.pulse != observation.position
                or query.slot.acquired != observation.acquired_sequence):
            return
        feedback = query.complete(status, observation, stop=stop)
        # A caller may still hold the immutable stop from before a movement.
        if (feedback is not None and feedback.stopped and self._last_movement is not None
                and feedback.stop_sequence <= self._last_movement):
            feedback = None
        if feedback is not None and self._enqueues:
            if check_d1_queue(self._enqueues, feedback.acquired_sequence, sequence):
                feedback = None
        self._callback_sequence = sequence
        # Direct callers may supply a stop object without calling observe_stop.
        if feedback is not None and feedback.stopped:
            self._stop_sequence = feedback.stop_sequence
        self._feedback = feedback

    def observe_slot_write(self, query, sequence, pulse, *, now):
        """Check a verified write to the current session's shared first slot.

        The query identifies the evidence under review. The observed writer
        may belong to a superseded query. A callback alone is insufficient.
        """
        self.observe_sequence(sequence)
        if (self._target is None or self.observe_time(now)
                or query is None or query is not self._query or self._feedback is None
                or self._callback_sequence is None or type(sequence) is not int
                or sequence <= self._callback_sequence):
            return None
        if not valid_pulse(pulse):
            self._feedback = None
            return None
        if pulse != self._feedback.position:
            self._feedback = None
            return False
        return True

    def state(self, now):
        """Read at any paint time. Only an event can latch a clock failure."""
        if self._target is None:
            return self._inactive
        failure = self._time_failure(now)
        if failure and (self._transfer is None or self._transfer.succeeded):
            return failure
        return readiness(self._target, self._lens_session, now, self._transfer, self._feedback)
