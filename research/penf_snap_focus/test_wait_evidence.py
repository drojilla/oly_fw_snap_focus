"""Replay stock wait observations against a synthetic Snap Focus session."""

from itertools import product
import json
from pathlib import Path
import unittest

from check_focus_landmarks import MAIN_SHA256
from snap_focus_calibration import Calibration, LensProfile, PRESETS_MM
from snap_focus_session import FN1_PRESS, SnapFocusSession


FIXTURE = (LensProfile("fixture", tuple(Calibration("fixture", mm, 100, 0) for mm in PRESETS_MM)),)


SOURCES = ("D1 active", "D1 inhibited", "D1 clear", "cancel")


def start_request():
    """Supply synthetic lens identity, calibration, A3 success and event order."""
    session = SnapFocusSession("S-AF", assigned=True)
    lens = session.observe_lens("fixture", FIXTURE)
    session.controller.safety(0)
    session.manual_switch(lens, 1, False)
    _, target = session.key_event(
        FN1_PRESS, now=2, deadline=20, sequence=2, generation=2,
        calibration=Calibration("fixture", 2000, 100, 0), tolerance=0,
    )
    session.controller.complete_a3(target, 0, 3, now=3)
    return session, target


class WaitEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        report = json.loads(Path(__file__).with_name("focus-native-results.json").read_bytes())
        cls.reentries = report["wait_reentries"]
        cls.staggered = report["wait_staggered"]

    def test_repeated_registrations_share_a_single_update(self):
        expected = product((1, 2), (2, 8), (("0x0",), ("0xffffffff", "0xffffffff")), SOURCES)
        actual = [(r["check"], r["registrations"], tuple(r["kernel_results_per_wait"]), r["source"])
                  for r in self.reentries]
        self.assertCountEqual(actual, expected)
        for row in self.reentries:
            with self.subTest(case=row["inputs_sha256"]):
                self.assertEqual(MAIN_SHA256, row["firmware_sha256"])
                self.assertEqual(1, row["distinct_slots"])
                self.assertEqual(row["registrations"], row["signals"])
                self.assertEqual(row["signals"] - 1, row["waits_without_delivery"])
                self.assertEqual(0, row["queued"])
                self.assertEqual(100, row["pulse"])
                if row["source"] in ("D1 inhibited", "D1 clear"):
                    self.assertEqual(("return", 0), (row["next_step"], row["result"]))
                else:
                    self.assertEqual("wait_again", row["next_step"])

    def test_display_requires_both_a_qualified_stop_and_a_fresh_copy(self):
        for row, independent in product(self.reentries, (False, True)):
            if row["source"] not in ("D1 inhibited", "D1 clear"):
                continue
            with self.subTest(case=row["inputs_sha256"], independent=independent):
                session, target = start_request()
                stop = target.motion_stopped(4) if independent else row["result"]
                query = session.controller.activate_query(target, 5, now=5)
                copy = query.response_copied(6, row["inputs"]["copied"], row["pulse"])
                session.controller.complete_query(query, 0, copy, now=7, stop=stop, sequence=7)
                ready = independent and row["source"] == "D1 clear"
                display = session.display(7)
                self.assertEqual(ready, display.confirmed)
                self.assertEqual("Ready" if ready else "Focusing", display.status)
                self.assertEqual("Timed out", session.display(20).status)

    def test_zero_counter_can_precede_a_second_delivery(self):
        expected = product((1, 2), ("callback", "signal"), SOURCES)
        actual = [(r["first"]["check"], r["phase"], r["source"]) for r in self.staggered]
        self.assertCountEqual(actual, expected)
        for row in self.staggered:
            with self.subTest(case=row["inputs_sha256"]):
                self.assertEqual(MAIN_SHA256, row["firmware_sha256"])
                self.assertEqual(0, row["counter_between"])
                self.assertEqual("0x6184d8a0", row["pending_head"])
                self.assertEqual("wait_again", row["first"]["next_step"])
                self.assertEqual(3 - row["first"]["check"], row["second"]["check"])
                self.assertEqual(row["first_signal"], row["signal"])
                returned = row["source"] in ("D1 inhibited", "D1 clear")
                self.assertEqual("return" if returned else "wait_again", row["second"]["next_step"])
                self.assertEqual("0x6413" if row["source"] == "cancel" else "0x0", row["status"])


if __name__ == "__main__":
    unittest.main()
