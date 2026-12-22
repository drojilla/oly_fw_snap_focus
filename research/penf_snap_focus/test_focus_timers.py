"""Replay stock D1 timer evidence without a camera or native emulator."""

from collections import Counter
from itertools import permutations, product
import json
from pathlib import Path
import unittest

from check_focus_landmarks import MAIN_SHA256
from snap_focus_calibration import Calibration
from snap_focus_controller import SnapFocusController


class TimerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        report = json.loads(Path(__file__).with_name("focus-native-results.json").read_bytes())
        cls.initial = report["d1_timer_initialization"]
        cls.lifecycle = report["d1_timer_lifecycle"]
        cls.identities = report["d1_timer_identity"]
        cls.history, = report["d1_timer_reuse"]
        cls.countdown, = report["d1_timer_countdown"]
        cls.routes = report["d1_timer_routes"]
        cls.expiry = report["d1_timer_expiry"]
        cls.remote = report["d1_timer_cross_cpu"]
        cls.registration, = report["irq120_registration"]
        cls.cpu2 = report["d1_timer_cpu2"]
        cls.paired = report["irq120_paired_sources"]

    def test_irq120_handlers_and_cpu2_delivery_match_the_original_routes(self):
        handlers = ("0x6006c73f", "0x6006c840", "0x6006c944")
        self.assertEqual(self.registration["firmware_sha256"], MAIN_SHA256)
        self.assertEqual([(c["owner"], c["handler"], c["irq"], c["level"])
                          for c in self.registration["calls"]],
                         [(i, handler, 120, 2) for i, handler in enumerate(handlers)])
        self.assertCountEqual([(r["scanner"], r["control"]) for r in self.cpu2],
                              product((0, 1), ("first", "wrap", "empty", "after_scan", "replacement")))
        for row in self.cpu2:
            scanner, sender, receiver = row["scanner"], row["sender"], row["receiver"]
            self.assertEqual(row["cpu"], 2)
            self.assertEqual((sender["register"], sender["stop"]), ("0x99b00308", "0x6008740e"))
            self.assertEqual(receiver["handler"], handlers[2])
            self.assertEqual(receiver["drainer"], ("0x6006ffac", "0x60070000")[scanner])
            self.assertEqual(receiver["ack"], 8 << scanner)
            if row["control"] in ("first", "wrap"):
                boundary, = [r for r in self.remote if r["cpu"] == 2 and r["scanner"] == scanner
                             and r["control"] == row["control"]]
                for key in ("indices", "slots", "put", "get", "after", "mask", "register", "published"):
                    self.assertEqual(sender[key], boundary["sender"][key])

    def test_paired_irq_sources_preserve_route_and_first_callback(self):
        for owner, scanners in enumerate(((1, 2), (0, 2), (0, 1))):
            low, high = (8 << cpu for cpu in scanners)
            rows = [r for r in self.paired if r["owner"] == owner]
            both, bits = (True, True), low | high
            self.assertCountEqual(
                [(r["mask"], tuple(r["occupied"]), r["acknowledgements"], r.get("scanner")) for r in rows],
                [(0, both, [], None), (low, both, [low], scanners[0]), (high, both, [high], scanners[1]),
                 (bits, both, [low], scanners[0]), (bits, (False, True), [low, high], scanners[1]),
                 (bits, (False, False), [low, high], None)])
            for row in rows:
                self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
                self.assertEqual(tuple(row["scanners"]), scanners)
                if "scanner" in row:
                    self.assertEqual(row["stop"], "0x60181530")
                    index = scanners.index(row["scanner"])
                    self.assertEqual(row["pointer"], ("0x18002000", "0x1800a000")[index])
                else:
                    self.assertEqual(row["stop"], "0x0")
                    self.assertNotIn("pointer", row)

    def test_remote_publication_wrap_full_and_sender_only_boundary(self):
        routes = list(permutations(range(3), 2))
        expected = [(owner, cpu, case) for owner, cpu in routes
                    for case in ("first", "wrap", "full")]
        expected += [(owner, cpu, case) for owner, cpu in routes if owner != 2
                     for case in ("empty", "after_scan", "replacement")]
        self.assertCountEqual([(r["cpu"], r["scanner"], r["control"]) for r in self.remote], expected)
        for row in self.remote:
            owner, scanner, control = row["cpu"], row["scanner"], row["control"]
            sender = row["sender"]
            self.assertTrue(row["expired"])
            self.assertEqual(sender["firmware_sha256"], MAIN_SHA256)
            self.assertEqual(sender["mask"], 8 << scanner)
            self.assertEqual(sender["register"], ("0x99200308", "0x99300308", "0x99b00308")[owner])
            self.assertEqual(sender["published"], control != "full")
            indices = {"full": (31, 0, 31), "wrap": (31, 31, 0)}
            self.assertEqual((sender["put"], sender["get"], sender["after"]),
                             indices.get(control, (0, 0, 1)))
            if control == "full" or owner == 2:
                self.assertEqual(sender["stop"], "0x6002331e" if control == "full" else "0x6006fda5")
                self.assertNotIn("receiver", row)
                self.assertNotIn("boundary", row)
            else:
                self.assertEqual(sender["stop"], "0x6008740e")
                self.assertEqual(row["receiver"]["ack"], sender["mask"])

    def test_acknowledgement_and_remote_timer_callback_are_distinct(self):
        counts = Counter()
        for row in self.remote + self.cpu2:
            if "receiver" not in row:
                continue
            receiver, control = row["receiver"], row["control"]
            counts[control] += 1
            self.assertEqual(receiver["firmware_sha256"], MAIN_SHA256)
            if control == "empty":
                self.assertEqual(receiver["indices"], [1, 1])
                self.assertNotEqual(receiver["stop"], "0x60181530")
                self.assertNotIn("boundary", row)
                continue
            self.assertEqual(receiver["indices"], [0, 31] if control == "wrap" else [1, 0])
            self.assertEqual(receiver["argument"], 248 if control == "wrap" else 0)
            self.assertEqual((receiver["pointer"], receiver["stop"]), ("0x18002000", "0x60181530"))
            boundary = row["boundary"]
            self.assertEqual((boundary["after_handle"], boundary["code"]), (0, 0x6C20))
            self.assertEqual((boundary["access"], boundary["size"]), ("write", 4))
            self.assertEqual(boundary["address"], "0x9bb00018" if row["controller"] else "0x9bb00034")
            if control == "replacement":
                self.assertEqual(boundary["pointer"], "0x1800a000")
                self.assertEqual(boundary["before_handle"], row["new_registration"]["result"])
                self.assertEqual(row["count_at_dispatch"], 1)
            elif control == "after_scan":
                self.assertEqual((boundary["pointer"], boundary["before_handle"]), ("0x0", 0))
            else:
                self.assertEqual(boundary["before_handle"], row["timer"])
        self.assertEqual(counts, {"first": 6, "wrap": 6, "empty": 6, "after_scan": 6, "replacement": 6})

    def test_registration_counts_down_before_local_or_cross_cpu_dispatch(self):
        history = self.countdown
        self.assertEqual(history["firmware_sha256"], MAIN_SHA256)
        self.assertEqual((history["initial"], history["quiet"], history["expiry"]), (751, 750, 751))
        self.assertEqual(history["timer"], history["registration"]["result"])
        self.assertEqual(history["dispatch"]["target"], "0x60181530")
        self.assertRegex(history["history_sha256"], "^[0-9a-f]{64}$")
        self.assertCountEqual([(r["owner"], r["cpu"]) for r in self.routes], product(range(3), repeat=2))
        for row in self.routes:
            self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
            self.assertEqual((row["before"], row["after"], row["count"]), (1, 0, 0))
            self.assertTrue(row["expired"])
            call = row["dispatch"]
            self.assertEqual(call["d0"], row["owner"])
            if row["cpu"] == row["owner"]:
                self.assertEqual((call["target"], call["link"]), ("0x60181530", "0x600873fe"))
                self.assertEqual((call["a0"], call["a1"]), ("0x18002000", "0x60181530"))
            else:
                self.assertEqual((call["target"], call["link"]), ("0x6006fcd2", "0x6008740e"))
                self.assertEqual((call["a0"], call["a1"]), ("0x60181530", "0x18002000"))

    def test_expired_slot_rejects_even_the_same_handle_and_preserves_pending_dispatch(self):
        delayed = ("copy_before_scan", "after_scan", "replacement", "no_reply")
        cases = [("before_scan", None), *product(delayed, (0, 1))]
        self.assertCountEqual([(r["cpu"], (r["mode"], r["controller"])) for r in self.expiry],
                              product(range(3), cases))
        for row in self.expiry:
            mode = row["mode"]
            self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
            self.assertEqual(row["count"], 0)
            self.assertEqual(row["before"], 1)
            self.assertEqual(row["expired"], mode != "before_scan")
            if mode != "no_reply":
                self.assertEqual((row["copied"], row["upper_count"], row["buffer"]), (4, 4, "66004700"))
                callback, = row["delivery"]["callbacks"]
                self.assertEqual((callback["address"], callback["status"]), ("0x18002000", 0))
                cancel = row["cancellation"]
                self.assertEqual(cancel["requested"], row["timer"])
                self.assertEqual(cancel["matched"], not row["expired"])
                self.assertEqual(cancel["diagnostic"], "0x19001806" if row["expired"] else None)
            else:
                self.assertNotIn("cancellation", row)
                self.assertNotIn("delivery", row)
            if mode == "before_scan":
                self.assertEqual(row["after"], 1)
                self.assertEqual(row["dispatch"]["target"], "0x0")
                self.assertNotIn("boundary", row)
                continue
            self.assertEqual(row["after"], 0)
            self.assertEqual(row["dispatch"]["a0"], "0x18002000")
            boundary = row["boundary"]
            expected = {"no_reply": (257, "0x18002000"), "replacement": (513, "0x1800a000")}
            self.assertEqual((boundary["before_handle"], boundary["pointer"]), expected.get(mode, (0, "0x0")))
            self.assertEqual(row["count_at_dispatch"], int(mode == "replacement"))
            if mode == "replacement":
                self.assertEqual(row["new_registration"]["result"], 513)
            self.assertEqual((boundary["after_handle"], boundary["code"]), (0, 0x6C20))
            self.assertEqual((boundary["access"], boundary["size"]), ("write", 4))
            self.assertEqual(boundary["address"], "0x9bb00018" if row["controller"] else "0x9bb00034")

    def test_expiry_closes_only_the_verified_query_until_a_fresh_query_completes(self):
        states = Counter()
        for row in self.expiry + self.remote + self.cpu2:
            model = SnapFocusController()
            model.observe_lens("fixture", "session", available=1 << 3)
            model.safety(0)
            model.manual_clearance("session")
            _, target = model.begin(2000, Calibration("fixture", 2000, 102, 0), tolerance=0,
                                    now=0, deadline=100, sequence=1)
            model.complete_a3(target, 0, 2, now=2)
            stop = target.motion_stopped(3)
            old = model.activate_query(target, 4, now=4)
            if row["expired"]:
                self.assertTrue(model.observe_timer_expiry(old, 6, now=6))
            if "delivery" in row:
                seq = 5 if row["mode"] in ("before_scan", "copy_before_scan") else 7
                sample = old.response_copied(seq, row["copied"], None, upper_count=row["upper_count"],
                                             reply=bytes.fromhex(row["buffer"]))
                recorded = model.observe_enqueue(old, 8, row["producer"]["insertion_status"], now=8)
                self.assertEqual(recorded, not row["expired"])
                status = row["delivery"]["callbacks"][0]["status"]
                model.complete_query(old, status, sample, now=9, stop=stop, sequence=9)
            state = model.state(10)
            self.assertEqual(state, "pending" if row["expired"] else "ready")
            states[state] += 1
            self.assertFalse(model.observe_timer_expiry(old, 11, now=11))
            self.assertEqual(model.state(11), state)
            # A separate synthetic recovery control, independent of the stopped native run.
            new = model.activate_query(target, 12, now=12)
            self.assertIsNotNone(new)
            self.assertFalse(model.observe_timer_expiry(old, 13, now=13))
            model.complete_query(new, 0, new.response_copied(14, 4, 102), now=15, stop=stop, sequence=15)
            self.assertEqual(model.state(16), "ready")
            self.assertEqual(model.state(100), "timeout")
        self.assertEqual(states, {"pending": 64, "ready": 3})

    def test_table_shape_and_periodic_service_arguments(self):
        self.assertCountEqual([row["fill"] for row in self.initial], (0, 0xA5))
        for row in self.initial:
            self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
            self.assertEqual((row["slots"], row["stride"]), (32, 24))
            self.assertEqual((row["callback"], row["mode"], row["delay"]), ("0x600872db", 128, 2))

    def test_first_free_slot_generation_wrap_and_exhaustion(self):
        cases = [*product((0, 15, 31), (0, 126, 127)), (32, 0)]
        self.assertCountEqual([(r["cpu"], (r["occupied"], r["generation"])) for r in self.lifecycle],
                              product(range(3), cases))
        for row in self.lifecycle:
            self.assertEqual(row["firmware_sha256"], MAIN_SHA256)
            n = row["occupied"]
            registration, cancel = row["registration"], row["cancellation"]
            self.assertEqual(row["timer"], registration["result"])
            self.assertEqual((registration["count"], registration["peak"]), (min(n + 1, 32),) * 2)
            if n == 32:
                self.assertEqual(row["timer"], 0)
                self.assertEqual((registration["diagnostic"], registration["logs"]), ("0x19001808", 163))
                self.assertIsNone(cancel)
            else:
                generation = (row["generation"] + 1) % 128
                self.assertEqual(row["timer"], 256 * generation + n + 1)
                self.assertIsNone(registration["diagnostic"])
                self.assertEqual(registration["logs"], 0)
                self.assertEqual(cancel["requested"], row["timer"])
                self.assertTrue(cancel["matched"])
                self.assertEqual((cancel["count"], cancel["peak"]), (n, n + 1))
            self.assertEqual((row["copied"], row["upper_count"], row["buffer"]), (4, 4, "66004700"))
            self.assertEqual(row["producer"]["insertion_status"], 0)
            callback, = row["delivery"]["callbacks"]
            self.assertEqual((callback["address"], callback["status"]), (row["address"], 0))

    def test_cancellation_return_alone_does_not_establish_release(self):
        requested = {"current": 513, "previous": 257, "fixture_77": 77, "fixture_78": 78}
        self.assertCountEqual([(r["cpu"], r["mode"]) for r in self.identities],
                              product(range(3), requested))
        for row in self.identities:
            old, mode, cancel = row["old"], row["mode"], row["cancellation"]
            self.assertNotEqual(old["address"], row["address"])
            self.assertEqual((old["timer"], row["timer"]), (257, 513))
            self.assertEqual(old["cancellation"]["count"], 0)
            self.assertEqual(cancel["requested"], requested[mode])
            self.assertEqual(cancel["matched"], mode == "current")
            self.assertEqual(cancel["count"], int(mode != "current"))
            self.assertEqual(cancel["diagnostic"], "0x19001806" if mode == "previous" else None)
            self.assertEqual(cancel["result"], 0)
            callback, = row["delivery"]["callbacks"]
            self.assertEqual((callback["address"], callback["status"]), (row["address"], 0))

    def test_same_handle_recurs_after_128_releases(self):
        self.assertEqual(self.history["firmware_sha256"], MAIN_SHA256)
        handles = self.history["handles"]
        self.assertEqual(handles, [1 + (n % 128) * 256 for n in range(1, 130)])
        self.assertEqual(handles[0], handles[-1])
        self.assertEqual(len(set(handles)), 128)

    def test_controller_deadline_is_independent_of_the_transport_timer(self):
        outcomes = Counter()
        for row, delivered, stopped in product(self.lifecycle + self.identities, (False, True), (False, True)):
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
            sample = query.response_copied(5, row["copied"], None, upper_count=row["upper_count"],
                                           reply=bytes.fromhex(row["buffer"]))
            self.assertTrue(controller.observe_enqueue(query, 6, row["producer"]["insertion_status"], now=6))
            callback, = row["delivery"]["callbacks"]
            if delivered:
                controller.complete_query(query, callback["status"], sample, now=7, stop=stop, sequence=7)
            state = controller.state(99)
            self.assertEqual(state, "ready" if delivered and stopped else "pending")
            self.assertEqual(controller.state(100), "timeout")
            if not delivered:
                controller.complete_query(query, callback["status"], sample,
                                          now=101, stop=stop, sequence=101)
                self.assertEqual(controller.state(102), "timeout")
            outcomes[state] += 1
        self.assertEqual(outcomes, {"pending": 126, "ready": 42})


if __name__ == "__main__":
    unittest.main()
