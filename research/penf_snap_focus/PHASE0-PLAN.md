# Phase 0 observation plan for the stock PEN-F

**Draft for the owner · Olympus PEN-F E122 · Stock 3.1 build 3101 only**

The owner scheduled [phase 2](physical/PHASE2-SHELL-OPEN-CLOSE.md)
before phases 0 and 1. Review the exit checks before starting this
disconnected series. For phase 0, start with **one manual reference
at 1 m and six independent test shots**
on the first-generation M.Zuiko Digital 17 mm f/1.8. Review them before
moving the tripod. [SF-012](SF-012.md) ends phase 0 after the manual
series and photo review. The later rows below describe separate decisions
before any modified firmware. No physical test has run. No lens or
preset has optical acceptance.

## What the owner would approve

Choose **one row at a time**. Record the date, scope, operator, equipment,
lens, range, permitted setting changes, expected motion or exposures and
stop conditions before each trial. Stop for review after each row. A pass
never authorizes the next row.

| Step | Approval for this step | Camera USB or diagnostics |
| --- | --- | --- |
| Prepare charts and review local images | None for offline preparation and analysis | None |
| [M](#m--manual-reference-series) · Phase 0 | Owner agrees to each manual distance series and any repeat session | None |
| [T, B, D](#stock-controls-after-phase-0) · Phase 1 | Separate owner approval for touch, focus bracketing and the stock direct control, including any menu changes | None |
| [V1–V4](#one-second-reading-test) · Desktop only | Owner opts into each reading test separately | None |
| [L](#l--other-lenses) · Later stock comparisons | Separate approval per lens and series, after 17 mm acceptance | None for ordinary photos |
| [A3 compatibility](#what-would-establish-a3-compatibility) · Phases 2–4 | Blocked. New explicit approval at each access, query and motion decision | No access authorized |

For phases 0 and 1, read-only observation means the owner uses ordinary controls and
reviews visible results. Photos write to an ordinary photo card. Stock
settings can persist. If the owner wants no setting changes, skip any
case that requires one. No camera cable, remote, Wi-Fi, debug card,
service commands, dumps, calibration writes, firmware output or installation.
Keep boot, update, COLOR/HSL and saved banks untouched.
[Recovery is limited](../../docs/boot/pen-f/RECOVERY.md). No independent
USB rescue or automatic rollback has been established.

### Session record and stop rule

- Confirm the body, displayed versions, stock installation history and
  exact lens variant with the owner. A displayed 3.1 alone cannot identify
  3101. If uncertain, stop and retain unverified notes separately. Use a
  lens alias and a new session ID after restart, remount or loss of identity.
  Change lenses only with power off.
- Record each attempt, including no shot, refusal or interruption.
  Keep notes, originals, references, reports and SHA-256 records private
  under ignored `photos/`. Keep control trials out of the optical CSV.

  ```text
  Session / trial / approval / lens and version / conditions / settings before
  Control or reference / single action / visible sequence / files or shot count
  Settings after and restored / uncertainty / pass, fail or pending / reason
  ```

- On unexpected motion, exposure, error, freeze, unknown access or
  uncertain identity, stop. Record the last action. Do not retry blindly.
  When safe, let card activity finish, restore only the approved changes
  through normal controls, verify them and shut down normally. Seek help
  if normal operation does not return. Use a reader with the removed card.
  Keep missing, inaccessible and ambiguous cases **pending**.

## M · Manual reference series

**Goal.** Measure how consistently the owner can place focus on each
[nominal plane](../../SPEC.md) from both sides. This is the optical
reference for later calibration. It supplies no motor positions.

**Prepare offline.** Use Python 3.12 from the repository root with fresh
output names. The [chart generator](physical/focus_chart.py) writes seven
target sheets and a ruler. Preserve earlier files before generating.

```sh
python3 -B -S research/penf_snap_focus/physical/test_focus_chart.py -v
python3 -B -S research/penf_snap_focus/physical/focus_chart.py
shasum -a 256 generated/penf-focus/*.svg
mkdir -p photos
cp -n research/penf_snap_focus/optical-observations.csv photos/series.csv
```

The default lens is `--lens 17`. The [other sets](physical/TEST-PLAN.md#lens-limits-for-printing)
are for separately approved later work. Use **matte inkjet photo paper
of at least 150 g/m²** for the 0.3 and 0.5 m sheets. Avoid gloss. Select
matte photo paper and highest quality in the driver. Print A4 portrait
at 100%, with automatic scaling disabled. Check 0–100 horizontally and
the end ticks beside the star vertically (−50 to +50 on the ruler).
Require 100 mm on both axes with a metric rule. Reprint clipped or
streaked pages. Mount dry sheets flat on rigid boards.

At 17 mm each pixel covers about **0.056, 0.095, 0.193, 0.389, 0.586
and 0.978 mm** at 0.3, 0.5, 1, 2, 3 and 5 m respectively. Infinity has
no finite scale. See the [PEN-F sensor reference and calculation](physical/TEST-PLAN.md#print-detail-at-17-mm).
Good plain paper generally suffices from 1 m if the reference resolves
clean edges. Match the paper setting to the sheet in use.
Use the [tripod setup](physical/TEST-PLAN.md#at-the-tripod)
with steady diffuse light, flat backing, stock MF, f/1.8 and self-timer.
Keep the sliding ring position, exposure, ISO, framing and processing
fixed within a series. Keep touch and bracketing off.

**Run each row separately.** For finite targets, centre the cross on the lens axis. Keep the
sheet parallel to the sensor and measure from the **sensor plane** to
the cross. Log the datum, measured distance, alignment and uncertainty.
If using the 45° ruler, align zero with the cross in depth and height,
positive end farther away. Tilt only the ruler.

| Preset | Reference and condition for attempting it |
| --- | --- |
| M1 · 1 m | `focus-1000.svg` at 1000 mm. Establish a readable baseline first. |
| M2 · 2 m | `focus-2000.svg` at 2000 mm. Remeasure and refocus independently. |
| M3 · 3 m | Centre `focus-3000.svg` at 3000 mm. Add targets at 2, 2.5, 3.5, 4 and 5 m. |
| M4 · 5 m | Centre `focus-5000.svg` at 5000 mm. Add targets at 3, 4, 6, 8 and 10 m. |
| M5 · 0.5 m | `focus-500.svg` at 500 mm. Hold for separate safe manual travel and near-side evidence. |
| M6 · 0.3 m | `focus-300.svg` at 300 mm. Recheck both directions and the minimum independently. |
| M7 · INF | Use a stable, very distant detailed subject. Record estimated range, visibility and chosen detail. `focus-inf.svg` labels the series only. Neither 5 m nor a nearby sheet substitutes for infinity. |

Hold M5 and M6 until safe manual travel and both starting sides are
established for each. The 17 mm minimum is unverified. Use the
[proposed ±1 mm setup uncertainty limit](PERSISTENCE-AND-PRESETS.md#optical-work-required)
for these two targets. Never force travel. At infinity keep a missing or
uncertain far-side start pending even if every near shot is sharp.

**M3 and M4.** Use the [staggered targets](physical/TEST-PLAN.md#depth-targets-at-3-and-5-m)
in a single frame, recording each axial distance. Keep their edges
visible near the centre. Compare each with itself in the independent
reference. At 17 mm f/1.8 and a 15 µm circle of confusion the calculated
bands span 2.35–4.16 m and 3.41–9.36 m. Even at one pixel of blur
they span 2.82–3.20 m and 4.53–5.58 m. The ruler covers only ±85 mm.
Record tied planes as an interval. Spacing near the target is 0.5 or
1 m and actual resolution may be worse. Leave the peak pending if
both sides cannot be distinguished. Never infer a millimetre correction.

1. Magnify fine detail, find best focus manually and take a separate
   reference. Inspect it at 100%. Stop if shake, clipping or insufficient
   detail prevents comparison.
2. Start visibly nearer, approach best detail in one direction and expose.
   Repeat from farther away. Verify the starting side with temporary depth
   markers where possible. Log and restart an overshot approach. Alternate until there are
   three fresh `near` and three fresh `far` approaches. A burst counts as
   one approach. Keep every attempt.
3. [Review](physical/READING-RESULTS.md) the same star, edges, bars or
   distant feature at the same scale. For M3 and M4 record the
   [depth comparison](physical/READING-RESULTS.md#compare-staggered-targets)
   separately. At close range record the sharpest ruler interval
   in signed paper mm where resolved. Approximate axial depth is that
   reading divided by √2. Keep the original measured distance.
4. Enter one row per test exposure in the [template](optical-observations.csv).
   Use `observed,E122,3101` only for an identified stock body. Record
   session, lens, settings, preset, actual whole mm (`inf,inf` for
   infinity), approach, shot ID, image, fixed reference and human verdict.
   Leave all 13 trace fields blank. No event log. With Pillow installed,
   replace the sample rectangle with common fine detail in stored pixels.
   Use separate manifests and new reports for incompatible framing.

```sh
python3 -B research/penf_snap_focus/analyze_focus_measurements.py photos/series.csv \
  --roi 400 300 240 180 --repeats 3 > photos/report.json
```

**Decision per row.** Pass manual repeatability only for matching distance
and conditions with at least three independent shots per side, all
comparable to the reference without convincing displacement. Clear loss
of detail or displacement under matched conditions fails. Confounding
conditions or a missing side leave the row pending. Report the two
directional medians of `relative_detail`, spread and worst shot. Inspect
directional bias. There is no automatic sharpness threshold. Expect
`optical_only`, `no_deviation_limit` and `candidate: null`.

**Use a pass** as a reference for that lens and distance. Keep pulse
tolerance unset. Neither print accuracy, depth of field nor the 5 mm A3
unit sets it.

**Stop phase 0 here.**

## Stock controls after phase 0

These are [phase 1 observations](physical/TEST-PLAN.md#optional-stock-observations).
Use the reviewed 1 m setup, stills mode A and the 17 mm. Log assignments,
drive, focus and lock modes, display and menu language. Record actual
labels and icons after every change. The decimal setting IDs below come
from research. A menu observation cannot read internal values directly.

For T, B and D, start each case from the same verified settings. Compare
a matched control and two independent trials as a proposed minimum.
Classify each prediction separately. A repeatable contrary result fails
that prediction and is worth keeping. Conflicting repeats stay pending.
Stop at the first unexpected action even if a repeat is missing.

### T · Does a touch move focus or take a picture in MF?

**Setup and procedure.** Keep general and focus bracketing off. Use the
rear LCD. Log panel enable (426), EVF pad, MF assist, zoom and release
priority separately. Put nearer and farther detail and a blank area in
view. Restore manual focus on the chart before each trial. Compare no
contact, a physical shutter shot and one tap on each area in separate
trials. Include panel Off as a control and S-AF as an AF comparison where
approved. Allow for a shot at first contact. Use no other shutter input
during a tap trial.

| [427 mode](TOUCH-STUDY.md#what-the-three-modes-select) | Visible prediction to test in MF |
| --- | --- |
| 0 · Off | No touch exposure or visible refocus. Check with the panel itself enabled. |
| 1 · On with release | A tap on eligible detail can expose. Check separately whether focus stays on the chart. |
| 2 · On without release | Watch for frame placement, AF or movement. Test the no-exposure prediction explicitly. |

**Record and decide.** Log the selected mode by indication, never by list
index (the studied order is 0, 2, 1). Record contact and release, frame
location, AF indication, visible motion, shutter response and file count
including zero. Pass each prediction only with matching observations and
working controls. A shot in 0 or 2 fails the no-exposure prediction.
Compare the sharpest plane of each MF shot with the physical shutter
control. A shift fails retention. Without a shot, retention through
exposure stays unknown. Matching endpoints can hide intervening motion.

**Use the results** to map visible touch effects for the tested settings. Keep
both nonzero modes excluded from Snap. [Release in mode 2](../penf_snap_integration/PLAN.md#round-thirty-six-digest-changes)
and internal focus ownership need independent evidence.

### B · Can focus bracketing change the plane with touch off?

**Setup and procedure.** Keep 427 Off and use MF with the same depth targets.
Record lens eligibility as shown, panel state, general bracketing (605),
focus bracketing (864), drive, frame limit and step. For both
[bracketing switches](TOUCH-MECHANISM.md#the-bracket-setting-and-the-lens),
0 means Off and 1 means On. Compare both Off,
605 On with 864 Off, then both On. Record 605 Off with 864 On only if
stock exposes that combination. Leave disabled options pending. Never
force an unsupported combination.

1. Observe idle with no contact. Separately compare the physical shutter
   with no touch in each available state. Use an owner-approved short
   series, fixed starting focus and a matched number of control frames.
   Allow the series to finish. Do not change settings during the burst.
2. Compare each frame to the bracket-Off reference. Check the last plane,
   any return, residual movement after switching Off and a fresh ordinary
   shot. In a separately approved touch comparison, isolate one tap with
   427 Off from shutter input. Compare panel On with panel Off.

**Record and decide.** Log visible order, shot count, each plane and
direction of change, clipping, final focus and any late action. Pass the
shift prediction if a reproducible progression appears only in the
enabled series with stable controls. A completed, confirmed series with
resolvable depth and no shift fails that prediction for this setup.
Unresolved depth, unavailable settings or unclear initiation stay pending.
Unexpected drive or release ends the test.

**Use any observed shift** to identify a competing stock focus action.
Keep Snap disabled for 864 = 1 even with 605 Off.
[Modeled handlers](TOUCH-MECHANISM.md#focus-bracketing-with-427-off)
can return shooting or cleanup statuses with 427 Off. A separately
injected continuation can prepare a lens request after Off. Neither a
zero counter nor still images establish that queued work has finished.

### D · Which ISO/WB behavior can the Fn2 strip reuse?

**Setup and procedure.** Use the [stock direct overlay](MENU-STUDY.md#6-overlay-option)
in both ISO/WB and WB/ISO order, one approved assignment at a time.
Keep touch and bracketing off. Record dial customization. Start from
known, editable mid-range settings.

1. With the overlay closed, check one front and one rear detent separately
   in each direction. Open each layout and repeat one dial at a time.
   Identify which line changes and whether aperture or compensation moves.
2. In fresh trials with no turn and with one accepted turn, try **OK**,
   **MENU** and **half-press, hold, release** separately. Do not press
   through to full. Compare with idle timeout. Check closure, metering,
   focus indications, shutter response and the next normal dial action.
   Reopen and read back the values before restoring the baseline.

**Record and decide.** Log layout, physical dial, direction, highlighted
row, ISO, WB, aperture and compensation before, during and after each
exit. Pass the immediate-apply prediction per exit if the change is
visible before exit, the overlay closes and the value survives reopening
without another step. Undo, extra changes or a strip left open fail the
respective prediction. Record half-press handoff separately. Leave
internal ordering unknown.

**Use the results** to decide front-dial ownership and exit behavior for
the [proposed Fn2 strip](../../docs/focus/pen-f/SNAP_UI_DESIGN.md#2-physical-buttons-and-distance-strip).
The design uses rear dial or arrows for immediate distance changes and
keeps the selection on exit. [Modeled controls](MENU-STUDY.md#who-owns-each-event)
do not establish physical dial identity or shutter delivery.

## One-second reading test

**Desktop only.** Stock 3101 has no Snap UI. Use the
[current mockup](../../docs/focus/pen-f/prototype/snap-flow.html) for the
distance bar and strip and the [LCD and EVF replay](../penf_snap_integration/README.md#lcd-and-evf)
for the two simulated displays and lock notices. To generate the replay
locally, choose an unused filename.

```sh
mkdir -p research/penf_snap_integration/generated
python3 -B research/penf_snap_integration/preview.py research/penf_snap_integration/generated/phase0.html
```

**Method for each separately approved row.** Prepare stills of just the
preview area, without captions or control hints. Include blank or Off
controls. Shuffle them and use a timed slideshow to show each for **one
second**, then blank the screen. Ask for one answer per view before
revealing the key. Test each available layout separately at a fixed
recorded size, viewing distance and light level. Include bright and dark
backgrounds where available. Mark missing layouts untested.

| Step and goal | Views and answer to record | What a pass informs |
| --- | --- | --- |
| V1 · Identify the action | Distinguish **AFL blocked** (focus lock only) from **Button blocked** (whole assignment), their fallback icons and no notice. Neither confirms AEL. Identify **Turn off touch shutter**, **Turn off focus bracketing**, **Lens not supported** and **Unavailable**. With both settings On, expect the touch warning first. | English wording, icon choice and warning priority |
| V2 · Identify the source | Read **SNAP TEST** for the simulated SD profile versus **SNAP** for built-in. Find **TEST** in the strip and AF/MF editor only for the test source. | Whether the experimental profile is conspicuous |
| V3 · Read the Fn2 strip | Identify the selected value, unit and which entries are unavailable in separate trials. Cover **m 0.3 0.5 1 2 3 5 INF**, the partially grey synthetic lens and the fully grey 14 mm example. | Spacing, grey contrast and INF legibility |
| V4 · Read the left distance bar | Identify the target mark during **Focusing**, the painted theoretical depth-of-field zone only at **Ready**, and its absence after withdrawal. At 2 m the f/8 zone should look wider than at f/1.8. The bar disappears when Off. | Whether the mark, confirmation and aperture effect are distinguishable |

**Proposed score.** Log view ID, source, layout, size, light, timing,
expected and actual answer, hesitation, clipping and contrast. Require
two correct independent presentations per case without prompting or
clipping. A misread, missed TEST or false Ready fails that case. Uncertain
timing stays pending. Use failures to revise the design.

One second is the reading window. Only the [blocked-button notices](../penf_snap_integration/afl_assignments/NOTICE.md#behaviour-and-placement)
have that proposed lifetime. Check idle expiry and no extension on hold
or display switch separately in replay. The [zone](../../docs/focus/pen-f/SNAP_UI_DESIGN.md#4-lcd-and-evf)
is a 17 mm estimate, with a 0.015 mm circle of confusion. Actual glyphs,
timing and readability on both panels after language, INFO, eye-sensor
and MF assist changes remain [future physical checks](RENDERING.md#open-physical-checks).

## L · Other lenses

These rows cover [lens acceptance](../../ROADMAP.md#additional-lenses-after-the-17-mm-passes-on-camera).
The separate [diagnostic proposals](physical/TEST-PLAN.md) start with
the Lumix. No result or permission transfers to the 17 mm.
The manual 17 mm series alone cannot clear this gate. After physical
acceptance of the first-generation 17 mm, review one lens at a time.
The default BIN pairs the 17 mm with the Lumix after independent
camera calibration. The 25 mm is planned for SD (**SNAP TEST**, up to
four profiles). If the Lumix has problems in testing, the 25 mm takes
its BIN slot once accepted. Keep only the 17 mm in the BIN if the real
adapters leave too little room for two profiles.

| Separate row | Goal and setup | Next decision |
| --- | --- | --- |
| L1 · Panasonic Lumix G 14 mm f/2.5 II (H-H014A) | Verify the exact variant, ordinary recognition, MF and S-AF at a shared, cleared finite target. Match body, subject and starting distances to a separate 17 mm control. Use f/2.5 for the Lumix reference. | Decide whether an [A3 protocol comparison](LUMIX-STOCK-PATHS.md) is justified |
| L2 · M.Zuiko Digital 25 mm f/1.8 | Establish its minimum, reachable targets and MF takeover at f/1.8 with a fresh reference at every distance. | Independent 25 mm calibration review |

For each lens record identity, firmware, stock recognition, controls,
minimum bound and uncertainty, motion, settling and any errors. Observe
how manual control takes over without assuming the 17 mm clutch. Repeat
M on each safely reachable plane with the lens's own references. The
printed 17 mm header never identifies the mounted lens. Recheck after a
separately approved powered-off remount. Pass ordinary compatibility only
for stable recognition, expected control response and repeatable optics
at the tested plane. A refusal, inconsistent recognition or reproducible
miss fails that case. Keep below-minimum and unverified rows grey. A
successful AF shot cannot demonstrate A3 acceptance.

## What would establish A3 compatibility?

**Blocked beyond observation.** A3 can move the lens. There is no
qualified observer, safe range or verified emergency stop here. Require
**explicit owner approval at that moment** for any USB connection,
diagnostic access by any route, each query and each lens motion trial.
Even a proposed read may move the lens. The [checklists](physical/TEST-PLAN.md)
grant no standing consent. Follow the [separate phase gates](physical/TEST-PLAN.md#approval-for-later-phases).

| Decision | Required evidence before considering the next review |
| --- | --- |
| Phase 2 · Connection alone | Reviewed isolation and exit plan, verified session identity, clean teardown and normal return. No commands. An unverified exit blocks further access. |
| Phase 3 · Stationary observations | For each proposed query compare against no query with independent motion observation. Record delivery, freshness, timing and uncertainty. Any movement or ambiguous result blocks its use as a stationary observer. |
| Phase 4 · Absolute motion | Separate approval per lens and range, qualified observer, verified limits, abort and recovery plan. Review the [Lumix proposal](physical/PHASE4-LUMIX-FIRST-MOVES.md) first. No approval follows from phases 2 or 3. |

**Lumix comparison.** At the same independently cleared finite target,
compare matched approaches from both sides in separate 17 mm and 14 mm
sessions. Require evidence that the actual transport used A3 for each
lens. Record request and retry IDs, acceptance or rejection, actual
reply writes, displacement, settling, fresh position and optical result
on one clock with uncertainty. [SF-006](SF-006.md#lens-focus-diagnostic-arguments)
describes bare hexadecimal millimetres for selector `0003`, a finite A3
field in 5 mm units and a separate infinity sentinel. A [stale buffer](SF-006.md#a3-response-on-the-synchronous-path)
can give a matching reply.

Require [ordered evidence](physical/READING-RESULTS.md#independent-events)
for the current attempt before the deadline. Submission → successful A3
acknowledgment → independent stop → fresh D1/AD activation → four actual
reply bytes copied → successful callback → exposure. Verify stable focus
through exposure. A repeatable accepted request with expected travel and
matching optics supports compatibility **only at that target**. Rejection
or wrong movement fails. An echo, missing event or uncertain stop leaves
compatibility pending. Stop on any anomaly.

**Tolerance per lens and preset.** For later calibration require at least
three independent traced optical passes per side per preset, including
infinity. Justify a within-series pulse deviation limit separately from
each preset's tolerance in pulses using independent optical evidence.
Freeze the original rounded pooled median and limits before comparing
new sessions after a power cycle and separately after remount. Require
every repeat inside the selected preset's own window. Review worst
errors, missing exposures and [all 21 pairs of windows](physical/READING-RESULTS.md#review-a-preset).
Record overlaps for information. The owner accepted them on 2026-12-23.
Failed optics, missing limits or stale samples still block acceptance.
Never transfer a row between lenses or widen a limit to fit a repeat.
No result here authorizes a calibration write or firmware work.

## Evidence and open owner decisions

At source revision `9f4540eb7dce26ca1093f277d0d88ba8d3cd69d3`, the
[offline stock identities](../../REPRODUCING.md) are container SHA-256
`77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c`
and decoded main SHA-256
`a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4`.
They identify files only. Static analysis maps candidate paths. Bounded
GNU MN10300 execution uses modeled inputs. The [integration tests](../penf_snap_integration/PLAN.md)
and [user guide](../penf_snap_integration/USER-GUIDE.md) describe virtual
controls. Only firsthand observations can fill the physical rows.

- Can the owner establish stock 3101 history and identify each lens version?
  Owner answer, 2026-12-23 (reported, not yet observed in a session record):
  the 17 mm is an M.Zuiko Digital 17 mm f/1.8 with the sliding manual/auto
  focus ring, and the body's firmware screen shows lens firmware 1.1. The
  body screen shows 3.1, and the owner states that only official firmware
  has ever been installed on this PEN-F. A displayed 3.1 still does not
  prove build 3101; record the screen in the first session.
  The owner identified the Panasonic Lumix G 14 mm f/2.5 II (H-H014A)
  (row L1) from the markings on the lens and reports no manual/auto
  clutch ring and lens firmware 1.1.
  The owner also reports an M.Zuiko Digital 25 mm f/1.8 (row L2) with no
  manual/auto clutch ring and lens firmware 1.2. Its MF takeover must be
  observed on its own, without assuming the 17 mm clutch.
- Which measured distances, near-side starts and distant subject are available?
- Which temporary settings, assignments, shot counts and viewing conditions
  would the owner accept for each separate comparison?
