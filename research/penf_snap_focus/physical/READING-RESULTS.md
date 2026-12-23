# Read the focus photographs

Use this with the [test plan](TEST-PLAN.md) and [optical workflow](../OPTICAL-ANALYSIS.md)
for stock PEN-F E122 3.1 build 3101 and the original 17 mm f/1.8.
**For phase 0, finish at the optical report.** A sharp image answers an
optical question. The camera has no demonstrated Snap confirmation here.

## Compare one test image with its reference

1. View both at the same magnification, starting at 100% (one image
   pixel per display pixel). Compare exactly the same part of the frame.
   Check dimensions, framing, brightness, lighting, aperture, orientation
   and processing. If the reference is poor or the target moved, use
   `pending`, record the problem and repeat the setup.
2. On the **Siemens star**, look from the outside inward. Compare where
   separate black and white spokes merge into grey. Separation closer
   to the centre suggests finer detail. Ignore the centre cross, false
   rings, colour ripples and apparent reversals of black and white.
3. On the **tilted squares**, compare the width and cleanliness of the
   transition from white to black. A soft transition suggests blur.
   Double edges or a directional smear suggest shake. A bright outline
   can come from sharpening. Compare corresponding corners. If one side
   differs, recheck alignment before blaming focus.
4. On the **bar groups**, note the finest group still showing distinct
   stripes in both rows. Compare against the reference at that distance.
   When even the reference cannot resolve a group, it tells you little.
5. On the **distant subject**, compare the same fixed fine feature.
   Changing haze, shimmer, moving foliage or a nearby printed sheet
   cannot give a reliable infinity reference. Repeat under stable conditions.

### Read the 45° strip

1. Check that zero coincided with the target plane and the **+** end
   was farther away. Compare the narrow black bars and ticks above and
   below zero with the matching reference. Record the sharpest band
   in **paper millimetres** in your notes alongside the shot ID.
2. At 45°, approximate depth along the lens axis is the signed paper
   reading divided by √2. A peak at +20 mm suggests detail about 14 mm
   behind the chart. At −20 mm it is about 14 mm in front. Read the
   printed labels, not the apparent spacing of pixels in perspective.
3. If −30 to +40 looks equally sharp, record the interval. If the whole
   strip is sharp or blurred, the peak is outside it or the angle is
   uncertain, leave depth unresolved. Depth of field and off-axis detail
   limit this check, especially at longer distances. A strip reading
   never changes `distance_mm` or supplies motor pulses.

### Compare staggered targets

For 3 and 5 m, use the [measured depth series](TEST-PLAN.md#depth-targets-at-3-and-5-m)
in place of the strip. At 17 mm f/1.8 a 15 µm blur criterion gives
2.35–4.16 m and 3.41–9.36 m respectively. Even a nominal one-pixel
criterion gives 2.82–3.20 m and 4.53–5.58 m. A ruler spanning just
±85 mm cannot locate the focus peak there.

1. List the measured depths in order and mark the intended plane.
   Compare the same edge on each target at 100% in the test and
   reference images. Record sharper, similar, softer or unreadable.
   Different sizes, contrast and field position can bias a comparison
   between targets. Keep the analyzer rectangle on the central sheet.
2. Look for an asymmetric change across the series. If the centre
   softens while nearer detail improves and farther detail degrades,
   record evidence of a near shift. Reverse the signs for a far shift.
   Confirm it across independent approaches. Uniform softness calls
   for a shake and exposure check.
3. Keep all equally sharp planes. For example, a tie at 4, 5 and 6 m
   with weaker neighbours at 3 and 8 m is a sampled 4–6 m plateau,
   with the transitions unresolved between samples. Record both
   neighbours and alignment uncertainty. Spacing near 3 m is 0.5 m,
   near 5 m it is 1 m. These are sampling intervals, never guaranteed
   precision. A tie may support repeatable detail at the centre while
   leaving peak position unknown. If either side is missing or a shift
   cannot be assessed, mark the comparison pending. Keep the measured
   centre distance in the CSV and the depth notes beside the shot ID.

### Make a human decision before inspecting pulses

| `optical` | Decision |
| --- | --- |
| `pass` | The reference is valid and the intended subject shows comparable fine detail, with no convincing displacement. |
| `fail` | Under matched conditions, detail on the intended plane is clearly worse or focus is clearly displaced. Preserve the frame and explain why. |
| `pending` | Unreviewed, conflicting or inconclusive evidence, including suspected shake, changed lighting or inadequate detail. Resolve the cause and repeat with new IDs. |

Use the same criteria from each side. Record your reasoning separately.
Keep all attempts, including failed ones. A poor setup is not a reason
to relax a tolerance.

## Fill the observation file

Use a private copy of [optical-observations.csv](../optical-observations.csv)
as in [phase 0](TEST-PLAN.md). Keep the exact UTF-8 header, commas and
all 28 columns. Use decimal points. Each row represents one test exposure.
The independently focused reference appears in `reference` only.

| Columns in order | What to enter |
| --- | --- |
| `source,body,build` | `observed,E122,3101` for identified real stock measurements. Keep synthetic exercises separate. The tool cannot authenticate a body or firmware. |
| `lens_id,lens_firmware,session` | Stable lens alias, actual displayed lens version and a new ID after restart, remount or reconnection. Record why the session changed. |
| `preset_mm,distance_mm` | Requested distance and actual measured sensor-to-chart distance in whole mm. Keep a mismatch. Finite presets are 300, 500, 1000, 2000, 3000, 5000. Use `inf,inf` only for the separate infinity comparison. |
| `aperture,focus_mode` | Numeric f-number and actual mode, for example `1.8,MF`. |
| `shot,approach` | Unique ID within the session and starting side `near` or `far`. A ring turning direction alone does not establish a side. |
| `image,reference,optical` | Paths relative to the CSV and the human decision. Keep one fixed reference per comparison and a distinct one per distance. |
| `request_id` through `pulse` | Leave all 13 fields empty for the baseline or a separate log. Keep the trailing commas. |

This **synthetic** row shows the shape under the header. Replace all
example identifiers and use only actual observations in a real file.

```csv
synthetic,E122,3101,L1,test,S01,1000,1000,1.8,MF,S01-1000-N01,near,S01-1000-N01.jpg,S01-1000-ref.jpg,pending,,,,,,,,,,,,,
```

Use single-frame 8-bit RGB or grayscale JPEG, PNG, TIFF or PPM/PGM.
Keep originals and apply identical processing if converting. The analyzer
rejects reused test pixels, test images used as references and identical
reference pixels assigned to different distances. A renamed file is
still the same exposure.

## Read the optical report

1. Choose a rectangle of fine detail on the flat chart, away from the
   ruler, writing and blank areas. Use a central star sector with distinct
   spokes or an edge including both black and white. Check it in every
   reference and frame. For the distant subject select its own detail.
2. Run from the repository root with Python and Pillow. Replace the sample
   `--roi` numbers with left, top, width and height in **stored pixels**
   from the upper left before EXIF rotation. Both dimensions must be at
   least two pixels. One rectangle applies to the whole file. For a
   different rectangle use another manifest and report name.

```sh
python3 -B research/penf_snap_focus/analyze_focus_measurements.py photos/series.csv \
  --roi 400 300 240 180 --repeats 3 > photos/report.json
```

3. If the command reports an error, fix the indicated row, file or region
   and rerun. Ignore any incomplete output. Keep the CSV, images, chosen
   rectangle and report with their SHA-256 records.
4. In `groups`, check identity, distance, aperture, mode and reference
   hash. In `directions`, expect three or more independent shots each
   from `near` and `far`. Check individual images and `mean_luma`.
   `relative_detail` is the frame's brightness gradient score divided
   by the reference score. A value of 1 means equal scores. Noise,
   exposure and sharpening can raise it even on a poor photo.
5. Compare `median_relative_detail` by direction. A consistent difference
   merits a fresh series with alignment, light and approach checked.
   No ratio is an automatic pass. An interpretable baseline has matching
   conditions and three reviewed shots per side. Call it optically
   repeatable only if all pass. Otherwise retain failures or gaps.
6. Read `blockers`. Without a trace or limit, `optical_only` and
   `no_deviation_limit` are expected, with `candidate` set to `null`.
   `preset_mm: null` denotes infinity. **End phase 0 here.**

## Independent events

Only for [later approved work](TEST-PLAN.md). A photograph, MF indicator,
sound or shell reply cannot supply a transport log. If an independent
observer exists, copy the [event template](../focus-events.csv) and record
one row per event, including attempts without a photograph. Use the same
six identity fields as the observations, a strictly increasing nonnegative
decimal `sequence` across lens and shutter in each session, and the exact
[event names and fields](../OPTICAL-ANALYSIS.md#chronological-event-log).
Leave unused cells empty.

This separate **synthetic** example matches the example shot above. The
numbers illustrate the file format only. No lens was measured.

```csv
synthetic,E122,3101,L1,test,S01,1,submit,R1,,1000,,,,,,,
synthetic,E122,3101,L1,test,S01,2,a3,R1,,,0,,,,,,
synthetic,E122,3101,L1,test,S01,3,stop,R1,,,,,,,,,
synthetic,E122,3101,L1,test,S01,4,activate,R1,Q1,,,,,,,,
synthetic,E122,3101,L1,test,S01,5,copy,R1,Q1,,,4,637,,,,
synthetic,E122,3101,L1,test,S01,6,callback,R1,Q1,,0,,,,,,
synthetic,E122,3101,L1,test,S01,7,shot,R1,Q1,,,,,S01-1000-N01,,,
```

1. Require `submit → a3 → stop → activate → copy → callback → shot`
   in strict order for the same current attempt. The A3 and D1/AD
   terminal statuses must both be zero. Independently establish stop
   after A3 success, a fresh D1/AD activation after stop and four actual
   writes at the live destination. The pulse is an unsigned 16-bit
   count. Reported length, a matching value or a shared descriptor
   alone cannot qualify it.
2. Give every retry a new request ID and each activation a new query ID.
   Preserve cancellations, interruptions, replacement queries, conflicting
   samples and late replies under their actual IDs. A later callback cannot
   repair missing evidence at exposure. Only the earliest matching shot
   can count for an attempt. Require a new attempt per repetition.
3. With a verified monotonic clock and application deadline, use the
   [timed template](../focus-timed-events.csv) instead. Record units and
   origin, `tick` on every row and `deadline_tick` on initial submission.
   Link each retry with `retry_of` to the previous attempt in that transfer.
   Include retries after AFL, cancellation or loss of the selection.
   Keep the original exclusive deadline. An exposure on the deadline is late.
   Review [post-cutoff retries](../OPTICAL-ANALYSIS.md#timed-event-log)
   separately and exclude their shots from calibration.
   Sequence numbers and timer scans cannot establish elapsed time.
   Leave timing unverified if the clock or deadline is missing.
4. For a fresh chronological log, copy the template **before** filling
   it. Run the analyzer on the corresponding observed series **after**
   filling both files. Use a new output filename to preserve the baseline.

```sh
cp -n research/penf_snap_focus/focus-events.csv photos/events.csv
```

```sh
python3 -B research/penf_snap_focus/analyze_focus_measurements.py photos/series.csv \
  --events photos/events.csv --roi 400 300 240 180 --repeats 3 > photos/traced.json
```

## Review a preset

1. For each lens and preset, including infinity, require matching distance,
   valid reference, all optical passes, three independent repetitions
   per side and complete current traces. A missing, disputed or late
   sample blocks acceptance. Inspect each `trace_issue` and all blockers.
2. Supply `--max-pulse-deviation` only with a justified within-group
   limit in pulses. The [calibration model](../snap_focus_calibration.py) rounds
   the pooled median and checks the largest absolute deviation.
   A candidate is a measurement for review. There is no default limit.
3. Use the [two-session command](../OPTICAL-ANALYSIS.md#compare-two-sessions)
   with `--events`, `--compare-sessions` and one independently justified
   `--pulse-tolerance` per preset. Use one manifest with compatible regions,
   the same lens, firmware, aperture and mode, and exactly one qualified
   group per preset per session. Replace synthetic example limits.
   Keep the first nominal fixed when checking power cycle and remount
   separately. Examine shifts, worst error and every outside shot.
   Require `within_tolerance: true` for each repeat comparison.
4. Add [`--audit-presets`](../OPTICAL-ANALYSIS.md#check-pulse-separation-and-missing-exposures).
   Check all 21 pairs of inclusive windows, missing windows, excluded
   shots, baseline outliers and `exposure_coverage` in both directions.
   Account for every missing ID, interrupted attempt and preset mismatch.
   Separate analyses with different rectangles cannot demonstrate a
   complete joint audit.
   Record `all_windows_disjoint` and `other_matches_mm` for information.
   Judge each pulse against the selected preset's own window. In the
   17 mm example, 5 m at 410 ± 6 and infinity at 414 ± 5 can both qualify.
   Pulses 409–416 fit either selection. A reading of 417 fits infinity
   alone and fails the 5 m check even if the image passes optical review.
5. A failure inside the selected window questions its safety. A pass
   outside calls for a check of alignment, repeatability, timing and
   drift. Keep the preset unavailable until the discrepancy is resolved.
   Do not silently widen, narrow or recenter a window to fit the repeat
   data. Propose a change only with new optical evidence independent
   of the calibration spread.
   Preserve the old limits, document why, freeze the revised limits and
   retest on new sessions. Missing tolerances or null verdicts stay open.

A clean audit still needs independent physical evidence of stop, fresh
sampling, timing and retention through exposure. No report enables a
preset, changes the camera or authorizes another phase.
