# Snap Focus for PEN-F 3.1 build 3101

**Open [snap-flow.html](../../docs/focus/pen-f/prototype/snap-flow.html) for the agreed design**
with the Fn2 distance strip and vertical scale. **[index.html](../../docs/focus/pen-f/prototype/index.html)
is the pinned HISTORICAL prototype** used by the integration replay.

[Status of phases](SNAP-FOCUS-STATUS.md) · [Manual focus input](SF-005.md) · [A3 movement command](SF-006.md) · [D1/AD position and Live View status](SF-007.md) · [Positioning contract](SF-008.md) · [Controller and calibration](SF-009.md) · [Offline validation](SF-010.md) · [Interface and persistence](SF-011.md) · [Physical validation plan](SF-012.md) · [Lens-drive gap map](SF-013.md)

The [round seven review](ROUND-7.md) records the controls and remaining
gaps. The [round eight controller checks](../penf_snap_integration/CONTROLLER.md#remount-and-mode-indications)
cover remount and mode changes. [Round nine](../penf_snap_integration/CONTROLLER.md#mf-lock-inputs-and-reconciliation)
checks lock handling and recovery in the simulation.

- [MF sources and lens loss](clutch_source/README.md) · [Fn release delivery](fn_release/README.md)
- [Check the one-pulse minimum and overlapping preset windows](../penf_snap_integration/ROUND-47.md)
- [Reproduce the readiness order comparison](../penf_snap_integration/readiness/PLAN.md#coverage-and-reproduction)
- [Audit missing input and callback IDs and reproduce the setup lock checks](../penf_snap_integration/PLAN.md#round-nineteen-digest-changes)
- [Check rejected dials, AFL before the first selection, zero-ID callbacks and stock retries after withdrawal](../penf_snap_integration/PLAN.md#round-twenty-digest-changes)
- [Compare the shared input clock and ownership of setup dials on both adapters](../penf_snap_integration/PLAN.md#round-twenty-one-digest-changes)
- [Reproduce the C1–C5 input contract checks, including 112,048 injected anomalies](../penf_snap_integration/PLAN.md#round-twenty-three-digest-changes)
- Each host adapter matches the [C1–C5 oracle](../penf_snap_integration/CONTRACT-ORACLE.md) across [77,336 synthetic histories and 332,600 steps](../penf_snap_integration/test_contract_oracle.py).
- [Stock focus coexistence](../penf_snap_integration/coexistence_stock/README.md) · [Lock assignments and release behaviour](../penf_snap_integration/afl_assignments/README.md)
- [Touch shutter, AF target placement and Snap in MF](TOUCH-STUDY.md)
- [Lock ownership, uncertain exposure and recovery after a missed release](../penf_snap_integration/CONTROLLER.md#per-key-state-machine)
- [Fn1 and Fn2 ownership after reassignment](../penf_snap_integration/CONTROLLER.md#fn1-and-fn2-as-snap-shortcuts) · [Reassigning Fn shortcuts after a missed release](../penf_snap_integration/USER-GUIDE.md#back-to-normal)
- [Snap controls and blocked-button notices](../penf_snap_integration/USER-GUIDE.md)
- [Stock AF/MF rows, Button Function choices and visibility rules](MENU-STUDY.md)
- [Blocked-button notices](../penf_snap_integration/afl_assignments/NOTICE.md) use **AFL blocked** and **Button blocked** for all 34 stock menu IDs.
- [Snap Focus visual guide and current user flow](../../docs/focus/pen-f/SNAP_FLOW.md)
- [Live View output selection, focus icon and magnification text](RENDERING.md)
- [Snap preference storage and reproduction](STORAGE.md)
- [Distance after shutdown and the proposed 0.3 m and 0.5 m presets](PERSISTENCE-AND-PRESETS.md)
- [Per-lens calibration storage, SD loading and promotion](calibration_loading/README.md)
- [Captured lens identity fields vs the stock maker branch](IDENTITY-FIELDS.md)
- [Snap on stock 3101, component scope and physical acceptance](../penf_snap_integration/variants/README.md)
- [Stock 3101 code space, controller sizing and English text budget](../penf_snap_integration/code_space/README.md)
- [Physical test index](physical/README.md) · [Test plan](physical/TEST-PLAN.md) · [Printable A4 charts](physical/focus_chart.py) · [Reading the results](physical/READING-RESULTS.md)
- [Phase 2 · Open and close first](physical/PHASE2-SHELL-OPEN-CLOSE.md) · [Phase 0 observation plan and separate owner approvals](PHASE0-PLAN.md)
- [Phase 3 · Queries at rest](physical/PHASE3-AT-REST-QUERIES.md) · [Phase 4 · Proposed Lumix movements](physical/PHASE4-LUMIX-FIRST-MOVES.md) · [Private session log](physical/SESSION-LOG-TEMPLATE.md)
- [Third-party camera reports and stock 3101 cross-checks](EXTERNAL-EVIDENCE.md)

## Recent checks

- [Round 63](../penf_snap_integration/ROUND-63.md) classifies the 23 external adapter names: 1 resolved, 13 candidates and 9 not found.
- [Round 64](../penf_snap_integration/ROUND-64.md) makes the notice paint read-only and stages the reader buffer: 5,272 measured bytes, 1,568 estimated, +392 overall, margin still not proven.
- [Round 65](../penf_snap_integration/ROUND-65.md) triages the nine not-found names: 2 Snap-side, 7 blocked. No bytes measured; +392 overall, margin still not proven.
- [Round 66](../penf_snap_integration/ROUND-66.md) defines the closed state contract for both Snap-side names: `need_withdraw_and_forget` has a measurable core (`Locks.reject`), `need_observation` stays blocked on the controller event. No bytes measured; +392 overall, margin still not proven.
- [Round 67](../penf_snap_integration/ROUND-67.md) attempts the `Locks.reject` measurement and stops: the held/focus_keys layout is not implied by the model, so measuring it would invent a state layout. No bytes measured; +392 overall, margin still not proven.
- [Round 68](../penf_snap_integration/ROUND-68.md) encodes the measured 17 mm (7 distances) and 14 mm (near + collapsed far) BIN tables: 104 bytes, +392 overall unchanged and still not proven. The 14 mm far distances collapse to one hyperfocal step; the pinned qualify() floor is left unmodified.
- [Round 69](../penf_snap_integration/ROUND-69.md) encodes the measured Olympus 25 mm f/1.8 table as a single-lens SD profile (SNAP TEST): 60 bytes, seven distances independently calibrated with no far collapse. BIN promotion deferred (third record fits at +348); +392 overall unchanged and still not proven; the pinned qualify() floor is left unmodified.
- [Round 70](../penf_snap_integration/ROUND-70.md) adds an offline BIN/SD lens-roster tool (`lens_roster.py`: list, size, swap) and a non-technical lens-profile guide. No bytes measured; +392 overall unchanged and still not proven.
- [SF-013](SF-013.md) maps the lens-drive path: focus is commanded by A3 distance (5 mm units), the measured EXIF step is a confirmation target only, and motion, stop and calibration stay NEEDS-PHYSICAL for phase 4.
- [Round 60](../penf_snap_integration/ROUND-60.md) compares the native profile and UI decisions with Python and prices unresolved calls separately.
- [Round 59](../penf_snap_integration/ROUND-59.md) checks both pages in Chromium and keeps the Ready zone visible at 0.3 m.
- [Round 58](../penf_snap_integration/ROUND-58.md) checks effective SD and BIN pulse windows and four phase 4 parser arguments.
- [Round 55](../penf_snap_integration/ROUND-55.md) covers the physical checklists, mixed-mode lock regression and native SD requirements.
- [Round 54](../penf_snap_integration/ROUND-54.md) checks zero-deviation SD rows and protects the verified engine.
- [Round 53](../penf_snap_integration/ROUND-53.md) checks GNU module regeneration and the two-lens BIN budget.
- [Round 52](../penf_snap_integration/ROUND-52.md) covers SD generation and BIN table previews.
- [Round 51](../penf_snap_integration/ROUND-51.md) checks distance logs and 158 saved lock cases.

## Reproduce the published checks

Run both commands from the repository root in a clean checkout. The
[sources, tests and evidence](../penf_snap_integration/ENGINE-SOURCES.md)
are included. Neither command needs firmware or an emulator.

```sh
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B research/penf_snap_integration/verify.py
```

The [focus runner](run_focus_checks.sh) covers [314 main tests](../../docs/tooling/OFFLINE_CHECKS.md#current-coverage),
including [nine rendering tests](test_focus_rendering.py).
Without Pillow, 39 image tests are skipped. Six separate suites add 56
checks of saved evidence for [deferred switches](deferred_switches/test_evidence.py) (11),
Fn releases (4), storage (6), MF sources (10), stock coexistence (11)
and lock assignments, sleep, two keys and language resources (14).
The [integration runner](../penf_snap_integration/verify.py) discovers [264 unit tests](../penf_snap_integration/README.md#checks)
and uses Node.js to check both pages, including the [historical LCD/EVF replay](../penf_snap_integration/README.md#lcd-and-evf).
The input-free run skips the GNU readiness comparison and the
[native Fn1 pulse boundary test](../penf_snap_integration/ROUND-61.md).
See the [offline checklist](OFFLINE-PLAN.md) for the scope of each check
and [how to verify the published counts](OFFLINE-PLAN.md#verify-the-published-counts).
Run `python3 -B tools/ci_offline.py` for the [full CI suite](../../docs/tooling/OFFLINE_CHECKS.md),
including four [variant tests](../penf_snap_integration/variants/test_evidence.py),
18 [calibration loading tests](calibration_loading/test_evidence.py),
26 [profile and table tests](calibration_loading/test_profiles.py),
12 [code space tests](../penf_snap_integration/code_space/test_evidence.py),
17 [lens layout, native size and adapter tests](../penf_snap_integration/code_space/test_lens_layouts.py), 8 [stock symbol tests](../penf_snap_integration/code_space/test_symbols.py) and
seven [printable chart tests](physical/test_focus_chart.py).

## Reproduce the native results

Use `sh research/penf_snap_focus/run_focus_checks.sh --compare` with the
exact decoded stock image and [GNU MN10300 engine](penf-build-verified.json).
The runner checks [130 stock window hashes](focus-preimages.json), compares
[1,105 bounded cases](focus-native-results.json) byte for byte and separately
compares [four phase 4 parser cases](phase4-arguments.json),
[291 switch and timer cases](deferred_switches/evidence.json)
and the [Fn registration, snapshots, delivery and forwarding results](fn_release/evidence.json).
It also checks 15 deferred switch windows and 192 additional marked queue
rotations. [Rendering, storage, MF sources, stock coexistence and lock assignments](OFFLINE-PLAN.md#reproduce-from-the-repository-root)
have separate native comparisons.
Omit the flag to execute the main probes without comparing the reports.
See [input preparation](../../REPRODUCING.md), the
[emulator guide](../../docs/tooling/EMULATOR.md) and
[reproduction instructions](SF-010.md#reproduction).

## Interpret the results

For the limits of readiness checks, see [the two stock stop loops](SF-008.md#returns-without-a-state-transition), [what wakes them](SF-008.md#what-wakes-the-stop-loops) and [the AF stop switch](SF-007.md#af-stop-switch-and-motion-completion). The [session model](SF-009.md#manual-takeover-and-overlapping-requests) exercises manual takeover, preset changes and lens loss.

The [optical analysis guide](OPTICAL-ANALYSIS.md) covers the [exposure template](optical-observations.csv) and optional [event log](focus-events.csv). Use `--events` to account for interrupted attempts that produced no photograph. Image analysis requires Pillow. The event ordering tests run with the Python standard library.

Use [`--compare-sessions`](OPTICAL-ANALYSIS.md#compare-two-sessions) to
check repeat exposures against the original baseline after a restart
or remount. Specify an independent `--pulse-tolerance` for each preset
that has a justified acceptance limit.
Add [`--audit-presets`](OPTICAL-ANALYSIS.md#check-pulse-separation-and-missing-exposures)
to find shared pulse ranges, disagreements with optical review and gaps
between the manifest and the event log.

To review a [timed log](OPTICAL-ANALYSIS.md#timed-event-log) without
photographs, firmware or additional packages, run the synthetic example
from the repository root.

```sh
python3 -B -S research/penf_snap_focus/focus_trace.py research/penf_snap_focus/synthetic-timed-events.csv
```
