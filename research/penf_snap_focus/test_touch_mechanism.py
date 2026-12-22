"""Check the saved PEN-F 3101 touch trials without private inputs."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
DIGEST = "c21f6c368c9ed92a6d0af4d29d760a8800ea418d413b84a1fd89bad7af31a758"


class TouchMechanism(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = (HERE / "touch_mechanism/evidence.json").read_bytes()
        if sha256(data).hexdigest() != DIGEST:
            raise ValueError("Unexpected touch evidence")
        cls.report = json.loads(data)

    def test_scope_and_inventory(self):
        blocks = json.loads((HERE / "firmware-decode-manifest.json").read_text())["blocks"]
        build = json.loads((HERE / "penf-build-verified.json").read_text())
        r = self.report
        self.assertEqual(r["main_sha256"], blocks[0]["decoded_sha256"])
        self.assertEqual(r["resource_sha256"], blocks[2]["decoded_sha256"])
        self.assertEqual(r["engine_sha256"], build["sha256"]["toolchains/mn103-gnu-build/penf-mn103"])
        self.assertEqual(r["physical_tests"], 0)
        self.assertIs(r["backend_executed"], False)
        self.assertIs(r["suppression_qualified"], False)
        self.assertEqual(r["inventory"]["filters"], 54)
        self.assertEqual(r["inventory"]["dependencies"], [24, 44, 15210, 4])
        self.assertEqual(len(set(r["reads"]["sites"])), 10)
        self.assertEqual(r["reads"]["cases"], 30)

    def test_status_69_is_independent_of_acceptance(self):
        rows = self.report["cycles"]
        for pc in ("0x60d2140d", "0x60d2b4db"):
            for busy in (False, True):
                group = [r for r in rows if r["start"] == pc and r["busy"] == busy]
                self.assertEqual([r["before"] for r in group], [0, 1, 2])
                self.assertEqual([r["after"] for r in group], [0, 1, 2] if busy else [2, 0, 1])
                for r in group:
                    self.assertEqual(r["result"], "0xf0000058" if busy else "0x0")
                    self.assertEqual(r["status"], 69)
                    self.assertLessEqual(r["run"][0], self.report["gui_cap"])

    def test_current_live_and_shadow(self):
        rows = self.report["snapshots"]
        self.assertEqual(len(rows), 12)
        for row in rows:
            current, live = row["current"], row["live"]
            self.assertEqual(row["gui_current_live"], [current, current, live])
        self.assertEqual([r["current"] for r in rows[9:]], [3, 255, 1])
        self.assertEqual(rows[-1]["shadow"], 0)
        self.assertEqual(rows[-1]["gui_current_live"], [1, 1, 1])
        self.assertEqual(sum(r["runs"]["cases"] for r in rows), 37)

    def test_consistency_can_reverse_a_current_only_override(self):
        rows = self.report["consistency"]
        self.assertEqual([r["context"] for r in rows], [{}, {"24": 36}, {"44": 1}])
        self.assertEqual([r["current_by_live"] for r in rows], [[0, 1, 2], [0, 0, 0], [0, 2, 2]])
        for row in rows:
            self.assertEqual((row["runs"]["cases"], row["corrections"]), (9, 6))

    def test_viewer_and_eligibility(self):
        for state, expected in ((3, [2, 4, 6]), (25, [3, 5, 7])):
            rows = [r for r in self.report["viewer"] if r["state"] == state]
            self.assertEqual([r["value"] for r in rows], [0, 1, 2])
            self.assertEqual([r["index"] for r in rows], expected)
        self.assertEqual([(r["eligible"], r["table_result"]) for r in self.report["eligibility"]],
                         [(1, 0), (0, 1), (0, 0)])

    def test_off_does_not_exclude_shooting_status(self):
        rows = self.report["alternate"]
        self.assertEqual(len(rows), 8)
        for r in rows:
            start = r["start"] == "0x60d2e7c7"
            emits = r["bracket"] and (not start or r["level"] == 12)
            self.assertEqual(r["status"], (57 if start else 59) if emits else None)

    def test_restore_can_fail_or_need_a_second_save(self):
        edits = self.report["explicit"]
        self.assertEqual([r["after"] for r in edits], [[0, 0], [1, 1], [1, 1], [0, 0]])
        for r in edits:
            self.assertEqual(r["after"], [r["before"] if r["busy"] else r["requested"]]*2)
        for name, pair in (("current_only", [0, 1]), ("live_only", [1, 0]),
                           ("both", [0, 0]), ("restore_after_save", [1, 1])):
            case = self.report["saves"][name]
            self.assertEqual(case["stop"], "0x600720e1")
            self.assertEqual(case["counter"], 9 if name == "restore_after_save" else 8)
            self.assertEqual(case["reloaded"], pair)
            self.assertIs(case["flip_rejected"], True)
            for step in ("unchanged", "prepare", "reload", "corruption"):
                limit = 2500000 if step in ("unchanged", "prepare") else 1000000
                self.assertTrue(0 < case[step]["instructions"] <= limit)


if __name__ == "__main__":
    unittest.main()
