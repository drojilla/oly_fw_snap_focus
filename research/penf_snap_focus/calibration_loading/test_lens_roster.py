"""Offline checks for the host-side Snap lens-roster viewer and editor."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from calibration_loading import file_cases as cases, lens_roster as roster, make_sd_profile as sd
from snap_focus_calibration import PRESETS_MM

KEYS = [identity.hex() for identity in cases.IDS]
EXAMPLE = HERE / "example_roster.json"
SWAP_LENS = HERE / "example_lens_25mm.json"


def preset(pulse, tolerance, source="synthetic"):
    return {"source": source, "pulse": pulse, "tolerance": tolerance}


def lens(index, pulses=None):
    """One lens object in the schema make_sd_profile.measurements validates."""
    pulses = pulses or [880, 872, 865, 860, 857, 855, 854]
    slots = ("300", "500", "1000", "2000", "3000", "5000", "inf")
    presets = {slot: preset(pulse, 3) for slot, pulse in zip(slots, pulses, strict=True)}
    return {"identity": KEYS[index], "presets": presets}


def roster_doc(*indices, source="BIN", labels=None):
    document = {"source": source, "lenses": [lens(index) for index in indices]}
    if labels is not None:
        document["labels"] = labels
    return document


def write_json(directory, name, document):
    path = Path(directory) / name
    path.write_text(json.dumps(document), encoding="utf-8")
    return path


def run(*argv):
    """Invoke the CLI, returning (exit_code, stdout, stderr)."""
    out, err = StringIO(), StringIO()
    code = 0
    try:
        with redirect_stdout(out), redirect_stderr(err):
            roster.main(list(argv))
    except SystemExit as exit:
        code = exit.code
    return code, out.getvalue(), err.getvalue()


class Loading(unittest.TestCase):
    def test_example_roster_is_valid_and_matches_the_committed_schema(self):
        source, profiles, labels = roster.load_roster(EXAMPLE)
        self.assertEqual(source, "BIN")
        self.assertEqual([profile.lens_id for profile in profiles], KEYS[:2])
        self.assertEqual(set(labels), set(KEYS[:2]))
        # Every profile carries the roster's declared source.
        self.assertTrue(all(profile.source == "BIN" for profile in profiles))

    def test_source_must_be_bin_or_sd(self):
        with TemporaryDirectory() as directory:
            path = write_json(directory, "r.json", roster_doc(0, source="CARD"))
            with self.assertRaises(roster.RosterError):
                roster.load_roster(path)

    def test_duplicate_identities_are_rejected_on_load(self):
        with TemporaryDirectory() as directory:
            path = write_json(directory, "r.json", roster_doc(0, 0))
            with self.assertRaisesRegex(roster.RosterError, "Duplicate lens identity"):
                roster.load_roster(path)

    def test_more_than_max_lenses_fails_closed(self):
        with TemporaryDirectory() as directory:
            path = write_json(directory, "r.json", roster_doc(0, 1, 2, 3, 4))
            with self.assertRaises(roster.RosterError):
                roster.load_roster(path)
            self.assertEqual(len(roster_doc(0, 1, 2, 3)["lenses"]), roster.MAX_LENSES)

    def test_unexpected_and_missing_keys_fail_closed(self):
        with TemporaryDirectory() as directory:
            extra = write_json(directory, "extra.json", {**roster_doc(0), "mystery": 1})
            with self.assertRaisesRegex(roster.RosterError, "unexpected keys"):
                roster.load_roster(extra)
            missing = write_json(directory, "missing.json", {"lenses": [lens(0)]})
            with self.assertRaisesRegex(roster.RosterError, "missing source"):
                roster.load_roster(missing)


class ListCommand(unittest.TestCase):
    def test_list_output_shape(self):
        code, out, err = run("list", str(EXAMPLE))
        self.assertEqual((code, err), (0, ""))
        self.assertIn("source=BIN (built-in)  lenses=2/4", out)
        self.assertIn("[0] " + KEYS[0], out)
        self.assertIn("mask=0b1111111", out)
        self.assertIn("inf: pulse=854", out)
        self.assertIn("NEEDS-PHYSICAL", out)
        # Every preset slot is listed for a full lens.
        for mm in PRESETS_MM:
            slot = "inf" if mm is None else str(mm)
            self.assertIn(f"{slot:>4}:", out)

    def test_sd_roster_is_marked_snap_test(self):
        with TemporaryDirectory() as directory:
            path = write_json(directory, "sd.json", roster_doc(0, source="SD"))
            code, out, err = run("list", str(path))
            self.assertEqual(code, 0)
            self.assertIn("source=SD (SNAP TEST)", out)
            self.assertIn("SNAP TEST", out)


class SizeCommand(unittest.TestCase):
    def test_size_round_trip_and_byte_count(self):
        code, out, err = run("size", str(EXAMPLE))
        self.assertEqual((code, err), (0, ""))
        # Fixed wire geometry: header + 44 B records + CRC.
        expected = sd.wire.HEADER.size + 2 * sd.wire.RECORD.size + sd.wire.CHECK.size
        self.assertEqual(expected, 104)
        self.assertIn(f"encoded file: {expected} bytes", out)
        self.assertIn("record size: 44 bytes", out)
        self.assertIn("round-trip encode->read_sd rows match: True", out)
        self.assertIn("margin_with_estimates=392 bytes", out)

    def test_round_trip_decodes_to_the_original_input_rows(self):
        # The reported match is not a tautology: decode the encoded file and
        # compare it to the independently loaded input, not to the encoder output.
        _, profiles, _ = roster.load_roster(EXAMPLE)
        data, _ = sd.encode(profiles, synthetic=True)
        decoded = sd.read_sd(data, synthetic=True)
        expected = [profile.rows for profile in sorted(profiles, key=lambda p: p.lens_id)]
        self.assertEqual([profile.rows for profile in decoded], expected)

    def test_all_null_presets_roster_fails_closed_without_a_traceback(self):
        with TemporaryDirectory() as directory:
            null_lens = {"identity": KEYS[0],
                         "presets": {slot: None for slot in
                                     ("300", "500", "1000", "2000", "3000", "5000", "inf")}}
            path = write_json(directory, "null.json", {"source": "BIN", "lenses": [null_lens]})
            # list surfaces the empty lens; size cannot encode it and must fail closed.
            code, out, err = run("list", str(path))
            self.assertEqual(code, 0)
            self.assertIn("NOT MOUNTABLE", out)
            code, out, err = run("size", str(path))
            self.assertEqual(code, 2)
            self.assertTrue(err.startswith("error:"))
            self.assertNotIn("Traceback", err)

    def test_size_matches_the_encoder_for_each_count(self):
        with TemporaryDirectory() as directory:
            for count in range(1, roster.MAX_LENSES + 1):
                path = write_json(directory, f"r{count}.json", roster_doc(*range(count)))
                _, profiles, _ = roster.load_roster(path)
                data, _ = sd.encode(profiles, synthetic=True)
                self.assertEqual(len(data), sd.wire.HEADER.size + count * sd.wire.RECORD.size
                                 + sd.wire.CHECK.size)
                code, out, err = run("size", str(path))
                self.assertEqual((code, err), (0, ""))
                self.assertIn(f"encoded file: {len(data)} bytes", out)


class SwapCommand(unittest.TestCase):
    def test_swap_by_index_writes_a_valid_roster(self):
        with TemporaryDirectory() as directory:
            out_path = Path(directory) / "out.json"
            code, out, err = run("swap", str(EXAMPLE), "1", str(SWAP_LENS), str(out_path))
            self.assertEqual((code, err), (0, ""))
            self.assertIn(f"slot [1] {KEYS[1]} -> {KEYS[2]}", out)
            source, profiles, labels = roster.load_roster(out_path)
            self.assertEqual(source, "BIN")
            self.assertEqual([profile.lens_id for profile in profiles], [KEYS[0], KEYS[2]])
            # The replaced slot's label is gone and the new one is present.
            self.assertNotIn(KEYS[1], labels)
            self.assertIn(KEYS[2], labels)

    def test_swap_by_identity_matches_the_same_slot(self):
        with TemporaryDirectory() as directory:
            out_path = Path(directory) / "out.json"
            code, out, err = run("swap", str(EXAMPLE), KEYS[1], str(SWAP_LENS), str(out_path))
            self.assertEqual((code, err), (0, ""))
            _, profiles, _ = roster.load_roster(out_path)
            self.assertEqual([profile.lens_id for profile in profiles], [KEYS[0], KEYS[2]])

    def test_swap_rejects_a_duplicate_identity(self):
        with TemporaryDirectory() as directory:
            # Replace slot 0 with a lens whose identity equals the surviving slot 1.
            replacement = write_json(directory, "dup.json",
                                     {"source": "BIN", "lenses": [lens(1)]})
            out_path = Path(directory) / "out.json"
            code, out, err = run("swap", str(EXAMPLE), "0", str(replacement), str(out_path))
            self.assertEqual(code, 2)
            self.assertIn("Duplicate lens identity", err)
            self.assertFalse(out_path.exists())

    def test_swap_refuses_to_grow_beyond_max_lenses(self):
        with TemporaryDirectory() as directory:
            # A four-lens roster (no identity 2) is already at MAX_LENSES; swap
            # replaces slot 3 with identity 2 and never grows the count.
            full = write_json(directory, "full.json", roster_doc(0, 1, 3, 4))
            out_path = Path(directory) / "out.json"
            code, out, err = run("swap", str(full), "3", str(SWAP_LENS), str(out_path))
            self.assertEqual((code, err), (0, ""))
            _, profiles, _ = roster.load_roster(out_path)
            self.assertEqual(len(profiles), roster.MAX_LENSES)
            self.assertEqual(profiles[3].lens_id, KEYS[2])

    def test_swap_requires_a_bin_roster(self):
        with TemporaryDirectory() as directory:
            sd_roster = write_json(directory, "sd.json", roster_doc(0, source="SD"))
            out_path = Path(directory) / "out.json"
            code, out, err = run("swap", str(sd_roster), "0", str(SWAP_LENS), str(out_path))
            self.assertEqual(code, 2)
            self.assertIn("must be source=BIN", err)
            self.assertFalse(out_path.exists())

    def test_swap_replacement_must_be_a_single_bin_lens(self):
        with TemporaryDirectory() as directory:
            two = write_json(directory, "two.json", roster_doc(2, 3))
            out_path = Path(directory) / "out.json"
            code, out, err = run("swap", str(EXAMPLE), "1", str(two), str(out_path))
            self.assertEqual(code, 2)
            self.assertIn("exactly one lens", err)
            sd_one = write_json(directory, "sdone.json", roster_doc(2, source="SD"))
            code, out, err = run("swap", str(EXAMPLE), "1", str(sd_one), str(out_path))
            self.assertEqual(code, 2)
            self.assertIn("source=BIN", err)

    def test_swap_refuses_to_overwrite_and_needs_a_json_target(self):
        with TemporaryDirectory() as directory:
            existing = write_json(directory, "out.json", roster_doc(0))
            code, out, err = run("swap", str(EXAMPLE), "0", str(SWAP_LENS), str(existing))
            self.assertEqual(code, 2)
            self.assertTrue(err.strip())
            not_json = Path(directory) / "out.txt"
            code, out, err = run("swap", str(EXAMPLE), "0", str(SWAP_LENS), str(not_json))
            self.assertEqual(code, 2)
            self.assertIn(".json", err)


class FailClosed(unittest.TestCase):
    def test_malformed_json_reports_an_error_not_a_traceback(self):
        with TemporaryDirectory() as directory:
            bad = Path(directory) / "bad.json"
            bad.write_text("not json", encoding="utf-8")
            code, out, err = run("list", str(bad))
            self.assertEqual(code, 2)
            self.assertTrue(err.startswith("error:"))
            self.assertEqual(out, "")

    def test_out_of_range_and_non_hex_slot_fail_closed(self):
        with TemporaryDirectory() as directory:
            out_path = Path(directory) / "out.json"
            code, _, err = run("swap", str(EXAMPLE), "9", str(SWAP_LENS), str(out_path))
            self.assertEqual(code, 2)
            self.assertIn("out of range", err)
            code, _, err = run("swap", str(EXAMPLE), "zzz", str(SWAP_LENS), str(out_path))
            self.assertEqual(code, 2)
            self.assertIn("0-based index or a 32-hex identity", err)
            # A 32-char selector that is not hexadecimal is a malformed identity,
            # not an unknown slot.
            code, _, err = run("swap", str(EXAMPLE), "z" * 32, str(SWAP_LENS), str(out_path))
            self.assertEqual(code, 2)
            self.assertIn("Invalid identity format", err)

    def test_invalid_pulse_window_in_a_lens_is_rejected(self):
        with TemporaryDirectory() as directory:
            broken = roster_doc(0)
            broken["lenses"][0]["presets"]["300"] = preset(0, 0)
            path = write_json(directory, "r.json", broken)
            with self.assertRaises(roster.RosterError):
                roster.load_roster(path)


if __name__ == "__main__":
    unittest.main()
