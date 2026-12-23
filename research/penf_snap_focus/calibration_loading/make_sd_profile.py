"""Generate a PEN-F E122 3101 Snap v1 SD data file from reviewed JSON."""

import argparse
import json
from pathlib import Path
import re
import sys
from zlib import crc32

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from calibration_loading import calibration_file as wire
from calibration_loading.file_cases import IDS as TEST_IDS
from snap_focus_calibration import Calibration, LensProfile, effective_tolerance, mount_profile, preset_mask

SLOTS = {str(mm) if mm is not None else "inf": mm for mm in wire.PRESETS_MM}


def identity(value, *, synthetic):
    if type(value) is not str or not re.fullmatch("[0-9a-fA-F]{32}", value):
        raise ValueError("Lens identity must be exactly 32 hexadecimal digits (16 bytes)")
    key = bytes.fromhex(value)
    if not wire._valid_id(key):
        raise ValueError("All-zero and all-ones identities are reserved")
    if not synthetic and key in TEST_IDS:
        raise ValueError("Known test identity requires --synthetic")
    return key


def unique_keys(items):
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("Duplicate JSON key")
    return result


def read_input(path, suffix, limit):
    if path.suffix.lower() != suffix or not path.is_file() or path.is_symlink():
        raise ValueError(f"Expected a regular {suffix} data file")
    with path.open("rb") as stream:
        if path.stat().st_size <= limit:
            data = stream.read(limit + 1)
            if len(data) <= limit:
                return data
    raise ValueError(f"{suffix} file exceeds {limit} bytes")


def read_json(path):
    return json.loads(read_input(path, ".json", 65536).decode("utf-8"), object_pairs_hook=unique_keys)


def write_new(path, suffix, data):
    if path.suffix.lower() != suffix:
        raise ValueError(f"Choose a new {suffix} data file")
    with path.open("xb") as stream:
        stream.write(data)


def require_fields(obj, fields, label):
    if type(obj) is not dict or set(obj) != set(fields):
        raise ValueError(f"{label} requires exactly {', '.join(fields)}")


def measurements(document, *, synthetic=False):
    """JSON null is the only explicit non-acceptance marker in the source."""
    require_fields(document, ("lenses",), "Measurement summary")
    lenses = document["lenses"]
    if type(lenses) is not list or not 1 <= len(lenses) <= wire.MAX_LENSES:
        raise ValueError(f"Supply 1 to {wire.MAX_LENSES} lenses")
    profiles = []
    for lens in lenses:
        require_fields(lens, ("identity", "presets"), "Lens")
        key = identity(lens["identity"], synthetic=synthetic).hex()
        require_fields(lens["presets"], SLOTS, f"{key} presets")
        rows = []
        for slot, mm in SLOTS.items():
            item = lens["presets"][slot]
            if item is None:
                continue
            label = f"{key} preset {slot}"
            require_fields(item, ("source", "pulse", "tolerance"), label)
            if item["source"] not in ("observed", "synthetic", "non-observed"):
                raise ValueError(f"{label} has unknown source")
            if item["source"] != "observed" and not synthetic:
                raise ValueError(f"{label} is not observed. Use --synthetic for tests only")
            rows.append(Calibration(key, mm, item["pulse"], item["tolerance"]))
        profiles.append(LensProfile(key, tuple(rows)))
    return profiles


def validate_row(row):
    pulse, tolerance = row.nominal_pulse, row.observed_deviation
    label = f"{row.lens_id} preset {row.preset_mm if row.preset_mm is not None else 'inf'}"
    if type(pulse) is not int or not 1 <= pulse <= 65535:
        raise ValueError(f"{label} requires an integer pulse in 1..65535")
    if type(tolerance) is not int or not 0 <= tolerance <= 65535:
        raise ValueError(f"{label} requires an integer tolerance in 0..65535")
    if pulse < tolerance or pulse + tolerance > 65535:
        raise ValueError(f"{label} pulse window exceeds 0..65535 and would veto BIN")


def read_sd(data, *, synthetic=False):
    """Validate every identity as the mounted lens, including unselected records."""
    if type(data) is not bytes or not wire.HEADER.size <= len(data) <= wire.MAX_BYTES:
        raise ValueError("Invalid SD profile length")
    magic, version, count, model, build, size = wire.HEADER.unpack_from(data)
    if (magic, version, model, build) != (b"SNAP", wire.VERSION, 122, 3101):
        raise ValueError("Expected SNAP version 4 for PEN-F E122 build 3101")
    if not 1 <= count <= wire.MAX_LENSES or size != len(data) or size != (
            wire.HEADER.size + count * wire.RECORD.size + wire.CHECK.size):
        raise ValueError("Invalid SD record count or size")
    end = size - wire.CHECK.size
    if wire.CHECK.unpack_from(data, end)[0] != crc32(data[:end]):
        raise ValueError("SD CRC-32 mismatch")
    profiles = []
    for key, *_ in wire.RECORD.iter_unpack(data[wire.HEADER.size:end]):
        identity(key.hex(), synthetic=synthetic)
        profile = wire.sd_profile(data, key, firmware_ids=frozenset())
        if profile is None:
            raise ValueError("Loader ignored SD file. Check for duplicate or unsorted identities")
        if profile.source != "SD":
            raise ValueError(f"{key.hex()} has a malformed SD row that would veto BIN")
        for row in profile.rows:
            validate_row(row)
        source, rows = mount_profile(key.hex(), (profile,))
        if source != "SD" or tuple(rows.values()) != profile.rows:
            raise ValueError(f"{key.hex()} has no usable SD selection and would require BIN fallback")
        profiles.append(profile)
    return tuple(profiles)


def encode(profiles, *, synthetic=False):
    """Serialize a single shared envelope, then compare the mounted rows exactly."""
    if not 1 <= len(profiles) <= wire.MAX_LENSES:
        raise ValueError(f"Supply 1 to {wire.MAX_LENSES} lenses")
    records = {}
    for profile in profiles:
        key = identity(profile.lens_id, synthetic=synthetic)
        if key in records:
            raise ValueError(f"Duplicate lens identity {key.hex()}")
        pairs = [wire.ABSENT] * len(wire.PRESETS_MM)
        for row in profile.rows:
            validate_row(row)
            pairs[wire.PRESETS_MM.index(row.preset_mm)] = (row.nominal_pulse, row.observed_deviation)
        records[key] = wire.RECORD.pack(key, *(value for pair in pairs for value in pair))
    payload = b"".join(records[key] for key in sorted(records))
    size = wire.HEADER.size + len(payload) + wire.CHECK.size
    body = wire.HEADER.pack(b"SNAP", wire.VERSION, len(records), 122, 3101, size) + payload
    data = body + wire.CHECK.pack(crc32(body))
    mounted = read_sd(data, synthetic=synthetic)
    expected = sorted(profiles, key=lambda p: p.lens_id)
    for before, after in zip(expected, mounted, strict=True):
        if before.rows != after.rows:
            raise ValueError(f"{before.lens_id} mounted rows differ from input")
    return data, mounted


def describe(profiles):
    for profile in profiles:
        source, rows = mount_profile(profile.lens_id, (profile,))
        print(f"{profile.lens_id} {source} mask=0x{preset_mask(rows):02x}")
        for slot, mm in SLOTS.items():
            row = rows.get(mm)
            if row is None:
                print(f"  {slot} unavailable")
                continue
            stored = row.observed_deviation
            # Preview the mounted row without a tighter caller limit.
            effective = effective_tolerance(65535, stored)
            print(f"  {slot} pulse={row.nominal_pulse} stored_tolerance={stored} "
                  f"effective_tolerance={effective}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("input", type=Path, help="Reviewed .json summary")
    parser.add_argument("output", type=Path, help="New .dat file")
    parser.add_argument("--synthetic", action="store_true", help="Mark the whole run as a synthetic test")
    args = parser.parse_args()
    try:
        profiles = measurements(read_json(args.input), synthetic=args.synthetic)
        data, mounted = encode(profiles, synthetic=args.synthetic)
        write_new(args.output, ".dat", data)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print("SYNTHETIC TEST ONLY" if args.synthetic else "Operator-declared observed data")
    print(f"{args.output} {len(data)} bytes CRC-32={wire.CHECK.unpack(data[-wire.CHECK.size:])[0]:08x}")
    describe(mounted)
    print("SNAP TEST uses the whole usable SD profile, with no BIN gap filling.")
    print("Absent, ignored or empty SD permits BIN fallback. A malformed matching row vetoes BIN.")


if __name__ == "__main__":
    main()
