# PEN-F 3101 input contract oracle

Both host adapters match the corrected [independent oracle](contract_oracle.py)
in **53,682 histories and 168,458 steps per adapter**. The comparison uses
the [round twenty-three contract](CONTROLLER.md#shared-input-clock) at
`d493d5448a0df5bf330416f7e1dc0f4a2924ba8b`. Neither adapter changed.
The rules below explain the result independently of agreement between
the two adapters, which share input handling.

## Triage against round twenty-three

Each divergent history counts once at its first differing step. All counts
are per adapter. The original comparison at
`d4278cb764a690e5e341e72c692625b0783b850e` produced 15,330 differing
steps. The corrected comparison produced zero. In both runs the raw
body and logical session agreed with each other at every step.
The earlier 50,612 differences were measured against the pre-contract
adapters at `a46960cf9f4befa2cfbe567cdda76bb78410e181`. The report in
`d4278cb` preserves that historical comparison.

| Class | Original histories | Only the clock differed throughout | Other fields differed at least once | Remaining |
| --- | ---: | ---: | ---: | ---: |
| A · Adapter bug | 0 | 0 | 0 | 0 |
| B · Oracle bug | 5,333 | 3,440 | 1,893 | 0 |
| C · Undecided by the round twenty-three text | 0 | 0 | 0 | 0 |

| Class B cause at first difference | Histories | Clock only throughout | Other fields | Rule and correction |
| --- | ---: | ---: | ---: | --- |
| Orphan after a fault | 3,278 | 3,164 | 114 | C4 and C5 empty the entire press table. The old oracle kept records with stock as owner and accepted later continuations. |
| Second down on a live key | 317 | 16 | 301 | C2, C4 and B4 require an idle key. Reject the second down even with a fresh matching ID. Discard the draft and all owners. |
| Matching continuation across setup | 1,123 | 260 | 863 | C3, B1 and B4 keep the owner and generation through entry, cancellation, application and draft loss on stock AFL. The old oracle cleared every hold. |
| Assigned shortcut during an input fault | 615 | 0 | 615 | C4 withdraws Snap until fresh clearance. The old oracle consumed Fn1 or cycled the preset with Fn2. Both keys belong to stock during the fault. |

### Why these cases are decided

- **Order.** C1 advances the clock only for a complete valid input.
  Reserving a fresh sequence on a rejected edge would lose the next
  legitimate input with that ID. A valid stock edge advances the clock.
  An abandoned release reaches stock as an orphan and leaves the clock
  unchanged. The clock differences all follow from edge validity.
- **Second down.** Inferring a missing up and replacing the press
  permits an extra action. [B4](CONTROLLER.md#button-ownership) requires
  withdrawal instead. This prevents a second edit or selection. The
  rule precedes lock classification. A rejected AFL down can still
  reach stock and require independent focus reconciliation.
- **Setup.** The original brief's C5 retired holds on setup entry and
  exit. That wording conflicts with the published round twenty-three
  [B1 and B4](CONTROLLER.md#button-ownership). The comparison follows
  those published rules. Retiring holds would withdraw on the next matching
  continuation, even the up of the OK that just applied a valid edit.
  It would also let a second down appear fresh. Keep the owner across
  setup, do no work on repeat or long, and reject any mismatch or second
  down. This preserves one action per press and fails closed on uncertain
  identity. No synthetic up is needed. A conforming stock AFL down can
  [cancel the draft](CONTROLLER.md#lock-inputs-in-the-proposed-setup-menu)
  without erasing any presses or certifying focus clearance.
- **Recovery.** The [round summary](../penf_snap_focus/OFFLINE-PLAN.md)
  returns all keys to stock on an anomaly. C4 and the
  [shortcut rules](CONTROLLER.md#fn1-and-fn2-as-snap-shortcuts) keep
  Unavailable latched even from idle. Treating it as a dismissible
  [ordinary interruption](../penf_snap_focus/SF-011.md#logical-key-and-switch-events)
  would allow edits before clearance. Keep setup and shortcuts blocked.
  A fresh clear in settled photo mode on the current mount leaves Snap
  off. A later fresh Fn1 can start immediately. A stock focus conflict
  still needs a separate witness, absent from these fixtures.

## First differences

The original 33 field combinations appear below. The 3,302 histories
starting with just `-clock` split into two rows by edge kind. For each
row the example reproduces the first difference with the original oracle.
A sign describes the adapter relative to that oracle. Plus means true,
present or a higher clock. Minus means false, absent or a lower clock.
`distance` means unequal committed presets. The column of counts covers
all histories with that first difference and cause.

Start in MF at 2 m with clearance and input clock 4. Add Fn for assigned
shortcuts and setup for an open draft. `UP 5` is down with sequence and
generation 5. `UP repeat 6/5` carries sequence 6 and generation 5.

| Class and cause | Histories | First fields | Start | Events in order |
| --- | ---: | --- | --- | --- |
| B · Orphan | 3,278 | `-clock` | off | `UP 10 → UP 10 → UP repeat 11/10` |
| B · Second down | 56 | `-clear -clock` | off | `UP 5 → UP 6` |
| B · Second down | 54 | `-active -clear -clock` | pending | `UP 5 → UP 6` |
| B · Second down | 52 | `-active -ready -clear -clock` | ready | `UP 5 → UP 6` |
| B · Second down | 28 | `-consumed -active -clear -draft -clock` | pending + setup | `UP 5 → UP 6` |
| B · Second down | 27 | `-consumed -clear -draft -clock` | off + setup | `UP 5 → UP 6` |
| B · Second down | 26 | `-consumed -active -ready -clear -draft -clock` | ready + setup | `UP 5 → UP 6` |
| B · Second down | 24 | `-clock` | off | `AFL 5 → AFL 6` |
| B · Second down | 13 | `-clear -draft -clock` | off + setup | `FN1 5 → FN1 6` |
| B · Second down | 13 | `-active -ready -clear -draft -clock` | ready + setup | `FN1 5 → FN1 6` |
| B · Second down | 12 | `-active -clear -draft -clock` | pending + setup | `FN1 5 → FN1 6` |
| B · Second down | 3 | `-consumed -clear -clock` | off + Fn | `FN1 5 → FN1 6` |
| B · Second down | 3 | `-consumed -active -clear -clock` | pending + Fn | `FN1 5 → FN1 6` |
| B · Second down | 3 | `-consumed -active -clear distance -clock` | pending + Fn | `FN2 5 → FN2 6` |
| B · Second down | 1 | `-draft -clock` | off | `AFL 6 → HALF 7 → open → HALF 10` |
| B · Second down | 1 | `-consumed -draft -clock` | off | `DOWN 6 → AFL 7 → open → DOWN 10` |
| B · Second down | 1 | `-consumed -clear distance -clock` | off + Fn | `FN2 5 → FN2 6` |
| B · Setup | 278 | `+clock` | off + setup | `AFL 5 → AFL repeat 6/5` |
| B · Setup | 215 | `+consumed +clear +clock` | off + setup | `OK 5 → OK repeat 6/5` |
| B · Setup | 205 | `+consumed +active +clear +clock` | pending + setup | `OK 5 → OK repeat 6/5` |
| B · Setup | 204 | `+consumed +active +ready +clear +clock` | ready + setup | `OK 5 → OK repeat 6/5` |
| B · Setup | 47 | `+active +ready +clear +draft +clock` | ready | `UP 5 → open → UP repeat 6/5` |
| B · Setup | 43 | `+active +clear +draft +clock` | pending | `UP 5 → open → UP repeat 6/5` |
| B · Setup | 40 | `+clear +draft +clock` | off | `UP 5 → open → UP repeat 6/5` |
| B · Setup | 24 | `+active +clear +clock` | pending + setup | `FN1 5 → close → FN1 repeat 6/5` |
| B · Setup | 20 | `+clear +clock` | off + setup | `FN1 5 → close → FN1 repeat 6/5` |
| B · Setup | 18 | `+active +ready +clear +clock` | ready + setup | `FN1 5 → close → FN1 repeat 6/5` |
| B · Setup | 12 | `+consumed +active +clear +draft +clock` | off + Fn | `FN1 5 → open → FN1 repeat 6/5` |
| B · Setup | 5 | `+draft +clock` | off | `AFL 5 → open → AFL repeat 6/5` |
| B · Setup | 5 | `+consumed +clock` | off + setup | `RIGHT 5 → AFL 6 → RIGHT up 7/5` |
| B · Setup | 5 | `+consumed +clear +draft +clock` | off + Fn | `FN2 5 → open → FN2 repeat 6/5` |
| B · Setup | 2 | `+consumed +active +ready +clear +draft +clock` | ready | `AFL 5 → open → AFL repeat 6/5` |
| B · Shortcut | 345 | `-consumed` | off + Fn | `UP repeat 5/3 → FN1 6` |
| B · Shortcut | 270 | `-consumed distance` | off + Fn | `UP repeat 5/3 → FN2 6` |

### Effects after the first difference

These effects do not add histories to the totals. Each is class B.

| Later field | Histories | Start and minimal events | Explanation |
| --- | ---: | --- | --- |
| `-assignment` | 3 | Off, setup, unassigned. `DOWN 5 → DOWN 7 → RIGHT 8 → OK 9` | C4 at 7 leaves the assignment off. The old oracle moved to the assignment row and committed on. |
| `+assignment` | 3 | Off, setup, assigned. Same four events. | The same rejection keeps the assignment on. |
| `draft-edit` | 10 | Pending, setup, unassigned. `FN1 7 → close → FN1 up 10/7 → open` | The up belongs to stock. The new draft reflects the still active selection. The old oracle treated the up as an orphan and reopened with Snap disabled. |

The historical `commit` group includes two DOWN presses with no up.
It tests rejection under C2. Two separate positive controls now insert
the matching up. From Ready with shortcuts assigned, `DOWN 5 → MAIN 6 →
DOWN up 7/5 → DOWN 8 → RIGHT 9` followed by `OK 10` applies 2.5 m and
unassigns the shortcuts. `MENU 10` keeps 2 m and the original assignment.

## Reproduction and limits

Run from the repository root. The [test](test_contract_oracle.py) runs
nine independent hand-written tests and one differential test including
the two additional six-step controls outside the fixed corpus.

```sh
python3 -B -m unittest research/penf_snap_integration/test_contract_oracle.py
git hash-object research/penf_snap_integration/contract_oracle.py research/penf_snap_integration/test_contract_oracle.py
```

| Revision | Oracle Git blob | Test Git blob |
| --- | --- | --- |
| Original at `d4278cb` | `c2ed23850a1732bf2f3bda3dabd7cca177304bf8` | `4870e2ed7e2fc23c977a471f4d8552dbd9646c97` |
| Corrected | `8091683becf14481f687a8de75222bcf184a6903` | `ad708abd778c006fc71869ca359a683513ba5762` |

The same unittest command at `d4278cb` prints the original 33 groups.
To reproduce the split and distinguish clock-only histories, use this
additional count at that revision. The comparison stops counting causes
at the first difference and checks all steps for other fields.

```sh
python3 -B - <<'PY'
from collections import Counter
from research.penf_snap_integration.test_contract_oracle import Driver, histories, compare_steps

driver, counts = Driver(), Counter()
for base, group, events in histories():
    cause, visible = None, False
    for event, (want, (body, session)) in zip(events, compare_steps(driver, base, events), strict=True):
        assert body == session
        visible |= want[:-1] != body[:-1]
        if cause is not None or want == body:
            continue
        if body[-1] < want[-1]:
            cause = "second down" if event[1] == "down" else "orphan"
        elif body[-1] > want[-1]:
            cause = "setup"
        else:
            cause = "shortcut"
    if cause:
        counts[cause, visible] += 1
print(counts)
PY
```

The seed remains `310122`. The 12 starts combine off, pending and ready
with setup open or closed and shortcuts assigned or unassigned. They
cover all ordered pairs of 14 controls and four phases, 21 mutations
per press position, longer seeded histories, sleep, ticks, rollover,
delayed releases and manual recovery. The corrected comparison additionally
checks live owners and Unavailable. The oracle imports no project code.

This is synthetic Python execution for Olympus PEN-F E122 3.1 build 3101.
Both shutter stages assume focus continuity. Explicit dial edges model
one positive step on down. Actual turns are atomic under C2. AEL and
AFL use synthetic hold bindings with action 7 and MF profiles 0 and 2.
The experiment uses no firmware bytes, GNU execution, camera or optical
measurements. Physical input ordering, generation tags and stock handling
of a release without a down remain open.

## Offline verification

The standalone command passed all ten tests. In `python3 -B tools/ci_offline.py`
the focus runner passed 279 tests and the saved evidence checks. Integration
ran 194 tests with one GNU check skipped and no test failures. The model
checked 554 scenarios, 7,303 events, 132 frames and 264 LCD/EVF views.
CI then stopped on the saved source inventory. The original oracle commit
added `contract_oracle.py` after the round twenty-three report was pinned.
The [saved report](integration-evidence.json) remains unchanged at SHA-256
`86a53bf8055c9e0fe089cc9e22a83f75310f74a9f1be42c40d9a0a9d50c807b3`.

The following read-only comparison checks the rest of the report. All
30 existing source pins and every other offline section matched. The
coordinator still needs to include the new source in the integration report.

```sh
python3 -B - <<'PY'
from pathlib import Path
import json, sys
sys.path.insert(0, "research/penf_snap_integration")
import verify
saved = json.loads(verify.BASELINE.read_text())["offline"]
actual = verify.run(source=Path("docs/focus/pen-f/prototype/index.html"))["offline"]
assert {k for k in saved.keys() | actual.keys() if saved.get(k) != actual.get(k)} == {"integration_sources"}
before, after = saved["integration_sources"], actual["integration_sources"]
assert before.items() < after.items()
assert after.items() - before.items() == {
    ("research/penf_snap_integration/contract_oracle.py",
     "ffb2a59066edcc591438343a1ae45bd89b79d2235a9412758573c0becde79c04")
}
PY
```

## Proposed index entries

For `SNAP-FOCUS-STATUS.md`, `OFFLINE-PLAN.md` and `README.md` under
`research/penf_snap_focus/`, use the same line in each file.

```md
- Both host adapters match the [C1–C5 oracle](../penf_snap_integration/CONTRACT-ORACLE.md) in 53,682 synthetic histories each.
```

For `RESEARCH.md`

```md
- The [round twenty-three triage](research/penf_snap_integration/CONTRACT-ORACLE.md) resolved 5,333 differences per adapter by correcting the independent oracle.
```

For `ROADMAP.md`

```md
- [x] Compare [round twenty-three input handling](research/penf_snap_integration/CONTRACT-ORACLE.md) with the independent oracle across 168,458 steps per host adapter.
```

For `research/penf_snap_integration/PLAN.md`

```md
- The [C1–C5 comparison](CONTRACT-ORACLE.md) checks live owners and Unavailable through setup changes, input faults and recovery.
```
