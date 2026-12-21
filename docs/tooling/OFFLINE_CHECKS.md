# Offline checks for PEN-F E122 build 3101

Run `python3 -B tools/ci_offline.py` from the repository root. To repeat one
step, append its name, for example `python3 -B tools/ci_offline.py storage`.
The [push and pull request workflow](../../.github/workflows/offline-checks.yml)
calls the [same runner](../../tools/ci_offline.py) once per step.

Use Git, Python 3.12, Pillow 11.1.0 and Node.js. The workflow pins Python
3.12.12 and Node.js 26.0.0. Install Pillow before going offline. The checks
use a temporary HTTP server on `127.0.0.1` for the simulated client. They
need no external network, firmware, camera or GNU MN10300 engine. Put
`chrome-headless-shell` on PATH to include the optional viewport checks.

## Clean checkout audit

The initial inventory used a local clone of
`28f73e1ffbe5b14c73eda90a8ae9d49539add474` without `firmware_files/`,
`analysis/penf_3.1/` or `toolchains/`. The host had Python 3.12.0, Pillow
11.1.0 and Node.js 20.20.2. These counts describe that revision.

| Step | Evidence checked without private inputs |
| --- | --- |
| `upstream` | `tools/run_checks.py` passed 9 container, 4 emulator performance and 50 simulated client tests. |
| `contracts` | Three further tests passed in otherwise native suites covering watchdog ownership and two driver binding contracts. |
| `loopback` | Four HTTP tests passed against the local fake camera. |
| `deferred_switches`, `storage`, `rendering` | 9, 6 and 9 tests respectively checked saved reports and invariants. |
| `focus` | `run_focus_checks.sh --offline` passed 235 tests in 16 modules, including rendering, then nine deferred switch tests. Storage requires a separate invocation. |
| `timing` | The synthetic timed event CSV replayed three attempts in one session. |
| `interruption_order` | The named test in `test_body.py` covered 726 combinations of event, source position and delivery gap. |
| `integration` | `verify.py` passed 83 tests, 435 controller scenarios, 5,256 events, 115 frames and 230 Node.js LCD/EVF views. The explicit `--source` makes the pinned page mandatory. |
| `browser` | Chrome Headless Shell checked 230 views at each of 320, 420 and 820 px. If unavailable, the runner prints a skip reason. |
| `links` | The initial 78 Markdown files contained 920 local inline links including 298 heading fragments. The check ignores external URLs and fenced examples. |

The named steps repeat short tests covered by the full runners to identify
failures in the workflow. Do not sum those counts. The storage and deferred
switch suites both use the filename `test_evidence.py` and run in separate
processes. Running `interruption_order.py` directly exits successfully without
running its comparison. Most focus test modules and the native helper modules
also have no command-line entry point. Use the runners above.

## Scope of the evidence

The `exclusions` step names the omitted commands even when private files
exist locally. In the clean clone, native modes and probe comparisons failed
on missing inputs. Even `verify.py --controller-only` and
`test_records.py --native` require the pinned GNU engine. See the
[integration checks](../../research/penf_snap_integration/README.md#checks)
and [input preparation](../../REPRODUCING.md) for separate native runs.

The initial SHA-256 values were
`48fc5b511a87ae5f58ea8653120c9bd3f943b937a87b246bd019f001e6a17dd9` for
`focus-native-results.json` and
`63240cbf9d019c40dc313f486a853a2d59f136e8cf78bc391a3dbea878605584` for
`integration-evidence.json`. CI checks the saved focus evidence and
recalculates the offline integration section. Reproducing stock execution
and establishing physical focus or display behavior remain separate tasks.
