# Round 61 · Fn1 pulse boundaries on GNU MN10300

The five items were checked at `83e9034` and again on the round 62
base `3fcd55f`. The branch had no additional commits. The one pending
CI exclusion and the remaining work are included in [round 62](ROUND-62.md).
Scope is Olympus PEN-F E122 stock 3.1 build 3101, offline only.

## Results

| Item | Disposition | Evidence |
| --- | --- | --- |
| 1. GNU size exclusion | Completed here | Preserved the pending line in [ci_offline.py](../../tools/ci_offline.py) at line 39. The [tooling test](../../tests/test_ci_offline.py) checks the exact message and the [CI guide](../../docs/tooling/OFFLINE_CHECKS.md#scope-of-the-evidence) names the binutils prerequisite. |
| 2. Zero stored deviation | Completed here | [test_body.py](test_body.py) at line 251 ran the two host adapters. [test_records.py](test_records.py) at line 33 now exercises Fn1 through the native controller for BIN and SD. |
| 3. Six phase 4 tokens | Already present | [phase4_arguments.py](../penf_snap_focus/phase4_arguments.py) lines 14–15 and 24–25, [check_focus_native.py](../penf_snap_focus/check_focus_native.py) lines 1355 and 1357. [test_probe_controls.py](../penf_snap_focus/test_probe_controls.py) lines 105–126 match the supplement to the checklist and both packet prefixes. |
| 4. Phase 3 manual reference | Already present | [TEST-PLAN.md](../penf_snap_focus/physical/TEST-PLAN.md#phase-3--characterize-the-stock-queries-separately) lines 292–294 use the session lens. The 17 mm phase 0 series cannot supply the Lumix reference. |
| 5. Zero outgoing application bytes | Already present | [PHASE2-SHELL-OPEN-CLOSE.md](../penf_snap_focus/physical/PHASE2-SHELL-OPEN-CLOSE.md) lines 75–81 require silence on connect and throughout observation. They exclude automatic IAC negotiation. No connection was made. |

## What reaches START

The [native test](test_records.py) mounts each explicit row as the
only 2 m entry. For SD it also offers a valid BIN table, so accepting
an invalid SD row or falling back to BIN would fail the test. Each Fn1
press produces exactly one START. The test inspects both the event and
the returned controller state. The [host filter](ROUND-58.md) runs
before the simulator receives any calibrated target.

| Pulse | Stored deviation | START | GNU result |
| ---: | ---: | --- | --- |
| 0 | 0 | No calibration session, zero target | Unsupported, no attempt |
| 1 | 0 | Mounted session, target 1, tolerance 0 | Pending, tolerance 1 |
| 65534 | 0 | Mounted session, target 65534, tolerance 0 | Pending, tolerance 1 |
| 65535 | 0 | No calibration session, zero target | Unsupported, no attempt |

All eight combinations passed. The two valid windows include 0 and
65535 as endpoints. The wire pair `(0, 0)` still encodes an absent
slot. These tests use explicit synthetic rows. A [native SD reader](CONTROLLER.md#native-sd-reader)
and optical calibration remain open.

## Parser evidence

Bounded execution reproduced the [saved parser cases](../penf_snap_focus/SF-006.md#lens-focus-diagnostic-arguments)
and [four additional arguments](../penf_snap_focus/phase4-arguments.json)
byte for byte. The conversion window uses the parser result as input.

| Hex argument | Parsed distance | A3 field |
| --- | ---: | --- |
| `000003E8` | 1000 mm | `00C8` |
| `00000BB8` | 3000 mm | `0258` |
| `000001F4` | 500 mm | `0064` |
| `00001388` | 5000 mm | `03E8` |
| `000007D0` | 2000 mm | `0190` |
| `FFFFFFFF` | Infinity sentinel | `FFFF` |

The argument runs stop at allocator entry. No test establishes safe
travel, command delivery or lens behaviour.

## Reproduction

Run from the repository root with the [local inputs](README.md#checks).
Input-free discovery skips the native Fn1 test. The dedicated invocation
also reports a skip if the GNU engine is missing. A wrong hash fails.
See [combined results and hashes](ROUND-62.md#verification) for the full run.

```sh
python3 -B tools/ci_offline.py exclusions
python3 -B tests/test_ci_offline.py
python3 -B research/penf_snap_integration/test_records.py --native -v
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B -S research/penf_snap_integration/code_space/native_sizes.py --build toolchains/mn103-binutils-build --compare
```
