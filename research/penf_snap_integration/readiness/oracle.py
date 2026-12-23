"""Independent contract for the synthetic per-lens readiness experiment.

Only the event vocabulary crosses the boundary. All data and comparisons
below are independent of the model, adapters and simulator.
"""

from protocol import Op


FIELDS = {300: 60, 500: 100, 1000: 200, 2000: 400, 3000: 600, 5000: 1000, 0xffffffff: 65535}


def navigation(mm, mask, action):
    """Predict the host distance before presenting any START to the transport."""
    order = (*tuple(FIELDS)[:-1], None)
    eligible = [value for i, value in enumerate(order) if mask & (1 << i)]
    if not eligible:
        return mm
    index = order.index(mm)
    if action == "left":
        return next((d for d in reversed(eligible) if order.index(d) < index), mm)
    return next((d for d in eligible if order.index(d) > index),
                eligible[0] if action == "cycle" else mm)


class Oracle:
    def __init__(self, *, historical=False):
        self.last = self.mount = 0
        self.available = set()
        self.cold = 0 if historical else 12
        self.levels = self.cold
        self.conflict = False
        self.sd = False
        self.photo = True
        self.clear = False
        self.cancel()

    def cancel(self, status="off"):
        self.status = status
        self.start = self.ack = self.stop = self.query = self.copy = None
        self.terminal = False
        self.producers = []
        self.retries = 0

    def reason(self):
        if self.levels in (1, 2, 4, 5, 7, 8, 10, 11):
            return "touch_shutter"
        if self.levels in (6, 9):
            return "focus_bracketing"

    def update(self, e):
        fresh = e.seq is not None and e.seq > self.last
        if fresh:
            self.last = e.seq
        if e.op.name == "SAFETY":
            interrupted = self.status != "off"
            if (not fresh or not self.photo or not self.mount or e.session != self.mount
                    or e.value not in (0, 1, 69) or e.levels >= 12):
                self.levels, self.clear = 12, False
                if self.start or e.value not in (0, 1, 69):
                    self.conflict = True
                return self.cancel("unavailable" if interrupted else "off")
            if e.value == 69:
                self.clear, self.levels = False, 12
                return self.cancel("unavailable" if interrupted else "off")
            if e.value or e.levels != self.levels:
                self.levels, self.clear = e.levels, False
                if self.start:
                    return self.cancel(self.reason() or "unavailable")
                if self.status in ("touch_shutter", "focus_bracketing"):
                    if not self.available:
                        return self.cancel("unsupported")
                    return self.cancel(self.reason() or "off")
        if e.op.name == "FOCUS_CLEAR" and fresh and self.levels != 12:
            self.conflict = False
        if e.op in (Op.MODE_DIAL, Op.BANK, Op.MYSET, Op.MOVIE, Op.PLAYBACK, Op.SLEEP):
            self.levels = self.cold
            self.photo = self.clear = False
            if e.op == Op.SLEEP:
                self.mount = 0
                self.available.clear()
            return self.cancel()
        if fresh and e.op in (Op.PHOTO, Op.DISABLE):
            if e.op == Op.PHOTO:
                self.photo, self.clear = True, False
            return self.cancel()
        if (fresh and e.op == Op.ATTACH) or (e.op == Op.LOST and e.session == self.mount):
            self.levels = self.cold
            self.mount = e.seq if e.op == Op.ATTACH else 0
            self.sd = bool(self.mount and getattr(e, "sd", 0))
            self.clear = False
            self.available = {mm for i, mm in enumerate(FIELDS)
                              if self.mount and e.value <= 127 and e.value & (1 << i)}
            return self.cancel("unavailable" if self.start else "off")
        if e.op == Op.SWITCH and self.mount and self.mount == e.session:
            if e.value:
                self.clear = False
                if self.start:
                    return self.cancel("unavailable")
            elif fresh:
                self.clear = self.photo and not self.conflict and self.levels != 12
        if fresh and e.op == Op.START and e.session == self.mount:
            self.cancel("unavailable")
            if e.value not in (0, 1):
                return  # Rejected confirmation, even with a known shooting conflict.
            if self.mount and self.photo and not self.conflict and self.levels != 12:
                if not self.available and e.value == 1:
                    return self.cancel("unsupported")
                if self.reason():
                    return self.cancel(self.reason())
            if (self.clear and self.mount and self.photo and e.now < e.deadline
                    and e.mm in self.available and e.calibration_session == self.mount
                    and e.calibration_mm == e.mm):
                self.start, self.attempt, self.now = e, e.seq, e.now
                self.status = "pending"
            return

        if not self.start or self.status in ("timeout", "transfer_error"):
            return
        if e.now < self.now:
            return self.cancel("unavailable")
        self.now = e.now
        if e.now >= self.start.deadline:
            self.status = "timeout"
            return
        if (e.session, e.attempt) != (self.mount, self.attempt):
            return
        if e.op == Op.CALLBACK and e.seq in (None, 0) and self.query and e.query == self.query:
            self.terminal = True
            return
        if e.op == Op.MOVEMENT and e.seq >= (self.stop or self.attempt):
            self.stop = self.query = None
            self.status = "pending"
        if not fresh:
            return
        if not self.ack:
            if e.op == Op.RETRY:
                self.retries += 1
                if self.retries > 2:
                    self.status = "transfer_error"
                else:
                    self.attempt = e.seq
            if e.op == Op.ACK:
                if (e.value, e.copied, e.echo) == (0, 2, FIELDS[self.start.mm]):
                    self.ack = e.seq
                else:
                    self.status = "transfer_error"
            return
        if e.op == Op.STOP and e.value == 1 and not self.stop:
            self.stop = e.seq
        if e.op == Op.QUERY:
            self.query, self.copy = e.seq, None
            self.terminal, self.producers = False, []
            self.status = "pending"
        if self.terminal or not self.query or e.query != self.query:
            return
        if e.op == Op.ENQUEUE:
            self.producers.append(e)
        if e.op == Op.EXPIRE:
            self.terminal = True
        if e.op == Op.COPY:
            self.terminal = (self.copy is not None or e.copied != 4 or e.upper_count != 4
                             or not 0 <= e.pulse <= 65535 or e.reply_pulse != e.pulse)
            self.copy = e
        if e.op == Op.CALLBACK:
            self.terminal = True
            if e.value or not self.copy or not self.stop:
                return
            if not self.attempt < self.ack < self.stop < self.query < self.copy.seq < e.seq:
                return
            if self.producers and not any(
                    self.copy.seq < p.seq < e.seq and p.value == 0 for p in self.producers):
                return
            offset = abs(self.start.target - self.copy.pulse)
            self.status = "ready" if offset <= max(1, self.start.tolerance) else "out_of_tolerance"
