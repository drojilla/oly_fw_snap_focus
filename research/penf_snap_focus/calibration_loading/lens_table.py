"""List the model BIN inventory or edit a PEN-F 3101 JSON table preview."""

import argparse
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
LAB = HERE.parents[1] / "penf_snap_integration"
sys.path.insert(0, str(HERE.parent))
from calibration_loading import make_sd_profile as sd
from snap_focus_calibration import Calibration, LensProfile, valid_preset

LAYOUTS = LAB / "code_space/lens_layouts.json"
LAYOUT_HASH = "579765c7469d5e4f099cc8aafef5004c2f7cfc54a9f35cda7e90556f7069e6de"
TEST = "PEN-F E122 3101 synthetic test rows"
OBSERVED = "PEN-F E122 3101 observed preview"


def definition(profiles, synthetic):
    """Use the model's BIN row fields. The CRC covers the canonical binary data."""
    data, mounted = sd.encode(profiles, synthetic=synthetic)
    lenses = [dict(identity=p.lens_id, minimum_mm=None, source="BIN",
                   rows=[dict(preset_mm=r.preset_mm, pulse=r.nominal_pulse, tolerance=r.observed_deviation)
                         for r in p.rows]) for p in mounted]
    crc, = sd.wire.CHECK.unpack(data[-sd.wire.CHECK.size:])
    return dict(scope=TEST if synthetic else OBSERVED, lenses=lenses, crc32=f"{crc:08x}")


def load_table(path):
    doc = sd.read_json(path)
    sd.require_fields(doc, ("scope", "crc32", "lenses"), "BIN preview")
    if doc["scope"] not in (TEST, OBSERVED) or type(doc["lenses"]) is not list:
        raise ValueError("Invalid PEN-F 3101 table scope or inventory")
    synthetic = doc["scope"] == TEST
    profiles = []
    for lens in doc["lenses"]:
        sd.require_fields(lens, ("identity", "minimum_mm", "source", "rows"), "BIN lens")
        key = sd.identity(lens["identity"], synthetic=synthetic).hex()
        if lens["source"] != "BIN" or lens["minimum_mm"] is not None or type(lens["rows"]) is not list:
            raise ValueError("Expected BIN rows with no inferred minimum")
        rows = []
        for row in lens["rows"]:
            sd.require_fields(row, ("preset_mm", "pulse", "tolerance"), "BIN row")
            if not valid_preset(row["preset_mm"]):
                raise ValueError("Unknown BIN preset")
            rows.append(Calibration(key, row["preset_mm"], row["pulse"], row["tolerance"]))
        profiles.append(LensProfile(key, tuple(rows)))
    if definition(profiles, synthetic) != doc:
        raise ValueError("Table order, identity or CRC-32 mismatch")
    return profiles, synthetic


def space(count, hybrid):
    """Only the fixed record count changes the measured footprint."""
    raw = LAYOUTS.read_bytes()
    if sha256(raw).hexdigest() != LAYOUT_HASH:
        raise ValueError("Unrecognized lens layout evidence")
    record = json.loads(raw)["layouts"][str(count)]
    if record["table_bytes"] != sd.wire.HEADER.size + count * sd.wire.RECORD.size + sd.wire.CHECK.size:
        raise ValueError("Table size differs from the measured layout")
    name = "SD option A" if hybrid else "BIN"
    current = record["native_sd_a"]
    if hybrid:
        for section, row in current["sections"].items():
            left = row["margin_with_estimates"]
            if left < 0:
                raise ValueError(f"{name} exceeds section {section} by {-left} bytes with estimates")
        first = current["sections"]["1"]
        print(f"{name} table={record['table_bytes']} bytes, measured={current['measured']}, "
              f"estimated={current['estimated']}")
        print(f"Measured margins overall={current['measured_margin']}, section 1={first['measured_margin']}")
        print(f"Margins with estimates overall={current['margin_with_estimates']}, "
              f"section 1={first['margin_with_estimates']}")
    else:
        layout = record["first"]
        if not layout["arithmetic_fit"]:
            raise ValueError(f"{name} exceeds section 1 by {-layout['sections']['1']['slack']} bytes")
        print(f"{name} table={record['table_bytes']} bytes, total={layout['bytes']}, "
              f"left={layout['slack']}, section 1 left={layout['sections']['1']['slack']}")
        if not current["arithmetic_fit"]:
            print("This inventory only fits without SD option A under the small estimates.")
    print("Release margin unknown. No placement or lens is qualified.")


def edit(profiles, action, key, incoming):
    current = {p.lens_id: p for p in profiles}
    if action == "add" and key in current:
        raise ValueError("Lens already exists. Use replace")
    if action != "add" and key not in current:
        raise ValueError("Lens is missing from this table")
    if action == "remove":
        del current[key]
    else:
        selected = next((p for p in incoming if p.lens_id == key), None)
        if selected is None:
            raise ValueError("Lens is missing from the SD file")
        current[key] = replace(selected, source="BIN")
    return sorted(current.values(), key=lambda p: p.lens_id)


def run(args):
    if args.action == "list" and args.table is None:
        sys.path.insert(0, str(LAB))
        from workflow import LENSES
        print("SYNTHETIC TEST ONLY. Model fixture with symbolic identity. No calibrated BIN lenses.")
        space(len(LENSES), args.sd)
        sd.describe(LENSES)
        return
    profiles, synthetic = load_table(args.table) if args.table else ([], False)
    if args.action != "list":
        incoming = ()
        if args.action in ("add", "replace"):
            data = sd.read_input(args.profile, ".dat", sd.wire.MAX_BYTES)
            incoming = sd.read_sd(data, synthetic=args.synthetic)
            synthetic |= args.synthetic
        key = sd.identity(args.identity, synthetic=synthetic).hex()
        profiles = edit(profiles, args.action, key, incoming)
    doc = definition(profiles, synthetic)
    space(len(profiles), args.sd)
    if args.action != "list":
        sd.write_new(args.output, ".json", (json.dumps(doc, indent=2) + "\n").encode())
    print("SYNTHETIC TEST ONLY" if synthetic else "Operator-declared observed preview")
    print(f"BIN table CRC-32={doc['crc32']}")
    sd.describe(profiles)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("list", "add", "replace", "remove"):
        command = commands.add_parser(name, allow_abbrev=False)
        command.add_argument("--table", type=Path, required=name in ("replace", "remove"),
                             help="Existing JSON preview. Omit for model listing or first addition")
        command.add_argument("--sd", action="store_true", help="Require space with SD option A")
        if name != "list":
            command.add_argument("identity", help="32 hexadecimal digits")
            command.add_argument("--output", type=Path, required=True, help="New .json preview")
        if name in ("add", "replace"):
            command.add_argument("--profile", type=Path, required=True, help="SD-format .dat profile")
            source = command.add_mutually_exclusive_group(required=True)
            source.add_argument("--synthetic", action="store_true", help="Mark the entire preview as a test")
            source.add_argument("--observed", action="store_true", help="Declare the SD data observed")
    try:
        run(parser.parse_args())
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
