"""Adapt ordered lab events to the existing SF-009 Python controller.

Use its immutable request, stop and query objects as the differential oracle.
Additional constraints here belong to the integration ABI, not the lens.
"""

from lab_paths import add_inputs
from protocol import INFINITY, MODE_INDICATIONS, Op

add_inputs()
from snap_focus_calibration import Calibration, NOMINAL_ID, PRESETS_MM
from snap_focus_controller import (REFUSALS, SETTING_NOTICES, UNKNOWN_LEVELS,
                                   SnapFocusController, accepts_switch)

LENS = NOMINAL_ID


class Reference:
    def __init__(self):
        self.engine = SnapFocusController()
        self.available = self.sd = 0
        self.session = self.last_seq = self.switch_seq = 0
        self.clear = False
        self.focus_pending = False
        self.reset()

    def reset(self, notice=None):
        self.engine.disable(unavailable=notice == "unavailable")
        self.clear_at_selection = None
        self.now = 0
        self.attempt = self.activation = self.retries = self.field = 0
        self.target = self.query = self.copy = self.stop = None
        self.succeeded = self.copy_seen = False
        self.queued = self.finished = 0
        self.status = notice or "off"

    @property
    def callback(self):
        return self.engine.confirmation_sequence

    @property
    def query_words(self):
        return (int(self.copy is not None), self.copy.position if self.copy else 0,
                self.queued, self.finished)

    def update(self, event):
        event.pack_for_controller()
        event = event.withdrawal()
        if event.op == Op.SAFETY:
            fresh = event.seq > self.last_seq
            self.last_seq = max(event.seq, self.last_seq)
            before = self.engine.levels
            levels = event.levels if fresh and event.session == self.session else UNKNOWN_LEVELS
            self.engine.safety(levels, event.value)
            self.focus_pending = self.engine.focus_pending
            if event.value or before != self.engine.levels or self.engine.levels == UNKNOWN_LEVELS:
                self.clear = False
                if self.status in SETTING_NOTICES:
                    self.reset(self.engine.refusal(check_support=True))
                elif self.target or (self.engine.levels == UNKNOWN_LEVELS and self.status in REFUSALS):
                    reason = self.engine._inactive
                    self.reset(reason if reason in REFUSALS else "unavailable")
            else:
                self.review_clock(event.now)
        elif event.op == Op.AFL_ON:
            # A possible current effect cannot be dismissed by an old mount,
            # attempt, callback watermark or an absent source sequence.
            self.last_seq = max(event.seq, self.last_seq)
            self.focus_pending, self.clear = True, False
            self.engine.focus_takeover()
            self.reset("unavailable" if self.attempt or self.status in REFUSALS else None)
        elif event.op in MODE_INDICATIONS:
            self.last_seq = max(event.seq, self.last_seq)
            self.engine.mode_indication(event.op.name.lower())
            self.clear = False
            if event.op == Op.SLEEP:
                self.session = self.switch_seq = self.available = self.sd = 0
            self.reset()
        elif event.seq > self.last_seq:
            self.last_seq = event.seq
            self.ordered(event)
        elif (event.op == Op.ATTACH and self.session
              and (event.seq == 0 or event.seq >= self.session)):
            # A delayed remount breaks continuity but cannot supply a fresh ID.
            self.lost()
        elif self.matches_query(event) and (
                event.op == Op.SLOT or (event.op == Op.CALLBACK and event.seq == 0)):
            self.ordered(event)
        elif self.late_interruption(event):
            # Nothing delivered late may advance the global sequence or grant clearance.
            self.ordered(event)
        else:
            self.review_clock(event.now)
        return self.status

    def late_interruption(self, event):
        if not self.session or event.session != self.session:
            return False
        if event.op == Op.LOST:
            return True
        if event.op == Op.SWITCH and event.value != 0:
            if event.seq == 0:
                return True
            return accepts_switch(event.seq, clear=False, latest=self.switch_seq,
                                  clear_at_selection=self.clear_at_selection)
        return event.op == Op.MOVEMENT and self.engine.interruption_applies(event.seq)

    def matches_query(self, e):
        return (self.query is not None and
                (e.session, e.attempt, e.query) == (self.session, self.attempt, self.activation))

    def review_clock(self, now):
        if self.target is None:
            return False
        if self.status not in ("timeout", "transfer_error"):
            self.now = now
            self.engine.observe_time(now)
        self.status = self.engine.state(now)
        if self.status == "unavailable":
            self.reset("unavailable")
            return False
        return self.status not in ("transfer_error", "timeout")

    def lost(self):
        self.session = self.switch_seq = self.available = self.sd = 0
        self.clear = False
        self.engine.observe_lens(None, None)
        self.reset("unavailable" if self.target else None)

    def ordered(self, e):
        if e.op == Op.PHOTO:
            self.engine.photo_mode()
            self.clear = False
            self.reset()
            return
        if e.op == Op.DISABLE:
            self.reset()
            return
        if e.op == Op.ATTACH:
            self.session = self.switch_seq = e.seq
            self.clear = False
            self.available = e.value if e.value < 128 and e.sd <= 1 else 0
            self.sd = e.sd if self.available else 0
            # The ABI carries a mount generation and its verified set. Never
            # reconstruct or assume a physical model ID from that mask.
            self.engine.observe_lens(f"mount-{e.seq}", str(e.seq), available=self.available,
                                     source="SD" if self.sd else "BIN")
            self.reset("unavailable" if self.target else None)
            return
        if e.session != self.session:
            self.review_clock(e.now)
            return
        if e.op == Op.LOST:
            self.lost()
            return
        if e.op == Op.FOCUS_CLEAR and self.engine.levels != UNKNOWN_LEVELS:
            self.focus_pending = False
            self.engine.focus_reconciled()
        if e.op == Op.SWITCH:
            if self.session:
                self.switch_seq = max(self.switch_seq, e.seq)
            self.clear = (e.value == 0 and bool(self.session) and not self.engine.mode_pending
                          and not self.focus_pending and self.engine.levels != UNKNOWN_LEVELS)
            if self.clear:
                self.engine.manual_clearance(str(self.session))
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
            self.status = self.engine.state(e.now)

    def start(self, e):
        self.reset("unavailable")
        if e.value > 1 or self.focus_pending or self.engine.mode_pending or not self.session:
            return
        reason = self.engine.refusal(check_support=e.value == 1)
        if reason:
            self.status = reason
            return
        if not self.clear or e.calibration_session != self.session:
            return
        mm = None if e.mm == INFINITY else e.mm
        if mm not in PRESETS_MM or not self.available & (1 << PRESETS_MM.index(mm)):
            return
        calibrated = None if e.calibration_mm == INFINITY else e.calibration_mm
        try:
            self.field, self.target = self.engine.begin(
                mm, Calibration(f"mount-{self.session}", calibrated, e.target, e.tolerance),
                tolerance=e.tolerance,
                now=e.now, deadline=e.deadline, sequence=e.seq)
        except ValueError:
            return
        self.clear_at_selection = self.switch_seq
        self.attempt = e.seq
        self.now = e.now
        self.status = self.engine.state(e.now)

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
            if self.engine.observe_movement(self.target, e.seq, now=e.now):
                self.stop = self.query = self.copy = None
                self.activation = 0
                self.copy_seen = False
                self.queued = self.finished = 0
        elif e.op == Op.QUERY:
            query = self.engine.activate_query(self.target, e.seq, now=e.now)
            if query:
                self.query, self.activation = query, e.seq
                self.copy, self.copy_seen = None, False
                self.queued = self.finished = 0
        elif self.matches_query(e):
            self.response(e)

    def response(self, e):
        if self.finished and e.op != Op.SLOT:
            return
        if e.op == Op.COPY:
            if self.copy_seen or e.reply_pulse > 65535:
                self.finished = 1
                self.engine.observe_timer_expiry(self.query, e.seq, now=e.now)
            else:
                reply = e.reply_pulse.to_bytes(2, "little") + bytes(2)
                self.copy = self.query.response_copied(
                    e.seq, e.copied, e.pulse, upper_count=e.upper_count, reply=reply)
                if self.copy is None:
                    self.finished = 1
                    self.engine.observe_timer_expiry(self.query, e.seq, now=e.now)
            self.copy_seen = True
        elif e.op == Op.ENQUEUE:
            accepted = self.copy is not None and e.value == 0
            self.queued = max(self.queued, 2 if accepted else 1)
            self.engine.observe_enqueue(self.query, e.seq, int(e.value != 0), now=e.now)
        elif e.op == Op.CALLBACK:
            self.finished = 1
            self.engine.complete_query(self.query, e.value, self.copy,
                                       now=e.now, stop=self.stop, sequence=e.seq)
        elif e.op == Op.EXPIRE:
            self.finished = 1
            self.engine.observe_timer_expiry(self.query, e.seq, now=e.now)
        elif e.op == Op.SLOT:
            self.engine.observe_slot_write(self.query, e.seq, e.pulse, now=e.now)
