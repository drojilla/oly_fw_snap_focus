from dataclasses import replace
import unittest

from snap_focus_model import Feedback, LensSessions, Target, Transfer, readiness


class ReadinessTests(unittest.TestCase):
    def test_readiness_matrix(self):
        target = Target("lens-session-2", 4, 100, 2, 1000, 10)
        sample = Feedback("lens-session-2", 4, 100, 11, True, response_copy_confirmed=True)
        ack = target.transfer_completed(0)
        failure = replace(ack, status=0x6cf0)
        cases = [
            ("disabled", None, "lens-session-2", 900, ack, sample, "off"),
            ("removed", target, None, 900, ack, sample, "unavailable"),
            ("reattached", target, "lens-session-3", 900, ack, sample, "unavailable"),
            ("transfer failed", target, "lens-session-2", 900, failure, sample, "transfer_error"),
            ("timeout boundary", target, "lens-session-2", 1000, ack, sample, "timeout"),
            ("transfer pending", target, "lens-session-2", 900, None, sample, "pending"),
            ("stale success", target, "lens-session-2", 900, replace(ack, request_id=3), sample, "pending"),
            ("stale failure", target, "lens-session-2", 900, replace(failure, request_id=3), sample, "pending"),
            ("previous lens ack", target, "lens-session-2", 900, replace(ack, lens_session="lens-session-1"), sample, "pending"),
            ("transfer alone", target, "lens-session-2", 900, ack, None, "pending"),
            ("previous request", target, "lens-session-2", 900, ack, replace(sample, request_id=3), "pending"),
            ("previous lens", target, "lens-session-2", 900, ack, replace(sample, lens_session="lens-session-1"), "pending"),
            ("old sample", target, "lens-session-2", 900, ack, replace(sample, acquired_sequence=9), "pending"),
            ("equal sequence", target, "lens-session-2", 900, ack, replace(sample, acquired_sequence=10), "pending"),
            ("unknown sequence", target, "lens-session-2", 900, ack, replace(sample, acquired_sequence=None), "pending"),
            ("unknown position", target, "lens-session-2", 900, ack, replace(sample, position=None), "pending"),
            ("motor moving", target, "lens-session-2", 900, ack, replace(sample, stopped=False), "pending"),
            ("outside tolerance", target, "lens-session-2", 900, ack, replace(sample, position=103), "out_of_tolerance"),
            ("at tolerance", target, "lens-session-2", 900, ack, replace(sample, position=98), "ready"),
            ("at target", target, "lens-session-2", 900, ack, sample, "ready"),
        ]
        for label, request, lens, now, transfer, feedback, expected in cases:
            with self.subTest(label=label):
                self.assertEqual(expected, readiness(request, lens, now, transfer, feedback))

    def test_success_without_confirmed_response_copy_remains_pending(self):
        target = Target("lens-session-2", 4, 100, 2, 1000, 10)
        transfer = target.transfer_completed(0)
        sample = Feedback(target.lens_session, target.request_id, 100, 11, True)

        self.assertEqual("pending", readiness(target, target.lens_session, 900, transfer, sample))
        self.assertEqual("timeout", readiness(target, target.lens_session, 1000, transfer, sample))
        confirmed = replace(sample, response_copy_confirmed=True)
        self.assertEqual("ready", readiness(target, target.lens_session, 900, transfer, confirmed))

    def test_rejects_negative_tolerance(self):
        with self.assertRaises(ValueError):
            Target("lens-session-2", 4, 100, -1, 1000, 10)


class LensSessionTests(unittest.TestCase):
    def test_reconnect_invalidates_target_even_with_identical_descriptor(self):
        sessions = LensSessions()
        original = sessions.observe("same lens and descriptor")
        target = Target(original, 4, 100, 2, 1000, 10)
        stale = Feedback(original, 4, 100, 11, True, response_copy_confirmed=True)
        self.assertEqual(original, sessions.observe("same lens and descriptor"))
        sessions.invalidate()
        self.assertIsNone(sessions.observe(None))
        current = sessions.observe("same lens and descriptor")
        self.assertNotEqual(original, current)
        self.assertEqual("unavailable", readiness(target, current, 900, Transfer(original, 4, 0), stale))


class CallbackContextTests(unittest.TestCase):
    def test_late_callback_keeps_original_target_after_new_submission(self):
        original = Target("lens-session-2", 4, 100, 2, 1000, 10)
        late_callback = original.transfer_completed
        active = replace(original, request_id=5)
        sample = Feedback(active.lens_session, active.request_id, 100, 11, True, response_copy_confirmed=True)
        self.assertEqual("pending", readiness(active, active.lens_session, 900,
                                              late_callback(0), sample))
        self.assertEqual("ready", readiness(active, active.lens_session, 900,
                                            active.transfer_completed(0), sample))


class PositionQueryTests(unittest.TestCase):
    def test_retry_rejects_previous_query_copy_even_with_same_position(self):
        target = Target("lens-session-2", 4, 100, 2, 1000, 10)
        transfer = target.transfer_completed(0)
        first = target.bind_query(transfer, 11)
        retry = target.bind_query(transfer, 12)
        previous_copy = first.response_copied(13, 4, 100)
        self.assertIsNotNone(previous_copy)
        self.assertIsNone(retry.complete(0, previous_copy, stopped=True))
        self.assertIsNone(retry.response_copied(13, 0, 100))

        current_copy = retry.response_copied(14, 4, 100)
        self.assertIsNone(retry.complete(1, current_copy, stopped=True))
        feedback = retry.complete(0, current_copy, stopped=True)
        self.assertEqual("ready", readiness(target, target.lens_session, 900, transfer, feedback))

    def test_query_rejects_wrong_a3_and_copy_before_activation(self):
        target = Target("lens-session-2", 4, 100, 2, 1000, 10)
        transfer = target.transfer_completed(0)
        for invalid in (replace(transfer, request_id=3), replace(transfer, status=1)):
            with self.subTest(transfer=invalid), self.assertRaises(ValueError):
                target.bind_query(invalid, 12)
        with self.assertRaises(ValueError):
            target.bind_query(transfer, 10)
        query = target.bind_query(transfer, 12)
        self.assertIsNone(query.response_copied(11, 4, 100))
