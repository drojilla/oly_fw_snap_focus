"""Audit PEN-F 3101 touch and focus bracket evidence without private inputs."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
DIGEST = "ba855c8294657dbade57bc52bdab94f1a459844e5f6008791b2442a4a75672ec"


class TouchBracket(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = (HERE / "touch_bracket/evidence.json").read_bytes()
        if sha256(raw).hexdigest() != DIGEST:
            raise ValueError("Unexpected touch bracket evidence")
        cls.r = json.loads(raw)

    def test_scope_and_caps(self):
        blocks = json.loads((HERE / "firmware-decode-manifest.json").read_text())["blocks"]
        build = json.loads((HERE / "penf-build-verified.json").read_text())
        r = self.r
        self.assertEqual(r["main_sha256"], blocks[0]["decoded_sha256"])
        self.assertEqual(r["resource_sha256"], blocks[2]["decoded_sha256"])
        self.assertEqual(r["engine_sha256"], build["sha256"]["toolchains/mn103-gnu-build/penf-mn103"])
        for name in ("admission_qualified", "continuous_execution", "backend_executed"):
            self.assertIs(r[name], False)
        self.assertEqual(r["physical_tests"], 0)
        self.assertEqual(r["cap"], 15000)
        runs = [r["setup"]["initializer"], r["setup"]["subapp"]]
        for group in (r["setup"]["switches"], r["settings"]["limits"], r["matrix"],
                      r["controls"], r["variations"], r["application"], r["sequence"], r["take"]):
            runs.extend(row["run"] for row in group)
        for row in r["settings"]["linkage"] + r["lens"]:
            runs.extend(row["runs"])
        self.assertEqual(len(runs), 146)
        for steps, fingerprint in runs:
            self.assertTrue(0 < steps <= r["cap"])
            self.assertRegex(fingerprint, r"^[0-9a-f]{64}$")

    def test_setting_and_count_are_distinct(self):
        settings = self.r["inventory"]["settings"]
        self.assertEqual(settings["864"], dict(name="MODE_BRACKET_MF_ONOFF", key="0x8d91", width=1,
                                                current="0x61b960b2", live="0x61b9324c", reset=0))
        self.assertEqual(settings["1195"]["key"], "0x96e2")
        self.assertEqual([x["rule"] for x in self.r["settings"]["limits"]], [256, 0])
        checks = self.r["settings"]["linkage"]
        self.assertEqual([x["flag"] for x in checks], [0, 0, 0, 32768, 32768])
        self.assertEqual([x["pending"] for x in checks], [None, None, None, [1195, 5], None])

    def test_direct_and_cleanup_paths(self):
        groups = {}
        for row in self.r["matrix"]:
            key = row["settings"]["bracket"], row["prior"]
            groups.setdefault(key, []).append((row["gesture"], row["status"]))
            if row["fallback"]:
                self.assertEqual((row["prior"], row["status"], row["after"]), (12, 59, [255, 0]))
            elif row["status"] in (57, 59):
                self.assertEqual((key[0], row["after"]), (1, [244, 0]))
        expected = {(0, 0): [44]*6, (0, 12): [44, 44, 59, 59, 59, 59],
                    (1, 0): [44, 44, 44, 59, 59, 44], (1, 12): [57, 57, 59, 59, 59, 59]}
        self.assertEqual(groups, {key: list(zip((1, 2, 3, 4, 5, 7), values))
                                  for key, values in expected.items()})

    def test_panel_and_mixed_settings(self):
        controls = self.r["controls"]
        for row in controls:
            if row["gesture"] in (None, 0) or row["settings"].get("panel_on") == 0:
                self.assertEqual((row["action"], row["status"]), (None, 44))
            elif row["point"] in ([720, 479], [-1, 0], [0, 480]) or row["active"] == 14 or not row["match"]:
                self.assertIsNone(row["action"])
                self.assertEqual(row["fallback"], row["gesture"] == 4)
        self.assertEqual([x["status"] for x in controls if "live" in x["settings"]], [44, 44, 57, 59])
        self.assertEqual([x["status"] for x in self.r["variations"]], [57, 59]*11)

    def test_message_depends_on_receiver(self):
        for row in self.r["application"]:
            self.assertNotIn(427, row["current_reads"])
            settings = row["settings"]
            if row["state"] == "0x510c" and row["status"] == 57:
                self.assertEqual((row["handler"], row["stop"]), ("0x60bb0075", "return"))
                self.assertIsNone(row["message"])
            elif settings.get("movie") or settings.get("exposure") == 115:
                self.assertIsNone(row["message"])
            elif row["started"] and row["status"] == 57 and settings:
                self.assertIsNone(row["message"])
            else:
                self.assertEqual(row["message"], [0x4044, int(row["status"] == 59), 0])
        self.assertEqual([x["stop"] for x in self.r["sequence"]],
                         ["0x608350df", "0x60818b81", "return", "0x60839bce"])
        self.assertEqual([x["args"] for x in self.r["take"]], [[4095, 5], [3327, 1], None])

    def test_continuation_can_change_target(self):
        rows = self.r["lens"]
        self.assertEqual([r.get("request_target") for r in rows], [970, 100, 1000, None, None, None, None, 970])
        self.assertEqual([r["index"] for r in rows], [2, 2, 2, 1, 2, 2, 2, 1])
        self.assertEqual(rows[1]["clipped"], 1)
        self.assertEqual(rows[6]["target"], 970)
        self.assertEqual((rows[-1]["force"], rows[-1]["count"], rows[-1]["result"]), (True, 0, 0))


if __name__ == "__main__":
    unittest.main()
