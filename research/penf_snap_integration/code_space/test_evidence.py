"""Input-free checks on the pinned stock 3101 space study."""

import json
from struct import pack, unpack
import unittest

import binutils_check
import link_layout
import probe
from afl_assignments import languages
from probe import HERE, budget, catalogue, supply
from snap_focus_calibration import PRESETS_MM
from snap_focus_ui import DISTANCE_UNIT, STRIP_LABELS, _STATUS_LABELS, display_snap


LINKED = "36bada5f47c3b2e3f595bcb60c996a2f34969253801d6063b709c5b8114e928e"


class SpaceStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(probe.checked(HERE / "evidence.json", link_layout.STUDY))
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
        self.assertEqual(self.sizes["baseline"]["size"], 2526)
        self.assertEqual(self.sizes["variants"]["inline"]["size"], 1825)
        self.assertEqual(self.sizes["variants"]["table"]["size"], 1712)
        self.assertEqual(self.sizes["variants"]["table"]["ro_bytes"], 88)
        self.assertEqual(self.sizes["baseline"]["event_bytes"], 80)
        self.assertEqual(self.sizes["baseline"]["state_bytes"], 108)
        split = self.sizes["split"]
        self.assertEqual(split["first"] + split["second"], 2526)
        self.assertEqual(split["direct_extra"], 2 * split["crossings"])
        self.assertLess(split["shared_extra"], split["direct_extra"])
        replay = self.report["differential"]
        self.assertEqual((replay["scenarios"], replay["events"], replay["display_frames"],
                          replay["routing"]), (685, 9262, 148, 2692))
        self.assertEqual(set(replay["outcomes"]), {"inline", "table"})
        for row in replay["outcomes"].values():
            self.assertEqual(row["sha256"], replay["model_sha256"])
            self.assertLess(row["max_steps"], 500)
            self.assertEqual((row["events"], row["distinct_inputs"]), (35461, 5441))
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
        self.assertEqual(glyphs["infinity_missing_modes"], [r["mode"] for r in rows if not r["infinity"]])
        self.assertEqual(glyphs["infinity_missing_modes"], list(range(34)))
        self.assertEqual(catalogue.wide(catalogue.DISTANCES), 116)
        self.assertEqual(catalogue.MESSAGES[-3:], ("Lens not supported", "Turn off touch shutter",
                                                   "Turn off focus bracketing"))
        self.assertEqual(catalogue.SD, ("SNAP TEST", "TEST"))
        self.assertEqual(catalogue.costs(), dict(heading=10, messages=244, offsets=16,
                                                 other_states=84, experimental=34))

    def test_display_fragments_are_audited_budgeted_and_linked(self):
        audit = self.report["glyphs"]
        fragments = {DISTANCE_UNIT, *STRIP_LABELS}
        required = set(audit["required"])
        self.assertEqual(STRIP_LABELS, ("0.3", "0.5", "1", "2", "3", "5", "INF"))
        for source, heading in (("BIN", catalogue.HEADING), ("SD", catalogue.SD[0])):
            covered = required if source == "BIN" else required | set(audit["sd_required"])
            for mm, distance in zip(PRESETS_MM, catalogue.STATUS_DISTANCES, strict=True):
                for state in (*_STATUS_LABELS, "unknown"):
                    view = display_snap(mm, state, source=source)
                    self.assertEqual(view.label, f"{heading} {distance}")
                    fragments.add(view.label.removeprefix(heading + " "))
                    self.assertIn(view.status, (*catalogue.MESSAGES, *catalogue.ERRORS))
                    self.assertFalse(set(map(ord, view.label + view.status)) - covered)
        self.assertFalse(set(map(ord, "".join(fragments))) - required)
        self.assertEqual(fragments, set(audit["distance_fragments"]))
        self.assertCountEqual(fragments, catalogue.DISTANCES)
        linked = link_layout.components()["labels"]
        self.assertEqual(linked.decode("utf-16le").split("\0"), [*audit["distance_fragments"], ""])
        for high in (False, True):
            self.assertEqual(budget.estimates(high)["ro"]["labels"], len(linked))

    def test_budgets_fit_each_fragment_or_fail_closed(self):
        expected = {"en": (1380, 376)}
        self.assertEqual(len(self.report["observation_windows"]), 30)
        for option, margins in expected.items():
            plan = self.report["estimates"][option]
            self.assertEqual(plan, budget.planning(self.rows, self.sizes["variants"]["inline"]["size"]))
            self.assertEqual((plan["first"]["slack"], plan["hybrid"]["slack"]), margins)
            for phase in ("first", "hybrid"):
                group = plan[phase]
                self.assertTrue(group["arithmetic_fit"])
                self.assertEqual(min(row["slack"] for row in group["sections"].values()),
                                 32 if phase == "first" else 16)
                self.assertFalse(group["qualified"])
                self.assertEqual(group["bytes"] + group["slack"], 7232)
                for key, row in group["sections"].items():
                    self.assertEqual(row["bytes"] % 4, 0)
                    self.assertEqual(row["bytes"] + row["slack"], self.rows[int(key)-1]["budget"]["interior"])
                    self.assertGreaterEqual(row["slack"], 0)
                self.assertLess(plan["high"][phase + "_margin"], 0)
        ram = self.report["writable_estimate"]
        self.assertEqual(ram["first"]["lock_edges"], 24 * 16)
        self.assertEqual(sum(ram["first"].values()), 756)
        self.assertEqual(sum(ram["sd_extra"].values()), 572)
        self.assertEqual(ram["qualified_bytes"], 0)

    def test_sd_option_a_preserves_bin_and_moves_only_parser_and_pool(self):
        plan = self.report["estimates"]["en"]
        first = plan["first"]["sections"]
        hybrid = plan["hybrid"]["sections"]
        keys = ("1", "2", "3", "4", "5", "6", "8")
        for sections, used in ((first, (1016, 796, 1052, 240, 920, 0, 1828)),
                               (hybrid, (1300, 796, 1252, 240, 1232, 208, 1828))):
            self.assertEqual(set(sections), set(keys))
            self.assertEqual(tuple(sections[k]["bytes"] for k in keys), used)
            self.assertEqual(sections["8"]["items"], ["controller"])
        pool = ["messages", "offsets"]
        self.assertEqual(first["3"]["items"][-2:], pool)
        self.assertEqual(hybrid["3"]["items"], first["3"]["items"][:-2] + ["parser"])
        self.assertEqual(hybrid["5"]["items"],
                         first["5"]["items"] + ["path", "experimental"] + pool)
        self.assertEqual(hybrid["8"], first["8"])
        self.assertEqual(hybrid["8"]["slack"] - plan["low"]["sd_code"]["parser"], -400)

    def test_linked_sections_match_gnu_captures(self):
        bounds, plan = link_layout.study()
        saved = json.loads(probe.checked(HERE / "linked.json", LINKED))
        self.assertEqual(saved["study_sha256"], link_layout.STUDY)
        self.assertEqual(saved["source_sha256"], probe.digest((HERE / "link_layout.py").read_bytes()))
        self.assertEqual(saved["engine_sha256"], probe.verify.ENGINE_SHA256)
        self.assertFalse(saved["qualified"])
        self.assertEqual(saved["physical_tests"], 0)
        self.assertEqual(saved["table"], dict(code_bytes=1712, ro_bytes=88, steps=151))
        for design, key in (("first", "3"), ("hybrid", "5")):
            groups = link_layout.parts(plan, design)
            linked = link_layout.assemble(bounds, groups)
            rows = link_layout.measure(bounds, linked)
            self.assertEqual(saved["layouts"][design], dict(sections=rows, steps=140))
            for section, row in rows.items():
                for field in ("bytes", "slack"):
                    self.assertEqual(row[field], plan[design]["sections"][section][field])
            inline = self.sizes["variants"]["inline"]
            self.assertEqual(probe.digest(linked["8"][1][:inline["size"]]), inline["sha256"])
            self.assertEqual(linked["8"][1][inline["size"]:], bytes(3))
            text, offsets = linked[key][1][-260:-16], linked[key][1][-16:]
            starts = unpack("<8H", offsets)
            self.assertEqual(starts[0], 0)
            for start, end, message in zip(starts, (*starts[1:], len(text)), catalogue.MESSAGES, strict=True):
                self.assertEqual(text[start:end].decode("utf-16le"), message + "\0")

    def test_linker_limits_and_original_sd_overflow(self):
        bounds, plan = link_layout.study()
        groups = link_layout.parts(plan, "hybrid")
        source, script = binutils_check.inputs(groups, bounds, False)
        for key, row in bounds.items():
            self.assertIn(f'.snap_{key} {row["start"]} :', script)
            self.assertIn(f'SIZEOF(.snap_{key}) <= {row["end"]}', script)
        self.assertEqual(script.count("ASSERT("), len(bounds))
        self.assertIn("parser:\n.space 460,0", source.split(".section .snap_3")[1].split(".section")[0])
        for item in ("messages", "offsets"):
            groups["3"][item] = groups["5"].pop(item)
        groups["8"]["parser"] = groups["3"].pop("parser")
        previous = link_layout.assemble(bounds, groups)
        self.assertEqual(sum(len(data) for _, data in previous.values()), 6856)
        with self.assertRaisesRegex(ValueError, "Section 8 exceeds its interior by 400 bytes"):
            link_layout.measure(bounds, previous)

    def test_local_shortage_cannot_borrow_aggregate_margin(self):
        capacity = {row["section"]: row["budget"]["interior"] for row in self.rows if row["budget"]}
        plan = budget.layout(capacity, 2526, False)
        self.assertGreater(plan["slack"], 0)
        self.assertLess(plan["sections"]["8"]["slack"], 0)
        self.assertFalse(plan["arithmetic_fit"])
        self.assertFalse(plan["qualified"])


if __name__ == "__main__":
    unittest.main()
