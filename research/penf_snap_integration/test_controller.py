"""Controller and ABI checks. No simulator or firmware is required here."""

from dataclasses import replace
from itertools import product
import unittest

from mn103 import OFFSETS, Program
from native_controller import controller, inputs_for
from protocol import EVENT_WORDS, STATE_WORDS, UINT_MAX, Event, Op, State
from traces import Trace, mounted, ready_path, scenarios


class ABI(unittest.TestCase):
    def test_exact_records(self):
        record = Event(Op.ATTACH, 0xA1B2C3D4, 5)
        self.assertEqual(len(record.pack()), EVENT_WORDS.size)
        self.assertEqual(record.pack()[4:8], bytes.fromhex("d4c3b2a1"))
        self.assertEqual(State().pack(), bytes(STATE_WORDS.size))
        self.assertEqual((EVENT_WORDS.size, STATE_WORDS.size), (72, 76))
        self.assertEqual(OFFSETS["e.echo"], (1, 68))
        self.assertEqual(OFFSETS["s.callback"], (0, 72))

    def test_reject_malformed_words(self):
        event = Event(Op.START, 1, 0)
        for kwargs in (dict(seq=0), dict(seq=-1), dict(op=5), dict(op=True), dict(now=False),
                       dict(seq=1.0), dict(now=UINT_MAX + 1), dict(pulse=-1), dict(upper_count=None)):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                replace(event, **kwargs).pack()

    def test_invalid_tolerance_does_not_weaken_raw_event_validation(self):
        for value in (-1, UINT_MAX + 1, False, 1.0, float("inf"), None):
            with self.subTest(value=value):
                event = Event(Op.START, 1, 0, tolerance=value)
                with self.assertRaises(ValueError):
                    event.pack()
                regions, _, _ = inputs_for(State(), event)
                encoded = next(r.data for r in regions if r.name == "event")
                self.assertEqual(encoded, replace(event, tolerance=65536).pack())
                with self.assertRaises(ValueError):
                    inputs_for(State(), replace(event, now=-1))
                with self.assertRaises(ValueError):
                    inputs_for(State(), replace(event, op=Op.TICK))

    def test_sequence_exhaustion_does_not_wrap(self):
        tr = Trace()
        tr.send(Op.ATTACH, seq=UINT_MAX)
        with self.assertRaises(ValueError):
            tr.send(Op.LOST)
        self.assertEqual((tr.oracle.session, tr.now, len(tr.history)), (UINT_MAX, 1, 1))

    def test_rejected_timestamp_not_latched(self):
        tr = mounted()
        with self.assertRaises(ValueError):
            tr.send(Op.TICK, now=-1)
        self.assertEqual((tr.now, tr.oracle.last_seq), (2, 2))

    def test_emitter_guards(self):
        p = Program()
        p.label("start")
        for value in (-1, UINT_MAX + 1):
            with self.assertRaises(ValueError):
                p.load(value, 0)
        with self.assertRaises(ValueError):
            p.load(0, 2)
        with self.assertRaises(ValueError):
            p.store("e.value")
        with self.assertRaises(ValueError):
            p.label("start")
        p.jump("start")
        with self.assertRaises(ValueError):
            p.finish()

    def test_fixed_program_and_permissions(self):
        for op in Op:
            regions, regs, end = inputs_for(State(), Event(op, 1, 0))
            mapped = {r.name: r for r in regions}
            self.assertEqual(set(mapped), {"caller", "controller", "stack", "event", "state"})
            self.assertEqual(mapped["controller"].data, controller())
            self.assertEqual(mapped["controller"].permissions, "rx")
            self.assertEqual(mapped["event"].permissions, "r")
            self.assertEqual(mapped["state"].permissions, "rw")
            self.assertEqual(len(mapped["stack"].data), 8)
            self.assertEqual(regs["a0"], mapped["state"].address)
            self.assertEqual(regs["a1"], mapped["event"].address)
            self.assertEqual(end, regs["pc"] + 7)


class Decisions(unittest.TestCase):
    def test_invalid_tolerance_cancels_ready_before_accepting_callbacks(self):
        for value in (65536, UINT_MAX, -1, UINT_MAX + 1, False, 1.0, float("inf"), None):
            with self.subTest(value=value):
                tr = mounted()
                tr.begin()
                ready_path(tr, 100)
                self.assertEqual(tr.oracle.status, "ready")
                self.assertEqual(tr.begin(tolerance=value), "unavailable")
                self.assertEqual(tr.oracle.attempt, 0)
                self.assertEqual(tr.oracle.engine.state(tr.now), "unavailable")
                ready_path(tr, 100)
                tr.finish("unavailable")

    def test_full_matrix(self):
        rows = scenarios()
        self.assertEqual(len(rows["order_checks"]), 120)
        self.assertEqual(sum(r["final"] == "ready" for r in rows["order_checks"]), 1)
        self.assertEqual(len(rows["preset_checks"]), 49)
        self.assertEqual(len(rows["invalid_checks"]), 71)

    def test_stale_a3_cannot_be_repaired_by_later_success(self):
        tr = mounted()
        tr.begin()
        tr.ack(copied=0)
        ready_path(tr, 100)
        tr.finish("transfer_error")
        tr.begin()
        ready_path(tr, 100)
        tr.finish("ready")

    def test_pre_ack_idle_does_not_consume_the_post_ack_stop(self):
        for later in (False, True):
            with self.subTest(later=later):
                tr = mounted()
                tr.begin()
                tr.send(Op.STOP, value=1)
                self.assertIsNone(tr.oracle.stop)
                tr.ack()
                if later:
                    tr.send(Op.STOP, value=1)
                tr.send(Op.QUERY)
                tr.copied()
                tr.send(Op.CALLBACK)
                tr.finish("ready" if later else "pending")

    def test_unqualified_stop(self):
        for value in (0, 2, UINT_MAX):
            tr = mounted()
            tr.begin()
            tr.ack()
            tr.send(Op.STOP, value=value)
            tr.send(Op.QUERY)
            tr.copied()
            tr.send(Op.CALLBACK)
            tr.finish("pending")

    def test_d1_activation_before_stop_remains_pending(self):
        tr = mounted()
        tr.begin()
        tr.ack()
        tr.send(Op.QUERY)
        tr.send(Op.STOP, value=1)
        tr.copied()
        tr.send(Op.CALLBACK)
        tr.finish("pending")
        tr.send(Op.QUERY)
        tr.copied()
        tr.send(Op.CALLBACK)
        tr.finish("ready")

    def test_stop_cannot_cross_retry(self):
        tr = mounted()
        tr.begin()
        tr.send(Op.STOP, value=1)
        tr.send(Op.RETRY)
        self.assertEqual(tr.oracle.target.deadline, 100)
        tr.ack()
        tr.send(Op.QUERY)
        tr.copied()
        tr.send(Op.CALLBACK)
        tr.finish("pending")

    def test_queued_before_copy_must_be_repeated(self):
        for after in (None, 0, 1):
            tr = mounted()
            tr.begin()
            tr.ack()
            tr.send(Op.STOP, value=1)
            tr.send(Op.QUERY)
            tr.send(Op.ENQUEUE)
            tr.copied()
            if after is not None:
                tr.send(Op.ENQUEUE, value=after)
            tr.send(Op.CALLBACK)
            tr.finish("ready" if after == 0 else "pending")

    def test_first_terminal_callback_wins(self):
        for first, later in product((0, 1), repeat=2):
            tr = mounted()
            tr.begin()
            tr.ack()
            tr.send(Op.STOP, value=1)
            tr.send(Op.QUERY)
            tr.copied()
            tr.send(Op.CALLBACK, value=first)
            tr.send(Op.CALLBACK, value=later)
            tr.finish("ready" if first == 0 else "pending")

    def test_delayed_slot_must_check_current_time(self):
        for now, expected in ((8, "unavailable"), (10, "pending"), (100, "timeout")):
            tr = mounted()
            tr.begin()
            ready_path(tr, 100)
            tr.send(Op.TICK, seq=12)
            tr.send(Op.SLOT, seq=11, now=now, pulse=101)
            tr.finish(expected)

    def test_late_interruption_after_confirmation_cannot_preserve_ready(self):
        for op, value, expected in ((Op.MOVEMENT, 0, "pending"), (Op.LOST, 0, "unavailable"),
                                    (Op.SWITCH, 1, "unavailable"), (Op.SWITCH, 2, "unavailable")):
            with self.subTest(op=op, value=value):
                tr = mounted()
                tr.begin()
                ready_path(tr, 100)
                self.assertEqual((tr.oracle.status, tr.oracle.callback), ("ready", 9))
                tr.send(Op.TICK, seq=11, now=11)
                tr.send(op, seq=10, now=12, value=value)
                self.assertEqual(tr.oracle.last_seq, 11)
                self.assertEqual(tr.oracle.status, expected)
                self.assertEqual(tr.oracle.engine.state(12), expected)
                tr.send(Op.CALLBACK, session=1, attempt=3, query=6)
                tr.finish(expected)

    def test_late_motion_needs_a_new_stop_before_a_new_query(self):
        tr = mounted()
        tr.begin()
        ready_path(tr, 100)
        tr.send(Op.TICK, seq=12)
        tr.send(Op.MOVEMENT, seq=10)
        self.assertIsNone(tr.oracle.stop)
        self.assertIsNone(tr.oracle.query)
        tr.send(Op.STOP, seq=11, value=1)  # A delayed positive cannot reopen the gate.
        tr.send(Op.QUERY)
        tr.copied()
        tr.send(Op.CALLBACK)
        tr.finish("pending")
        tr.send(Op.STOP, value=1)
        tr.send(Op.QUERY)
        tr.copied()
        tr.send(Op.CALLBACK)
        tr.finish("ready")

    def test_rejected_envelope_cannot_preserve_expired_ready(self):
        for stale in (dict(seq=5), dict(session=7), dict(query=4), dict(attempt=2)):
            tr = mounted()
            tr.begin()
            ready_path(tr, 100)
            tr.send(Op.CALLBACK, now=100, **stale)
            tr.finish("timeout")

    def test_conflict_requires_another_query(self):
        tr = mounted()
        tr.begin()
        ready_path(tr, 100)
        tr.send(Op.SLOT, pulse=65536)
        tr.send(Op.SLOT, pulse=100)
        tr.send(Op.CALLBACK)
        tr.finish("pending")
        tr.send(Op.QUERY)
        tr.copied()
        tr.send(Op.CALLBACK)
        tr.finish("ready")

    def test_movement_requires_stop_and_new_query(self):
        tr = mounted()
        tr.begin()
        ready_path(tr, 100)
        tr.send(Op.MOVEMENT)
        tr.send(Op.STOP, value=1)
        tr.send(Op.CALLBACK, query=6)
        tr.finish("pending")
        tr.send(Op.QUERY)
        tr.copied()
        tr.send(Op.CALLBACK)
        tr.finish("ready")

    def test_old_attempt_cannot_cancel_active_attempt(self):
        tr = mounted()
        tr.begin()
        old = tr.oracle.attempt
        tr.begin(1500)
        tr.send(Op.ACK, value=1, attempt=old)
        ready_path(tr, 100)
        tr.finish("ready")


if __name__ == "__main__":
    unittest.main()
