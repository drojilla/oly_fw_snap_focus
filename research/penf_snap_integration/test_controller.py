"""Controller and ABI checks. No simulator or firmware is required here."""

from dataclasses import replace
from itertools import product
import unittest

from mn103 import OFFSETS, Program
from lock_checks import fixtures
from native_controller import controller, inputs_for
from protocol import EVENT_WORDS, STATE_WORDS, UINT_MAX, Event, Op, State
from traces import Trace, mounted, ready_path, scenarios


class ABI(unittest.TestCase):
    def test_exact_records(self):
        record = Event(Op.ATTACH, 0xA1B2C3D4, 5)
        self.assertEqual(len(record.pack()), EVENT_WORDS.size)
        self.assertEqual(record.pack()[4:8], bytes.fromhex("d4c3b2a1"))
        self.assertEqual(State().pack(), bytes(100) + bytes([12]) + bytes(7))
        self.assertEqual((EVENT_WORDS.size, STATE_WORDS.size), (80, 108))
        self.assertEqual(OFFSETS["e.echo"], (1, 68))
        self.assertEqual(OFFSETS["s.callback"], (0, 72))
        self.assertEqual(OFFSETS["s.switch_seq"], (0, 76))
        self.assertEqual(OFFSETS["s.clear_at_selection"], (0, 80))
        self.assertEqual(OFFSETS["s.mode_pending"], (0, 84))
        self.assertEqual(OFFSETS["s.focus_pending"], (0, 88))
        self.assertEqual(OFFSETS["s.available"], (0, 92))
        self.assertEqual(OFFSETS["s.sd"], (0, 96))
        self.assertEqual(OFFSETS["s.levels"], (0, 100))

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

    def test_unsequenced_switch_uses_an_unknown_level_outside_the_id_space(self):
        for bad in (None, 0, -1, True, 3.0, "3", UINT_MAX + 1):
            with self.subTest(sequence=bad):
                event = Event(Op.SWITCH, bad, 3, session=1)
                with self.assertRaises(ValueError):
                    event.pack()
                encoded = EVENT_WORDS.unpack(event.pack_for_controller())
                self.assertEqual((encoded[1], encoded[6]), (0, 2))
                with self.assertRaises(ValueError):
                    replace(event, now=-1).pack_for_controller()
                with self.assertRaises(ValueError):
                    replace(event, op=Op.TICK).pack_for_controller()
                tr = mounted()
                tr.send(Op.SWITCH, seq=bad, session=2)
                self.assertTrue(tr.oracle.clear)
                tr.send(Op.SWITCH, seq=bad)
                self.assertFalse(tr.oracle.clear)
                self.assertEqual((tr.oracle.last_seq, tr.oracle.switch_seq), (3, 3))
                tr.send(Op.SWITCH, seq=4)
                self.assertEqual(tr.begin(seq=5), "pending")

    def test_unsequenced_callback_rejects_only_the_live_query_even_at_uint_max(self):
        tr = mounted()
        tr.begin()
        tr.ack()
        tr.send(Op.STOP, value=1)
        tr.send(Op.QUERY)
        tr.copied(seq=UINT_MAX)
        tr.send(Op.CALLBACK, seq=None, query=5)
        self.assertFalse(tr.oracle.finished)
        tr.send(Op.CALLBACK, seq=None)
        self.assertTrue(tr.oracle.finished)
        self.assertEqual(tr.oracle.last_seq, UINT_MAX)
        tr.finish("pending")

    def test_native_input_for_missing_callback_has_no_source_id(self):
        event = Event(Op.CALLBACK, None, 10, session=1, attempt=3, query=6)
        for last in (7, UINT_MAX):
            regions, _, _ = inputs_for(State(last_seq=last), event)
            encoded = next(r.data for r in regions if r.name == "event")
            self.assertEqual(EVENT_WORDS.unpack(encoded)[1], 0)
            self.assertEqual(encoded, event.pack_for_controller())
        with self.assertRaises(ValueError):
            event.pack()
        for invalid in (-1, False, True, 8.0, "8", UINT_MAX + 1):
            with self.subTest(sequence=invalid):
                malformed = replace(event, seq=invalid)
                with self.assertRaises(ValueError):
                    malformed.pack()
                self.assertEqual(malformed.pack_for_controller(), encoded)

    def test_sequence_exhaustion_does_not_wrap(self):
        tr = Trace()
        tr.send(Op.ATTACH, seq=UINT_MAX)
        with self.assertRaises(ValueError):
            tr.send(Op.LOST)
        self.assertEqual((tr.oracle.session, tr.now, len(tr.history)), (UINT_MAX, 1, 1))

    def test_unordered_mount_input_can_only_withdraw(self):
        for op, seq in product((Op.LOST, Op.ATTACH), (None, 0, False, -1, UINT_MAX + 1)):
            with self.subTest(op=op, seq=seq):
                tr = mounted()
                tr.begin()
                ready_path(tr, 100)
                self.assertEqual(tr.send(op, seq=seq), "unavailable")
                self.assertEqual((tr.oracle.session, tr.oracle.last_seq, tr.oracle.clear),
                                 (0, 10, False))
                tr.send(Op.SWITCH)
                self.assertEqual(tr.begin(), "unavailable")

    def test_rejected_timestamp_not_latched(self):
        tr = mounted()
        with self.assertRaises(ValueError):
            tr.send(Op.TICK, now=-1)
        self.assertEqual((tr.now, tr.oracle.last_seq), (2, 3))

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
    def test_session_and_body_accept_ordered_callback_after_stale_delivery(self):
        for stale in (11, 12):
            body, session = dict(fixtures(False))["pending"]
            engine = session.controller
            target = engine._target
            body.observe(Op.ACK, copied=2, echo=400)
            engine.complete_a3(target, 0, 5, now=4)
            body.observe(Op.STOP, value=1)
            stop = engine.observe_stop(target, 6, now=5)
            body.observe(Op.QUERY, seq=10, now=10)
            query = engine.activate_query(target, 10, now=10)
            body.observe(Op.COPY, copied=4, upper_count=4, pulse=100, reply_pulse=100)
            sample = query.response_copied(11, 4, 100)
            body.observe(Op.ENQUEUE)
            engine.observe_enqueue(query, 12, 0, now=12)
            for now, seq, expected in ((13, stale, "pending"), (14, 13, "ready")):
                body.observe(Op.CALLBACK, seq=seq, now=now)
                engine.complete_query(query, 0, sample, now=now, stop=stop, sequence=seq)
                self.assertEqual((body.status, engine.state(now)), (expected, expected))
                self.assertEqual(body.display(ui_ms=now), session.display(now, ui_ms=now))
                self.assertEqual(engine.confirmation_sequence, body.trace.oracle.callback)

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
        self.assertEqual(len(rows["preset_checks"]), 63)
        self.assertEqual(len(rows["availability_checks"]), 28)
        self.assertEqual(len(rows["invalid_checks"]), 78)
        self.assertEqual(len(rows["remount_checks"]), 6)
        self.assertEqual(len(rows["mode_checks"]), 36)

    def test_conflicting_switch_at_the_same_sequence_cannot_grant_clearance(self):
        for first, last in ((0, 1), (1, 0), (0, 2)):
            with self.subTest(first=first, last=last):
                tr = mounted()
                tr.send(Op.SWITCH, seq=5, value=first)
                tr.send(Op.SWITCH, seq=5, value=last)
                self.assertFalse(tr.oracle.clear)
                tr.finish("off")
                self.assertEqual(tr.begin(), "unavailable")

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

    def test_late_interruption_inside_confirmation_window(self):
        for op, value, expected in ((Op.MOVEMENT, 0, "pending"), (Op.LOST, 0, "unavailable"),
                                    (Op.SWITCH, 1, "unavailable"), (Op.SWITCH, 2, "unavailable")):
            with self.subTest(op=op, value=value):
                tr = mounted()
                tr.begin()
                tr.ack()
                tr.send(Op.STOP, value=1, seq=8)
                tr.send(Op.QUERY, seq=10)
                tr.copied(seq=12)
                self.assertEqual(tr.send(Op.CALLBACK, seq=14), "ready")
                tr.send(Op.TICK, seq=15)
                self.assertEqual(tr.send(op, value=value, seq=11), expected)
                self.assertEqual(tr.oracle.last_seq, 15)
                self.assertEqual(tr.oracle.session, 0 if op == Op.LOST else 1)
                self.assertIsNone(tr.oracle.callback)

    def test_delayed_loss_and_takeover_prevent_start_while_idle(self):
        for op, value in ((Op.LOST, 0), (Op.SWITCH, 1), (Op.SWITCH, 2)):
            with self.subTest(op=op, value=value):
                tr = mounted()
                tr.send(Op.TICK, seq=4)
                self.assertEqual(tr.send(op, seq=3, value=value), "off")
                self.assertFalse(tr.oracle.clear)
                self.assertEqual(tr.oracle.session, 0 if op == Op.LOST else 1)
                self.assertEqual(tr.begin(seq=5), "unavailable")
                ready_path(tr, 100)
                tr.finish("unavailable")

    def test_only_a_new_current_session_can_supersede_lens_loss(self):
        tr = mounted()
        tr.send(Op.SWITCH, seq=7)
        tr.send(Op.LOST, seq=1)
        self.assertEqual((tr.oracle.session, tr.oracle.clear), (0, False))
        tr.send(Op.ATTACH, value=127)
        tr.drained_off()
        tr.send(Op.SWITCH)
        tr.send(Op.LOST, seq=6, session=1)
        tr.send(Op.SWITCH, seq=6, session=1, value=1)
        self.assertEqual(tr.begin(), "pending")
        ready_path(tr, 100)
        tr.finish("ready")

    def test_switch_order_survives_a_tick_disable_and_retry(self):
        tr = mounted()
        tr.send(Op.SWITCH, seq=5)
        tr.send(Op.DISABLE, seq=8)
        tr.send(Op.TICK, seq=9)
        tr.send(Op.SWITCH, seq=4, value=1)
        self.assertTrue(tr.oracle.clear)
        tr.send(Op.SWITCH, seq=6, value=1)
        self.assertFalse(tr.oracle.clear)
        tr.send(Op.SWITCH, seq=7)
        self.assertFalse(tr.oracle.clear)
        tr.send(Op.SWITCH, seq=10)
        tr.begin(seq=11)
        tr.send(Op.RETRY, seq=13)
        ready_path(tr, 100)
        tr.send(Op.SWITCH, seq=21)
        self.assertEqual(tr.send(Op.SWITCH, seq=12, value=1), "unavailable")
        self.assertFalse(tr.oracle.clear)
        tr.send(Op.SWITCH, seq=21)
        self.assertFalse(tr.oracle.clear)
        tr.send(Op.SWITCH, seq=22)
        self.assertEqual(tr.begin(), "pending")

    def test_late_interruption_after_confirmation_cannot_preserve_ready(self):
        for op, value, expected in ((Op.MOVEMENT, 0, "pending"), (Op.LOST, 0, "unavailable"),
                                    (Op.SWITCH, 1, "unavailable"), (Op.SWITCH, 2, "unavailable")):
            with self.subTest(op=op, value=value):
                tr = mounted()
                tr.begin()
                ready_path(tr, 100)
                self.assertEqual((tr.oracle.status, tr.oracle.callback), ("ready", 10))
                tr.send(Op.TICK, seq=12, now=11)
                tr.send(op, seq=11, now=12, value=value)
                self.assertEqual(tr.oracle.last_seq, 12)
                self.assertEqual(tr.oracle.status, expected)
                self.assertEqual(tr.oracle.engine.state(12), expected)
                tr.send(Op.CALLBACK, session=1, attempt=4, query=7)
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
        tr.begin(500)
        tr.send(Op.ACK, value=1, attempt=old)
        ready_path(tr, 100)
        tr.finish("ready")


if __name__ == "__main__":
    unittest.main()
