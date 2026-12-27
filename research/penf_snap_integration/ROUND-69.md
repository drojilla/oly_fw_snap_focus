# Round 69 · The measured 2026-12-27 Olympus 25 mm f/1.8 table, encoded as a single-lens SD profile (SNAP TEST)

**The measured focus-step table of the Olympus M.Zuiko Digital 25 mm f/1.8 is
encoded into the Snap wire format as a single-lens SD profile (SNAP TEST) across
all seven Snap distances.** The 25 mm is the decided SD/SNAP-TEST lens for now;
BIN promotion is deferred to the user. The single-lens SD file is **60 bytes**
(12-byte header + one 44-byte record + 4-byte CRC). Unlike the Lumix 14 mm, the
25 mm does **not** collapse its far distances: all seven presets were measured
independently, so each preset is its own calibrated row. No `code_space` source,
JSON, pin or margin table changed; this round adds the builder, the evidence
file, a `Measured25mmSd` test suite and this report.

The lens-drive data is real (observed). On 2026-12-27 the drive value was read
from each shot's Olympus MakerNote `Focus Step Count` with exiftool, nailing
focus at measured distances, two shots per distance (one approaching from
infinity, one from macro). EXIF Focus Distance was ignored. The evidence is
[measured_25mm_20261227.json](../penf_snap_focus/measured_25mm_20261227.json).
Scope is Olympus PEN-F E122 stock 3.1 build 3101, main block SHA-256
`a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` (STATIC). This
round is offline: no stock instruction ran, and no camera, card, image, flashing
or physical placement was involved. Boot, update, calibration and HSL paths are
unchanged.

## The encoded SD table (SNAP TEST)

Each row is one Snap preset: the qualified drive step and its acceptance
tolerance (`±` the observed deviation). Steps are raw lens-drive units; the lens
endpoints are the catalogue Focus Step Infinity / Near. These step/tolerance
values are MODELLED from the real measured pairs by `single_shot_qualify`
(round(median) nominal, max-abs deviation).

### Olympus M.Zuiko 25 mm f/1.8 — infinity 234, near 992 (all 7 distances)

| Distance | Step | Tolerance | Measured pair (near, far) |
| --- | ---: | ---: | --- |
| 300 mm | 817 | ±2 | 819, 815 |
| 500 mm | 569 | ±3 | 572, 566 |
| 1000 mm | 398 | ±2 | 400, 397 |
| 2000 mm | 314 | ±4 | 318, 310 |
| 3000 mm | 290 | ±2 | 291, 288 |
| 5000 mm | 276 | ±4 | 279, 272 |
| INF | 242 | ±2 | 244, 241 |

Clean and strictly monotonic: the step falls as the distance grows, with no far
collapse. The step decreases toward infinity, so 234 is the low endpoint. The
INF shots (244/241) sit 8 steps toward near of that catalogue endpoint
(infinity landed slightly near, not past the stop); the stored infinity target
is the measured median 242, within mechanical play (`INFINITY_OVERSHOOT_STEPS`
= 8, which also covers overshoot below 234).

Encoded size (one 44-byte record; the CRC depends on the placeholder identity,
see below): single-lens SD file **60 bytes**, CRC-32 `d3e44803` (MODELLED).

## No far collapse on the 25 mm

Unlike the 14 mm f/2.5 (round 68), the 25 mm f/1.8 kept its far distances
distinct down the measured range: 2000/3000/5000/INF measured 314 → 290 → 276 →
242, strictly decreasing. The 0.3 m preset also focused this time (no far
collapse, no missing near preset), so all seven presets are independently
calibrated rows. No value is repeated and nothing is collapsed.

## SD placement now, BIN headroom for later

The 25 mm ships as a single-lens **SD profile (SNAP TEST)**: it is not promoted
into the built-in BIN table in this round. BIN promotion is the user's later
call. The byte headroom for that decision (MODELLED, from the pinned round-68
[lens_layouts.json](code_space/lens_layouts.json) two-lens layout):

| Item | Bytes |
| --- | ---: |
| 2-lens BIN table margin with estimates (round 68) | +392 |
| A third BIN lens record (fixed `<16s14H>`) | +44 |
| **3-lens BIN margin with estimates (would still fit)** | **+348** |

So promoting the 25 mm into BIN as a third record would still fit with **+348 B**
to spare, if the user chooses it. The Snap record is fixed-width regardless of
how many preset slots a lens fills, and the controller's inline preset tests are
driven by the seven distances, not the pulse magnitudes, so the real values move
no byte. The +392 overall margin itself remains **unproven for release**, exactly
as [round 64](ROUND-64.md) and [round 68](ROUND-68.md) left it (MODELLED, not
STATIC).

## The qualify() sample floor — same as round 68

The stock `qualify()` in
[snap_focus_calibration.py](../penf_snap_focus/snap_focus_calibration.py)
requires **at least two** optically verified samples **per direction**. The
2026-12-27 field protocol took **one** shot per approach (two per distance), so
`qualify()` rejects it with "Insufficient samples from both directions". That
function is a pinned model source (its SHA-256 is pinned in
[integration-r62.json](integration-r62.json) and the `code_space` and integration
evidence), so it is left unmodified. The new builder
[measured_25mm_calibration.py](../penf_snap_focus/measured_25mm_calibration.py)
reuses `Observation`/`Calibration`/`LensProfile`/`PRESETS_MM` and the wire
encoder, and its `single_shot_qualify` applies `qualify()`'s **exact** acceptance
arithmetic — `round(median(near + far))` for the nominal, `max(abs(pulse −
nominal))` for the deviation, every other check identical — to the
one-per-direction samples. The test suite asserts the stock `qualify()` rejects
the real protocol, documenting the floor.

**Decision for the user (unchanged from round 68):** accept `single_shot_qualify`
as the documented field-protocol path, or, in a later dedicated change on
hardware, lower the stock floor to one sample per direction and regenerate the
full pinned baseline.

## Builder, test and evidence

- [measured_25mm_calibration.py](../penf_snap_focus/measured_25mm_calibration.py)
  reads the evidence, builds the SD `LensProfile` and encodes it; run it directly
  to print the table, record size, file size and round-trip check.
- [calibration_loading/test_profiles.py](../penf_snap_focus/calibration_loading/test_profiles.py)
  gains a `Measured25mmSd` suite (five tests): the stock-`qualify()` rejection
  with the 300 mm nominal, all seven presets independently calibrated, a match
  against the measured medians, a wire round-trip with the 44-byte record and
  60-byte single-lens file size, and the travel-range plus strict monotonicity.
- [measured_25mm_20261227.json](../penf_snap_focus/measured_25mm_20261227.json)
  is the evidence file.

## What stays open (NEEDS-PHYSICAL)

- **The real lens identity is a synthetic placeholder.** The real firmware 16-byte
  25 mm identity is not captured, so the record uses the synthetic test identity
  `file_cases.IDS[0]`. The footprint is identity-value independent, so this does
  not affect the 60-byte measurement; the CRC shown is for the placeholder
  identity only. (NEEDS-PHYSICAL)
- **No on-camera confirmation.** Nothing yet consumes these steps on stock; the
  native routine that would drive focus to a stored step is unbound and unpriced.
  The step/tolerance values are MODELLED from the measured captures, not verified
  by driving the lens. (NEEDS-PHYSICAL)
- **BIN promotion is the user's call.** The +348 B 3-lens headroom is MODELLED
  from the pinned two-lens layout; the release margin itself is still not proven,
  as in [round 67](ROUND-67.md).
