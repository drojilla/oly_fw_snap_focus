# PEN-F focus tests for the owner

**Review phase 2 first, before phases 0 and 1.** The owner chose this
order on 2026-12-23 for the stock Olympus PEN-F E122 3.1 build 3101.
Phase numbers identify the type of test. No physical test has run,
no preset qualifies and no action is authorized by this plan.

| Owner review | Scope and stopping point |
| --- | --- |
| [Phase 2 · Open and close](PHASE2-SHELL-OPEN-CLOSE.md) | Lumix 14 mm II first. No commands. Stop after shutdown and two checks without the test card. |
| [Phase 0 · Manual reference](#phase-0--make-a-manual-reference-series) and [phase 1 · Stock controls](#phase-1--stock-controls-without-a-connection) | Separate ordinary photography and controls on the original 17 mm, disconnected. Stop for review between phases. |
| [Phase 3 · Queries at rest](PHASE3-AT-REST-QUERIES.md) | New session after verified closure. Start with the Lumix. Approve each query separately. |
| [Phase 4 · First moves](PHASE4-LUMIX-FIRST-MOVES.md) | Blocked Lumix proposal. Safe travel, independent observation, abort and recovery remain open. |
| [Private session log](SESSION-LOG-TEMPLATE.md) | Use for phases 2–4. Keep every attempt and stop. |

Apply the [approval rules](#approval-for-later-phases) to every diagnostic
action. No permission or result transfers between lenses. The Lumix
trial order is independent of [acceptance for the BIN](../../../ROADMAP.md#additional-lenses-after-the-17-mm-passes-on-camera).
[Third-party reports](../EXTERNAL-EVIDENCE.md) cannot clear any gate.

## Phase 0 — Make a manual reference series

Phase 0 uses only ordinary stock photography with the first-generation
M.Zuiko Digital 17 mm f/1.8 and its sliding ring. Leave the cable, network
and debug card out of this phase. Stop after the photos and [review](READING-RESULTS.md).

### Before touching the camera

1. Gather a tripod, tape measure, metric ruler, steady diffuse lighting,
   rigid backing, supports, an ordinary photo card with free space and
   the printed sheets. Use the self-timer to avoid camera shake. A remote
   would need separate connection approval, so leave it out here.
2. On the computer, work from the repository root with Python 3.12.
   The [generator](focus_chart.py) reads [PRESETS_MM](../snap_focus_calibration.py)
   and the [display labels](../snap_focus_ui.py) for the [specified distances](../../../SPEC.md).
   It uses only the standard library. Run the following commands.

```sh
python3 -B -S research/penf_snap_focus/physical/test_focus_chart.py -v
python3 -B -S research/penf_snap_focus/physical/focus_chart.py
for lens in 25 14; do
  python3 -B -S research/penf_snap_focus/physical/focus_chart.py --lens "$lens"
done
shasum -a 256 generated/penf-focus/*.svg
shasum -a 256 generated/penf-focus/25mm/*.svg generated/penf-focus/14mm/*.svg
mkdir -p photos
cp -n research/penf_snap_focus/optical-observations.csv photos/series.csv
```

3. Keep the hashes in your notes. The eight files in `generated/penf-focus/`
   are `focus-300.svg`, `focus-500.svg`, `focus-1000.svg`, `focus-2000.svg`,
   `focus-3000.svg`, `focus-5000.svg`, `focus-inf.svg` and `focus-ruler.svg`.
   Append `--page 1000` to the generator for just the first target.
   The default `--lens 17` preserves these paths. The other sets go in
   `25mm/` and `14mm/` below that directory. Use the printed
   paths from the current run to avoid mixing in older sheets.
   These new SVGs are separate from the local planning PDF in [SF-012](../SF-012.md).
4. For at least the 0.3 and 0.5 m targets use **matte inkjet photo
   paper of 150 g/m² or heavier**. Avoid glossy stock and its reflections.
   Set the driver to matte photo paper and highest quality. Print A4
   portrait, one page per sheet, **actual size / 100%**. Disable fit,
   shrink, borderless enlargement and headers/footers. Check 0 to 100
   horizontally and the two vertical end ticks beside the star on
   every target. On the ruler use −50 to +50 vertically before cutting.
   Require **100 mm on both axes**. Reprint clipped, scaled or streaked
   sheets. Let the ink dry and mount each print flat on a rigid board.
5. Keep the empty templates unchanged. If `photos/series.csv` already
   contains data, preserve it and use new filenames for a new experiment.
   Keep the notes, images, CSVs and reports private in ignored `photos/`.

### Lens limits for printing

The offline charts show **minimum pending** for the M.Zuiko Digital
17 mm f/1.8, the Panasonic Lumix G 14 mm f/2.5 II (H-H014A) and the
M.Zuiko Digital 25 mm f/1.8.
No exact-variant manufacturer specification was available locally.
The [17 mm descriptor](../PERSISTENCE-AND-PRESETS.md#what-the-17-mm-reports)
has no verified value or unit. The [45 mm example](../calibration_loading/test_evidence.py)
is synthetic. The [later lens plan](../PHASE0-PLAN.md#l--other-lenses)
requires independent identification. Print all seven sheets and the
ruler while a minimum is pending. A printed distance grants no travel
or calibration clearance. For a documented minimum, retain finite
distances at or above it, infinity and the ruler. A single-page request
cannot override that cutoff. Only the original 17 mm is in phase 0.

### Print detail at 17 mm

Use the Olympus *PEN-F Instruction Manual*, **Specifications**, image
pickup device (17.3 × 13.0 mm) and full-size 4:3 image (5184 × 3888).
The [3101 processing fixture](../../../docs/color/pen-f/CREATIVE_PROCESSING_JOBS.md)
also records this raster. The sensor dimensions are nominal planning
inputs from the manual, unverified against a local copy. Assume square
pixels and full width. Pitch `p = 17.3 / 5184 ≈ 0.00334 mm`.
With the thin-lens approximation, one pixel spans about
`p × (s − f) / f` on a flat subject at distance `s`, with `f = 17 mm`.
Use sensor-plane distance as a proxy for principal-plane distance only
for sizing. Close focus and internal lens movement can change scale.

| Distance | Approximate subject mm per pixel |
| --- | ---: |
| 0.3 m | 0.056 |
| 0.5 m | 0.095 |
| 1 m | 0.193 |
| 2 m | 0.389 |
| 3 m | 0.586 |
| 5 m | 0.978 |
| Infinity | No finite scale |

For comparison a 300 dpi print grid has 0.085 mm spacing. At 1 m
one image pixel spans about 2.3 such steps, versus only 0.65 at 0.3 m.
Good plain paper generally suffices from about 1 m at 17 mm if edges
stay clean. Match the driver to the stock. Ink spread, texture and
contrast matter more than the nominal dot count. Inspect a magnified
reference and switch to matte photo paper if edges bleed.

### At the tripod

1. Record the displayed body and lens versions, known build history, date,
   a lens alias, session ID and current settings. Check the [input identities](#evidence-boundary).
   A displayed 3.1 alone cannot identify 3101. If uncertain, keep
   unverified notes separate and stop before attributing rows to 3101.
2. Fix the 1 m sheet flat, facing the camera, with the centre cross at
   lens height. Keep the sensor plane parallel to the sheet. Measure
   **1000 mm along the lens axis from the sensor plane** to the cross.
   Do not measure from the front glass. If the sensor plane cannot be
   located reliably, mark the distance unknown and resolve it first.
3. For an extra depth check, cut the strip on the dashed lines. Support
   it straight beside the sheet. Place zero at the same height **and depth**
   as the cross. Tilt only the strip 45° to the sheet, top (+) away,
   bottom (−) towards you. The side view shows the angle. Keep the
   ruler out of the star. Leave the setup fixed throughout each series.
4. Use stock manual focus (MF), f/1.8 and consistent exposure, sensitivity,
   lighting, file processing and framing. Record the sliding ring position
   and any visible MF distance indication. Use that indication as a guide.
   Its availability, accuracy and the exact menu steps are unverified here.
   If MF or magnification is unclear, stop and check the owner instructions.
   Avoid changing the clutch position between frames.
5. Magnify the central detail in live view. Turn the ring gently through
   best detail and back to find the sharpest setting. Take an independent
   reference with the self-timer. Inspect it at full resolution. A blurred,
   clipped or featureless reference requires a new setup before testing.
6. Start with focus visibly **closer** than the target. Approach best
   detail in one direction, stop and take one test photo. Start again
   from **farther** than the target and approach from that side. To check
   your starting side, focus on a temporary marker closer or farther away
   beside the chart, then remove it without moving the setup. If you
   overshoot, record it and start that approach again. Alternate until
   you have three independent `near` and three `far` shots. Never force
   the ring. Six consecutive shots without refocusing give only one approach.
7. Use the [review guide](READING-RESULTS.md) before moving anything.
   If the reference and six frames are comparable, repeat at **2 m**,
   then [3 and 5 m with staggered targets](#depth-targets-at-3-and-5-m).
   The minimum focus distance reported through the
   17 mm f/1.8 is unverified. Keep 0.5 and 0.3 m pending until safe
   travel and a near-side approach are established for each. See the
   [close-distance study](../PERSISTENCE-AND-PRESETS.md#optical-work-required).
   Remeasure and make a new reference at each distance. If the target
   is too small to resolve, keep the result pending. Record failures as well as successes.
8. For **infinity**, use a stable, very distant detailed subject and
   a separate magnified reference. Log the subject, estimated distance
   and visibility. The infinity sheet identifies the series. A nearby
   print cannot simulate infinity. Check whether focus can genuinely
   start on either side of peak detail without forcing anything. If a
   far-side start is impossible or uncertain, record the missing side.
   Keep infinity unqualified. Never relabel a near approach or use 5 m.
9. End with the normal controls, let card activity finish, power down
   normally and restore any settings you changed when safe. Transfer
   photographs via the removed card and a card reader. Keep originals.
   On unexpected motion, errors or a frozen display, stop, note what
   happened and seek support if normal controls do not recover.

### Depth targets at 3 and 5 m

Keep the main sheet centred at the measured distance. Place additional
high-contrast targets parallel to the sensor at the depths below. Measure
axial distances from the sensor plane, keeping targets close to the axis
and staggered sideways just enough to see each edge. Record the layout,
alignment and distance uncertainty. Use larger patterns farther away
so the compared features subtend similar angles. If space is tight,
use fixed, measured textured objects. Keep the scene unchanged for the
reference and all six approaches. Focus only on the main target.

| Centre | Suggested planes in m, near to far | Depth of field at 15 µm | At one pixel of blur |
| --- | --- | --- | --- |
| 3 m | 2, 2.5, **3**, 3.5, 4, 5 | 2.35–4.16 m | 2.82–3.20 m |
| 5 m | 3, 4, **5**, 6, 8, 10 | 3.41–9.36 m | 4.53–5.58 m |

For a 17 mm thin lens at `N = 1.8` use a conventional planning circle
of confusion `c = 0.015 mm`. In mm the near and far limits are
`s f² / (f² ± N c (s − f))`, plus for near. Substitute the pixel pitch
above for a stricter illustrative limit. Even then the entire 45° strip
(`±120 / √2 ≈ ±85 mm`) lies inside the band. It cannot locate the peak
here. The outer targets help reveal gross shifts. Around the centre
the proposed sampling is only 0.5 m or 1 m, and several planes may tie.
Neither blur criterion guarantees that resolution. [Record intervals](READING-RESULTS.md#compare-staggered-targets)
and keep an unbracketed result pending.

### Log and review

Use a name such as `S01-1000-N01.jpg` (session, millimetres, starting
side, number), `S01-1000-F01.jpg` and `S01-1000-ref.jpg`. Record the
camera's filename, sheet, date, shot ID, approach and setup changes in
notes. Keep writing outside the area compared. Assign a new session
after restart, loss or reconnection. Make one [observation](../optical-observations.csv)
per test exposure with the reference path and 13 empty trace fields.
**No event log in phase 0.** The [event template](../focus-events.csv)
requires an independent trace.

Use [the existing analyzer](../OPTICAL-ANALYSIS.md) with Pillow. Replace
the four example numbers with the same detailed rectangle in all files
of this comparison. Use separate manifests for incompatible framing.

```sh
python3 -B research/penf_snap_focus/analyze_focus_measurements.py photos/series.csv \
  --roi 400 300 240 180 --repeats 3 > photos/report.json
```

Expect `optical_only`, `no_deviation_limit` and `candidate: null`.
Even six sharp photos establish only manual repeatability under these
conditions. **Stop here.** No result authorizes a connection or lens command.

## Approval for later phases

For every action, obtain **new, explicit owner approval** for the exact
procedure, equipment, risks, stop conditions and recovery plan. Missing
methods keep the affected test blocked even with consent. A failure,
unexpected access, loss of identity or ambiguous result ends the run.
Preserve the observations, withdraw any confirmation and never retry
blindly. The connection and diagnostic descriptions below are research
evidence for review, not instructions to execute now.
The [optional stock observations](#optional-stock-observations) need
separate approval as well. They do not extend phase 0.

### Phase 1 — Stock controls without a connection

1. With approval, start from the interpretable 1 m setup. Note active
   assignments, focus and lock modes, lens reset choice and bank. Make
   a matched control with no action, then vary one control per trial
   using the table below. Observe both displays and take matched photos
   before and after without refocusing. Record the triggering action too.
2. Record changes to mode, framing, sharpness, exposure and indications.
   Keep stock observations separate from later Snap trials. A photograph
   cannot reveal whether an internal event was lost.
3. Settings may change or focus may move. Stop on any surprise, restore
   the recorded settings through normal controls and recheck ordinary
   operation. Avoid overwriting saved banks. Leave unsupported cases open.

### Phase 2 — Establish a stock connection only

1. Use the [opening and closure checklist](PHASE2-SHELL-OPEN-CLOSE.md)
   for the first owner review. [Ordinary Wi-Fi](../../../docs/protocols/pen-f/WIFI.md)
   in Private or One-Time mode establishes no diagnostic endpoint or
   focus API. Do not infer the shell address from the recipe service.
2. The separate [debug route](../../../docs/protocols/pen-f/WIFI_DEBUG.md)
   studied in [SF-012](../SF-012.md) uses the SD-root file
   `PARAMDT/CP000001.CSV` with the single line `Wifi shell,0xF971,1,1`.
   Offline analysis links startup import, a RAM override, Wi-Fi request
   and a TCP port 23 listener to the Olympus command shell. Only another
   model has the cited physical report. Actual PEN-F startup, network
   security, address, client, prompt and clean exit remain unknown.
3. Only a separately reviewed, isolated connection test could establish
   that route. Require observed camera identity, session opening and
   verified teardown, with no commands in this phase. A possibly open
   network and powerful shell risk unauthorized access or data changes.
   Stop and isolate on any anomaly. The proposed fallback is normal
   shutdown when safe, removal of the test card while off and a check of
   ordinary startup without it. Clearing F971 does not stop a running
   listener. Neither cleanup nor recovery is proven. If unsure, stop
   and seek service.

[USB update](../../../docs/protocols/pen-f/USB_UPDATE.md), [settings backup](../../../docs/protocols/pen-f/SETTINGS_BACKUP.md)
and [other debug files](../../../docs/protocols/pen-f/DEBUG_FILES.md)
supply no qualified focus connection. No dumps, macro replay, storage
writes, updater experiments or guessed clients belong in this plan.

### Phase 3 — Characterize the stock queries separately

See the [Lumix 14 mm II query results and stop conditions](../LUMIX-STOCK-PATHS.md#risk-table).

1. Require a verified phase 2 exit, a new approved session and a
   reviewed way to observe motion. See the [Lumix comparison](PHASE3-AT-REST-QUERIES.md).
   [SF-006](../SF-006.md#lens-focus-diagnostic-arguments) identifies
   `lens focus b 0` (B0/B1 AD) and `lens focus 1003 0` (D1/AD pulse
   parser). Neither has been established as motion-free.
   The [optional Panasonic pulse trial](#phase-3--stationary-observations)
   requires separate, explicit owner approval for each query on the
   Panasonic Lumix G 14 mm f/2.5 II (H-H014A). Approval for the 17 mm
   or for an A3 trial does not cover it.
2. In individually approved stationary trials, compare framing and
   motion before, during and after each query, and against no query.
   Keep each output separate. Stop on movement, uncertain delivery or
   error. Use phase 2 teardown. Recheck the manual reference made with
   the lens used in this session before considering further work.
   Phase 0 covers the 17 mm only.
3. A repeatable, motion-free observation only supports the tested case.
   Shell output alone cannot establish fresh lens sampling, request
   identity, actual reply writes or stop timing. No qualified live
   observer for these events has been demonstrated.

### Phase 4 — A3 motion, settling and optical qualification

See the [Lumix 14 mm II A3 encoding](../LUMIX-STOCK-PATHS.md#distance-and-transport)
and [limits of the shell output](../LUMIX-STOCK-PATHS.md#reading-the-shell-fields).

1. Obtain **separate motion approval** for each proposed range and lens.
   Require a reviewed safe range, an independent observer, an abort plan
   and an established recovery procedure first. These remain open.
   In [the parser](../SF-006.md#lens-focus-diagnostic-arguments), selector
   `0003` takes bare hexadecimal millimetres. `000007D0` means 2000 mm,
   `2000` means 8192 mm and `0x` prefixes can yield zero. Finite A3 units
   are 5 mm. `FFFFFFFF` maps to the infinity sentinel `ffff`. Encoding
   proves no usable travel limit. The [first Lumix requests](PHASE4-LUMIX-FIRST-MOVES.md)
   are for review only. Do not send examples as commands.
2. Use the timing and preset tests below. Correlate each approach,
   including retries, with actual motion, the image and the
   [chronological or timed log](READING-RESULTS.md#independent-events).
   A stale reply may look successful. Unexpected travel, repeated motion,
   missing evidence or a timeout ends the trial. Follow the approved
   abort and phase 2 exit plans. There is no verified emergency stop.
3. Review each preset against an independent repeat session and the
   fixed initial baseline. Keep blocked or ambiguous cases unavailable.
   This work does not write calibration.

### Phase 5 — Future integration only

1. Any modified build, installation or test requires its own prior
   approval and exact change review. No such procedure or image is
   supplied. Review [code placement](../../../docs/safety/CODE_SPACE.md),
   [validation](../../../docs/safety/VALIDATION.md) and
   [recovery](../../../docs/boot/pen-f/RECOVERY.md). Runtime corruption can
   damage settings or prevent startup. Specific HSL restores succeeded.
   Physical SD recovery entry, independent USB rescue and automatic
   rollback are unproven. Without a viable reviewed fallback, do not start.
2. If a future build is authorized, compare the stock controls below
   with Snap off, pending, confirmed and interrupted. Stop at any
   regression. Follow only the pre-approved recovery plan for that
   exact build and failure state. Otherwise seek service.
3. Record model, base version/build, exact tested SHA-256, installation
   and boot outcomes, behavior, failures and limits in a [firsthand
   report](../../../CONTRIBUTING.md#hardware-testing-for-firmware-patches).
   A boot alone cannot close a feature test.

## Optional stock observations

These are proposals for **stock 3101 only, with no flashing or calibration
writes**. Obtain [separate approval](#approval-for-later-phases) for each
observation, lens, range and method. Review the Panasonic Lumix G 14 mm
f/2.5 II (H-H014A) first for the diagnostic trials above. Assess it
for the second BIN slot only after the first-generation 17 mm f/1.8
passes its own physical checks. Then
assess the M.Zuiko Digital 25 mm f/1.8 for SD (**SNAP TEST**). Each
needs its own camera calibration. The [owner's plan](../../../ROADMAP.md#additional-lenses-after-the-17-mm-passes-on-camera)
allows the 25 mm to replace the Lumix if testing reveals problems.
Use powered-off lens changes and a new session for every mount. Record
the lens identity and firmware, settings, controls, failed attempts and
measurement uncertainty. A missing observer leaves the decision open.

### Phase 1 · Ordinary controls and photographs

| Observation | What to record | What it decides |
| --- | --- | --- |
| [ISO/WB direct overlay](../MENU-STUDY.md#6-overlay-option) | In mode A, record aperture, ISO and WB before and after each trial. Open both ISO/WB and WB/ISO. Turn the front dial one step while open and compare with the rear dial and with the overlay closed. On separate trials, half-press during the overlay and press MENU after a change. Check closure, shutter response and the values after reopening. | Which setting the front dial controls, whether a half-press closes the overlay and whether MENU undoes a turn. These determine which strip behaviours can follow stock. |
| [Touch release in MF](../TOUCH-STUDY.md#physical-evidence-still-needed) | Focus manually on the chart. Compare a physical release with taps on nearer and farther detail and a blank area in each stock touch mode. Record AF indication, visible movement before exposure, shot count and sharpest plane. Include an S-AF control. | Whether a tap can shoot or visibly refocus in MF. A quiet display leaves hidden movement open for phase 4. Touch shutter stays disabled during Snap in version one. |
| One continuous shutter press | Repeat a quick press straight through both stages and compare with a deliberate pause at half-press. With an approved external recording, time each discernible stage and exposure on the same clock. Keep the shortest half-to-full gap and the spread. Mark unresolved edges unknown. | How much time a future Full Press Snap might have. Visible travel alone cannot establish the interval between delivered events. |
| 17 mm focus shift | At a fixed measured distance, focus at f/1.8 and leave the ring untouched. Repeat at smaller apertures and back at f/1.8, matching exposure. Compare the [45° ruler peak](READING-RESULTS.md#read-the-45-strip) against a separately refocused reference at each aperture. Record peak displacement and the width of the sharp band. | Whether focus shifts beyond repeatability as the lens stops down and whether qualification needs separate aperture ranges. A wider sharp band alone cannot establish a shift. |
| Nearest sharp plane for each lens | Within already reviewed manual travel, record sensor-to-target distances and independent magnified references near the closest repeatable sharp plane. Keep a bound if the limit cannot be resolved. Never force an end stop. | Which close presets can be considered for later review. A manual observation cannot authorize A3 travel. |

### Phase 2 · Connection only

Record the body, mounted lens and session from ordinary indications before
connection, then note opening, teardown and normal return. **No commands
or lens motion tests.** This decides whether an identified session can be
isolated and closed before a separate phase 3 review.

### Phase 3 · Stationary observations

1. **Lens minimum.** For the 17, 14 and 25 mm separately, require a
   reviewed, motion-free way to observe the [lens characteristics](../PERSISTENCE-AND-PRESETS.md#what-the-17-mm-reports).
   Record row count, applicable row index and raw hexadecimal `dst_min`.
   Check its units independently against the phase 1 measurements and
   repeat after remount. A3's 5 mm scale and the changing `obj_dst`
   reading cannot establish those units. This decides whether a row can
   inform a lens-specific lower bound. Keep ambiguous rows unqualified.
2. **Position feedback.** Compare each approved query with a stationary
   control for that lens. Record any movement, fresh sample evidence and
   timing uncertainty. This decides whether the observer can be considered
   for timing in phase 4. A reply alone cannot qualify it.
3. **Optional Panasonic Lumix G 14 mm f/2.5 II (H-H014A) pulse trial.** Follow the
   [at-rest checklist](PHASE3-AT-REST-QUERIES.md) and obtain separate
   owner approval under [phase 3](#phase-3--characterize-the-stock-queries-separately).
   Compare D1/AD with a no-query control on the identified Lumix and
   later with a separately approved 17 mm session. [SF-007](../SF-007.md#pulse-counts-in-a-reused-buffer)
   shows that the emulated PEN-F parser can report an old pulse count.
   Whether the Lumix supports this path, returns a fresh sample or
   moves during the query is unknown. Stop on movement or uncertainty.
   Keep all seven presets unavailable pending separate A3 and optical checks.

### Phase 4 · Separately approved motion and timing

Require the [phase 4 safeguards](#phase-4--a3-motion-settling-and-optical-qualification)
for every trial. No motion procedure is qualified today. Use a common
clock with uncertainty bounds and keep independent evidence of movement,
stop, fresh feedback and exposure. Stop on any unexpected access or drive.

| Observation | What to record | What it decides |
| --- | --- | --- |
| Touch and shutter events | For the phase 1 cases, align touch, AF requests, all lens motion and exposure. Separately time delivery of half and full press on a one-go press. Preserve missing stages and any movement away and back. | Whether any touch route merits a version-two study and whether the physical shutter gives a measurable, repeatable time budget. |
| A3 time per jump | For each approved start and destination in both directions, log submission, ACK, retries, first and last motion, stable detail and fresh confirmation. Report move time and total time to confirmation separately. Include **0.3 m to infinity** as the candidate worst case only if both endpoints and the entire path are cleared. | Which jump actually takes longest and whether even the slowest confirmed jump, including uncertainty, fits the shortest half-to-full gap. Otherwise leave Full Press Snap unqualified. |
| A3 and step moves by lens | Compare the 14 and 25 mm individually against the 17 mm baseline. For each lens record A3 acceptance, actual displacement, settling and optical result. In separate trials with an independently reviewed step method, measure direction, magnitude and repeatability of small steps both ways. | Whether each lens accepts absolute requests and whether it can make reproducible relative moves. Neither implies the other. No step method means the step test stays blocked. |
| Lumix 14 mm alongside the 17 mm | On the same body in separate sessions, compare the [SF-006 diagnostic](../SF-006.md#lens-focus-diagnostic-arguments) `lens focus 0003 <mm>` at the same independently cleared finite target from matched starting distances. The placeholder means millimetres in bare hexadecimal. Compare submission, error or ACK, fresh position, actual motion and sharp plane. | Whether the Lumix can proceed to its own calibration study. A matching echo or status alone leaves compatibility unknown and all seven presets grey. |
| Availability by lens and preset | For each lens, list 0.3, 0.5, 1, 2, 3, 5 m and infinity separately. Compare the verified minimum and safe travel with each target before considering motion. Check the matching calibration row and [optical evidence](READING-RESULTS.md#review-a-preset) across directions and sessions. | Which presets could be offered. Grey out any below minimum, missing a valid row or lacking evidence. Selection must give **Unavailable** without movement or Ready. Never substitute another lens's row. |

## What would close each open question

Phase 1 gives visible controls. Phases 3–4 need independently correlated
observations. Phase 5 checks any actual integration. For every row, repeat
the control and the changed case. Missing evidence leaves the row open.
A stale Ready, lost stock action or unexplained movement fails the trial.
For each claim of focus retention, compare detail and fresh position
samples before, during and after the action against the no-action control.
Correlate stock focus requests with actual exposure time. If the lens
moves and returns, matching endpoints alone would miss the interruption.

| Open item | Test and required evidence |
| --- | --- |
| [F01 orphan release](../fn_release/README.md) · 1, 5 | For Fn1 and Fn2, compare no action and a working assigned press/release, then a held press across sleep/wake and separately restart. Release once without a new press. Compare assigned and unassigned cases. Verify the photo consumer saw release alone after a consumed press, with no spurious action, stuck key, timer or deferred work. Check the next normal press. If the transition or internal order cannot be observed, keep [F01](../ROUND-7.md#orphan-releases) open. |
| [17 mm clutch](../clutch_source/README.md) · 1, 4, 5 | Compare both sliding positions, quick out-and-back and ring rotation alone. Correlate physical movement with fresh lens replies, MF level, UI and loss events. Establish polarity and continuity. Forced MF or a late snapshot can mislead. Takeover or uncertainty must clear Ready immediately, including between polls. |
| [Half and full press](../../penf_snap_integration/coexistence_stock/README.md) · 1, 4, 5 | Compare untouched, half-press/hold/release and full exposure. Align focus traffic, fresh pulses, shutter time and image detail. Require stock capture and no intervening drive to claim retention. Withdraw Ready before any unverified takeover. |
| [AEL/AFL and assignments](../../penf_snap_integration/coexistence_stock/README.md) · 1, 5 | Compare exposure lock and focus lock profiles including MF, assigned Fn, arrows and dials where available. Check action, release and movement. Preserve stock mappings. Block conflicts and revoke before AFL or unknown effects. |
| [AFL during setup](../../penf_snap_integration/CONTROLLER.md#lock-inputs-in-the-proposed-setup-menu) · 1, 5 | Compare an assigned AFL press with a stock menu open and closed. In phase 5 repeat in Snap setup, first with Snap off and then with a live selection. Hold AFL across OK, release and check for deferred work. Correlate handler delivery, focus requests and lens motion. Until dispatch and cleanup are established, a possible focus press must discard the draft and block activation. Check that the two setup dials leave stock exposure unchanged. |
| [Movie button](../../penf_snap_integration/CONTROLLER.md#movie-button-assignments) and playback · 1, 5 | Compare recording with the available AEL/AFL shortcut profiles. Verify which function receives the press and release. Record entry, recording, stop, playback and return separately. Check for refocus or parking. Require stock operation, no active Snap in either mode and fresh acquisition on return. |
| [Movie release after video entry](../../penf_snap_integration/CONTROLLER.md#movie-button-assignments) · 5 | With default REC, does the photo application receive `0x0201120a` after recording starts? Trace the first down, video entry, any release and the next down to stop recording. Repeat with the shutter held halfway. Record recipients and order, including the shutter release. The model preserves the half-press with or without the Movie release. The display alone cannot establish delivery. |
| [Movie assigned to AEL](../../penf_snap_integration/afl_assignments/README.md#per-assignment-result) · 1, 5 | In each of P/A/S/M with MF, does Movie operate exposure lock in still photos or enter movie mode? Compare hold and toggle against the ordinary Movie function. Record the AEL indicator on press, release and the next toggle on another button. Does a photo-mode notice follow, and when? Correlate the receiving application's notices with the visible changes in phase 5. Leave delivery open if only the display is observed. |
| [Play and sleep phases](../../penf_snap_integration/CONTROLLER.md#remount-and-mode-indications) · 5 | Do 3101 Play and sleep notices carry a button phase at application delivery? Correlate each source event with the received code, phase, sequence and any matching release. Each phased Play press triggers C4 in the model. The raw adapter also rejects a phased sleep request. Check for repeated withdrawal and lost held keys. |
| [Lens, MF and mode dial notices](../../penf_snap_integration/CONTROLLER.md#shared-input-clock) · 5 | Can stock send any of these codes as button edges? Compare the delivered events after a powered-off remount, an MF switch change and a dial turn. Distinguish an atomic notice from a down with an identified up, repeat or long press. The model ignores phase tags on these codes. Leave the classification open if the receiving path is unobserved. |
| C1–C4, Myset and [storage](../STORAGE.md) · 1, 5 | Recall each available bank, including MF to MF. Invalidate at the first mode change. Verify destination focus and lock settings prevail. Compare AF, COLOR/HSL settings and captures before and after. Keep preferences volatile until ownership and persistence are proven. |
| Sleep and wake · 1, 5 | Compare display blanking with actual sleep under both lens reset choices. Record any parking and position after wake. Require cleared keys and session, Snap off and fresh lens identification and clearance. |
| [LCD and EVF](../RENDERING.md#open-physical-checks) · 1, 5 | Compare rear screen and finder through INFO layouts, MF assist, magnification and eye switching during a transient. Check overlays, INF, clipping, refresh and hiding. Require correct pending, Ready, off and distinct errors on each, including timeout without a key. No stale message after a switch or interruption. |
| [Stop and settle](../SF-008.md#query-timing) · 3, 4 | From both sides compare a candidate signal to independently observed motion and stable detail through exposure. Measure ACK, last motion, stable interval, query and exposure on one clock with uncertainty. Reject early idle, AF STOP alone, zero returns and stale samples. Require the strict [event order](READING-RESULTS.md#independent-events) before a justified deadline. New movement needs a later stop and fresh query. |
| [Presets and infinity](../SF-012.md) · 0, 4 | Review each distance, including independent infinity, from both sides. Repeat after a power cycle and separately after a normal powered-off remount. Require optical passes, current traces, fixed tolerances and the [separation audit](READING-RESULTS.md#review-a-preset). |
| Loss, unsupported lens and failure · 4, 5 | Check observed loss, replacement, query failure, timeout, cancellation and late replies only under a reviewed method. Never induce faults or hot-remove a lens. Require no inherited confirmation or automatic restart. Restore ordinary focus and require fresh clearance and a new request. |

## Evidence boundary

Static analysis identifies possible paths. Bounded GNU MN10300 execution
uses modeled inputs. Neither proves lens motion, panel output or a
complete network session. The [stock input](../../../REPRODUCING.md) has
container SHA-256 `77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c`
and decoded main SHA-256 `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4`.
These hashes identify offline files only.
