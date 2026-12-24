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
        pin = "af898367822aefdf0e995558666f0c39406e6e8500d3b5a45f766219e7a14286"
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


class NativeAdapters(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import native_adapters as adapters
        cls.probe = adapters
        saved = json.loads(study.SAVED.read_bytes())
        cls.rows = saved["layouts"]
        cls.report = json.loads(native.checked(adapters.SAVED, saved["adapters_sha256"]))

    def test_adapter_inputs_and_relocation_policy(self):
        report = self.report
        self.assertEqual(report["sources"], self.probe.sources())
        self.assertEqual(report["tools"], native.TOOLS)
        self.assertEqual(report["assembler_flags"], native.AS)
        self.assertEqual(report["partial_flags"], self.probe.PARTIAL_LD)
        self.assertEqual(report["bound_flags"], self.probe.BOUND_LD)
        self.assertEqual(report["stock_targets"], {"file_client_60ab6162": "0x60ab6162"})
        self.assertEqual(report["replay_flags"], native.LD)
        self.assertEqual(report["engine_sha256"], study.verify.ENGINE_SHA256)
        self.assertEqual(set(report["objects"]), set(self.probe.ASSEMBLY))
        self.assertFalse(report["release_qualified"])
        self.assertEqual(report["physical_tests"], 0)

    def test_external_calls_are_counted_but_never_mapped(self):
        units = self.report["units"]
        counts = {name: u["external_calls"] for name, u in units.items() if u["external_calls"]}
        self.assertEqual(counts, self.probe.dependencies())
        self.assertEqual(sum(sum(row.values()) for row in counts.values()), 51)
        self.assertEqual(len({name for row in counts.values() for name in row}), 22)
        stock = {name: u["stock_calls"] for name, u in units.items() if u["stock_calls"]}
        self.assertEqual(stock, {"reader": {"file_client_60ab6162": 1}})
        for key, sites in counts.items():
            self.assertTrue(units[key]["partial"])
            self.assertGreaterEqual(units[key]["bridge"], 7*(sum(sites.values())
                                    + sum(units[key]["stock_calls"].values())))
        for link in self.report["links"].values():
            expected = {"calibrationr"}
            for name, unit in units.items():
                if unit["text"] > unit["bridge"]:
                    expected.add(name + "rx")
                if unit["rodata"]:
                    expected.add(name + "r")
            self.assertEqual(set(link["mapped"]), expected)

    def test_bound_stock_call_encodings_and_section_ends(self):
        from struct import pack
        bounds, _ = study.link.study()
        start = int(bounds["1"]["start"], 16)
        for count, link in self.report["links"].items():
            bound = link["bound_link"]
            self.assertEqual(bound["sections"], "matched")
            self.assertEqual(bound["unbound_sites"], 51)
            (site,) = bound["sites"]["file_client_60ab6162"]
            address = int(site["site"], 16)
            # Section 1 holds the reader after the table, so the site moves 44 bytes per lens.
            self.assertEqual(address - start, 726 + (int(count) - 2) * 44)
            self.assertEqual(bytes.fromhex(site["encoding"]),
                             b"\xdd" + pack("<i", 0x60AB6162 - address) + bytes((0xF0, 0x20)))
            self.assertEqual(set(bound["sites"]), {"file_client_60ab6162"})

    def test_replay_matches_round_60_byte_for_byte(self):
        # Digests of the round 60 cases and mapped regions. Binding a stock name
        # must not change any replayed routine, mapped byte or decision record.
        pins = {"1": "64c35548ab9584e90054f2e6cf67898fe16aac292c9806a973002a5f96f8cb72",
                "2": "8643ab5ae75b96f069728fc96c42e025d393dcd39e414b89f4c74132952ef0e9",
                "3": "4bce97bfbfadd78c52d62cc517a0555d45f68d580a51a9d33855dfe7d9658a26",
                "4": "7f1efd058f9f6706aa861def4bb8b52a33893d8d9446b2d8cdc2f12119067040"}
        for count, link in self.report["links"].items():
            canonical = json.dumps(dict(cases=link["cases"], mapped=link["mapped"]),
                                   sort_keys=True, separators=(",", ":")).encode()
            self.assertEqual(study.digest(canonical), pins[count])

    def test_measured_assets_and_fixed_alignment(self):
        assets = self.probe.assets()
        self.assertEqual(assets["path"], b"SNAP\\FOCUS.DAT\0")
        self.assertEqual(len(assets["notice_icons"]), 64)
        self.assertNotEqual(assets["notice_icons"][:32], assets["notice_icons"][32:])
        self.assertEqual(len(assets["lock_keys"]), 72)
        for name, data in {**study.link.components(), **assets}.items():
            key = "locks" if name == "remap_values" else name
            region = key + ("rx" if key == "controller" else "r")
            for link in self.report["links"].values():
                self.assertEqual(link["mapped"][region], study.digest(data))
        self.assertFalse(self.report["units"]["parser"]["partial"])

    def test_native_margins_and_remaining_estimates(self):
        for count, item in self.rows.items():
            delta = (int(count)-2)*44
            layout = item["native_sd_a"]
            self.assertIsNone(layout["release_slack"])
            self.assertFalse(layout["qualified"])
            self.assertTrue(layout["measured_fit"])
            self.assertEqual(layout["arithmetic_fit"], count != "4")
            self.assertEqual(layout["measured"], 5216 + delta)
            self.assertEqual(layout["measured_margin"], 2016 - delta)
            self.assertEqual(layout["estimated"], 1608)
            self.assertEqual(layout["margin_with_estimates"], 408 - delta)
            expected = {"1": (616-delta, 568), "2": (464, 412), "3": (312, 192),
                        "4": (176, 144), "5": (292, 276), "6": (96, 16), "8": (60, 0)}
            for key, (margin, estimate) in expected.items():
                row = layout["sections"][key]
                self.assertEqual((row["measured_margin"], row["estimated"]), (margin, estimate))
                self.assertEqual(row["margin_with_estimates"], margin - estimate)
                self.assertEqual(row["text"] + row["rodata"] + row["padding"], row["measured"])
            link = self.report["links"][count]
            self.assertEqual(link["measured_link"], "matched")
            self.assertEqual(link["reserved_link"], "section 1 overflow" if count == "4" else "matched")

    def test_missing_component_or_changed_storage_stops_budget(self):
        bounds, plan = study.link.study()
        count, data = next(study.tables())
        groups = study.groups(plan, "hybrid", data)
        units = dict(self.report["units"], calibration=self.report["links"][str(count)]["calibration"])
        calculate = study.link.budget.native_budget
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            calculate(bounds, groups, self.report["units"])
        for change in (dict(data=4), dict(bss=1), dict(partial=False), dict(text=0)):
            with self.assertRaisesRegex(ValueError, "Unreviewed"):
                calculate(bounds, groups, dict(units, reader=dict(units["reader"], **change)))
        # A partial implementation larger than its old estimate must cost its real extent.
        enlarged = dict(units, reader=dict(units["reader"], text=400))
        result = calculate(bounds, groups, enlarged)
        self.assertFalse(result["arithmetic_fit"])
        self.assertEqual(result["sections"]["1"]["margin_with_estimates"], -24)

    def test_saved_differentials_cover_edges_and_all_masks(self):
        from adapter_cases import file_matrix
        cases = dict(file_matrix())
        self.assertEqual(len(cases), 363)
        for mask in range(128):
            self.assertIn(f"mask-{mask}", cases)
        for slot in range(7):
            for pulse in (0, 1, 65534, 65535):
                for tolerance in range(3):
                    self.assertIn(f"slot-{slot}-{pulse}-{tolerance}", cases)
        for count, link in self.report["links"].items():
            calls = link["cases"]
            self.assertLess(calls["max_steps"], 50000)
            self.assertEqual(calls["calls"], sum(calls["entries"].values()))
            self.assertEqual(calls["calls"], 8153 if count == "2" else 36)
            self.assertEqual(calls["entries"]["publish"], 13)
            self.assertEqual(calls["entries"]["bind_table"], 1)
        entries = self.report["links"]["2"]["cases"]["entries"]
        self.assertEqual(entries["read_all"], len(cases)*2)
        self.assertEqual(entries["cycle"], 7*2*128*2)
        self.assertEqual(entries["lookup"], 3*7*5*2 + 2)
        sweep = self.report["links"]["2"]["cases"]["sweep"]
        self.assertEqual(sweep["pairs"], dict(present=262130, absent=1, invalid=131075))
        self.assertEqual(sweep["calls"], 2*((sum(sweep["pairs"].values()) + 1023)//1024))
        self.assertLess(sweep["max_steps"], 500000)
        self.assertEqual(entries["rows"], 429)


if __name__ == "__main__":
    unittest.main()
