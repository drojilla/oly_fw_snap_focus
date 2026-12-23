import unittest

from snap_focus_calibration import Calibration
from snap_focus_controller import SnapFocusController
from snap_focus_ui import DEFAULT_DISTANCE_MM, display_snap, encode_preference, restore_distance


class SnapFocusUITests(unittest.TestCase):
    def test_only_confirmed_focus_is_marked_ready(self):
        for state, status in (
            ("pending", "Focusing"), ("ready", "Ready"),
            ("unavailable", "Unavailable"), ("transfer_error", "Focus error"),
            ("timeout", "Timed out"), ("out_of_tolerance", "Out of tolerance"),
            ("future_state", "Unavailable"),
        ):
            with self.subTest(state=state):
                indicator = display_snap(2000, state)
                self.assertEqual("SNAP 2.0 m", indicator.label)
                self.assertEqual(status, indicator.status)
                self.assertEqual(state == "ready", indicator.confirmed)
        self.assertEqual("SNAP INF", display_snap(None, "pending").label)
        self.assertEqual("SNAP TEST INF", display_snap(None, "pending", source="SD").label)
        self.assertIsNone(display_snap(2000, "off"))

    def test_restored_preference_does_not_activate_snap(self):
        for distance in (300, 500, 1000, 2000, 3000, 5000, None):
            with self.subTest(distance=distance):
                record = encode_preference(distance)
                self.assertEqual({"version", "distance_mm"}, set(record))
                restored = restore_distance(record)
                self.assertEqual(distance, restored)
                self.assertIsNone(display_snap(restored, SnapFocusController().state(0)))

    def test_missing_or_incompatible_records_restore_default(self):
        for record in (
            None, {}, {"version": 2, "distance_mm": 300},
            {"version": True, "distance_mm": 300},
            {"version": 1, "distance_mm": 0},
            {"version": 1, "distance_mm": 300.0},
            {"version": 1, "distance_mm": 300, "ready": True},
            {"version": 1},
        ):
            with self.subTest(record=record):
                self.assertEqual(DEFAULT_DISTANCE_MM, restore_distance(record))
        for invalid in (295, 305, 495, 505, 1004, 1500, 2500, 3500):
            self.assertEqual(restore_distance({"version": 1, "distance_mm": invalid}), 2000)
            with self.assertRaises(ValueError):
                encode_preference(invalid)

    def test_in_flight_sample_never_turns_the_indicator_green(self):
        controller = SnapFocusController()
        controller.observe_lens("fixture", "session-1", available=1 << 3)
        controller.safety(0)
        controller.manual_clearance("session-1")
        _, target = controller.begin(
            2000, Calibration("fixture", 2000, 125, 0),
            tolerance=0, now=100, deadline=200, sequence=10,
        )
        controller.complete_a3(target, 0, 11, now=110)
        first = controller.activate_query(target, 12, now=120)
        stop = target.motion_stopped(13)
        controller.complete_query(first, 0, first.response_copied(14, 4, 125), now=140, stop=stop, sequence=15)
        pending = display_snap(2000, controller.state(150))
        self.assertEqual("Focusing", pending.status)
        self.assertFalse(pending.confirmed)
        later = controller.activate_query(target, 16, now=160)
        controller.complete_query(later, 0, later.response_copied(17, 4, 125), now=180, stop=stop, sequence=18)
        self.assertTrue(display_snap(2000, controller.state(180)).confirmed)

    def test_lens_session_change_hides_confirmed_indicator(self):
        controller = SnapFocusController()
        controller.observe_lens("fixture", "session-1", available=1 << 3)
        controller.safety(0)
        controller.manual_clearance("session-1")
        _, target = controller.begin(
            2000, Calibration("fixture", 2000, 125, 0),
            tolerance=0, now=100, deadline=200, sequence=10,
        )
        controller.complete_a3(target, 0, 11, now=105)
        query = controller.activate_query(target, 13, now=110)
        copied = query.response_copied(14, 4, 125)
        controller.complete_query(query, 0, copied, now=140, stop=target.motion_stopped(12), sequence=15)
        self.assertTrue(display_snap(2000, controller.state(150)).confirmed)
        self.assertEqual("Timed out", display_snap(2000, controller.state(200)).status)

        controller.observe_lens("fixture", "session-2", available=1 << 3)
        self.assertEqual("Unavailable", display_snap(2000, controller.state(210)).status)


if __name__ == "__main__":
    unittest.main()
