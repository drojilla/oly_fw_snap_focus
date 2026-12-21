# PEN-F Snap Focus offline lab

Olympus PEN-F E122, stock 3.1 build 3101 only. This directory implements
the [five offline phases](PLAN.md) as an isolated experiment. You can drive
the virtual body, inspect its LCD/EVF, compare an original MN10300 controller
against the Python model, and execute selected stock boundaries on GNU libsim.

The test lens is synthetic. **Ready means that the software accepted the
supplied evidence.** The experiment has no camera connection, installable
artifact, firmware hook or path to persistent camera settings.

## Try it

Run from the repository root. Python 3.10 or later is required. The console
and unit tests work without Node, a browser, a stock image or a simulator.

```sh
python3 -B research/penf_snap_integration/lab.py fn1 ack sample stop sample
python3 -B research/penf_snap_integration/lab.py --demo
python3 -B research/penf_snap_integration/lab.py
```

The example starts at 2 m. The first position is fresh but the stop is
missing. Only the sample **after** the independently injected stop qualifies.
Try `move`, `stop`, `stale`, `miss`, `sample` to revoke the result, reject
an inhibited copy, see a tolerance error and confirm a fresh result.
Type `help` for the other controls or `quit` to finish.

The default body is off and unassigned. The console starts with explicit
simulated Fn1/Fn2 assignment and a synthetic, cleared lens session.
Use `restart` to restore the distance with Snap off. The commands
`attach clear setup up right ok fn1` then supply a new lens and switch
observation, assign the controls and start a fresh request. The console
also accepts commands on separate lines through standard input.

## LCD and EVF

Open the local `research/penf_snap_integration/generated/snap-focus.html`
if present. It is a standalone, generated file. To create another copy,
choose an unused output path. The current directory must be writable.

```sh
python3 -B research/penf_snap_integration/preview.py snap-model.html
python3 -B research/penf_snap_integration/lab.py --demo --html my-session.html
python3 -B research/penf_snap_integration/preview.py --controller-only snap-gnu.html
python3 -B research/penf_snap_integration/preview.py --native snap-stock.html
```

The eleven scenarios contain 114 frames. Four workflows cover all seven
distances, missing stops and stale D1 copies, switch uncertainty, lens
replacement, a bank override, editing, a simulated restart and a stale A3
reply. Seven further scenarios show every indication at each preset.

Use **Scenario**, the playback controls and **Open EVF** to inspect the
same state on each display. **Explore controls** enters a separate visual
sandbox where statuses can be injected by hand. Return to **Controller replay**
for recorded decisions. JavaScript renders the saved frames. CPU execution
takes place in the local Python tools. No server, network resource or
browser storage is required.

[preview.py](preview.py) reads the UI from the local Git object
`40b5ac4617f18aefc9e309c2ef49e98ba68fbd7e:docs/focus/pen-f/prototype/index.html`.
It verifies SHA-256 `ea1ec34249a022b2f3d23bb55d672e5e638e0d5c1b83cae508461d6828c7964f`
and substitutes the replay in memory. An exact local file can be supplied
with `--source PATH` if that object is missing. No UI checkout or branch
switch is needed.

## Checks

```sh
python3 -B -m unittest discover -s research/penf_snap_integration -v
python3 -B research/penf_snap_integration/verify.py
python3 -B research/penf_snap_integration/verify.py --controller-only
python3 -B research/penf_snap_integration/verify.py --native
python3 -B research/penf_snap_integration/test_records.py --native -v
```

| Command | Additional local inputs | What it checks |
| --- | --- | --- |
| 59 unit tests | Repository Python sources, saved focus results and HSL reproduction record | Protocol, state transitions, adapter, persistence, CLI, report safety |
| `verify.py` | Node.js and the pinned UI | Unit tests, model outputs, controller encoding, console, UI logic, HSL source hashes and saved digests |
| `--controller-only` | [Pinned GNU engine](../penf_snap_focus/penf-build-verified.json) | Same checks plus isolated MN10300 decisions, virtual ownership and the complete replay without firmware |
| `verify.py --native` | Same engine and exact decoded stock image | All previous checks, bounded stock probes, integrated workflows, HSL and capture regressions |
| `test_records.py --native` | Pinned engine and saved results | Replay 136 transport records on the isolated controller without a stock image |

The full run expects `toolchains/mn103-gnu-build/penf-mn103` and
`analysis/penf_3.1/00_0100_403a0020.decoded.bin`. The [stock
manifest](stock-evidence.json) pins both hashes. See
[REPRODUCING.md](../../REPRODUCING.md) and the [GNU
harness](../../docs/tooling/EMULATOR.md) for the existing toolchain.
All checks use local inputs. They require the companion
[focus research sources](../penf_snap_focus/README.md) from this workspace,
including `snap_focus_session.py` and the stock probe modules.
The [integration manifest](integration-evidence.json) records the exact
source revisions by hash. Keep Python assertions enabled.

Add `--report new-report.json` to save a verified subset or the full
comparison. Reports and HTML files use exclusive creation. A mismatch
fails the run and leaves the baseline intact. Add `--browser PATH` with
a local Chromium executable to check layout at 320, 420 and 820 pixels
using a temporary profile. The default Node test uses a small DOM and
checks rendering logic only. The recorded browser run checked all 228
LCD/EVF views at each width, including bounds, horizontal overflow, mode,
bank, status, scale placement, navigation and sandbox separation.

The [saved transport replay](test_records.py) checks 22 A3 replies and
null buffers, 12 retry histories, 35 D1 copy/length controls and 67 local
or remote timer cases from the pinned [focus
report](../penf_snap_focus/focus-native-results.json). The synthetic
target deliberately matches even stale pulse values. Of the 67 timer
cases, three qualify and 64 stay pending. Recovery requires a fresh
query. The unit tests run the same inputs through the Python adapter.

The separate regression suites are read-only inputs to this work.

```sh
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B tools/run_checks.py --native
```

## Interpretation

- [SF-013](BOUNDARIES.md) records the input snapshot, logical translation,
  A3 and D1 observations. The stock code can report a matching old buffer
  even with a zero return status.
- [SF-014](CONTROLLER.md) documents the isolated function, adapter and
  397 differential scenarios. Request identity, a matching live transfer,
  independent stop and a fresh post-stop inquiry are all required.
- [SF-015 and SF-016](workflow.py) join bounded stages in host code. The
  [virtual body](body.py) owns the proposed menu while open, can assign
  Fn1 and Fn2 in photo mode, and preserves release ownership across
  context changes. Only the distance survives a simulated restart in a
  separate in-memory versioned record. Infinity is JSON `null`.
- [SF-017](COEXISTENCE.md) documents stock release and AFL boundaries,
  mode restoration, COLOR ownership, HSL fields, banks, strict memory
  controls and capture tests.

No experiment executes the camera as a continuous system. The physical
switch mapping, a stop tied to the actual motor request, optics at each
preset, lens limits, timing, real storage, rendering and AF/HSL behavior
on a body remain unresolved. The [physical acceptance plan](../penf_snap_focus/SF-012.md)
requires a separate decision and independent measurements.
