"""Rebuild all synthetic table layouts without stock files or GNU tools."""

import json
import unittest

import lens_layouts as study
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


if __name__ == "__main__":
    unittest.main()
