# Round 62 · Reading Snap Focus between events

On Olympus PEN-F E122 stock 3.1 build 3101, the offline models now
evaluate each frame against the last delivered event. Reproduced at
`3fcd55f`, the old session started at 100, painted at 110 and rejected a
queued ACK at 105. The paint had advanced the controller clock to 110.
The next frame showed Unavailable and restored the previous focus mode.
The same input now accepts the ACK. A stop and a fresh, complete query
are still required for Ready.

## What commits time

The [controller](../penf_snap_focus/snap_focus_controller.py) records
the start time in `begin`. Timed event handlers use `observe_time` to
check the current delivery against that clock. A TICK can advance time
without a payload. Delivery time and source sequence are independent.
Even an old payload can arrive on a new tick. The usual sequence and
identity checks still prevent it from supplying fresh confirmation.

For a live attempt started at 100 with deadline 200, each row below
continues the preceding row.

| Action | Result | Last event time |
| --- | --- | ---: |
| Paint at 110 twice | Focusing | 100 |
| Paint at 200 or 250 | Timed out for that frame | 100 |
| Deliver a successful ACK at 105 | Accept the completion | 105 |
| Paint at 104 | Unavailable for that frame | 105 |
| Deliver a qualifying stop at 105 | Accept the stop | 105 |
| Deliver a tick at 200 | Latch timeout | 200 |
| Deliver a tick at 110 | Timeout remains terminal | 200 |

If the next **event** after the stop is instead at 104, the clock has
regressed. The controller rejects further progress and the session
withdraws the selection, restores the previous mode and keeps the
Unavailable notice. A successful new selection starts a fresh clock.
A transfer error recorded before expiry keeps its priority.

The [session test](../penf_snap_focus/test_snap_focus_session.py) also
delivers a lock key at 105 after a paint at 110. Repeated reads,
including invalid samples and reads past expiry, preserve the pending
request and its blocked-button notice. An in-time callback can still
confirm. A paint at the deadline always withholds Ready.

## Review of readers and event producers

| Path | Finding and change |
| --- | --- |
| [Python controller](../penf_snap_focus/snap_focus_controller.py) and [readiness predicate](../penf_snap_focus/snap_focus_model.py) | `state(now)` uses a pure clock check. The readiness predicate already evaluated its arguments without writes. |
| [Session](../penf_snap_focus/snap_focus_session.py) and [virtual body](body.py) | Mode restoration and editor closure belong to events. Use `session.observe_time(now)` or `body.observe(Op.TICK, now=now)` to deliver a tick. Both displays project a supplied time. Omitting it on the body selects the last event result. |
| [Notice](../penf_snap_focus/snap_focus_locks.py) | `paint` leaves the UI clock, generation and owner intact. A warning masks the notice for that view. Loss of focus continuity withholds Ready. Deliver actual warnings, timer ticks or loss with `observe_ui` so they take effect even if no frame is drawn. |
| [GNU controller](native_controller.py) and [compact copies](code_space/compact.py) | Only event delivery reaches the native clock branches. A body paint reads the last returned state and issues no TICK. No native instruction, ABI or layout change. |
| [ABI reference](reference.py) and [timed log](../penf_snap_focus/focus_replay.py) | The adapters previously relied on `state` to commit time. They now pass the event time explicitly, including for a shot, ignored completion or tick. |
| [Readiness replay](test_readiness.py), [routing](routing.py) and [input comparisons](test_contract_oracle.py) | Explicit ticks replace paints that previously simulated events. The [readiness oracle](readiness/oracle.py) already advances on updates. The independent button and lock oracles advance on inputs. The [frozen historical comparison](readiness/replay_base.py) retains its original sources and results. |
| [Agreed mockup](../../docs/focus/pen-f/prototype/snap-flow.html) | Its renderer already limits changes to the view. A timer callback simulates confirmation. Repeated renders preserve the pending callback and selection. |
| [Historical page](../../docs/focus/pen-f/prototype/index.html) and [preview generator](preview.py) | Manual event handlers apply conditions and clear obsolete lens warnings. The renderer leaves the request alone. The generated view reattaches a live notice on redraw without restarting or cancelling its timer. Frame selection, manual changes and timer callbacks remain explicit events. |

The [adapter test](test_records.py) checks the 108-byte packed state
after START, STOP and the terminal event for both timeout and regression.
The [trace comparison](traces.py) checks all 27 words on each GNU call.
The [editor tests](test_button_ownership.py) preserve the strip, menu
and setup draft through an invalid paint, then check withdrawal on a real
backwards event. The [tooling tests](../../tests/test_ci_offline.py)
skip the script syntax check cleanly when Node.js is absent.

## Verification

The [round 61 checks](ROUND-61.md) ran in this worktree alongside the
clock changes. All input rows, times, manual clearances and stop signals
are synthetic. The native evidence comes from bounded GNU MN10300
execution with the existing models. Stock component identities and
HSL sources were checked offline. No camera access or firmware output.
Physical timestamp sources, timer wrap, display delivery, safe travel
and optical accuracy remain unverified.

| Check | Result |
| --- | --- |
| Offline CI | 22 steps, 864 passing test executions and two expected skips, including repeated suites in the counts |
| Published counts and links | Counts matched discovery and the manifest. Checked 3,248 local links including 1,271 fragments in 125 Markdown files |
| Upstream | All 87 tests passed with native execution enabled |
| Focus | 314 main tests and 56 supplementary checks |
| Integration discovery | 262 passed and two GNU tests skipped in the input-free run. All 264 passed with GNU enabled |
| Native records and readiness | Seven record tests and 22 readiness tests, including 9,564 distinct calls and 613 body histories with 8,032 host inputs |
| Host adapters | 77,336 histories and 332,600 steps each, zero differences |
| Display sampling | 1,440 paired reads with identical views and unchanged serialized state |
| Controller | 685 scenarios, 9,262 events, 2,692 routing cases and 148 display frames |
| Stock and HSL regressions | 788 comparisons passed. The full GNU report matched `verify.BASELINE` byte for byte |
| Chromium 146.0.7680.31 | 1,122 views in total, 296 historical LCD/EVF views and 78 agreed views at each of 320, 420 and 820 px |
| Focus evidence | 130 stock window hashes, 1,105 main cases, four additional parser cases, 291 deferred switch cases and 192 marked queue rotations |
| Fn registration | 24 snapshots, 12 deliveries and eight forwarding cases matched |

The final native check ran test discovery with `--native` and
`verify.run(native=True)` in separate processes. The combined command
below reproduces both checks. The [current manifest](integration-r62.json) retains all the behavioural
results in [round 58](integration-r58.json). Ten source digests, the
historical page blob and hash, and three rendered page hashes changed.
The embedded 64 frames and both label sets are unchanged. Only hashes
changed in the four dependent size and layout reports.

| Input or report | SHA-256 |
| --- | --- |
| Main 0100 | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| GNU MN10300 engine | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |
| Isolated controller, 2,526 bytes | `fd2bfb7f103c7f25b4c2a71231e750939ca69471b5b09d1063c5811fc5b1c408` |
| Agreed mockup | `194fe20d596c1b77fcc4b2f14359ff089404d7be233a606c060fee967247ca9a` |
| Historical page | `8b8f5ea25f1bf1a96571020b6d2998145f78bfe59bf7fe2af765594c3b319c27` |
| Integration | `808ee32ee702d2470f741e25607eb76052fae84fc0cadc3be66819e51b435519` |
| [Space study](code_space/evidence.json) | `7c37abfff050cc69eb345832fd6f932a4d29f8d3ed0cd665cf0b9ae129cba920` |
| [Linked sections](code_space/linked.json) | `36bada5f47c3b2e3f595bcb60c996a2f34969253801d6063b709c5b8114e928e` |
| [Lens layouts](code_space/lens_layouts.json) | `3eedf7d5280cfbb1e10b5765e36c71c12047ba370afd77e5f4413cee43bf239a` |
| [Object sizes](code_space/native_sizes.json) | `746cfba9a3ec23036ed06d80e3f0b32868a8cac5cee9add8975e256038c65947` |

## Reproduction

Run from the root with the [offline prerequisites](../../docs/tooling/OFFLINE_CHECKS.md).
The browser step requires a local `chrome-headless-shell` on PATH.
The remaining comparisons require the [pinned local inputs](README.md#checks)
and [GNU binutils](code_space/README.md#gnu-binutils-elf-check).

```sh
focus=research/penf_snap_focus
lab=research/penf_snap_integration
space=$lab/code_space
python3 -B docs/focus/pen-f/prototype/replay.py "$focus"
sh "$focus/run_focus_checks.sh" --offline
python3 -B "$lab/verify.py"
python3 -B tools/ci_offline.py published_counts
python3 -B tools/ci_offline.py
python3 -B tools/ci_offline.py browser
python3 -B tools/run_checks.py --native
sh "$focus/run_focus_checks.sh" --compare
python3 -B "$lab/test_records.py" --native
python3 -B "$lab/test_readiness.py" --native
python3 -B "$lab/verify.py" --native
python3 -B -S "$space/probe.py" --compare
python3 -B -S "$space/link_layout.py" --compare
python3 -B -S "$space/lens_layouts.py" --compare
python3 -B -S "$space/native_sizes.py" --build toolchains/mn103-binutils-build --compare
python3 -B -S "$space/binutils_check.py" --build toolchains/mn103-binutils-build
```

For the additional display sweep, run from the root with the pinned
GNU engine. Each pair consists of the virtual body and the session.

```sh
cd research/penf_snap_integration
python3 -B - <<'PY'
from itertools import product
from pickle import dumps
from evidence import verify_engine
from lock_checks import fixtures

verify_engine()
count = 0
for native in (False, True):
    for status, pair in fixtures(native):
        body, session = pair
        before = dumps(pair)
        for now, ms, warning, neutral in product(
                (0, 3, 7, 9, 10, 102, 103, 104, 0xffffffff),
                (0, 10, 1000, 0xffffffff, None), (False, True), (True, False)):
            args = dict(ui_ms=ms, warning=warning, focus_neutral=neutral)
            assert body.display(now, **args) == session.display(now, **args), (native, status, now, args)
            assert before == dumps(pair), (native, status, now, args)
            count += 1
assert count == 1440
PY
```
