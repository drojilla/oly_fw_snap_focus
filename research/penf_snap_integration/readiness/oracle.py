"""Independent contract for the synthetic 2 m readiness experiment.

Only the event vocabulary crosses the boundary. All data and comparisons
below are independent of the model, adapters and simulator.
"""

from protocol import Op


class Oracle:
    def __init__(self):
        self.last = self.mount = 0
        self.photo = True
        self.clear = False
        self.cancel()

    def cancel(self, status="off"):
        self.status = status
        self.start = self.ack = self.stop = self.query = self.copy = None
        self.terminal = False
        self.producers = []
        self.retries = 0

    def update(self, e):
        fresh = e.seq is not None and e.seq > self.last
        if fresh:
            self.last = e.seq
        if e.op in (Op.MODE_DIAL, Op.BANK, Op.MYSET, Op.MOVIE, Op.PLAYBACK, Op.SLEEP):
            self.photo = self.clear = False
            if e.op == Op.SLEEP:
                self.mount = 0
            return self.cancel()
        if fresh and e.op in (Op.PHOTO, Op.DISABLE):
            if e.op == Op.PHOTO:
                self.photo, self.clear = True, False
            return self.cancel()
        if (fresh and e.op == Op.ATTACH) or (e.op == Op.LOST and e.session == self.mount):
            self.mount = e.seq if e.op == Op.ATTACH else 0
            self.clear = False
            return self.cancel("unavailable" if self.start else "off")
        if e.op == Op.SWITCH and self.mount and self.mount == e.session:
            if e.value:
                self.clear = False
                if self.start:
                    return self.cancel("unavailable")
            elif fresh:
                self.clear = self.photo
        if fresh and e.op == Op.START and e.session == self.mount:
            self.cancel("unavailable")
            if self.clear and self.mount and self.photo and e.now < e.deadline:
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
                if (e.value, e.copied, e.echo) == (0, 2, 400):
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
            self.status = "ready" if offset <= self.start.tolerance else "out_of_tolerance"
