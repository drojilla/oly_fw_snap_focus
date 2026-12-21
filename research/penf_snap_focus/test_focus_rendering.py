"""Input-free checks on the independent PEN-F 3101 rendering evidence."""

from hashlib import sha256
import json
from pathlib import Path
import unittest


REPORT = Path(__file__).with_name("rendering-results.json")


class RenderingEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(REPORT.read_bytes())
        cls.cases = cls.report["cases"]

    def test_identity_and_windows(self):
        self.assertEqual(sha256(REPORT.read_bytes()).hexdigest(),
                         "3a13a6e7dce4486b976a17f09e1173f5d2a425a1889df95994634710abff252e")
        self.assertEqual(self.report["base"], "0x60021020")
        self.assertEqual(self.report["firmware_sha256"],
                         "a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4")
        self.assertEqual(self.report["engine_sha256"],
                         "12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267")
        self.assertEqual(len(self.report["windows"]), 66)
        for start, end, digest in self.report["windows"].values():
            self.assertLess(int(start, 16), int(end, 16))
            self.assertRegex(digest, r"^[0-9a-f]{64}$")
        self.assertEqual(sum(map(len, self.cases.values())), 151)
        for group in self.cases.values():
            for case in group:
                self.assertRegex(case["inputs_sha256"], r"^[0-9a-f]{64}$")

    def test_output_is_not_the_tft_field(self):
        devices = self.cases["devices"]
        for name, selector in (("TFT", 2), ("LEGACY_SCP", 3), ("EVF", 5), ("INTERNAL_EVF", 6)):
            self.assertEqual({(r["selector"], r["flag"], r["tft"])
                              for r in devices if r["output"] == name},
                             {(selector, flag, int(selector == 3)) for flag in (0, 1)})
        for r in devices:
            self.assertEqual(r["tft"], int(r["selector"] == 3))
        for r in self.cases["toggles"]:
            self.assertEqual(r["flag"], int(r["selector"] == 6 and r["setting"] != 3
                                            and not r["initial"]))
        self.assertEqual({(r["tft"], r["custom"], r["viewer"]) for r in self.cases["layouts"]},
                         {(0, 0, 0), (0, 1, 0), (1, 0, 0), (1, 1, 13)})

    def test_panel_selection_and_notification(self):
        rows = self.cases["panels"]
        self.assertEqual(len(rows), 24)
        for r in rows:
            mode = (0 if r["tft"] else 5 if r["assist"] == 1 else
                    9 if r["setting"] else 1)
            self.assertEqual(r["mode"], mode)
            self.assertEqual(r["panel"], 13 if mode in (5, 9) else 10)
            self.assertEqual(r["show"], r["previous"] != r["panel"])
            self.assertEqual(r["notify"], int(not r["show"]))

    def test_refresh_and_event_gate(self):
        for r in self.cases["events"]:
            event = r["event"], r["arg"]
            self.assertEqual(r["timer"], event == (0x971E, 1))
            self.assertEqual(r["latch"], int(event != (0x971D, 0x1FA)))
            self.assertEqual(r["redraw"], not r["blocked"] and
                             (not r["disabled"] or r["event"] == 0x971D))
            for field in ("assist", "tft"):
                self.assertEqual(r["viewer_" + field], 0 if r["disabled"] else r[field])

    def test_overlay_inputs(self):
        self.assertEqual(self.cases["registration"][0]["slots"]["51"], "0x60cbc7df")
        rows = self.cases["overlay"]
        self.assertEqual({r["resource"] for r in rows if r["visible"]}, {0xAAA, 0xAAB, 0xF9A})
        for r in rows:
            self.assertEqual(bool(r["visible"]), all((r["option"], r["latch"], r["active"],
                                                     not r["inhibit"])))
            if not r["visible"]:
                self.assertEqual(r["resource"], 0xAAB)  # Previous resource survives hiding.

    def test_numeric_slot_is_magnification(self):
        for r in self.cases["numbers"]:
            self.assertEqual(r["style"], 3 if r["mode"] and not r["assist"] else 2)
            self.assertEqual(r["template"], "0x60eb1578" if r["fraction"] else "0x60eb1570")
            self.assertEqual(r["value"] * 10, (r["integer"] * 10 + r["fraction"]) * r["divisor"])

    def test_storage_and_notification_are_separate(self):
        for r in self.cases["publication"]:
            dirty = r["change"] != "equal"
            self.assertEqual(r["read"], dirty)
            self.assertEqual(r["request"], dirty and bool(r["notify"]))
            self.assertEqual(r["update"], dirty or bool(r["flags_read"]))
            self.assertEqual(r["dirty_byte"], r["key"] // 8)
            self.assertEqual(r["dirty_mask"], 1 << (r["key"] % 8) if dirty else 0)

    def test_icon_requires_a_flag_and_resource(self):
        for r in self.cases["child"]:
            self.assertEqual(r["visible"], int(bool(r["flag"] and r["resource"])))
            self.assertEqual(r["setter"], r["visible"] != r["current"])

    def test_paint_gate_and_resource_precedence(self):
        for r in self.cases["paint"]:
            self.assertEqual(r["draw"], not r["mask"])
            self.assertEqual(r["source"], None if r["mask"] else
                             "override" if r["override"] else "style")


if __name__ == "__main__":
    unittest.main()
