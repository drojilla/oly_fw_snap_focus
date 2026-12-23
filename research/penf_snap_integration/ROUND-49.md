# PEN-F 3101 lock release and mode changes

Olympus PEN-F E122 stock 3.1 build 3101, starting at `4cfb0d2`.
Both virtual adapters agree with the extended [lock oracle](lock_oracle.py).
A failed ordinary AFL release revokes clearance. A new Fn1 press in
video or during a mode change cannot clear an earlier photo warning.
The controller, camera input models and both HTML pages are unchanged.

## What was already covered

Line numbers in this table refer to `4cfb0d2`. Paths are relative to
[this directory](README.md), [focus](../penf_snap_focus/README.md) or
the [prototype directory](../../docs/focus/pen-f/prototype/index.html).
The two desktop pages have different controls.

| Item | Implementation at the starting revision | Existing test and remaining gap |
| --- | --- | --- |
| 21, service result and handler | `snap_focus_locks.py:98-130,241-270` distinguishes the handler and the two results. `lock_oracle.py:31,59-66` assumed successful cleanup. | `lock_checks.py:76-119` checks saved observations. `test_lock_routing.py:493-502` checks a failed AEL release. The oracle lacked the failed AFL release and handler comparison. |
| 26, reassigned Fn1 | `snap_focus_locks.py:288-309` requires a stock photo press to remove the warning. | `test_lock_sequences.py:568-590` already exercised an orphan up and recovery in photo. The intervening Fn1 tap outside photo was missing. |
| 30, lock walks | `snap_focus_locks.py:501-507,607-624` checks photo and menu eligibility. `lock_oracle.py:68-76` only distinguished setup. | `test_lock_routing.py:443-450` checks individual contexts. `test_lock_sequences.py:123-161` lacked mode changes across the walks. |
| Last setting warning | `index.html:372-401` and `snap-flow.html:714-735,770-777` check mount support before retrying the selected distance. See `snap_focus_controller.py:182-185` and `native_controller.py:53-59`. | `dom_test.js:365-401`, `test_lab.py:313-338` and `test_readiness.py:369-379` cover grey presets, unsupported lenses and both warnings. The historical page already tested Engaged. Added Unknown. |
| Remount after a focus error | `snap_focus_session.py:141-145` and `index.html:325,392-397` treat all three error states as interrupted selections. | `dom_test.js:138-157` and `test_readiness.py:421-428` cover Focus error, Timed out and Out of tolerance. The strip only models Focusing and Ready as active (`snap-flow.html:508,698-707`). `test_lab.py:145-153` covers both. |
| Idle remount and input fault | `snap_focus_session.py:46-47,141-150`, `index.html:392-400,607-619` and `snap-flow.html:698-707` preserve an input ID fault across a remount. | `dom_test.js:316-339` and `test_lab.py:206-226` cover missing safety and pending bracket work. `test_contract_oracle.py:570-578,1076-1098,1202` already generates and checks four idle remount histories. |
| Nominal lens after SD fixtures | `browser.js:99-109` already restored Attached and dispatched the change. | The next check at `browser.js:110-116` switched mounts again. Added a direct check of Attached, Off and the nominal condition text before that switch. |
| Shared rejection marker | `readiness/adapter_inputs.py:6` and `calibration_loading/test_evidence.py:12` both import `calibration_loading.calibration_file`. | `calibration_loading/test_evidence.py:50-62` checked identity within one consumer. The new comparison in `test_readiness.py` loads both in one process, verifies shared function and sentinel identity and checks all 21 rejected inputs. |

A setting warning clears to **Off** on a supported lens even with a
grey selection or a clutch that is not released. The next Fn1 press
checks the selection. With no supported rows a direct setting warning
becomes **Lens not supported**. Fn1 already checks support on the first
press. A numbered coverage gap can leave Off after remount. An input
without an ID leaves **Unavailable** until fresh clearance. Escaped
bracket work also requires independent reconciliation.

## Lock comparisons

The [service matrix](test_lock_sequences.py) crosses four initial states,
four keys, eight assignments, three handlers and independent success or
failure on down and up. These 1,536 pairs use the symbolic inputs from
the [assignment study](afl_assignments/README.md). Split and mixed
actions remain synthetic controls.

With Snap off, an ordinary successful AFL down requests `AFL1` and
records the key. An up with result 1 requests `AFL0`, sets
`withdraw=True` and removes the matching key warning. Focus work stays
pending and clearance stays false. A failed down or an alternate or
target AF request creates no ordinary AFL release obligation.
The ordinary guard can deny an action that another handler maps to AFL.

The 16 reassignment cases start with a missing Fn1 release generation.
They vary video or a pending mode change, release before or after return
to photo, the shortcut assignment and an absent or unrelated lookup.
Both adapters retain exactly `{0x5C}`. Recovery requires a matched stock
photo press and release, reconciliation and a fresh manual clear.

Each of the 240 single-key and 512 two-key walks runs five ways.
The original walk keeps its starting photo or setup context. Two runs
stay in video or in a pending mode change. Two return to photo after
the first down, with the original key held. Video leaves the photo
application. A pending dial change keeps the application in photo while
blocking photo actions. Both invalidate clearance. The oracle compares
the original press context, owners, service order, exposure latch and
slot, warnings, clearance and focus work at every step.

| Generator per host | Histories | Valid steps | Injected faults | Later releases |
| --- | ---: | ---: | ---: | ---: |
| [One lock](test_lock_sequences.py) | 1,200 | 4,800 | 111,600 | 82,800 |
| Two locks, both release orders | 2,560 | 15,360 | 358,400 | 473,600 |
| [Buttons, turns and setup](test_button_ownership.py) | 192 | 792 | 18,048 | 18,480 |
| Total | 3,952 | 20,952 | 488,048 | 574,880 |

These are separate from the [contract sweep](test_contract_oracle.py)
and the service matrix. The generator snapshots each synthetic prefix
in memory and restores it separately for each fault. It loads no
external serialized test state.

## Verification

The [integration record](integration-r49.json) differs from
[round 48](integration-r48.json) in four source hashes only
(`lock_oracle.py`, `browser.js`, `dom_test.js` and `verify.py`).
The [space study](code_space/evidence.json) and
[linked captures](code_space/linked.json) refresh input and source
hashes only. The isolated controller remains 2,526 bytes. The two
[preview pins](preview.py) still match the historical page.
At `4cfb0d2`, `preview.py:15-17,24-35` pins and checks blob
`07aa0f5d79015251d9fed2afc4a8a2b9922435e1` by its content hash.
`test_lab.py:418-424,450-456` verifies the embedded replay and rejection
of a modified source. No pin change was necessary.

| Check | Coverage |
| --- | --- |
| Focus and loading | 312 main tests, 56 supplementary checks and 17 loading tests |
| Upstream | 63 default tests and 87 with GNU |
| Integration | 260 tests with GNU. The input-free run skips the GNU readiness test. |
| Input contract | 77,336 histories and 332,600 steps per host adapter, zero differences |
| Readiness | 5,995 histories and 63,286 events per path, 605,495 additional inputs per host |
| GNU readiness | 9,564 distinct calls, 613 additional host histories and 8,032 inputs |
| Controller | 685 scenarios, 9,262 events, 2,692 routing cases and 140 transport records |
| Compact copies | 35,461 events and 5,441 distinct GNU inputs for each copy |
| Regression | 788 integration checks, 1,105 bounded focus cases, 291 deferred switch cases and 192 additional queue rotations |
| Desktop | 64 embedded frames, 148 integration frames and 296 LCD/EVF views at each of 320, 420 and 820 px |

The separate lock replay passed all 26 methods with 361 distinct GNU
state and event pairs. The cache reused 1,407,435 identical calls.

## Reproduction

Run at repository root with Python 3.12, Pillow, Node.js and the
[pinned local inputs](readiness/PLAN.md#coverage-and-reproduction).
The browser command uses a local Chrome Headless Shell.

```sh
focus=research/penf_snap_focus
lab=research/penf_snap_integration
python3 -B docs/focus/pen-f/prototype/replay.py "$focus"
sh "$focus/run_focus_checks.sh" --offline
python3 -B "$lab/verify.py"
python3 -B -S tools/check_snap_counts.py
python3 -B tools/ci_offline.py
python3 -B "$lab/verify.py" --browser "$(command -v chrome-headless-shell)"
python3 -B tools/run_checks.py --native
sh "$focus/run_focus_checks.sh" --compare
python3 -B "$focus/calibration_loading/probe.py" --compare
python3 -B "$lab/test_records.py" --native
mkdir -p "$lab/generated"
run=$(mktemp -d "$lab/generated/r49.XXXXXX")
python3 -B "$lab/verify.py" --native --report "$run/integration.json"
cmp "$run/integration.json" "$lab/integration-r49.json"
python3 -B "$lab/code_space/probe.py" --compare
python3 -B -S "$lab/code_space/link_layout.py" --compare
python3 -B -S "$lab/code_space/binutils_check.py" --build toolchains/mn103-binutils-build
```

The following additional replay uses the isolated GNU controller in
the virtual body throughout the lock suite. The host still classifies
keys and supplies all service results. The controller receives synthetic
events only. Cache identical immutable state and event pairs within this
run, as in the [readiness replay](test_readiness.py).

```sh
(cd research/penf_snap_integration && python3 -B - <<'PY'
from functools import lru_cache
import unittest
from unittest.mock import patch
import test_button_ownership as buttons
import test_lock_sequences as locks
from evidence import verify_engine
from lock_checks import fixtures
import native_controller

def native_fixtures(_, **options):
    return fixtures(True, **options)

verify_engine()
cached = lru_cache(maxsize=None)(native_controller.run_event)
suite = unittest.defaultTestLoader.loadTestsFromModule(locks)
with patch.object(buttons, "fixtures", native_fixtures), \
     patch.object(locks, "fixtures", native_fixtures), \
     patch.object(native_controller, "run_event", cached):
    result = unittest.TextTestRunner(failfast=True, verbosity=2).run(suite)
    assert result.wasSuccessful() and not result.skipped
print(cached.cache_info())
PY
)
```

## Additional host checks

Round 55 added this comparison to [the lock suite](test_lock_sequences.py).
Run the regression from the repository root with the following command.

```sh
(cd research/penf_snap_integration && python3 -B -m unittest -v test_lock_sequences.LockSequences.test_two_keys_pressed_in_different_modes_and_released_in_photo)
```

In 12,288 separate two-key histories, the first press starts in photo.
The second starts in video or during a dial transition. Both are still
held on return to photo. Both release orders agree across the three
handlers and four result pairs. These histories add no injected faults
to the table above.

```sh
(cd research/penf_snap_integration && python3 -B - <<'PY'
from copy import deepcopy
from itertools import product
from test_lock_sequences import AWAY, BINDINGS, FIXED, KEY, LockSequences, Oracle, enter, fixtures

case = LockSequences()
pairs = 0
for state, base in fixtures(False):
    for away, first, second, reverse, handler, down, up in product(
            AWAY, BINDINGS, BINDINGS, (False, True), ("ordinary", "alternate", "target"),
            (0, 1), (0, 1)):
        pair = deepcopy(base)
        model = Oracle(state, False, 2 if state == "off" else 4)
        keys = [(FIXED, first, 10), (KEY, second, 11)]
        case.deliver(pair, model, FIXED, first, 10, 10, "down", context=handler, result=down)
        enter(pair, away)
        model.enter(away)
        case.check_state(pair, model)
        case.deliver(pair, model, KEY, second, 11, 11, "down", context=handler, result=down)
        for key, route, start in keys:
            case.deliver(pair, model, key, route, start + 2, start, "repeat", context=handler)
        enter(pair, "photo")
        model.enter("photo")
        case.check_state(pair, model)
        if reverse:
            keys.reverse()
        for seq, (key, route, start) in enumerate(keys, 14):
            case.deliver(pair, model, key, route, seq, start, "up", context=handler, result=up)
        pairs += 1
assert pairs == 12288
print(pairs, "mixed-context two-key histories matched")
PY
)
```

As a negative control, each of the following three simulated regressions
triggered an assertion. The replacements last only for the test call.

```sh
(cd research/penf_snap_integration && python3 -B - <<'PY'
from unittest.mock import patch
from test_lock_sequences import LockSequences
from snap_focus_locks import Locks
import test_readiness
from calibration_loading import test_evidence

def rejected(name, run):
    try:
        run()
    except AssertionError:
        print("Detected", name)
    else:
        raise AssertionError("Undetected " + name)

old = Locks._release
def omit_failure(self, key, prior, failed):
    return old(self, key, prior, False if prior.release_afl else failed)

def lose_warning(self, key, prior, failed):
    if not prior.photo:
        self.focus_keys.discard(key)
    return old(self, key, prior, failed)

with patch.object(Locks, "_release", omit_failure):
    rejected("omitted AFL withdrawal", LockSequences().check_service_results)
with patch.object(Locks, "_release", lose_warning):
    rejected("premature warning removal", LockSequences().test_orphan_cannot_reconcile_a_possible_stock_afl)
with patch.object(test_evidence, "REJECTED", object()):
    rejected("distinct REJECTED", test_readiness.Readiness().test_bad_sd_disables_every_distance_including_usable_rows)
PY
)
```

## Input and result hashes

| Record | SHA-256 |
| --- | --- |
| Main 0100 | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| GNU MN10300 engine | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |
| Integration | `48946bac5f4bedfc671c2b5ae2d550e1d2112b5e1b3e5db10360606048dbd87d` |
| Lock sequence tests | `7c2efb6adbca965e37c29ceda36ced34a28f01cf561be3c8f371469a2a0570ec` |
| Readiness tests | `a67cc51f50107bcc8fc022dd5d3cb4b0259a80844b4f94576cbbfe05d60e6583` |
| Code space | `ba5f0b378c25b9a5a809316b0d3c721747102640f3f57fa159589c2020ce40d4` |
| Linked captures | `af6809f79bdab849acfd809b3f53dd43f30f5c751731f805dabe88daa41e4137` |
| Historical page | `53d7638d98026ada8530d73d59e2238d511a3d9be95372103aa22cf4eef6f41b` |
| Strip page | `0932bf4a810838ddcf7d5922b0b23344be77b26f5f31f66f435a17157f89b1d6` |

No new stock disassembly or camera tests. Real input order, AFL cleanup,
optical focus and physical LCD/EVF presentation remain unverified.
No firmware output or change to HSL, boot, updates or camera calibration.

## Proposed index entries

The two permitted links in the offline plan and status now point to
round 49. The coordinator can apply these lines in the shared documents.
Keep the historical round 23 counts with that round.

```md
<!-- research/penf_snap_focus/README.md -->
- [Check lock ownership and release across mode changes](../penf_snap_integration/ROUND-49.md#lock-comparisons)

<!-- research/penf_snap_focus/OFFLINE-PLAN.md and SNAP-FOCUS-STATUS.md -->
| SF-017 | The [lock oracle](../penf_snap_integration/ROUND-49.md#lock-comparisons) checks 240 one-key and 512 two-key histories in five mode sequences each. The [live press table](../penf_snap_integration/code_space/README.md#other-read-only-data-writable-state-and-stack) budgets 384 bytes for 24 keys. |

<!-- RESEARCH.md -->
- [PEN-F 3101 lock release](research/penf_snap_integration/ROUND-49.md) checks failed AFL cleanup and Fn1 warnings across video and pending mode changes.

<!-- ROADMAP.md -->
- [x] Compare [lock service results and held keys](research/penf_snap_integration/ROUND-49.md) across photo, video and pending mode changes offline.

<!-- research/penf_snap_integration/PLAN.md -->
## Round forty-nine digest changes

The [round 49 comparison](ROUND-49.md) checks 1,536 service pairs and 16 reassignment cases. The button and lock generators inject 488,048 faults and check 574,880 subsequent releases per host. The round 49 record changes four source hashes only. Use `verify.BASELINE` for the [current comparison](#reproduce-the-current-report).
```
