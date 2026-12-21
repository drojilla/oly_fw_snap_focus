"""Adapt ordered lab events to the existing SF-009 Python controller.

Use its immutable request, stop and query objects as the differential oracle.
Additional constraints here belong to the integration ABI, not the lens.
"""

from lab_paths import add_inputs
from protocol import INFINITY, Op

add_inputs()
from snap_focus_calibration import Calibration
from snap_focus_controller import SnapFocusController

LENS = "synthetic-17mm-f1.8"


class Reference:
    def __init__(self):
        self.engine = SnapFocusController()
        self.session = self.last_seq = 0
        self.clear = False
        self.reset()

    def reset(self, notice=None):
        self.engine.disable()
        self.attempt = self.activation = self.retries = self.field = 0
        self.target = self.query = self.copy = self.stop = None
        self.succeeded = self.copy_seen = False
        self.withdrawn = False
        self.callback = None
        self.status = notice or "off"

    def update(self, event):
        event.pack()
        if event.seq > self.last_seq:
            self.last_seq = event.seq
            self.ordered(event)
        elif event.op == Op.SLOT and self.matches_query(event):
            self.ordered(event)
        else:
            self.review_clock(event.now)
        return self.status

    def matches_query(self, e):
        return (self.query is not None and
                (e.session, e.attempt, e.query) == (self.session, self.attempt, self.activation))

    def slot(self, e):
        # Malformed evidence following the qualifying callback revokes it.
        if e.pulse > 65535 and self.callback is not None and e.seq > self.callback:
            self.withdrawn = True
        else:
            self.engine.observe_slot_write(self.query, e.seq, e.pulse, now=e.now)

    def state(self, now):
        result = self.engine.state(now)
        if self.withdrawn and result in ("ready", "out_of_tolerance"):
            return "pending"
        return result

    def review_clock(self, now):
        if self.target is None:
            return False
        self.status = self.state(now)
        if self.status == "unavailable":
            self.reset("unavailable")
            return False
        return self.status not in ("transfer_error", "timeout")

    def ordered(self, e):
        if e.op == Op.DISABLE:
            self.reset()
            return
        if e.op == Op.ATTACH:
            self.reset("unavailable" if self.target else None)
            self.session = e.seq
            self.clear = False
            self.engine.observe_lens(LENS, str(e.seq))
            return
        if e.session != self.session:
            self.review_clock(e.now)
            return
        if e.op == Op.LOST:
            self.reset("unavailable" if self.target else None)
            self.session = 0
            self.clear = False
            self.engine.observe_lens(None, None)
            return
        if e.op == Op.SWITCH:
            self.clear = e.value == 0 and bool(self.session)
            if not self.clear and self.target:
                self.reset("unavailable")
                return
        if e.op == Op.START:
            self.start(e)
            return
        if not self.review_clock(e.now):
            return
        if e.attempt == self.attempt:
            self.process(e)
        if self.target:
            self.status = self.state(e.now)

    def start(self, e):
        self.reset("unavailable")
        if (not self.clear or not self.session or e.tolerance > 65535
                or e.calibration_session != self.session):
            return
        mm = None if e.mm == INFINITY else e.mm
        calibrated = None if e.calibration_mm == INFINITY else e.calibration_mm
        try:
            self.field, self.target = self.engine.begin(
                mm, Calibration(LENS, calibrated, e.target, 0), tolerance=e.tolerance,
                now=e.now, deadline=e.deadline, sequence=e.seq)
        except ValueError:
            return
        self.attempt = e.seq
        self.status = self.state(e.now)

    def process(self, e):
        if e.op == Op.RETRY and not self.succeeded:
            if self.retries == 2:
                self.engine.complete_a3(self.target, 1, e.seq, now=e.now)
                return
            target = self.engine.observe_a3_retry(self.target, e.seq, now=e.now)
            if target:
                self.target, self.attempt = target, e.seq
                self.retries += 1
                self.stop = None
        elif e.op == Op.ACK and not self.succeeded:
            # A matching stale buffer can yield a zero transport result.
            self.succeeded = e.value == 0 and e.copied == 2 and e.echo == self.field
            self.engine.complete_a3(self.target, int(not self.succeeded), e.seq, now=e.now)
        elif e.op == Op.STOP and e.value == 1 and self.succeeded and self.stop is None:
            self.stop = self.engine.observe_stop(self.target, e.seq, now=e.now)
        elif e.op == Op.MOVEMENT:
            # Withdraw position evidence on an independently known interruption.
            # A replacement query must be activated after the next stop.
            self.withdrawn = True
            self.stop = self.query = self.callback = None
            self.activation = 0
        elif e.op == Op.QUERY:
            query = self.engine.activate_query(self.target, e.seq, now=e.now)
            if query:
                self.query, self.activation = query, e.seq
                self.copy, self.copy_seen = None, False
                self.callback = None
                self.withdrawn = False
        elif self.matches_query(e):
            self.response(e)

    def response(self, e):
        if e.op == Op.COPY:
            if self.copy_seen or e.reply_pulse > 65535:
                self.engine.observe_timer_expiry(self.query, e.seq, now=e.now)
            else:
                reply = e.reply_pulse.to_bytes(2, "little") + bytes(2)
                self.copy = self.query.response_copied(
                    e.seq, e.copied, e.pulse, upper_count=e.upper_count, reply=reply)
                if self.copy is None:
                    self.engine.observe_timer_expiry(self.query, e.seq, now=e.now)
            self.copy_seen = True
        elif e.op == Op.ENQUEUE:
            self.engine.observe_enqueue(self.query, e.seq, int(e.value != 0), now=e.now)
        elif e.op == Op.CALLBACK:
            self.engine.complete_query(self.query, e.value, self.copy,
                                       now=e.now, stop=self.stop, sequence=e.seq)
            if self.callback is None and self.state(e.now) in ("ready", "out_of_tolerance"):
                self.callback = e.seq
        elif e.op == Op.EXPIRE:
            self.engine.observe_timer_expiry(self.query, e.seq, now=e.now)
        elif e.op == Op.SLOT:
            self.slot(e)
