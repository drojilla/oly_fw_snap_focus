# PEN-F 3101 companion source inventory

The paths below are relative to [research/penf_snap_focus](../penf_snap_focus/).
The comparison uses the local tracking ref `origin/research/focus-engine`
at `c0195815b28f365e7af2f94fa916e9a846f786f6`. No remote lookup is
needed. The inventory describes source dependencies, without importing or
staging any of them.

## Origin and scope

The 17 Python modules and 11 test files listed below were already present in
the local focus research worktree. They appear in all three local review
snapshots, including `a29f0c7`, `a37b969` and
`b11a291a56c8aa25839cce20fd461dd4842f3ebb`. The latter captures the
pre-change tree for this review. The references establish local provenance.
Individual authorship and third-party redistribution rights remain unverified.
Only the [HTML page](../../docs/focus/pen-f/prototype/index.html) was
copied from `research/snap-ui`. Its source and hash are recorded in the
[UI provenance](README.md#ui-source-and-provenance).

### 12 absent modules in the integration import graph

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

### Five other absent modules used by the focus tools

| File | Local purpose |
| --- | --- |
| `analyze_focus_measurements.py` | Optical image and trace analysis |
| `focus_audit.py` | Preset windows and exposure coverage |
| `focus_replay.py` | Timed controller replay |
| `focus_trace.py` | Event log parsing and per-exposure snapshots |
| `deferred_switches/probe.py` | Separate 291-case deferred switch comparison |

### Supporting files and already tracked revisions

The 11 absent Python tests are `test_d1_evidence.py`, `test_d1_queue.py`,
`test_focus_audit.py`, `test_focus_measurements.py`, `test_focus_timers.py`,
`test_focus_timing.py`, `test_focus_trace.py`, `test_focus_workflow.py`,
`test_snap_focus_session.py`, `test_wait_evidence.py` and
`deferred_switches/test_evidence.py`.

The same comparison also finds six **already tracked** implementation modules
with local revisions. They are `check_focus_callbacks.py`, `check_focus_native.py`,
`check_focus_status.py`, `snap_focus_calibration.py`, `snap_focus_controller.py`
and `snap_focus_model.py`. The runner `run_focus_checks.sh` and the tracked
tests `test_focus_landmarks.py`, `test_snap_focus_calibration.py`,
`test_snap_focus_controller.py`, `test_snap_focus_model.py` and
`test_snap_focus_ui.py` also have local changes. Publishing just the page cannot reproduce
a checkout with different code or saved evidence. The [integration manifest](integration-evidence.json)
pins the integration sources, model and selected native probe inputs.

The CSV templates and synthetic example are `focus-events.csv`,
`focus-timed-events.csv`, `optical-observations.csv` and
`synthetic-timed-events.csv`. The separate evidence record
`deferred_switches/evidence.json` is absent from the tracking ref.
`focus-native-results.json` and `focus-preimages.json` have different tracked
revisions. These data files require their own provenance review.

## Licence boundaries

The [project policy](../../RIGHTS-AND-PROVENANCE.md) and
[contribution terms](../../CONTRIBUTING.md) specify [Apache-2.0](../../LICENSE)
for original project code, documentation and research metadata. That is the
default for the original portions of each listed Python file. No separate
licence notice was found in these files. The snapshots alone do not establish
a separate licence for unpublished material.

The probes use PEN-F 3101 research observations, including firmware-specific
addresses. The default grant covers only the contributors' own rights.
Vendor firmware, extracted content, dumps and proprietary disassembly have
no redistribution grant from this project. None is requested for publication.
The GNU runner, strict patch and simulator preparation script have separate
GPL-3.0-or-later terms and are outside the 17 modules. The locally built
simulator and stock input image are external inputs.

## Reproduce the inventory locally

```sh
git diff --name-status c0195815b28f365e7af2f94fa916e9a846f786f6 refs/audit/focus-engine-snapshot-3 -- research/penf_snap_focus
git ls-files --others --exclude-standard -- research/penf_snap_focus
git grep -n -E '^(from|import) (check_focus_|snap_focus_|focus_)' refs/audit/focus-engine-snapshot-3 -- 'research/penf_snap_integration/*.py' 'research/penf_snap_focus/*.py'
```

The snapshot ref is local to the review workspace. A change in the tracking
ref or the index can change the pending list.
