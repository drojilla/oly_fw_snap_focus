"""Check saved PEN-F 3101 queue observations without proprietary inputs."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
DIGEST = "b46b76f5eae3e0856c5e96dd0ccad157eaf7c1dded7dcb472b1b255a918cf89e"


class FocusQueueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = (HERE / "focus-queue.json").read_bytes()
        if sha256(data).hexdigest() != DIGEST:
            raise ValueError("Unexpected focus queue evidence")
        cls.report = json.loads(data)
        cls.cases = cls.report["cases"]

    def test_pins_and_coverage(self):
        manifest = json.loads((HERE.parent / "firmware-decode-manifest.json").read_bytes())
        engine = json.loads((HERE.parent / "penf-build-verified.json").read_bytes())
        verified = self.report["verified"]
        self.assertEqual(self.report["container_sha256"], manifest["source_sha256"])
        self.assertEqual(verified["main_sha256"], manifest["blocks"][0]["decoded_sha256"])
        self.assertEqual(verified["cpu_base"], manifest["block0_analysis_base"])
        self.assertEqual(verified["engine_sha256"], engine["sha256"]["toolchains/mn103-gnu-build/penf-mn103"])
        self.assertEqual(len({w["name"] for w in self.report["windows"]}), 31)
        self.assertEqual(len(self.cases), 22)
        for rows in self.cases.values():
            self.assertEqual([r["selector"] for r in rows], ["0x3", "0xb", "0x1003"])
            for row in rows:
                self.assertRegex(row["inputs"], r"^[0-9a-f]{64}$")

    def test_pana_live_view_variant_and_matched_diagnostics(self):
        controls = {"pana_2": "idle", "pana_3": "idle", "pana_flag_clear": "idle",
                    "pana_first": "first", "pana_mf": "current", "pana_no_capability": "idle"}
        for case, control in controls.items():
            for row, other in zip(self.cases[case], self.cases[control], strict=True):
                self.assertEqual(row["id_prefix"], 3 if case == "pana_3" else 2)
                self.assertEqual(row["lv"], "0x45" if case == "pana_flag_clear" else "0x54")
                self.assertEqual(other["lv"], "0x45")
                for key in ("queue_return", "reached_send", "packet", "status", "result", "pulse"):
                    self.assertEqual(row[key], other[key], (case, key))

    def test_identical_zeros_with_and_without_submission(self):
        for case in ("mf", "absent", "option", "zero_reply"):
            a3 = self.cases[case][0]
            self.assertEqual((a3["status"], a3["result"], a3["obj_dst"]), (0, 0, 0))
            self.assertEqual(a3["reached_send"], case == "zero_reply")
        for case in ("absent", "option"):
            for row in self.cases[case]:
                self.assertEqual(row["queue_return"], "0x601708f5")
                self.assertIsNone(row["packet"])
                self.assertEqual((row["status"], row["result"]), (0, 0))

    def test_indirect_id_and_capability_effects(self):
        for name in ("current", "zero_prefix", "no_capability", "no_capability_idle"):
            a3, query, _ = self.cases[name]
            self.assertEqual(a3["settings"], [0, 1] if name == "zero_prefix" else [1, 0])
            self.assertEqual(a3["mf"], int(name in ("current", "no_capability")))
            self.assertEqual(a3["reached_send"], not a3["mf"])
            self.assertTrue(query["reached_send"])
        blocked, allowed = (self.cases[c][0] for c in ("default_channel", "default_current"))
        self.assertEqual((blocked["mf"], allowed["mf"]), (0, 0))
        self.assertEqual((blocked["packet"], allowed["packet"]), (None, "b0a39001"))

    def test_queue_class_and_state_rejection(self):
        for case, expected in {
            "idle": (0, 0, 0x6508), "first": (0x6505, 0x6505, 0),
            "second": (0x6505,) * 3, "first_mf": (0, 0x6505, 0),
            "state_clear": (0x650A, 0x650A, 0x6508), "first_state_clear": (0x6505, 0x6505, 0x650A),
        }.items():
            self.assertEqual(tuple(r["status"] for r in self.cases[case]), expected)
        for rows in self.cases.values():
            for r in rows:
                if r["status"] in (0x6505, 0x6508):
                    self.assertIsNone(r["packet"])
                    self.assertEqual((r["result"], r["obj_dst"]), (0xA5A5A5A5,) * 2)
                if r["status"] == 0x650A:
                    self.assertIsNotNone(r["packet"])
                    self.assertFalse(r["reached_send"])
                    self.assertEqual(r["result"], 0)

    def test_printed_words_and_d1_pulse(self):
        a3, query, _ = self.cases["idle"]
        d1 = self.cases["first_mf"][2]
        for row, packet, result, pulse in ((a3, "b1a39001", 400, 0), (query, "b1ad0000", 125, 0),
                                           (d1, "d1ad0000", 0x0147007D, 125)):
            self.assertTrue(row["reached_send"])
            self.assertEqual(row["packet"], packet)
            self.assertEqual((row["status"], row["result"], row["pulse"], row["obj_dst"]),
                             (0, result, pulse, 0))


if __name__ == "__main__":
    unittest.main()
