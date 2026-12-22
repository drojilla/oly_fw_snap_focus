"""Replay D1/AD read boundaries, callback controls and Live View updates."""

from collections import Counter
from itertools import product
import json
from pathlib import Path
import struct
import unittest

from check_focus_landmarks import MAIN_SHA256
from snap_focus_calibration import Calibration
from snap_focus_controller import SnapFocusController


class D1EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        report = json.loads(Path(__file__).with_name("focus-native-results.json").read_bytes())
        cls.boundaries = report["d1_read_boundaries"]
        cls.transfers = report["d1_length_register"]
        cls.controls = report["d1_callback_counts"]
        cls.orders = report["d1_lv_order"]
        cls.histories = report["d1_lv_history"]
        cls.rechecks = report["d1_recheck"]

    def test_unmapped_reads_stop_before_the_next_byte(self):
        self.assertCountEqual([row["available"] for row in self.boundaries], range(4))
        for row in self.boundaries:
            count = row["available"]
            self.assertEqual(MAIN_SHA256, row["firmware_sha256"])
            self.assertEqual((row["pc"], row["address"], row["access"]),
                             ("0x6017de71", hex(0x9BB000D8 + count), "read"))
            self.assertEqual((row["reported"], row["copied"]), (4, count))
            self.assertEqual(row["buffer"], row["offered"][:2 * count] + row["previous"][2 * count:])
            self.assertNotIn("callback_status", row)

    def test_register_length_does_not_determine_d1_copy(self):
        cases = [(r["irq"]["register_count"], r["irq"]["copied"]) for r in self.transfers]
        self.assertCountEqual(cases, product(range(5), (0, 4)))
        for row in self.transfers:
            copied = row["irq"]["copied"]
            self.assertEqual(MAIN_SHA256, row["irq"]["firmware_sha256"])
            self.assertEqual((row["irq"]["reported"], row["upper_count"]), (4, 4))
            self.assertEqual((row["callback_status"], row["valid"]), (0, 1))
            self.assertEqual(row["buffer"], row["offered" if copied else "previous"])
            self.assertEqual(row["pulse"], 637 if copied else 352)

    def test_synthetic_prefix_and_count_are_independent(self):
        cases = [(r["upper_count"], r["synthetic_prefix"]) for r in self.controls]
        self.assertCountEqual(cases, product(range(5), repeat=2))
        for row in self.controls:
            prefix = row["synthetic_prefix"]
            self.assertEqual(row["pulse"], (352, 381, 637, 637, 637)[prefix])
            self.assertEqual(row["marker"], 0x48 if prefix >= 3 else 0x47)
            self.assertEqual(row["state"], "0x183" if prefix == 4 else "0x181")
            self.assertEqual(row["returns"], [None, None] if prefix == 4 else [0, 0])
            self.assertEqual((row["callback_status"], row["valid"]), (0, 1))

    def test_matching_pulse_needs_consistent_copy_and_independent_stop(self):
        ready = 0
        for row, stopped in product(self.transfers + self.controls, (False, True)):
            # The prefix length is an assumed copy count only for the synthetic controls.
            copied = row["irq"]["copied"] if "irq" in row else row["synthetic_prefix"]
            pulse = row["pulse"]
            controller = SnapFocusController()
            controller.observe_lens("fixture", "session", available=1 << 3)
            controller.safety(0)
            controller.manual_clearance("session")
            _, target = controller.begin(
                2000, Calibration("fixture", 2000, pulse, 0), tolerance=0,
                now=0, deadline=100, sequence=1,
            )
            controller.complete_a3(target, 0, 2, now=5)
            query = controller.activate_query(target, 4, now=10)
            sample = query.response_copied(5, copied, pulse, upper_count=row["upper_count"],
                                           reply=bytes.fromhex(row["buffer"]))
            stop = target.motion_stopped(3) if stopped else None
            controller.complete_query(query, row["callback_status"], sample, now=20, stop=stop, sequence=6)
            expected = stopped and copied == row["upper_count"] == 4
            self.assertEqual(controller.state(20), "ready" if expected else "pending")
            self.assertEqual(controller.state(100), "timeout")
            ready += expected
        self.assertEqual(ready, 6)

    def test_raw_reply_is_little_endian_and_cannot_override_a_conflict(self):
        controller = SnapFocusController()
        controller.observe_lens("fixture", "session", available=1 << 3)
        controller.safety(0)
        controller.manual_clearance("session")
        _, target = controller.begin(
            2000, Calibration("fixture", 2000, 637, 0), tolerance=0,
            now=0, deadline=100, sequence=1,
        )
        controller.complete_a3(target, 0, 2, now=5)
        query = controller.activate_query(target, 4, now=10)
        reply = bytes.fromhex("7d024883")
        self.assertEqual(query.response_copied(5, 4, None, reply=reply).position, 637)
        self.assertIsNone(query.response_copied(5, 4, 381, reply=reply))
        for bad in (b"", reply[:3], reply + b"x", bytearray(reply), "7d024883"):
            self.assertIsNone(query.response_copied(5, 4, 637, reply=bad))
        for bad in (False, 4.0, "4", -1, 0, 3, 5):
            self.assertIsNone(query.response_copied(5, 4, 637, upper_count=bad))

    def test_callback_orders_preserve_the_other_slots_and_distance(self):
        cases = []
        for row in self.orders:
            self.assertEqual(MAIN_SHA256, row["firmware_sha256"])
            d1, lv = row["d1"], row["lv"]
            first = row["first"]
            copied = d1["copied"]
            wire = bytes.fromhex(lv["buffer"])
            flags, = struct.unpack_from("<I", wire)
            samples = tuple(x for x, in struct.iter_unpack("<H", wire[28:]))
            cases.append((first, copied, flags, samples))
            self.assertEqual((lv["copied"], lv["upper_count"]), (len(wire), len(wire)))
            self.assertEqual((d1["buffer"], d1["upper_count"]),
                             ("66004902" if copied else "64004800", 4))
            pulse = 102 if copied else 100
            slots = [pulse if first == "d1" else 100, 110]
            for index, value in enumerate(samples):
                if value != 0x8000:
                    slots[index] = value
            self.assertEqual(lv["slots"], slots)
            self.assertEqual(lv["valid"], sum(value != 0x8000 for value in samples))
            self.assertEqual((lv["state"], lv["distance"], lv["marker"]), (flags, 2500, 0x47))
            self.assertEqual(d1["slots"], [pulse, 110 if first == "d1" else slots[1]])
            self.assertEqual((d1["valid"], d1["distance"]), (1, 2000 if first == "d1" else 2500))
            self.assertEqual((d1["state"], d1["marker"]), (0x102, 0x49) if copied else (0x100, 0x48))
            for stage, counter in ((d1, 12), (lv, 24 if first == "lv" else 6)):
                self.assertEqual((stage["status"], stage["focus"]), (0, 0x23))
                self.assertEqual(stage["state_time"], 0x3FFFFFFF - counter)
                self.assertEqual(stage["returns"], [None, None] if stage["state"] & 2 else [0, 0])
                self.assertEqual(stage["ring_event"], None if stage["slots"][0] == 100 else 0x04060053)
        values = ((100,), (102,), (0x8000,), (0x8000, 104), (100, 0x8000), (104, 105))
        self.assertCountEqual(cases, product(("d1", "lv"), (0, 4), (0x100, 0x102), values))

    def test_final_descriptor_can_hide_an_inhibited_copy(self):
        pairs = {}
        for row in self.orders:
            key = row["first"], row["lv"]["buffer"]
            last = row["lv"] if row["first"] == "d1" else row["d1"]
            pairs.setdefault(key, {})[row["d1"]["copied"]] = last
        identical = 0
        for (first, buffer), pair in pairs.items():
            first_slot = int.from_bytes(bytes.fromhex(buffer)[28:30], "little")
            overwritten = first == "d1" and first_slot != 0x8000
            for field in ("descriptor_sha256", "checks", "ring"):
                self.assertEqual(pair[0][field] == pair[4][field], overwritten)
            identical += overwritten
        self.assertEqual((len(pairs), identical), (24, 8))

    def test_controller_cross_checks_late_read_against_the_d1_copy(self):
        outcomes = Counter()
        for row, stopped, expected, cross_check in product(
                self.orders, (False, True), (100, 102), (False, True)):
            d1 = row["d1"]
            last = row["lv"] if row["first"] == "d1" else d1
            controller = SnapFocusController()
            controller.observe_lens("fixture", "session", available=1 << 3)
            controller.safety(0)
            controller.manual_clearance("session")
            _, target = controller.begin(
                2000, Calibration("fixture", 2000, expected, 0), tolerance=0,
                now=0, deadline=100, sequence=1,
            )
            controller.complete_a3(target, 0, 2, now=5)
            query = controller.activate_query(target, 4, now=10)
            position = last["slots"][0] if cross_check else None
            sample = query.response_copied(5, d1["copied"], position, upper_count=d1["upper_count"],
                                           reply=bytes.fromhex(d1["buffer"]))
            consistent = d1["copied"] == 4 and position in (None, 102)
            self.assertEqual(sample is not None, consistent)
            stop = target.motion_stopped(3) if stopped else None
            controller.complete_query(query, d1["status"], sample, now=20, stop=stop, sequence=6)
            state = "pending"
            if consistent and stopped:
                state = "ready" if expected == 102 else "out_of_tolerance"
            self.assertEqual(controller.state(20), state)
            self.assertEqual(controller.state(100), "timeout")
            outcomes[state] += 1
        self.assertEqual(outcomes, {"pending": 300, "ready": 42, "out_of_tolerance": 42})

    def test_ring_reference_tracks_each_small_step_back_to_the_start(self):
        closed = [row for row in self.histories if sum(row["deltas"]) == 0]
        paths = [steps for steps in product((-1, 0, 1), repeat=4) if not sum(steps)]
        self.assertCountEqual([tuple(row["deltas"]) for row in closed], paths)
        endpoints = set()
        for row in closed:
            self.assertEqual(row["d1"], closed[0]["d1"])
            final = row["updates"][-1]
            self.assertEqual(final["pulse"], 102)
            self.assertEqual(final["cache_sha256"], row["d1"]["cache_sha256"])
            endpoints.add((final["descriptor_sha256"], final["cache_sha256"], final["checks"]))
        self.assertEqual((len(closed), len(endpoints)), (19, 1))

    def test_same_final_slot_can_reach_different_ring_decisions(self):
        controls = {}
        for row in self.histories:
            self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
            self.assertEqual(len(row["updates"]), 4)
            self.assertEqual(row["d1"]["transfer"]["buffer"], "66004700")
            previous = 102
            for index, (step, delta) in enumerate(zip(
                    [row["d1"], *row["updates"]], [0, *row["deltas"]])):
                transfer = step["transfer"]
                length = 30 if index else 4
                self.assertEqual((transfer["copied"], transfer["upper_count"], transfer["status"]),
                                 (length, length, 0))
                reply = bytes.fromhex(transfer["buffer"])
                self.assertEqual(int.from_bytes(reply[28:30] if index else reply[:2], "little"),
                                 previous + delta)
                self.assertEqual((step["reference"], step["pulse"]), (previous, previous + delta))
                self.assertEqual(step["state_time"], 0x3FFFFFFF - (12 - index))
                self.assertEqual(step["returns"], [0, 0])
                if abs(delta) > 1:
                    self.assertEqual((index, step["event"]), (4, 0x04060053))
                    self.assertNotIn("cache_sha256", step)
                    self.assertNotIn("next_reference", step)
                else:
                    self.assertIsNone(step["event"])
                    self.assertEqual(step["next_reference"], step["pulse"])
                    previous = step["next_reference"]
            if sum(row["deltas"]):
                controls[tuple(row["deltas"])] = row["updates"][-1]
        self.assertEqual((len(self.histories), len(controls)), (23, 4))
        for sign in (-1, 1):
            gradual = controls[0, 0, sign, sign]
            direct = controls[0, 0, 0, 2 * sign]
            self.assertEqual(gradual["descriptor_sha256"], direct["descriptor_sha256"])
            self.assertEqual(gradual["checks"], direct["checks"])
            self.assertNotEqual(gradual["reference"], direct["reference"])
            self.assertNotEqual(gradual["event"], direct["event"])

    def test_second_d1_can_repeat_every_callback_output_without_a_copy(self):
        cases = {}
        for row in self.rechecks:
            self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
            first, lv, second = row["first"], row["lv"], row["second"]
            self.assertEqual(first, self.histories[0]["d1"])
            middle, offered = lv["pulse"], row["register_pulse"]
            cases[middle, offered] = second
            pulse = 102 if offered is None else offered
            for index, stage in enumerate((first, lv, second)):
                self.assertEqual(stage["state_time"], 0x3FFFFFFF - 12 + index)
                self.assertEqual(stage["returns"], [0, 0])
                self.assertEqual(stage["transfer"]["status"], 0)
            self.assertEqual(lv["transfer"]["copied"], 30)
            self.assertEqual(second["reference"], middle)
            self.assertEqual(second["pulse"], pulse)
            self.assertEqual(second["event"], 0x04060053 if abs(pulse - middle) == 2 else None)
            transfer = second["transfer"]
            self.assertEqual(transfer["upper_count"], 4)
            self.assertEqual(transfer["copied"], 0 if offered is None else 4)
            self.assertEqual(transfer["buffer"], struct.pack("<HBB", pulse, 0x47, 0).hex())
        self.assertEqual(len(self.rechecks), 12)
        self.assertCountEqual(cases, product((101, 102, 103), (None, 101, 102, 103)))
        for middle in (101, 102, 103):
            stale, fresh = cases[middle, None], cases[middle, 102]
            for key in ("descriptor_sha256", "cache_sha256", "parser", "checks", "ring"):
                self.assertEqual(stale[key], fresh[key])
            self.assertNotEqual(stale["transfer"]["irq"], fresh["transfer"]["irq"])

    def test_second_query_depends_only_on_its_own_copy_and_stop_order(self):
        states = Counter()
        for row, stop_seq, delayed in product(self.rechecks, (None, 3, 7, 9), (False, True)):
            controller = SnapFocusController()
            controller.observe_lens("fixture", "session", available=1 << 3)
            controller.safety(0)
            controller.manual_clearance("session")
            _, target = controller.begin(
                2000, Calibration("fixture", 2000, 102, 0), tolerance=0,
                now=0, deadline=100, sequence=1,
            )
            controller.complete_a3(target, 0, 2, now=5)
            first = controller.activate_query(target, 4, now=10)
            old = row["first"]["transfer"]
            original = first.response_copied(5, old["copied"], None, upper_count=old["upper_count"],
                                             reply=bytes.fromhex(old["buffer"]))
            earlier = target.motion_stopped(3) if stop_seq == 3 else None
            if not delayed:
                controller.complete_query(first, old["status"], original, now=20, stop=earlier, sequence=6)
            self.assertEqual(controller.state(20), "ready" if earlier and not delayed else "pending")
            second = controller.activate_query(target, 8, now=30)
            if delayed:
                controller.complete_query(first, old["status"], original, now=40, stop=earlier, sequence=9)
            self.assertEqual(controller.state(40), "pending")
            new = row["second"]["transfer"]
            sample = second.response_copied(10, new["copied"], None, upper_count=new["upper_count"],
                                            reply=bytes.fromhex(new["buffer"]))
            stop = target.motion_stopped(stop_seq) if stop_seq else None
            controller.complete_query(second, new["status"], sample, now=50, stop=stop, sequence=11)
            expected = "pending"
            if stop_seq in (3, 7) and new["copied"] == 4:
                expected = "ready" if row["register_pulse"] == 102 else "out_of_tolerance"
            self.assertEqual(controller.state(50), expected)
            self.assertEqual(controller.state(100), "timeout")
            states[expected] += 1
        self.assertEqual(states, {"ready": 12, "out_of_tolerance": 24, "pending": 60})


if __name__ == "__main__":
    unittest.main()
