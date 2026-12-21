"""Input-free checks on the saved PEN-F E122 3101 switch observations."""

from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from test_snap_focus_session import confirm, mounted


MF, ON, OFF = 0x02021519, 0x02001516, 0x02011516
DIGEST = "5fd18c02f65a1c3d61c1dd83891eb2a53ee47be6c4ae6b6c1801d3f5fd5f12c3"


class DeferredSwitchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = (HERE / "evidence.json").read_bytes()
        if sha256(raw).hexdigest() != DIGEST:
            raise ValueError("Unexpected deferred switch report")
        cls.report = json.loads(raw)

    def test_identity_and_scope(self):
        manifest = json.loads((HERE.parent / "firmware-decode-manifest.json").read_bytes())
        engine = json.loads((HERE.parent / "penf-build-verified.json").read_bytes())
        self.assertEqual(self.report["firmware_sha256"], manifest["blocks"][0]["decoded_sha256"])
        self.assertEqual(self.report["engine_sha256"], engine["sha256"]["toolchains/mn103-gnu-build/penf-mn103"])
        self.assertEqual(len(self.report["windows"]), 15)
        for window in self.report["windows"]:
            self.assertLess(int(window["start"], 16), int(window["end"], 16))
            self.assertRegex(window["sha256"], r"^[0-9a-f]{64}$")
        total = sum(len(self.report[k]) for k in ("storage", "histories", "order", "wake", "timers"))
        total += sum(row["rotations"] for row in self.report["capacity"])
        total += len(self.report["timers"][0]["software_queue"])
        self.assertEqual(total, 291)

    def test_storage_parity_and_opposite_af_events(self):
        rows = self.report["storage"]
        expected = set(product((0, ON, OFF), (0, MF), ("mf", "on", "off"), ((1, 0), (2, 0), (0, 1))))
        for row in rows:
            af, mf, event = row["af"], row["mf"], row["event"]
            expected.remove((af, mf, event, (row["gate"], row["option"])))
            if event == "mf":
                mf ^= MF
            elif event == "on":
                af = 0 if af == OFF else ON
            else:
                af = 0 if af == ON else OFF
            self.assertEqual(row["after"], [af, mf, int(bool(af)) + int(bool(mf))])
        self.assertFalse(expected)

    def test_all_three_update_histories_and_levels(self):
        histories = set(product((0, 1), repeat=4))
        for row in self.report["histories"]:
            initial = previous = row["initial"]
            histories.remove((initial, *(step["level"] for step in row["history"])))
            for step in row["history"]:
                self.assertEqual(step["published"], previous != step["level"])
                self.assertEqual(step["count"], initial ^ step["level"])
                previous = step["level"]
            delivery = row["delivery"]
            self.assertEqual(delivery["count"], 0)
            self.assertEqual(delivery["option"], int(previous != initial))
            self.assertEqual(delivery["first"], dict(event=MF, argument=1 - previous)
                             if previous != initial else None)
        self.assertFalse(histories)

    def test_end_level_alone_misses_manual_takeover_in_the_model(self):
        # Treat each synthetic level as independently confirmed for the first model only.
        missed = []
        for row in self.report["histories"]:
            if row["initial"] or row["delivery"]["first"] is not None:
                continue
            all_levels, final_only = mounted(), mounted()
            confirm(all_levels)
            confirm(final_only)
            levels = [step["level"] for step in row["history"]]
            for i, level in enumerate(levels, 8):
                all_levels.manual_switch(all_levels.session, i, bool(level))
            final_only.manual_switch(final_only.session, 10, bool(levels[-1]))
            self.assertEqual(final_only.controller.state(11), "ready")
            if all_levels.controller.state(11) != "ready":
                self.assertEqual(all_levels.mode, "S-AF")
                missed.append(tuple(levels))
        self.assertCountEqual(missed, [(0, 1, 0), (1, 0, 0), (1, 1, 0)])

    def test_drain_order_and_level_at_consumption(self):
        rows = self.report["order"]
        self.assertEqual(len(rows), 8)
        for row in rows:
            result = row["delivery"]
            self.assertEqual([(p["handler"], p["slot"]) for p in result["puts"]], [("af", 31), ("mf", 0)])
            self.assertEqual(result["indices"], [1, 31])
            self.assertEqual(result["af_after"], int("on" in row["order"]))
            expected_on = bool(result["af_after"]) != result["change"]
            self.assertEqual(result["first"], dict(event=ON if expected_on else OFF))

    def test_queue_collision_moves_index_and_consumes_pending_entry(self):
        outcomes = {
            (0, False): ([0], 1, MF), (0, True): ([0, 0], 2, ON),
            (30, False): ([0], 31, ON), (30, True): ([0, 1], 0, None),
            (31, False): ([1], 0, None), (31, True): ([1, 0], 1, MF),
        }
        for row in self.report["capacity"]:
            self.assertEqual(row["rotations"], 32)
            self.assertRegex(row["trials_sha256"], r"^[0-9a-f]{64}$")
            returns, write, event = outcomes.pop((row["occupancy"], row["with_af"]))
            result = row["example"]
            self.assertEqual(result["indices"], [write, 0])
            self.assertEqual([p["returned"] for p in result["puts"]], returns)
            self.assertEqual([int(p["collision"]) for p in result["puts"]], returns)
            self.assertEqual(result["count"], 0)
            self.assertEqual((result["first"] or {}).get("event"), event)
        self.assertFalse(outcomes)

    def test_capacity_controls_mark_slots_and_reject_a_wrong_first_trial(self):
        import probe
        for row in self.report["capacity"]:
            occupancy, af = row["occupancy"], row["with_af"]
            trial = row["example"]
            probe.check_rotation(trial, occupancy, af, 0)
            for bad in (dict(indices=[1, 1]), dict(puts=[]), dict(first=dict(event=OFF))):
                with self.assertRaises(AssertionError):
                    probe.check_rotation(dict(trial, **bad), occupancy, af, 0)
            for read in range(32):
                write = (read + occupancy) % 32
                queue = probe.marked_queue(write, read)
                self.assertEqual(len(queue), 260)
                slots = [queue[4 + i * 8:12 + i * 8] for i in range(32)]
                self.assertEqual(len(set(slots)), 32)
                self.assertNotEqual(slots[write], probe.word(probe.AF_HANDLER) + probe.word(probe.AF_LEVEL))
                if occupancy:
                    self.assertEqual(slots[read], probe.word(probe.AF_HANDLER) + probe.word(probe.AF_LEVEL))

    def test_mf_consumer_rejects_an_inconsistent_queue_address(self):
        import probe
        from unittest.mock import patch
        queue = (probe.half(1) + probe.half(0) + probe.word(probe.MF_HANDLER)
                 + probe.word(probe.AF_LEVEL) + bytes(31 * 8))
        result = dict(registers=dict(pc=0x6019BA34, a0=probe.MF_LEVEL, d0=MF, d1=0))
        with (patch.object(probe, "code"), patch.object(probe, "image_region"),
              patch.object(probe, "checked", return_value=result),
              patch.object(probe, "capture", return_value=queue), self.assertRaises(AssertionError)):
            probe.worker(queue, 1, 1)

    def test_wake_status_does_not_determine_slot_contents(self):
        combinations = set(product((1, 2), (False, True), (0, 1), (0, 1)))
        for row in self.report["wake"]:
            put, = row["puts"]
            combinations.remove((row["gate"], row["change"], row["context"], put["wake_result"]))
            self.assertFalse(put["collision"])
            self.assertEqual(put["returned"], put["wake_result"])
            self.assertEqual(row["indices"], [1, 0])
            self.assertEqual(row["first"], dict(event=MF, argument=int(row["change"])))
        self.assertFalse(combinations)

    def test_expiry_and_exhaustion_share_the_same_next_update(self):
        free, full = self.report["timers"]
        self.assertEqual((free["occupied"], full["occupied"]), (0, 32))
        self.assertEqual((free["registration"]["handle"], full["registration"]["handle"]), (257, 0))
        self.assertEqual(free["next_update"], full["next_update"])
        next_update = full["next_update"]
        self.assertEqual((next_update["count"], next_update["option"], next_update["puts"]), (1, 1, []))
        self.assertNotIn("expiry", full)
        expiry = free["expiry"]
        self.assertEqual((expiry["scans"], expiry["callback"], expiry["scheduled"], expiry["boundary"]),
                         (51, "0x6015e431", "0x6015e447", "0x60080530"))
        self.assertEqual(len(free["later"]), 6)
        for case in free["later"]:
            after, waiting = case["delivery"], case["pending"]
            self.assertEqual(len(after["puts"]), waiting)
            self.assertEqual(after["count"], 0)
            self.assertEqual(after["option"], int(waiting and after["gate"] != 0))

    def test_timer_event_can_be_rejected_before_switch_delivery(self):
        free, full = self.report["timers"]
        self.assertNotIn("software_queue", full)
        empty, busy, rejected = free["software_queue"]
        self.assertEqual([row["occupancy"] for row in (empty, busy, rejected)], [0, 30, 31])
        for case in (empty, busy):
            self.assertEqual(case["insertion_status"], 0)
            self.assertEqual(case["exit"], "0x600806a8")
            delivery = case["delivery"]
            self.assertEqual(delivery["boundary"], "0x60080741")
            self.assertEqual((delivery["count"], delivery["option"]), (0, 0))
            self.assertEqual(delivery["first"], dict(event=MF, argument=0))
        self.assertEqual(rejected["insertion_status"], 1)
        self.assertNotIn("delivery", rejected)
        self.assertNotIn("exit", rejected)


if __name__ == "__main__":
    unittest.main()
