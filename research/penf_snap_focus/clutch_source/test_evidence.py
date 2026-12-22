"""Input-free checks on PEN-F E122 3101 MF sources and loss schedules."""

from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from test_snap_focus_session import FIXTURE, FN1_PRESS, confirm, key, mounted


DIGEST = "d9a44b9f8e993ade8ebd3d2be7df2ad41df3e50f7c2f6adcc25dec0f8fa0bb1d"
MF, ON, OFF = 0x02021519, 0xE7, 0xE8


class SourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = (HERE / "evidence.json").read_bytes()
        if sha256(raw).hexdigest() != DIGEST:
            raise ValueError("Unexpected MF source evidence")
        cls.report = json.loads(raw)

    def test_scope_and_inputs(self):
        manifest = json.loads((HERE.parent / "firmware-decode-manifest.json").read_bytes())
        engine = json.loads((HERE.parent / "penf-build-verified.json").read_bytes())
        self.assertEqual(self.report["container_sha256"], manifest["source_sha256"])
        self.assertEqual(self.report["firmware_sha256"], manifest["blocks"][0]["decoded_sha256"])
        self.assertEqual(self.report["base"], manifest["block0_analysis_base"])
        self.assertEqual(self.report["engine_sha256"], engine["sha256"]["toolchains/mn103-gnu-build/penf-mn103"])
        self.assertEqual(len({w["name"] for w in self.report["windows"]}), 57)
        for w in self.report["windows"]:
            self.assertLess(int(w["start"], 16), int(w["end"], 16))
            self.assertRegex(w["sha256"], r"^[0-9a-f]{64}$")
        cases = [self.report[k] for k in ("initial_mf", "board_boundary", "body_clear")]
        for group in ("initial_ui", "generic", "board", "filtered", "settings", "updates", "lifecycle"):
            cases.extend(self.report[group])
        self.assertEqual(len(cases), 68)
        for row in cases:
            self.assertRegex(row["inputs"], r"^[0-9a-f]{64}$")
            for item in row.values():
                if isinstance(item, dict):
                    self.assertRegex(item["inputs"], r"^[0-9a-f]{64}$")

    def test_reference_inventory(self):
        refs = self.report["references"]
        sites = refs["relative"]
        self.assertEqual(refs["literals"]["0x6184d759"], [])
        self.assertEqual([int(x, 16) - 2 for x in refs["literals"]["0x6184d758"]],
                         [0x6015C2AE, 0x6015D008, 0x6015D014, 0x6015D2D5, 0x6015D2E0,
                          0x6015D395, 0x6015D3A0, 0x6015E421, 0x6015E511])
        self.assertEqual(sites["0x6015c224"], ["0x60155fe6"])
        self.assertEqual(sites["0x6015cfdc"], ["0x60156708", "0x6017c9a9"])
        self.assertEqual(sites["0x6015d1d9"], ["0x6015673a", "0x60156ccf"])
        self.assertEqual(len(sites["0x6015d354"]), 8)
        self.assertEqual(len(refs["inline_presence_clears"]), 56)
        self.assertCountEqual(refs["cleanup_calls"].values(), sites["0x601566d8"])
        self.assertEqual(len(refs["cleanup_calls"]), 43)
        self.assertEqual(sites["0x60199dee"], ["0x60199967"])
        self.assertEqual(sites["0x6019a482"], ["0x601991c7", "0x6019a479"])

    def test_distinct_initializers_and_high_byte_guard(self):
        init = self.report["initial_mf"]
        self.assertEqual((init["low"], init["high"]), (255, 0xA5))
        self.assertCountEqual([(r["variant"], r["saved"], r["pending"], r["logical"])
                               for r in self.report["initial_ui"]], [(0, 0, 0, OFF), (1, 0, 0, OFF)])
        guard, = [r for r in self.report["updates"] if r["high"]]
        self.assertEqual((guard["high"], guard["level"], guard["previous"]), (0xA5, 1, 0))
        self.assertIsNone(guard["ui"]["argument"])

    def test_transferred_and_retained_bits_reach_ui(self):
        remaining = set(product(("lv", "d1"), (0, 1), (False, True), (0, 1)))
        for r in self.report["updates"][:16]:
            source, bit = r["source"], r["offered"] & 1
            old, inhibited = r["previous"], r["inhibited"]
            remaining.remove((source, bit, inhibited, old))
            level = 1 - bit if inhibited else bit
            self.assertEqual(r["copies"], 0 if inhibited else {"lv": 30, "d1": 4}[source])
            self.assertEqual((r["observed"] & 1, r["level"]), (level, level))
            self.assertEqual(r["observed"] & ~1, 0x100 if source == "lv" else 0x180)
            ui = r["ui"]
            if level == old:
                self.assertIsNone(ui)
            else:
                self.assertEqual((ui["argument"], ui["delivered"]), (1 - level, MF))
                self.assertEqual((ui["before"], ui["after"]), (OFF - old, OFF - level))
        self.assertFalse(remaining)

    def test_id_channel_and_private_flag(self):
        rows = self.report["updates"]
        self.assertCountEqual([r["identity"] for r in rows[16:27] if r["level"]],
                              [0x01080000, 0x01080001, 0x01010001, 0x00030001])
        matrix = set(product((0xB0A, 0x100A, 0x110A), (0x101, 0x10000100), (False, True)))
        for r in rows[27:39]:
            case = r["channel"], r["observed"], r["disabled"]
            matrix.remove(case)
            flag = int(case == (0x110A, 0x10000100, False))
            self.assertEqual(r["private"], flag)
            self.assertEqual(r["level"], r["observed"] & 1 if r["channel"] == 0xB0A else flag)
        self.assertFalse(matrix)
        self.assertEqual([(r["identity"], r["level"], r["private"]) for r in rows[39:42]],
                         [(0x10010006, 1, 0), (0x10110002, 1, 0), (0x10010002, 0, 0)])

    def test_parameter_gates_setup_bit_28(self):
        remaining = set(product((0, 1), repeat=2))
        for r in self.report["settings"]:
            requested = r["parameter"]
            remaining.remove((requested, r["initial_disabled"]))
            self.assertEqual(r["change"], (1 - requested) != r["initial_disabled"])
            self.assertEqual((r["level"], r["published"]), (requested, bool(requested)))
        self.assertFalse(remaining)

    def test_body_boundary_and_trouble_order(self):
        boundary = self.report["board_boundary"]
        self.assertEqual(boundary["irq"], 117)
        self.assertEqual([(s["pc"], s["first_unmapped"]) for s in boundary["stops"]],
                         [("0x6007d6db", "0x98e00050"), ("0x6007d43c", "0x98e00058")])
        remaining = set(product((0, 1), repeat=2))
        for r in self.report["board"]:
            remaining.remove((r["variant"], r["bit"]))
            self.assertEqual((r["queued"], r["selected"]),
                             ("0x6017c9e2", "0x6017c9f7") if r["bit"] else ("0x6017c909", "0x6017c91e"))
        self.assertFalse(remaining)
        body = self.report["body_clear"]
        self.assertEqual((body["presence"], body["mf"]), ([1, 0], [0, 1]))
        self.assertEqual((body["trouble"]["slot"], body["trouble"]["logical"]), (0, 0x18))
        self.assertEqual((body["ui"]["argument"], body["ui"]["delivered"]), (0, MF))

    def test_generic_group_write_and_getter_filters(self):
        remaining = set(product((0, 1), repeat=2))
        for r in self.report["generic"]:
            level = r["level"]
            remaining.remove((r["variant"], level))
            self.assertEqual((r["pending"], r["before"], r["after"]), (1 - level, ON + level, OFF - level))
        self.assertFalse(remaining)
        self.assertCountEqual([(r["source"], r["saved"], r["logical"]) for r in self.report["filtered"]],
                              list(product(("key", "event"), (0, 1), (OFF,))))

    def test_loss_then_setup_with_outstanding_work(self):
        remaining = set(product((0, 1), repeat=2))
        for r in self.report["lifecycle"]:
            old, new = r["previous"], r["remount"]
            remaining.remove((old, new))
            self.assertEqual(r["presence"], [1, 0, 1])
            self.assertEqual(r["setup_state"], 0x8000 | new)
            self.assertEqual(r["levels"], [old, old, 1, 1, 1, new])
            self.assertFalse(r["loss_edge"])
            self.assertEqual(r["setup_edge"], new == 0)
            self.assertEqual(r["handlers"], ["0x6015df08", "0x6015e09c", "0x6015ca83", "0x6015cad2",
                                             "0x6015ca83", "0x6015cad2", "0x6015e09c"]
                             + ([] if new else ["0x6015df08"]))
            for slot, notice in ((2, r["loss_notice"]), (4, r["setup_notice"])):
                self.assertEqual((notice["slot"], int(notice["raw"], 16), notice["logical"]),
                                 (slot, 0x04060000, 0x16))
            self.assertEqual((r["early"]["argument"], r["late"]["argument"]), (0, 1 - new))
            self.assertEqual(r["late"]["delivered"], MF if old != new else None)
            self.assertEqual((r["late"]["after"], r["delayed_snapshot"]["after"]), (OFF - new, ON))
        self.assertFalse(remaining)

    def test_model_requires_fresh_clearance_after_loss(self):
        row, = [r for r in self.report["lifecycle"] if r["previous"] == r["remount"] == 0]
        self.assertIsNone(row["late"]["delivered"])
        session = mounted("C-AF")
        confirm(session)
        old = session.session
        session.observe_lens(None, input_sequence=9)
        self.assertFalse(session.active)
        self.assertEqual(session.mode, "C-AF")
        new = session.observe_lens("fixture", FIXTURE, input_sequence=10)
        self.assertNotEqual(new, old)
        session.manual_switch(old, 11, False)
        self.assertIsNone(session.manual)
        self.assertIsNone(key(session, FN1_PRESS, 12))


if __name__ == "__main__":
    unittest.main()
