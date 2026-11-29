"""Offline readiness model. Feedback fields are requirements for an adapter."""
from dataclasses import dataclass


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

    def transfer_completed(self, status):
        """Bind a callback result to the immutable target captured at submission."""
        return Transfer(self.lens_session, self.request_id, status)


@dataclass(frozen=True)
class Transfer:
    lens_session: str
    request_id: int
    status: int


@dataclass(frozen=True)
class Feedback:
    lens_session: str
    request_id: int
    position: int | None
    acquired_sequence: int | None
    stopped: bool
    response_copy_confirmed: bool = False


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
