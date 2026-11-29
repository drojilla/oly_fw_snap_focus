"""Offline orchestration for a calibrated PEN-F Snap Focus session."""

from snap_focus_model import prepare_a3, readiness


class SnapFocusController:
    def __init__(self):
        self._lens_id = None
        self._lens_session = None
        self._request_id = 0
        self.disable()

    def observe_lens(self, lens_id, lens_session):
        """Apply the adapter's verified lens identity and session."""
        if (lens_id, lens_session) != (self._lens_id, self._lens_session):
            self.disable()
            self._lens_id = lens_id
            self._lens_session = lens_session

    def disable(self):
        self._target = None
        self._transfer = None
        self._query = None
        self._query_finished = False
        self._feedback = None

    def begin(self, distance_mm, calibration, *, tolerance, now, deadline, sequence):
        """Invalidate the prior selection and prepare a new A3 command."""
        self.disable()
        self._request_id += 1
        encoded, self._target = prepare_a3(
            self._lens_id, self._lens_session, self._request_id, distance_mm,
            calibration, tolerance=tolerance, now=now, deadline=deadline,
            submitted_sequence=sequence,
        )
        return encoded, self._target

    def complete_a3(self, target, status, sequence):
        """Latch the first completion for the exact active request."""
        if (target is not None and target is self._target and self._transfer is None
                and sequence > target.submitted_sequence):
            self._transfer = target.transfer_completed(status, sequence)

    def activate_query(self, target, sequence, *, now):
        """Bind the D1/AD descriptor activation to the current A3."""
        if (target is None or target is not self._target or now >= target.deadline
                or self._transfer is None or self._transfer.status != 0
                or sequence <= self._transfer.completed_sequence):
            return None
        if self._query is not None and sequence <= self._query.activation_sequence:
            return None
        self._query = target.bind_query(self._transfer, sequence)
        self._query_finished = False
        self._feedback = None
        return self._query

    def complete_query(self, query, status, observation, *, stop=None):
        """Capture one terminal D1/AD callback for the current query."""
        if query is None or query is not self._query or self._query_finished:
            return
        self._query_finished = True
        self._feedback = query.complete(status, observation, stop=stop)

    def state(self, now):
        return readiness(self._target, self._lens_session, now, self._transfer, self._feedback)
