from itertools import permutations, product
from types import SimpleNamespace
import unittest

from snap_focus_calibration import Observation, qualify
from snap_focus_controller import SnapFocusController


class SnapFocusControllerTests(unittest.TestCase):
    def setUp(self):
        self.controller = SnapFocusController()
        self.controller.observe_lens("fixture", "session-1", available=1 << 3)
        self.controller.safety(0)
        self.controller.manual_clearance("session-1")
        samples = [
            Observation("fixture", 2000, direction, pulse, True)
            for direction, pulse in (("near", 99), ("near", 100),
                                     ("far", 100), ("far", 101))
        ]
        self.calibration = qualify(
            samples, "fixture", 2000, repeats_per_direction=2,
            max_pulse_deviation=1,
        )

    def begin(self, sequence=10):
        encoded, target = self.controller.begin(
            2000, self.calibration, tolerance=2, now=100,
            deadline=200, sequence=sequence,
        )
        self.assertEqual(400, encoded)
        return target

    def complete_valid_query(self, target, query, sequence=14, *, now):
        observation = query.response_copied(sequence, 4, 100)
        self.controller.complete_query(
            query, 0, observation, now=now, sequence=sequence + 1,
            stop=target.motion_stopped(query.activation_sequence - 1),
        )

    def test_missing_idle_sample_requires_new_evidence_in_order(self):
        c = self.controller
        c.safety(None)
        self.assertFalse(c.focus_pending)
        c.manual_clearance("session-1")
        c.safety(0)
        with self.assertRaisesRegex(ValueError, "manual clearance"):
            self.begin()
        c.manual_clearance("session-1")
        self.begin()
        c.safety(None)
        self.assertTrue(c.focus_pending)
        c.safety(0)
        c.manual_clearance("session-1")
        with self.assertRaisesRegex(ValueError, "unavailable"):
            self.begin()
        c.focus_reconciled()
        c.manual_clearance("session-1")
        self.begin()

    def test_zero_and_invalid_callback_ids_close_only_the_current_query(self):
        c = self.controller
        for invalid in (0, -1, 2**32, True, False, 6.0, "6", None):
            with self.subTest(invalid=invalid):
                target = self.begin(sequence=1)
                c.complete_a3(target, 0, 2, now=101)
                stop = c.observe_stop(target, 3, now=102)
                query = c.activate_query(target, 4, now=103)
                sample = query.response_copied(5, 4, 100)
                c.complete_query(None, 0, sample, now=103, stop=stop, sequence=invalid)
                self.assertFalse(c._query_finished)
                c.complete_query(query, 0, sample, now=103, stop=stop, sequence=invalid)
                self.assertTrue(c._query_finished)
                self.assertEqual(c._order.last, 5)
                c.complete_query(query, 0, sample, now=104, stop=stop, sequence=6)
                self.assertEqual((c.state(104), c.confirmation_sequence), ("pending", None))

    def test_unsequenced_foreign_callback_preserves_next_confirmation_id(self):
        c = self.controller
        target = self.begin(sequence=1)
        c.complete_a3(target, 0, 2, now=101)
        stop = c.observe_stop(target, 3, now=102)
        query = c.activate_query(target, 4, now=103)
        sample = query.response_copied(5, 4, 100)
        c.complete_query(None, 1, None, now=104, sequence=None)
        c.complete_query(query, 0, sample, now=105, stop=stop, sequence=6)
        self.assertEqual((c.state(106), c.confirmation_sequence), ("ready", 6))

    def test_unsequenced_current_callback_preserves_next_activation_id(self):
        c = self.controller
        target = self.begin(sequence=1)
        c.complete_a3(target, 0, 2, now=101)
        query = c.activate_query(target, 3, now=102)
        c.complete_query(query, 0, None, now=103, sequence=None)
        self.assertTrue(c._query_finished)
        self.assertIsNotNone(c.activate_query(target, 4, now=104))

    def test_idle_lens_before_ack_cannot_confirm_a_mid_travel_copy(self):
        target = self.begin(sequence=2)
        idle = target.motion_stopped(3)
        self.controller.complete_a3(target, 0, 4, now=104)
        query = self.controller.activate_query(target, 5, now=105)
        copy = query.response_copied(6, 4, 100)
        self.controller.complete_query(query, 0, copy, now=107, stop=idle, sequence=7)
        self.assertEqual(self.controller.state(108), "pending")
        fresh = self.controller.activate_query(target, 9, now=109)
        self.complete_valid_query(target, fresh, sequence=10, now=111)
        self.assertEqual(self.controller.state(112), "ready")

    def test_late_a3_error_cannot_beat_deadline_without_a_prior_poll(self):
        for now in (200, 250):
            with self.subTest(now=now):
                target = self.begin()
                self.controller.complete_a3(target, 1, 11, now=now)
                self.assertEqual(self.controller.state(now), "timeout")

    def test_callback_checks_the_clock_before_publishing_feedback(self):
        for now, expected in ((119, "unavailable"), (200, "timeout"), (250, "timeout")):
            with self.subTest(now=now):
                target = self.begin()
                self.controller.complete_a3(target, 0, 11, now=110)
                query = self.controller.activate_query(target, 13, now=120)
                self.controller.complete_query(query, 0, query.response_copied(14, 4, 100),
                                               now=now, stop=target.motion_stopped(12), sequence=15)
                # A subsequent clock value inside the old window cannot restore readiness.
                self.assertEqual(self.controller.state(150), expected)

    def test_ignored_completions_still_advance_the_adapter_clock(self):
        for kind in ("earlier_attempt", "duplicate_query"):
            with self.subTest(kind=kind):
                old = self.begin()
                target = self.begin()
                self.controller.complete_a3(target, 0, 11, now=110)
                query = self.controller.activate_query(target, 13, now=120)
                self.complete_valid_query(target, query, now=130)
                self.assertEqual(self.controller.state(140), "ready")
                if kind == "earlier_attempt":
                    self.controller.complete_a3(old, 1, 15, now=200)
                else:
                    self.controller.complete_query(query, 1, None, now=200, sequence=15)
                self.assertEqual(self.controller.state(150), "timeout")

    def test_timely_a3_failure_remains_terminal(self):
        target = self.begin()
        self.controller.complete_a3(target, 1, 11, now=199)
        self.controller.complete_a3(target, 0, 12, now=200)
        self.assertEqual(self.controller.state(250), "transfer_error")

    def test_unverified_copy_cannot_confirm_or_crash_a_request(self):
        for kind in ("wait result", "raw bytes", "matching fields"):
            with self.subTest(kind=kind):
                target = self.begin()
                self.controller.complete_a3(target, 0, 11, now=110)
                query = self.controller.activate_query(target, 13, now=120)
                observation = {
                    "wait result": 0,
                    "raw bytes": bytes.fromhex("64004700"),
                    "matching fields": SimpleNamespace(query=query, acquired_sequence=14, position=100),
                }[kind]
                self.controller.complete_query(query, 0, observation,
                                               now=140, stop=target.motion_stopped(12), sequence=15)
                self.assertEqual("pending", self.controller.state(140))
                self.complete_valid_query(target, query, now=145)
                self.assertEqual("pending", self.controller.state(145))
                retry = self.controller.activate_query(target, 16, now=150)
                self.complete_valid_query(target, retry, sequence=17, now=160)
                self.assertEqual("ready", self.controller.state(160))

    def test_calibrated_request_reaches_ready_and_expires(self):
        target = self.begin()
        self.assertEqual("pending", self.controller.state(100))
        self.controller.complete_a3(target, 0, 11, now=110)
        query = self.controller.activate_query(target, 13, now=120)
        self.complete_valid_query(target, query, now=140)
        self.assertEqual("ready", self.controller.state(150))
        self.assertEqual("timeout", self.controller.state(200))
        self.assertIsNone(self.controller.activate_query(target, 15, now=200))

    def test_out_of_order_callback_leaves_query_open_for_first_ordered_result(self):
        for enqueue, stale, status in product((False, True), (10, 11, 12), (0, 1)):
            if not enqueue and stale == 12:
                continue
            with self.subTest(enqueue=enqueue, sequence=stale, status=status):
                target = self.begin(sequence=3)
                self.controller.complete_a3(target, 0, 4, now=104)
                stop = self.controller.observe_stop(target, 5, now=105)
                query = self.controller.activate_query(target, 10, now=110)
                sample = query.response_copied(11, 4, 100)
                if enqueue:
                    self.assertTrue(self.controller.observe_enqueue(query, 12, 0, now=112))
                self.controller.complete_query(query, status, sample, now=113, stop=stop, sequence=stale)
                self.assertEqual(self.controller.state(113), "pending")
                self.assertIsNone(self.controller.confirmation_sequence)
                self.controller.complete_query(query, 0, sample, now=114, stop=stop, sequence=13)
                self.assertEqual(self.controller.state(114), "ready")
                self.assertEqual(self.controller.confirmation_sequence, 13)
                self.assertEqual(self.controller.state(200), "timeout")

    def test_enqueue_evidence_needs_a_callback_after_an_accepted_insertion(self):
        for attempts, terminal, expected in (
                ([(14, 0)], 18, "pending"),
                ([(16, 0)], None, "pending"),
                ([(16, 1)], 18, "pending"),
                ([(16, 1), (17, 0)], 18, "ready"),
                ([(16, 0), (17, 1)], 18, "ready")):
            target = self.begin()
            self.controller.complete_a3(target, 0, 11, now=110)
            query = self.controller.activate_query(target, 13, now=120)
            sample = None
            for seq, status in attempts:
                if seq > 15 and sample is None:
                    sample = query.response_copied(15, 4, 100)
                self.assertTrue(self.controller.observe_enqueue(query, seq, status, now=130))
                self.assertEqual(self.controller.state(130), "pending")
            if sample is None:
                sample = query.response_copied(15, 4, 100)
            self.controller.complete_query(query, 0, sample, now=135, stop=target.motion_stopped(12),
                                           sequence=terminal)
            self.assertFalse(self.controller.observe_enqueue(query, 19, 0, now=140))
            self.controller.complete_query(query, 0, sample, now=145, stop=target.motion_stopped(12),
                                           sequence=20)
            self.assertEqual(self.controller.state(150), expected)
            self.assertEqual(self.controller.state(200), "timeout")

    def test_enqueue_observations_cannot_cross_queries_or_extend_the_deadline(self):
        target = self.begin()
        self.controller.complete_a3(target, 0, 11, now=110)
        old = self.controller.activate_query(target, 13, now=120)
        self.assertTrue(self.controller.observe_enqueue(old, 15, 1, now=130))
        self.assertIsNone(self.controller.activate_query(target, 15, now=131))
        new = self.controller.activate_query(target, 16, now=135)
        self.assertFalse(self.controller.observe_enqueue(old, 17, 0, now=136))
        for sequence, status in ((16, 0), (True, 1), (17.0, 0), (18, 2), (18, -1), (18, False)):
            self.assertFalse(self.controller.observe_enqueue(new, sequence, status, now=140))
        self.assertTrue(self.controller.observe_enqueue(new, 18, 0, now=140))
        self.assertFalse(self.controller.observe_enqueue(new, 19, 0, now=200))
        self.controller.complete_query(new, 0, new.response_copied(17, 4, 100),
                                       now=201, stop=target.motion_stopped(12), sequence=20)
        self.assertEqual(self.controller.state(201), "timeout")

    def test_expiry_requires_the_current_unfinished_query_and_ordered_evidence(self):
        target = self.begin()
        self.controller.complete_a3(target, 0, 11, now=110)
        old = self.controller.activate_query(target, 13, now=110)
        current = self.controller.activate_query(target, 14, now=115)
        for owner, sequence in ((None, 15), (old, 15), (current, True), (current, 14), (current, 15.0)):
            self.assertFalse(self.controller.observe_timer_expiry(owner, sequence, now=116))
        self.assertTrue(self.controller.observe_enqueue(current, 16, 0, now=117))
        self.assertFalse(self.controller.observe_timer_expiry(current, 15, now=118))
        self.assertTrue(self.controller.observe_timer_expiry(current, 17, now=119))
        self.assertIsNone(self.controller.activate_query(target, 17, now=120))
        self.assertFalse(self.controller.observe_timer_expiry(current, 18, now=121))
        self.complete_valid_query(target, current, 15, now=122)
        self.assertEqual(self.controller.state(122), "pending")
        fresh = self.controller.activate_query(target, 19, now=123)
        self.assertFalse(self.controller.observe_timer_expiry(fresh, 20, now=200))
        self.assertEqual(self.controller.state(201), "timeout")

    def test_conflicting_shared_slot_write_needs_a_new_query_on_the_same_deadline(self):
        target = self.begin()
        self.controller.complete_a3(target, 0, 11, now=110)
        stop = target.motion_stopped(12)
        query = self.controller.activate_query(target, 13, now=120)
        sample = query.response_copied(14, 4, 100)
        self.controller.complete_query(query, 0, sample, now=121, stop=stop, sequence=15)
        self.assertIsNone(self.controller.observe_slot_write(query, 15, 101, now=122))
        self.assertTrue(self.controller.observe_slot_write(query, 17, 100, now=123))
        self.assertEqual(self.controller.state(124), "ready")
        # A late observation of an intervening mismatch still matters.
        self.assertIs(self.controller.observe_slot_write(query, 16, 101, now=125), False)
        self.assertIsNone(self.controller.observe_slot_write(query, 18, 100, now=126))
        self.controller.complete_query(query, 0, sample, now=127, stop=stop, sequence=19)
        self.assertEqual(self.controller.state(127), "pending")
        self.assertIsNone(self.controller.activate_query(target, 17, now=128))
        later = self.controller.activate_query(target, 20, now=130)
        self.controller.complete_query(later, 0, later.response_copied(21, 4, 100),
                                       now=131, stop=stop, sequence=22)
        self.assertIsNone(self.controller.observe_slot_write(query, 23, 101, now=131))
        self.assertEqual(self.controller.state(140), "ready")
        self.assertIsNone(self.controller.observe_slot_write(later, 24, 101, now=200))
        self.assertEqual(self.controller.state(201), "timeout")

    def test_retry_overtaken_by_movement_cannot_replace_the_attempt(self):
        target = self.begin()
        self.controller.observe_movement(target, 13, now=111)
        self.assertIsNone(self.controller.observe_a3_retry(target, 12, now=112))
        self.assertIsNone(self.controller.observe_a3_retry(target, 13, now=113))
        self.assertIsNotNone(self.controller.observe_a3_retry(target, 14, now=114))

    def test_movement_cannot_admit_an_older_ack_or_erase_a_later_stop(self):
        target = self.begin()
        self.controller.observe_movement(target, 12, now=111)
        self.controller.complete_a3(target, 0, 11, now=112)
        self.assertIsNone(self.controller.observe_stop(target, 13, now=113))
        self.assertIsNone(self.controller.activate_query(target, 14, now=114))

        target = self.begin()
        self.controller.complete_a3(target, 0, 11, now=111)
        stop = self.controller.observe_stop(target, 14, now=114)
        query = self.controller.activate_query(target, 15, now=115)
        self.assertFalse(self.controller.observe_movement(target, 13, now=116))
        self.controller.complete_query(query, 0, query.response_copied(16, 4, 100),
                                       now=117, stop=stop, sequence=17)
        self.assertFalse(self.controller.observe_movement(target, 13, now=118))
        self.assertEqual(self.controller.state(118), "ready")

    def test_unorderable_current_movement_cannot_preserve_a_position(self):
        for sequence, now in ((14, float("nan")), (14, None), (True, 120), (None, 120)):
            with self.subTest(sequence=sequence, now=now):
                target = self.begin()
                self.controller.complete_a3(target, 0, 11, now=111)
                query = self.controller.activate_query(target, 13, now=113)
                stop = target.motion_stopped(12)
                copy = query.response_copied(15, 4, 100)
                self.controller.complete_query(query, 0, copy, now=116, stop=stop, sequence=16)
                self.assertEqual(self.controller.state(116), "ready")
                self.controller.observe_movement(target, sequence, now=now)
                self.assertEqual(self.controller.state(121), "unavailable")
                self.controller.complete_query(query, 0, copy, now=122, stop=stop, sequence=17)
                self.assertEqual(self.controller.state(123), "unavailable")

    def test_motion_during_acquisition_also_invalidates_a_completed_query(self):
        for movement, late in product(range(12, 18), (False, True)):
            with self.subTest(movement=movement, late=late):
                target = self.begin()
                self.controller.complete_a3(target, 0, 11, now=111)
                stop = self.controller.observe_stop(target, 12, now=112)
                query = self.controller.activate_query(target, 13, now=113)
                if not late:
                    self.controller.observe_movement(target, movement, now=114)
                copy = query.response_copied(15, 4, 100)
                self.controller.complete_query(query, 0, copy, now=116, stop=stop, sequence=16)
                if late:
                    self.assertEqual(self.controller.state(116), "ready")
                    self.controller.observe_movement(target, movement, now=117)
                self.assertEqual(self.controller.state(118), "pending")
                self.assertIsNone(self.controller.confirmation_sequence)

    def test_delayed_movement_retires_stop_and_position_for_this_attempt(self):
        old = self.begin()
        target = self.begin()
        self.controller.complete_a3(target, 0, 11, now=110)
        stop = self.controller.observe_stop(target, 12, now=112)
        query = self.controller.activate_query(target, 13, now=113)
        copy = query.response_copied(14, 4, 100)
        self.controller.complete_query(query, 0, copy, now=115, stop=stop, sequence=15)
        self.assertTrue(self.controller.observe_slot_write(query, 18, 100, now=118))
        self.controller.observe_movement(old, 17, now=119)
        self.controller.observe_movement(target, 9, now=120)
        self.assertEqual(self.controller.state(120), "ready")
        self.controller.observe_movement(target, 16, now=121)
        self.assertEqual(self.controller.state(121), "pending")
        self.controller.complete_query(query, 0, copy, now=122, stop=stop, sequence=19)
        self.assertIsNone(self.controller.observe_stop(target, 16, now=123))
        self.assertIsNone(self.controller.activate_query(target, 17, now=124))
        next_query = self.controller.activate_query(target, 20, now=125)
        self.controller.complete_query(next_query, 0, next_query.response_copied(21, 4, 100),
                                       now=126, stop=stop, sequence=22)
        self.assertEqual(self.controller.state(127), "pending")
        fresh = self.controller.observe_stop(target, 23, now=128)
        final = self.controller.activate_query(target, 24, now=129)
        self.controller.complete_query(final, 0, final.response_copied(25, 4, 100),
                                       now=130, stop=fresh, sequence=26)
        self.assertEqual(self.controller.state(130), "ready")
        self.assertEqual(self.controller.state(200), "timeout")

    def test_lens_loss_revokes_confirmation_without_reusing_the_session(self):
        target = self.begin()
        self.controller.complete_a3(target, 0, 11, now=110)
        query = self.controller.activate_query(target, 13, now=113)
        self.complete_valid_query(target, query, now=115)
        self.assertEqual(self.controller.state(116), "ready")
        self.controller.observe_lens(None, None)
        self.assertEqual(self.controller.state(117), "unavailable")
        self.assertIsNone(self.controller.activate_query(target, 18, now=118))
        self.controller.observe_lens("fixture", "session-2", available=1 << 3)
        self.assertEqual(self.controller.state(119), "off")

    def test_remount_requires_independent_clearance_even_after_disable(self):
        for lost in (False, True):
            with self.subTest(lost=lost):
                if lost:
                    self.controller.observe_lens(None, None)
                session = "remount-" + str(lost)
                self.controller.observe_lens("fixture", session, available=1 << 3)
                self.controller.safety(0)
                self.controller.disable()
                with self.assertRaises(ValueError):
                    self.begin()
                self.controller.manual_clearance("session-1")
                with self.assertRaises(ValueError):
                    self.begin()
                self.controller.manual_clearance(session)
                self.begin()

    def test_slot_writes_cannot_supply_feedback_or_invent_callback_order(self):
        target = self.begin()
        self.controller.complete_a3(target, 0, 11, now=110)
        query = self.controller.activate_query(target, 13, now=120)
        self.assertIsNone(self.controller.observe_slot_write(query, 14, 100, now=125))
        self.assertEqual(self.controller.state(130), "pending")
        self.complete_valid_query(target, query, sequence=15, now=135)
        self.assertIsNone(self.controller.observe_slot_write(query, 16, 101, now=135))
        self.assertEqual(self.controller.state(140), "ready")
        self.controller.observe_lens("fixture", "session-2", available=1 << 3)
        self.assertIsNone(self.controller.observe_slot_write(query, 17, 101, now=150))
        self.assertEqual(self.controller.state(151), "unavailable")

    def test_bad_callback_sequences_and_malformed_slot_observations(self):
        for value in (True, 14.5, "15", 13, 14):
            target = self.begin()
            self.controller.complete_a3(target, 0, 11, now=110)
            query = self.controller.activate_query(target, 13, now=120)
            sample = query.response_copied(14, 4, 100)
            self.controller.complete_query(query, 0, sample,
                                           now=121, stop=target.motion_stopped(12), sequence=value)
            self.assertEqual(self.controller.state(121), "pending")
        target = self.begin()
        self.controller.complete_a3(target, 0, 11, now=110)
        query = self.controller.activate_query(target, 13, now=120)
        self.controller.complete_query(query, 0, query.response_copied(14, 4, 100),
                                       now=121, stop=target.motion_stopped(12), sequence=15)
        for sequence, pulse in ((True, 101), ("16", 101), (15, 65536)):
            self.assertIsNone(self.controller.observe_slot_write(query, sequence, pulse, now=122))
        self.assertEqual(self.controller.state(123), "ready")

    def test_invalid_pulse_after_known_callback_revokes_ready(self):
        for pulse in (False, 100.0, -1, 65536, None):
            with self.subTest(pulse=pulse):
                target = self.begin()
                self.controller.complete_a3(target, 0, 11, now=110)
                query = self.controller.activate_query(target, 13, now=120)
                self.controller.complete_query(query, 0, query.response_copied(14, 4, 100),
                                               now=121, stop=target.motion_stopped(12), sequence=15)
                self.assertEqual(self.controller.state(121), "ready")
                self.assertIsNone(self.controller.observe_slot_write(query, 16, pulse, now=122))
                self.assertEqual(self.controller.state(123), "pending")

    def test_late_previous_request_cannot_unlock_current_request(self):
        previous_target = self.begin()
        self.controller.complete_a3(previous_target, 0, 11, now=110)
        previous_query = self.controller.activate_query(previous_target, 13, now=120)
        current = self.begin(sequence=15)

        self.complete_valid_query(previous_target, previous_query, now=140)
        self.controller.complete_a3(previous_target, 0, 16, now=145)
        self.assertEqual("pending", self.controller.state(150))
        self.assertIsNone(self.controller.activate_query(current, 17, now=150))
        self.controller.complete_a3(current, 0, 18, now=150)
        current_query = self.controller.activate_query(current, 20, now=150)
        self.complete_valid_query(current, current_query, sequence=21, now=150)
        self.assertEqual("ready", self.controller.state(150))

    def test_retry_rejects_late_callback_and_duplicate_success(self):
        target = self.begin()
        self.controller.complete_a3(target, 0, 11, now=110)
        first = self.controller.activate_query(target, 12, now=120)
        retry = self.controller.activate_query(target, 13, now=130)

        self.complete_valid_query(target, first, sequence=14, now=140)
        self.assertEqual("pending", self.controller.state(150))
        self.controller.complete_query(retry, 1, retry.response_copied(16, 4, 100), now=150, sequence=17)
        self.complete_valid_query(target, retry, sequence=15, now=150)
        self.assertEqual("pending", self.controller.state(150))

        next_query = self.controller.activate_query(target, 18, now=160)
        self.complete_valid_query(target, next_query, sequence=19, now=170)
        self.assertEqual("ready", self.controller.state(170))

    def test_a3_failure_and_lens_change_invalidate_request(self):
        target = self.begin()
        self.controller.complete_a3(target, 1, 11, now=110)
        self.controller.complete_a3(target, 0, 12, now=120)
        self.assertEqual("transfer_error", self.controller.state(150))
        self.assertIsNone(self.controller.activate_query(target, 13, now=150))

        self.controller.observe_lens("fixture", "session-2", available=1 << 3)
        self.assertEqual("unavailable", self.controller.state(150))
        self.assertIsNone(self.controller.activate_query(target, 13, now=150))

    def test_invalid_tolerance_replaces_ready_with_unavailable(self):
        for value in (65536, -1, 0xFFFFFFFF, 1 << 32, False, 1.0, float("inf"), None):
            with self.subTest(value=value):
                target = self.begin()
                self.controller.complete_a3(target, 0, 11, now=110)
                query = self.controller.activate_query(target, 13, now=120)
                self.complete_valid_query(target, query, now=140)
                self.assertEqual(self.controller.state(140), "ready")
                with self.assertRaises(ValueError):
                    self.controller.begin(2000, self.calibration, tolerance=value,
                                          now=150, deadline=200, sequence=15)
                self.assertEqual(self.controller.state(150), "unavailable")
                self.complete_valid_query(target, query, now=151)
                self.assertEqual(self.controller.state(151), "unavailable")

    def test_uncalibrated_selection_clears_previous_ready_state(self):
        target = self.begin()
        self.controller.complete_a3(target, 0, 11, now=110)
        query = self.controller.activate_query(target, 13, now=120)
        self.complete_valid_query(target, query, now=140)

        with self.assertRaises(ValueError):
            self.controller.begin(
                None, self.calibration, tolerance=2, now=150,
                deadline=200, sequence=15,
            )
        self.assertEqual("unavailable", self.controller.state(150))

    def test_unknown_availability_rejects_even_a_matching_row(self):
        for mask in (None, True, 8.0, -1, 0, 128, 255):
            with self.subTest(mask=mask):
                c = SnapFocusController()
                c.observe_lens("fixture", "session", available=mask)
                c.safety(0)
                c.manual_clearance("session")
                with self.assertRaises(ValueError):
                    c.begin(2000, self.calibration, tolerance=1, now=1, deadline=100, sequence=2)
                self.assertEqual(c.state(3), "unavailable")

    def test_mode_indication_retires_confirmation_until_revalidated(self):
        for reason in ("mode_dial", "bank", "myset", "movie", "playback", "sleep"):
            with self.subTest(reason=reason):
                self.controller = SnapFocusController()
                self.controller.observe_lens("fixture", "session-1", available=1 << 3)
                self.controller.safety(0)
                self.controller.manual_clearance("session-1")
                target = self.begin()
                self.controller.complete_a3(target, 0, 11, now=110)
                query = self.controller.activate_query(target, 13, now=120)
                self.complete_valid_query(target, query, now=140)
                self.assertEqual(self.controller.state(141), "ready")
                self.controller.mode_indication(reason)
                self.complete_valid_query(target, query, now=142)
                self.assertEqual(self.controller.state(143), "off")
                self.controller.manual_clearance("session-1")
                with self.assertRaises(ValueError):
                    self.begin(20)
                self.controller.photo_mode()
                with self.assertRaises(ValueError):
                    self.begin(21)
                if reason == "sleep":
                    self.controller.observe_lens("fixture", "session-2", available=1 << 3)
                self.controller.safety(0)
                self.controller.manual_clearance("session-2" if reason == "sleep" else "session-1")
                self.begin(22)

    def test_external_focus_takeover_at_each_stage(self):
        # The adapter is assumed to call disable on confirmed AF or MF takeover.
        for stage in ("submitted", "transferred", "query", "ready"):
            with self.subTest(stage=stage):
                target = self.begin()
                query = None
                if stage != "submitted":
                    self.controller.complete_a3(target, 0, 11, now=110)
                if stage in ("query", "ready"):
                    query = self.controller.activate_query(target, 13, now=120)
                if stage == "ready":
                    self.complete_valid_query(target, query, now=140)
                    self.assertEqual("ready", self.controller.state(140))

                self.controller.disable()
                self.controller.complete_a3(target, 0, 15, now=150)
                if query is not None:
                    self.complete_valid_query(target, query, sequence=16, now=160)
                self.assertIsNone(self.controller.activate_query(target, 17, now=170))
                self.assertEqual("off", self.controller.state(180))

    def test_fresh_matching_position_without_stop_expires(self):
        target = self.begin()
        self.controller.complete_a3(target, 0, 11, now=110)
        for sequence in (12, 15, 18):
            query = self.controller.activate_query(target, sequence, now=sequence * 10)
            sample = query.response_copied(sequence + 1, 4, 100)
            self.controller.complete_query(query, 0, sample, now=sequence * 10 + 1, sequence=sequence + 2)
            self.assertEqual("pending", self.controller.state(sequence * 10 + 1))
        self.assertEqual("timeout", self.controller.state(200))

    def test_a3_resubmission_invalidates_stops_from_earlier_attempts(self):
        first = self.begin()
        second = self.controller.observe_a3_retry(first, 12, now=115)
        third = self.controller.observe_a3_retry(second, 14, now=130)
        self.assertEqual(3, len({first.request_id, second.request_id, third.request_id}))
        self.assertEqual(first.deadline, third.deadline)
        self.assertEqual(first.position, third.position)
        self.assertEqual(first.tolerance, third.tolerance)
        self.controller.complete_a3(third, 0, 15, now=140)
        for sequence, stop in ((16, first.motion_stopped(11)),
                               (19, second.motion_stopped(13)),
                               (22, second.motion_stopped(19)),
                               (25, third.motion_stopped(14))):
            query = self.controller.activate_query(third, sequence, now=130 + sequence)
            sample = query.response_copied(sequence + 1, 4, 100)
            self.controller.complete_query(query, 0, sample, now=131 + sequence, stop=stop,
                                           sequence=sequence + 2)
            self.assertEqual("pending", self.controller.state(131 + sequence))
        query = self.controller.activate_query(third, 28, now=165)
        self.complete_valid_query(third, query, sequence=29, now=170)
        self.assertEqual("ready", self.controller.state(170))

    def test_a3_old_callbacks_cannot_complete_a_retry(self):
        first = self.begin()
        retry = self.controller.observe_a3_retry(first, 12, now=115)
        for status in (0x6CF0, 0x6C21, 0):
            self.controller.complete_a3(first, status, 13, now=120)
            self.assertEqual("pending", self.controller.state(120))
            self.assertIsNone(self.controller.activate_query(retry, 14, now=120))
        self.controller.complete_a3(retry, 0x6C21, 15, now=140)
        self.assertEqual("transfer_error", self.controller.state(150))
        self.assertIsNone(self.controller.observe_a3_retry(retry, 16, now=160))

    def test_a3_retry_preserves_original_deadline(self):
        first = self.begin()
        self.assertIsNone(self.controller.observe_a3_retry(first, 10, now=110))
        retry = self.controller.observe_a3_retry(first, 12, now=199)
        self.assertIsNone(self.controller.observe_a3_retry(first, 13, now=199))
        self.assertIsNone(self.controller.observe_a3_retry(retry, 14, now=200))
        self.assertEqual("timeout", self.controller.state(200))

    def test_a3_retry_cannot_revive_a_lost_session(self):
        first = self.begin()
        retry = self.controller.observe_a3_retry(first, 12, now=120)
        self.controller.observe_lens("fixture", "session-2", available=1 << 3)
        self.assertIsNone(self.controller.observe_a3_retry(retry, 15, now=140))
        self.controller.complete_a3(retry, 0, 16, now=150)
        self.assertEqual("unavailable", self.controller.state(150))

    def test_a3_retry_after_terminal_success_cannot_replace_query(self):
        target = self.begin()
        self.controller.complete_a3(target, 0, 11, now=110)
        query = self.controller.activate_query(target, 13, now=120)
        self.assertIsNone(self.controller.observe_a3_retry(target, 14, now=130))
        self.complete_valid_query(target, query, sequence=15, now=140)
        self.assertEqual("ready", self.controller.state(150))

    def test_missing_a3_notification_cannot_extend_deadline(self):
        target = self.begin()
        self.assertIsNone(self.controller.activate_query(target, 12, now=190))
        self.assertEqual("pending", self.controller.state(199))
        self.assertEqual("timeout", self.controller.state(200))
        self.controller.complete_a3(target, 0, 13, now=201)
        self.assertIsNone(self.controller.activate_query(target, 14, now=201))
        self.assertEqual("timeout", self.controller.state(201))

    def test_late_query_delivery_cannot_revive_expired_or_replaced_request(self):
        target = self.begin()
        self.controller.complete_a3(target, 0, 11, now=110)
        query = self.controller.activate_query(target, 13, now=120)
        self.assertEqual("timeout", self.controller.state(200))
        self.complete_valid_query(target, query, now=201)
        self.assertEqual("timeout", self.controller.state(201))
        _, newer = self.controller.begin(
            2000, self.calibration, tolerance=2, now=210, deadline=300, sequence=15,
        )
        self.controller.complete_a3(newer, 0, 16, now=220)
        self.assertIsNotNone(self.controller.activate_query(newer, 17, now=230))
        self.complete_valid_query(target, query, sequence=19, now=240)
        self.assertEqual("pending", self.controller.state(240))

    def test_in_flight_query_cannot_confirm_a_later_stop(self):
        for stop_sequence in (12, 13, 14, 15):
            with self.subTest(stop_sequence=stop_sequence):
                target = self.begin()
                self.controller.complete_a3(target, 0, 11, now=110)
                first = self.controller.activate_query(target, 12, now=120)
                stop = target.motion_stopped(stop_sequence)
                sample = first.response_copied(14, 4, 100)
                self.controller.complete_query(first, 0, sample, now=140, stop=stop, sequence=15)
                self.assertEqual("pending", self.controller.state(150))

                # The exact same pulse can qualify on a new post-stop query.
                later = self.controller.activate_query(target, 16, now=160)
                self.controller.complete_query(later, 0, later.response_copied(17, 4, 100),
                                               now=180, stop=stop, sequence=18)
                self.assertEqual("ready", self.controller.state(180))

    def test_native_return_values_are_not_stop_observations(self):
        for result in (0, 1, True, False):
            with self.subTest(result=result):
                target = self.begin()
                self.controller.complete_a3(target, 0, 11, now=110)
                query = self.controller.activate_query(target, 13, now=120)
                sample = query.response_copied(14, 4, 100)
                self.controller.complete_query(query, 0, sample, now=140, stop=result, sequence=15)
                self.assertEqual("pending", self.controller.state(150))

    def test_expiry_survives_clock_rollback_and_late_delivery(self):
        target = self.begin()
        self.controller.complete_a3(target, 0, 11, now=110)
        query = self.controller.activate_query(target, 13, now=120)
        self.complete_valid_query(target, query, now=140)
        self.assertEqual("ready", self.controller.state(199))
        self.assertEqual("timeout", self.controller.state(200))
        self.assertEqual("ready", self.controller.state(150))
        self.controller.observe_time(200)
        self.complete_valid_query(target, query, now=150)
        self.assertEqual("timeout", self.controller.state(150))
        self.assertIsNone(self.controller.activate_query(target, 16, now=160))
        self.begin(sequence=17)
        self.assertEqual("pending", self.controller.state(100))

    def test_retry_or_query_at_deadline_cannot_reopen_before_next_poll(self):
        for retry in (True, False):
            target = self.begin()
            if retry:
                action = self.controller.observe_a3_retry
            else:
                self.controller.complete_a3(target, 0, 11, now=110)
                action = self.controller.activate_query
            self.assertIsNone(action(target, 12, now=200))
            self.assertIsNone(action(target, 13, now=150))
            self.assertEqual("timeout", self.controller.state(151))

    def test_unextended_counter_wrap_requires_a_new_request(self):
        for base, earlier in ((100, 99), (0x3FFFFFFF, 0)):
            _, target = self.controller.begin(
                2000, self.calibration, tolerance=2, now=base,
                deadline=base + 100, sequence=10,
            )
            self.controller.complete_a3(target, 0, 11, now=base)
            query = self.controller.activate_query(target, 13, now=base)
            self.complete_valid_query(target, query, now=base)
            self.assertEqual("ready", self.controller.state(base))
            self.assertEqual("unavailable", self.controller.state(earlier))
            self.assertEqual("ready", self.controller.state(base))
            self.controller.observe_time(earlier)
            self.assertIsNone(self.controller.activate_query(target, 15, now=base + 1))
            self.assertEqual("unavailable", self.controller.state(base + 2))

    def test_all_single_query_event_orders(self):
        # Only the canonical order can confirm. Early events are never replayed.
        events = ("a3", "stop", "activate", "copy", "callback")
        ready = 0
        for order, count, a3_status, query_status in product(
                permutations(events), range(5), (0, 0x6C21), (0, 0x6CF0)):
            target = self.begin()
            stop = query = observation = None
            for sequence, event in enumerate(order, 11):
                if event == "a3":
                    self.controller.complete_a3(target, a3_status, sequence, now=sequence * 10)
                elif event == "stop":
                    stop = target.motion_stopped(sequence)
                elif event == "activate":
                    query = self.controller.activate_query(target, sequence, now=sequence * 10)
                elif event == "copy" and query is not None:
                    observation = query.response_copied(sequence, count, 100)
                elif event == "callback":
                    self.controller.complete_query(query, query_status, observation,
                                                   now=sequence * 10, stop=stop, sequence=sequence)
            state = self.controller.state(160)
            expected = "transfer_error" if a3_status else "pending"
            if order == events and count == 4 and not a3_status and not query_status:
                expected = "ready"
            self.assertEqual(expected, state, (order, count, a3_status, query_status))
            ready += state == "ready"
        self.assertEqual(1, ready)

    def test_unordered_sequence_or_clock_cannot_confirm_position(self):
        target = self.begin()
        for invalid in (float("nan"), float("inf"), None, True):
            with self.subTest(invalid=invalid):
                self.assertIsNone(self.controller.observe_a3_retry(target, invalid, now=110))
                self.controller.complete_a3(target, 0, invalid, now=110)
                self.assertIsNone(self.controller.activate_query(target, 10, now=110))
        self.controller.complete_a3(target, 0, 11, now=110)
        self.assertIsNone(self.controller.activate_query(target, float("nan"), now=120))
        self.assertIsNone(self.controller.activate_query(target, 12, now=float("nan")))
        query = self.controller.activate_query(target, 13, now=130)
        self.complete_valid_query(target, query, now=140)
        self.assertEqual("ready", self.controller.state(150))
        for invalid in (float("nan"), float("inf"), None, True):
            with self.subTest(invalid=invalid):
                self.assertEqual("unavailable", self.controller.state(invalid))


if __name__ == "__main__":
    unittest.main()
