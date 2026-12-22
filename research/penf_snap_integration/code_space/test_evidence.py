"""Input-free checks on the pinned stock 3101 space study."""

from hashlib import sha256
import json
from struct import pack
import unittest

import probe
from afl_assignments import languages
from probe import HERE, budget, catalogue, supply


class SpaceStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = (HERE / "evidence.json").read_bytes()
        if sha256(raw).hexdigest() != "edf61c1e8e986188c13dbe321c84b56574f8fd74c369e31c48a17aa8b7f63d90":
            raise ValueError("Unexpected code space evidence")
        cls.report = json.loads(raw)
        cls.stock = cls.report["supply"]
        cls.rows = cls.stock["sections"]
        cls.sizes = cls.report["controller"]

    def test_pins_and_limits(self):
        manifest = json.loads((probe.FOCUS / "firmware-decode-manifest.json").read_bytes())
        pins = self.report["inputs"]
        self.assertEqual(pins["components"], {b["kind"]: b["decoded_sha256"] for b in manifest["blocks"]})
        self.assertEqual(pins["container_provenance"], manifest["source_sha256"])
        self.assertEqual(pins["engine_sha256"], probe.verify.ENGINE_SHA256)
        self.assertEqual(pins["integration_sha256"], probe.BASELINE)
        self.assertIn("research/penf_snap_focus/snap_focus_notices.py", pins["sources"])
        for path, digest in pins["sources"].items():
            if (probe.ROOT / path).parent == HERE or path.endswith(
                    ("/afl_assignments/languages.py", "/snap_focus_notices.py", "/snap_focus_ui.py",
                     "/calibration_loading/calibration_file.py", "/calibration_loading/evidence.json")):
                self.assertEqual(probe.digest((probe.ROOT / path).read_bytes()), digest)
        self.assertEqual(self.report["physical_tests"], 0)
        self.assertFalse(self.report["release_qualified"] or self.report["hybrid_qualified"])
        self.assertEqual(self.stock["qualified_bytes"], 0)
        self.assertEqual(self.stock["extra_credited"], 0)

    def test_independent_section_totals_and_aliases(self):
        variants = json.loads((probe.LAB / "variants/evidence.json").read_bytes())
        widths = []
        for row, original in zip(self.rows, variants["sections"], strict=True):
            for field in ("section", "destination", "source", "end", "suffix_bytes"):
                self.assertEqual(row[field], original[field])
            a, b = int(row["destination"], 16), int(row["end"], 16)
            if a == b:
                self.assertEqual(row["section"], 7)
                self.assertIsNone(row["budget"])
                widths.append(0)
                continue
            tail = row["budget"]
            self.assertFalse(tail["proven_unused"])
            lo, hi = int(tail["start"], 16), int(tail["end"], 16)
            self.assertEqual((lo, hi), ((b - row["suffix_bytes"] + 79) & ~15, (b - 64) & ~15))
            self.assertEqual(tail["interior"], hi - lo)
            widths.append(hi - lo)
            read = row["load"]["read"]
            self.assertEqual(int(read["destination"], 16), a + supply.ALIAS)
            self.assertEqual(read["bytes"], b - a)
            self.assertEqual(row["load"]["completion_mask"], 1 << (row["section"] - 1))
            self.assertEqual(row["runs"]["ff"]["bytes"], row["suffix_bytes"])
        self.assertEqual(widths, [1392, 848, 1296, 272, 1248, 288, 0, 1888])
        self.assertEqual(sum(widths), self.stock["interior"])
        self.assertEqual(sum(widths), 7232)
        self.assertEqual([r["dispatcher"]["entries"] for r in self.rows[:6]], [0, 0, 11, 39, 63, 14])
        self.assertEqual([r["constructors"]["cases"] for r in self.stock["section3_initializers"]], [11, 11])

    def test_no_credit_for_other_runs(self):
        for kind in ("ff", "zero"):
            total = sum(row["runs"][kind]["bytes"] for row in self.rows + self.stock["outside"])
            self.assertEqual(total, self.stock["main_runs"][kind]["bytes"])
        self.assertEqual(sum(s["runs"]["zero"]["count"] for s in self.rows), 162)
        self.assertEqual(len(self.stock["large_zero_interiors"]), 4)
        for row in self.stock["large_zero_interiors"]:
            self.assertFalse(row["proven_unused"])
            self.assertGreater(row["main_literals"], 0)
        osd = self.stock["osd"]
        self.assertEqual(osd["zero_suffix"] - osd["after_banks"], 64)
        self.assertEqual(osd["credited"], 0)

    def test_clipping_and_unaligned_literals(self):
        data = bytes(255) + b"\xff" * 512
        counts, _ = supply.census(data, 0, 511)
        self.assertEqual(counts["ff"]["bytes"], 256)
        self.assertEqual(counts["zero"]["count"], 0)
        self.assertEqual(counts["zero"]["shorter_16_to_255"], 1)
        a = supply.BASE
        words = [a-1, a, a+3, a+4, a+supply.ALIAS, supply.FLASH, supply.FLASH+supply.ALIAS]
        hits, = supply.literal_hits({"unit": b"!" + pack("<7I", *words)}, [(a, a+4)])
        self.assertEqual([hit[2] for hit in hits], [5, 9, 17, 21, 25])

    def test_copy_and_differential(self):
        self.assertEqual(self.sizes["baseline"]["size"], 2485)
        self.assertEqual(self.sizes["variants"]["inline"]["size"], 1786)
        self.assertEqual(self.sizes["variants"]["table"]["size"], 1673)
        self.assertEqual(self.sizes["variants"]["table"]["ro_bytes"], 88)
        self.assertEqual(self.sizes["baseline"]["event_bytes"], 80)
        self.assertEqual(self.sizes["baseline"]["state_bytes"], 108)
        split = self.sizes["split"]
        self.assertEqual(split["first"] + split["second"], 2485)
        self.assertEqual(split["direct_extra"], 2 * split["crossings"])
        self.assertLess(split["shared_extra"], split["direct_extra"])
        replay = self.report["differential"]
        self.assertEqual((replay["scenarios"], replay["events"], replay["display_frames"],
                          replay["routing"]), (652, 8923, 142, 2692))
        self.assertEqual(set(replay["outcomes"]), {"inline", "table"})
        for row in replay["outcomes"].values():
            self.assertEqual(row["sha256"], replay["model_sha256"])
            self.assertLess(row["max_steps"], 500)
            self.assertEqual((row["events"], row["distinct_inputs"]), (35115, 5323))
            self.assertGreater(row["events"], replay["events"])
        self.assertEqual(probe.digest(probe.verify.BASELINE.read_bytes()), probe.BASELINE)
        self.assertEqual(probe.measurements(), self.sizes)

    def test_owner_policy_and_literal_costs(self):
        rows = json.loads((probe.LAB / "afl_assignments/evidence.json").read_bytes())["languages"]["rows"]
        modes = {"enu": [r["mode"] for r in rows]}
        glyphs = self.report["glyphs"]
        self.assertEqual(glyphs["notice_modes"], modes)
        self.assertEqual(glyphs["selected"], {"enu": 34})
        self.assertEqual(glyphs["notice_bytes"], {"enu": 54})
        self.assertEqual(glyphs["notice_bytes"],
                         {tag: catalogue.wide(pair.values()) for tag, pair in languages.NOTICES.items()})
        self.assertEqual(glyphs["new_font_bytes"], 0)
        self.assertEqual(glyphs["missing"], {})
        self.assertEqual(glyphs["sd_missing"], {})
        self.assertEqual(catalogue.wide(catalogue.DISTANCES), 44)
        self.assertEqual(catalogue.MESSAGES[-3:], ("Lens not supported", "Turn off touch shutter",
                                                   "Turn off focus bracketing"))
        self.assertEqual(catalogue.SD, ("SNAP TEST", "TEST"))
        self.assertEqual(catalogue.costs(), dict(heading=10, messages=244, offsets=16,
                                                 other_states=84, experimental=34))

    def test_budgets_fit_each_fragment_or_fail_closed(self):
        expected = {"en": (1492, 456)}
        self.assertEqual(len(self.report["observation_windows"]), 30)
        for option, margins in expected.items():
            plan = self.report["estimates"][option]
            self.assertEqual(plan, budget.planning(self.rows, self.sizes["variants"]["inline"]["size"]))
            self.assertEqual((plan["first"]["slack"], plan["hybrid"]["slack"]), margins)
            self.assertEqual(min(row["slack"] for row in plan["first"]["sections"].values()), 32)
            self.assertEqual(plan["hybrid"]["sections"]["8"]["slack"], -360)
            for phase in ("first", "hybrid"):
                group = plan[phase]
                self.assertEqual(group["arithmetic_fit"], phase == "first")
                self.assertFalse(group["qualified"])
                self.assertEqual(group["bytes"] + group["slack"], 7232)
                for key, row in group["sections"].items():
                    self.assertEqual(row["bytes"] % 4, 0)
                    self.assertEqual(row["bytes"] + row["slack"], self.rows[int(key)-1]["budget"]["interior"])
                    if group["arithmetic_fit"]:
                        self.assertGreaterEqual(row["slack"], 0)
                self.assertLess(plan["high"][phase + "_margin"], 0)
        ram = self.report["writable_estimate"]
        self.assertEqual(ram["first"]["lock_edges"], 24 * 16)
        self.assertEqual(sum(ram["first"].values()), 756)
        self.assertEqual(sum(ram["sd_extra"].values()), 572)
        self.assertEqual(ram["qualified_bytes"], 0)

    def test_proposed_sd_moves_preserve_totals(self):
        plan = self.report["estimates"]["en"]
        costs = plan["low"]
        sizes = {**costs["ro"], **costs["sd_ro"], **costs["sd_code"]}
        hybrid = plan["hybrid"]["sections"]
        for parser, pool, names, expected in (
                ("3", "5", ("messages", "offsets"), (92, 52, 44, 32, 56, 80, 100)),
                ("5", "3", ("other_states", "labels", "experimental"), (92, 52, 80, 32, 20, 80, 100))):
            margins = {key: row["slack"] for key, row in hybrid.items()}
            for source, target, items in (("8", parser, ("parser",)), (parser, pool, names)):
                for name in items:
                    self.assertIn(name, hybrid[source]["items"])
                    cost = (sizes[name] + 3) & ~3
                    margins[source] += cost
                    margins[target] -= cost
            self.assertEqual(tuple(margins[key] for key in sorted(margins)), expected)
            self.assertEqual(sum(margins.values()), plan["hybrid"]["slack"])

    def test_local_shortage_cannot_borrow_aggregate_margin(self):
        capacity = {row["section"]: row["budget"]["interior"] for row in self.rows if row["budget"]}
        plan = budget.layout(capacity, 2485, False)
        self.assertGreater(plan["slack"], 0)
        self.assertLess(plan["sections"]["8"]["slack"], 0)
        self.assertFalse(plan["arithmetic_fit"])
        self.assertFalse(plan["qualified"])


if __name__ == "__main__":
    unittest.main()
