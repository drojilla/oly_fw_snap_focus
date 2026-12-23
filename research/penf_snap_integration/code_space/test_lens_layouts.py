"""Rebuild all synthetic table layouts without stock files or GNU tools."""

import json
import unittest
from unittest.mock import Mock

import lens_layouts as study
import native_sizes as native
from calibration_loading import lens_table


class LensLayouts(unittest.TestCase):
    def test_pinned_gnu_captures(self):
        raw = study.SAVED.read_bytes()
        self.assertEqual(study.digest(raw), lens_table.LAYOUT_HASH)
        saved = json.loads(raw)
        self.assertTrue(saved["synthetic"])
        self.assertFalse(saved["qualified"])
        self.assertEqual(saved["physical_tests"], 0)
        for count, item in saved["layouts"].items():
            for design in ("first", "hybrid"):
                steps = item[design].pop("steps", None)
                self.assertEqual(steps, None if (count, design) == ("4", "hybrid") else 140)
        self.assertEqual(study.report(native=False), saved)

    def test_only_section_one_changes(self):
        baseline = json.loads((study.HERE / "linked.json").read_bytes())["layouts"]
        for count, item in json.loads(study.SAVED.read_bytes())["layouts"].items():
            extra = (int(count) - 1) * 44
            self.assertEqual(item["table_bytes"], 60 + extra)
            for name in ("first", "hybrid"):
                current = item[name]
                rows = current["sections"]
                for key, original in baseline[name]["sections"].items():
                    if key == "1":
                        self.assertEqual(rows[key]["bytes"], original["bytes"] + extra)
                        self.assertEqual(rows[key]["slack"], original["slack"] - extra)
                    else:
                        self.assertEqual(rows[key], original)
                self.assertEqual(current["bytes"], sum(row["bytes"] for row in rows.values()))
                self.assertEqual(current["slack"], 7232 - current["bytes"])
                self.assertEqual(current["arithmetic_fit"], (count, name) != ("4", "hybrid"))

    def test_total_space_cannot_cover_section_overflow(self):
        bounds, plan = study.link.study()
        count, data = list(study.tables())[-1]
        self.assertEqual(count, 4)
        parts = study.groups(plan, "hybrid", data)
        linked = study.link.assemble(bounds, parts)
        self.assertEqual(7232 - sum(len(data) for _, data in linked.values()), 244)
        with self.assertRaisesRegex(ValueError, "Section 1 exceeds its interior by 40 bytes"):
            study.link.measure(bounds, linked)


class NativeSizes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pin = "4459be8efe66ba3f4e12160d54a1131cfef22e6cdece5dc929c3b3b75285fde7"
        cls.gnu = json.loads(native.checked(native.SAVED, pin))
        cls.rows = json.loads(study.SAVED.read_bytes())["layouts"]

    def test_measurement_inputs(self):
        self.assertEqual(self.gnu["source_sha256"], study.digest((study.HERE / "native_sizes.py").read_bytes()))
        self.assertEqual(self.gnu["layouts_sha256"], study.digest(study.SAVED.read_bytes()))
        self.assertEqual(self.gnu["linked_sha256"], study.digest((study.HERE / "linked.json").read_bytes()))
        self.assertEqual(self.gnu["study_sha256"], study.link.STUDY)
        self.assertEqual(self.gnu["tools"], native.TOOLS)
        self.assertEqual(self.gnu["assembler_flags"], native.AS)
        self.assertEqual(self.gnu["linker_flags"], native.LD)
        self.assertFalse(self.gnu["release_qualified"])
        self.assertEqual(self.gnu["physical_tests"], 0)

    def test_only_emitted_inputs_have_object_sizes(self):
        parts = study.link.components()
        parts.update({f"calibration_{n}": data for n, data in study.tables()})
        self.assertEqual(parts.keys(), self.gnu["units"].keys())
        for name, data in parts.items():
            text = 1825 if name == "controller" else 0
            self.assertEqual(self.gnu["units"][name], dict(sha256=study.digest(data), text=text,
                             rodata=len(data) - text, data=0, bss=0))

    def test_measured_subset_and_reserved_margins(self):
        keys = ("1", "2", "3", "4", "5", "6", "8")
        for count, item in self.rows.items():
            measured = item["measured_sd_a"]
            extra = (int(count) - 1) * 44
            self.assertIsNone(measured["release_slack"])
            self.assertEqual(measured["bytes"], 2396 + extra)
            self.assertEqual(measured["slack_before_reservations"], 4836 - extra)
            self.assertEqual(measured["reserved"], 4460)
            self.assertEqual(self.gnu["sd_option_a"][count], dict(measured_bytes=2396 + extra,
                             reserved_link="section 1 overflow" if count == "4" else "matched"))
            sections = measured["sections"]
            self.assertEqual(set(sections), set(keys))
            for key, reserved, slack in zip(keys, (1240, 796, 1252, 240, 724, 208, 0),
                                            (92 - extra, 52, 44, 32, 16, 80, 60), strict=True):
                row = sections[key]
                self.assertEqual(row["reserved"], reserved)
                self.assertEqual(row["slack_before_reservations"], reserved + slack)
                self.assertEqual(row["text"], 1825 if key == "8" else 0)
                self.assertEqual(row["rodata"], {"1": 60 + extra, "5": 504}.get(key, 0))
                self.assertEqual(row["padding"], {"5": 4, "8": 3}.get(key, 0))
                self.assertEqual((row["data"], row["bss"]), (0, 0))
                self.assertEqual(item["hybrid"]["sections"][key]["slack"], slack)

    def test_leaf_and_synthetic_stack_are_separate_from_stock(self):
        self.assertEqual(self.gnu["controller_stack"], dict(instructions=764, branch_targets=115,
                         callees=[], local_bytes=0, call_frame=4, stack_mapping=8, stock_high_water=None))
        code = study.link.components()["controller"][-3:]
        self.assertEqual(native.controller_stack("0:\tdf 00 04\tret\t[],4", code)["call_frame"], 4)

    def test_stop_on_unreviewed_operations_and_bad_transfers(self):
        for op in ("mov\t(80,a1),d0", "mov\td0,(a1)", "mov\t(108,a0),d0", "mov\t(sp),d0",
                   "call\t0", "jmp\t2", "jmp\t0", "jmp\t5"):
            listing = f"0:\t00\t{op}\n1:\tdf 00 04\tret\t[],4"
            with self.subTest(op=op), self.assertRaises(ValueError):
                native.controller_stack(listing, bytes((0, 0xdf, 0, 4)))

    def test_unresolved_symbol_stops_before_linking(self):
        gnu = Mock()
        gnu.run.return_value = "controller T 0 1825\nunknown U\n"
        with self.assertRaisesRegex(AssertionError, "controller.o symbols"):
            native.GNU.inspect(gnu, "controller.o", ["controller T 0 1825"])
        gnu.run.assert_called_once()


if __name__ == "__main__":
    unittest.main()
