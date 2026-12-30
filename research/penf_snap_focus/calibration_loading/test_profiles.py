"""Offline-only checks of reviewed summaries, SD files and BIN definitions."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from statistics import median
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zlib import crc32

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from analyze_focus_measurements import summarize
from calibration_loading import file_cases as cases, lens_table as table, make_sd_profile as sd
import measured_bin_calibration as measured
import measured_25mm_calibration as measured25
from snap_focus_calibration import LensProfile, mount_profile, preset_mask, qualify
from snap_focus_model import prepare_a3

KEYS = [i.hex() for i in cases.IDS]
FAR = cases.absent[:5] + ((410, 6), (414, 5))


def lens(index=1, pairs=FAR, source="synthetic"):
    presets = {slot: (None if pair == (0, 0) else
                      dict(source=source, pulse=pair[0], tolerance=pair[1]))
               for slot, pair in zip(sd.SLOTS, pairs, strict=True)}
    return dict(identity=KEYS[index], presets=presets)


def generate(*lenses, synthetic=True):
    profiles = sd.measurements(dict(lenses=list(lenses)), synthetic=synthetic)
    return sd.encode(profiles, synthetic=synthetic)


def golden(count):
    return bytes.fromhex((HERE / f"synthetic-{count}.hex").read_text())


class Profiles(unittest.TestCase):
    def test_one_golden_and_existing_overlap_fixture(self):
        data, (profile,) = generate(lens())
        self.assertEqual(data, golden(1))
        self.assertEqual(data, cases.FAR_FILES["file-overlap"]["data"])
        self.assertEqual(profile, sd.wire.sd_profile(data, cases.IDS[1], firmware_ids=frozenset()))
        self.assertEqual([(r.preset_mm, r.nominal_pulse, r.observed_deviation) for r in profile.rows],
                         [(5000, 410, 6), (None, 414, 5)])

    def test_four_golden_and_all_sizes(self):
        for count in range(1, 5):
            data, profiles = generate(*(lens(i) for i in reversed(range(count))))
            self.assertEqual(len(data), 16 + 44 * count)
            self.assertEqual(data, cases.fixture(*(cases.record(i, FAR) for i in cases.IDS[:count])))
            self.assertEqual(int.from_bytes(data[-4:], "little"), crc32(data[:-4]))
            self.assertEqual([p.lens_id for p in profiles], KEYS[:count])
        self.assertEqual(data, golden(4))

    def test_every_nonempty_mask_and_bin_precedence(self):
        pairs = cases.PAIRS
        _, (full,) = generate(lens(pairs=pairs))
        builtin = LensProfile(full.lens_id, full.rows)
        for mask in range(1, 128):
            selected = tuple(pair if mask & (1 << i) else sd.wire.ABSENT for i, pair in enumerate(pairs))
            data, (profile,) = generate(lens(pairs=selected))
            self.assertEqual(data, cases.fixture(cases.record(cases.IDS[1], selected)))
            source, rows = mount_profile(full.lens_id, (builtin, profile))
            self.assertEqual((source, preset_mask(rows)), ("SD", mask))
            self.assertEqual(tuple(rows.values()), profile.rows)

    def test_count_identity_and_duplicates(self):
        for batch in ([], [lens(i) for i in range(5)], [lens(), lens()]):
            with self.subTest(batch=len(batch)), self.assertRaises(ValueError):
                generate(*batch)
        for bad in (None, 1, "", KEYS[0][1:], KEYS[0] + "0", "0" * 32, "F" * 32,
                    "g" * 32, "00 " * 16, "0x" + KEYS[0], "synthetic-17mm-f1.8"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                generate(dict(lens(), identity=bad))

    def test_strict_json_and_slots(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            json.loads('{"inf": null, "inf": null}', object_pairs_hook=sd.unique_keys)
        for bad in ({}, [], None, dict(lens(), build=3100), dict(lens(), presets={}),
                    dict(lens(), presets={**lens()["presets"], "infinity": None})):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                generate(bad)
        for item in ({}, 0, False, [], {"pulse": 410, "tolerance": 6},
                     dict(lens()["presets"]["inf"], source="unknown")):
            candidate = lens()
            candidate["presets"]["inf"] = item
            with self.subTest(item=item), self.assertRaises(ValueError):
                generate(candidate)

    def test_all_unaccepted_and_malformed_rows(self):
        with self.assertRaisesRegex(ValueError, "fallback"):
            generate(lens(0), lens(pairs=cases.absent))
        for pulse, tolerance in ((0, 0), (0, 1), (-1, 1), (65536, 1), (65535, 1), (1, 2),
                                 (100, False), (100, -1), (100, 65536), (100, 65535),
                                 (True, 1), (100, True), (100.0, 1), (100, "1"), (None, 1)):
            candidate = lens()
            candidate["presets"]["inf"].update(pulse=pulse, tolerance=tolerance)
            with self.subTest(pulse=pulse, tolerance=tolerance), self.assertRaises(ValueError):
                generate(lens(0), candidate)

    def test_inclusive_edges_and_overlap(self):
        pairs = ((1, 1), (65534, 1), (298, 2), (298, 2), (1, 0), (65534, 0), (32768, 32767))
        data, _ = generate(lens(pairs=pairs))
        self.assertEqual(data, cases.fixture(cases.record(cases.IDS[1], pairs)))

    def test_provenance(self):
        with self.assertRaisesRegex(ValueError, "--synthetic"):
            generate(lens(source="observed"), synthetic=False)
        # Simulate an operator key without introducing a real or guessed identity.
        with patch.object(sd, "TEST_IDS", ()):
            self.assertEqual(generate(lens(source="observed"), synthetic=False)[0], golden(1))
            for source in ("synthetic", "non-observed"):
                mixed = lens(source="observed")
                mixed["presets"]["inf"]["source"] = source
                with self.assertRaisesRegex(ValueError, "--synthetic"):
                    generate(mixed, synthetic=False)
                self.assertEqual(generate(mixed)[0], golden(1))

    def test_all_sd_records_checked_including_unselected_damage(self):
        # A missing mount key or a lens minimum can block selection even when
        # all records are valid on their own. The generator checks each key.
        valid = {"file-missing-id", "file-filtered-record", "file-single", "file-touching", "file-overlap"}
        for name, case in cases.FILES.items():
            if "inventory" in name or "mount" in name:
                continue
            with self.subTest(name=name):
                if name in valid:
                    profiles = sd.read_sd(case["data"], synthetic=True)
                    self.assertEqual(sd.encode(profiles, synthetic=True)[0], case["data"])
                else:
                    with self.assertRaises(ValueError):
                        sd.read_sd(case["data"], synthetic=True)

    def test_round_trip_is_mandatory(self):
        _, (different,) = generate(lens(pairs=(cases.PAIRS[0], *FAR[1:])))
        for result in (None, LensProfile(KEYS[1], (), source="REJECTED_SD"), different):
            with patch.object(sd.wire, "sd_profile", return_value=result), self.assertRaises(ValueError):
                generate(lens())


class Commands(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "summary.json"
        self.source.write_text(json.dumps(dict(lenses=[lens()])))
        self.card = self.root / "FOCUS.DAT"
        self.preview = self.root / "one.json"

    def run_cli(self, module, *args, error=None):
        output = StringIO()
        with (patch.object(sys, "argv", [module.__name__, *map(str, args)]),
              redirect_stdout(output), redirect_stderr(output)):
            if error is None:
                module.main()
            else:
                with self.assertRaises(SystemExit) as exc:
                    module.main()
                self.assertEqual(exc.exception.code, 2)
                self.assertIn(error, output.getvalue())
        return output.getvalue()

    def test_generator_output_and_no_overwrite(self):
        self.run_cli(sd, self.source, self.card, error="--synthetic")
        self.run_cli(sd, self.source, self.card, "--syn", error="unrecognized")
        self.assertFalse(self.card.exists())
        log = self.run_cli(sd, self.source, self.card, "--synthetic")
        for text in ("SYNTHETIC TEST ONLY", KEYS[1], "SD mask=0x60", "300 unavailable",
                     "5000 pulse=410 stored_tolerance=6 effective_tolerance=6",
                     "inf pulse=414 stored_tolerance=5 effective_tolerance=5", "BIN", "SNAP TEST"):
            self.assertIn(text, log)
        self.run_cli(sd, self.source, self.card, "--synthetic", error="File exists")
        self.assertEqual(self.card.read_bytes(), golden(1))

    def test_identical_samples_preserve_zero_through_sd_and_mount(self):
        group = dict(lens_id=KEYS[1], preset_mm=2000, distance_mm="2000")
        shots = [dict(approach=side, relative_detail=1, pulse=1200, trace_issue=None, optical="pass")
                 for side in ("near", "far") for _ in range(2)]
        # The analyzer calls qualify() with both approaches before emitting a candidate.
        report = summarize(group, shots, repeats=2, limit=0)
        self.assertEqual(report["blockers"], [])
        row = report["candidate"]
        self.assertEqual(row, dict(nominal_pulse=1200, observed_deviation=0))
        summary = lens(pairs=cases.absent)
        summary["presets"]["2000"] = dict(source="synthetic", pulse=row["nominal_pulse"],
                                          tolerance=row["observed_deviation"])
        self.source.write_text(json.dumps(dict(lenses=[summary])))
        log = self.run_cli(sd, self.source, self.card, "--synthetic")
        self.assertIn("2000 pulse=1200 stored_tolerance=0 effective_tolerance=1", log)
        data = self.card.read_bytes()
        slots = sd.wire.select(data, cases.IDS[1], firmware_ids=frozenset())
        self.assertEqual(slots, (None, None, None, (1200, 0), None, None, None))
        profile = sd.wire.sd_profile(data, cases.IDS[1], firmware_ids=frozenset())
        source, rows = mount_profile(KEYS[1], (profile,))
        self.assertEqual((source, preset_mask(rows), rows[2000].observed_deviation), ("SD", 0x08, 0))
        _, target = prepare_a3(KEYS[1], "fixture", 1, 2000, rows[2000],
                               tolerance=4, now=0, deadline=10, submitted_sequence=1)
        self.assertEqual((target.position, target.tolerance), (1200, 1))

    def test_zero_deviation_edges_through_writer_loader_bin_preview_and_a3(self):
        pairs = ((1, 0), (65534, 0), *cases.absent[2:])
        self.source.write_text(json.dumps(dict(lenses=[lens(pairs=pairs)])))
        generated = self.run_cli(sd, self.source, self.card, "--synthetic")
        data = self.card.read_bytes()
        self.assertEqual(data, cases.fixture(cases.record(cases.IDS[1], pairs)))
        self.assertEqual(sd.wire.select(data, cases.IDS[1], firmware_ids=frozenset()),
                         ((1, 0), (65534, 0), None, None, None, None, None))
        self.run_cli(table, "add", KEYS[1], "--profile", self.card, "--synthetic", "--output", self.preview)
        listed = self.run_cli(table, "list", "--table", self.preview)
        for source, profiles, output in (("SD", sd.read_sd(data, synthetic=True), generated),
                                         ("BIN", table.load_table(self.preview)[0], listed)):
            name, rows = mount_profile(KEYS[1], profiles)
            self.assertEqual((name, preset_mask(rows)), (source, 3))
            for mm, pulse, low, high in ((300, 1, 0, 2), (500, 65534, 65533, 65535)):
                self.assertIn(f"{mm} pulse={pulse} stored_tolerance=0 effective_tolerance=1 "
                              f"window={low}..{high}", output)
                _, target = prepare_a3(KEYS[1], "fixture", 1, mm, rows[mm],
                                       tolerance=4, now=0, deadline=10, submitted_sequence=1)
                self.assertEqual((target.position - target.tolerance, target.position + target.tolerance),
                                 (low, high))

    def test_zero_deviation_extremes_cannot_be_loaded_as_rows(self):
        key = cases.IDS[1]
        for pulse in (0, 65535):
            with self.subTest(pulse=pulse):
                candidate = lens(pairs=cases.absent)
                candidate["presets"]["300"] = dict(source="synthetic", pulse=pulse, tolerance=0)
                self.source.write_text(json.dumps(dict(lenses=[candidate])))
                self.run_cli(sd, self.source, self.card, "--synthetic", error="effective pulse window")
                self.assertFalse(self.card.exists())

                # Construct an independent, CRC-valid file even though generation failed.
                data = cases.fixture(cases.record(key, ((pulse, 0), *cases.absent[1:])))
                slots = sd.wire.select(data, key, firmware_ids=frozenset([key]))
                if pulse == 0:
                    # The v4 wire marker denotes absence. It cannot declare a present row.
                    self.assertEqual(slots, (None,) * 7)
                    reason = "fallback"
                else:
                    self.assertIs(slots, sd.wire.REJECTED)
                    reason = "veto BIN"
                with self.assertRaisesRegex(ValueError, reason):
                    sd.read_sd(data, synthetic=True)
                card = self.root / f"{pulse}.dat"
                card.write_bytes(data)
                self.run_cli(table, "add", KEYS[1], "--profile", card, "--synthetic",
                             "--output", self.preview, error=reason)
                self.assertFalse(self.preview.exists())

                # BIN JSON explicitly declares its rows, even when both fields are zero.
                row = dict(preset_mm=300, pulse=pulse, tolerance=0)
                entry = dict(identity=KEYS[1], minimum_mm=None, source="BIN", rows=[row])
                doc = dict(scope=table.TEST, lenses=[entry], crc32=f"{crc32(data[:-4]):08x}")
                path = self.root / f"{pulse}.json"
                path.write_text(json.dumps(doc))
                self.run_cli(table, "list", "--table", path, error="effective pulse window")

    def test_data_paths_only(self):
        bad = self.root / "invalid.bin"
        self.run_cli(sd, self.source, bad, "--synthetic", error=".dat")
        self.run_cli(table, "list", "--table", bad, error=".json")
        self.run_cli(table, "add", KEYS[1], "--profile", bad, "--synthetic", "--output",
                     self.preview, error=".dat")
        self.card.write_bytes(golden(1))
        self.run_cli(table, "add", KEYS[1], "--profile", self.card, "--synthetic",
                     "--output", bad, error=".json")
        self.assertFalse(bad.exists())
        self.assertFalse(self.preview.exists())
        self.card.write_bytes(golden(4) + b"x")
        self.run_cli(table, "add", KEYS[1], "--profile", self.card, "--synthetic",
                     "--output", self.preview, error="exceeds 192")
        self.assertFalse(self.preview.exists())

    def test_model_listing_and_preview_compatibility(self):
        log = self.run_cli(table, "list")
        self.assertIn("synthetic-17mm-f1.8 BIN mask=0x7f", log)
        self.card.write_bytes(golden(4))
        self.run_cli(table, "add", KEYS[1], "--profile", self.card, "--synthetic", "--output", self.preview)
        log = self.run_cli(table, "list", "--table", self.preview)
        self.assertIn("SYNTHETIC TEST ONLY", log)
        self.assertIn(f"{KEYS[1]} BIN mask=0x60", log)
        self.assertIn("section 1 left=376", log)
        from workflow import read_profiles
        self.assertEqual(tuple(table.load_table(self.preview)[0]), read_profiles(self.preview.read_bytes()))

    def test_add_replace_remove_and_space(self):
        self.card.write_bytes(golden(4))
        def update(action, index, current, name, *options, error=None):
            path = self.root / name
            args = ["--table", current] if current else []
            if action != "remove":
                args.extend(["--profile", self.card, "--synthetic"])
            self.run_cli(table, action, KEYS[index], *args, *options, "--output", path, error=error)
            self.assertEqual(path.exists(), error is None)
            return path

        one = update("add", 1, None, "one.json")
        update("add", 1, one, "duplicate.json", error="already exists")
        update("replace", 0, one, "missing.json", error="missing from this table")
        update("remove", 0, one, "missing.json", error="missing from this table")
        update("add", 4, one, "missing.json", error="missing from the SD")
        update("remove", 1, one, "empty.json", error="1 to 4")
        two = update("add", 0, one, "two.json")
        log = self.run_cli(table, "list", "--table", two, "--sd")
        self.assertIn("measured=5272, estimated=1568", log)
        self.assertIn("Measured margins overall=1960, section 1=600", log)
        self.assertIn("Margins with estimates overall=392, section 1=48", log)
        three = update("add", 2, two, "three.json", "--sd")
        update("add", 3, three, "overflow.json", "--sd", error="section 1 by 40")
        four = update("add", 3, three, "four.json")
        profiles, synthetic = table.load_table(four)
        self.assertTrue(synthetic)
        self.assertEqual(sd.encode(profiles, synthetic=True)[0], golden(4))
        self.card.write_bytes(generate(lens(4))[0])
        update("add", 4, four, "five.json", error="1 to 4")
        self.card.write_bytes(generate(lens(1, (*FAR[:-1], (0, 0))))[0])
        changed = update("replace", 1, four, "changed.json")
        self.assertEqual(len(table.load_table(changed)[0][1].rows), 1)
        reduced = update("remove", 1, changed, "reduced.json", "--sd")
        self.assertEqual(table.load_table(reduced)[0], [profiles[0], *profiles[2:]])

    def test_import_and_table_validation(self):
        args = ("add", KEYS[1], "--profile", self.card, "--output", self.preview)
        self.card.write_bytes(golden(1))
        self.run_cli(table, *args, error="--synthetic")
        self.run_cli(table, *args, "--observed", error="--synthetic")
        self.card.write_bytes(cases.FILES["file-crc"]["data"])
        self.run_cli(table, *args, "--synthetic", error="CRC-32")
        self.card.write_bytes(cases.fixture(cases.record(cases.IDS[1], FAR),
                                            cases.record(cases.IDS[2], cases.damaged)))
        self.run_cli(table, *args, "--synthetic", error="veto BIN")
        self.assertFalse(self.preview.exists())
        self.card.write_bytes(golden(1))
        self.run_cli(table, *args, "--synthetic")
        doc = json.loads(self.preview.read_bytes())
        doc["lenses"][0]["rows"][0]["tolerance"] = 1
        self.preview.write_text(json.dumps(doc))
        self.run_cli(table, "list", "--table", self.preview, error="CRC-32")

    def test_stale_space_evidence_blocks_output(self):
        self.card.write_bytes(golden(1))
        with patch.object(table, "LAYOUT_HASH", ""):
            self.run_cli(table, "add", KEYS[1], "--profile", self.card, "--synthetic",
                         "--output", self.preview, error="layout evidence")
        self.assertFalse(self.preview.exists())

    def test_synthetic_status_survives_replacement(self):
        self.card.write_bytes(golden(1))
        self.run_cli(table, "add", KEYS[1], "--profile", self.card, "--synthetic", "--output", self.preview)
        next_table = self.root / "next.json"
        with patch.object(sd, "TEST_IDS", ()):
            self.run_cli(table, "replace", KEYS[1], "--table", self.preview, "--profile",
                         self.card, "--observed", "--output", next_table)
        self.assertTrue(table.load_table(next_table)[1])


class MeasuredBinTables(unittest.TestCase):
    """Round-trip the 2026-12-27 measured 17 mm and 14 mm BIN tables."""

    @classmethod
    def setUpClass(cls):
        cls.document = measured.load_measurements()
        cls.profiles = measured.build_profiles(cls.document)
        cls.by_lens = {p.lens_id: p for p in cls.profiles}

    def rows(self, lens_key):
        profile = self.by_lens[measured.IDENTITIES[lens_key]]
        return {row.preset_mm: row for row in profile.rows}

    def test_stock_qualify_rejects_the_single_shot_field_protocol(self):
        # One shot per direction cannot pass the stock >=2/direction floor, so the
        # pinned qualify() is left unmodified and single_shot_qualify() mirrors it.
        identity = measured.IDENTITIES["olympus-17mm-f1.8"]
        samples = measured.observations(
            identity, "300", self.document["lenses"]["olympus-17mm-f1.8"]["pairs_mm"]["300"])
        with self.assertRaisesRegex(ValueError, "Insufficient"):
            qualify(samples, identity, 300, repeats_per_direction=2, max_pulse_deviation=8)
        row = measured.single_shot_qualify(samples, identity, 300)
        self.assertEqual((row.nominal_pulse, row.observed_deviation), (1476, 2))

    def test_tables_match_the_measured_medians(self):
        for key in measured.IDENTITIES:
            entry = self.document["lenses"][key]
            rows = self.rows(key)
            for slot, pair in entry["pairs_mm"].items():
                self.assertEqual(rows[measured.SLOT_MM[slot]].nominal_pulse, round(median(pair)))

    def test_round_trip_through_the_wire_encoder(self):
        data, _ = sd.encode(self.profiles, synthetic=True)
        self.assertEqual(len(data), 104)
        reread = sd.read_sd(data, synthetic=True)
        expected = sorted(self.profiles, key=lambda profile: profile.lens_id)
        for before, after in zip(expected, reread, strict=True):
            self.assertEqual(before.rows, after.rows)

    def test_steps_within_travel_and_near_monotonic(self):
        for key in measured.IDENTITIES:
            entry = self.document["lenses"][key]
            low = entry["step_infinity"] - measured.INFINITY_OVERSHOOT_STEPS
            high = entry["step_near"]
            rows = self.rows(key)
            for row in rows.values():
                self.assertTrue(low <= row.nominal_pulse <= high, (key, row))
            finite = sorted(mm for mm in rows if mm is not None)
            steps = [rows[mm].nominal_pulse for mm in finite]
            # Farther distance drives to a lower (collapsed far zone: equal) step.
            self.assertEqual(steps, sorted(steps, reverse=True))
            near = [rows[mm].nominal_pulse for mm in (300, 500, 1000)]
            self.assertEqual(near, sorted(set(near), reverse=True))  # strictly decreasing

    def test_14mm_far_distances_collapse_to_one_step(self):
        rows = self.rows("lumix-14mm-f2.5-ii")
        far = {(rows[mm].nominal_pulse, rows[mm].observed_deviation) for mm in measured.FAR_PRESETS}
        self.assertEqual(far, {(142, 22)})
        distinct_far_17mm = {self.rows("olympus-17mm-f1.8")[mm].nominal_pulse
                             for mm in measured.FAR_PRESETS}
        self.assertEqual(len(distinct_far_17mm), 4)

    def test_encoded_footprint_matches_the_measured_two_lens_layout(self):
        tables = measured.encode_tables(self.profiles)
        layout = json.loads(measured.LAYOUTS.read_text())["layouts"]["2"]
        self.assertEqual(tables["combined"]["bytes"], layout["table_bytes"])
        self.assertEqual(layout["native_sd_a"]["margin_with_estimates"], 392)


class Measured25mmSd(unittest.TestCase):
    """Round-trip the 2026-12-27 measured Olympus 25 mm SD profile (SNAP TEST)."""

    @classmethod
    def setUpClass(cls):
        cls.document = measured25.load_measurements()
        cls.profile = measured25.build_profile(cls.document)
        cls.entry = cls.document[measured25.LENS_KEY]
        cls.rows = {row.preset_mm: row for row in cls.profile.rows}

    def test_stock_qualify_rejects_the_single_shot_field_protocol(self):
        # One shot per direction cannot pass the stock >=2/direction floor, so the
        # pinned qualify() is left unmodified and single_shot_qualify() mirrors it.
        identity = measured25.IDENTITY
        samples = measured25.observations(identity, "300", self.entry["pairs_mm"]["300"])
        with self.assertRaisesRegex(ValueError, "Insufficient"):
            qualify(samples, identity, 300, repeats_per_direction=2, max_pulse_deviation=8)
        row = measured25.single_shot_qualify(samples, identity, 300)
        self.assertEqual((row.nominal_pulse, row.observed_deviation), (817, 2))

    def test_all_seven_presets_independently_calibrated(self):
        # No far collapse on the 25 mm: seven rows, each its own measured step.
        self.assertEqual(len(self.profile.rows), len(measured25.PRESETS_MM))
        self.assertEqual(sorted(self.rows, key=lambda mm: measured25.PRESETS_MM.index(mm)),
                         list(measured25.PRESETS_MM))

    def test_tables_match_the_measured_medians(self):
        for slot, pair in self.entry["pairs_mm"].items():
            self.assertEqual(self.rows[measured25.SLOT_MM[slot]].nominal_pulse,
                             round(median(pair)))

    def test_identity_is_the_reconciled_real_25mm_key(self):
        from calibration_loading import lens_identity
        self.assertEqual(measured25.IDENTITY, lens_identity.olympus_25mm_key().hex())
        self.assertEqual(measured25.IDENTITY, "005c12b40000160a0000000000000000")

    def test_round_trip_and_single_lens_size(self):
        data, sizes = measured25.encode_profile(self.profile)
        self.assertEqual(sizes["record_bytes"], sd.wire.RECORD.size)
        self.assertEqual(sizes["record_bytes"], 44)
        self.assertEqual(len(data),
                         sd.wire.HEADER.size + sd.wire.RECORD.size + sd.wire.CHECK.size)
        (reread,) = sd.read_sd(data, synthetic=False)
        self.assertEqual(reread.rows, self.profile.rows)

    def test_steps_within_travel_and_strictly_monotonic(self):
        low = self.entry["step_infinity"] - measured25.INFINITY_OVERSHOOT_STEPS
        high = self.entry["step_near"]
        for row in self.profile.rows:
            self.assertTrue(low <= row.nominal_pulse <= high, row)
        finite = sorted(mm for mm in self.rows if mm is not None)
        steps = [self.rows[mm].nominal_pulse for mm in finite] + [self.rows[None].nominal_pulse]
        # Near -> far drives to a strictly lower step (no collapse on the 25 mm).
        self.assertEqual(steps, sorted(set(steps), reverse=True))


if __name__ == "__main__":
    unittest.main()
