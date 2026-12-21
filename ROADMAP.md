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
- [ ] Establish safe travel limits, independent stop and fresh position feedback on the first-generation 17 mm f/1.8.
- [x] SF-009: Build the [offline controller and calibration model](research/penf_snap_focus/SF-009.md) for the M.Zuiko Digital 17 mm f/1.8.
- [x] SF-010: Validate bounded native probes, failure paths and candidate preimages. See [offline validation](research/penf_snap_focus/SF-010.md).
- [x] Verify [round seven offline controls](research/penf_snap_focus/ROUND-7.md) and preserve the separate SF-012 physical acceptance gate.
- [x] Check [round eight remount and mode indications](research/penf_snap_integration/CONTROLLER.md#remount-and-mode-indications) and [round nine MF lock handling](research/penf_snap_integration/CONTROLLER.md#mf-lock-inputs-and-reconciliation) offline.
- [x] Run [offline CI checks](docs/tooling/OFFLINE_CHECKS.md) for models, saved evidence and local documentation links.
- [x] SF-011: Design UI and persistence without interfering with HSL. See [offline UI and persistence](research/penf_snap_focus/SF-011.md).
- [ ] Qualify [Snap preference storage](research/penf_snap_focus/STORAGE.md) across power cycles, C1–C4, resets and updates.
- [ ] Identify the still-photo handler for [Fn releases after wake or restart](research/penf_snap_focus/fn_release/README.md).
- [ ] Establish [focus ownership through exposure](research/penf_snap_integration/coexistence_stock/README.md) across shutter, AEL/AFL and mode changes.
- [ ] Translate both [lock notices](research/penf_snap_integration/afl_assignments/NOTICE.md) for the other 33 menu languages and review glyphs and icon comprehension.
- [ ] Check the [dedicated SNAP label](research/penf_snap_focus/RENDERING.md#open-physical-checks) on the physical LCD and EVF across panel changes, MF assist, INFO layouts and idle expiry.
- [ ] Verify [physical button assignments](research/penf_snap_integration/afl_assignments/README.md), hold and toggle behaviour, profile changes during a press and exposure retention on PEN-F 3101.
- [ ] Qualify [Snap on stock 3101](research/penf_snap_integration/variants/README.md) first, including its matching stock restore. Defer combined HSL testing.
- [ ] SF-012: Start with the [stock manual reference series](research/penf_snap_focus/physical/TEST-PLAN.md) and [printable A4 charts](research/penf_snap_focus/physical/focus_chart.py). Stop after photo review. Each later phase needs separate approval and risk review.
- [ ] Obtain a [firsthand camera report](CONTRIBUTING.md#hardware-testing-for-firmware-patches) before any release.

## Per-lens calibration before the second lens

The planned 17 mm version keeps its calibration table inside the firmware.

- [ ] Research how to load calibration for each lens without rebuilding firmware. Compare two options.
  - Persistent settings storage would require proof of exclusive use by Snap. The [Mode key `0x83b4` candidate](research/penf_snap_focus/STORAGE.md#evidence-still-needed) still has an unknown owner.
  - A calibration file on the SD card would need a verified runtime read path. Only the [updater's SD reads](docs/boot/pen-f/RECOVERY.md#sd-file-selection-and-service) have been traced for this study.

## Additional lenses after the 17 mm passes on camera

The owner decided on 2026-12-21 to extend Snap Focus **one lens at a time**,
only after the first-generation 17 mm f/1.8 passes [physical acceptance](research/penf_snap_focus/physical/TEST-PLAN.md#what-would-close-each-open-question)
on the PEN-F 3101. For each lens, verify its identity, calibrate each
preset independently and define how manual focus takes over without an
MF clutch. Measure mechanical limits and settling time. Check that
position queries return fresh samples without moving the lens.

- [ ] M.Zuiko Digital 45 mm f/1.8
- [ ] M.Zuiko Digital 25 mm f/1.8
- [ ] Panasonic Lumix G 14 mm f/2.5. Also establish that it uses the same lens protocol paths as the 17 mm.

## Later features

Full Press Snap and automatic depth-of-field priority are later milestones. No E-P5 support in initial scope.
