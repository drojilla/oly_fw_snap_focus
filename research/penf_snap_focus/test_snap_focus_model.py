from dataclasses import replace
import unittest

from snap_focus_calibration import Calibration
from snap_focus_model import (
    Feedback, LensSessions, Target, Transfer, encode_a3_distance, prepare_a3, readiness,
)


class ReadinessTests(unittest.TestCase):
    def test_boolean_stop_without_ordered_evidence_cannot_confirm(self):
        target = Target("lens", 1, 100, 1, 100, 2)
        sample = Feedback("lens", 1, 100, 6, True, response_copy_confirmed=True)
        self.assertEqual(readiness(target, "lens", 8, target.transfer_completed(0, 4), sample), "pending")

    def test_readiness_matrix(self):
        target = Target("lens-session-2", 4, 100, 2, 1000, 10)
        sample = Feedback("lens-session-2", 4, 100, 14, True, response_copy_confirmed=True,
                          stop_sequence=12, activation_sequence=13)
        ack = target.transfer_completed(0, 11)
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
        transfer = target.transfer_completed(0, 11)
        sample = Feedback(target.lens_session, target.request_id, 100, 14, True,
                          stop_sequence=12, activation_sequence=13)

        self.assertEqual("pending", readiness(target, target.lens_session, 900, transfer, sample))
        self.assertEqual("timeout", readiness(target, target.lens_session, 1000, transfer, sample))
        confirmed = replace(sample, response_copy_confirmed=True)
        self.assertEqual("ready", readiness(target, target.lens_session, 900, transfer, confirmed))

    def test_rejects_negative_tolerance(self):
        with self.assertRaises(ValueError):
            Target("lens-session-2", 4, 100, -1, 1000, 10)

    def test_invalid_pulses_cannot_match_even_with_wide_tolerance(self):
        target = Target("fixture", 4, 100, 65535, 1000, 10)
        ack = target.transfer_completed(0, 11)
        query = target.bind_query(ack, 13)
        for pulse in (None, float("nan"), float("inf"), -1, 65536, True, 100.0, "100"):
            with self.subTest(pulse=pulse):
                self.assertIsNone(query.response_copied(14, 4, pulse))
                sample = Feedback("fixture", 4, pulse, 14, True, response_copy_confirmed=True,
                                  stop_sequence=12, activation_sequence=13)
                self.assertEqual("pending", readiness(target, "fixture", 900, ack, sample))
                with self.assertRaises(ValueError):
                    replace(target, position=pulse)
        for pulse in (0, 65535):
            self.assertIsNotNone(query.response_copied(14, 4, pulse))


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
        sample = Feedback(active.lens_session, active.request_id, 100, 14, True,
                          response_copy_confirmed=True, stop_sequence=12, activation_sequence=13)
        self.assertEqual("pending", readiness(active, active.lens_session, 900,
                                              late_callback(0, 11), sample))
        self.assertEqual("ready", readiness(active, active.lens_session, 900,
                                            active.transfer_completed(0, 11), sample))


class PositionQueryTests(unittest.TestCase):
    def test_only_a_stop_strictly_between_ack_and_query_confirms(self):
        target = Target("lens", 1, 100, 1, 100, 2)
        ack = target.transfer_completed(0, 4)
        query = target.bind_query(ack, 6)
        copy = query.response_copied(7, 4, 100)
        for seq in (2, 3, 4, 5, 6, 7):
            with self.subTest(seq=seq):
                feedback = query.complete(0, copy, stop=target.motion_stopped(seq))
                self.assertEqual(feedback.stopped, seq == 5)
                self.assertEqual(readiness(target, "lens", 8, ack, feedback),
                                 "ready" if seq == 5 else "pending")

    def test_unordered_copy_and_non_integer_status_are_not_evidence(self):
        target = Target("fixture", 4, 100, 2, 1000, 10)
        query = target.bind_query(target.transfer_completed(0, 11), 13)
        for sequence in (13, float("nan"), float("inf"), 14.0, None):
            self.assertIsNone(query.response_copied(sequence, 4, 100))
        self.assertIsNone(query.response_copied(14, 4.0, 100))
        sample = query.response_copied(14, 4, 100)
        stop = target.motion_stopped(12)
        for status in (False, 0.0, None, "0"):
            with self.subTest(status=status):
                with self.assertRaises(ValueError):
                    target.bind_query(target.transfer_completed(status, 11), 13)
                self.assertIsNone(query.complete(status, sample, stop=stop))

    def test_retry_rejects_previous_query_copy_even_with_same_position(self):
        target = Target("lens-session-2", 4, 100, 2, 1000, 10)
        transfer = target.transfer_completed(0, 11)
        first = target.bind_query(transfer, 12)
        retry = target.bind_query(transfer, 13)
        previous_copy = first.response_copied(13, 4, 100)
        self.assertIsNotNone(previous_copy)
        self.assertIsNone(retry.complete(0, previous_copy, stop=target.motion_stopped(12)))
        self.assertIsNone(retry.response_copied(13, 0, 100))

        current_copy = retry.response_copied(14, 4, 100)
        self.assertIsNone(retry.complete(1, current_copy, stop=target.motion_stopped(12)))
        feedback = retry.complete(0, current_copy, stop=target.motion_stopped(12))
        self.assertEqual("ready", readiness(target, target.lens_session, 900, transfer, feedback))

    def test_query_rejects_wrong_a3_and_copy_before_activation(self):
        target = Target("lens-session-2", 4, 100, 2, 1000, 10)
        transfer = target.transfer_completed(0, 11)
        for invalid in (replace(transfer, request_id=3), replace(transfer, status=1),
                        replace(transfer, completed_sequence=None)):
            with self.subTest(transfer=invalid), self.assertRaises(ValueError):
                target.bind_query(invalid, 12)
        with self.assertRaises(ValueError):
            target.bind_query(transfer, 11)
        query = target.bind_query(transfer, 12)
        self.assertIsNone(query.response_copied(11, 4, 100))


    def test_ready_requires_its_own_stop_observed_before_the_sample(self):
        target = Target("lens-session-2", 4, 100, 2, 1000, 10)
        transfer = target.transfer_completed(0, 11)
        query = target.bind_query(transfer, 13)
        copied = query.response_copied(14, 4, 100)
        other_target = replace(target, request_id=3)
        for stop in (None, other_target.motion_stopped(12),
                     target.motion_stopped(10), target.motion_stopped(15)):
            with self.subTest(stop=stop):
                feedback = query.complete(0, copied, stop=stop)
                self.assertEqual("pending", readiness(target, target.lens_session, 900, transfer, feedback))
        feedback = query.complete(0, copied, stop=target.motion_stopped(12))
        self.assertEqual("ready", readiness(target, target.lens_session, 900, transfer, feedback))


class A3DistanceTests(unittest.TestCase):
    def test_encodes_presets_and_largest_finite_value(self):
        for distance, expected in ((300, 0x003C), (500, 0x0064), (1000, 0x00C8), (2000, 0x0190),
                                   (3000, 0x0258), (5000, 0x03E8), (327670, 0xFFFE), (None, 0xFFFF)):
            with self.subTest(distance=distance):
                self.assertEqual(expected, encode_a3_distance(distance))

    def test_rejects_truncation_wrap_and_implicit_infinity(self):
        for distance in (-6, -1, 0, 1004, 327675, 327680, 1000.0, float("inf"), float("nan"), True):
            with self.subTest(distance=distance), self.assertRaises(ValueError):
                encode_a3_distance(distance)


class A3PreparationTests(unittest.TestCase):
    def prepare(self, calibration, **overrides):
        arguments = dict(lens_id="fixture", lens_session="session-1", request_id=4,
                         distance_mm=300, tolerance=3, now=100, deadline=200,
                         submitted_sequence=10)
        arguments.update(overrides)
        return prepare_a3(calibration=calibration, **arguments)

    def test_tolerance_is_an_unsigned_16_bit_pulse_count(self):
        calibration = Calibration("fixture", 300, 120, 1)
        for value in (0, 65535):
            _, target = self.prepare(calibration, tolerance=value)
            self.assertEqual(target.tolerance, 1)
        self.assertEqual(replace(target, tolerance=0).tolerance, 1)
        for value in (-1, 65536, 0xFFFFFFFF, 1 << 32, False, 1.0, float("inf"), None):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.prepare(calibration, tolerance=value)
                with self.assertRaises(ValueError):
                    replace(target, tolerance=value)

    def test_caller_cannot_widen_the_calibrated_window(self):
        encoded, target = self.prepare(Calibration("fixture", 300, 120, 1))
        self.assertEqual(0x003C, encoded)
        self.assertEqual(Target("session-1", 4, 120, 1, 200, 10), target)
        transfer = target.transfer_completed(0, 11)
        query = target.bind_query(transfer, 13)
        observation = query.response_copied(14, 4, 120)
        feedback = query.complete(0, observation, stop=target.motion_stopped(12))
        self.assertEqual("ready", readiness(target, "session-1", 150, transfer, feedback))
        self.assertEqual("unavailable", readiness(target, "session-2", 150, transfer, feedback))
        self.assertEqual("timeout", readiness(target, "session-1", 200, transfer, feedback))

        encoded, _ = self.prepare(Calibration("fixture", None, 160, 1), distance_mm=None)
        self.assertEqual(0xFFFF, encoded)

    def test_rejects_missing_or_mismatched_calibration_and_expired_requests(self):
        calibration = Calibration("fixture", 300, 120, 1)
        cases = (
            (None, {}), (calibration, {"lens_id": "other"}),
            (replace(calibration, lens_id=" "), {"lens_id": " "}),
            (calibration, {"lens_session": "\t"}),
            (replace(calibration, preset_mm=300.0), {}),
            (replace(calibration, observed_deviation=float("nan")), {}),
            (replace(calibration, observed_deviation=-1), {}),
            (replace(calibration, observed_deviation=True), {}),
            (calibration, {"lens_session": None}), (calibration, {"distance_mm": None}),
            (calibration, {"deadline": 100}), (calibration, {"tolerance": -1}),
            (calibration, {"deadline": float("inf")}), (calibration, {"now": float("nan")}),
            (calibration, {"submitted_sequence": float("nan")}),
            (replace(calibration, nominal_pulse=float("nan")), {}),
        )
        for record, overrides in cases:
            with self.subTest(record=record, overrides=overrides), self.assertRaises(ValueError):
                self.prepare(record, **overrides)


if __name__ == "__main__":
    unittest.main()
