"""Offline readiness model. Feedback fields are requirements for an adapter."""
from dataclasses import dataclass

from snap_focus_calibration import Calibration, PRESETS_MM


def encode_a3_distance(distance_mm):
    """Encode an exact finite millimetre value, or None for infinity."""
    if distance_mm is None:
        return 0xFFFF
    if (type(distance_mm) is not int
            or not 0 < distance_mm <= 327670
            or distance_mm % 5):
        raise ValueError("A3 distance must be a positive multiple of 5 mm up to 327670 mm")
    return distance_mm // 5


def prepare_a3(lens_id, lens_session, request_id, distance_mm, calibration, *,
               tolerance, now, deadline, submitted_sequence):
    """Prepare a modeled A3 only for a calibrated preset in the active session."""
    encoded = encode_a3_distance(distance_mm)
    if (not lens_id or not lens_session or not isinstance(calibration, Calibration)
            or calibration.lens_id != lens_id or distance_mm not in PRESETS_MM
            or calibration.preset_mm != distance_mm):
        raise ValueError("A3 requires calibration for the active lens and selected preset")
    if type(tolerance) is not int or tolerance < 0 or deadline <= now:
        raise ValueError("A3 requires a nonnegative pulse tolerance and an open deadline")
    target = Target(lens_session, request_id, calibration.nominal_pulse,
                    tolerance, deadline, submitted_sequence)
    return encoded, target


@dataclass(frozen=True)
class Target:
    lens_session: str
    request_id: int
    position: int
    tolerance: int
    deadline: int
    submitted_sequence: int

    def __post_init__(self):
        if self.tolerance < 0:
            raise ValueError("Tolerance must be nonnegative")

    def bind_query(self, transfer, activation_sequence):
        """Capture a D1/AD activation issued after this A3 completed successfully."""
        if (transfer is None or transfer.lens_session != self.lens_session
                or transfer.request_id != self.request_id or transfer.status != 0
                or transfer.completed_sequence is None
                or not self.submitted_sequence < transfer.completed_sequence < activation_sequence):
            raise ValueError("Query requires a successful A3 and a later activation")
        return PositionQuery(self, activation_sequence)

    def transfer_completed(self, status, completed_sequence=None):
        """Bind a callback result to the immutable target captured at submission."""
        return Transfer(self.lens_session, self.request_id, status, completed_sequence)

    def motion_stopped(self, observed_sequence):
        """Record an independently qualified stop for this movement."""
        if observed_sequence <= self.submitted_sequence:
            return None
        return StopObservation(self, observed_sequence)


@dataclass(frozen=True)
class Transfer:
    lens_session: str
    request_id: int
    status: int
    completed_sequence: int | None = None


@dataclass(frozen=True)
class StopObservation:
    target: Target
    observed_sequence: int


@dataclass(frozen=True)
class Feedback:
    lens_session: str
    request_id: int
    position: int | None
    acquired_sequence: int | None
    stopped: bool
    response_copy_confirmed: bool = False


@dataclass(frozen=True, eq=False)
class PositionQuery:
    target: Target
    activation_sequence: int

    def response_copied(self, acquired_sequence, copied_count, position):
        """Record the observation while this transfer's descriptor is live."""
        if copied_count != 4 or acquired_sequence < self.activation_sequence:
            return None
        return PositionCopy(self, acquired_sequence, position)

    def complete(self, status, observation, *, stop=None):
        """Accept only the copy that belongs to this particular query."""
        if status != 0 or observation is None or observation.query is not self:
            return None
        stopped = (
            stop is not None and stop.target is self.target
            and self.target.submitted_sequence < stop.observed_sequence <= observation.acquired_sequence
        )
        return Feedback(
            self.target.lens_session, self.target.request_id, observation.position,
            observation.acquired_sequence, stopped, response_copy_confirmed=True,
        )


@dataclass(frozen=True)
class PositionCopy:
    query: PositionQuery
    acquired_sequence: int
    position: int


def readiness(target, current_lens_session, now, transfer=None, feedback=None):
    """Return a state for the active request using one monotonic clock."""
    if target is None:
        return "off"
    if current_lens_session != target.lens_session:
        return "unavailable"
    matching_transfer = (
        transfer is not None
        and transfer.lens_session == target.lens_session
        and transfer.request_id == target.request_id
    )
    if matching_transfer and transfer.status != 0:
        return "transfer_error"
    if now >= target.deadline:
        return "timeout"
    if (
        not matching_transfer
        or feedback is None
        or feedback.lens_session != target.lens_session
        or feedback.request_id != target.request_id
        or feedback.acquired_sequence is None
        or feedback.acquired_sequence <= target.submitted_sequence
        or not feedback.response_copy_confirmed
        or feedback.position is None
        or not feedback.stopped
    ):
        return "pending"
    if abs(feedback.position - target.position) > target.tolerance:
        return "out_of_tolerance"
    return "ready"


class LensSessions:
    """Create a new session when a known lens becomes available after loss."""
    def __init__(self):
        self._descriptor_identity = None
        self._generation = 0

    def observe(self, descriptor_identity):
        """Accept a verified identity, or None when the lens is unavailable."""
        if descriptor_identity != self._descriptor_identity:
            self._generation += 1
            self._descriptor_identity = descriptor_identity
        if descriptor_identity is None:
            return None
        return f"lens-session-{self._generation}"

    def invalidate(self):
        """Handle a loss event even if subsequent polling sees the same lens."""
        self.observe(None)
