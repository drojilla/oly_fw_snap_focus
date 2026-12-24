# PEN-F 3101 input contract oracle

Both host adapters match the [independent oracle](contract_oracle.py)
in **77,336 histories and 332,600 steps per adapter**. The oracle derives
its expectations from [C1–C5 and B4](CONTROLLER.md#shared-input-clock)
and [R1–R4](CONTROLLER.md#per-key-state-machine).
It imports no project code. Only the test driver translates symbolic
inputs into adapter calls.

## Round forty-seven

The [75 file cases](../penf_snap_focus/calibration_loading/file_cases.py) keep
the same input count. A touching interval now selects the usable 2 m SD
row after minimum filtering. An overlapping 5 m and infinity pair selects
SD with only those two rows. Fn1 at 2 m reports Unavailable. Neither
case falls back to BIN. Six damaged matches still veto BIN. Both host
adapters agree with these source and eligibility expectations. The
[readiness oracle](readiness/PLAN.md#round-forty-seven) checks the selected
pulse window separately on all five paths.

## Round forty-six

Eight histories add 96 steps per adapter. Mount a lens with no usable
rows or a partial profile missing the selected 2 m row. Press Fn1 with
touch shutter or focus bracketing on. Deliver a coherent level of 0 or 3,
clear the MF switch and press Fn1 again. With no usable rows the first
press shows **Lens not supported** through the sample and the second
press dismisses it. With a partial profile the setting warning clears
to **Off**. The second press reports **Unavailable** for 2 m.

The [readiness replay](readiness/coverage.json) also tests the direct
START path with value 0. This can leave a setting warning on a mounted
lens with no usable rows. A coherent clear then shows **Lens not
supported**. The setup editor separately rejects a grey row with value 2.
Neither path grants manual clearance.

## Round forty-five

The 285 new histories add 2,755 steps per adapter. Start in Off,
Pending or Ready. Trigger one of five touch and bracketing combinations,
then supply each of 13 levels or six messages. After a refused Fn1,
the original press spans the update and the following Off sample.
The release keeps its owner. Only a fresh down can start another
request. Intervening work or invalid coverage replaces a settings
warning with Unavailable and keeps the separate recovery steps.

## Round forty-four

The [75 synthetic file cases](../penf_snap_focus/calibration_loading/file_cases.py)
and eight direct SD fixtures run from Off, Pending and Ready. This gives
249 histories and 3,901 steps per adapter. AEL spans the mount and AFL
follows Fn1. The oracle uses the expected availability and source for
each case independently of the parser. The [button tests](test_button_ownership.py)
also check the displayed label, status and confirmation in both table orders.

- The same 22 file-level faults yield plain SNAP with BIN and **Lens
  not supported** without it. Five further controls retain BIN.
- Eight damaged matches, three invalid mounted identities and six
  invalid BIN inventories with and without a file disable both sources.
- Three SD selections expose 2 m alone, including damage before or
  after the match in another lens's record.

The [five-way replay](readiness/PLAN.md#round-forty-four) separately
checks pulse tolerances and command completion.

## Round forty-three

At `0883919` the earlier file policy specified 43 refusals, five BIN
results and one SD result independently of the parser. The driver
offered the file result with a complete BIN table for the same key.

Starting from Off, Pending and Ready adds 147 histories and 2,303 steps
per adapter. Hold AEL over the mount, release it, supply a clean sample
and clearance, dismiss any interruption, press Fn1 and test AFL.
The [button checks](test_button_ownership.py) check each displayed
label and notice in both table orders. The [lock checks](test_lock_sequences.py)
exercise hold, toggle, AFL and split assignments on all 57 SD cases.
The [readiness replay](readiness/PLAN.md#round-forty-three) checks all
seven distances and remounts after a confirmed SD request.

## Round forty-one

The [SD comparison](test_contract_oracle.py) adds nine histories and
141 steps. Each remount occurs with AEL held, starting from Off,
Pending or Ready. One record contains a single row for another lens.
The other two contain a usable 2 m row alongside an
out-of-range pulse or a duplicate below the minimum. The contract and
[button oracle](button_oracle.py) distinguish a damaged record (`None`)
from a valid empty set (`()`). Only the latter permits BIN fallback.
Both adapters report an absent source, seven grey entries and **Lens
not supported** after Fn1. The [lock checks](test_lock_sequences.py)
exercise hold, toggle, AFL and split assignments on all eight fixtures.

Four idle remounts add 50 steps. A numbered sample with missing
coverage invalidates clearance. A lens change clears the ordinary Fn1
refusal. A sample with no input ID latches a fault under C4. Remount,
Fn1 and a new sample leave **Unavailable** visible until fresh manual
clearance. Message 2 adds an independent focus recovery requirement
in both cases. Two short checks outside the generated totals repeat
the unnumbered sample with complete readings. The four short lens
checks now cover 35 steps per adapter. The [native replay](readiness/PLAN.md#round-forty-one)
also checks the generated histories on the raw body.

## Round forty

Two [additional controls](test_contract_oracle.py) check 26 steps per
adapter outside the generated histories. Select 5 m on the partial
lens, start Snap and confirm the grey 3 m row in AF/MF. Both hosts
withdraw the request. A remount clears the ordinary notice, keeps 5 m
and leaves Snap off. In the second control an unnumbered Fn1 press
latches an input fault. Loss, remount and a clean sample leave the
warning visible until a fresh clear MF observation. The [two manual
pages](PLAN.md#round-forty-digest-changes) simulate the ordinary case.

## Round thirty-nine

The [SD histories](test_contract_oracle.py) add 15 histories and 235
steps per adapter. Hold AEL across a remount from Off, Pending or Ready.
Release it, supply a clean sample and clearance, dismiss any interruption
and try Fn1 followed by AFL. The fixtures cover empty and fully filtered
SD records with and without BIN, plus a single usable SD row. The
oracle selects the entire SD set only when it has a usable row.

The new paths exposed two errors in the oracle. The safety sample
repeated the AEL release call in the expected output. That call belongs
only to the release. When Fn1 reports **Lens not supported** and stock
then takes focus, the outstanding work takes priority and the notice
becomes **Unavailable**. The oracle now clears the earlier reason.
Both adapters already followed those rules. The [button tests](test_button_ownership.py)
also compare six mounts of lens `L` through Fn1 and the [lock tests](test_lock_sequences.py)
check hold, toggle, AFL and split bindings on all five fixtures. The
[GNU comparison](readiness/PLAN.md#round-thirty-nine) replays the
15 histories on the raw body with the isolated controller.

## Round thirty-eight

The [editor group](test_contract_oracle.py) covers 27 histories and
501 steps per adapter. It includes the two AF/MF confirmations from
round thirty-six. The comparison now includes the deferred row at
every step and checks the stored bytes on OK. Eight histories keep
the saved 3 m while a partial BIN or SD profile admits 2 m and lacks
3 m. Four controls change to 1 m and check the new
record through another restart. The other fifteen histories cross
three profiles with five touch and bracketing conflicts.

The [button oracle](button_oracle.py) used to report the shooting
conflict when OK tried to enable an unchanged grey row. Both adapters
already reported **Unavailable**. A rejected row cannot reach the
shooting check. The [paired controls](test_button_ownership.py) keep
the specific warning on an eligible row and verify that touch wins
when both settings block. The independent [readiness replay](readiness/PLAN.md#round-thirty-eight)
checks the rejected START on the isolated controller.

## Round thirty-seven

The [driver](test_contract_oracle.py) adds 40 histories and 729 steps
per adapter. Five idle gaps recover with a drained sample and fresh
clearance. Four work messages still block that sequence. Six missing
or tied stamps distinguish C4 withdrawal during a job from an idle
fault. One lens change clears **Lens not supported** and allows a
new Fn1 attempt.
The 24 unchanged grey setup histories cross Off, Pending and Ready
with both assignments, a missing or unrecognised lens and both draft
enable values. OK updates the shortcuts. Enabling still fails on a
grey distance. All 18 changed grey cases retain the previous assignment.
The driver checks stored bytes in both cases. Both adapters agree on
every step, including the held key and its release.
Run `python3 -B research/penf_snap_integration/test_readiness.py --native`
from the root to replay these 40 histories with the isolated GNU
controller behind the raw body.

The [button comparison](test_button_ownership.py) also checks four
returns to stock with a deferred 5 m or infinity preference. A later
supported lens restores the exact row. These are host observations.

## Round thirty-six

The [driver](test_contract_oracle.py) adds 48 histories. It checks 18
rejected setup confirmations with a draft assignment, four cold starts,
six restore paths and 20 refusal histories. Ordered hazards while
Off revoke evidence without creating a notice. A visible refusal still
withdraws to Unavailable. Both nonzero touch modes block selection.
Older histories include explicit safety samples. The net increase is
978 steps per adapter. Repeated restarts keep a waiting distance.
At that revision, confirming the default superseded it. Round
thirty-eight corrects that behavior. Both hosts matched the oracle
and each other on every step. The tests use synthetic profiles and in-memory records.

## Round thirty-five

The two adapters agree with the independent oracle on another 159
histories and 1,797 steps. The driver checks source, distinct refusal
notices and key ownership at each step. The 57 observation histories
and 57 recovery histories vary 427, 605, 864, missing coverage, touch
messages, escaped work, rechecks and configuration changes from Off,
Pending and Ready. The 18 fault histories include bad order, explicit
phase or inconsistent generation, then reuse the next valid ID. The
18 grey confirmations and nine profile histories include a qualified
SD replacement, a partial table and an unknown identity. No calibration
or setting writes are modeled. See the [input contract](CONTROLLER.md#touch-shutter-and-focus-bracketing).

## Round thirty-four

The [lens histories](test_contract_oracle.py) now expect strip steps
and Fn2 cycling to skip unavailable positions. The menu still lets the
user highlight a grey row and reject it on OK. Separately, the
[button oracle](test_button_ownership.py) checks 2,688 navigation
histories across all 128 eligibility masks, including a single row,
empty masks and restored preferences.

The 12 new `withdraw-editor` histories add 148 steps per adapter.
Start in Pending or Ready with the strip, AF/MF row or setup draft
open. Roll the controller clock back with or without a held arrow.
Each editor closes immediately. B4 preserves the held arrow's up.
The next arrow and main dial press, repeat, long and up belong to
stock. The switch level and input clock survive the controller failure.

## Round thirty-three

The [lens histories](test_contract_oracle.py) add **324 histories and
5,652 steps per adapter**. From Off, Pending and Ready, remount the
nominal lens, switch to the synthetic partial fixture, report an
unknown identity or lose the lens. The oracle independently lists the
eligible distances and checks the cursor, stored preference, visible
notice, active attempt and ownership across each transition.

| Family | Histories | Checks |
| --- | ---: | --- |
| Swap | 12 | Hold Fn2 over a change. Retain the press and discard the editor. |
| Strip | 144 | Step with arrows or the simulated rear dial. Close with OK, MENU, half-press or REC. |
| Menu | 144 | Preview a row. Apply with OK, cancel with MENU or interrupt with AFL or a lens change. |
| Cycle and setup | 24 | Check historical Fn2 and draft OK against the new lens. |

A disabled selection withdraws confirmation. No remount inherits a
previous attempt. The [button tests](test_button_ownership.py) also
exercise 48 histories independently of this count.

## Round thirty-two

The [generator](test_contract_oracle.py) adds 216 `setup-notice`
histories and 3,132 steps per adapter. Engage the clutch before the
first Fn1 selection or interrupt Pending or Ready. Each start crosses
both clutch levels at entry, both draft enable settings and both
distances (keep 2 m or change to 3 m). Nine endings exercise each
combination. The comparison now also checks whether a lens is mounted
and whether a request is pending at every step.

| Ending | Histories | Expected result |
| --- | ---: | --- |
| OK | 24 | Commit the distance. A disabled draft clears the notice. Enabling starts a request only with fresh clearance, including at the same distance. |
| Menu | 24 | Keep the original distance and notice. |
| Default REC or stock AFL | 48 | Discard edits. REC leaves photo dispatch. AFL revokes clearance and requires reconciliation. |
| OK without a generation | 24 | C4 discards the draft and blocks both shortcuts. |
| Fn1 held through Menu | 24 | Stock owns the whole press. A new Fn1 down dismisses the notice. |
| Fn1 held through sleep | 24 | Sleep retires the press. The orphan up triggers C4. |
| Fn1 held through lens loss or remount | 48 | Discard the draft and clearance. Stock retains the up. A new request fails without a fresh clear level. |

The [button oracle](button_oracle.py) models the visible status directly.
This contract instead keeps an inactive state and a separate notice.
The [two representations](PLAN.md#round-thirty-two-digest-changes) agree
with both hosts on the setup cases. Neither assigns Fn1 a menu action.

## Round thirty-one

The [Fn2 rule](CONTROLLER.md#fn1-and-fn2-as-snap-shortcuts) separates a
change of distance from dismissal. The oracle now models both levels
of the MF clutch. Its `fn2-notice` group adds six histories and 61 steps.
With both shortcuts assigned, engage the clutch while Off, Pending
or Ready. From Off, press and release Fn1 to produce the initial
rejection. In the other two states the clutch interrupts the selection.

Fn2 down advances 2 m to 3 m. Repeat, long and up keep 3 m. All four
edges preserve Unavailable. Half the histories then supply a fresh clear
level. In both branches the first Fn1 press dismisses the notice and
leaves Snap off. The second press starts a request only in the cleared
branch. At `fcda4c0` both hosts agreed with each other but missed 51 of
these 61 expectations each. The [corrected adapters](PLAN.md#round-thirty-one-digest-changes)
match every step.

## Round twenty-nine

The [C4 rules](CONTROLLER.md#shared-input-clock) cover two changes of
assignment evidence during a press. The oracle retains the service
alongside the owner of each live press. When a rejected edge lacks a
lookup, that service determines the possible effects on focus and
exposure. A second down can engage stock AFL even if Snap consumed
the first down. Reconciliation and an MF clear cannot release that
key's warning on their own.

REC has no owner in the press table. A valid generation on the last
REC down identifies stock continuations across a new registration.
The next Movie down or sleep discards it. C1 still applies to every
continuation and a missing release never delays a new press.

The [generator](test_contract_oracle.py) adds 252 histories and 1,308
steps across the same 12 starts. The earlier 75,708 histories remain.

| Group | Histories | Steps | Check |
| --- | ---: | ---: | --- |
| `caller-rejection` | 72 | 504 | Supply AFL, an AEL toggle or an unrelated action only on the first UP or Movie down. Repeat the down with no lookup, including across setup entry. Check recovery and Fn1. |
| `rec-registration` | 96 | 480 | Register a hold, AFL, toggle or unrelated action after REC. Check up alone and all three continuations with a half-press and a stale caller lookup. |
| `rec-boundary` | 84 | 324 | Check sleep, another REC down, a bound down with both release generations, a tied sequence and invalid or missing generations. |

With the hosts at `75955d3`, each adapter differed in 148 histories and
452 steps. The first differences included 16 missed focus conflicts
and 24 uncertain toggles in `caller-rejection`, all 96 registrations
and 12 tied sequences. Eight histories allowed a new selection despite
possible stock AFL. [Both hosts now match](PLAN.md#round-twenty-nine-digest-changes)
on every step. The [paired regressions](test_lock_sequences.py) also
check the direct logical lock path and the first AEL hold after REC.

## Round twenty-eight

The [C4 exception for default REC](CONTROLLER.md#movie-button-assignments)
treats Movie as independent stock events when there is no registration,
caller assignment or live shortcut. The oracle checks phase and sequence
without consulting a generation. Only a recognizable down signals a mode
change. A bad phase or sequence still discards all live presses.

The [generator](test_contract_oracle.py) keeps all 75,576 previous histories.
Each new history holds the shutter halfway. The 12 starting conditions
yield 132 additional histories and 432 steps per adapter.

| Group | Histories | Steps | Expected result |
| --- | ---: | ---: | --- |
| `movie-stop` | 48 | 192 | Cross implicit and explicit downs for start and stop. The shutter retains its original generation through both downs and releases normally. |
| `movie-orphan` | 36 | 108 | Up, repeat or long without a down or generation advances only the clock. |
| `movie-edge` | 24 | 48 | `"bogus"` and `5` trigger C4 without a movie warning. |
| `movie-other` | 24 | 84 | With an unrelated function registered or supplied, the second down still triggers C4. |

With the new oracle and the adapters from `30f0448`, each host differed
in 6,780 histories and 11,856 steps. This includes all 108 new unbound
histories. All 24 bound controls already matched. [Both hosts now match](PLAN.md#round-twenty-eight-digest-changes)
on every step, including the earlier C1 and generation mutations.

## Round twenty-seven

The [Movie rule](CONTROLLER.md#movie-button-assignments) gives the
current registration priority on every edge. The oracle accepts an
optional caller action as the fifth field of a button event. The driver
passes it to both hosts even when it conflicts with the registration.

The [generator](test_contract_oracle.py) keeps all 75,456 previous
histories. Across 12 starts, `movie-stale` registers AFL or AEL hold
and supplies the other action on just one of down, repeat, long or up
(96 histories, 480 steps). In `movie-caller` the down supplies the only
lookup, with no registration (24 histories, 96 steps).

At `e6e0a31`, each host differed from the oracle in 54 of the 96 stale
histories and 108 steps. All 24 controls matched. [Both hosts now match](PLAN.md#round-twenty-seven-digest-changes)
throughout. A [separate test](test_lock_sequences.py) changes the
registration during a hold. R2 still prevents a stale caller from
certifying focus cleanup in that case.

## Round twenty-six

The oracle now compares the AEL level (on, off or unknown), the key
holding the single exposure slot and the AEL requests at every step.
It models successful photo service calls. A hold takes the slot and
only its current owner can release it. With a known level and an empty
slot, a toggle reverses the level once. Repeat, long and up have no
toggle effect. A denied or unrelated action has no exposure effect.
Only an unassigned Movie press signals possible movie entry.

The [two-key evidence](afl_assignments/README.md#a-hold-and-a-toggle-on-different-keys)
leaves toggle direction uncertain while a hold is live. Under R3,
Snap blocks such a toggle while active and withdraws without disturbing
the hold. An uncertain toggle that reaches stock clears the slot and
leaves the level unknown. C4 retires pending cleanup. A possible AEL
input rejected under C4 or received outside settled photo dispatch
also invalidates the level. Sleep models a return to off.

The [generator](test_contract_oracle.py) preserves all 66,624 previous
histories. Each new group crosses 12 starts, four Movie assignments
(hold, toggle, other and denied) and two logical toggle keys. The
fixture calls `0x68` Fn3 and `0x6c` Custom5. These are separate runs
using action 8 and action 7 with MF composite 0 and toggle enabled,
respectively. The [assignment table](afl_assignments/README.md#per-assignment-result)
lists both under setting 49. No physical Fn3 mapping or simultaneous
independent assignment of those two keys is assumed.

| Additional histories | Cases | Steps | Check |
| --- | ---: | ---: | --- |
| `movie-latch` | 96 | 960 | Toggle, deliver all four Movie phases, settle photo mode and toggle again. |
| `movie-latch-fault` | 8,064 | 81,024 | Inject 21 mutations at each Movie phase and check the next toggle. |
| `movie-slot` | 576 | 5,760 | Overlap Movie with a hold in either order or with a later toggle. Release in both orders. |
| `movie-sleep` | 96 | 768 | Sleep during the Movie press and check the first toggle after photo mode returns. |

With the host routing from `8fa76e6`, the expanded comparison found
11,019 differing histories and 66,428 differing steps per adapter.
In 5,425 histories the first difference was the exposure level alone.
This includes possible AEL in setup on other keys. The remaining
5,594 first differences all included photo availability. The adapters
agreed with each other throughout. The [shared routing change](PLAN.md#round-twenty-six-digest-changes)
leaves zero differing histories and steps on either host.

To reproduce the earlier differences locally, keep the current oracle
and supply the old shared lock module in a fresh directory. This
comparison is expected to fail. Run from the repository root.

```sh
lab=research/penf_snap_integration
mkdir -p "$lab/generated"
old=$(mktemp -d "$lab/generated/round25.XXXXXX")
git show 8fa76e6:research/penf_snap_focus/snap_focus_locks.py > "$old/snap_focus_locks.py"
PYTHONPATH="${old}:research/penf_snap_focus" python3 -B -m unittest "$lab/test_contract_oracle.py"
```

## Round twenty-five

The [generator](test_contract_oracle.py) retains all 60,498 round
twenty-four histories. The new `bind-movie-*` events register AFL,
mixed, split, unknown, AEL or an unrelated action on the idle movie key.
That round treated AEL and unrelated functions as stock mode indications.
Round twenty-six supersedes this choice. A known focus action
already assigned when Snap starts can be blocked. Changing to that
assignment while active immediately withdraws the selection. An
unknown effect requires reconciliation and cannot certify cleanup.

The oracle now compares photo availability, the set of keys with focus
warnings and the outstanding focus witness after every step. The driver
represents closing setup by returning to photo mode. This also settles
any previous movie indication. A valid stock photo release retires its
key warning. Only an independent witness followed by fresh manual
clearance can permit a new selection.

| Additional histories | Cases | Purpose |
| --- | ---: | --- |
| `movie-recovery` | 72 | All 12 starts and six assignments. Attempt reconciliation during a hold, repeat, hold longer, release, reconcile again and supply fresh clearance. |
| `movie-fault` | 6,048 | At every start and assignment, inject 21 mutations at each of four positions and try reconciliation. C4 cannot stand in for a stock release. |
| `movie-preassigned` | 6 | Register each function before Fn1 starts Snap, then deliver all four phases. |

Against `e46a840` the new comparison found 3,508 differing histories
and 17,824 differing steps per adapter. These comprise 48 recovery,
3,456 fault and four preassigned histories. Both adapters agreed on
the defect. The [updated routing](PLAN.md#round-twenty-five-digest-changes)
leaves zero differing steps against the oracle and between adapters.

## Round twenty-four

The [generator](test_contract_oracle.py) preserves the 53,682 earlier
histories, including their seeded photo sequences. It adds the movie
button to the exhaustive pairs, mutations and press lifetime checks.
Thirty-six histories hold the shutter, Fn2 or Up across movie down,
repeat, long and up. The movie down belongs to stock, closes setup
and ends Snap once. The existing press keeps its owner. A duplicate
down or orphan still invokes C4. Each comparison now checks the
input fault separately from the Unavailable indication.

Another 144 histories change the assignment on idle key `0x8c` during
a shutter hold. Each start crosses six assignments with an empty
lookup or a prior unrelated function. While Snap is active, AFL, mixed,
split and unknown functions withdraw the selection and require an
independent focus witness. A later manual clear alone cannot restore
clearance. Exposure-only and unrelated functions are controls.

Against the adapters at `85ad88c` these tests found 2,216 divergent
histories and 5,376 differing steps per adapter. Movie handling accounted
for 2,184 histories and a first assignment for 32. The two adapters
agreed throughout, including on both defects. The [repairs](PLAN.md#round-twenty-four-digest-changes)
leave zero differences in either comparison.

## Triage against round twenty-three

The earlier comparison covered 53,682 histories and 168,458 steps per
adapter under the contract at `d493d5448a0df5bf330416f7e1dc0f4a2924ba8b`.
That triage changed only the oracle and its tests.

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
DOWN up 7/5 → DOWN 8 → RIGHT 9` followed by `OK 10` applies 3 m and
unassigns the shortcuts. `MENU 10` keeps 2 m and the original assignment.

## Reproduction and limits

Run from the repository root. The [test](test_contract_oracle.py) runs
sixteen independent hand-written tests and one differential test including
the two additional six-step controls outside the fixed corpus.

```sh
python3 -B -m unittest research/penf_snap_integration/test_contract_oracle.py
git hash-object research/penf_snap_integration/contract_oracle.py research/penf_snap_integration/test_contract_oracle.py
```

| Revision | Oracle Git blob | Test Git blob |
| --- | --- | --- |
| Original at `d4278cb` | `c2ed23850a1732bf2f3bda3dabd7cca177304bf8` | `4870e2ed7e2fc23c977a471f4d8552dbd9646c97` |
| Corrected | `8091683becf14481f687a8de75222bcf184a6903` | `ad708abd778c006fc71869ca359a683513ba5762` |
| Round twenty-four | `cf4d5a6396e4eff9f2f5dde9d86e685750c67ca4` | `676b5ffadc5760a0cc8e5d36c1da2745ccd524f7` |
| Round twenty-five | `cb78aeb66b5cd81323029f6340c25633c7d90f4c` | `5d6483dfdcb3dbbc6587f5eb191d28b0c3b847bd` |
| Round twenty-six | `4746efd5ef38cd4bafc1fc867caec3e4cf3b710e` | `800176c919d674fbd153fc53a959b3c91450e55c` |
| Round twenty-seven | `bab56a4499d0a321027fd8c4e46bbb4e67cb3280` | `fa08623d40e1a0be8c2956044bb82ae0443c01fe` |
| Round twenty-eight | `0e553a3b6d67c85eb286b5a60862e84b6abf1630` | `b01d5b54f3117cbfa2ed0196c8fa66deb2fb4e74` |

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
cover all ordered pairs of 15 controls and four phases, 21 mutations
per press position, longer seeded histories, sleep, ticks, rollover,
delayed releases and manual recovery. The corrected comparison additionally
checks live owners and Unavailable. The oracle imports no project code.

This is synthetic Python execution for Olympus PEN-F E122 3.1 build 3101.
Both shutter stages assume focus continuity. Explicit dial edges model
one positive step on down. Actual turns are atomic under C2. AEL and
AFL use synthetic hold bindings with action 7 and MF profiles 0 and 2.
The movie AFL fixture uses action 9. Mixed and split are hypothetical.
The experiment uses no firmware bytes, GNU execution, camera or optical
measurements. Physical input ordering, generation tags and stock handling
of a release without a down remain open.

## Offline verification

At `b20ca0d`, CI stopped because the [integration report](integration-evidence.json)
omitted `contract_oracle.py`. The [verifier](verify.py) now tracks 32 integration inputs.
The [code space study](code_space/README.md#reproduction) records the
updated report hash. Its measurements are unchanged.

Run `python3 -B tools/ci_offline.py` from the repository root. Integration
discovers 264 tests, including all 22 oracle tests, and skips the GNU
readiness and Fn1 boundary tests offline. The model checks 685 scenarios, 9,262 events,
148 frames and 296 LCD/EVF views. The standalone `contract_oracle` command
remains available for targeted runs. CI runs the suite once in integration.

To inspect the changes to both reports or repeat just the oracle tests, run

```sh
lab=research/penf_snap_integration
git diff b20ca0d -- "$lab/integration-evidence.json" "$lab/code_space/evidence.json"
python3 -B tools/ci_offline.py contract_oracle
```
