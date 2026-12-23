# PEN-F 3101 pulse limits and overlapping presets

Olympus PEN-F E122 stock 3.1 build 3101, starting at `1038cbd`.
The [integration record](integration-r47.json) and [readiness replay](readiness/coverage.json)
use synthetic calibration rows. The [previous record](integration-r46.json)
remains available for comparison.

## Effective pulse limit

[SF-005](../penf_snap_focus/SF-005.md#what-can-trigger-a-ring-event)
reports no ring dispatch for 99 through 101 around a reference of 100,
with dispatch at 98 and 102 in the bounded stock replay. We use that
one-pulse allowance as a conservative offline minimum. This observation
leaves physical jitter and optical accuracy unknown. The [A3 field](../penf_snap_focus/SF-006.md#lens-focus-diagnostic-arguments)
uses 5 mm units and supplies no conversion to lens pulses.

Keep the measured deviation, including zero. For valid inputs use
`max(1, min(requested, observed_deviation))`. With only a row limit,
apply the same minimum to it. An explicit zero also gets the minimum.
The [controller](CONTROLLER.md), session, reference, GNU routine and
[readiness oracle](readiness/oracle.py) check the selected preset.
Missing evidence still prevents Ready. [Comparison, replay and audit](../penf_snap_focus/OPTICAL-ANALYSIS.md#replay-against-a-baseline)
agree at nominal 100 and caller limit 4. Deviation zero accepts 99
and 101. Deviation one rejects 103. The [historical page](../../docs/focus/pen-f/prototype/index.html)
accepts a one-pulse retry. The strip already shows the same visible outcomes.

## Overlapping distances

On 2026-12-23 the owner accepted touching and overlapping pulse windows
for the same lens. The [file model](../penf_snap_focus/calibration_loading/calibration_file.py)
encodes distance by fixed slot, infinity last. Explicit profiles must
use strictly increasing distances. Duplicate or reversed distances and
out-of-range rows fail closed. A malformed matching SD row still vetoes
BIN. Pulse values need no ordering across distances.

The synthetic 17 mm profile works from SD and BIN. At 5 m it accepts
410 ± 6 and at infinity 414 ± 5. A report of 417 is outside the 5 m
window and inside the infinity window. Both entries survive loading
and the matching SD mask is `0x60`. Across [75 files](../penf_snap_focus/calibration_loading/file_cases.py)
and seven distances the replay yields 195 Ready, 301 Unsupported and
29 Unavailable. The [134 row checks](readiness/PLAN.md#round-forty-seven)
give 46 Ready and 88 Out of tolerance results.

File parsing runs on the host. The isolated GNU routine receives the
modelled mask and selected START fields. A native SD reader and byte
parser remain unimplemented. The [space study](code_space/README.md)
retains the estimated parser allowance. The controller grew from 2,510
to 2,526 bytes with the same 80-byte event and 108-byte state. The inline
copy uses 1,825 bytes, aligned to 1,828, leaving 60 bytes in section 8.
The small BIN and SD option A estimates leave 1,452 and 448 bytes
respectively. Both large estimates exceed capacity. No space is qualified.

## Regression evidence

Only `guarded_preferences` changed among the [native regression](COEXISTENCE.md)
digests. In 50 of 57 returned states the tolerance now reads one.
The snapshot of all nine synthetic banks stayed identical, SHA-256
`4a90ea3486e852ae4039dde47cd4183cf16f374c705827a856816936c3f20fa6`.
The following check reproduces the previous digest by changing only
copies of those returned states after execution.

```sh
(cd research/penf_snap_integration && python3 -B - <<'PY'
from dataclasses import replace
import json
from unittest.mock import patch
from evidence import HERE, digest, summary, verify_engine
from coexist import bank_fixture
import isolation

verify_engine()
states = []
check = isolation.check_return
def capture(result):
    states.append(check(result))
    return states[-1]

banks = b"".join(bank_fixture(n) for n in range(9))
with patch.object(isolation, "check_return", capture):
    after, rows = isolation.protected_preferences(banks)
assert after == banks
prior = [(seq, status, digest(replace(s, tolerance=0).pack()), bank)
         for s, (seq, status, _, bank) in zip(states, rows, strict=True)]
for n, records in ((46, prior), (47, rows)):
    saved = json.loads((HERE / f"integration-r{n}.json").read_bytes())
    assert summary(records) == saved["native"]["regressions"]["guarded_preferences"]
print(len(rows), sum(s.tolerance == 1 for s in states), digest(banks))
PY
)
```

## Verification

| Check | Coverage |
| --- | --- |
| Focus | 312 main tests and 56 supplementary tests. Without Pillow, 39 image tests skip. |
| Integration | 260 tests with GNU. Without GNU, one skips. |
| Input contract | 77,336 histories and 332,600 steps per host adapter, zero differences |
| Readiness | 5,995 histories and 63,286 events per path across five implementations, 605,495 additional inputs per host |
| GNU readiness | 9,564 distinct calls, 613 body histories and 8,032 host inputs |
| Controller | 685 scenarios, 9,262 events, 2,692 routing cases and 140 transport records |
| Compact controllers | 35,461 events and 5,441 distinct GNU inputs each for inline and table copies |
| Desktop display | 64 embedded frames and 148 integration frames. Chromium checked 296 LCD/EVF views at each of 320, 420 and 820 px. |
| Stock regression | 788 integration checks, 1,105 bounded focus cases, 291 deferred switch cases and 192 additional queue rotations |

The [published counts check](../../tools/check_snap_counts.py) runs in
[offline CI](../../docs/tooling/OFFLINE_CHECKS.md). It checks the four
current summaries against discovery, generated histories, the active
integration baseline and pinned readiness and size records.

## Reproduction

Use Python 3.12 with Pillow, Node.js and the [pinned local inputs](readiness/PLAN.md#coverage-and-reproduction).
Run from the repository root with Chrome Headless Shell in `CHROME`
for the optional layout test.

```sh
focus=research/penf_snap_focus
lab=research/penf_snap_integration
python3 -B -S tests/test_build_mn103_emulator.py
python3 -B -S "$focus/physical/test_focus_chart.py"
python3 -B docs/focus/pen-f/prototype/replay.py "$focus"
sh "$focus/run_focus_checks.sh" --offline
python3 -B "$lab/verify.py"
python3 -B "$lab/test_readiness.py" --native
python3 -B "$lab/test_records.py" --native
mkdir -p "$lab/generated"
run=$(mktemp -d "$lab/generated/r47.XXXXXX")
python3 -B "$lab/verify.py" --native --report "$run/integration.json"
cmp "$run/integration.json" "$lab/integration-r47.json"
python3 -B "$focus/calibration_loading/probe.py" --compare
sh "$focus/run_focus_checks.sh" --compare
python3 -B "$lab/code_space/probe.py" --compare
python3 -B -S "$lab/code_space/link_layout.py" --compare
python3 -B -S "$lab/code_space/binutils_check.py" --build toolchains/mn103-binutils-build
python3 -B tools/ci_offline.py
python3 -B "$lab/verify.py" --browser "$CHROME"
```

| Record | SHA-256 |
| --- | --- |
| Integration | `e79e7b19927f2195a6ec86bdda5fc9637af9f6d05260c18172d3cbbc50f3d6c7` |
| Readiness | `ac68297f8a8ec625550541f50fbdd0f5d65b5a2241ed53d333133b30da4ccb27` |
| Calibration loading | `34bc738fc0d1882502df6292f373e75665f1deb73d47a9128c15019c607c2d27` |
| Code space | `873aeacc5c92212152a15bc6d0db98939a61307cb43bb0492c14c6bce6696c95` |
| Linked captures | `464e3b2552cc8c1d2e5b2be7c077e5cb3f468e97c8c54cb25be7f219ed470dbd` |
| Measurement analyzer | `44159f4e58c64e067c1d7ff224b59376ec079d5bcf9de4e2e870ce3b888b0f54` |
| Historical prototype | `4efb3f5826ae1156971404b1b86b1d7c48052212ab9949545487acb7b2ec8974` |
| Strip prototype | `0932bf4a810838ddcf7d5922b0b23344be77b26f5f31f66f435a17157f89b1d6` |

These desktop checks and bounded GNU runs leave physical switch delivery,
position freshness, optical acceptance, on-camera rendering and SD staging
open. No camera access, firmware output or changes to stock or HSL.

## Proposed index entries

The focus README, offline plan, status and readiness plan include the
requested current figures. The following lines are for the coordinator.
In the integration plan replace the current SF-014 row, C1–C5 summary,
count and report lines, and final comparison command. Insert the digest
section before earlier rounds.

```md
<!-- RESEARCH.md -->
- [PEN-F 3101 preset windows](research/penf_snap_integration/ROUND-47.md) documents the one-pulse minimum and selected-distance checks for overlapping SD and BIN presets.

<!-- ROADMAP.md -->
- [x] Verify [zero-deviation calibrations and overlapping presets](research/penf_snap_integration/ROUND-47.md) offline and check published counts in CI.

<!-- research/penf_snap_integration/PLAN.md -->
| 2 | SF-014 | Execute an isolated MN10300 controller on GNU libsim. Compare against the Python model, including failures and session invalidation. | Verified in 685 scenarios (9,262 events), including [remount and mode indications](CONTROLLER.md#remount-and-mode-indications). A separate [ordering test](CONTROLLER.md#interruption-ordering) covers 739 cases (10,329 raw events). |
- The [C1–C5 comparison](CONTRACT-ORACLE.md) checks 77,336 histories and 332,600 steps per adapter, including [overlapping SD presets](#round-forty-seven-digest-changes).
All [312 main focus tests](../penf_snap_focus/README.md#reproduce-the-published-checks)
comes from the [round forty-seven native run](#round-forty-seven-digest-changes).
The [runner](verify.py) discovers 260 local tests. Only the GNU readiness
The [full report](integration-r47.json)
cmp "$out/local-verification.json" research/penf_snap_integration/integration-r47.json

## Round forty-seven digest changes

The [round 47 checks](ROUND-47.md) cover the one-pulse minimum and overlapping distance windows. The [integration record](integration-r47.json) includes a 2,526-byte controller. Only the guarded preference digest changed among native regressions. The nine simulated banks remained intact.
```
