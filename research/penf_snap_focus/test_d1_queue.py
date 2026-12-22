"""Replay stock D1 queue and slot write observations without an emulator."""

from collections import Counter
from itertools import product
import json
from pathlib import Path
import unittest

from check_focus_landmarks import MAIN_SHA256
from snap_focus_calibration import Calibration
from snap_focus_controller import SnapFocusController


class D1QueueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        report = json.loads(Path(__file__).with_name("focus-native-results.json").read_bytes())
        cls.rows = report["d1_queue_order"]
        cls.boundaries = report["d1_slot_writes"]
        cls.requests = report["d1_irq_request_boundary"]
        cls.capacity = report["d1_queue_capacity"]
        cls.returns = report["d1_irq_return"]
        cls.retries = report["d1_reenqueue"]
        cls.retired = report["d1_retired_transport"]
        cls.timers = report["d1_timer_boundary"]
        cls.replies = report["d1_reply_lifetime"]
        cls.gates = report["d1_submission_gate"]
        cls.serial = report["d1_serial_submissions"]

    def test_submission_checks_the_pending_pointer_before_channel_activation(self):
        states = {
            "idle": (False, 0, False, "allocation"),
            "armed": (True, 77, True, "restore"),
            "before_cancel": (True, 77, False, "restore"),
            "pointer_only": (True, 0, False, "restore"),
            "handle_only": (False, 77, False, "allocation"),
            "cleared": (False, 0, False, "allocation"),
            "busy_only": (False, 0, True, "controller"),
        }
        self.assertCountEqual([(r["state"], r["submitted"]) for r in self.gates],
                              product(states, ("0x18002000", "0x1800a000")))
        for row in self.gates:
            self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
            pointer, handle, busy, end = states[row["state"]]
            self.assertEqual(row["pending"], "0x18002000" if pointer else "0x0")
            self.assertEqual(row["previous"], "0x0" if row["state"] == "idle" else "0x18008000")
            self.assertEqual(row["busy"], "0x18008000" if busy else "0x0")
            self.assertEqual((row["handle"], row["boundary"]), (handle, end))
            if end == "restore":
                self.assertEqual(row["diagnostic"], "0x1400f002")
                self.assertNotIn("size", row)
            elif end == "allocation":
                self.assertEqual(row["size"], 52)
            else:
                self.assertEqual((row["pc"], row["address"], row["size"], row["access"]),
                                 ("0x6017ce21", "0x9bb00034", 4, "read"))

    def test_serial_submission_and_callback_delivery_have_different_boundaries(self):
        self.assertCountEqual([(r["cpu"], r["occupied"], r["drain_before_replacement"],
                                r["replacement"]["copied"]) for r in self.serial],
                              product(range(3), (0, 30, 31), (False, True), (0, 4)))
        for row in self.serial:
            self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
            old, new = row["old"], row["replacement"]
            self.assertNotEqual(old["address"], new["address"])
            self.assertNotEqual(old["destination"], new["destination"])
            self.assertEqual((old["timer"], new["timer"]), (77, 78))
            self.assertEqual(old["copied"], 4)
            for source in (old, new):
                self.assertEqual((source["upper_count"], source["buffer"]), (4, "66004700"))
            n, drain = row["occupied"], row["drain_before_replacement"]
            first, second = row["attempts"]
            self.assertEqual(first["full"], n == 31)
            self.assertEqual(second["full"], not drain and n >= 30)
            self.assertEqual([first["request"], second["request"]], [1, 1])
            self.assertEqual(len(row["passes"]), 2 if drain else 1)
            self.assertEqual(row["passes"][0].get("fillers", 0), n)
            previous = row["passes"][0]["after"] if drain else first["after"]
            self.assertEqual((second["write"], second["read"]), (previous["write"], previous["read"]))
            self.assertEqual(row["passes"][-1]["before"], second["after"])
            for batch in row["passes"]:
                self.assertEqual(batch["after"]["read"], batch["after"]["write"])
            delivered = [c["address"] for p in row["passes"] for c in p["callbacks"]]
            self.assertEqual(delivered, [source["address"] for source, attempt in
                                         zip((old, new), row["attempts"]) if not attempt["full"]])

    def test_identical_replies_require_a_new_copy_and_callback_on_replacement(self):
        outcomes = Counter()
        for row in self.serial:
            controller = SnapFocusController()
            controller.observe_lens("fixture", "session", available=1 << 3)
            controller.safety(0)
            controller.manual_clearance("session")
            _, target = controller.begin(
                2000, Calibration("fixture", 2000, 102, 0), tolerance=0,
                now=0, deadline=100, sequence=1,
            )
            controller.complete_a3(target, 0, 2, now=2)
            stop = target.motion_stopped(3)
            queries = {}
            for index, name in enumerate(("old", "replacement")):
                seq = 4 + 5 * index
                source = row[name]
                query = controller.activate_query(target, seq, now=seq)
                self.assertIsNotNone(query)
                self.assertEqual(controller.state(seq), "pending")
                sample = query.response_copied(seq + 1, source["copied"], None,
                                               upper_count=source["upper_count"],
                                               reply=bytes.fromhex(source["buffer"]))
                queries[source["address"]] = (query, sample)
                status = row["attempts"][index]["insertion_status"]
                self.assertTrue(controller.observe_enqueue(query, seq + 2, status, now=seq + 2))
                if index == 0 and not row["drain_before_replacement"]:
                    continue
                batch = row["passes"][0] if name == "old" else row["passes"][-1]
                for n, call in enumerate(batch["callbacks"], seq + 3):
                    owner, observation = queries[call["address"]]
                    controller.complete_query(owner, call["status"], observation,
                                              now=n, stop=stop, sequence=n)
                    if owner is not query:
                        self.assertEqual(controller.state(n), "pending")
            state = controller.state(20)
            ready = not row["attempts"][-1]["full"] and row["replacement"]["copied"] == 4
            self.assertEqual(state, "ready" if ready else "pending")
            self.assertEqual(controller.state(100), "timeout")
            outcomes[state] += 1
        self.assertEqual(outcomes, {"pending": 24, "ready": 12})

    def test_irq_exit_stores_the_same_clock_for_acceptance_and_rejection(self):
        self.assertCountEqual([(r["cpu"], r["full"], r["counter"]) for r in self.returns],
                              product(range(3), (False, True), (11, 12)))
        for row in self.returns:
            self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
            self.assertEqual(row["returns"], [int(row["full"])] * 3)
            self.assertEqual(row["request"], 1)
            self.assertEqual(row["after"], dict(write=31 if row["full"] else 0, read=int(not row["full"])))
            self.assertTrue(row["stack_restored"])
            for key in ("timestamp", "irq_return", "after_clock"):
                self.assertEqual(row[key], 0x3FFFFFFF - row["counter"])

    def test_repeat_insertion_depends_on_publication_and_prior_acceptance(self):
        self.assertCountEqual([(r["cpu"], r["occupied"]) for r in self.retries],
                              product(range(3), (29, 30, 31)))
        original = {(r["cpu"], r["occupied"]): r for r in self.capacity}
        for row in self.retries:
            base = original[row["cpu"], row["occupied"]]
            self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
            first, during, after = row["attempts"]
            self.assertEqual(first, base["attempts"][-1])
            self.assertEqual(during["returns"], [1, 1, 1])
            self.assertEqual(during["after"], first["after"])
            self.assertEqual(after, base["after_exit_control"])
            self.assertEqual(row["replacement"], base["replacement"])
            batch = row["second_pass"]
            self.assertEqual(batch["before"], after["after"])
            callbacks = batch["callbacks"]
            expected = [c["address"] for c in base["second_pass"]["callbacks"]]
            self.assertEqual([c["address"] for c in callbacks], expected + [row["replacement"]["address"]])
            self.assertEqual([c["slot"] for c in callbacks], list(range(32 - row["occupied"])))
            self.assertTrue(all(c["status"] == 0 for c in callbacks))
            self.assertEqual(batch["after"]["read"], batch["after"]["write"])

    def test_retired_transport_stops_before_a_second_delivery(self):
        self.assertCountEqual([r["cpu"] for r in self.retired], range(3))
        duplicates = {r["cpu"]: r for r in self.retries if r["occupied"] == 29}
        for row in self.retired:
            duplicate = duplicates[row["cpu"]]
            self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
            self.assertEqual(row["before"], duplicate["second_pass"]["before"])
            self.assertEqual(row["callbacks"], duplicate["second_pass"]["callbacks"][:2])
            self.assertEqual(row["descriptor"], duplicate["replacement"]["address"])
            self.assertEqual((row["slot"], row["pc"], row["access"], row["size"]),
                             (2, "0x60181146", "read", 4))
            self.assertEqual(int(row["address"], 16), int(row["descriptor"], 16) + 8)

    def test_timer_entry_clears_the_current_handle_before_the_controller_write(self):
        slots = {"original": ("0x18002000", 77), "cleared": ("0x0", 0),
                 "reused": ("0x18002000", 78), "replacement": ("0x1800a000", 78)}
        self.assertCountEqual([(r["kind"], r["argument"], r["controller"]) for r in self.timers],
                              product(slots, (0, 77), (0, 1)))
        for row in self.timers:
            self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
            self.assertEqual((row["pointer"], row["before_handle"]), slots[row["kind"]])
            self.assertEqual((row["after_handle"], row["code"]), (0, 0x6C20))
            stop = ("0x6017d4ba", "0x9bb00018") if row["controller"] else ("0x6017d4cd", "0x9bb00034")
            self.assertEqual((row["pc"], row["address"]), stop)
            self.assertEqual((row["access"], row["size"]), ("write", 4))

    def test_second_parser_reads_the_current_reply_at_the_same_address(self):
        self.assertCountEqual([(r["cpu"], r["mode"]) for r in self.replies],
                              product(range(3), ("retained", "changed", "retired")))
        repeated = {r["cpu"]: r["second_pass"] for r in self.retries if r["occupied"] == 29}
        for row in self.replies:
            batch = repeated[row["cpu"]]
            updates = row["updates"]
            self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
            self.assertEqual(row["before"], batch["before"])
            expected = [101, 102]
            if row["mode"] == "retired":
                self.assertEqual((row["pc"], row["access"], row["size"]), ("0x601727fa", "read", 1))
                self.assertEqual(row["address"], updates[1]["destination"])
                self.assertNotIn("after", row)
            else:
                expected.append(103 if row["mode"] == "changed" else 102)
                self.assertEqual(row["after"], batch["after"])
                self.assertEqual(updates[1]["destination"], updates[2]["destination"])
                self.assertNotEqual(updates[0]["destination"], updates[1]["destination"])
            self.assertEqual([u["pulse"] for u in updates], expected)
            for slot, update in enumerate(updates):
                self.assertEqual(update["slot"], slot)
                self.assertEqual(update["descriptor"], batch["callbacks"][slot]["address"])
                self.assertEqual(update["parent_reply"], f"{expected[slot]:02x}004700")
                self.assertEqual(update["state_time"], 0x3FFFFFFF - 13 + slot)

    def test_duplicate_slot_write_can_revoke_but_never_refresh_confirmation(self):
        outcomes = Counter()
        repeated_cases = {r["cpu"]: r for r in self.retries if r["occupied"] == 29}
        for row in self.replies:
            if row["mode"] == "retired":
                continue
            controller = SnapFocusController()
            controller.observe_lens("fixture", "session", available=1 << 3)
            controller.safety(0)
            controller.manual_clearance("session")
            _, target = controller.begin(
                2000, Calibration("fixture", 2000, 102, 0), tolerance=0,
                now=0, deadline=100, sequence=1,
            )
            controller.complete_a3(target, 0, 2, now=2)
            stop = target.motion_stopped(3)
            query = controller.activate_query(target, 4, now=4)
            case = repeated_cases[row["cpu"]]
            source = case["replacement"]
            sample = query.response_copied(5, source["copied"], None, upper_count=source["upper_count"],
                                           reply=bytes.fromhex(source["buffer"]))
            for seq, attempt in enumerate(case["attempts"], 6):
                self.assertTrue(controller.observe_enqueue(query, seq, attempt["insertion_status"], now=seq))
            controller.complete_query(query, 0, sample, now=9, stop=stop, sequence=9)
            self.assertEqual(controller.state(9), "ready")
            agrees = controller.observe_slot_write(query, 10, row["updates"][2]["pulse"], now=10)
            self.assertEqual(agrees, row["mode"] == "retained")
            controller.complete_query(query, 0, sample, now=11, stop=stop, sequence=11)
            state = controller.state(11)
            self.assertEqual(state, "ready" if agrees else "pending")
            outcomes[state] += 1
            self.assertEqual(controller.state(100), "timeout")
        self.assertEqual(outcomes, {"pending": 3, "ready": 3})

    def test_repeat_delivery_cannot_replace_the_first_result_or_supply_motion_evidence(self):
        for row, stopped, failed in product(self.retries, (False, True), (False, True)):
            controller = SnapFocusController()
            controller.observe_lens("fixture", "session", available=1 << 3)
            controller.safety(0)
            controller.manual_clearance("session")
            _, target = controller.begin(
                2000, Calibration("fixture", 2000, 102, 0), tolerance=0,
                now=0, deadline=100, sequence=1,
            )
            controller.complete_a3(target, 0, 2, now=2)
            stop = target.motion_stopped(3) if stopped else None
            query = controller.activate_query(target, 4, now=4)
            source = row["replacement"]
            sample = query.response_copied(5, source["copied"], None, upper_count=source["upper_count"],
                                           reply=bytes.fromhex(source["buffer"]))
            for seq, attempt in enumerate(row["attempts"], 6):
                self.assertTrue(controller.observe_enqueue(query, seq, attempt["insertion_status"], now=seq))
                self.assertEqual(controller.state(seq), "pending")
            calls = [c for c in row["second_pass"]["callbacks"] if c["address"] == source["address"]]
            self.assertEqual(len(calls), 2 if row["occupied"] == 29 else 1)
            for seq, call in enumerate(calls, 9):
                status = 1 if failed and seq == 9 else call["status"]
                controller.complete_query(query, status, sample, now=seq, stop=stop, sequence=seq)
                self.assertEqual(controller.state(seq), "ready" if stopped and not failed else "pending")
            self.assertEqual(controller.state(100), "timeout")

    def test_irq_request_is_attempted_even_when_the_ring_was_full(self):
        self.assertCountEqual([(r["cpu"], r["full"]) for r in self.requests],
                              product(range(3), (False, True)))
        for row in self.requests:
            self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
            self.assertEqual((row["pc"], row["address"]), ("0x6008057a", "0x9b8000f4"))
            self.assertEqual((row["access"], row["size"], row["value"]), ("write", 4, 1))
            self.assertEqual(row["insertion_status"], int(row["read"] == 0))
            self.assertNotIn("returns", row)

    def test_space_is_released_only_after_the_original_consumer_pass(self):
        self.assertCountEqual([(r["cpu"], r["occupied"]) for r in self.capacity],
                              product(range(3), (29, 30, 31)))
        for row in self.capacity:
            count = row["occupied"]
            free = 31 - count
            self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
            self.assertEqual([item["during_callback"] for item in row["attempts"]], [1, count])
            self.assertEqual([item["query"] for item in row["attempts"]], ["old", "replacement"])
            for index, attempt in enumerate(row["attempts"]):
                full = index >= free
                self.assertEqual(attempt["full"], full)
                self.assertEqual(attempt["read"], 31 - count)
                self.assertEqual(attempt["returns"], [int(full)] * 3)
                self.assertEqual((attempt["request"], attempt["after_clock"]), (1, 0x3FFFFFFF - 11))
                self.assertEqual(attempt["after"]["read"], 31 - count)
                self.assertEqual(attempt["after"]["write"], (31 + min(index + 1, free)) & 31)
            self.assertEqual(row["drained"], dict(write=(31 + free) & 31, read=31))
            control = row["after_exit_control"]
            self.assertEqual((control["read"], control["write"]), (31, row["drained"]["write"]))
            self.assertEqual(control["returns"], [0, 0, 0])
            batch = row["second_pass"]
            self.assertEqual(batch["before"], row["drained"])
            self.assertEqual(batch["after"]["read"], batch["after"]["write"])
            self.assertEqual([c["slot"] for c in batch["callbacks"]], list(range(free)))
            self.assertEqual([c["address"] for c in batch["callbacks"]],
                             [row["old"]["address"], row["replacement"]["address"]][:free])

    def test_real_queue_outcomes_and_injected_late_successes(self):
        counts = Counter()
        for row, inject in product(self.capacity, (False, True)):
            controller = SnapFocusController()
            controller.observe_lens("fixture", "session", available=1 << 3)
            controller.safety(0)
            controller.manual_clearance("session")
            _, target = controller.begin(
                2000, Calibration("fixture", 2000, 102, 0), tolerance=0,
                now=0, deadline=100, sequence=1,
            )
            controller.complete_a3(target, 0, 2, now=2)
            stop = target.motion_stopped(3)
            queries = {}
            for attempt, sequence in zip(row["attempts"], (4, 7)):
                source = row[attempt["query"]]
                query = controller.activate_query(target, sequence, now=sequence)
                sample = query.response_copied(sequence + 1, source["copied"], None,
                                               upper_count=source["upper_count"],
                                               reply=bytes.fromhex(source["buffer"]))
                self.assertTrue(controller.observe_enqueue(query, sequence + 2, attempt["returns"][0],
                                                           now=sequence + 2))
                self.assertEqual(controller.state(sequence + 2), "pending")
                queries[source["address"]] = (query, sample)
            for n, call in enumerate(row["second_pass"]["callbacks"], 10):
                query, sample = queries[call["address"]]
                controller.complete_query(query, call["status"], sample, now=n, stop=stop, sequence=n)
            if inject:
                # This callback is synthetic and cannot repair a rejected insertion.
                query, sample = queries[row["replacement"]["address"]]
                controller.complete_query(query, 0, sample, now=12, stop=stop, sequence=12)
            state = controller.state(20)
            self.assertEqual(state, "ready" if row["occupied"] == 29 else "pending")
            self.assertEqual(controller.state(100), "timeout")
            counts[state] += 1
        self.assertEqual(counts, {"ready": 6, "pending": 12})

    def test_parser_attempts_a_halfword_write_even_if_pulse_is_unchanged(self):
        cases = []
        for row in self.boundaries:
            source = row["source"]
            cases.append((source["register_pulse"], source["copied"], source["buffer"]))
            self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
            self.assertEqual((row["pc"], row["access"], row["offset"], row["size"]),
                             ("0x60162822", "write", 0x26, 2))
            self.assertEqual(row["prior_pulse"], 102)
            self.assertEqual(source["upper_count"], 4)
        self.assertCountEqual(cases, [(None, 0, "65004700"), (101, 4, "65004700"),
                                      (102, 4, "66004700"), (103, 4, "67004700")])

    def test_delivery_order_and_wraparound_on_each_cpu(self):
        modes = ("batch", "append_during", "old_first", "replacement_first")
        self.assertCountEqual([(r["cpu"], r["mode"], r["old"]["register_pulse"]) for r in self.rows],
                              product(range(3), modes, (None, 101, 102, 103)))
        for row in self.rows:
            self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
            mode, cpu = row["mode"], row["cpu"]
            split = mode in ("old_first", "replacement_first")
            other = (cpu + 1) % 3 if split else cpu
            old, new = row["old"]["address"], row["replacement"]["address"]
            self.assertNotEqual(old, new)
            self.assertEqual([(i["cpu"], i["slot"], i["address"]) for i in row["insertions"]],
                             [(cpu, 31, old), (other, 0, new)])
            passes = row["passes"]
            actual = [(p["cpu"], c["slot"], c["address"], c["status"])
                      for p in passes for c in p["callbacks"]]
            ordered = [(cpu, 31, old, 0), (other, 0, new, 0)]
            self.assertEqual(actual, ordered[::-1] if mode == "replacement_first" else ordered)
            for batch in passes:
                before, after = batch["before"], batch["after"]
                self.assertEqual(after["read"], before["write"])
                self.assertEqual(len(batch["callbacks"]), (before["write"] - before["read"]) & 31)
                for call in batch["callbacks"]:
                    self.assertEqual((call["read"], call["write"]), (before["read"], before["write"]))
            if mode == "batch":
                self.assertEqual(len(passes), 1)
                self.assertEqual(passes[0]["after"], dict(write=0, read=0))
            elif mode == "append_during":
                self.assertEqual(len(passes), 2)
                self.assertEqual(passes[0]["after"], dict(write=0, read=31))
                self.assertEqual(passes[1]["before"], passes[0]["after"])
            else:
                self.assertEqual(len(passes), 2)
                self.assertTrue(all(p["after"]["read"] == p["after"]["write"] for p in passes))

    def test_last_slot_tracks_callback_order_while_the_model_tracks_query_identity(self):
        differences = Counter()
        for row in self.rows:
            controller = SnapFocusController()
            controller.observe_lens("fixture", "session", available=1 << 3)
            controller.safety(0)
            controller.manual_clearance("session")
            _, target = controller.begin(
                2000, Calibration("fixture", 2000, 102, 0), tolerance=0,
                now=0, deadline=100, sequence=1,
            )
            controller.complete_a3(target, 0, 2, now=2)
            stop = target.motion_stopped(3)
            queries = {}
            for name, sequence in (("old", 4), ("replacement", 6)):
                source = row[name]
                query = controller.activate_query(target, sequence, now=sequence)
                sample = query.response_copied(sequence + 1, source["copied"], None,
                                               upper_count=source["upper_count"],
                                               reply=bytes.fromhex(source["buffer"]))
                queries[name] = (query, sample)
            calls = [call for batch in row["passes"] for call in batch["callbacks"]]
            self.assertEqual(len(row["updates"]), 2)
            previous = 102
            state = "pending"
            for index, (update, call) in enumerate(zip(row["updates"], calls)):
                name = update["query"]
                self.assertEqual(row[name]["address"], call["address"])
                current = int.from_bytes(bytes.fromhex(row[name]["buffer"])[:2], "little")
                self.assertEqual((update["reference"], update["pulse"]), (previous, current))
                self.assertEqual(update["state_time"], 0x3FFFFFFF - 12 + index)
                self.assertIsNone(update["event"])
                self.assertEqual(update["returns"], [0, 0])
                query, sample = queries[name]
                controller.complete_query(query, call["status"], sample, now=10 + index, stop=stop,
                                          sequence=9 + 2 * index)
                if name == "replacement":
                    state = "ready"
                self.assertEqual(controller.state(10 + index), state)
                previous = current
            if previous != 102:
                differences[row["mode"]] += 1
            # A late callback alone has no authority over the active query.
            # Now supply a separate observation of the last parser's slot write.
            review = queries["replacement"][0]
            compared = controller.observe_slot_write(review, 10, previous, now=12)
            if row["mode"] == "replacement_first":
                self.assertEqual(compared, previous == 102)
            else:
                self.assertIsNone(compared)
            self.assertEqual(controller.state(13), "pending" if previous != 102 else "ready")
            self.assertEqual(controller.state(100), "timeout")
        self.assertEqual(differences, {"replacement_first": 9})


if __name__ == "__main__":
    unittest.main()
