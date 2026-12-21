# Offline implementation and verification

Start with the [published checks](README.md#reproduce-the-published-checks)
to verify the models and saved evidence in a clean checkout.

Scope is the [Snap Focus MVP](../../SPEC.md) on stock PEN-F E122 3.1 build 3101.
The [roadmap](../../ROADMAP.md) includes physical acceptance. This checklist tracks
the work that can be verified without a camera. The separate LCD/EVF prototype,
firmware integration and hardware tests are outside this worktree's assignment.

All nine offline checks, timed replay and preset audit passed within the stated limits.
The physical acceptance criteria in the roadmap remain open.

## Deferred switch delivery

The runner includes the supplemental SF-005 tests and compares the
291-case report separately from the shared 978-case report.

| Scope | Check | Progress |
| --- | --- | --- |
| SF-005 | Carry switch storage across repeated events and follow the drain to the consumer | [16 three-update histories](deferred_switches/README.md) exposed three missed high levels from a low baseline |
| SF-008 | Check queue capacity, delayed level changes, timer registration and delivery | 192 queue rotations, 51 periodic calls to expiry, full timer table and rejected software insertion checked |
| SF-010 | Pin supplemental observations, replay without firmware and compare native output | 9 isolated checks passed, 15 window hashes verified and all 291 supplemental cases reproduced byte for byte |

## Cross-preset evidence review

This review stays in the focus measurement tools. The LCD/EVF prototype,
controller interface and SF-013 through SF-017 integration work are separate.

| Scope | Check | Progress |
| --- | --- | --- |
| SF-009 | Compare all seven fixed baseline windows and inspect held-out shots for ambiguous positions and optical failures | [458,752 pulse decisions](SF-010.md#pulse-separation), 84 wrong-preset controls and 375 interval checks passed |
| SF-012 | Account for missing exposures and attempts without frames by session, including retries and interrupted requests | [Coverage checks](OPTICAL-ANALYSIS.md#reconcile-the-manifest-and-event-log) identified both missing IDs despite equal shot counts |
| SF-010 | Exercise clean, ambiguous and incomplete evidence and verify legacy output | The isolated suite passed. The CLI reproduced all 30 earlier outputs across inline traces and four CSV formats |

## Timed exposure replay

| Scope | Progress |
| --- | --- |
| SF-008 | The [timed log](OPTICAL-ANALYSIS.md#timed-event-log) preserves the A3 deadline across retries and separates it from D1 expiry and event order. |
| SF-009 and SF-012 | The [controller replay](focus_replay.py) checks repeat exposures against qualified baseline groups. Standalone review includes attempts without frames. |
| SF-010 | The analyzer and controller agreed on [4,320 orderings and 432 failure and timing combinations](SF-010.md#timed-exposure-replay). The isolated suite passed, including legacy CSV compatibility. |

## Follow-up verification

| Scope | Progress |
| --- | --- |
| SF-008 and SF-009 | The [controller comparison](../penf_snap_integration/CONTROLLER.md#differential-evidence) covers 22 delayed interruption histories, nine clearance histories and seven invalid tolerance replacements. The [ordering matrix](../penf_snap_integration/CONTROLLER.md#interruption-ordering) checks 726 combinations across the confirmation window and idle periods. |
| SF-011 | [Clock regression](SF-011.md#logical-key-and-switch-events) restores the saved mode and displays Unavailable. The session and virtual body agree at every step in five starting modes. |
| SF-007 and SF-008 | IRQ120 registration, ten CPU2 deliveries and 18 paired-source controls passed. All 949 prior results were preserved. |
| SF-009 and SF-012 | The [session comparison](OPTICAL-ANALYSIS.md#compare-two-sessions) detected an injected shift at infinity and preserved missing or ambiguous observations. |
| SF-010 | The isolated and upstream suites passed. All four interface files retained their hashes. All 978 native cases reproduced byte for byte. |

## Offline coverage

| Phase | Offline acceptance | Progress |
| --- | --- | --- |
| SF-004 | Verify stock and HSL reproduction records and rerun upstream regressions | 24 HSL files matched. [Upstream checks](SF-010.md#upstream-checks) passed 63 tests by default and 87 with `--native`. |
| SF-005 | Replay manual takeover and delayed switch delivery | [Switch controls](SF-005.md#switch-delivery) and 5,016 session schedules |
| SF-006 | Check A3 for all seven presets and both prefixes, including retries and stale results | [14 A3 packets](SF-006.md#a3-preset-coverage) and [12 retry cases](SF-006.md#a3-retries) |
| SF-007 | Follow interprocessor timer dispatch and record the first unsupported boundary | [All six remote routes](SF-007.md#cross-cpu-timer-delivery) and [paired interrupt sources](SF-007.md#two-pending-interrupt-sources) |
| SF-008 | Check correlation, expiry, independent stop and rejection of stale evidence | [67 expiry histories](SF-010.md#timer-expiry-replay) and [2,400 event combinations](SF-010.md#event-ordering) |
| SF-009 | Exercise calibration through session state for every preset and failure path | [Seven presets](SF-010.md#preset-workflow), each with seven negative controls |
| SF-010 | Provide repeatable input-free checks and compare native evidence and pinned windows | [226 main tests and 9 supplemental tests](SF-010.md) passed. The two reports matched 130 and 15 preimages, respectively. |
| SF-011 | Reuse the interface contract and verify isolation of the UI files | [Display states](SF-011.md#interaction-and-states) replayed. Four interface file hashes unchanged |
| SF-012 | Rehearse exposure and event analysis with synthetic inputs and document evidence still needed | 84 synthetic frames in two sessions, seven references and [physical validation plan](SF-012.md) |

The [saved report](focus-native-results.json) preserves the prior 949 results
and adds 29 interrupt cases. The native probes use GNU MN10300 and
stop on unmodeled hardware access. No firmware output, device access or change
to HSL, boot, update or calibration storage is part of these checks.

## Reproduce from the repository root

```sh
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B research/penf_snap_integration/verify.py
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B research/penf_snap_integration/verify.py --native
python3 -B tools/run_checks.py --native
```

The first command includes the deferred switch evidence tests and needs only
the repository and Python. Pillow enables all 37 image tests. The second
checks the integration model and uses Node.js for the pinned UI. The
last three commands need the [local stock inputs and GNU engine](../../REPRODUCING.md).
`--compare` compares both native focus reports. The [validation report](SF-010.md#reproduction)
records how to compare the native output without overwriting the baseline.
HSL verification here checks the saved reproduction record and source hashes.

## Evidence still required

- The [physical clutch and ring](SF-005.md) need independent observations,
  including loss and remount between polls.
- The [positioning contract](SF-008.md) needs qualified motion-stop evidence,
  reliable query identity, lens limits and timing on the 17 mm f/1.8.
  All six routes use synthetic latching and stop at or before the first
  unmodeled controller write. Real interrupt delivery remains unverified.
- The [optical plan](SF-012.md) requires actual bidirectional observations
  for each supported preset, a separate infinity reference and justified
  tolerances. No preset has physical acceptance.
- Firmware input binding, rendering, storage, AF and HSL coexistence and
  recovery require separate review. Hardware work and any installable
  modification require explicit authorization.
