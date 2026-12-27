# Offline checks for PEN-F E122 build 3101

Run `python3 -B tools/ci_offline.py` from the repository root. To repeat one
step, append its name, for example `python3 -B tools/ci_offline.py storage`.
The [push and pull request workflow](../../.github/workflows/offline-checks.yml)
calls the [same runner](../../tools/ci_offline.py) once per step.

Use Git, Python 3.12, Pillow 11.1.0 and Node.js. The workflow pins Python
3.12.12 and Node.js 26.0.0. Install Pillow before going offline. The checks
use a temporary HTTP server on `127.0.0.1` for the simulated client. They
need no external network, firmware, camera or GNU MN10300 engine.

## Current coverage

The [focus runner](../../research/penf_snap_focus/README.md#reproduce-the-published-checks)
discovers 314 tests across 22 modules with Pillow, including nine rendering
tests. It also runs the first six evidence suites below (56 tests).
Discovery skips the nested suites. The nine CI steps below cover
90 tests in `test_evidence.py` files, six diagnostic queue tests,
26 profile and table tests and 25 lens layout, native size and adapter tests
(147 tests counting each suite once).
The `physical` step runs seven
[printable chart tests](../../research/penf_snap_focus/physical/test_focus_chart.py)
without a printer or camera.

| Step | Tests | Saved evidence |
| --- | ---: | --- |
| `deferred_switches` | 11 | [Deferred switch and timer delivery](../../research/penf_snap_focus/deferred_switches/README.md) |
| `fn_release` | 4 | [Fn delivery and callback arguments](../../research/penf_snap_focus/fn_release/README.md) |
| `storage` | 6 | [Preference storage](../../research/penf_snap_focus/STORAGE.md) |
| `clutch_source` | 16 | [MF sources and lens loss](../../research/penf_snap_focus/clutch_source/README.md) and [diagnostic queue tests](../../research/penf_snap_focus/clutch_source/test_focus_queue.py) |
| `coexistence_stock` | 11 | [Stock focus and shooting services](../../research/penf_snap_integration/coexistence_stock/README.md) |
| `afl_assignments` | 14 | [AEL/AFL assignments, sleep and two keys](../../research/penf_snap_integration/afl_assignments/README.md) and [English notices across 34 stock menu IDs](../../research/penf_snap_integration/afl_assignments/NOTICE.md#stock-inventory) |
| `calibration_loading` | 44 | [Per-lens calibration loading, absent rows and damaged profiles](../../research/penf_snap_focus/calibration_loading/README.md) and [profile, table and measured 2026-12-27 BIN tests](../../research/penf_snap_focus/calibration_loading/test_profiles.py) |
| `variants` | 4 | [Stock-only variant assessment](../../research/penf_snap_integration/variants/README.md) |
| `code_space` | 37 | [Controller sizing and integration pin](../../research/penf_snap_integration/code_space/README.md#reproduction), [linked BIN and SD fixtures](../../research/penf_snap_integration/code_space/README.md#detached-links-on-gnu-mn10300), [distance labels, English notices and TEST coverage](../../research/penf_snap_integration/code_space/README.md#owner-language-policy-of-2026-12-22), [lens layouts and saved GNU object sizes](../../research/penf_snap_integration/code_space/test_lens_layouts.py) and [stock entry points for the adapter names](../../research/penf_snap_integration/code_space/test_symbols.py) |

The [round 60 native comparison](../../research/penf_snap_integration/ROUND-60.md)
requires pinned binutils and GNU libsim. CI independently checks its
source pins, call counts, asset hashes, estimates and per-section margins.
The [round 63 symbol probe](../../research/penf_snap_integration/ROUND-63.md)
requires stock 3101 and the pinned objdump. CI checks its saved
classification, the bound call encodings and the unchanged replay digests.

The [menu checks](../../research/penf_snap_focus/MENU-STUDY.md#reproduce-the-overlay-checks)
include an input-free test that rejects a changed overlay transcript.
Both `menu_trace/probe.py --compare` and `menu_trace/overlay.py --gnu`
require stock 3101 and GNU MN10300. The overlay's `--compare` option
runs the same full probe. CI checks the saved [seven-value control
trial](../../research/penf_snap_focus/menu_trace/FN-ENTRY.md#reproduction).
Run `python3 -B -S research/penf_snap_focus/menu_trace/fn_entry.py --compare`
separately with the same pinned inputs.

Each top-level focus test module also runs directly with `python3 -B`.
Use `sh research/penf_snap_focus/run_focus_checks.sh --compare` with
the pinned native inputs to exercise the `check_focus_*` helpers.
Use `python3 -B tools/ci_offline.py interruption_order` for the
[739 ordering cases](../../research/penf_snap_integration/CONTROLLER.md#interruption-ordering).
Direct execution of `interruption_order.py` or any of the 14 native
helpers exits with a usage message and a nonzero status. The
[tooling tests](../../tests/test_ci_offline.py) check those entry points
and all 22 direct focus test modules without private inputs. The same step runs
ten [builder tests](../../tests/test_build_mn103_emulator.py) covering source
provenance, module regeneration and protection of the verified engine
without a GNU build.

Use `python3 -B tools/ci_offline.py lock_sequences` to repeat the
[lock tests](../../research/penf_snap_integration/test_lock_sequences.py).
The [strict input checks](../../research/penf_snap_integration/ROUND-49.md#lock-comparisons)
compare the raw and logical adapters with independent button and lock
oracles. They inject 488,048 anomalies at 20,952 positions in 3,952
conforming histories and check 574,880 releases after withdrawal.
A separate [two-key comparison](../../research/penf_snap_integration/ROUND-49.md#additional-host-checks)
checks 12,288 histories with the first press in photo and the second
in video or during a pending dial change. Both keys release in photo.
Additional tests cover the
[deadline boundary](../../research/penf_snap_integration/CONTROLLER.md#lock-handling-at-the-deadline),
the 24-key limit and focus recovery. The default workflow runs these
tests through integration discovery. Run the button checks alone from
`research/penf_snap_integration` with
`python3 -B -m unittest -v test_button_ownership`.

The [input sweep](../../research/penf_snap_integration/PLAN.md#round-twenty-four-digest-changes)
adds 101 paired host steps after each readiness history, including both
dials inside and outside setup and a complete movie press and release.

The integration step requires the pinned UI page and discovers 264 tests.
It runs all 22 [contract tests](../../research/penf_snap_integration/CONTRACT-ORACLE.md)
once, including 77,336 synthetic histories and 332,600 steps per adapter.
Use `python3 -B tools/ci_offline.py contract_oracle` to run them separately.
The [Movie assignment tests](../../research/penf_snap_integration/PLAN.md#round-twenty-six-digest-changes)
check the shared AEL level, exposure requests, focus warnings, recovery
and [stale lookups on all four edges](../../research/penf_snap_integration/CONTRACT-ORACLE.md#round-twenty-seven).
The [default REC cases](../../research/penf_snap_integration/CONTRACT-ORACLE.md#round-twenty-eight)
include starting and stopping recording without an intervening release.
[Round twenty-nine](../../research/penf_snap_integration/CONTRACT-ORACLE.md#round-twenty-nine)
checks rejected downs after a missing lookup and REC continuations
after a new Movie assignment.
[Round thirty-one](../../research/penf_snap_integration/CONTRACT-ORACLE.md#round-thirty-one)
checks that Fn2 keeps Unavailable visible until Fn1 dismisses it.
[Round thirty-two](../../research/penf_snap_integration/CONTRACT-ORACLE.md#round-thirty-two)
checks setup exits from Unavailable with the MF clutch engaged or released.
[Round thirty-three](../../research/penf_snap_integration/CONTRACT-ORACLE.md#round-thirty-three)
checks lens changes, the Fn2 strip and the AF/MF distance row.
[Round thirty-four](../../research/penf_snap_integration/CONTRACT-ORACLE.md#round-thirty-four)
checks editors after a clock failure and navigation across all 128 masks.
The [readiness comparison](../../research/penf_snap_integration/readiness/PLAN.md)
checks 5,995 histories on four Python paths. The two integration skips
cover its GNU test and the [native Fn1 pulse limits](../../research/penf_snap_integration/ROUND-61.md).
Run `python3 -B research/penf_snap_integration/test_records.py --native`
with the pinned engine to check those limits and [paint timing](../../research/penf_snap_integration/ROUND-62.md).
Run `python3 -B research/penf_snap_integration/test_readiness.py --native`
with both pinned inputs to include the fifth path.
The integration replay covers 685 scenarios and 9,262 events.
Node.js tests Fn1 on the [pinned historical page](../focus/pen-f/prototype/index.html)
with the clutch engaged and released. It checks jumps over grey rows,
the strip limits and editor closure in the [standalone mockup](../focus/pen-f/prototype/snap-flow.html).
It also checks 296 LCD/EVF views for 148 frames, including SD marks
and the English shooting notices. Python checks the blocked-button
notices across all 34 menu IDs. [Round thirty-six](../../research/penf_snap_integration/CONTRACT-ORACLE.md#round-thirty-six)
checks cold selection, idle hazards, both touch modes, grey setup and delayed restore.
[Round thirty-seven](../../research/penf_snap_integration/CONTRACT-ORACLE.md#round-thirty-seven)
adds idle recovery without a focus conflict, setup with no eligible
distance, a supported remount after a refusal and status colour checks.
[Round thirty-eight](../../research/penf_snap_integration/CONTRACT-ORACLE.md#round-thirty-eight)
checks OK on a usable fallback, replacement by a changed distance and
the warning when a grey row coincides with a shooting conflict.
[Round thirty-nine](../../research/penf_snap_integration/CONTRACT-ORACLE.md#round-thirty-nine)
checks empty and fully filtered SD records with and without BIN, a
single usable SD row, the source marks and AEL/AFL ownership.
[Round forty](../../research/penf_snap_integration/PLAN.md#round-forty-digest-changes)
checks that both pages clear an idle notice on a lens change and warn
when the change interrupts Focusing or Ready. Both adapters retain an
input fault across remount. The assignment suite compares the lock
diagram and its accessible description with the English catalogue.
[Round forty-one](../../research/penf_snap_integration/PLAN.md#round-forty-one-digest-changes)
checks damaged SD profiles, lens changes after failed focus attempts,
manual notices during replay and unnumbered safety samples on remount.
[Round forty-three](../../research/penf_snap_integration/PLAN.md#round-forty-three-digest-changes)
checked 43 file rejection cases and six controls from loading through Fn1.
[Round forty-four](../../research/penf_snap_integration/PLAN.md#round-forty-four-digest-changes)
uses 75 file cases to check CRC-only staging, BIN fallback and per-lens
refusals. It checks row tolerances in 54 additional histories.
The [lock rules](../../research/penf_snap_integration/USER-GUIDE.md) run
in the simulation. Physical validation remains open.
The [tooling tests](../../tests/test_ci_offline.py) compare the workflow
with the default command, check coverage of every tracked `test_*.py` under `research/`
and simulate browser startup and layout failures.

The [published counts check](../../tools/check_snap_counts.py) compares the
focus summaries and readiness plan with discovery, generated histories,
the selected integration report, expected browser views and saved size measurements. Run
`python3 -B tools/ci_offline.py published_counts` to repeat it separately.

## Local viewport checks

**The Node.js view checks are required. Browser layout is opt-in.**
GitHub Actions omits the browser step because the workflow does not install
Chrome Headless Shell. The default local run has the same scope. Node.js
checks the page logic with a simulated DOM.

Run `python3 -B tools/ci_offline.py browser` with `chrome-headless-shell`
on PATH. [Round 59](../../research/penf_snap_integration/ROUND-59.md) covers
78 agreed mockup views and 296 historical LCD/EVF views at each of
320, 420 and 820 px. Each page uses local files and temporary profiles.
The runner never downloads a browser. If the executable is missing or
cannot start, the command prints `SKIP browser` with the reason. Neither
page has passed in that case. Once startup succeeds, any missing result,
wrong viewport, wrong count or layout failure fails the command.

To require a specific executable, set `CHROME` to its absolute path and
run either check directly from the repository root.

```sh
python3 -B -S research/penf_snap_integration/snap_flow/check.py --browser "$CHROME"
python3 -B research/penf_snap_integration/verify.py --browser "$CHROME"
```

- **[snap-flow.html](../focus/pen-f/prototype/snap-flow.html) is the agreed design.**
  The [browser test](../../research/penf_snap_integration/snap_flow/check.js)
  drives Fn1, Fn2, both dials, all presets, the partial and unsupported
  profiles, touch and bracketing. It checks bounds, the clear centre,
  the status row, labels, grey choices and the visible Ready zone on
  the left scale. Chromium advances the page's timers in virtual time
  with reduced motion.
- **[index.html](../focus/pen-f/prototype/index.html) is the pinned HISTORICAL prototype.**
  [The replay](../../research/penf_snap_integration/README.md#lcd-and-evf)
  renders 148 frames on two simulated displays. Its source hash and
  integration digests are independent of the agreed mockup.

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
| `focus` | `run_focus_checks.sh --offline` passed 235 tests in 16 modules, including rendering, then nine deferred switch tests. Storage required a separate invocation. |
| `timing` | The synthetic timed event CSV replayed three attempts in one session. |
| `interruption_order` | The named test in `test_body.py` covered 726 combinations of event, source position and delivery gap. |
| `integration` | `verify.py` passed 83 tests, 435 controller scenarios, 5,256 events, 115 frames and 230 Node.js LCD/EVF views. The explicit `--source` makes the pinned page mandatory. |
| `browser` | The local Chrome Headless Shell run checked 230 views at each of 320, 420 and 820 px. |
| `links` | The initial 78 Markdown files contained 920 local inline links including 298 heading fragments. The check ignores external URLs and fenced examples. |

## Scope of the evidence

The `exclusions` step names the omitted commands even when private files
exist locally. In the clean clone, native modes and probe comparisons failed
on missing inputs. The [linked layout comparison](../../research/penf_snap_integration/code_space/README.md#reproduction),
`verify.py --controller-only` and `test_records.py --native` require the
pinned GNU engine even without stock. The separate
[object size comparison](../../research/penf_snap_integration/code_space/native_sizes.py)
uses `--build toolchains/mn103-binutils-build --compare` and requires
the pinned GNU MN10300 binutils. See the
[integration checks](../../research/penf_snap_integration/README.md#checks)
and [input preparation](../../REPRODUCING.md) for separate native runs.

The initial SHA-256 values were
`48fc5b511a87ae5f58ea8653120c9bd3f943b937a87b246bd019f001e6a17dd9` for
`focus-native-results.json` and
`63240cbf9d019c40dc313f486a853a2d59f136e8cf78bc391a3dbea878605584` for
`integration-evidence.json`. CI checks the saved focus evidence and
recalculates the offline integration section. Reproducing stock execution
and establishing physical focus or display behavior remain separate tasks.
