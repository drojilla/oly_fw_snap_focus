"""Check the static PEN-F 3101 variant comparison without vendor inputs."""

from hashlib import sha256
import json
import unittest

import audit


class VariantEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = (audit.HERE / "evidence.json").read_bytes()
        if sha256(raw).hexdigest() != "1b95de9e4647e959722c48b3c37be0ca302484e602eafd261acb001d7944131a":
            raise ValueError("Unexpected variant evidence")
        cls.data = json.loads(raw)
        cls.patch, cls.ranges = audit.manifest()

    def test_components_and_claims(self):
        stock = json.loads((audit.FOCUS / "firmware-decode-manifest.json").read_bytes())
        self.assertEqual(self.patch["stock_sha256"], stock["source_sha256"])
        self.assertEqual(self.patch["release"], "alpha-20261017")
        self.assertEqual(self.data["patch_sha256"], audit.PATCH_SHA256)
        main, osd = stock["blocks"][:2]
        self.assertEqual([main["kind"], osd["kind"]], ["0x100", "0x101"])
        self.assertEqual(self.data["main_sha256"], main["decoded_sha256"])
        self.assertEqual(self.data["osd_sha256"], osd["decoded_sha256"])
        self.assertEqual(main["payload_size"] + 64, 21364736)
        self.assertEqual(main["payload_size"] + osd["payload_size"] + 128, self.patch["package_bytes"])
        slot = self.data["osd_slot"]
        self.assertEqual(slot["start"], self.patch["value_bitmap"]["offset"])
        self.assertEqual(int(slot["end"], 16) - int(slot["start"], 16), self.patch["value_bitmap"]["size"])
        self.assertEqual(len(self.ranges), self.data["main_ranges"])
        self.assertTrue(all(a[1] <= b[0] for a, b in zip(self.ranges, self.ranges[1:])))
        self.assertEqual(sum(b - a for a, b, _ in self.ranges), self.data["span_bytes"])

    def test_supplement_intersections(self):
        studies = audit.supplements(self.ranges)
        self.assertEqual(studies, self.data["supplements"])
        self.assertEqual(sum(r["count"] for r in studies.values()), 415)
        hits = [h["field"] for row in studies.values() for h in row["hits"]]
        self.assertCountEqual(hits, ["persist_commit_hook", "hsl_get_pointer", "hsl_get_pointer"])

    def test_section_margins_and_contiguity(self):
        for row, end in zip(self.data["sections"], audit.ENDS, strict=True):
            self.assertEqual(int(row["end"], 16), end)
            self.assertEqual(audit.budget(end - row["suffix_bytes"], end, self.ranges), row["budget"])
        budgets = {row["section"]: row["budget"] for row in self.data["sections"] if row["budget"]}
        # Size of the isolated function at 2167ceb, before any camera adapter.
        for measure in ("interior", "largest"):
            self.assertEqual([k for k, b in budgets.items() if b[measure] >= 1819], [8])
        self.assertEqual(budgets[8]["largest"] - 1819, 69)
        self.assertEqual(budgets[3]["largest"], 16)

    def test_clipping_and_touching_endpoints(self):
        ranges = [(0, 64, "before"), (80, 90, "first"), (90, 100, "next"),
                  (180, 200, "clipped"), (200, 256, "after")]
        self.assertEqual(list(audit.intersections(64, 192, ranges)),
                         [(80, 90, "first"), (90, 100, "next"), (180, 192, "clipped")])
        result = audit.budget(0, 256, ranges)
        self.assertEqual((result["hsl"], result["remaining"], result["largest"]), (32, 96, 80))
        with self.assertRaises(ValueError):
            audit.budget(0, 256, [(64, 100, "left"), (99, 101, "overlap")])


if __name__ == "__main__":
    unittest.main()
