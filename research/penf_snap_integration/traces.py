"""Reproducible differential scenarios for the isolated controller."""

from hashlib import sha256
from itertools import permutations, product
from random import Random

from protocol import Event, INFINITY, MODE_INDICATIONS, Op, State, UINT_MAX
from reference import Reference
from snap_focus_calibration import PRESETS_MM


class Trace:
    def __init__(self, *, native=False):
        self.oracle = Reference()
        self.native = native
        self.state = State()
        self.history = []
        self.now = 0

    def send(self, op, *, now=None, seq=..., **changes):
        """Omitting seq generates an ordered fixture. Explicit None is missing data."""
        model = self.oracle
        if seq is ...:
            if model.last_seq == UINT_MAX:
                raise ValueError("Synthetic sequence exhausted")
            seq = model.last_seq + 1
        if now is None:
            now = self.now + 1
        args = dict(session=model.session, attempt=model.attempt, query=model.activation)
        args.update(changes)
        event = Event(op, seq, now, **args)
        expected = model.update(event)
        self.now = now
        if self.native:
            from native_controller import run_event
            self.state = run_event(self.state, event)
            s = self.state
            actual = (s.name, s.session, s.clear, s.attempt, s.query, s.field, s.retries,
                      s.last_seq, s.success, s.stop, s.target, s.tolerance, s.callback,
                      s.switch_seq, s.clear_at_selection, s.mode_pending, s.focus_pending,
                      s.deadline, s.now, s.copy_ok, s.pulse, s.queued, s.finished, s.available,
                      s.sd, s.levels, s.monitored)
            predicted = (expected, model.session, model.clear, model.attempt,
                         model.activation, model.field, model.retries, model.last_seq, model.succeeded,
                         model.stop.observed_sequence if model.stop else 0,
                         model.target.position if model.target else 0,
                         model.target.tolerance if model.target else 0, model.callback or 0,
                         model.switch_seq, model.clear_at_selection or 0, model.engine.mode_pending,
                         model.focus_pending, model.target.deadline if model.target else 0,
                         model.now, *model.query_words, model.available, model.sd, model.engine.levels,
                         model.engine.monitored)
            if actual != predicted:
                raise AssertionError((actual, predicted, event, self.history[-8:]))
        self.history.append((event, expected))
        return expected

    def drained_off(self):
        self.send(Op.SAFETY, levels=0, now=self.now)

    def begin(self, mm=2000, target=100, tolerance=1, **changes):
        mm = INFINITY if mm is None else mm
        args = dict(mm=mm, calibration_session=self.oracle.session, calibration_mm=mm,
                    target=target, tolerance=tolerance, deadline=100)
        args.update(changes)
        return self.send(Op.START, **args)

    def ack(self, **changes):
        args = dict(copied=2, echo=self.oracle.field)
        args.update(changes)
        return self.send(Op.ACK, **args)

    def copied(self, pulse=100, **changes):
        args = dict(copied=4, upper_count=4, pulse=pulse, reply_pulse=pulse)
        args.update(changes)
        return self.send(Op.COPY, **args)

    def finish(self, expected):
        if self.oracle.status != expected:
            raise AssertionError((self.oracle.status, expected, self.history[-6:]))
        return self.record()

    def record(self):
        digest = sha256()
        for e, status in self.history:
            digest.update(e.pack_for_controller())
            digest.update(status.encode())
        return dict(events=len(self.history), final=self.oracle.status, trace=digest.hexdigest())


def mounted(native=False):
    tr = Trace(native=native)
    tr.send(Op.ATTACH, value=127)
    tr.drained_off()
    tr.send(Op.SWITCH)
    return tr


def ready_path(tr, pulse, **copy):
    tr.ack()
    tr.send(Op.STOP, value=1)
    tr.send(Op.QUERY)
    tr.copied(pulse, **copy)
    tr.send(Op.ENQUEUE)
    tr.send(Op.CALLBACK)


def preset_checks(native):
    for mm in PRESETS_MM:
        for target, tolerance, pulse in ((0, 0, 0), (0, 0, 1), (65535, 0, 65533),
                                         (0, 2, 3), (0xFFFF, 1, 0xFFFE),
                                         (100, 2, 98), (100, 2, 103),
                                         (65535, 65535, 0), (0, 65535, 65535)):
            tr = mounted(native)
            tr.begin(mm, target, tolerance)
            ready_path(tr, pulse)
            result = "ready" if abs(pulse - target) <= max(1, tolerance) else "out_of_tolerance"
            yield tr.finish(result)


def availability_checks(native):
    # A caller supplying a matching session and pulse cannot override the mask.
    for i, mm in enumerate(PRESETS_MM):
        for mask in (0, 1 << i, 127 ^ (1 << i), 255):
            tr = Trace(native=native)
            tr.send(Op.ATTACH, value=mask)
            tr.drained_off()
            tr.send(Op.SWITCH)
            tr.begin(mm)
            ready_path(tr, 100)
            yield tr.finish("ready" if mask == 1 << i else "unavailable")


def order_checks(native):
    # The only eligible stop lies strictly between success and activation.
    for order in permutations((Op.ACK, Op.STOP, Op.QUERY, Op.COPY, Op.CALLBACK)):
        tr = mounted(native)
        tr.begin()
        for op in order:
            if op == Op.ACK:
                tr.ack()
            elif op == Op.COPY:
                tr.copied()
            else:
                tr.send(op, value=int(op == Op.STOP))
        valid = (order.index(Op.ACK) < order.index(Op.STOP) < order.index(Op.QUERY)
                 < order.index(Op.COPY) < order.index(Op.CALLBACK))
        yield tr.finish("ready" if valid else "pending")


def tolerance_checks(native):
    # Replace a confirmed request. Even an unencodable tolerance must retire it.
    for value in (65536, UINT_MAX, -1, 1 << 32, False, 1.0, None):
        tr = mounted(native)
        tr.begin()
        ready_path(tr, 100)
        if tr.begin(tolerance=value) != "unavailable":
            raise AssertionError(("Invalid tolerance", value))
        ready_path(tr, 100)
        yield tr.finish("unavailable")


def invalid_checks(native):
    # Exact A3 multiples outside the menu must retire even a confirmed target.
    for mm in (295, 305, 495, 505, 1500, 2500, 3500):
        tr = mounted(native)
        tr.begin()
        ready_path(tr, 100)
        if tr.oracle.status != "ready" or tr.begin(mm) != "unavailable":
            raise AssertionError(("Invalid replacement", mm))
        ready_path(tr, 100)
        yield tr.finish("unavailable")
    for bad in (dict(mm=0), dict(mm=1001), dict(mm=1005), dict(calibration_session=0),
                dict(calibration_mm=5000), dict(target=65536), dict(tolerance=65536),
                dict(deadline=3), dict(deadline=2)):
        tr = mounted(native)
        tr.begin(**bad)
        ready_path(tr, 100)
        yield tr.finish("unavailable")
    for mm in PRESETS_MM:
        for bad in (dict(copied=0), dict(copied=1), dict(copied=3), dict(echo=0),
                    dict(echo=65536), dict(value=1)):
            tr = mounted(native)
            tr.begin(mm)
            tr.ack(**bad)
            ready_path(tr, 100)
            yield tr.finish("transfer_error")
    for args in (dict(copied=0), dict(copied=1), dict(copied=2), dict(copied=3),
                 dict(copied=5), dict(upper_count=3), dict(upper_count=5),
                 dict(reply_pulse=99), dict(reply_pulse=65536), dict(query=1),
                 dict(attempt=1), dict(session=7)):
        tr = mounted(native)
        tr.begin()
        ready_path(tr, 100, **args)
        yield tr.finish("pending")
    for op, value, expected in ((Op.SWITCH, 1, "unavailable"), (Op.SWITCH, 2, "unavailable"),
                                (Op.LOST, 0, "unavailable"), (Op.ATTACH, 0, "unavailable"),
                                (Op.DISABLE, 0, "off"), (Op.MOVEMENT, 0, "pending"),
                                (Op.SLOT, 101, "pending"), (Op.SLOT, 100, "ready")):
        tr = mounted(native)
        tr.begin()
        ready_path(tr, 100)
        tr.send(op, value=value, pulse=value)
        tr.send(Op.CALLBACK, session=1, attempt=4, query=7)
        yield tr.finish(expected)


def retry_checks(native):
    for retries, old_stop, queued, expiry in product(range(4), (True, False),
                                                      ((), (1,), (1, 0), (0, 1)), (True, False)):
        tr = mounted(native)
        tr.begin()
        tr.send(Op.STOP, value=1)
        for _ in range(retries):
            previous = tr.oracle.attempt
            tr.send(Op.RETRY)
            tr.send(Op.ACK, attempt=previous, value=1)
        tr.ack()
        if not old_stop:
            tr.send(Op.STOP, value=1)
        tr.send(Op.QUERY)
        tr.copied()
        for status in queued:
            tr.send(Op.ENQUEUE, value=status)
        if expiry:
            tr.send(Op.EXPIRE)
        tr.send(Op.CALLBACK)
        expected = "ready"
        if expiry or queued == (1,) or old_stop:
            expected = "pending"
        if retries == 3:
            expected = "transfer_error"
        yield tr.finish(expected)


def callback_checks(native):
    """Deliver an old or tied callback before the first ordered result."""
    for enqueue, stale in ((False, 10), (False, 11), (True, 10), (True, 11), (True, 12)):
        for status in (0, 1):
            tr = mounted(native)
            tr.begin()
            tr.ack()
            tr.send(Op.STOP, value=1)
            tr.send(Op.QUERY, seq=10)
            tr.copied()
            if enqueue:
                tr.send(Op.ENQUEUE)
            tr.send(Op.CALLBACK, seq=stale, value=status)
            tr.finish("pending")
            if tr.oracle.finished or tr.oracle.last_seq != (12 if enqueue else 11):
                raise AssertionError("Stale callback changed query order or closed the query")
            tr.send(Op.CALLBACK, seq=13)
            if tr.oracle.callback != 13:
                raise AssertionError("Ordered callback failed to confirm the query")
            yield tr.finish("ready")

    # A switch in the same source stream overtakes even a callback
    # strictly newer than the live copy. Neither success nor error closes it.
    for seq, status in product((12, 13), (0, 1)):
        tr = mounted(native)
        tr.begin()
        tr.ack()
        tr.send(Op.STOP, value=1)
        tr.send(Op.QUERY, seq=10)
        tr.copied()
        tr.send(Op.SWITCH, seq=13)
        tr.send(Op.CALLBACK, seq=seq, value=status)
        if tr.oracle.finished or tr.oracle.last_seq != 13:
            raise AssertionError("A callback overtaken by a switch closed the query")
        tr.finish("pending")
        tr.send(Op.CALLBACK, seq=14)
        yield tr.finish("ready")

    for enqueue in (False, True):
        tr = mounted(native)
        tr.begin()
        tr.ack()
        tr.send(Op.STOP, value=1)
        tr.send(Op.QUERY)
        tr.copied()
        if enqueue:
            tr.send(Op.ENQUEUE)
        last = tr.oracle.last_seq
        tr.send(Op.CALLBACK, seq=None, query=0)
        if tr.oracle.finished or tr.oracle.last_seq != last:
            raise AssertionError("An unsequenced foreign callback changed the live query")
        tr.send(Op.CALLBACK, seq=None)
        if not tr.oracle.finished or tr.oracle.last_seq != last:
            raise AssertionError("An unsequenced callback must close only its query")
        tr.send(Op.CALLBACK)
        yield tr.finish("pending")

    # Once an ordered callback fails, neither a new enqueue nor another
    # callback can repair that same query.
    for failure in ("early", "full", "error"):
        tr = mounted(native)
        tr.begin()
        tr.ack()
        tr.send(Op.STOP, value=1)
        tr.send(Op.QUERY, seq=10)
        if failure == "early":
            tr.send(Op.ENQUEUE)
        tr.copied()
        if failure != "early":
            tr.send(Op.ENQUEUE, value=int(failure == "full"))
        tr.send(Op.CALLBACK, value=int(failure == "error"))
        tr.finish("pending")
        if not tr.oracle.finished:
            raise AssertionError("Contradictory callback left the query open")
        tr.send(Op.ENQUEUE)
        tr.send(Op.CALLBACK)
        yield tr.finish("pending")


def replacement_checks(native):
    for old in (Op.ACK, Op.COPY, Op.CALLBACK, Op.EXPIRE, Op.SLOT, Op.ENQUEUE):
        tr = mounted(native)
        tr.begin()
        ready_path(tr, 100)
        old_id = tr.oracle.activation
        tr.send(Op.QUERY)
        tr.send(old, value=1, query=old_id, pulse=102)
        tr.copied()
        tr.send(Op.CALLBACK)
        tr.finish("ready")
        tr.begin(500)
        tr.send(old, attempt=4, query=old_id, value=1, pulse=102)
        yield tr.finish("pending")
    for late in (Op.ACK, Op.STOP, Op.QUERY, Op.CALLBACK, Op.SLOT, Op.RETRY, Op.TICK):
        tr = mounted(native)
        tr.begin()
        tr.send(late, now=100)
        tr.send(Op.TICK, now=99)
        yield tr.finish("timeout")
    for failure in ("clock", "duplicate", "late_write", "early_queue", "bad_status", "movement"):
        tr = mounted(native)
        tr.begin()
        tr.ack()
        tr.send(Op.STOP, value=1)
        tr.send(Op.QUERY)
        if failure == "early_queue":
            tr.send(Op.ENQUEUE)
        tr.copied()
        if failure == "duplicate":
            tr.copied()
        tr.send(Op.CALLBACK, value=int(failure == "bad_status"))
        if failure == "clock":
            tr.send(Op.TICK, now=4)
            tr.send(Op.TICK)
            yield tr.finish("unavailable")
            continue
        if failure == "late_write":
            tr.send(Op.SLOT, pulse=100, seq=12)
            tr.send(Op.SLOT, pulse=101, seq=10)
        if failure == "movement":
            tr.send(Op.MOVEMENT)
        tr.finish("pending")
        tr.send(Op.STOP, value=1)
        tr.send(Op.QUERY)
        tr.copied()
        tr.send(Op.CALLBACK)
        yield tr.finish("ready")


def boundary_checks(native):
    # e.seq identifies the observed write, e.now is the adapter clock at review.
    for seq, pulse, now, result in ((10, 100, 11, "ready"), (10, 101, 11, "pending"),
                                    (11, 100, 100, "timeout"), (11, 101, 99, "pending"),
                                    (10, 100, 9, "unavailable"), (10, 65536, 11, "pending"),
                                    (8, UINT_MAX, 11, "ready"), (9, UINT_MAX, 11, "ready"),
                                    (12, 100, 100, "timeout"), (13, UINT_MAX, 15, "pending")):
        tr = mounted(native)
        tr.begin()
        ready_path(tr, 100)
        tr.send(Op.TICK, seq=13)
        tr.send(Op.SLOT, seq=seq + 1, pulse=pulse, now=now)
        tr.finish(result)
        tr.send(Op.TICK)
        yield tr.finish(result if now != 99 else "timeout")
    for source in (dict(seq=5), dict(seq=9, session=17), dict(session=32), dict(attempt=2)):
        for now, expected in ((7, "unavailable"), (99, "ready"), (100, "timeout")):
            tr = mounted(native)
            tr.begin()
            ready_path(tr, 100)
            tr.send(Op.CALLBACK, now=now, value=1, **source)
            yield tr.finish(expected)
    for session in (0x7FFFFFFE, 0x80000000, UINT_MAX - 10):
        tr = Trace(native=native)
        tr.send(Op.ATTACH, value=127, seq=session, now=UINT_MAX - 9)
        tr.drained_off()
        tr.send(Op.SWITCH)
        tr.begin(None, 65535, 65535, deadline=UINT_MAX)
        ready_path(tr, 0)
        tr.finish("ready")
        tr.send(Op.TICK)
        yield tr.finish("timeout")
    for op, result in ((Op.DISABLE, "ready"), (Op.SWITCH, "unavailable"),
                       (Op.LOST, "unavailable"), (Op.ATTACH, "unavailable"), (Op.START, "ready"),
                       (Op.MOVEMENT, "pending"), (Op.QUERY, "ready")):
        tr = mounted(native)
        tr.begin()
        ready_path(tr, 100)
        tr.send(op, value=1, seq=7)
        yield tr.finish(result)
    for prior in (False, True):
        for pulse in (98, 99, 100, 101, 102):
            tr = mounted(native)
            tr.begin()
            ready_path(tr, pulse)
            tr.send(Op.MOVEMENT)
            tr.send(Op.CALLBACK, query=7)
            if prior:
                tr.send(Op.STOP, value=1)
            tr.send(Op.QUERY)
            tr.copied()
            tr.send(Op.CALLBACK)
            yield tr.finish("ready" if prior else "pending")


def interruption_checks(native):
    """Deliver negative evidence after a newer tick, without rewinding the sequence."""
    for op, value, expected in ((Op.MOVEMENT, 0, "pending"), (Op.LOST, 0, "unavailable"),
                                (Op.SWITCH, 1, "unavailable"), (Op.SWITCH, 2, "unavailable")):
        for overrides in ({}, dict(seq=9), dict(session=7), dict(seq=11)):
            tr = mounted(native)
            tr.begin()
            ready_path(tr, 100)
            tr.send(Op.TICK, seq=11, now=11)
            args = dict(seq=10, now=12, value=value)
            args.update(overrides)
            tr.send(op, **args)
            result = "ready" if "session" in overrides else expected
            tr.finish(result)
            tr.send(Op.CALLBACK, session=1, attempt=4, query=7)
            yield tr.finish(result)

    for changes, expected in ((dict(attempt=2), "ready"), (dict(now=8), "unavailable"),
                              (dict(now=100), "timeout")):
        tr = mounted(native)
        tr.begin()
        ready_path(tr, 100)
        tr.send(Op.TICK, seq=11)
        tr.send(Op.MOVEMENT, seq=10, **changes)
        yield tr.finish(expected)

    tr = mounted(native)
    tr.begin()
    ready_path(tr, 100)
    tr.send(Op.TICK, seq=12)
    tr.send(Op.MOVEMENT, seq=10)
    tr.send(Op.STOP, value=1, seq=11)
    tr.send(Op.QUERY)
    tr.copied()
    tr.send(Op.CALLBACK)
    tr.finish("pending")
    tr.send(Op.STOP, value=1)
    tr.send(Op.QUERY)
    tr.copied()
    tr.send(Op.CALLBACK)
    yield tr.finish("ready")

    for op in (Op.LOST, Op.SWITCH):
        tr = mounted(native)
        tr.begin()
        ready_path(tr, 100)
        tr.send(Op.TICK, seq=12)
        tr.send(op, value=1, seq=10)
        tr.send(Op.SWITCH, value=0, seq=11)
        tr.begin()
        yield tr.finish("unavailable")


def clearance_checks(native):
    """Keep lens and switch identity across idle periods, attempts and retries."""
    for op, value in ((Op.LOST, 0), (Op.SWITCH, 1), (Op.SWITCH, 2)):
        tr = mounted(native)
        tr.send(Op.TICK, seq=4)
        tr.send(op, value=value, seq=3)
        tr.finish("off")
        tr.begin(seq=5)
        ready_path(tr, 100)
        yield tr.finish("unavailable")

        tr = mounted(native)
        tr.begin(seq=5)
        tr.send(Op.RETRY, seq=7)
        ready_path(tr, 100)
        tr.send(Op.SWITCH, seq=15)
        tr.send(op, value=value, seq=6)
        tr.finish("unavailable")
        tr.send(Op.SWITCH, seq=15)
        tr.begin()
        yield tr.finish("unavailable")

    for first in (1, 0x7FFFFFFC, UINT_MAX - 20):
        tr = Trace(native=native)
        tr.send(Op.ATTACH, value=127, seq=first)
        tr.drained_off()
        tr.send(Op.SWITCH, seq=first + 3)
        tr.send(Op.DISABLE, seq=first + 5)
        tr.send(Op.SWITCH, seq=first + 2, value=1)
        tr.begin()
        tr.finish("pending")
        tr.send(Op.LOST, seq=first)
        tr.finish("unavailable")
        tr.send(Op.ATTACH, value=127)
        tr.drained_off()
        tr.send(Op.SWITCH)
        tr.send(Op.LOST, session=first, seq=first + 4)
        tr.begin()
        ready_path(tr, 100)
        yield tr.finish("ready")


def remount_checks(native):
    """Same lens, no observed MF edge. A late attach cannot mint an old session."""
    for interruption in ("lost", "remount", "delayed", "tie", "unordered_loss", "unordered_mount"):
        tr = mounted(native)
        tr.begin()
        ready_path(tr, 100)
        tr.finish("ready")
        previous = tr.oracle.session
        if interruption == "lost":
            tr.send(Op.LOST)
        elif interruption.startswith("unordered"):
            tr.send(Op.LOST if interruption == "unordered_loss" else Op.ATTACH, seq=None)
        elif interruption != "remount":
            tr.send(Op.ATTACH, value=127, seq=7 if interruption == "delayed" else tr.oracle.last_seq)
        if interruption != "remount":
            tr.finish("unavailable")
            if tr.oracle.session or tr.oracle.clear:
                raise AssertionError("Uncertain mount retained identity or clearance")
        tr.send(Op.ATTACH, value=127)
        mount = tr.oracle.session
        tr.drained_off()
        tr.send(Op.SWITCH, session=previous)
        tr.send(Op.SWITCH, seq=mount)
        tr.send(Op.CALLBACK, session=previous, attempt=4, query=7)
        tr.begin()
        tr.finish("unavailable")
        tr.send(Op.SWITCH)
        tr.begin()
        tr.finish("pending")
        ready_path(tr, 100)
        yield tr.finish("ready")


def mode_checks(native):
    """A body-wide warning revokes even if late or carrying an old mount ID."""
    for op, ready, seq in product(MODE_INDICATIONS, (False, True), (12, 7, None)):
        tr = mounted(native)
        tr.begin()
        if ready:
            ready_path(tr, 100)
            tr.finish("ready")
        tr.send(Op.TICK, seq=10)
        tr.send(op, seq=seq, session=0)
        tr.finish("off")
        if tr.oracle.clear or tr.oracle.attempt or tr.oracle.last_seq != (12 if seq == 12 else 10):
            raise AssertionError(("Mode indication retained ownership or moved sequence", op))
        if bool(tr.oracle.session) != (op != Op.SLEEP):
            raise AssertionError(("Unexpected mount after mode indication", op))
        tr.send(Op.CALLBACK, session=1, attempt=4, query=7)
        tr.finish("off")
        tr.send(Op.PHOTO, seq=10)  # A stale return cannot settle the transition.
        tr.send(Op.DISABLE)
        if op == Op.SLEEP:
            tr.send(Op.ATTACH, value=127)
        tr.send(Op.SWITCH)
        tr.begin()
        tr.finish("unavailable")
        tr.send(Op.PHOTO)
        tr.drained_off()
        tr.begin()
        tr.finish("unavailable")
        tr.send(Op.SWITCH)
        tr.begin()
        tr.finish("pending")
        ready_path(tr, 100)
        yield tr.finish("ready")


def afl_checks(native):
    """Negative evidence before and after each step, including an overtaken retry."""
    for gap, source in product(range(9), ("missing", "late", "tied", "ordered", "old_mount", "reverse")):
        tr = mounted(native)
        tr.begin()
        steps = (Op.RETRY, Op.ACK, Op.STOP, Op.QUERY, Op.COPY, Op.ENQUEUE, Op.CALLBACK, Op.TICK)
        for i in range(len(steps) + 1):
            if i == gap:
                seq = dict(missing=None, late=2, tied=tr.oracle.last_seq,
                           ordered=tr.oracle.last_seq + 1, old_mount=1, reverse=0)[source]
                tr.send(Op.AFL_ON, seq=seq, session=999 if source == "old_mount" else 1,
                        attempt=4, now=1 if source == "reverse" else tr.now)
            if i < len(steps):
                tr.send(steps[i], attempt=4 if i == 0 else 5, query=8, echo=400,
                        value=int(steps[i] == Op.STOP), pulse=100, reply_pulse=100,
                        copied=2 if steps[i] == Op.ACK else 4, upper_count=4)
            expected = "unavailable" if i >= gap else "ready" if i >= 6 else "pending"
            if tr.oracle.status != expected:
                raise AssertionError((gap, source, i, tr.history))
        tr.send(Op.AFL_ON, seq=None)
        tr.send(Op.RETRY, attempt=5)
        tr.send(Op.CALLBACK, attempt=5, query=8)
        yield tr.finish("unavailable")

    for interruption in (Op.DISABLE, Op.ATTACH, Op.SLEEP, Op.LOST):
        tr = mounted(native)
        tr.send(Op.AFL_ON, seq=None)
        tr.finish("off")
        tr.send(interruption, value=127 if interruption == Op.ATTACH else 0)
        if interruption in (Op.SLEEP, Op.LOST):
            tr.send(Op.PHOTO)
            tr.send(Op.ATTACH, value=127)
        tr.drained_off()
        tr.send(Op.FOCUS_CLEAR, seq=2)
        tr.send(Op.FOCUS_CLEAR, session=999)
        tr.send(Op.SWITCH)
        tr.begin()
        tr.finish("unavailable")
        tr.send(Op.FOCUS_CLEAR)
        tr.begin()
        tr.finish("unavailable")
        tr.send(Op.SWITCH)
        tr.begin()
        ready_path(tr, 100)
        yield tr.finish("ready")


def mixed_checks(native):
    random = Random(3101)
    for _ in range(32):
        tr = mounted(native)
        tr.begin()
        for _ in range(32):
            op = random.choice((Op.ACK, Op.STOP, Op.QUERY, Op.COPY, Op.ENQUEUE, Op.CALLBACK,
                                Op.SLOT, Op.RETRY, Op.EXPIRE, Op.MOVEMENT, Op.START, Op.TICK))
            if op == Op.START:
                tr.begin(random.choice(PRESETS_MM))
            elif op == Op.ACK:
                tr.ack(value=random.randrange(2))
            elif op == Op.COPY:
                tr.copied(random.randint(98, 102))
            else:
                tr.send(op, value=random.randrange(2), pulse=random.randint(98, 102))
        yield tr.record()


def safety_checks(native):
    for level, active in product((1, 2, 6, 7, 8), (False, True)):
        tr = mounted(native)
        if active:
            tr.begin()
            ready_path(tr, 100)
        tr.send(Op.SAFETY, levels=level)
        if not active:
            tr.begin(value=1)
        tr.finish("focus_bracketing" if level == 6 else "touch_shutter")
        # A competing setting remains. The final clear cannot restore Ready.
        other = 2 if level == 6 else 9
        tr.send(Op.SAFETY, levels=other, value=1)
        tr.finish("touch_shutter" if other == 2 else "focus_bracketing")
        tr.send(Op.SAFETY, levels=3)
        tr.finish("off")
        assert not tr.oracle.clear
        tr.send(Op.SWITCH)
        tr.begin(value=1)
        yield tr.finish("pending")

    for problem in ("pre-mount", "missing", "foreign", "mode", "late"):
        tr = Trace(native=native)
        if problem == "pre-mount":
            tr.send(Op.SAFETY, levels=0)
        tr.send(Op.ATTACH, value=127)
        if problem != "pre-mount":
            tr.drained_off()
            tr.send(Op.SWITCH)
            if problem == "mode":
                tr.send(Op.MODE_DIAL)
                tr.send(Op.SAFETY, levels=0)
                tr.send(Op.PHOTO)
            elif problem == "foreign":
                tr.send(Op.SAFETY, levels=0, session=999)
            elif problem == "late":
                tr.send(Op.SAFETY, levels=0, seq=None)
            else:
                tr.send(Op.SAFETY)
        tr.finish("off")
        assert not tr.oracle.clear and not tr.oracle.focus_pending
        tr.drained_off()
        assert not tr.oracle.clear
        tr.send(Op.SWITCH)
        tr.begin(value=1)
        yield tr.finish("pending")

    for message in (2, 57, 58, 59):
        tr = mounted(native)
        tr.send(Op.SAFETY, value=message)
        tr.send(Op.SAFETY)
        tr.drained_off()
        tr.send(Op.SWITCH)
        tr.begin(value=1)
        tr.finish("unavailable")
        tr.send(Op.FOCUS_CLEAR)
        tr.send(Op.SWITCH)
        tr.begin(value=1)
        yield tr.finish("pending")

    tr = Trace(native=native)
    tr.send(Op.ATTACH, value=127)
    tr.send(Op.SWITCH)
    tr.begin(value=1)
    tr.finish("unavailable")
    tr.drained_off()
    tr.begin(value=1)
    tr.finish("unavailable")
    tr.send(Op.SWITCH)
    tr.begin(value=1)
    ready_path(tr, 100)
    yield tr.finish("ready")

    for message in (0, 2, 57, 58, 59, 69):
        tr = mounted(native)
        tr.send(Op.SAFETY, levels=0 if message else 12, value=message)
        tr.finish("off")
        tr.drained_off()
        tr.send(Op.FOCUS_CLEAR)
        tr.send(Op.SWITCH)
        tr.begin(value=1)
        yield tr.finish("pending")

    for levels in range(13):
        for active in (False, True):
            tr = Trace(native=native)
            tr.send(Op.ATTACH, value=127, sd=1)
            tr.drained_off()
            tr.send(Op.SWITCH)
            if active:
                tr.begin()
                ready_path(tr, 100)
            tr.send(Op.SAFETY, levels=levels)
            if not active:
                tr.send(Op.SWITCH)
                tr.begin(value=1)
            if levels in (1, 2, 4, 5, 7, 8, 10, 11):
                expected = "touch_shutter"
            elif levels in (6, 9):
                expected = "focus_bracketing"
            elif levels == 12 or (active and levels):
                expected = "unavailable"
            else:
                expected = "ready" if active else "pending"
            yield tr.finish(expected)
    for sd in (0, 1):
        for levels in (0, 1, 6):
            tr = Trace(native=native)
            tr.send(Op.ATTACH, value=8, sd=sd)
            tr.send(Op.SAFETY, levels=levels)
            tr.send(Op.SWITCH)
            tr.begin(3000, value=2, calibration_session=0)
            yield tr.finish("unavailable")
    for message, sequence in product((1, 2, 57, 58, 59, 69), (None, 3, 10, 11)):
        tr = mounted(native)
        tr.begin()
        ready_path(tr, 100)
        tr.send(Op.TICK)
        tr.send(Op.SAFETY, levels=0, value=message, seq=sequence)
        tr.send(Op.CALLBACK)
        yield tr.finish("unavailable")


def scenarios(native=False):
    return {f.__name__: list(f(native)) for f in (preset_checks, availability_checks, order_checks, invalid_checks,
                                                 retry_checks, callback_checks, replacement_checks,
                                                 boundary_checks, interruption_checks, clearance_checks,
                                                 tolerance_checks, remount_checks, mode_checks,
                                                 afl_checks, mixed_checks, safety_checks)}
