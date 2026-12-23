# PEN-F 3101 BIN row selection and SD validation

Olympus PEN-F E122 stock 3.1 build 3101, starting at `4e78c6b`.
The [round 47 change](ROUND-47.md) applied the SD distance order check
to built-in profiles before checking pulse validity. This could disable
a whole lens even when it had usable BIN rows.

## Mount decisions

The [host selector](../penf_snap_focus/snap_focus_calibration.py) checks
each row's identity, distance, pulse and deviation before counting BIN
duplicates. BIN accepts any row order. Two or more valid rows for a
distance remove that distance, even if they agree. An invalid row
cannot erase a valid one. Ambiguous profile identities still fail closed.

SD retains [whole-record validation](../penf_snap_focus/calibration_loading/README.md#3-hybrid-staging-and-promotion).
For an explicit matching SD profile, distances must increase in preset
order, with infinity last if present. A duplicate, reversal or invalid
row vetoes BIN even below the minimum. The wire format fixes distances
by slot. A valid empty or fully filtered SD record still permits BIN.

The [loading test](../penf_snap_focus/calibration_loading/test_evidence.py)
reproduced seven BIN failures before the fix. Each case now also checks
the same rows as a matching SD profile and a usable BIN in both source
orders. All fourteen SD checks return no source and no rows.

| Input rows in order | BIN distances retained |
| --- | --- |
| Infinity, 5 m, 2 m | 2 m, 5 m and infinity |
| 2 m, 5 m, different valid 2 m | 5 m |
| Three identical 2 m rows, infinity | Infinity |
| Infinity, 5 m, infinity | 5 m |
| Invalid pulse then valid 2 m, or the reverse | 2 m in both orders |
| Invalid deviation then valid 2 m | 2 m |

The [readiness test](test_readiness.py) supplies infinity first, two
valid 0.5 m rows and a negative 1 m pulse followed by a valid one.
The expected mask remains `0x7c` for 1, 2, 3 and 5 m and infinity.
All 67 BIN histories and 67 clean SD histories agree with the
[independent mask and window expectations](readiness/histories.py).
The host resolves rows before ATTACH. The input oracle takes eligible
distances. The reference, readiness oracle and isolated GNU routine
consume a mask and the selected START fields. None parses a second
copy of the profile. No native instruction change was needed.

## Overlapping windows

The owner accepted overlap on 2026-12-23. The [phase plan](../penf_snap_focus/PHASE0-PLAN.md),
[review guide](../penf_snap_focus/physical/READING-RESULTS.md#review-a-preset)
and [proposed nine-preset extension](../penf_snap_focus/PERSISTENCE-AND-PRESETS.md)
now treat `all_windows_disjoint` as information. Judge each repeat
against the selected preset's own window. In the 17 mm example, 5 m
at 410 ± 6 and infinity at 414 ± 5 share pulses 409–416. A fresh 417
can satisfy only the infinity pulse check. Independent optical review,
stop, timing and exposure evidence remain necessary for each distance.

The synthetic [measurement audit](../penf_snap_focus/test_focus_audit.py)
records the overlap on every run below. Across 18 pulses, both repeat
comparisons and all 144 shot checks follow the selected window.

```sh
(cd research/penf_snap_focus && python3 -B -S - <<'CHECK'
from test_focus_audit import series, audit, compare_sessions

limits = {5000: 6, None: 5}
baseline = [series("one", 5000, (404, 410, 410, 416), limit=6),
            series("one", None, (409, 414, 414, 419), limit=5)]
for pulse in range(403, 421):
    groups = baseline + [series("two", mm, (pulse,) * 4) for mm in limits]
    result, = audit(groups, limits)
    assert result["all_windows_disjoint"] is False
    assert result["overlaps"] == [dict(presets_mm=[5000, None], low=409, high=416)]
    records, = compare_sessions(groups, ("one", "two"), limits)["series"]
    rows = [r for r in records["presets"] if r["preset_mm"] in limits]
    inside = [404 <= pulse <= 416, 409 <= pulse <= 419]
    assert [r["within_tolerance"] for r in rows] == inside
    assert [s["in_selected_window"] for s in result["repeat_checks"]] == [
        verdict for verdict in inside for _ in range(4)]
    print(pulse, *inside)
CHECK
)
```

## Exhaustive order check

All 5,040 permutations of seven valid rows yield the same BIN mapping.
Exactly one explicit SD order succeeds. All 120 permutations of five
mixed rows preserve 2 m and infinity in BIN and veto fallback in SD.
Run from the repository root with assertions enabled.

```sh
(cd research/penf_snap_focus && python3 -B -S - <<'PY'
from itertools import permutations
from snap_focus_calibration import Calibration, LensProfile, mount_profile

distances = (300, 500, 1000, 2000, 3000, 5000, None)
rows = tuple(Calibration("L", mm, 100 + i, 1) for i, mm in enumerate(distances))
expected = dict(zip(distances, rows, strict=True))
builtin = LensProfile("L", rows)
for n, order in enumerate(permutations(rows), 1):
    assert mount_profile("L", (LensProfile("L", order),)) == ("BIN", expected)
    sd = LensProfile("L", order, source="SD")
    want = ("SD", expected) if order == rows else (None, {})
    assert mount_profile("L", (builtin, sd)) == want
assert n == 5040
mixed = (rows[-1], rows[3], Calibration("L", 2000, -1, 0),
         rows[1], Calibration("L", 500, 70, 2))
for m, order in enumerate(permutations(mixed), 1):
    assert mount_profile("L", (LensProfile("L", order),)) == (
        "BIN", {None: rows[-1], 2000: rows[3]})
    sd = LensProfile("L", order, source="SD")
    assert mount_profile("L", (sd, builtin)) == (None, {})
assert m == 120
print(n, m)
PY
)
```

## Verification

The [current integration record](integration-r48.json) changes the
calibration, preview and verifier source hashes and the embedded UI
revision and hash relative to [round 47](integration-r47.json).
Only the embedded calibration hash changed in the [historical page](../../docs/focus/pen-f/prototype/index.html).
Its 64 frames and all rendered integration views are unchanged.
The 2,526-byte controller, stock results, HSL hashes and [readiness
record](readiness/coverage.json) are unchanged. The [space study](code_space/evidence.json)
and [linked captures](code_space/linked.json) refresh input and source
hashes only.

| Check | Coverage |
| --- | --- |
| Focus | 312 main tests and 56 supplementary tests |
| Loading | 17 tests including the seven new paired inputs |
| Upstream | 63 default tests and 87 with GNU |
| Integration | 260 tests with GNU. One skips in the input-free run. |
| Readiness | 5,995 histories and 63,286 events on each of five paths. Each host received 605,495 additional inputs. |
| GNU readiness | 9,564 distinct calls. The GNU body also checked 613 histories and 8,032 host inputs. |
| Input contract | 77,336 histories and 332,600 steps per host adapter with zero differences |
| Controller | 685 scenarios, 9,262 events, 2,692 routing cases and 140 transport records |
| Compact controllers | 35,461 events and 5,441 distinct GNU inputs each for inline and table copies |
| Regression | 788 integration checks, 1,105 bounded focus cases, 291 deferred switch cases and 192 additional queue rotations |
| Desktop | 148 integration frames and 296 LCD/EVF views at each of 320, 420 and 820 px |

## Reproduction

Run at repository root with Python 3.12, Pillow, Node.js and the
[pinned stock and GNU inputs](readiness/PLAN.md#coverage-and-reproduction).
For the optional browser check, set `CHROME` to Chrome Headless Shell.

```sh
focus=research/penf_snap_focus
lab=research/penf_snap_integration
python3 -B -S "$focus/calibration_loading/test_evidence.py"
python3 -B docs/focus/pen-f/prototype/replay.py "$focus"
sh "$focus/run_focus_checks.sh" --offline
python3 -B "$lab/verify.py"
python3 -B -S tools/check_snap_counts.py
python3 -B tools/ci_offline.py
python3 -B tools/run_checks.py --native
sh "$focus/run_focus_checks.sh" --compare
python3 -B "$focus/calibration_loading/probe.py" --compare
python3 -B "$lab/test_records.py" --native
mkdir -p "$lab/generated"
run=$(mktemp -d "$lab/generated/r48.XXXXXX")
python3 -B "$lab/verify.py" --native --report "$run/integration.json"
cmp "$run/integration.json" "$lab/integration-r48.json"
python3 -B "$lab/code_space/probe.py" --compare
python3 -B -S "$lab/code_space/link_layout.py" --compare
python3 -B -S "$lab/code_space/binutils_check.py" --build toolchains/mn103-binutils-build
python3 -B "$lab/verify.py" --browser "$CHROME"
```

| Record | SHA-256 |
| --- | --- |
| Integration | `e6a9a1c1a053c2ddf8301f47707a68196cb26508df50f1389bd0c60394f16447` |
| BIN and SD selection | `034f5ea240f30d16ca4975d3a56ea3df8c19ff35224084fe07b8415294caf558` |
| Loading tests | `1c7a3e5e59fca1b460f6fe451cca7c3582d09ccecceb5fe38ae14dfe573c9c05` |
| Readiness tests | `d4380a10eb2c6c716e8f67e4ebd1b02f2a283874271370a9562fb33a54570677` |
| Readiness results | `ac68297f8a8ec625550541f50fbdd0f5d65b5a2241ed53d333133b30da4ccb27` |
| Calibration loading | `34bc738fc0d1882502df6292f373e75665f1deb73d47a9128c15019c607c2d27` |
| Code space | `4804eacad4d50e4335bb5a1d974c5011d29c96badfc680f9ab611206b3125d12` |
| Linked captures | `9a71f11dd3f6e91997fe2b60c3565463145308f90900fe921fbd4594b70d3b3a` |
| Historical prototype | `53d7638d98026ada8530d73d59e2238d511a3d9be95372103aa22cf4eef6f41b` |

These are synthetic host checks and bounded GNU MN10300 executions.
Physical motion, focus at exposure, actual SD loading and on-camera
rendering remain open. No camera access, firmware output or change to
stock or HSL.

## Proposed index entries

The two existing report links in the offline plan and status now point
to round 48. The coordinator can add these entries to the remaining
indexes. In the integration plan replace the current report link and
comparison command, then add the new digest section.

```md
<!-- research/penf_snap_focus/README.md -->
- [Check BIN distance selection and strict SD validation](../penf_snap_integration/ROUND-48.md)

<!-- RESEARCH.md -->
- [PEN-F 3101 profile selection](research/penf_snap_integration/ROUND-48.md) preserves valid BIN distances in every row order and rejects malformed matching SD profiles.

<!-- ROADMAP.md -->
- [x] Verify [BIN duplicate handling and SD rejection](research/penf_snap_integration/ROUND-48.md) offline and align the physical review guidance on overlapping windows.

<!-- research/penf_snap_integration/PLAN.md -->
The [full report](integration-r48.json)
cmp "$out/local-verification.json" research/penf_snap_integration/integration-r48.json

## Round forty-eight digest changes

The [round 48 checks](ROUND-48.md) verify order-independent BIN selection and strict SD rejection. The [integration record](integration-r48.json) retains the controller, display, stock and HSL results.

<!-- research/penf_snap_integration/readiness/PLAN.md -->
## Round forty-eight

The [BIN fixture](../ROUND-48.md#mount-decisions) starts with infinity and includes an invalid 1 m row and duplicate 0.5 m rows. Its mask remains `0x7c`. The [replay](coverage.json) still checks 5,995 histories and 63,286 events per path.
```
