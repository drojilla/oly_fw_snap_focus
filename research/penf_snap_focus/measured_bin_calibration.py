"""Build the measured 2026-12-27 BIN focus tables (17 mm + 14 mm) for PEN-F 3101.

This reuses the existing calibration structure without reinventing it:
``Observation``/``Calibration``/``LensProfile``/``PRESETS_MM`` from
``snap_focus_calibration`` and the wire encoder from
``calibration_loading.make_sd_profile``.

Field protocol vs. the stock engine
-----------------------------------
``snap_focus_calibration.qualify`` requires at least two optically verified
samples per direction. The 2026-12-27 capture took exactly one shot per
approach (two shots per distance: one approaching from infinity, one from
macro), so the stock ``qualify`` rejects it with "Insufficient samples from
both directions". ``qualify`` is a pinned model source (its SHA-256 is pinned
in ``integration-r62.json`` and other evidence), so it is left unmodified.
``single_shot_qualify`` below applies ``qualify``'s exact acceptance
arithmetic -- ``round(median(near + far))`` for the nominal and
``max(abs(pulse - nominal))`` for the deviation -- to the one-per-direction
samples, keeping every other acceptance check identical.

14 mm far collapse
------------------
On the Lumix 14 mm f/2.5 the far distances (2000/3000/5000/INF) collapse into a
single focus zone (all measured within step 120..152, hyperfocal 3.27 m at
f/2.5). They are NOT calibrated independently: the four far presets share one
documented near-hyperfocal nominal step derived from the measured far cluster,
so selecting any far distance drives to the hyperfocal plane.

Identities
----------
The 14 mm record is keyed by its real firmware identity, reconciled from the
diagnostic-shell read (``lens_identity``). The 17 mm identity is not captured
yet, so its record stays under a synthetic test identity (``file_cases.IDS``).
The encoded footprint is identity-value independent (fixed 44-byte records), so
this measures the real tables' true size either way.
"""

import argparse
import json
from pathlib import Path
import re
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from calibration_loading import file_cases, lens_identity, make_sd_profile as sd
from snap_focus_calibration import (
    Calibration, LensProfile, Observation, PRESETS_MM, valid_identity, valid_preset)

MEASURED = HERE / "measured_calibration_20261227.json"
LAYOUTS = HERE.parents[0] / "penf_snap_integration/code_space/lens_layouts.json"

# Slot order "300".."5000","INF" mapped to the firmware presets in mm (None = INF).
SLOT_MM = {("INF" if mm is None else str(mm)): mm for mm in PRESETS_MM}

# Measured near-pair spreads are at most 3 steps; accept up to 8 (documented).
NEAR_TOLERANCE = 8
# Focus can land a few steps past the infinity hard stop. Observed maximum is 7
# steps (17 mm INF nominal 854 vs catalogue infinity endpoint 861); allow 8.
INFINITY_OVERSHOOT_STEPS = 8

# Measured-file order (17 mm, then 14 mm). The 14 mm identity is the real one
# reconciled from the diagnostic-shell CHARACTER read (lens_identity). The 17 mm
# identity has not been read from the camera yet (NEEDS-PHYSICAL); it stays
# synthetic until a `lens data lens 001` read of that lens supplies its fields.
IDENTITIES = {
    "olympus-17mm-f1.8": file_cases.IDS[0].hex(),
    "lumix-14mm-f2.5-ii": lens_identity.lumix_14mm_key().hex(),
}


def load_measurements(path=MEASURED):
    return json.loads(path.read_text(encoding="utf-8"))


def observations(lens_id, slot, pair):
    """Two optically verified observations: higher step = near, lower = far."""
    hi, lo = max(pair), min(pair)
    return [Observation(lens_id, SLOT_MM[slot], "near", hi, True),
            Observation(lens_id, SLOT_MM[slot], "far", lo, True)]


def single_shot_qualify(samples, lens_id, preset_mm, *, max_pulse_deviation=NEAR_TOLERANCE):
    """qualify() for one optically verified shot per direction.

    Mirrors ``snap_focus_calibration.qualify`` with its per-direction sample
    floor reduced from two to one; every guard, check order and arithmetic is
    otherwise identical, so the result is the Calibration the stock engine would
    produce if its floor permitted the real one-shot-per-approach field protocol.
    """
    if not valid_identity(lens_id):
        raise ValueError("Missing lens identity")
    if not valid_preset(preset_mm):
        raise ValueError("Unknown Snap Focus preset")
    if type(max_pulse_deviation) is not int or max_pulse_deviation < 0:
        raise ValueError("Invalid calibration criteria")
    groups = {"near": [], "far": []}
    for sample in samples:
        if sample.lens_id != lens_id or sample.preset_mm != preset_mm:
            continue
        if not valid_preset(sample.preset_mm):
            raise ValueError("Unknown observation preset")
        if type(sample.pulse) is not int or not 0 <= sample.pulse <= 0xFFFF:
            raise ValueError("Sample pulse must be an unsigned 16-bit integer")
        if sample.optically_verified is not True:
            raise ValueError("Sample did not meet optical acceptance")
        if sample.approach not in groups:
            raise ValueError("Unknown approach direction")
        groups[sample.approach].append(sample.pulse)
    if any(len(group) < 1 for group in groups.values()):
        raise ValueError("Insufficient samples from both directions")
    pulses = groups["near"] + groups["far"]
    nominal = round(median(pulses))
    deviation = max(abs(pulse - nominal) for pulse in pulses)
    if deviation > max_pulse_deviation:
        raise ValueError("Observed pulse deviation exceeds the calibration criterion")
    return Calibration(lens_id, preset_mm, nominal, deviation)


def far_cluster(lens_entry):
    """Flatten the unassigned 14 mm far-cluster samples from the evidence note."""
    note = lens_entry["_far_collapse"]
    if "unassigned:" not in note:
        raise ValueError("No far-cluster samples found in the collapse note")
    pairs = re.findall(r"\[(\d+),\s*(\d+)\]", note.split("unassigned:", 1)[1])
    if not pairs:
        raise ValueError("No far-cluster samples found in the collapse note")
    return [int(value) for pair in pairs for value in pair]


def collapse_step(lens_entry):
    """Single near-hyperfocal nominal + deviation from the measured far cluster."""
    values = far_cluster(lens_entry)
    nominal = round(median(values))
    deviation = max(abs(value - nominal) for value in values)
    return nominal, deviation


# Presets that collapse to the hyperfocal step on a short lens, nearest first.
FAR_PRESETS = (2000, 3000, 5000, None)


def build_profile(lens_key, lens_entry):
    """One BIN LensProfile for a measured lens, reusing the stock structure."""
    identity = IDENTITIES[lens_key]
    rows = []
    for slot, pair in lens_entry["pairs_mm"].items():
        rows.append(single_shot_qualify(observations(identity, slot, pair),
                                        identity, SLOT_MM[slot]))
    if "_far_collapse" in lens_entry:
        nominal, deviation = collapse_step(lens_entry)
        for mm in FAR_PRESETS:
            rows.append(Calibration(identity, mm, nominal, deviation))
    rows.sort(key=lambda row: PRESETS_MM.index(row.preset_mm))
    return LensProfile(identity, tuple(rows), source="BIN")


def build_profiles(document=None):
    document = document or load_measurements()
    return [build_profile(key, document["lenses"][key]) for key in IDENTITIES]


def encode_tables(profiles=None):
    """Encode each profile and the combined two-lens table, with exact sizes."""
    profiles = profiles or build_profiles()
    result = {}
    for profile in profiles:
        data, _ = sd.encode([profile], synthetic=True)
        crc, = sd.wire.CHECK.unpack(data[-sd.wire.CHECK.size:])
        result[profile.lens_id] = dict(bytes=len(data), crc32=f"{crc:08x}")
    data, _ = sd.encode(profiles, synthetic=True)
    crc, = sd.wire.CHECK.unpack(data[-sd.wire.CHECK.size:])
    result["combined"] = dict(records=len(profiles), bytes=len(data), crc32=f"{crc:08x}")
    return result


def _describe(document, profiles):
    names = {identity: key for key, identity in IDENTITIES.items()}
    for profile in profiles:
        entry = document["lenses"][names[profile.lens_id]]
        kind = "synthetic" if bytes.fromhex(profile.lens_id) in file_cases.IDS else "real"
        print(f"{names[profile.lens_id]}  ({kind} id {profile.lens_id})  "
              f"inf={entry['step_infinity']} near={entry['step_near']}")
        for row in profile.rows:
            slot = "INF" if row.preset_mm is None else f"{row.preset_mm} mm"
            collapsed = row.preset_mm in FAR_PRESETS and "_far_collapse" in entry
            tag = "  [collapsed/hyperfocal]" if collapsed else ""
            print(f"    {slot:>7}: step={row.nominal_pulse} tol=±{row.observed_deviation}{tag}")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.parse_args()
    document = load_measurements()
    profiles = build_profiles(document)
    _describe(document, profiles)
    tables = encode_tables(profiles)
    print()
    for profile in profiles:
        row = tables[profile.lens_id]
        print(f"{profile.lens_id}: {row['bytes']} bytes CRC-32={row['crc32']}")
    combined = tables["combined"]
    print(f"combined {combined['records']} records: {combined['bytes']} bytes "
          f"CRC-32={combined['crc32']}")
    if LAYOUTS.is_file():
        measured = json.loads(LAYOUTS.read_text())["layouts"][str(combined["records"])]
        native = measured["native_sd_a"]
        print(f"measured footprint (synthetic 2-lens layout): table={measured['table_bytes']} bytes, "
              f"controller measured={native['measured']} bytes, estimated={native['estimated']} bytes")
        print(f"overall margin with estimates={native['margin_with_estimates']} bytes "
              f"(smallest section {min(s['margin_with_estimates'] for s in native['sections'].values())})")
    print("Real 14 mm identity, synthetic 17 mm placeholder. Real pulse/tolerance "
          "values. No camera, firmware or placement.")


if __name__ == "__main__":
    main()
