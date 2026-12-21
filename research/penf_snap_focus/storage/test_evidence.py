"""Input-free regression tests for the PEN-F 3101 storage survey."""

from hashlib import sha256
import json
from pathlib import Path
from struct import iter_unpack, unpack_from
import unittest

import probe


HERE = Path(__file__).resolve().parent
DIGEST = "e09138286587a9c912fc471480c1724361954755daad8ef301bf81a9b827f58e"


class StorageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = (HERE / "evidence.json").read_bytes()
        if sha256(raw).hexdigest() != DIGEST:
            raise ValueError("Unexpected storage evidence")
        cls.data = json.loads(raw)

    def test_scope_and_inputs(self):
        manifest = json.loads((HERE.parent / "firmware-decode-manifest.json").read_bytes())
        engine = json.loads((HERE.parent / "penf-build-verified.json").read_bytes())
        self.assertEqual(self.data["main_sha256"], manifest["blocks"][0]["decoded_sha256"])
        self.assertEqual(self.data["resource_sha256"], manifest["blocks"][2]["decoded_sha256"])
        self.assertEqual(self.data["engine_sha256"],
                         engine["sha256"]["toolchains/mn103-gnu-build/penf-mn103"])
        self.assertEqual({r["name"]: (int(r["start"], 16), int(r["end"], 16))
                          for r in self.data["windows"]}, probe.WINDOWS)
        self.assertEqual(self.data["physical_tests"], 0)
        self.assertIs(self.data["persistence_qualified"], False)

    def test_record_ownership_is_unresolved(self):
        survey = self.data["survey"]
        self.assertEqual(self.data["directory"]["records"], 873)
        self.assertEqual((survey["mapped_ids"], survey["unmatched_keys"]), (1722, 20))
        scalars = survey["single_u32"]
        self.assertEqual(set(scalars), {"0x83b4", "0x8844", "0x9954"})
        self.assertEqual(scalars["0x83b4"]["working"], self.data["scalar"]["address"])
        self.assertEqual(scalars["0x83b4"]["key32_hits"], 0)
        self.assertGreater(scalars["0x83b4"]["key16_hits"], 0)
        self.assertFalse(scalars["0x9954"]["zero_default"])
        self.assertGreater(self.data["controls"]["key_8844"]["instructions"], 0)

    def test_bank_partition_and_routing(self):
        survey = self.data["survey"]
        self.assertEqual(survey["distinct_mode_slots"], 1274)
        self.assertEqual(survey["outside_filters"] + survey["part1_seen"]
                         + survey["non_hsl_first_only"] + 36, 1274)
        self.assertEqual((survey["filters"], survey["distinct_tables"]), (54, 24))
        self.assertEqual((survey["same_lists"], survey["unnamed_same_lists"]), (332, 50))
        self.assertEqual(self.data["copies"]["pairs"], [[i, i + 4] for i in range(1, 5)])
        rows = self.data["copies"]["banks"]
        self.assertEqual([r["bank"] for r in rows], list(range(9)))
        self.assertEqual(len({r["active_sha256"] for r in rows}), 9)
        self.assertEqual(self.data["alternate"]["address"], hex(0x61B938B8 + (1274 + 19) * 4))

    def test_filter_reset_and_diagnostic_controls(self):
        self.assertEqual([(r["bank"], r["submode"], r["save"], r["selected"], r["second_part"])
                          for r in self.data["filters"]],
                         [(1, 0, True, 856, 0), (1, 0, False, 856, 0),
                          (5, 2, True, 855, 167), (5, 2, False, 855, 167)])
        resets = self.data["resets"]
        self.assertEqual((resets["current_ids"], resets["prefix_ids"]), (855, 1274))
        self.assertTrue(resets["global_preserved"] and resets["alternate_defaulted"])
        controls = self.data["controls"]
        self.assertEqual(controls["rejected_id"], 1274)
        self.assertEqual([(c["comparison"], c["changed"]) for c in controls["diagnostic"]],
                         [(0, True), (1, False)])

    def test_store_boundaries(self):
        for name in ("scalar", "alternate"):
            case = self.data[name]
            self.assertEqual(case["stop"], "0x600720e1")
            self.assertTrue(case["flip_rejected"])
            steps = ("unchanged", "write", "prepare", "reload", "read", "corruption")
            self.assertEqual(len({case[k]["inputs_sha256"] for k in steps}), len(steps))
            self.assertTrue(all(case[k]["instructions"] > 0 for k in steps))

    def test_synthetic_checksum_and_bounds(self):
        work = probe.initial()
        self.assertEqual(unpack_from("<H2xI", work), (0x54, 7))
        self.assertEqual(sum(v for v, in iter_unpack("<H", work)) % 65536, 0)
        for address in (probe.MODE - 1, probe.MODE + probe.SIZE - 3):
            with self.assertRaises(AssertionError):
                probe.replace(work, address, bytes(4))


if __name__ == "__main__":
    unittest.main()
