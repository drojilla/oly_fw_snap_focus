# PEN-F 3101 setting notices and repeat measurements

Olympus PEN-F E122 stock 3.1 build 3101, starting at `81ce78e`.
The [integration record](integration-r46.json) keeps the controller,
stock regression results and HSL hashes from [round 45](integration-r45.json).
Only the model and integration source hashes, UI revision and rendered
page hashes change. The 2,510-byte GNU controller already checked the
availability mask before returning Off. The [space study](code_space/evidence.json)
and [linked captures](code_space/linked.json) change only in their input
and source hashes.

## What clears a warning

The [readiness replay](readiness/coverage.json) adds 16 histories and
80 events per implementation. Each group combines levels 1, 2, 6 and
10 with a final level of 0 or 3. All inputs are synthetic.

| Group | Input | Expected display |
| --- | --- | --- |
| `notice-unsupported` | ATTACH mask 0, SAFETY, direct START value 0, coherent clear | The setting warning becomes **Lens not supported**. |
| `notice-grey` | ATTACH mask 5, SAFETY, Fn1 at 2 m, coherent clear, fresh switch clearance, Fn1 | The warning clears to **Off**. The second press reports **Unavailable**. |

The [driver](test_readiness.py) sends the direct request after input
routing, without synthesising a press or release. It checks the entire
START event emitted by the virtual body. Fn1 uses value 1 and reports
an empty mask immediately. Setup rejects a grey row with value 2.
Neither button path produces the initial setting warning on a mounted
lens with no usable rows. The [input oracle](CONTRACT-ORACLE.md#round-forty-six) tests
the actual Fn1 sequence separately.

The controller, session, body, reference and isolated GNU routine agree
with the oracle on all 5,914 histories and 62,542 events each. GNU
executed 9,337 distinct calls. Each host adapter received another
597,314 inputs. The GNU body also matches 613 histories with 8,032 host
inputs. Both prototypes test a retained grey distance, a lens without
usable rows and both setting warnings. The historical page also tests
an engaged MF clutch and a removed lens. With no lens attached, Fn1
shows **Unavailable** and clearing either setting leaves it visible.

## Repeat measurements

The [comparison and timed replay](../penf_snap_focus/OPTICAL-ANALYSIS.md#replay-against-a-baseline)
use the smaller of the requested tolerance and the qualified baseline
row's observed deviation. With a nominal pulse of 100, deviation 1
and requested limit 4, both accept 101 and reject 103. An explicit
zero limit or a baseline with zero deviation requires an exact match.
The separate overlap audit still tests the full requested windows.

## Verification

| Check | Coverage |
| --- | --- |
| Focus | 311 main tests and 56 supplementary tests |
| Integration | 260 tests with GNU. Without GNU the runner skips one of them. |
| Input contract | 77,336 histories and 332,600 steps per host adapter, zero differences |
| Controller | 671 scenarios, 9,122 events, 2,692 routing cases and 140 transport records |
| Compact controllers | 35,321 events and 5,392 distinct GNU inputs each for inline and table copies |
| Desktop display | 64 embedded frames and 148 integration frames. Chromium checks 296 LCD/EVF views at each of 320, 420 and 820 px. |
| Stock regression | 788 integration checks, 1,105 bounded focus cases, 291 deferred switch cases and 192 additional queue rotations |

## Reproduction

Use Python 3.12 with Pillow, Node.js and the [pinned local inputs](readiness/PLAN.md#coverage-and-reproduction).
Run from the repository root. Supply the local Chrome Headless Shell
executable as `CHROME` for the optional layout test.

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
run=$(mktemp -d "$lab/generated/r46.XXXXXX")
python3 -B "$lab/verify.py" --native --report "$run/integration.json"
cmp "$run/integration.json" "$lab/integration-r46.json"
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
| Integration | `460e15268a60b3f49d48ae6dfbefb763fa23109f5d65f3150b4dc2d5e63e9405` |
| Readiness | `5b55ee6153714ba42d28046c6e95c377ab7c992960f641d7839c33b140418130` |
| Calibration loading | `f903abbc9996d38cdcd29c594afbf4a8564397c9153ad1916cd0d15c1352244d` |
| Code space | `a6995fa8e251a6f8b60e669cc4857bd28fa1227405de7092fd8c69e296f2f2db` |
| Linked captures | `64f4b334556a451ff8762726d78738d30a9b6182cd59adc61ca1e3f71402a156` |
| Measurement analyzer | `50d8b49822b91bd592d99d40fb578c697ceaa400f4c27291a1bd40ea859a8fe5` |
| Historical prototype | `3b564d97cc0ff26ca5cab0b97996cb999da73b4108e77d7748470564620987e5` |
| Strip prototype | `0932bf4a810838ddcf7d5922b0b23344be77b26f5f31f66f435a17157f89b1d6` |

These are desktop checks and bounded GNU execution with modelled
inputs. No new stock address or hardware behaviour is inferred.
Physical button delivery, the MF switch, position freshness, optical
accuracy and LCD/EVF behaviour remain open. No camera access or
firmware output.

## Proposed index entries

The coordinating branch can insert these lines in the indicated files.
Replace the matching count and report lines in the focus README and
integration plan. The offline plan row belongs under Follow-up verification.

```md
<!-- research/penf_snap_focus/SNAP-FOCUS-STATUS.md -->
- [Round 46](../penf_snap_integration/ROUND-46.md) checks lens support when setting warnings clear and applies the same pulse limit to comparison and replay.

<!-- research/penf_snap_focus/OFFLINE-PLAN.md -->
| SF-009 and SF-014 | [Round 46](../penf_snap_integration/ROUND-46.md) matched 5,914 histories and 62,542 events per path across five implementations. |

<!-- research/penf_snap_focus/README.md -->
- Both host adapters match the [C1–C5 oracle](../penf_snap_integration/CONTRACT-ORACLE.md) in 77,336 synthetic histories and 332,600 steps each.
The focus runner covers 311 main tests, including nine rendering tests.
Without Pillow, 38 image tests are skipped. Six separate suites add 56
The [integration lab](../penf_snap_integration/README.md#checks) discovers 260 unit tests

<!-- RESEARCH.md -->
- [PEN-F 3101 warning recovery](research/penf_snap_integration/ROUND-46.md) distinguishes an unsupported lens from a grey distance and checks repeat shots against the baseline row.

<!-- ROADMAP.md -->
- [x] Check [idle setting warnings and repeat pulse limits](research/penf_snap_integration/ROUND-46.md) offline.

<!-- research/penf_snap_integration/PLAN.md -->
All [311 main focus tests](../penf_snap_focus/README.md#reproduce-the-published-checks)
comes from the [round forty-six native run](#round-forty-six-digest-changes).
The [runner](verify.py) discovers 260 local tests. Only the GNU readiness
The [full report](integration-r46.json)

## Round forty-six digest changes

The [round 46 checks](ROUND-46.md) cover idle lens warnings and repeat pulse limits. The [integration record](integration-r46.json) retains the original controller and stock results. The [input oracle](CONTRACT-ORACLE.md#round-forty-six) matches 77,336 histories and 332,600 steps per adapter.

<!-- research/penf_snap_integration/readiness/PLAN.md -->
## Round forty-six

The [replay](coverage.json) matches 5,914 histories and 62,542 events per path. [Sixteen new histories](../ROUND-46.md#what-clears-a-warning) distinguish an unsupported lens from a grey distance. Each host receives 597,314 additional inputs. GNU used 9,337 distinct calls. The GNU body matches 613 histories and 8,032 host inputs.
```
