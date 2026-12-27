# Round 68 · The measured 2026-12-27 BIN focus tables (17 mm + 14 mm), encoded and sized

**The first real measured focus-step tables are encoded into the Snap wire
format: the Olympus M.17 mm f/1.8 across all seven Snap distances and the
Lumix G 14 mm f/2.5 II across the three near distances, with the 14 mm far
distances deliberately collapsed to one hyperfocal step.** The two-lens BIN
table is **104 bytes** (12-byte header + two 44-byte records + 4-byte CRC),
byte-for-byte the size the synthetic two-lens layout already measured in
[round 60](ROUND-60.md) / [round 64](ROUND-64.md). Because records are
fixed-width and the controller code is driven by the seven preset distances,
not by the pulse magnitudes, **the real values do not move any byte**: the
overall margin stays **+392** with estimates (5,272 measured, 1,568 estimated;
smallest section +16). No `code_space` source, JSON, pin or margin table
changed; this round adds the two tables, a reusable builder, a round-trip test
and this report.

The data is real. On 2026-12-27 the lens-drive value was read from each shot's
Olympus MakerNote `Focus Step Count` with exiftool, nailing focus on a
Siemens-star chart at measured distances, two shots per distance (one
approaching from infinity, one from macro). The evidence is
[measured_calibration_20261227.json](../penf_snap_focus/measured_calibration_20261227.json).
Scope is Olympus PEN-F E122 stock 3.1 build 3101, main block SHA-256
`a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4`. This round
is offline: no stock instruction ran, and no camera, card, image, flashing or
physical placement was involved. Boot, update, calibration and HSL paths are
unchanged.

## The two encoded BIN tables

Each row is one Snap preset: the qualified drive step and its acceptance
tolerance (`±` the observed deviation). Steps are raw lens-drive units; the
lens endpoints are the catalogue Focus Step Infinity / Near.

### Olympus M.17 mm f/1.8 — infinity 861, near 1606 (all 7 distances)

| Distance | Step | Tolerance | Notes |
| --- | ---: | ---: | --- |
| 300 mm | 1476 | ±2 | |
| 500 mm | 1210 | ±3 | |
| 1000 mm | 1033 | ±3 | |
| 2000 mm | 942 | ±0 | both shots equal |
| 3000 mm | 916 | ±0 | both shots equal |
| 5000 mm | 888 | ±1 | |
| INF | 854 | ±1 | sits 7 steps past the catalogue infinity endpoint (861); mechanical overshoot |

Clean and strictly monotonic: the step falls as the distance grows. The INF
shots (855/854) land a few steps beyond the catalogue infinity hard stop (861);
the stored infinity target is the measured 854, within mechanical play.

### Lumix G 14 mm f/2.5 II — infinity 112, near 409 (near measured, far collapsed)

| Distance | Step | Tolerance | Notes |
| --- | ---: | ---: | --- |
| 300 mm | 282 | ±1 | measured |
| 500 mm | 212 | ±2 | measured |
| 1000 mm | 174 | ±1 | measured |
| 2000 mm | 142 | ±22 | collapsed / hyperfocal |
| 3000 mm | 142 | ±22 | collapsed / hyperfocal |
| 5000 mm | 142 | ±22 | collapsed / hyperfocal |
| INF | 142 | ±22 | collapsed / hyperfocal |

Encoded sizes (one 44-byte record each; the CRC depends on the placeholder
identity, see below): 17 mm table 60 bytes, 14 mm table 60 bytes, combined
two-lens table **104 bytes**.

## The 14 mm far-collapse decision

At f/2.5 on a 14 mm the hyperfocal distance is 3.27 m, so every far distance
focuses to one zone. The measured far shots confirm it: 2000/3000/5000/INF all
landed within step 120..152 (the catalogue infinity endpoint is 112), with no
monotonic order — the five measured far pairs are unassignable to individual
distances. Inventing seven distinct far steps would be fabrication.

**Decision: the four far presets (2000, 3000, 5000, INF) share one documented
near-hyperfocal step — 142, the rounded median of the ten measured far-cluster
samples — with tolerance ±22 (the cluster half-span).** The four rows are
explicitly marked collapsed / hyperfocal, not independently calibrated.
Selecting any far distance on the 14 mm drives to the hyperfocal plane, which is
the correct optical behaviour. This is one documented value repeated, never
seven invented distinct steps.

Alternative considered and rejected: fill only the INF slot and leave
2000/3000/5000 absent (BIN gap → "unavailable"). Rejected because 2–5 m is
inside the hyperfocal zone, so those presets should focus, not report
unavailable. The collapse is flagged for the user to confirm.

## Code-space cost and margin

The Snap record is fixed-width (`<16s14H>` = 44 bytes) regardless of how many
preset slots a lens fills, and the controller's inline preset tests are driven
by the seven distances, not by pulse values. The real 17 mm (7 filled slots)
and 14 mm (3 measured + 4 collapsed) therefore encode to exactly the footprint
the synthetic two-lens layout already measured:

| Item | Bytes |
| --- | ---: |
| Two-lens BIN table (header 12 + 2×record 44 + CRC 4) | 104 |
| Second real record over a one-lens table | +44 |
| Controller measured (SD option A, two lenses) | 5,272 |
| Controller estimated (unpriced externals) | 1,568 |
| **Overall margin with estimates** | **+392** |
| Smallest section margin with estimates (section 5) | +16 |

These equal the pinned [lens_layouts.json](code_space/lens_layouts.json) count-2
row to the byte. **The +392 overall margin still holds with the real tables
encoded, and no byte changed, so no pin, JSON, margin table or
`tools/check_snap_counts.py` was regenerated.** The margin itself remains
unproven for release, exactly as [round 64](ROUND-64.md) left it.

## The qualify() sample floor — flagged for the user

The stock `qualify()` in
[snap_focus_calibration.py](../penf_snap_focus/snap_focus_calibration.py)
requires **at least two** optically verified samples **per direction**. The
2026-12-27 field protocol took **one** shot per approach (two per distance), so
`qualify()` rejects it with "Insufficient samples from both directions". That
function is a pinned model source — its SHA-256 is pinned in
[integration-r62.json](integration-r62.json) and in the `code_space` and
integration evidence — and relaxing the floor would invalidate pinned digests
that need the GNU MN10300 engine to regenerate, which is out of scope offline.

So the engine was **left unmodified**. The new builder
[measured_bin_calibration.py](../penf_snap_focus/measured_bin_calibration.py)
reuses `Observation`/`Calibration`/`LensProfile`/`PRESETS_MM` and the wire
encoder, and its `single_shot_qualify` applies `qualify()`'s **exact**
acceptance arithmetic — `round(median(near + far))` for the nominal,
`max(abs(pulse − nominal))` for the deviation, every other check identical — to
the one-per-direction samples. The round-trip test asserts the stock
`qualify()` rejects the real protocol, documenting the floor.

**Decision for the user:** accept `single_shot_qualify` as the documented
field-protocol path, or, in a later dedicated change on hardware, lower the
stock floor to one sample per direction and regenerate the full pinned baseline.

## Builder, test and evidence

- [measured_bin_calibration.py](../penf_snap_focus/measured_bin_calibration.py)
  reads the evidence, builds both BIN `LensProfile`s and encodes them; run it
  directly to print the tables, sizes and margin.
- [calibration_loading/test_profiles.py](../penf_snap_focus/calibration_loading/test_profiles.py)
  gains a `MeasuredBinTables` suite (six tests): the stock-`qualify()`
  rejection, a match against the measured medians, a wire round-trip, the
  travel-range and near-monotonic bounds, the 14 mm far collapse, and the
  104-byte footprint against the measured two-lens layout.
- [measured_calibration_20261227.json](../penf_snap_focus/measured_calibration_20261227.json)
  is the evidence file.

## What stays open

- **Lens identities are synthetic placeholders.** Real firmware 16-byte lens
  identities are not captured, so the records use the synthetic test identities
  `file_cases.IDS`. The footprint is identity-value independent, so this does
  not affect the 104-byte measurement; the CRCs shown are for the placeholder
  identities only.
- **The 25 mm SD-profile lens is deferred** and intentionally not added; the
  45 mm was a wrong-lens batch and is ignored.
- **The lens DRIVE path is still unproven.** Nothing yet consumes these steps on
  stock; the native routine that would drive focus to a stored step is unbound
  and unpriced. Zero bytes are qualified for placement.
- The release margin is still not proven, as in [round 67](ROUND-67.md).
