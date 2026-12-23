# PEN-F 3101 companion source inventory

This branch includes the 18 companion modules, 11 companion tests, four
CSV files and four evidence files used by the PEN-F E122 3.1 build 3101
research. The paths below are relative to
[research/penf_snap_focus](../penf_snap_focus/).

## Origin and scope

The Python sources and tests originated in the project's offline focus
research workspace. They implement a synthetic lens session, measurement
tools and bounded probes that read a separately supplied stock image.
The [historical HTML prototype](../../docs/focus/pen-f/prototype/index.html) came from
`research/snap-ui`. Its [provenance](README.md#ui-source-and-provenance)
records the source commit and SHA-256.

### 12 modules in the integration import graph

| File | Local purpose | Import path |
| --- | --- | --- |
| `snap_focus_session.py` | Synthetic session, switch clearance, assigned keys and notices | Directly from routing, including Python-only verification |
| `check_focus_a3.py` | Bounded A3 result and retry probes | Direct native integration import |
| `check_focus_display.py` | Key translation and Live View observations | Direct native integration import |
| `check_focus_signals.py` | Switch and queue observations | Direct native integration import |
| `check_focus_transport.py` | Transfer, interrupt and queue probes | Direct native integration import |
| `check_focus_cross_cpu.py` | Modeled cross-CPU timer delivery | Indirect via expiry |
| `check_focus_expiry.py` | D1 expiry and receive ordering | Indirect via the native probe suite |
| `check_focus_pending.py` | Pending transfer and callback cases | Indirect via the native probe suite |
| `check_focus_queue.py` | Queue ordering and capacity | Indirect via the native probe suite |
| `check_focus_stop.py` | Two stock stop loops | Indirect via the native probe suite |
| `check_focus_timers.py` | Timer registration, cancellation and reuse | Indirect via the native probe suite |
| `check_focus_wait.py` | Wait services and notifications | Indirect via the native probe suite |

The import graph includes modules loaded by [check_focus_native.py](../penf_snap_focus/check_focus_native.py)
even when a specific experiment calls only one of its functions.

### Six other modules used by the focus tools

| File | Local purpose |
| --- | --- |
| `analyze_focus_measurements.py` | Optical image and trace analysis |
| `focus_audit.py` | Preset windows and exposure coverage |
| `focus_replay.py` | Timed controller replay |
| `focus_trace.py` | Event log parsing and per-exposure snapshots |
| `deferred_switches/probe.py` | Separate 291-case deferred switch comparison |
| `phase4_arguments.py` | Four additional diagnostic parser and A3 conversion cases |

### Tests and related sources

The 11 companion tests are `test_d1_evidence.py`, `test_d1_queue.py`,
`test_focus_audit.py`, `test_focus_measurements.py`, `test_focus_timers.py`,
`test_focus_timing.py`, `test_focus_trace.py`, `test_focus_workflow.py`,
`test_snap_focus_session.py`, `test_wait_evidence.py` and
`deferred_switches/test_evidence.py`.

The companion modules work with `check_focus_callbacks.py`, `check_focus_native.py`,
`check_focus_status.py`, `snap_focus_calibration.py`, `snap_focus_controller.py`
and `snap_focus_model.py`. The [runner](../penf_snap_focus/run_focus_checks.sh)
also runs `test_focus_landmarks.py`, `test_probe_controls.py`, `test_snap_focus_calibration.py`,
`test_snap_focus_controller.py`, `test_snap_focus_model.py` and
`test_snap_focus_ui.py`. The [integration checks](README.md#checks) link
to the current manifest selected by [`verify.BASELINE`](verify.py).
It pins the integration sources, model and selected native probes by hash.

The additional [preimage coverage audit](../penf_snap_focus/audit_focus_windows.py)
checks both native suites and reports the requested image ranges outside
the selected preimages. It requires the complete deferred supplement.

### Data and provenance

| File | Contents |
| --- | --- |
| [focus-events.csv](../penf_snap_focus/focus-events.csv) | Empty event log template |
| [focus-timed-events.csv](../penf_snap_focus/focus-timed-events.csv) | Empty timed log template |
| [optical-observations.csv](../penf_snap_focus/optical-observations.csv) | Empty exposure manifest |
| [synthetic-timed-events.csv](../penf_snap_focus/synthetic-timed-events.csv) | Twelve synthetic events covering a retry, a late reply and a cancellation |
| [focus-native-results.json](../penf_snap_focus/focus-native-results.json) | 1,105 bounded GNU MN10300 cases with input hashes, modeled registers, synthetic buffers and observations |
| [phase4-arguments.json](../penf_snap_focus/phase4-arguments.json) | Four additional diagnostic arguments from the [bounded parser replay](../penf_snap_focus/phase4_arguments.py) |
| [focus-preimages.json](../penf_snap_focus/focus-preimages.json) | Names, address ranges and SHA-256 digests for 130 stock windows |
| [deferred_switches/evidence.json](../penf_snap_focus/deferred_switches/evidence.json) | 291 supplemental cases with modeled switch and timer outcomes and 15 window hashes |

The [main report](../penf_snap_focus/SF-010.md#reproduction) and
[switch supplement](../penf_snap_focus/deferred_switches/README.md#reproduce)
document the input hashes and comparison commands. These results describe
bounded emulation with synthetic state. Physical lens behavior remains open.

## Licence boundaries

The [project policy](../../RIGHTS-AND-PROVENANCE.md) and
[contribution terms](../../CONTRIBUTING.md) specify [Apache-2.0](../../LICENSE)
for original project code, documentation and research metadata. That is the
default for the original portions of each listed Python file. No separate
licence notice was found in these files. Individual authorship and any
third-party rights remain unverified.

The probes use PEN-F 3101 research observations, including firmware-specific
addresses. The default grant covers only the contributors' own rights.
Vendor firmware, extracted content, dumps and proprietary disassembly have
no redistribution grant from this project and are excluded from this inventory.
The GNU runner, strict patch and simulator preparation script have separate
GPL-3.0-or-later terms and are outside the 18 modules. The locally built
simulator and stock input image are external inputs.

## Verify a clean checkout

Run from the repository root with Python and Node.js. Install Pillow to
include the optical image tests. Both commands use the checked-in records
without a firmware image, built simulator, camera or external Git reference.

```sh
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 research/penf_snap_integration/verify.py
```

Use `git ls-files -- research/penf_snap_focus` to inspect the tracked files.
See [integration checks](README.md#checks) for the additional inputs used
by the native modes.
