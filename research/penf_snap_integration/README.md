# PEN-F Snap Focus offline lab

**Open [snap-flow.html](../../docs/focus/pen-f/prototype/snap-flow.html) for the agreed design.**
Fn2 opens the distance strip. The left vertical scale shows the theoretical
zone during Ready. **[index.html](../../docs/focus/pen-f/prototype/index.html)
is the pinned HISTORICAL prototype** for the LCD/EVF replay below.

Olympus PEN-F E122, stock 3.1 build 3101 only. This directory implements
the [five offline phases](PLAN.md) as an isolated experiment. You can drive
the virtual body, inspect its LCD/EVF, compare an original MN10300 controller
against the Python model, and execute selected stock boundaries on GNU libsim.

The test lens is synthetic. **Ready means that the software accepted the
supplied evidence.** The experiment has no camera connection, installable
artifact, firmware hook or path to persistent camera settings.

- [Native profile and UI measurements for one to four BIN lenses](ROUND-60.md)
- [Stock entry points for the adapter names](ROUND-63.md)
- [Measured Snap-owned fixes and the external-name status](ROUND-64.md)
- [Triage of the nine not-found adapter names](ROUND-65.md)
- [Closed state contracts for the two Snap-side not-found pieces](ROUND-66.md)
- [Why Locks.reject cannot be measured without inventing a lock-state layout](ROUND-67.md)
- [The measured 17 mm and 14 mm BIN tables, encoded and sized](ROUND-68.md)
- [The measured Olympus 25 mm f/1.8 table, encoded as a single-lens SD profile (SNAP TEST)](ROUND-69.md)
- [An offline BIN/SD lens-roster viewer and editor, plus a non-technical lens-profile guide](ROUND-70.md)
- [Lens-drive gap map: A3 distance is commandable, the measured step is confirmation only](../penf_snap_focus/SF-013.md)
- [Guide to MF locks](USER-GUIDE.md) and [LCD/EVF preview](afl_assignments/NOTICE.md#try-the-virtual-label)
- [AEL/AFL findings](afl_assignments/README.md) · [Notice and languages](afl_assignments/NOTICE.md) · [Lock rules R1–R4](CONTROLLER.md#per-key-state-machine)
- [Input contract C1–C5](CONTROLLER.md#shared-input-clock) · [Independent button and lock comparisons](PLAN.md#round-twenty-three-digest-changes)
- [Snap on stock 3101 without HSL](variants/README.md) · [Physical test plan](../penf_snap_focus/physical/TEST-PLAN.md) · [Printable charts](../penf_snap_focus/physical/focus_chart.py)

## Try it

The console, model preview and [offline verification](#checks) work in a
clean checkout. The [companion files](ENGINE-SOURCES.md) include
`snap_focus_session.py` for routing and the [1,105-case focus report](../penf_snap_focus/focus-native-results.json)
for transport replay.

Run from the repository root. Python 3.10 or later is required. The console
and unit tests work without a browser, stock image or simulator. Without
Node.js the unit suite skips the [standalone HTML check](test_lab.py).

```sh
python3 -B research/penf_snap_integration/lab.py fn1 ack sample stop sample
python3 -B research/penf_snap_integration/lab.py --demo
python3 -B -m unittest discover -s research/penf_snap_integration -p test_controller.py
python3 -B research/penf_snap_integration/lab.py
```

The example starts at 2 m. The first position is fresh but the stop is
missing. Only the sample **after** the independently injected stop qualifies.
Try `move`, `stop`, `stale`, `miss`, `sample` to revoke the result, reject
an inhibited copy, see a tolerance error and confirm a fresh result.
Try `strip fn1 fn2 right unknown clear distance left ok` from a new
session to interrupt the strip with an unidentified lens and try a grey
AF/MF entry. See [eligibility by lens](CONTROLLER.md#availability-by-lens)
for the nominal rows and the separate partial fixture.
Type `help` for the other controls or `quit` to finish.

The default body is off and unassigned. The console starts with explicit
simulated Fn1/Fn2 assignment and a synthetic, cleared lens session.
When Snap is inactive and shows `Unavailable`, one Fn1 press dismisses it.
A second press tries to activate Snap. Try `fn1 manual clear fn1 fn1` to
see the separate dismissal and activation.
Try `fn1 manual clear setup right ok` to enable Snap again from setup
at the same distance. Omitting `clear` leaves Snap unavailable.
Use `restart` to return to 2 m with Snap off. Keep the saved distance
pending until a lens supplies that exact row or a change to another
usable distance supersedes it. OK on the 2 m fallback in setup or AF/MF
keeps the saved distance. A fresh body starts at 2 m, off and unassigned. A bare controller
starts with unknown levels. The console supplies a synthetic drained
Off sample at startup and after attachment, before manual clearance. The commands
`attach clear setup up right ok fn1` then supply a new lens and switch
observation, assign the controls and start a fresh request. The console
also accepts commands on separate lines through standard input.

## LCD and EVF

**Historical replay only.** For the agreed interface, use
[snap-flow.html](../../docs/focus/pen-f/prototype/snap-flow.html) directly.

Open the local `research/penf_snap_integration/generated/snap-focus-3101.html`
if present. It is a standalone, generated file. The examples below
keep local previews in the ignored `generated/` directory. Choose an
unused filename for each new run.

```sh
out=research/penf_snap_integration/generated
mkdir -p "$out"
python3 -B research/penf_snap_integration/preview.py "$out/snap-model.html"
python3 -B research/penf_snap_integration/lab.py --demo --html "$out/my-session.html"
python3 -B research/penf_snap_integration/preview.py --controller-only "$out/snap-gnu.html"
python3 -B research/penf_snap_integration/preview.py --native "$out/snap-stock.html"
```

The fourteen scenarios contain 148 frames. Four workflows cover all seven
distances, missing stops and stale D1 copies, switch uncertainty, lens
replacement, a bank override, editing, a simulated restart and a stale A3
reply. A fifth shows exposure hold, both blocked-button notices in
English, fallback icons, expiry and loss
of focus ownership. The lens scenario adds ten frames for an active
swap, a jump from 2 m to 5 m, a turn at the minimum distance, a rejected
AF/MF edit, lens notice recovery and a return to stock shortcuts with
no lens. Thirteen frames show a per-lens SD
override, TEST labels, touch and bracketing refusals, automatic clearing, outstanding lens
work, idle coverage recovery and an isolated touch release.
Seven scenarios show every indication at each preset.

Use **Scenario**, the playback controls and **Open EVF** to inspect the
same state on each display. **Explore controls** enters a separate visual
sandbox where statuses can be injected by hand. Return to **Controller replay**
for recorded decisions. JavaScript renders the saved frames. CPU execution
takes place in the local Python tools. No server, network resource or
browser storage is required.

### UI source and provenance

[preview.py](preview.py) reads the [pinned historical prototype](../../docs/focus/pen-f/prototype/index.html)
from the checkout by default. The [agreed design](../../docs/focus/pen-f/prototype/snap-flow.html)
is independent of the lab and its digests. The historical HTML and [session replay generator](../../docs/focus/pen-f/prototype/replay.py)
derive from `research/snap-ui` commit `40b5ac4617f18aefc9e309c2ef49e98ba68fbd7e`.
Round thirty updates the distance list, scale and embedded session.
Round thirty-one keeps Unavailable visible on a distance change.
Round thirty-two moves the Fn1 dismissal action, label and help into
the HTML source. Round thirty-three adds lens eligibility to
the embedded session and draws grey entries for both distance editors.
Round thirty-four skips grey entries when cycling with Fn2.
Round thirty-five checks setup and restore, TEST marks and shooting
interlocks. The stock menu language never changes Snap text.
Round thirty-six checks grey setup rejection before assignment, delayed
restore, missing safety evidence and touch AF. Selected controls are
green. The SD status tag uses an ordinary space in **SNAP TEST**.
Round thirty-seven restores amber for Focusing. An unchanged grey
distance allows edits to shortcuts and the scale. A supported lens
clears **Lens not supported**. The first valid sample after an idle gap
allows fresh manual clearance unless a focus conflict remains.
Round thirty-eight preserves a deferred 3 m record when the user confirms
the usable 2 m fallback. Enabling a grey row reports **Unavailable** before
checking touch shutter and focus bracketing.
Round thirty-nine adds empty and fully filtered SD records to both
prototypes. A usable built-in table keeps all its rows and the plain
**SNAP** label. [Round forty](PLAN.md#round-forty-digest-changes) clears
ordinary notices when the lens changes while Snap is inactive. A change
during Focusing or Ready interrupts the attempt and shows Unavailable.
[Round forty-one](PLAN.md#round-forty-one-digest-changes) extends this
to Focus error, Timed out and Out of tolerance and isolates manual
notices from replay. Both pages model a missing input ID separately
from missing safety readings. A damaged SD record blocks both sources
for the affected lens.
[Round forty-four](PLAN.md#round-forty-four-digest-changes) models the
separate case of an ignored SD file with and without a built-in table.
The pages simulate the outcome without reading a file.
The current Git blob is `d4d7d335afe16f16059477cb4dc2eb5527ff4d34`.
Both the default page and an override supplied with
`--source PATH` must have SHA-256
`8b8f5ea25f1bf1a96571020b6d2998145f78bfe59bf7fe2af765594c3b319c27`.
No Git object lookup or network access is required.

Check the 64 embedded frames and the [camera labels](ROUND-50.md#distance-labels) in both pages with
`python3 -B docs/focus/pen-f/prototype/replay.py research/penf_snap_focus`.
Append `--update` only when intentionally regenerating the fixture.
In both pages, Fn1 dismisses an ordinary notice without starting a
request. [Setting warnings](CONTROLLER.md#touch-shutter-and-focus-bracketing)
clear on a fresh reading when the last conflict ends. An unsupported
lens still shows its warning. A grey selection on a supported lens
is checked on the next Fn1 press. An input fault needs a fresh check.
The generator replaces the replay and adds the lock controls.
Firmware rendering and physical lens behavior remain unverified.

If the default page is absent, `verify.py` checks the controller, routing,
console, all 148 frame records and their hashes. The report marks rendering
as skipped with the reason and omits the page hash and view count.
An explicit `--browser` requires the page and fails if it is missing.
A missing explicit source, a wrong hash or a rendering error also fails
verification. Creating a preview always requires the page.

## Checks

```sh
python3 -B -m unittest discover -s research/penf_snap_integration -v
python3 -B research/penf_snap_integration/verify.py
python3 -B research/penf_snap_integration/verify.py --controller-only
python3 -B research/penf_snap_integration/verify.py --native
python3 -B research/penf_snap_integration/test_readiness.py --native -v
python3 -B research/penf_snap_integration/test_records.py --native -v
```

| Command | Additional local inputs | What it checks |
| --- | --- | --- |
| 264 unit tests | Repository Python sources, saved focus results and HSL reproduction record | Protocol, state transitions, [readiness](readiness/PLAN.md), [button ownership](test_button_ownership.py), [lock sequences](test_lock_sequences.py), [C1–C5 oracle](CONTRACT-ORACLE.md), notices, persistence, CLI, report safety. Discovery skips the GNU readiness and Fn1 boundary tests unless run with `--native`. |
| `verify.py` | Node.js for rendering when the pinned UI is available | Unit tests, model outputs, controller encoding, console, frame data, HSL source hashes, saved digests and available UI checks |
| `--controller-only` | [Pinned GNU engine](../penf_snap_focus/penf-build-verified.json) | Same checks plus isolated MN10300 decisions, virtual ownership and the complete replay without firmware |
| `verify.py --native` | Same engine and exact decoded stock image | All previous checks, bounded stock probes, integrated workflows, HSL descriptor comparisons, simulated RAM transfers and capture regressions |
| `test_readiness.py --native` | Same engine and image | Compare all five entry points to the independent oracle over 5,995 histories and 63,286 steps per entry point |
| `test_records.py --native` | Pinned engine and saved results | Replay 140 transport records and check the Fn1 pulse boundaries and packed clock state without a stock image |

The full run expects `toolchains/mn103-gnu-build/penf-mn103` and
`analysis/penf_3.1/00_0100_403a0020.decoded.bin`. The [stock
manifest](stock-evidence.json) pins both hashes. See
[REPRODUCING.md](../../REPRODUCING.md) and the [GNU
harness](../../docs/tooling/EMULATOR.md) for the existing toolchain.
The [focus research sources](../penf_snap_focus/README.md) and saved
evidence ship with this checkout. See the
[engine source inventory](ENGINE-SOURCES.md) for provenance and licensing.
The [current manifest](integration-r62.json) records the exact source
revisions by hash. [Round 62](ROUND-62.md) separates display reads from
event delivery. [Round 61](ROUND-61.md) verifies the native Fn1 inputs.
[Round 58](ROUND-58.md) checks effective pulse windows
and the phase 4 parser arguments. [Round 55](ROUND-55.md) adds a two-key regression
and separates the physical approval gates. [Round 54](ROUND-54.md)
covers zero-deviation SD rows and verified engine protection.
[Round 53](ROUND-53.md) checks GNU module regeneration and the two-lens
BIN plan. [Round 52](ROUND-52.md) covers SD profile generation,
BIN table previews and space for one to four lenses.
[Round 51](ROUND-51.md) checks distance logs and compares the lock
oracle with 158 saved cases. [Round 50](ROUND-50.md) checks distance labels and
photo presses released outside photo. [Round 49](ROUND-49.md) covers lock results, mode
changes and Fn1 warnings. [Round 48](ROUND-48.md) covers BIN row selection and
SD rejection. [Round 47](ROUND-47.md) describes the pulse minimum and
overlapping presets. The [earlier report](integration-evidence.json) is
retained for comparison. Keep Python assertions enabled.

Use [`--report` with an unused path](PLAN.md#reproduce-the-current-report)
to save a verified subset or the full comparison in `generated/`.
Reports and HTML files use exclusive creation. A mismatch
fails the run and leaves the baseline intact. Node.js checks logic with a
small DOM. Use [the local browser step](../../docs/tooling/OFFLINE_CHECKS.md#local-viewport-checks)
to measure layout with Chrome Headless Shell on PATH.

```sh
python3 -B tools/ci_offline.py browser
```

[Round 59](ROUND-59.md) checked 78 agreed mockup views and 296 historical
LCD/EVF views at each of 320, 420 and 820 px. To run one page with a
specific local executable, use [snap_flow/check.py](snap_flow/check.py)
with `--browser PATH` for the agreed design or `verify.py --browser PATH`
for the historical replay. Both use temporary profiles. Desktop Chrome
can impose a wider minimum viewport.

The [saved transport replay](test_records.py) checks 22 A3 replies and
null buffers, 12 retry histories, four D1 copy controls with and without
a stop, 35 length and prefix cases and 67 local
or remote timer cases from the [saved focus report](../penf_snap_focus/SF-010.md#reproduction). The synthetic
target deliberately matches even stale pulse values. Of the 67 timer
cases, three qualify and 64 stay pending. Recovery requires a fresh
query. The unit tests run the same inputs through the Python adapter.

The [offline CI runner](../../docs/tooling/OFFLINE_CHECKS.md) also checks
[stock coexistence](coexistence_stock/README.md), [lock and language
evidence](afl_assignments/README.md#reproduction) and the [stock-only
assessment](variants/README.md#reproduction) in separate processes.
The following regression suites are read-only inputs to this work.

```sh
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B tools/run_checks.py --native
```

## Interpretation

- [SF-013](BOUNDARIES.md) records the input snapshot, logical translation,
  A3 and D1 observations. The stock code can report a matching old buffer
  even with a zero return status.
- [SF-014](CONTROLLER.md) documents the isolated function, adapter and
  685 differential scenarios with 9,262 events. A separate
  [739-case comparison](CONTROLLER.md#interruption-ordering)
  varies interruption order and checks recovery after an unsequenced switch.
  [Remount and mode indications](CONTROLLER.md#remount-and-mode-indications)
  withdraw confirmation before fresh selection. Request identity, a matching
  live transfer,
  a subsequent independent stop and a fresh post-stop inquiry are all required.
- [SF-015 and SF-016](workflow.py) join bounded stages in host code. The
  [virtual body](body.py) owns the proposed menu while open, can assign
  Fn1 and Fn2 in photo mode, and preserves release ownership across
  mode changes. Sleep and restart clear held keys. Resetting the
  [input counter](CONTROLLER.md#input-counter-and-sleep) requires a drained
  input stream. After restart both keys pass through to stock until
  reassigned. Only the distance persists in the separate in-memory
  versioned record. Infinity is JSON `null`.
- [SF-017](COEXISTENCE.md) documents stock release and AFL boundaries,
  mode restoration, COLOR routing, HSL descriptors and capture tests.
  The [lock checks](CONTROLLER.md#lock-comparison-coverage) cover 1,612
  assignment cases. Both virtual adapters also run against an
  [independent oracle](lock_oracle.py) on the host. The
  [strict input checks](ROUND-49.md#lock-comparisons) inject
  488,048 anomalies at 20,952 positions in conforming button and lock
  histories. Both adapters discard the draft, release all claims and
  require fresh manual clearance after an invalid edge.
  Two [bank tests](COEXISTENCE.md#bank-witnesses) run the stock RAM
  store routine in the simulator. The 57 synthetic controller calls
  check harness isolation with a read-only snapshot.

No experiment executes the camera as a continuous system. The physical
switch mapping, a stop tied to the actual motor request, optics at each
preset, lens limits, timing, real storage, rendering and AF behaviour
on a body remain unresolved. The [first target](variants/README.md)
preserves stock COLOR. No combined HSL variant is planned. The
[physical plan](../penf_snap_focus/physical/TEST-PLAN.md) schedules
[phase 2](../penf_snap_focus/physical/PHASE2-SHELL-OPEN-CLOSE.md) before
manual reference photos and controls. Each action needs separate approval.
