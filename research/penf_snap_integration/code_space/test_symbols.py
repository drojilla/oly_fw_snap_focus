"""Check the saved stock symbol classification without stock files or GNU tools."""

from copy import deepcopy
import json
import re
import unittest

import native_adapters as adapters
from probe import ROOT, digest
import symbols

MAIN = "a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4"
CLIENT = "file_client_60ab6162"


class StockSymbols(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(symbols.SAVED.read_bytes())
        cls.frames = symbols.adapter_frames()

    def test_inputs_and_scope(self):
        report = self.report
        self.assertEqual(report["source_sha256"], digest((symbols.HERE / "symbols.py").read_bytes()))
        self.assertEqual(report["adapters_sha256"], digest(symbols.ADAPTERS.read_bytes()))
        self.assertEqual((report["main_sha256"], report["cpu_base"]), (MAIN, "0x60021020"))
        self.assertEqual(report["objdump_sha256"], symbols.pins.TOOLS[symbols.OBJDUMP])
        self.assertEqual(report["method"], dict(window_limit=symbols.LIMIT, caller_leads=list(symbols.LEADS),
                                                caller_sample=symbols.SAMPLE))
        self.assertEqual((report["executed_stock_instructions"], report["physical_tests"]), (0, 0))

    def test_every_external_name_has_one_outcome(self):
        unresolved = {name for row in adapters.dependencies().values() for name in row}
        bound = {name for names in adapters.STOCK_SITES.values() for name in names.split()}
        self.assertFalse(unresolved & bound)
        self.assertEqual(set(self.report["names"]), unresolved | bound)
        self.assertEqual(len(self.report["names"]), 23)
        self.assertEqual(self.report["counts"], {"resolved": 1, "candidate": 13, "not found": 9})
        self.assertEqual(self.report["resolved"], {CLIENT: "0x60ab6162"})
        self.assertEqual(set(self.frames), set(self.report["names"]))
        for name, row in self.report["names"].items():
            with self.subTest(name=name):
                self.assertEqual(row["outcome"], symbols.NAMES[name]["outcome"])
                self.assertEqual(row["adapter_frames"], self.frames[name])
                symbols.check(name, row, self.frames)
                if name != CLIENT:
                    # Placeholder frames stay until a stock entry fixes the real one.
                    self.assertEqual(row["adapter_frames"], ["[d2,d3,a2,a3],20"])

    def test_resolved_file_client_static_witnesses(self):
        row = self.report["names"][CLIENT]
        entry, = row["entries"]
        self.assertEqual(entry["window"], ["0x60ab6162", "0x60ab6207"])
        self.assertEqual(entry["direct"], {"call f020": 3})
        self.assertEqual(entry["confirmed"], {"call entry,[d2,d3,a2,a3],32": 3})
        self.assertEqual(entry["first_sites"], ["0x60b4b2ec", "0x60b52517", "0x60b733a2"])
        self.assertEqual(entry["returns"], ["ret [d2,d3,a2,a3],32"])
        self.assertEqual(entry["literal_pointers"], 0)
        self.assertEqual(entry["absolute"], ["0x600410de", "0x61606e58"])
        self.assertEqual(entry["callees"], ["0x600233bd", "0x600233fc", "0x6006d323",
                                            "0x6059a278", "0x60ab6350", "0x60ab63e4"])
        self.assertEqual(row["adapter_frames"], ["[d2,d3,a2,a3],32"])
        self.assertIn("0x6006d323", row["hardware"])
        self.assertEqual(self.report["strings"]["File:%s"]["literal_refs"], 1)

    def test_resolution_fails_closed(self):
        base = self.report["names"][CLIENT]

        def entry(**change):
            return lambda row: row["entries"][0].update(change)

        mutations = {
            "other frame": entry(returns=["ret [d2,d3,a2,a3],20"]),
            "two frames": entry(returns=["ret [d2,d3,a2,a3],32", "ret [d2],8"]),
            "unconfirmed": entry(confirmed={}),
            "partly confirmed": entry(confirmed={"call entry,[d2,d3,a2,a3],32": 2}),
            "jump user": entry(direct={"call f020": 3, "jmp": 1}),
            "pointer user": entry(literal_pointers=1),
            "no hardware boundary": lambda row: row.pop("hardware"),
            "no stack": lambda row: row["convention"].pop("stack"),
            "two entries": lambda row: row["entries"].append(row["entries"][0]),
            "unknown outcome": lambda row: row.update(outcome="probable"),
        }
        for label, mutate in mutations.items():
            row = deepcopy(base)
            mutate(row)
            with self.subTest(label), self.assertRaises(ValueError):
                symbols.check(CLIENT, row, self.frames)
        with self.assertRaises(ValueError):
            symbols.check(CLIENT, base, dict(self.frames, **{CLIENT: ["[d2,d3,a2,a3],20"]}))
        candidate = deepcopy(self.report["names"]["need_position_request"])
        candidate.pop("confirm")
        with self.assertRaises(ValueError):
            symbols.check("need_position_request", candidate, self.frames)
        absent = deepcopy(self.report["names"]["need_independent_stop"])
        absent["entries"] = absent["examined"]
        with self.assertRaises(ValueError):
            symbols.check("need_independent_stop", absent, self.frames)

    def test_hardware_and_blocking_boundaries_are_marked(self):
        names = self.report["names"]
        tick = names["need_ui_tick"]
        self.assertEqual(tick["entries"][1]["absolute"], ["0x98900074"])
        self.assertIn("0x98900074", tick["hardware"])
        for name in ("need_lock_and_snapshot", "need_unlock"):
            self.assertEqual(names[name]["entries"][0]["absolute"], ["0x8ff003fc"])
        request = names["need_position_request"]["entries"][0]
        self.assertEqual(request["callees"], ["0x60069138", "0x6017bc8b"])
        self.assertEqual(request["returns"], ["ret [a2],16"])
        for name in ("need_copy_and_eof",):
            for item in names[name]["entries"]:
                if item["address"] != "0x60599595":
                    self.assertIn("0x6006d323", item["callees"])

    def test_candidates_need_more_than_an_address(self):
        for name, row in self.report["names"].items():
            with self.subTest(name=name):
                if row["outcome"] == "candidate":
                    self.assertTrue(row["confirm"])
                    self.assertNotIn("convention", row)
                    # A different frame or argument shape keeps every candidate external.
                    self.assertTrue(all(f"ret {row['adapter_frames'][0]}" not in item["returns"]
                                        for item in row["entries"]))
                if row["outcome"] == "not found":
                    self.assertTrue(row["searched"])
                    self.assertNotIn("entries", row)

    def test_evidence_paths_and_no_listing(self):
        for name, row in self.report["names"].items():
            for path in row["evidence"]:
                self.assertTrue((ROOT / path).is_file(), f"{name} cites {path}")
            for item in row.get("entries", []) + row.get("examined", []):
                self.assertRegex(item["sha256"], r"^[0-9a-f]{64}$")
                start, stop = (int(x, 16) for x in item["window"])
                self.assertLess(start, stop)
                self.assertLessEqual(stop - start, symbols.LIMIT)
        text = symbols.SAVED.read_text()
        self.assertNotIn("\t", text)
        self.assertFalse(re.search(r"\b[0-9a-f]{2}(?: [0-9a-f]{2}){3,}\b", text))

    def test_adapter_links_use_only_the_resolution(self):
        saved = json.loads(adapters.SAVED.read_bytes())
        self.assertEqual(saved["stock_targets"], self.report["resolved"])
        self.assertEqual(saved["sources"]["research/penf_snap_integration/code_space/symbols.json"],
                         digest(symbols.SAVED.read_bytes()))


if __name__ == "__main__":
    unittest.main()
