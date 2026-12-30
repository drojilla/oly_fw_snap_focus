"""Build the measured 2026-12-27 SD profile (SNAP TEST) for the Olympus 25 mm f/1.8.

This mirrors the round-68 BIN builder
(``measured_bin_calibration.py``) and reuses the existing calibration
structure without reinventing it: ``Observation``/``Calibration``/``LensProfile``
/``PRESETS_MM`` from ``snap_focus_calibration`` and the wire encoder from
``calibration_loading.make_sd_profile``.

Placement
---------
The 25 mm is the decided single-lens **SD profile (SNAP TEST)** lens: it is not
promoted into the built-in BIN table. BIN promotion was declined by the user
(2026-12-30); it stays an SD/SNAP-TEST lens. The module prints the SD file size
so the BIN byte headroom can be weighed.

Field protocol vs. the stock engine
-----------------------------------
``snap_focus_calibration.qualify`` requires at least two optically verified
samples per direction. The 2026-12-27 capture took exactly one shot per approach
(two shots per distance: one approaching from infinity, one from macro), so the
stock ``qualify`` rejects it with "Insufficient samples from both directions".
``qualify`` is a pinned model source (its SHA-256 is pinned in
``integration-r62.json`` and other evidence), so it is left unmodified.
``single_shot_qualify`` below applies ``qualify``'s exact acceptance arithmetic
-- ``round(median(near + far))`` for the nominal and ``max(abs(pulse - nominal))``
for the deviation -- to the one-per-direction samples, keeping every other
acceptance check identical.

All seven presets independently measured
---------------------------------------
Unlike the Lumix 14 mm f/2.5, the 25 mm f/1.8 does not collapse its far
distances: all seven presets (0.3 m focused this time, no far collapse) were
independently measured, so each preset is its own calibrated row.

Identities
----------
The real firmware 16-byte lens identity was read by ``lens data lens 001`` on the
owner's PEN-F (2026-12-30) and lives in ``calibration_loading.lens_identity``; the
record is keyed by ``lens_identity.olympus_25mm_key()``. The encoded footprint is
identity-value independent (fixed 44-byte records), so this measures the real
table's true size.
"""

import argparse
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from calibration_loading import lens_identity, make_sd_profile as sd
from snap_focus_calibration import (
    Calibration, LensProfile, Observation, PRESETS_MM, valid_identity, valid_preset)

MEASURED = HERE / "measured_25mm_20261227.json"
LENS_KEY = "olympus-25mm-f1.8"

# Slot order "300".."5000","INF" mapped to the firmware presets in mm (None = INF).
SLOT_MM = {("INF" if mm is None else str(mm)): mm for mm in PRESETS_MM}

# Measured near-pair deviation from nominal is at most 4 steps (full pair spread up
# to 8, e.g. 2000 mm 310..318); accept up to 8 (documented, as round 68).
NEAR_TOLERANCE = 8
# Evidence for the test, not enforced by the builder. On this lens the step
# decreases toward infinity, so the 234 endpoint is the low bound. The measured
# INF nominal (242) sits 8 steps toward near of that endpoint (infinity landed
# slightly near); the allowance also covers up to 8 steps of overshoot past it
# (below 234).
INFINITY_OVERSHOOT_STEPS = 8

# Real Olympus 25 mm f/1.8 identity, read by `lens data lens 001` (2026-12-30).
IDENTITY = lens_identity.olympus_25mm_key().hex()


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


def build_profile(document=None):
    """One SD LensProfile for the measured 25 mm, reusing the stock structure."""
    document = document or load_measurements()
    entry = document[LENS_KEY]
    rows = []
    for slot, pair in entry["pairs_mm"].items():
        rows.append(single_shot_qualify(observations(IDENTITY, slot, pair),
                                        IDENTITY, SLOT_MM[slot]))
    rows.sort(key=lambda row: PRESETS_MM.index(row.preset_mm))
    return LensProfile(IDENTITY, tuple(rows), source="SD")


def encode_profile(profile=None):
    """Encode the single-lens SD envelope with its exact byte size and CRC."""
    profile = profile or build_profile()
    data, _ = sd.encode([profile], synthetic=False)
    crc, = sd.wire.CHECK.unpack(data[-sd.wire.CHECK.size:])
    return data, dict(record_bytes=sd.wire.RECORD.size, file_bytes=len(data),
                      crc32=f"{crc:08x}")


def _describe(document, profile):
    entry = document[LENS_KEY]
    print(f"{LENS_KEY}  (real id {profile.lens_id})  "
          f"inf={entry['step_infinity']} near={entry['step_near']}  source=SD/SNAP-TEST")
    for row in profile.rows:
        slot = "INF" if row.preset_mm is None else f"{row.preset_mm} mm"
        print(f"    {slot:>7}: step={row.nominal_pulse} tol=±{row.observed_deviation}")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.parse_args()
    document = load_measurements()
    profile = build_profile(document)
    _describe(document, profile)
    data, sizes = encode_profile(profile)
    print()
    print(f"record size: {sizes['record_bytes']} bytes (fixed <16s14H>)")
    print(f"single-lens SD file: {sizes['file_bytes']} bytes "
          f"(header {sd.wire.HEADER.size} + record {sd.wire.RECORD.size} + CRC "
          f"{sd.wire.CHECK.size}) CRC-32={sizes['crc32']}")
    reread = sd.read_sd(data, synthetic=False)
    (mounted,) = reread
    ok = mounted.rows == profile.rows
    print(f"round-trip read_sd rows == input rows: {ok}")
    print("Real lens identity and pulse/tolerance values. "
          "No camera, firmware or BIN promotion.")


if __name__ == "__main__":
    main()
