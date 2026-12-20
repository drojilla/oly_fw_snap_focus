import unittest

from snap_focus_calibration import Observation, qualify
from snap_focus_controller import SnapFocusController


class SnapFocusControllerTests(unittest.TestCase):
    def setUp(self):
        self.controller = SnapFocusController()
        self.controller.observe_lens("fixture", "session-1")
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

    def complete_valid_query(self, target, query, sequence=14):
        observation = query.response_copied(sequence, 4, 100)
        self.controller.complete_query(
            query, 0, observation, stop=target.motion_stopped(sequence - 1),
        )

    def test_calibrated_request_reaches_ready_and_expires(self):
        target = self.begin()
        self.assertEqual("pending", self.controller.state(100))
        self.controller.complete_a3(target, 0, 11)
        query = self.controller.activate_query(target, 12, now=120)
        self.complete_valid_query(target, query)
        self.assertEqual("ready", self.controller.state(150))
        self.assertEqual("timeout", self.controller.state(200))
        self.assertIsNone(self.controller.activate_query(target, 15, now=200))

    def test_late_previous_request_cannot_unlock_current_request(self):
        previous_target = self.begin()
        self.controller.complete_a3(previous_target, 0, 11)
        previous_query = self.controller.activate_query(previous_target, 12, now=120)
        current = self.begin(sequence=15)

        self.complete_valid_query(previous_target, previous_query)
        self.controller.complete_a3(previous_target, 0, 16)
        self.assertEqual("pending", self.controller.state(150))
        self.assertIsNone(self.controller.activate_query(current, 17, now=150))
        self.controller.complete_a3(current, 0, 18)
        current_query = self.controller.activate_query(current, 19, now=150)
        self.complete_valid_query(current, current_query, sequence=21)
        self.assertEqual("ready", self.controller.state(150))

    def test_retry_rejects_late_callback_and_duplicate_success(self):
        target = self.begin()
        self.controller.complete_a3(target, 0, 11)
        first = self.controller.activate_query(target, 12, now=120)
        retry = self.controller.activate_query(target, 13, now=130)

        self.complete_valid_query(target, first, sequence=14)
        self.assertEqual("pending", self.controller.state(150))
        self.controller.complete_query(retry, 1, retry.response_copied(14, 4, 100))
        self.complete_valid_query(target, retry, sequence=15)
        self.assertEqual("pending", self.controller.state(150))

        next_query = self.controller.activate_query(target, 16, now=160)
        self.complete_valid_query(target, next_query, sequence=18)
        self.assertEqual("ready", self.controller.state(170))

    def test_a3_failure_and_lens_change_invalidate_request(self):
        target = self.begin()
        self.controller.complete_a3(target, 1, 11)
        self.controller.complete_a3(target, 0, 12)
        self.assertEqual("transfer_error", self.controller.state(150))
        self.assertIsNone(self.controller.activate_query(target, 13, now=150))

        self.controller.observe_lens("fixture", "session-2")
        self.assertEqual("off", self.controller.state(150))
        self.assertIsNone(self.controller.activate_query(target, 13, now=150))

    def test_uncalibrated_selection_clears_previous_ready_state(self):
        target = self.begin()
        self.controller.complete_a3(target, 0, 11)
        query = self.controller.activate_query(target, 12, now=120)
        self.complete_valid_query(target, query)

        with self.assertRaises(ValueError):
            self.controller.begin(
                None, self.calibration, tolerance=2, now=150,
                deadline=200, sequence=15,
            )
        self.assertEqual("off", self.controller.state(150))

    def test_external_focus_takeover_at_each_stage(self):
        # The adapter is assumed to call disable on confirmed AF or MF takeover.
        for stage in ("submitted", "transferred", "query", "ready"):
            with self.subTest(stage=stage):
                target = self.begin()
                query = None
                if stage != "submitted":
                    self.controller.complete_a3(target, 0, 11)
                if stage in ("query", "ready"):
                    query = self.controller.activate_query(target, 12, now=120)
                if stage == "ready":
                    self.complete_valid_query(target, query)
                    self.assertEqual("ready", self.controller.state(140))

                self.controller.disable()
                self.controller.complete_a3(target, 0, 15)
                if query is not None:
                    self.complete_valid_query(target, query, sequence=16)
                self.assertIsNone(self.controller.activate_query(target, 17, now=170))
                self.assertEqual("off", self.controller.state(180))

    def test_fresh_matching_position_without_stop_expires(self):
        target = self.begin()
        self.controller.complete_a3(target, 0, 11)
        for sequence in (12, 15, 18):
            query = self.controller.activate_query(target, sequence, now=sequence * 10)
            sample = query.response_copied(sequence + 1, 4, 100)
            self.controller.complete_query(query, 0, sample)
            self.assertEqual("pending", self.controller.state(sequence * 10 + 1))
        self.assertEqual("timeout", self.controller.state(200))
