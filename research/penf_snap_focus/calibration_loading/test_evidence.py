"""Input-free checks of the proposed file policy and saved 3101 observations."""

from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys
import unittest

from calibration_file import MAX_BYTES, PRESETS_MM, RECORD, REJECTED, sd_profile, select
from file_cases import BIN_FILES, FILES, IDS, PAIRS, REJECTED_FILES, case, fixture, record

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from snap_focus_calibration import Calibration, LensProfile, mount_profile, preset_mask, rows_for

DIGEST = "fba9d31dca6272c34694cbb7d6c5d37ca38f2743b9c5739f520601d66720f329"
EMPTY = frozenset()


def candidate(data, identity=IDS[0], builtins=EMPTY):
    # Structural tests supply a positive trust decision independently.
    return select(data, identity, firmware_ids=builtins, verify=lambda *_: True)


class FileTests(unittest.TestCase):
    def test_sizes_and_order(self):
        self.assertEqual(PRESETS_MM, (300, 500, 1000, 2000, 3000, 5000, None))
        self.assertEqual((RECORD.size, MAX_BYTES), (44, 256))
        for count in range(1, 5):
            data = fixture(*(record(i) for i in IDS[:count]))
            self.assertEqual(len(data), 80 + count * 44)
            for identity in IDS[:count]:
                self.assertEqual(candidate(data, identity), PAIRS)
            self.assertIsNone(candidate(data, IDS[count]))

    def test_framing_and_corruption(self):
        data = fixture(*(record(i) for i in IDS[:4]))
        for end in range(len(data)):
            self.assertIs(candidate(data[:end]), REJECTED)
        for pos in range(len(data) - 64):
            changed = bytearray(data)
            changed[pos] ^= 1
            self.assertIs(candidate(bytes(changed)), REJECTED)
        for bad in (bytearray(data), data + b"x", fixture(), fixture(*map(record, IDS))):
            self.assertIs(candidate(bad), REJECTED)
        for fields in (dict(version=1), dict(version=2), dict(version=4), dict(magic=b"snap"),
                       dict(model=121), dict(build=3100), dict(count=2), dict(size=125)):
            self.assertIs(candidate(fixture(record(IDS[0]), **fields)), REJECTED)

    def test_file_outcomes_survive_mount_in_either_order(self):
        other = IDS[-1].hex()
        second = LensProfile(other, (Calibration(other, 2000, 20, 0),))
        for reason, inputs in FILES.items():
            with self.subTest(reason=reason):
                key = inputs["identity"].hex()
                builtin = LensProfile(key, (Calibration(key, 2000, 10, 0),))
                slots = select(**inputs)
                sd = sd_profile(**inputs, minimum_mm=1000)
                if reason in REJECTED_FILES:
                    self.assertIs(slots, REJECTED)
                    self.assertEqual(sd.lens_id, key)
                    expected = None, {}
                elif reason in BIN_FILES:
                    if reason in ("file-empty-record", "file-filtered-record"):
                        self.assertEqual(len(slots), 7)
                        self.assertEqual(sd.source, "SD")
                    else:
                        self.assertIsNone(slots)
                        self.assertIsNone(sd)
                    expected = "BIN", {2000: builtin.rows[0]}
                else:
                    expected = "SD", {2000: Calibration(key, 2000, 300, 0)}
                table = (builtin, second) if sd is None else (builtin, second, sd)
                for order in (table, table[::-1]):
                    self.assertEqual(mount_profile(key, order), expected)
                    self.assertEqual(mount_profile(other, order), ("BIN", {2000: second.rows[0]}))

    def test_unkeyable_identity_stops_before_mount(self):
        for invalid in (None, IDS[0].hex(), bytearray(IDS[0])):
            with self.assertRaises(ValueError):
                sd_profile(fixture(record(IDS[0])), invalid, firmware_ids=EMPTY, verify=lambda *_: True)

    def test_absence_survives_selection_and_mount(self):
        # A synthetic 45 mm-like fixture without 0.3 m. No physical ID or minimum.
        lens = "synthetic-45mm"
        for missing, mask in (((0,), 0x7e), ((1, 6), 0x3d), (range(7), 0)):
            pairs = tuple((0, 0) if i in missing else p for i, p in enumerate(PAIRS))
            slots = candidate(fixture(record(IDS[0], pairs), record(IDS[1])))
            self.assertEqual(slots, tuple(None if i in missing else p for i, p in enumerate(PAIRS)))
            rows = tuple(Calibration(lens, mm, *pair)
                         for mm, pair in zip(PRESETS_MM, slots, strict=True) if pair is not None)
            mounted = rows_for(lens, (LensProfile(lens, rows, source="SD"),))
            self.assertEqual(preset_mask(mounted), mask)
            self.assertTrue(all(row.nominal_pulse for row in mounted.values()))

    def test_absent_slots_have_no_interval_and_do_not_hide_bad_rows(self):
        # The present window includes zero. Absent slots take no space in it.
        partial = ((0, 0), (1, 1), (0, 0)) + PAIRS[3:]
        self.assertEqual(candidate(fixture(record(IDS[0], partial))),
                         (None, (1, 1), None) + PAIRS[3:])
        for bad in ((0, 1), (2, 0), (65535, 65535)):
            rows = record(IDS[1], partial[:2] + (bad,) + partial[3:])
            self.assertIs(candidate(fixture(record(IDS[0]), rows)), REJECTED)

    def test_sd_overrides_bin_but_duplicate_sd_identities_fail(self):
        a, b = map(record, IDS[:2])
        for rows in ((a, a), (b, a), (record(bytes(16)), a), (a, record(b"\xff" * 16))):
            self.assertIs(candidate(fixture(*rows)), REJECTED)
        data = fixture(a, b)
        for identity in IDS[:2]:
            self.assertEqual(candidate(data, identity, frozenset([IDS[0]])), PAIRS)
            self.assertEqual(candidate(data, identity, frozenset(IDS[:2])), PAIRS)
        self.assertEqual(candidate(data, IDS[1], frozenset([IDS[2]])), PAIRS)
        for invalid in (None, b"", IDS[0][1:], b"\0" * 16, b"\xff" * 16):
            self.assertIs(candidate(data, invalid), REJECTED)
            self.assertIs(candidate(data, IDS[0], frozenset([invalid])), REJECTED)
        self.assertIs(candidate(data, IDS[0], None), REJECTED)

    def test_qualified_sd_replaces_only_one_whole_profile(self):
        first, other = (key.hex() for key in IDS[:2])
        builtins = (LensProfile(first, (Calibration(first, 300, 1, 0),)),
                    LensProfile(other, (Calibration(other, 300, 2, 0),)))
        data = fixture(record(IDS[0], ((0, 0), *PAIRS[1:])))
        ids = frozenset(IDS[:2])
        unverified = sd_profile(data, IDS[0], firmware_ids=ids)
        self.assertEqual(mount_profile(first, (*builtins, unverified)), (None, {}))
        sd = sd_profile(data, IDS[0], firmware_ids=ids, verify=lambda *_: True)
        for table in ((*builtins, sd), (sd, *builtins)):
            source, rows = mount_profile(first, table)
            self.assertEqual((source, preset_mask(rows), rows[2000].nominal_pulse), ("SD", 126, 400))
            self.assertEqual(mount_profile(other, table), ("BIN", {300: builtins[1].rows[0]}))
        self.assertEqual(mount_profile(first, (*builtins, sd, sd)), (None, {}))
        self.assertEqual(mount_profile(first, builtins), ("BIN", {300: builtins[0].rows[0]}))

    def test_sd_must_supply_a_usable_row_to_replace_bin(self):
        key = IDS[0].hex()
        builtin = LensProfile(key, tuple(Calibration(key, mm, i, 0)
                                         for i, mm in enumerate(PRESETS_MM, 1)))
        expected = "BIN", {row.preset_mm: row for row in builtin.rows}
        # An ambiguous identity or malformed metadata still fails closed.
        for bad in (LensProfile(key, (), source="other"), LensProfile(key, (), False, "SD")):
            self.assertEqual(mount_profile(key, (builtin, bad)), (None, {}))

        for count in (0, 2, 3):
            pairs = PAIRS[:count] + ((0, 0),) * (7 - count)
            data = fixture(record(IDS[0], pairs), record(IDS[1]))
            sd = sd_profile(data, IDS[0], firmware_ids=frozenset([IDS[0]]),
                            verify=lambda *_: True, minimum_mm=1000)
            self.assertEqual(len(sd.rows), count)
            self.assertEqual(candidate(data, IDS[1]), PAIRS)
            for table in ((builtin, sd), (sd, builtin)):
                if count == 3:
                    self.assertEqual(mount_profile(key, table), ("SD", {1000: sd.rows[2]}))
                else:
                    self.assertEqual(mount_profile(key, table), expected)
                    self.assertEqual(mount_profile(key, (sd,)), (None, {}))
                    self.assertEqual(mount_profile(key, (*table, builtin)), (None, {}))
                self.assertEqual(mount_profile(key, (*table, sd)), (None, {}))

    def test_bad_sd_rows_disable_only_the_matching_lens_before_filtering(self):
        key, other = (i.hex() for i in IDS[:2])
        good = Calibration(key, 2000, 100, 0)
        near = Calibration(key, 300, 10, 0)
        builtin = LensProfile(key, (good,))
        second = LensProfile(other, (Calibration(other, 2000, 20, 0),))
        negative = Calibration(key, 500, -1, 0)
        foreign = Calibration(other, None, 1, 0)
        for bad in ((foreign,), (None,), (near, near), (good, good),
                    (good, good, negative, foreign), (negative,), (Calibration(key, 1000, 65536, 0),),
                    (Calibration(key, 3000, True, 0),), (Calibration(key, None, 1, False),),
                    (Calibration(key, 5000, 1, 65536),), (Calibration(key, 500.0, 5, 0),),
                    (Calibration(key, 750, 5, 0),)):
            for rows in (bad, (good, *bad), (*bad, good)):
                sd = LensProfile(key, rows, 1000, "SD")
                for table in ((builtin, sd, second), (second, sd, builtin), (sd, second)):
                    with self.subTest(rows=rows, table=table):
                        self.assertEqual(mount_profile(key, table), (None, {}))
                        self.assertEqual(mount_profile(other, table), ("BIN", {2000: second.rows[0]}))
        for invalid in (None, {}, "bad"):
            sd = LensProfile(key, invalid, source="SD")
            self.assertEqual(mount_profile(key, (builtin, sd)), (None, {}))

    def test_all_seven_windows_and_every_record(self):
        for bad_pair in ((0, 1), (65535, 1), (200, 0), (203, 1), (101, 1), (500, 65535)):
            bad = record(IDS[1], (bad_pair,) + PAIRS[1:])
            self.assertIs(candidate(fixture(record(IDS[0]), bad)), REJECTED)
        edge = ((65535, 0), (1, 0)) + PAIRS[2:]
        self.assertEqual(candidate(fixture(record(IDS[0], edge))), edge)

    def test_sparse_files_check_windows_before_minimum_filtering(self):
        key = IDS[1].hex()
        builtin = LensProfile(key, (Calibration(key, 2000, 9, 0),))

        def mount(pairs):
            sd = sd_profile(**case(fixture(record(IDS[1], pairs))), minimum_mm=1000)
            return mount_profile(key, (builtin, sd))

        for i in range(7):
            for bad in ((0, 1), (1, 2), (65535, 1)):
                pairs = [(0, 0)] * 7
                pairs[i] = bad
                self.assertEqual(mount(pairs), (None, {}), pairs)
        for i, j in combinations(range(7), 2):
            for left, right in (((100, 1), (102, 1)), ((102, 1), (100, 1)),
                                ((1, 1), (2, 0)), ((65535, 0), (65534, 1))):
                pairs = [(0, 0)] * 7
                pairs[i], pairs[j] = left, right
                self.assertEqual(mount(pairs), (None, {}), pairs)
        for mask in range(128):
            pairs = [p if mask & (1 << i) else (0, 0) for i, p in enumerate(PAIRS)]
            source, rows = mount(pairs)
            usable = mask & 0x7c
            self.assertEqual((source, preset_mask(rows)), ("SD", usable) if usable else ("BIN", 8), mask)

    def test_no_trust_by_default(self):
        data = fixture(record(IDS[0]))
        self.assertIs(select(data, IDS[0], firmware_ids=EMPTY), REJECTED)

        def failure(*_):
            raise RuntimeError("No trust service")

        for check in (failure, lambda *_: 1, lambda *_: False):
            self.assertIs(select(data, IDS[0], firmware_ids=EMPTY, verify=check), REJECTED)
        calls = []

        def accept(body, signature):
            calls.append((body, signature))
            return True

        self.assertEqual(select(data, IDS[0], firmware_ids=EMPTY, verify=accept), PAIRS)
        self.assertEqual(calls, [(data[:-64], data[-64:])])


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = (HERE / "evidence.json").read_bytes()
        if sha256(raw).hexdigest() != DIGEST:
            raise ValueError("Unexpected calibration loading evidence")
        cls.data = json.loads(raw)

    def test_provenance_and_scope(self):
        manifest = json.loads((HERE.parent / "firmware-decode-manifest.json").read_text())
        engine = json.loads((HERE.parent / "penf-build-verified.json").read_text())
        self.assertEqual(self.data["static"]["container_sha256"], manifest["source_sha256"])
        self.assertEqual(self.data["engine_sha256"],
                         engine["sha256"]["toolchains/mn103-gnu-build/penf-mn103"])
        for block in manifest["blocks"]:
            info = self.data["components"][block["kind"]]
            self.assertEqual(info["sha256"], block["decoded_sha256"])
            self.assertEqual(info["key32"], 0)
            self.assertFalse(any(info["exact_pointers"].values()))
        self.assertEqual(self.data["physical_tests"], 0)
        self.assertFalse(self.data["loader_qualified"])
        for window in self.data["windows"]:
            self.assertLess(int(window["start"], 16), int(window["end"], 16))
            self.assertEqual(len(bytes.fromhex(window["sha256"])), 32)

    def test_static_and_capacity(self):
        survey = self.data["static"]
        self.assertEqual(survey["middle_of_address"] + len(survey["low_of_address"])
                         + len(survey["split"]) + len(survey["indexed"]) + 1, 61)
        self.assertEqual([(r["descriptor"], r["record"], r["offset"]) for r in survey["indexed"]],
                         [(11, 6, 19), (13, 5, 19)])
        sizes = survey["unmapped_record_bytes"]
        self.assertEqual((sizes["0x83b4"], max(sizes.values())), (4, 128))
        self.assertEqual(self.data["free_bytes_proven"], 0)
        budget = self.data["budget"]
        self.assertEqual((budget["record"], budget["max_file"]), (RECORD.size, MAX_BYTES))
        integration = HERE.parents[1] / "penf_snap_integration" / "integration-evidence.json"
        controller = json.loads(integration.read_bytes())["offline"]["controller"]
        self.assertEqual((budget["controller"], budget["controller_sha256"]),
                         (controller["size"], controller["sha256"]))
        self.assertEqual(budget["controller"] - budget["largest_interior"], 630)
        for i in range(2):
            self.assertEqual(budget["subtotal"][i], budget["controller"]
                             + budget["reader_estimate"][i] + budget["parser_estimate"][i])

    def test_collisions_and_lifecycle(self):
        self.assertEqual(self.data["access"]["getter_sequence"], [0x1234, 12345, 300, 0x1234])
        life = self.data["lifecycle"]
        self.assertEqual((life["defaulted"], life["after_reset"]), (873, 0))
        self.assertEqual((life["backend_stop"], life["length"]), ("0x600720e1", 131072))
        self.assertLessEqual(life["offset"] + 4, life["prefix_bytes"])
        self.assertEqual(int(life["backing"], 16) + life["offset"], 0xA1EF2E50)
        self.assertEqual(self.data["usb"]["request"], [1, 1, 0, 0, 0, 0])
        self.assertFalse(self.data["usb"]["mode_selected"])
        ws = self.data["workspace"]
        self.assertEqual(ws["exports"][0], ws["exports"][1])
        self.assertTrue(ws["global_preserved"])
        self.assertEqual(ws["alternate_words_preserved"], 36)

    def test_worker_and_file_counts(self):
        sd = self.data["sd"]
        self.assertEqual((sd["queue"], sd["command"], sd["gate_rejected"]), (34, 114, "0x1301"))
        self.assertEqual(sd["media_bytes_read"], 0)
        self.assertEqual([r["stop"] for r in sd["contexts"]],
                         ["0x60589fdf", "return 1"] * 2 + ["0x6006d323"])
        self.assertEqual([(r["flag"], r["read_boundary"]) for r in sd["volume"]],
                         [(1, "0x605a0b34"), (0, "0x6059c646")])
        missing, *success, error, small = sd["transactions"]
        self.assertEqual((missing["sectors"], missing["status"]), (None, "0xe0c"))
        self.assertEqual((small["requested"], small["sectors"]), (193, 1))
        self.assertEqual((error["status"], error["returned_count"]), ("0x1", 512))
        self.assertEqual([r["returned_count"] for r in success], [0, 255, 256, 257, 513])
        for r in success:
            self.assertEqual((r["status"], r["returned_count"]), ("0x0", r["directory_size"]))
            self.assertEqual(r["sectors"], int(r["directory_size"] != 0))


if __name__ == "__main__":
    unittest.main()
