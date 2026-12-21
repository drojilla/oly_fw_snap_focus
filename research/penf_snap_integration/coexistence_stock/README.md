# Stock focus coexistence on PEN-F E122 3.1 build 3101

A confirmed position belongs to one Snap attempt in one lens session. **No
tested stock prefix reached the known A3 path. None proves the lens will
hold that position through exposure.** In particular, MF can still reach
a stock AFL request. The still and movie sequences can skip a focus
notification in MF. Those observations concern different services.

## Evidence and recommended policy

**S** denotes static code, table or schema evidence. **N** denotes bounded
GNU MN10300 execution with modeled inputs. **P** marks a question requiring
physical validation. All addresses are CPU addresses in the pinned stock
image. The [virtual controller](../CONTROLLER.md#remount-and-mode-indications)
now applies the early interruption rules for mode and lens changes.

| Stock path | Result and first stop on the selected branch | Evidence | Snap rule |
| --- | --- | --- | --- |
| First shutter press | A still handler returns or selects zoom. An independent precedence frame can request QUICK_AF and reach take preparation at `0x6079d78c`. | S, N. Drive P | Leave the press to stock. Revoke readiness before an unqualified AF or take path. |
| Second press | Selected handlers remember the key. A release frame reaches `ctrlRelease` at `0x607383c7`. A separate enabled precedence frame requests QUICK. | S, N. Exposure position P | Pass through. Block a Snap confirmation at exposure without current position and exclusive ownership. |
| AEL/AFL, Fn and arrows | AEL at `0x60737728` or AFL at `0x60737115` depends on the lock profile, even in MF. | S, N. Physical mapping and drive P | Block a conflicting Snap binding. Revoke before AFL or an unresolved assignment. Ignore only a verified exposure-only action. |
| Main/sub jog dial | `0x606f64c2` receives index 0 or 1. No AF assignment established. | S, N. Physical arc and movement P | Preserve stock input. Block overlapping bindings until resolved. |
| Movie start and stop | Start branches at `0x60ba8f1b` or `0x60bab586`. Stop requests AFL off. | S, N. Focus rewrite, reset and motion P | Revoke on entry, block Snap during recording and require a fresh acquisition after exit. |
| Mode dial, C1–C4, Myset | The dial handler sets two flags. Recall can replace focus and lock settings. Stops before staging at `0x602f0a2c` or temporary processing at `0x602be6f4`. | S, N. Lens effect P | Revoke on the earliest change indication. Let stock own the destination mode. Never restore the source over it. |
| Sleep and wake | Sleep service `0x606f6338`, wake reason `0x606f63f4`. Separate lens commands split at `0x60155fcc`. | S, N. Park and initialization P | Revoke and drop lens clearance. Re-identify after wake. |
| EVF/LCD | Selected display helpers request setting 42 at `0x60b9c927`. | S, N. Continuity P | Ignore only a verified display-only change with uninterrupted lens and MF evidence. Otherwise revoke. |
| Playback entry and exit | Entry may first release shooting or AFL. State requests 24 and 19 reach `0x60ba0bb8`. | S, N. Park and initialization P | Revoke before entry, block Snap in playback and revalidate on return. |

Blocking here applies to Snap ownership or the ready indication. Stock
shutter, AF, recording and playback must remain available. On a takeover,
invalidate outstanding confirmations and late callbacks before dispatch.
Recheck actual focus mode, switch clearance, lens identity and assignment
after stock settles. Follow the [full acquisition contract](../../penf_snap_focus/SNAP-FOCUS-STATUS.md#provisional-contract)
before showing ready again.

## Reproduction and limits

From the repository root, the first command needs only Python and this
checkout. The second requires both local decoded images and the verified
GNU engine described in [the integration checks](../README.md#checks).

```sh
python3 -B -S research/penf_snap_integration/coexistence_stock/test_evidence.py -v
python3 -B -S research/penf_snap_integration/coexistence_stock/probe.py --compare
```

[The report](evidence.json) contains 195 cases, counting each input
combination once, including separate selector and publication cases.
It pins the reference container identity from [SF-013](../BOUNDARIES.md),
the checked main image, decoded 0106 image and resource, GNU engine,
118 windows, service fixtures and ordered execution inputs. The container
itself is unnecessary for this run. [The probe](probe.py) prints JSON to
stdout without `--compare`. The comparison verifies window hashes first
and compares the complete output byte for byte. Neither command changes
the existing evidence. For static inspection use the [SF-005 procedure](../../penf_snap_focus/SF-005.md#reproduction)
with the named windows or the addresses below. Schema offsets follow
[the settings probe](../../../tools/penf_settings_backup_probe.py).

All frames, switches, RAM, object state and service results are synthetic.
There is no physical lens, running Snap session, scheduler or continuous
trace from a key to exposure. The fixture asks which stock branches
remain possible with MF selected. It supplies no motion or optical proof.
Each modeled call checks its site, destination, return link, frame size
and any specified first argument. It retains captured RAM and registers,
restores the stack and supplies d0. This omits callee side effects and
volatile register changes. See each function's ordered call list for
the exact omissions. Independent frames cross only the stated values.
The shooting, common and settings receivers reuse [stock constructors](../COEXISTENCE.md).

**Hardware boundary.** No case encountered an unknown hardware access.
The stops here are earlier software boundaries or returns. There is no
observed first motor or bus address to report. Only the existing scalar
fixture's read-only zero at `0x8050` is supplied as a register. Other
unmapped accesses, unexpected branches, faults and budget exhaustion
fail the run. The ordinary selector uses the strict function wrapper.
Other frames also trap the [SF-006](../../penf_snap_focus/SF-006.md)
wrapper, builder, shared submission, type 3 dispatch, descriptor, A3
branch and transport at `0x6017bb6f`, `0x6017bc8b`, `0x6015c32b`,
`0x60170d7a`, `0x6017202e`, `0x60172268` and `0x60175f48`.
These traps say nothing about omitted services, queued work, retries
or other drive mechanisms.

## From logical keys to shooting requests

[SF-013](../BOUNDARIES.md#inputs) supplies the raw-to-logical mapping.
The registration at `0x60bb6306` references the callback `0x60bb6521`.
The probe enters with d1 equal to a logical press or dial ID and a1
zero. Lookup at `0x60dc3b04`, the special cases at `0x60dc420c`
and original-key checks at `0x60b99272` form an application event.
The callback stops at `0x60bb8e2d` with a pointer to the record.
Only the three initialized words pass to selected handlers on fresh
stacks. Queuing and state-table selection are open.

* First and second release `0x2c/0x30` yield `0x01000002/0x01000004`.
  Row `0x60db3804` points to `0x60baffba`. Its sampled +0x64 states
  `0x5a05/0x5a07` reach `0x60bab501`, while 0 and `0x5a06` stop
  on the return at `0x60baffe9`. Rows `0x60db3240/0x60db7a88`
  select `0x60ba4d3b/0x60ba4d2a` and `0x60b9e536` saves the second
  event at `0x619a8c90`. Only this word enters the separately seeded
  still block of `0x60b9e105` at `0x60b9e1a1`. With through enabled
  and `0x60b9e64f` returning 0 or 1, slot +0xe4 receives releaseGo 0
  and takePicture 1 or 0. No focus mode read occurs in those prefixes.
* Logical Fn1/Fn2 `0x5c/0x60` yield `0x0100006f` with payload
  `0x0100002e/0x01000032`. Row `0x60db13c0` selects `0x60b990d4`
  which writes `0x0100002e`, the original key and 1 at +0x50..+0x58.
  Row `0x60db3894` can select `0x60ba4ea3` for that forwarded event.
  The assignment tests inject this form directly. No single active state
  or delivered sequence is inferred from the two rows.
* The same forwarding experiment works for logical movie, Custom10
  and lens presses `0x50/0x80/0x94`. Custom4 `0x68` yields
  `0x01000036` directly. Its wrapped assignment case is hypothetical.
  Arrows `0x34/0x38/0x3c/0x40` yield direct events ending in
  `06/0a/0e/12`. Jog inputs `0xad/0xae` yield `0x01010001`
  with payload ending in 1 or 2. Row `0x60db38f4` leads through
  `0x60ba2975 → 0x60b99139 → 0x60b98c10` to common slot +0x48.
  Direction, later actions and physical dial identity remain open.


### Focus representations and AEL/AFL

The 0106 parameter schema and `0x603fa158 + 4 × ID` identify raw values.
Descriptors `0x603e0148`, `0x603e015c` and `0x603e0170` cover IDs 25, 290 and 291. The first
three columns of each input tuple give the following correspondence.

| Composite focus | Mode | Raw focus | S-AF+MF | Tracking |
| ---: | --- | ---: | ---: | ---: |
| 0 | S-AF | 0 | 0 | 0 |
| 1 | C-AF | 2 | 0 | 0 |
| 2 | MF | 1 | 0 | 0 |
| 3 | S-AF+MF | 0 | 1 | 0 |
| 5 | C-AF+TR | 2 | 0 | 1 |

The distinction matters when supplying the getters. Static paths from
`0x60b9c9e1` through slot +0x10, `0x60735a93 → 0x606c2ac8 → 0x602f024a`
use detail values. The ordinary route from `0x60b9c98e` through +8,
`0x607359ef → 0x6075f551 → 0x602b9da3`, uses converted values.
The 0106 lock fields 66–68 are binary. Descriptors at `0x603e0210`,
`0x603e0224` and `0x603e0238` combine lock and release choices into
0, 1, 2 and, only for C-AF, 3. The tests inject those composite values.

At `0x60ba4ea3`, `0x60b99139` extracts the key. Lookup through
`0x60b961b6`, `0x60da1e78`, `0x60da0cd8` and `0x60da0da4`
maps assignment 2247 to action 7. The jump table at `0x60daad7c`
selects `0x60ba4f9b`. The classifier `0x60ba618e` reads raw 25 and
then 66 for S-AF, 68 for MF or 67 for C-AF. With 2113 zero, action
eligibility granted, override off and the modeled clears accepted,
`0x60ba5f69` reaches the following boundaries via `0x60bb90f0`.

| Composite lock | Route | Shooting request |
| --- | --- | --- |
| 0 or 1 | `0x60ba6089`, clear 8, `0x60ba61f5` | +0x54 AEL(1) |
| 2 or 3 | `0x60ba60a2`, guard true, clear 9, `0x60ba6276` | +0x4c AFL(1) |

All six settings advertising AEL/AFL in the schema were exercised
against ten mode/lock pairs. The tested payloads ending in
`2e/32/22/36/4e/5a` select 47/571/48/49/573/56 respectively.
The special checks for 48 and 49 use 535 zero. Four forced arrow
assignments reach AFL(1) in MF with 68 composite 2. They are controls
only. IDs 50 and 52 are absent from this schema and 51 and 53 do not
list 2247. Enabling the `0x60b967f8` override instead selects action
33 before assignment lookup. No dedicated AF-ON or physical arc-dial
binding has been established. AEL alone cannot certify clearance
because the preceding clear service can itself have effects.
The [release observations](../COEXISTENCE.md#why-the-release-boundary-matters)
show why modeling the return of `0x60b9bade` leaves an open question.

### Messages and shutter precedence

The following static calls lead to distinct event constructors on
selected successful paths. The operations have their own guards,
including unresponsive branches. The probe independently executes each
constructor with both argument values, then passes the captured object
to the indicated type test on a new stack. The type checks stop after
the match and before handling. There is no modeled event delivery.

| Service | Wrapper call → operation | Constructor, type | Test starts → stops |
| --- | --- | --- | --- |
| AEL | `0x60737773 → 0x606dab2d` | `0x606bf9be`, `0x4028` | `0x60808a9a → 0x60808aa8` |
| AFL | `0x60737160 → 0x606dabf5` | `0x606bf9ed`, `0x4029` | `0x60808bcf → 0x60808e17` |
| Release | `0x6073843c → 0x606d34aa` | `0x606bfc85`, `0x4039` | `0x607e99e9 → 0x607e99f6` |

Separate sequence frames use table `0x609f7350` and substate
`0x6160480c`. With state 2, the Trig1On branch at `0x60835cf9`
goes through `0x60835cac → 0x60828a25` requesting state 6.
With state 6, 2ndOn at `0x60835e3e` uses +0x11cc
(`0x60835874`), modeled take-enable true and a clear inhibit bit
to request state 1. Swapping the starting states or setting the
full-press inhibit bit `0x800000` skips this request. With +0xe4 set
to 1 and +0x1c0 to `0x400000`, both positive frames reach
`0x6082fba0` with d0 = 1 and a1 pointing to 2. Repeating each with
clear shooting flags and modeled exclusive lock success at
`0x6079fd9f` reaches the normal take-ready call at `0x6082fcac`
with d0 = 4095 and d1 = 1. QUICK_AF is a sequence name. Nothing
here proves that MF selects that substate or that AF runs.

### Still and movie focus notification

The still sequence has a take request at `0x608154a0`, a call to
`0x6082eb6f` at `0x6081552b` and a call to `0x6082eaed` at
`0x60815533`. The movie path logs movie take-ready at `0x6082db09`
and makes a virtual call at `0x6082db22` before calling the same
helper at `0x6082db25`. Native entries begin immediately before
the last call in each path. The earlier calls are outside the run.

With callback mask bit `0x80` clear, modeled `0x6030697d` equal to
1 and shooting flags zero, `0x6082bc9c` uses +0x1110 to enter
`0x6082bb64`. It reads raw 25 through the stock scalar accessor.
MF yields class 5 and returns to `0x6081553a/0x6082db2a`.
S-AF and C-AF read composite 66 and 67 via modeled `0x602b9f84`.
Values 0 and 1 reach the 28-byte allocation at `0x60950a6e`.
Values 2 and 3 skip it. The S-AF cases agree for both values of 78.
Masking the callback also skips the allocation. The later diagnostic
at `0x6082eb53` identifies the StartFocus notification. Neither
allocation nor suppression determines the motor state.

The movie UI entry `0x60bad41e` reads composite 25. With
`0x60b9f486` zero, 5 reaches start-recording directly. Values
0/1/2/3 first reach the zoom-state helper. Independently, the sequence
at `0x6082d828` calls `0x6082cd09`. With +0xdc and the modeled
`0x606b6c6b` zero, flash bracketing 140 clear and `0x6082bd19`
returning zero, MF reaches `0x6082db2d` without testing release
priority. S-AF and C-AF need 79 or 80 equal to 1 respectively for
that branch. The other cases stop at `0x6082d832` before a further
virtual check. Bracketing value 1 is a nonzero control outside the
listed 0106 choices. Recording stop `0x60bad522 → 0x60ba62bd`
requests AFL(0) before the static call to `0x60bad6e3`. Neither a
mode write nor restoration of a prior lens position is established.


## Mode dial, bank recall and Myset

The logical mode dial `0xac` becomes `0x01010000`. The handler in
row `0x60daf5b0` runs `0x60b9c7fd → 0x60b9c71e` and `0x60b9c891`,
sets words `0x619a8c54` and `0x6160a8f4` to 1 and prepares
`0x0900001e` at +0x50. State-dependent follow-ups include row
`0x60db3c44` and `0x60baf60f → 0x60b9c739`. The probe stops
on the handler return. It does not derive a detent from a dial event.

For the direct Myset branch `0x60ba6b63`, inputs 3..6 use a modeled
positive registration result for slots 0..3 at `0x6073581d`.
The actual end-release helper `0x60b9e2fc` checks the same words as
[the prior mismatch experiment](../COEXISTENCE.md#why-the-release-boundary-matters).
A 1 at `0x619a8c88` reaches ctrlRelease(1,0) first. Otherwise a 1 at
`0x6160a8f8` reaches AFL(0). With both zero, successful modeled clear
and scenario calls lead to changeMode at `0x607356c0` with 15..18.
The manager at `0x6075f13d` has further guards and allocation. Delivery
from either UI request to a particular lower recall wrapper is open.

### What changes, and when

1. **Selection and loading, N.** The relocated map at `0x615fd2ec`
   uses the source at `0x601eb5ac`. Selector `0x602b9ff9` with
   selector argument 2 maps modes 1..4 to bank 0 and mode values
   3..6. This ordinary test ends on return. Custom inputs 53..56
   run `0x602ba07b → 0x602bd80f → 0x602bd5f0` or ShortcutMyset
   `0x602ba0fb → 0x602bda17 → 0x602bcd16`. Both load banks 5..8
   into ACTIVE. The dial path filters a base bank before loading
   the destination via `0x602f063e`. ACTIVE is already selected at
   `0x602bd696`.
2. **Filtering, N.** The dial path applies defaults at `0x602c6232`,
   filters into LIVE at `0x602c5e7b`, sets 41 through `0x602f0762`
   and raises the inhibit byte `0x6189a4b0`. Both regular routes
   stop before `0x602f0a2c`. Temporary MyMode via `0x602ba1bd`
   uses selector 1 and loads banks 1..4. At `0x602be6f4`, the
   sampled LIVE cells still have the initial marker and inhibit is
   clear. Its static tail restores old 41 and sets 569.
3. **Staging, S.** On dial recall, `0x602f0a2c` initializes groups
   and snapshots LIVE at `0x618989c8`. `0x602f0b12` copies into
   `0x61896ee0`. Consistency work including `0x602bd508` and
   pre-commit callbacks `0x602bbf60(1)` precede publication.
4. **Lock selection, separate N.** In context 1, `0x602c317a`
   reads staged mode 25 via `0x602bc3ca → 0x602f0786`. S-AF
   selects 66 and 1153, MF selects 68 and 1155, C-AF selects 67
   and 1154. Via `0x602bc3ff`, the first write request to
   `0x602bb244` targets 65, the next 1152. The second run supplies
   a zero return for the first write. This isolates the selection
   rule without assuming callback scheduling.
5. **Publication, separate N and S.** `0x602f0b80` compares staged
   and current values and calls `0x602f02b4` in ascending ID order.
   With one separate zeroed cache record per ID, changing just the
   31 sampled IDs to 1 yields exactly those IDs in order at
   `0x602f0bc0`. This intentionally includes controls excluded from
   recall. Aliasing, remaining groups and callbacks are outside this
   test. The [static tail](../../../docs/color/pen-f/EDIT_AND_CAPTURE_MAP.md#4-bank-changes-and-publication-timing)
   refreshes LIVE at `0x602f0c58`, clears inhibit, then runs
   `0x602bbf60(0)` and `0x602bc01e`. An early ACTIVE read or
   a change in 41 alone cannot establish focus ownership.

Inputs are current 41 = 1, 26 = 3, 109 and 459 zero. Two conversions
per regular route model `0x602bf22d(4)` returning 4. Each bank holds
two parts of 1,274 words with unique synthetic focus markers. These
are copy witnesses outside legal mode ranges. No physical setting
values are inferred. All eight regular runs retained the selected
part 0 markers in LIVE for every listed field except the three absent
IDs. The 54 static filter descriptors at `0x603c891c` vary as follows.

| IDs | Meaning | Part 0 / part 1 counts per ID |
| --- | --- | --- |
| 25, 78, 1251 | Current focus, S-AF+MF, tracking | 54 / 0 |
| 290, 1247, 1252 | Still counterparts | 13 / 41 |
| 291, 1248, 1253 | Movie counterparts | 53 / 1 |
| 47–49, 56, 571, 573 | Assignments supporting AEL/AFL | 54 / 0 |
| 65, 1152, 1043 | Selected lock target, AE release, clutch preference | 54 / 0 |
| 66–69, 1153–1155, 80 | Lock profiles, AF lock, release choices, C-AF priority | 9 / 45 |
| 79 and 98 | S-AF priority and full-time AF | 13 / 41 and 52 / 2 respectively |
| 81, 599, 1244 | Lens reset, MF switch setting, AF/MF state flag | Absent from all 54 |

The focus, S-AF+MF and tracking families use codes `0xc021`, `0x8de1`
and `0x6761` respectively. Each uses indices 0, 1 and 3 for current,
still and movie values. The mapping is recorded per ID in
`filters`. Neither 65 nor 599 has a row in the parsed 0106 resource.
Absence from a filter does not rule out downstream changes. No
bank witness establishes a stored optical position or a motor action.

## Sleep, display and playback

* Sleep event row `0x60dafc58` selects `0x60bb0ffd` and common
  slot +8. Wake row `0x60dafc38` selects `0x60bb1025` and +0x1c.
  The sleep wrapper leads statically through `0x606bdea1 → 0x606f0556 → 0x606f084e`. The wake query reads a reason. The connection
  to the lens worker is unresolved.
* In a **separate** lens path, command labels at `0x6016680e` and `0x60166812`
  distinguish sleep shift (3) and return (4). The sender call at
  `0x60166864` and receive path at `0x60155dd4` use the ID at
  `0x600410fc`. Guards precede `0x60155f48`. Starting after
  allocation at `0x60155f52`, modeled scalar read `0x600750ee`
  for key `0x8e11` (81, lens reset) returns 0 or 1. The request
  contains the command at +8 and 0 or all ones at +12. Command 3
  clears `0x6184e488`, sets `0x6184e338` to 1 and stops at
  `0x60182592` before `0x60086c0b`. The static continuation
  builds type **4** at `0x6015613f` and calls `0x6015c32b`.
  Command 4 shares the command 1 branch, sets `0x6184d6b2`
  and stops at `0x6015c224`. Its first static call is the RAM
  initialization helper `0x60160f4e`. Neither path proves optical
  parking, homing or restoration.
* Display callers `0x60b97183/0x60b971a6` check eligibility at
  `0x60b98717/0x60b98741`. Native entries `0x60b9876c/0x60b987ae`
  supply previous state zero at `0x619a8c00` and model recomputation
  at `0x60b971c9`. They request 1 ↔ 4 or 1 ↔ 8 for setting 42.
  Execution ends before the setter. Auto eye switching, display
  blanking and transitions into power save remain open.
* Playback at `0x60ba3023` uses modeled clear entry and media
  gates, then the same end-release branches as Myset. With no
  pending release, 267 zero and the ordinary non-review branch,
  the state service receives 24. Exit enters `0x60bb2b37` in
  the decision at `0x60bb2b1c` with empty info and both modeled
  checks clear. It requests 19. The table at `0x60da9490` maps
  these to play and direct shooting start respectively. Neither
  state body runs.

## Shutter ownership and the mode dial

```sh
python3 -B -S research/penf_snap_integration/coexistence_stock/test_evidence.py \
  CoexistenceTests.test_unqualified_shutter_withdraws_ready CoexistenceTests.test_virtual_dial_gap -v
```

The [shutter paths](#messages-and-shutter-precedence) leave focus continuity
unresolved. Under the [withdrawal rule](../afl_assignments/SPEC.md#withdrawal-and-recovery),
[Body.route](../body.py) passes both stages through to stock. The first
test starts each stage from a separate confirmed attempt. Without evidence
of focus continuity, the press retires that attempt and shows Unavailable.
Neither the release nor a late callback can restore Ready.

The dial test explicitly supplies `focus_neutral=True` for the shutter,
as in [the mode comparison](../routing.py). This synthetic control keeps
Ready until the raw dial event `0x02021901`. Stock receives that event
and Snap immediately shows Off with the bank still unknown. Only
`change_mode("C-AF", bank="C1")` supplies the destination. An old callback
cannot restore Ready on either side of publication. Reactivation needs
fresh clearance even if the final mode is MF.

To close these questions, correlate application state, release and lock
events, actual current mode, lens session, A3 and other traffic, fresh
pulse observations and exposure timing on an approved physical setup.
Include both lens-reset choices, sleep versus display-only changes,
recording, playback, all four banks and conflicting Fn assignments.
No camera, installable output, firmware changes or physical tests were
involved in this study.
