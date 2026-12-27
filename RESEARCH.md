# Research log

The [Snap Focus offline phase](research/penf_snap_focus/SNAP-FOCUS-STATUS.md)
is complete for PEN-F E122 3.1 build 3101. Static analysis, bounded GNU
MN10300 execution and virtual controls leave physical focus unverified.

- [PEN-F 3101 Snap without HSL](research/penf_snap_integration/variants/README.md) covers stock dependencies, placement limits and restore scope. No combined variant is planned.
- The [physical test plan](research/penf_snap_focus/physical/TEST-PLAN.md) puts [phase 2](research/penf_snap_focus/physical/PHASE2-SHELL-OPEN-CLOSE.md) before the [manual reference photos](research/penf_snap_focus/physical/READING-RESULTS.md) and stock controls. No camera test has run.
- [Round 62](research/penf_snap_integration/ROUND-62.md) separates paint times from controller events and checks the [Fn1 pulse boundaries](research/penf_snap_integration/ROUND-61.md) on GNU MN10300.
- [Round 59](research/penf_snap_integration/ROUND-59.md) checks the [agreed Snap design](docs/focus/pen-f/prototype/snap-flow.html) and historical replay separately in Chromium.
- [Round 58](research/penf_snap_integration/ROUND-58.md) checks effective pulse windows for SD and BIN and replays four Lumix checklist arguments in the stock parser.
- [Round 55](research/penf_snap_integration/ROUND-55.md) checks 12,288 two-key histories and records the requirements for native SD tolerance handling.

## PEN-F 3101 offline findings

- [Round seven](research/penf_snap_focus/ROUND-7.md) isolates signed ring comparisons, AF level delivery, masked stop codes and actual copy counts. An unordered switch notice revokes clearance without consuming the next input ID.
- [MF sources and lens loss](research/penf_snap_focus/clutch_source/README.md) show how the same final level can conceal an interruption.
- [Fn release delivery](research/penf_snap_focus/fn_release/README.md) reached a deferred callback boundary. The still-photo assignment and action remain unknown.
- [Stock focus coexistence](research/penf_snap_integration/coexistence_stock/README.md) shows that a lock profile can request AFL in MF. Optical position through exposure remains open.
- [Lock assignments](research/penf_snap_integration/afl_assignments/README.md) distinguish exposure and focus lock requests. The [preview](research/penf_snap_integration/USER-GUIDE.md#what-the-notices-mean) uses **AFL blocked** and **Button blocked** for all 34 [stock menu IDs](research/penf_snap_integration/afl_assignments/NOTICE.md#stock-inventory). Physical glyph reuse remains open.
- [Round eight](research/penf_snap_integration/CONTROLLER.md#remount-and-mode-indications) checks loss, remount and early mode changes in the model and isolated controller.
- [Round nine](research/penf_snap_integration/CONTROLLER.md#mf-lock-inputs-and-reconciliation) verifies virtual MF lock handling and recovery. The [closing comparison](research/penf_snap_integration/PLAN.md#closing-digest-changes) records the source hashes and shutter tests.
- [Round fourteen](research/penf_snap_integration/PLAN.md#round-fourteen-digest-changes) introduces an independent oracle to check both virtual adapters against [lock rules R1–R4](research/penf_snap_integration/CONTROLLER.md#per-key-state-machine).
- [Round fifteen](research/penf_snap_integration/PLAN.md#round-fifteen-digest-changes) checks Fn release ownership, failed lock services and recovery after an input counter reset in the model.
- [Round sixteen](research/penf_snap_integration/PLAN.md#round-sixteen-digest-changes) checks focus warnings after reassignment and AFL suppression at the deadline in the model.
- [Round seventeen](research/penf_snap_integration/PLAN.md#round-seventeen-digest-changes) checks D1 callback ordering and Fn recovery offline.
- [Readiness ordering on PEN-F 3101](research/penf_snap_integration/readiness/PLAN.md) compares 45,662 steps against an independent oracle.
- [Round nineteen](research/penf_snap_integration/CONTROLLER.md#sequence-synthesis-audit) preserves the next source ID after an unnumbered callback or menu edge. A possible stock AFL press in setup withdraws the live selection in both virtual adapters.
- [Round twenty](research/penf_snap_integration/PLAN.md#round-twenty-digest-changes) checks setup dial direction, blocks the first selection on possible AFL and closes a matching query on callback ID zero. [Timed logs](research/penf_snap_focus/OPTICAL-ANALYSIS.md#timed-event-log) retain stock retries after withdrawal.
- [Round twenty-one](research/penf_snap_integration/PLAN.md#round-twenty-one-digest-changes) checks a shared input clock, setup ownership of both dials, MF indications and possible AFL during loss of photo context.
- [Round twenty-two](research/penf_snap_integration/PLAN.md#round-twenty-two-digest-changes) compared button ownership in 4,710 histories. Round twenty-three supersedes its rules for ambiguous deliveries.
- [Round twenty-three](research/penf_snap_integration/PLAN.md#round-twenty-three-digest-changes) applies [C1–C5](research/penf_snap_integration/CONTROLLER.md#shared-input-clock) to both input adapters. The oracles check 112,048 anomalies and 129,760 later releases. Recovery requires fresh manual clearance.
- The [round twenty-three triage](research/penf_snap_integration/CONTRACT-ORACLE.md) resolved 5,333 differences per adapter by correcting the independent oracle.
- [PEN-F lock ownership](research/penf_snap_integration/CONTROLLER.md#lock-inputs-in-the-proposed-setup-menu) distinguishes menu navigation from stock lock cleanup. Physical routing remains open.
- [Live View overlays and refresh](research/penf_snap_focus/RENDERING.md) cover panel selection, the focus icon and magnification text in bounded emulation.
- The [storage survey](research/penf_snap_focus/STORAGE.md) could not establish exclusive use of Mode key `0x83b4`.
- [Calibration loading](research/penf_snap_focus/calibration_loading/README.md) shows stock access to Mode key `0x83b4` and a runtime SD read request whose reported size can exceed its buffer.
- [Round 60](research/penf_snap_integration/ROUND-60.md) measures 5,216 aligned bytes for two synthetic BIN records with SD option A. Another 1,608 bytes remain estimates. No placement is qualified.
- [Round 63](research/penf_snap_integration/ROUND-63.md) binds only the stock file client. 22 adapter names stay unbound and unpriced. The margin is not proven.
- [Round 64](research/penf_snap_integration/ROUND-64.md) makes the notice paint read-only and stages the reader buffer, measuring 5,272 bytes with 1,568 still estimated and a +392 overall margin. The 22 external adapters stay unpriced and the margin is not proven.
- [Round 65](research/penf_snap_integration/ROUND-65.md) triages the nine not-found names into 2 Snap-side and 7 blocked. Neither Snap-side name has a closed contract yet, so nothing was measured; the margin is unchanged at +392 and still not proven.
- [Round 66](research/penf_snap_integration/ROUND-66.md) writes the closed state contract for the two Snap-side names. `need_withdraw_and_forget` has a measurable core in `Locks.reject`; `need_observation` has none and stays blocked on the controller-event sink. Nothing measured; the margin is unchanged at +392 and still not proven.
- [Round 67](research/penf_snap_integration/ROUND-67.md) attempts to measure the `Locks.reject` core and stops: a bounded packed encoding of the held table and focus_keys is not implied by the model or by any measured packed region, so measuring would invent a layout. Nothing measured; the margin is unchanged at +392 and still not proven.
- [Round 68](research/penf_snap_integration/ROUND-68.md) encodes the real measured 2026-12-27 BIN tables for the 17 mm (all seven distances) and 14 mm (three near distances plus a documented hyperfocal collapse of the far distances). The two-lens table is 104 bytes with no byte moved; the margin stays +392 and is still not proven.
- [Round 69](research/penf_snap_integration/ROUND-69.md) encodes the measured 2026-12-27 Olympus 25 mm f/1.8 table as a single-lens SD profile (SNAP TEST), 60 bytes, across all seven distances with no far collapse. BIN promotion is deferred; a third BIN record would still fit at +348. The margin stays +392 and is still not proven.
- [Round 70](research/penf_snap_integration/ROUND-70.md) adds an offline BIN/SD lens-roster tool (`lens_roster.py`: list, size, swap) and a non-technical lens-profile guide. No bytes measured; the margin stays +392 and is still not proven.
- [SF-013](research/penf_snap_focus/SF-013.md) gives the honest lens-drive gap map: focus is commanded by A3 distance, the measured step is confirmation only, and actual motion remains a phase-4 physical blocker.
- The [offline CI guide](docs/tooling/OFFLINE_CHECKS.md) lists reproducible checks without private inputs and separates local browser layout tests.

## Initial upstream review
Sources: README.md, REPRODUCING.md, docs/README.md, tools/README.md, docs/boot/pen-f/RECOVERY.md.
Stock input: OLY_E_122_3101_0000_0000.BIN; SHA-256 77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c. Main payload SHA-256 a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4; CPU base 0x60021020.
Upstream documents GNU MN103 disassembly/emulation and optional IDA. No dedicated focus-engine map in the reviewed topic index. Candidate leads (not confirmed focus routines): docs/boot/pen-f/INPUTS.md, docs/features/pen-f/APERTURE_RING.md, tools/penf_aperture_ring_probe.py, tools/penf_capture_readiness_probe.py.
Next: trace manual focus input to dispatch, inspect lens packet handling, distinguish aperture and focus operations, record address/preimage/caller/arguments/evidence for each candidate. Determine whether native distance mapping exists before considering calibration.
Recovery: upstream reports specific successful restores, not independent immutable recovery. No physical tests or binary analysis performed in this initial review. No focus addresses verified.
