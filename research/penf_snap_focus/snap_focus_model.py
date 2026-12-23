"""Offline readiness model. Feedback fields are requirements for an adapter."""
from dataclasses import dataclass, field
from math import isfinite

from snap_focus_calibration import Calibration, MIN_TOLERANCE, effective_tolerance, valid_identity, valid_preset


def valid_time(value):
    return type(value) is int or (type(value) is float and isfinite(value))


def valid_pulse(value):
    return type(value) is int and 0 <= value <= 0xFFFF


def check_d1_copy(copied_count, position, *, upper_count=None, reply=None):
    """Return a pulse or the reason the evidence cannot establish a full D1/AD copy."""
    if type(copied_count) is not int or copied_count != 4:
        return None, "unconfirmed_copy"
    if upper_count is not None and (type(upper_count) is not int or upper_count != copied_count):
        return None, "upper_count_mismatch"
    if reply is not None:
        if type(reply) is not bytes or len(reply) != 4:
            return None, "invalid_reply"
        decoded = int.from_bytes(reply[:2], "little")
        if position is None:
            position = decoded
        elif position != decoded:
            return None, "pulse_mismatch"
    if not valid_pulse(position):
        return None, "incomplete_trace"
    return position, None


def eligible_enqueues(attempts, copy_seq, callback_seq):
    """Keep attempts between the recorded copy and the first terminal callback."""
    if copy_seq is None:
        return []
    return [a for a in attempts if copy_seq < a["sequence"]
            and (callback_seq is None or a["sequence"] < callback_seq)]


def check_d1_queue(attempts, copy_seq, callback_seq):
    """Cross-check optional producer evidence without inferring callback delivery."""
    if not attempts:
        return None
    if copy_seq is None:
        return "incomplete_trace"
    eligible = eligible_enqueues(attempts, copy_seq, callback_seq)
    if not eligible:
        return "unverified_order"
    if any(a["status"] == 0 for a in eligible):
        return None
    return "queue_full" if callback_seq is None else "queue_conflict"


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
    if (not valid_identity(lens_id) or not valid_identity(lens_session)
            or not isinstance(calibration, Calibration) or calibration.lens_id != lens_id
            or not valid_preset(calibration.preset_mm) or calibration.preset_mm != distance_mm
            or not valid_pulse(calibration.observed_deviation)):
        raise ValueError("A3 requires calibration for the active lens and selected preset")
    if not valid_time(now) or not valid_time(deadline) or deadline <= now:
        raise ValueError("A3 requires a finite clock and an open deadline")
    # Validate before clamping. An invalid caller limit must fail even
    # when the selected row would reduce it to a valid pulse count.
    if not valid_pulse(tolerance):
        raise ValueError("Tolerance must be an unsigned 16-bit pulse count")
    target = Target(lens_session, request_id, calibration.nominal_pulse,
                    effective_tolerance(tolerance, calibration.observed_deviation), deadline, submitted_sequence)
    return encoded, target


@dataclass
class Selection:
    """Revocation shared by all retained evidence for one immutable target."""
    live: bool = True


@dataclass(frozen=True)
class Target:
    lens_session: str
    request_id: int
    position: int
    tolerance: int
    deadline: int
    submitted_sequence: int
    selection: Selection = field(default_factory=Selection, compare=False, repr=False)

    def __post_init__(self):
        if not valid_pulse(self.position):
            raise ValueError("Target position must be an unsigned 16-bit pulse count")
        if not valid_pulse(self.tolerance):
            raise ValueError("Tolerance must be an unsigned 16-bit pulse count")
        if self.tolerance < MIN_TOLERANCE:
            # Direct transport fixtures can construct a target without prepare_a3.
            object.__setattr__(self, "tolerance", MIN_TOLERANCE)
        if type(self.submitted_sequence) is not int or not valid_time(self.deadline):
            raise ValueError("Target requires a submission sequence and a finite deadline")

    def bind_query(self, transfer, activation_sequence):
        """Capture a D1/AD activation issued after this A3 completed successfully."""
        if (transfer is None or transfer.lens_session != self.lens_session
                or transfer.request_id != self.request_id or not transfer.succeeded
                or type(transfer.completed_sequence) is not int or type(activation_sequence) is not int
                or not self.submitted_sequence < transfer.completed_sequence < activation_sequence):
            raise ValueError("Query requires a successful A3 and a later activation")
        return PositionQuery(self, activation_sequence, transfer.completed_sequence)

    def transfer_completed(self, status, completed_sequence=None):
        """Bind a callback result to the immutable target captured at submission."""
        return Transfer(self.lens_session, self.request_id, status, completed_sequence)

    def motion_stopped(self, observed_sequence):
        """Record a candidate. Only the matching ACK and later query can qualify it."""
        if type(observed_sequence) is not int or observed_sequence <= self.submitted_sequence:
            return None
        return StopObservation(self, observed_sequence)


@dataclass(frozen=True)
class Transfer:
    lens_session: str
    request_id: int
    status: int
    completed_sequence: int | None = None

    @property
    def succeeded(self):
        return type(self.status) is int and self.status == 0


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
    stop_sequence: int | None = None
    activation_sequence: int | None = None


def ordered_stop(submit, ack, stop, activation):
    """The idle position before a successful A3 cannot confirm the new movement."""
    return (type(ack) is int and type(stop) is int and type(activation) is int
            and submit < ack < stop < activation)


@dataclass(frozen=True, eq=False)
class PositionQuery:
    target: Target
    activation_sequence: int
    completed_sequence: int

    def response_copied(self, acquired_sequence, copied_count, position, *, upper_count=None, reply=None):
        """Record the observation while this transfer's descriptor is live."""
        if type(acquired_sequence) is not int or acquired_sequence <= self.activation_sequence:
            return None
        position, issue = check_d1_copy(copied_count, position, upper_count=upper_count, reply=reply)
        if issue:
            return None
        return PositionCopy(self, acquired_sequence, position)

    def complete(self, status, observation, *, stop=None):
        """Accept only the copy that belongs to this particular query."""
        if (type(status) is not int or status != 0
                or not isinstance(observation, PositionCopy) or observation.query is not self
                or not valid_pulse(observation.position)
                or type(observation.acquired_sequence) is not int
                or observation.acquired_sequence <= self.activation_sequence):
            return None
        # A later copy cannot repair a premature stop or a query begun in motion.
        stop_seq = (stop.observed_sequence if isinstance(stop, StopObservation)
                    and stop.target is self.target else None)
        stopped = ordered_stop(self.target.submitted_sequence, self.completed_sequence,
                               stop_seq, self.activation_sequence)
        return Feedback(
            self.target.lens_session, self.target.request_id, observation.position,
            observation.acquired_sequence, stopped, response_copy_confirmed=True,
            stop_sequence=stop_seq, activation_sequence=self.activation_sequence,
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
    if (target.selection.live is not True or current_lens_session != target.lens_session
            or not valid_time(now)):
        return "unavailable"
    matching_transfer = (
        transfer is not None
        and transfer.lens_session == target.lens_session
        and transfer.request_id == target.request_id
    )
    if matching_transfer and not transfer.succeeded:
        return "transfer_error"
    if now >= target.deadline:
        return "timeout"
    if (
        not matching_transfer
        or feedback is None
        or feedback.lens_session != target.lens_session
        or feedback.request_id != target.request_id
        or type(feedback.acquired_sequence) is not int
        or not ordered_stop(target.submitted_sequence, transfer.completed_sequence,
                            feedback.stop_sequence, feedback.activation_sequence)
        or feedback.acquired_sequence <= feedback.activation_sequence
        or feedback.response_copy_confirmed is not True
        or not valid_pulse(feedback.position)
        or feedback.stopped is not True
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
