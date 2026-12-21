"""Feed saved transport observations to the controller without a stock image."""

from collections import Counter
import json
import sys
import unittest

from evidence import digest, verify_engine
from lab_paths import FOCUS
from protocol import Op
from traces import mounted

RECORD_HASH = "b68c78cf4021825215ef47a157290c65c8de58a44da69e02abc47f480b04c5ed"


class RecordedInputs(unittest.TestCase):
    native = False

    @classmethod
    def setUpClass(cls):
        data = (FOCUS / "focus-native-results.json").read_bytes()
        if digest(data) != RECORD_HASH:
            raise ValueError("Unexpected focus-native-results.json revision")
        cls.rows = json.loads(data)
        if cls.native:
            verify_engine()

    def start_a3(self, row):
        tr = mounted(self.native)
        packet = bytes.fromhex(row["packet"])
        self.assertIn(packet[0], (0xB0, 0xB1))
        self.assertEqual(packet[1], 0xA3)
        field = int.from_bytes(packet[2:4], "little")
        tr.begin(None if field == 65535 else 5 * field)
        self.assertEqual(tr.oracle.field, field)
        return tr

    def test_a3_actual_echo_and_copy_count(self):
        results = Counter()
        for row in self.rows["a3_sync_results"] + self.rows["a3_null_reply"]:
            tr = self.start_a3(row)
            answer = row["result"]
            tr.ack(value=answer["status"], echo=answer["raw_field"], copied=row.get("copied", 0))
            results[tr.oracle.status] += 1
            if row.get("copied") == 1:
                self.assertEqual(answer["raw_field"], tr.oracle.field)
                tr.finish("transfer_error")
        self.assertEqual(results, {"pending": 4, "transfer_error": 18})

    def test_a3_retries_keep_the_original_deadline(self):
        results = Counter()
        for row in self.rows["a3_retries"]:
            tr = self.start_a3(row)
            for step in row["steps"]:
                if step["resubmitted"]:
                    tr.send(Op.RETRY)
            final = row["outcome"]
            if "result" in final:
                tr.ack(value=final["result"]["status"], echo=final["result"]["raw_field"],
                       copied=final["copied"])
            else:
                tr.ack(value=final["status"], copied=0, echo=0)
            self.assertEqual(tr.oracle.target.deadline, 100)
            results[tr.oracle.status] += 1
        self.assertEqual(results, {"pending": 4, "transfer_error": 8})

    def open_query(self, pulse):
        # Even the stale pulses match the synthetic target in the negative cases.
        tr = mounted(self.native)
        tr.begin(target=pulse, tolerance=0)
        tr.ack()
        tr.send(Op.STOP, value=1)
        tr.send(Op.QUERY)
        return tr

    def test_d1_equal_bytes_need_an_independent_stop_and_a_full_copy(self):
        results = Counter()
        for row in self.rows["d1_copy_controls"]:
            pulse = row["stop"]["slots"][0]
            count = row["irq"]["copied"]
            for stopped in (False, True):
                tr = mounted(self.native)
                tr.begin(target=100, tolerance=2)
                tr.ack()
                if stopped:
                    tr.send(Op.STOP, value=1)
                tr.send(Op.QUERY)
                tr.copied(pulse, copied=count, upper_count=row["notification"]["upper_count"])
                tr.send(Op.CALLBACK, value=row["queue"]["callback_status"])
                expected = "ready" if stopped and count == 4 else "pending"
                tr.finish(expected)
                self.assertEqual(row["model"]["synthetic_stop" if stopped else "no_stop"], expected)
                results[expected] += 1
        self.assertEqual(results, {"pending": 6, "ready": 2})

    def test_d1_register_and_prefix_evidence(self):
        results = Counter()
        for row in self.rows["d1_length_register"] + self.rows["d1_callback_counts"]:
            tr = self.open_query(row["pulse"])
            copied = row["synthetic_prefix"] if "synthetic_prefix" in row else row["irq"]["copied"]
            pulse = int.from_bytes(bytes.fromhex(row["buffer"])[:2], "little")
            tr.copied(row["pulse"], copied=copied, upper_count=row["upper_count"], reply_pulse=pulse)
            tr.send(Op.CALLBACK, value=row["callback_status"])
            results[tr.oracle.status] += 1
        self.assertEqual(results, {"pending": 29, "ready": 6})

    def test_d1_local_and_remote_timer_evidence(self):
        results = Counter()
        for group in ("d1_timer_expiry", "d1_timer_cross_cpu", "d1_timer_cpu2"):
            for row in self.rows[group]:
                tr = self.open_query(102)
                old = tr.oracle.activation
                early = row["mode"] in ("before_scan", "copy_before_scan")
                if row["expired"] and not early:
                    tr.send(Op.EXPIRE)
                if "delivery" in row:
                    pulse = int.from_bytes(bytes.fromhex(row["buffer"])[:2], "little")
                    tr.copied(pulse, copied=row["copied"], upper_count=row["upper_count"])
                    if row["expired"] and early:
                        tr.send(Op.EXPIRE)
                    tr.send(Op.ENQUEUE, value=row["producer"]["insertion_status"])
                    tr.send(Op.CALLBACK, value=row["delivery"]["callbacks"][0]["status"])
                tr.finish("pending" if row["expired"] else "ready")
                results[tr.oracle.status] += 1
                # Recovery uses an entirely new synthetic query after the recorded observation.
                tr.send(Op.QUERY)
                tr.send(Op.EXPIRE, query=old)
                tr.copied(102)
                tr.send(Op.CALLBACK)
                tr.finish("ready")
                tr.send(Op.TICK, now=100)
                tr.finish("timeout")
        self.assertEqual(results, {"pending": 64, "ready": 3})


if __name__ == "__main__":
    if "--native" in sys.argv:
        sys.argv.remove("--native")
        RecordedInputs.native = True
    unittest.main()
