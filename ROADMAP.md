# Snap Focus roadmap

**Offline checks complete for PEN-F E122 3.1 build 3101.** The
[status report](research/penf_snap_focus/SNAP-FOCUS-STATUS.md) separates
the simulated controller and displays from the open camera tests.
No preset has optical acceptance. No Snap firmware has been built.

- [x] Fork and research branch created.
- [x] SF-004: Run input-free upstream checks, obtain exact stock input and reproduce HSL build offline.
- [x] SF-005: Trace [ring events and MF queue](research/penf_snap_focus/SF-005.md) offline.
- [ ] Confirm the [physical clutch mapping and lens loss signals](research/penf_snap_focus/clutch_source/README.md) across removal and remount.
- [x] SF-006: Identify [A3 positioning and lens transport](research/penf_snap_focus/SF-006.md) in stock code.
- [x] SF-007: Establish whether focus distance or position feedback exists. See [offline findings](research/penf_snap_focus/SF-007.md).
- [x] SF-008: Exercise the [provisional positioning contract](research/penf_snap_focus/SF-008.md) with modeled inputs.
- [x] SF-013: [Lens-drive gap map](research/penf_snap_focus/SF-013.md) — the measured step is not directly commandable (command is A3 distance in 5 mm units); motion, independent stop, pulse-to-distance calibration and the EXIF-step identity stay NEEDS-PHYSICAL.
- [x] SF-009: Build the [offline controller and calibration model](research/penf_snap_focus/SF-009.md) for the M.Zuiko Digital 17 mm f/1.8.
- [x] Compare [Snap readiness and restart](research/penf_snap_integration/readiness/PLAN.md) across the desktop models and the isolated GNU controller.
- [x] Verify [missing sequence handling and setup lock ownership](research/penf_snap_integration/PLAN.md#round-nineteen-digest-changes) offline, including immediate reuse of the next real ID.
- [x] Check [setup dials, AFL before selection, callback ID zero and stock retries after withdrawal](research/penf_snap_integration/PLAN.md#round-twenty-digest-changes) offline.
- [x] Compare [all translated inputs and dial ownership](research/penf_snap_integration/PLAN.md#round-twenty-one-digest-changes) on both adapters and check terminal rejection of zero-ID callbacks on GNU MN10300.
- [x] Apply [one strict input contract](research/penf_snap_integration/PLAN.md#round-twenty-three-digest-changes) to both adapters. Compare button and lock ownership against independent oracles at every step.
- [x] Compare [round twenty-three input handling](research/penf_snap_integration/CONTRACT-ORACLE.md) with the independent oracle across 168,458 steps per host adapter.
- [ ] Verify physical input order, press identifiers and stock handling of a release whose down was consumed by Snap.
- [x] SF-010: Validate bounded native probes, failure paths and candidate preimages. See [offline validation](research/penf_snap_focus/SF-010.md).
- [x] Verify [round seven offline controls](research/penf_snap_focus/ROUND-7.md) and preserve the separate SF-012 physical acceptance gate.
- [x] Check [round eight remount and mode indications](research/penf_snap_integration/CONTROLLER.md#remount-and-mode-indications) and [round nine MF lock handling](research/penf_snap_integration/CONTROLLER.md#mf-lock-inputs-and-reconciliation) offline.
- [x] Compare both virtual adapters with an [independent lock oracle](research/penf_snap_integration/PLAN.md#round-fourteen-digest-changes) across conflicting assignments, ambiguous releases and overlapping keys.
- [x] Compare [lock recovery](research/penf_snap_integration/PLAN.md#backlog-digest-changes) in photo, video, setup and pending mode changes offline.
- [x] Run [offline CI checks](docs/tooling/OFFLINE_CHECKS.md) for models, saved evidence and local documentation links.
- [x] SF-011: Design UI and persistence without interfering with HSL. See [offline UI and persistence](research/penf_snap_focus/SF-011.md).
- [x] Check the [agreed Snap mockup](docs/focus/pen-f/prototype/snap-flow.html) at [three viewport widths in Chromium](research/penf_snap_integration/ROUND-59.md).
- [ ] Qualify [Snap preference storage](research/penf_snap_focus/STORAGE.md) across power cycles, C1–C4, resets and updates.
- [ ] Identify the still-photo handler for [Fn releases after wake or restart](research/penf_snap_focus/fn_release/README.md).
- [ ] Establish the [input sequence source](research/penf_snap_integration/CONTROLLER.md#input-counter-and-sleep), width, reset points and deferred delivery across sleep and restart on PEN-F 3101.
- [ ] Establish [focus ownership through exposure](research/penf_snap_integration/coexistence_stock/README.md) across shutter, AEL/AFL and mode changes.
- [ ] Establish whether [the 3101 AEL/AFL handler runs with a menu open](research/penf_snap_focus/physical/TEST-PLAN.md#what-would-close-each-open-question), including a press held across OK and any deferred work.
- [ ] Identify a reliable [stock focus reconciliation signal](research/penf_snap_integration/CONTROLLER.md#clearing-site-audit) on PEN-F 3101 after a missed release or sleep.
- [ ] Check both [English lock notices](research/penf_snap_integration/afl_assignments/NOTICE.md) on LCD and EVF after menu language changes. Verify [stock glyph reuse](research/penf_snap_integration/code_space/README.md#owner-language-policy-of-2026-12-22), clipping and fallback icon legibility.
- [ ] Check the [dedicated SNAP label](research/penf_snap_focus/RENDERING.md#open-physical-checks) on the physical LCD and EVF across panel changes, MF assist, INFO layouts and idle expiry.
- [ ] Verify [physical button assignments](research/penf_snap_integration/afl_assignments/README.md), hold and toggle behaviour, profile changes during a press and exposure retention on PEN-F 3101.
- [ ] Verify [Fn assignment changes](research/penf_snap_integration/afl_assignments/README.md#changing-an-fn-assignment) and focus cleanup across photo and video modes on PEN-F 3101.
- [ ] Qualify [Snap on stock 3101](research/penf_snap_integration/variants/README.md) and its matching stock restore. No combined HSL variant is planned.
- [ ] SF-012 starts with [phase 2](research/penf_snap_focus/physical/PHASE2-SHELL-OPEN-CLOSE.md) before phases 0 and 1. Verify exit without commands. Keep the [manual reference series](research/penf_snap_focus/physical/TEST-PLAN.md#phase-0--make-a-manual-reference-series) and [printable A4 charts](research/penf_snap_focus/physical/focus_chart.py) separate. Stop after photo review. Require approval and risk review per action.
- [ ] Obtain a [firsthand camera report](CONTRIBUTING.md#hardware-testing-for-firmware-patches) before any release.

## Per-lens calibration before the second lens

The first-generation M.Zuiko Digital 17 mm f/1.8 comes first for BIN
acceptance. The owner chose the Lumix 14 mm II first for the separate
[diagnostic proposals](research/penf_snap_focus/physical/TEST-PLAN.md).
Each built-in (BIN) profile requires its own calibration and acceptance on camera.

- [x] Compare persistent settings with runtime SD loading. Stock uses Mode key `0x83b4`. The SD path still needs proof of the actual copy length.
- [x] Study [stock code space](research/penf_snap_integration/code_space/README.md) for Snap without HSL.
- [x] Measure the [detached MN10300 profile and UI routines](research/penf_snap_integration/ROUND-60.md) and compare their decisions with Python.
- [x] Classify the [round 60 external names](research/penf_snap_integration/ROUND-63.md) against stock 3101: 1 resolved, 13 candidates, 9 not found.
- [x] Measure the [Snap-side native pieces](research/penf_snap_integration/ROUND-64.md) that need no stock contract (notice read-only paint, reader staging): 5,272 measured bytes, +392 overall, margin still not proven.
- [x] Triage the [nine not-found names](research/penf_snap_integration/ROUND-65.md): 2 Snap-side (withdraw/observation), 7 blocked. No new bytes; +392 overall, still not proven.
- [x] Define the [closed state contracts](research/penf_snap_integration/ROUND-66.md) for the two Snap-side names: `need_withdraw_and_forget` has a measurable core (`Locks.reject`), `need_observation` stays blocked on the controller event. No new bytes; +392 overall, still not proven.
- [x] Attempt the [`Locks.reject` measurement](research/penf_snap_integration/ROUND-67.md) and stop: the held/focus_keys lock-state layout is not implied by the model, so measuring would invent one. No new bytes; +392 overall, still not proven.
- [x] Encode the [measured BIN tables](research/penf_snap_integration/ROUND-68.md) for the 17 mm and 14 mm (far distances collapsed to one hyperfocal step): 104 bytes, +392 overall unchanged, still not proven.
- [x] Encode the [measured 25 mm table](research/penf_snap_integration/ROUND-69.md) as a single-lens SD profile (SNAP TEST): 60 bytes, all seven distances, no far collapse. BIN promotion deferred (third record still fits at +348); +392 overall unchanged, still not proven.
- [x] Add an offline [BIN/SD lens-roster tool](research/penf_snap_integration/ROUND-70.md) (`lens_roster.py`: list, size, swap) and a non-technical lens-profile guide. No new bytes; +392 overall unchanged, still not proven.
- [ ] Qualify stock section ownership, remaining adapter sizes, guards, stack and volatile RAM before placement.
- [ ] Qualify [SD calibration staging](research/penf_snap_focus/calibration_loading/README.md) for later lenses, including identity, CRC, transfer length, card changes and code space.
- [ ] For v2, restore SD profile signature verification if a suitable stock verifier is found or enough code space becomes available. [Snap v1](research/penf_snap_integration/PLAN.md#round-forty-four-digest-changes) assumes the owner's card and detects accidental corruption only.

## Additional lenses after the 17 mm passes on camera

The owner decided on 2026-12-21 to extend Snap Focus **one lens at a time**,
only after the first-generation 17 mm f/1.8 passes [physical acceptance](research/penf_snap_focus/physical/TEST-PLAN.md#what-would-close-each-open-question)
on the PEN-F 3101. For each lens, verify its identity, calibrate each
preset independently and define how manual focus takes over without an
MF clutch. Measure mechanical limits and settling time. Check that
position queries return fresh samples without moving the lens.

On 2026-12-23 the owner chose **two BIN profiles** by default, the
first-generation 17 mm and the Lumix below. The experimental SD file
holds up to four profiles (**SNAP TEST**). Review the other lenses in order.

- [ ] Panasonic Lumix G 14 mm f/2.5 II (H-H014A) for the second BIN slot. Check whether it uses the same lens protocol paths as the 17 mm.
- [ ] M.Zuiko Digital 25 mm f/1.8 on SD. If the Lumix encounters problems in testing, the 25 mm takes its BIN slot after independent acceptance.

The [two-record layout with SD option A](research/penf_snap_integration/code_space/README.md#one-to-four-built-in-lenses)
leaves 600 bytes in section 1 before the remaining estimates and 48
after them. Section 5 has only 16 bytes after estimates. The release
margin remains unknown. If section 1 rules out two profiles, keep only
the 17 mm in the BIN. Removing a record saves 44 bytes in section 1
alone.

The owner dropped the M.Zuiko Digital 45 mm f/1.8 from the BIN roadmap
because a short telephoto on Micro Four Thirds does not suit their snap
shooting. Like any lens outside the BIN roadmap, the 45 mm could only
be tried with an experimental SD profile (**SNAP TEST**).

Reserve any future BIN expansion for wide and normal primes, including
a 12 mm, newer 17 mm and 25 mm versions and f/2.8 primes in that range.
The owner has yet to set their order.

## Phase 2

- [ ] Lens profile guide and tool. List BIN lenses, build your own BIN with your lenses and use SD to try a lens. The [data-only preview](research/penf_snap_focus/calibration_loading/README.md#bin-table-preview) covers listing and editing table definitions. Firmware generation remains future work.
- [ ] Only when the project is complete, publish interactive user guides in English, Spanish and Japanese with an in-page language selector and English as the default.

## Later features

Full Press Snap and automatic depth-of-field priority are later milestones. No E-P5 support in initial scope.
