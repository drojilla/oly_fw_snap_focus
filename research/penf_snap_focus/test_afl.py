"""Escaped focus requests outrank even perfect feedback on the same tick."""

import unittest

from snap_focus_calibration import Calibration
from snap_focus_controller import SnapFocusController
from snap_focus_model import readiness
from test_focus_timing import delivery, event, exposure, parse, replay, snapshot, submit, timed_attempts


class Withdrawal(unittest.TestCase):
    def test_retired_selection_cannot_confirm_or_retry(self):
        controller = SnapFocusController()
        controller.observe_lens("fixture", "one", available=1 << 3)
        controller.safety(0)
        controller.manual_clearance("one")
        profile = Calibration("fixture", 2000, 100, 1)

        def start():
            return controller.begin(2000, profile, tolerance=1, now=1, deadline=100, sequence=1)[1]

        first = start()
        controller.focus_takeover()
        self.assertIsNone(controller.observe_a3_retry(first, 2, now=2))
        controller.manual_clearance("one")
        with self.assertRaises(ValueError):
            start()
        controller.focus_reconciled()
        with self.assertRaises(ValueError):
            start()
        controller.manual_clearance("one")
        target = start()
        controller.complete_a3(target, 0, 2, now=2)
        stop = controller.observe_stop(target, 3, now=3)
        query = controller.activate_query(target, 4, now=4)
        sample = query.response_copied(5, 4, 100)
        controller.complete_query(query, 0, sample, now=6, stop=stop, sequence=6)
        self.assertEqual(controller.state(6), "ready")
        controller.focus_takeover()
        controller.complete_query(query, 0, sample, now=7, stop=stop, sequence=7)
        self.assertEqual(controller.state(7), "unavailable")
        self.assertEqual(readiness(target, "one", 7, target.transfer_completed(0, 2),
                                   query.complete(0, sample, stop=stop)), "unavailable")

    def test_release_or_elapsed_time_cannot_revive_snapshot(self):
        for seq in (106, 201):
            with self.subTest(seq=seq):
                edges = [exposure(47), event("afl_on", seq, tick=47)]
                session = parse([submit(), *delivery(), *sorted(edges, key=lambda e: int(e["sequence"])),
                                 exposure(48, seq=202, shot="later")])
                self.assertEqual(snapshot(session)[0], "invalidated_request")
                self.assertEqual(replay(session), {"s": "unavailable", "later": "unavailable"})
                self.assertEqual(timed_attempts(session)[0]["cutoff"], "afl_on")

    def test_timed_recovery_needs_new_clearance_and_request(self):
        for clear in (False, True):
            session = parse([event("afl_on", 1, tick=35),
                             *([event("focus_clear", 2, tick=36)] if clear else []),
                             submit(seq=3), *delivery(), exposure(47)])
            self.assertEqual(replay(session)["s"], "ready" if clear else "unavailable")
            self.assertEqual(snapshot(session)[0], None if clear else "invalidated_request")

    def test_timing_report_excludes_shot_when_same_tick_warning_arrives_late(self):
        session = parse([submit(), *delivery(), exposure(47), event("afl_on", 201, tick=47)])
        row, = timed_attempts(session)
        self.assertEqual(row["shots"], [])
        self.assertEqual(row["post_cutoff_events"], 1)

    def test_invalid_submit_stays_retired_after_clearance(self):
        session = parse([event("afl_on", 1, tick=35), submit(seq=2),
                         event("focus_clear", 3, tick=42), *delivery(), exposure(49)])
        self.assertEqual(snapshot(session)[0], "invalidated_request")
        self.assertEqual(replay(session)["s"], "unavailable")
        row, = timed_attempts(session)
        self.assertEqual((row["shots"], row["cutoff"]), ([], "afl_on"))


if __name__ == "__main__":
    unittest.main()
