# Two new Button Function entries on PEN-F 3101

**I. Recommendation.** Use two independent assignable actions. Fn1
**Snap** toggles the feature. Fn2 **Snap distance** opens a single
direct control only while Snap is on. Keep the two assignments and
the last distance in private volatile state. Preserve each underlying
stock assignment. Require a deliberate opt-in after a fresh start.
Keep the [controller](../../penf_snap_integration/CONTROLLER.md#button-ownership)
as the authority for input order, locks and acceptance. A dial step
requests a change immediately. The display must reflect the accepted
value even after rejection.

**V** denotes static evidence for E122 stock 3.1 build 3101.
**V, GNU** denotes bounded execution of stock instructions with
supplied inputs. **I** denotes a design or inference. **U** denotes
unresolved work. All addresses below belong to main unless marked
RAM or synthetic. Sizes and indices are decimal and indices start at
zero. See the [menu study](../MENU-STUDY.md#adding-snap-entries),
[probe](fn_entry.py) and [results](fn-entry.json). No physical tests,
firmware output, persistent writes or lens commands.

## Two choices in Button Function

**V.** The setting, assignment value, action, direct selector, GUI
item key and presentation index are distinct. Follow Custom Menu B,
2270 → (14, 33) → page 36. The [route trace](../MENU-STUDY.md#button-function-and-the-picker)
also covers an alternate page 79 invocation.

| Stock location | Fn1 | Fn2 |
| --- | --- | --- |
| Setting, logical down/up | 47, `0x5c/0x5d` | 571, `0x60/0x61` |
| Page 36 route, type 5 item | (8, 168), `0x60f7d094` | (8, 43), `0x60f7c11c` |
| Page 79 item | 205, `0x60f7d2ec`, type 33 wrapper | 43, same item |
| List 19 summary row | `0x60f977cc` | `0x60f97838` |
| Viewer 30 selector and descriptor | 6, `0x60fa0324` | 1, `0x60fa0308` |
| Conversion record → ordered u16 values | `0x603e0c4c → 0x603dea98` | `0x603e2e34 → 0x603df6fe` |
| Next packed list | `0x603deac8` | `0x603df72e` |
| Resolver descriptor → rules | `0x603a0c60 → 0x6038666c`, 100 | `0x603a0c88 → 0x60388158`, 99 |
| Mode key `0xecc2` index, modeled RAM | 0, `0x61b963f6` | 4, `0x61b963fe` |

### Data changes in the picker

**V, GNU.** The ordered GUI code list is built at runtime. Type 5
`0x60c7eff2 → 0x60c7f039 → 0x60c7f4ac` calls property +24 at
`0x60c7f4c9` for count, +28 at `0x60c7f608` for each value and +36
at `0x60c7f639` for eligibility. The control stores the count and
cursor at +88/+90 and points at u16 flags and u32 values at +96/+100.
The nine keys at `0x60f4989c` participate in the duplicate recording
check for 44. There is no second ordered assignment array needed on
this path. The display tables below have different membership.

**V, GNU.** Each 20-byte conversion record points at its list at +4.
The original 48 bytes end exactly at the next list. The fixture
relocates the selected list, retains stride 2 at +14 and sets the u16
byte count at +12 to 52. It inserts test tokens `0x7001` and `0x7002`
immediately before Off (2000). The resulting 26 choices require 52
flag bytes and 104 value bytes. The two buttons use identical inputs.
**I.** One read-only copy could serve both after checking all uses of
the original pointers. Neither token is a proposed firmware ID.

**V.** List 19 at `0x60f9a428` selects nine 36-byte rows. Eight share
the 34 × 12 summary table at `0x60f94a6c`. The two rows above use
pointer +12 and count +16. Viewer 30 at `0x60f4e5d0 → 0x60d09eb8`
selects among 15 × 28 descriptors at `0x60fa02ec` via `0x60d09f0e`.
For each lookup a row holds value u32, kind u16, resource u16 and a
pointer. The zero keys inside the arrays are covered by the counts.

| Purpose | Table, rows | Descriptor count and pointer | ISO/WB 2346 example |
| --- | --- | --- | --- |
| Summary | `0x60f94a6c`, 34 | list row above | `0x60f94bb0`, kind 4, ID 2434 |
| Picker label | `0x60f9fecc`, 33 | +2, +12 | `0x60f9ffbc`, kind 4, ID 2434 |
| Icon | `0x60fa0058`, 18 | +4, +16 | No match |
| Help | `0x60fa0130`, 33 | +6, +20 | `0x60fa0220`, kind 4, ID 2391 |

**V, GNU.** The viewer method `0x60d0a003` reads the real child at
+0x488 via methods +4/+16 and the supplied descriptor at +0x56c.
Three calls at `0x60d0a03b/5d/73` use `0x60c8972a` to find the first
matching row. Extending label and help to 35 each and leaving icons
unchanged stages both names and both English help strings. Kind 5
takes a terminated byte string. The path clears 66 bytes, measures
at `0x60145fed` and widens signed bytes at `0x60c8982f`. The fixture
limits each to 32 ASCII characters plus terminator. The observed fields
start at viewer +0x48c plus 74 and 150 with text at field +8.
**I.** Extend the separate summary to 36 and direct only the two
selected rows and descriptions to the new data. Icons are optional
in this experiment. **U.** Summary drawing, English glyphs after
menu language changes and clipping. The kind 5 trial establishes staging only.

### Eligibility and effective assignment

**V.** The 20-byte descriptors in `0x603a0508` use +4/+8 for rule
pointer/count. A rule contains term pointer/count and map pointer/count
at +0/+4/+8/+12. Keep the sequence and terms intact. Every map uses
u16 input/output pairs. There are 34 distinct maps of 25 pairs for
47 and 33 of 26 for 571. Settings 573 and 49 share the entire 47
stream at `0x603a0c9c/0x603a0cb0`. Setting 48 also shares individual
maps with 47. See [ART and movie conditions](../MENU-STUDY.md#2-visibility-and-effective-values).
**I.** Isolate the two descriptors and clone shared data before
changing it. For each new input preserve that input wherever MF 88
is preserved. Otherwise inherit its substitution. This is a conservative
policy for other modes. It grants no right to reuse MF or 1205.

**V, GNU.** `0x6073567b → 0x6075f6ad → 0x602b9ef3 → 0x602bd488 →
0x602bcf7c → 0x602bd53b` takes the first matching rule. Eligibility
tests membership among outputs at `0x602bd2e8`. Separate runs supply
each token to current and LIVE and stop at `0x602bd2ae` before a
corrective write. The initial picker cursor is Off, index 25. Both
new flags and every old flag were checked in each case.

| Supplied fields relative to reset | Rule indices 47 / 571 | New flags for both | Effective 47 / 571 | Up from Off |
| --- | --- | --- | --- | --- |
| Photo | 98 / 97 | 0, 0 | self / self | 24 then 23 |
| ART, 111 = 101 | 74 / 73 | 0, 0 | self / self | 24 then 23 |
| Movie, 44 = 1, 442 = 0 | 51 / 50 | 1, 1 | 2000 / 2000 | 22 |
| Movie effect, 44 = 1, 442 = 1 | 50 / 0 | 1, 1 | 2000 / 2344 | 22 / stays at 25 |

**V, GNU.** Fn2 rule 0 forces 2344 for every input and skips all
26 choices. In photo and ART, OK via `0x60c8244b → 0x60c8249c`
requests the selected token for the right setting at `0x607363b3`.
Every run stops **before** that setter. **U.** An excluded initial
value can remain highlighted. Skipping proves cursor exclusion.
Actual hiding and page availability in a physical recording mode
remain open.

**I.** These picker, map and presentation edits are data-only in the
bounded trials. A volatile implementation needs code to supply and
accept the two choices privately, reconcile the summary/current value,
and handle reassignment, cancel, recall and reset. The ordinary
[Mode storage](../STORAGE.md#static-survey) reaches saved banks.
The callback records `0x60374d1c/0x60374e48` share stock readers with
other buttons. The decoded 0106 enumeration at offset `0x13d50d0`
also serves Movie. Leave all three storage mechanisms untouched.

## Which handler owns the edge

### Input and active state

**V, GNU.** With Fn1 assigned ISO/WB and Fn2 WB/ISO, the following
runs begin with logical codes. `0x60bb6521` stops before
`0x60bb8e2d` with an event, original key and source `0x0b000000`.
Supplying those three words to `0x60b990d4` on a fresh stack gives
the forwarded event, original key and 1 at +80/+84/+88.

| Key | Logical | Source event | Forwarded event | Original payload |
| --- | --- | --- | --- | --- |
| Fn1 down/up | `0x5c/5d` | `0x0100006f/70` | `0x0100002e/2f` | `0x0100002e/2f` |
| Fn2 down/up | `0x60/61` | `0x0100006f/70` | `0x0100002e/2f` | `0x01000032/33` |

**V.** Forwarder rows occur at `0x60db13c0`, `0x60db2ad8` and
`0x60db2ed8` with up at +16 in states `0x6008`, `0x4003` and
`0x4004`. **U.** Physical source through these states, queue order,
wake and live parent/child combinations. The [deferred release
study](../fn_release/README.md) ends at a separate boundary.

**V, GNU.** The next invocation supplies the forwarded words in a
reconstructed application frame. Execution is continuous from
`0x60b954be` to `0x60b9564f`. After `0x60bb0795`, virtual +8 from
`0x60dc2234` calls `0x60bb36f0` at `0x60b954f2`. The active state
is at machine +76 and the child at +80. `0x60bb41fc` gates the
child. In still `0x5100`, service `0x60b9739d` returns modeled zero
(the comparison at `0x60bb4243` excludes 3). `0x60bb4262` and
`0x60bb0898` resolve 12-byte descriptors via the state families at
`0x60dc1fb4`. The precheck at `0x60bb3eda` allows these fixtures.

**V.** Calls to `0x60bb0824` at `0x60bb37fd/382d/3861` try the
available child, primary and common handlers in order, continuing on
a miss. A 16-byte row holds event, command, transition and handler.
`0x60bb084f` marks a hit before the null check at `0x60bb085b`.

| State | Descriptor → rows | Down row, up at +16 | Down / up handlers |
| --- | --- | --- | --- |
| `0x5100` still | `0x60db52c4 → 0x60db3804`, 83 | `0x60db3894` | `0x60ba4ea3 / 0x60ba51d7` |
| `0x5101` | `0x60db52d0 → 0x60db3d34`, 64 | `0x60db3d44` | `0x60ba5298 / 0x60ba5364` |
| `0x5800` direct | `0x60db9578 → 0x60db8488`, 51 | `0x60db85f8` | `0x60bacfe3 / 0x60bacc28` |
| `0x5807` | `0x60db95cc → 0x60db9488`, 15 | `0x60db94f8` | Both null |

**V, GNU.** With child 4 the still handler receives the press. With
`0x5807` as child of still, both edges hit a null row, issue command
1 and never fall through. With `0x5800` as child, matching up reaches
the direct handler even with still as primary. These are supplied
combinations demonstrating priority. The `0x5101` row is static only.

### Assignment and action tables

**V, GNU.** Still down reads the original payload through `0x60b99139`.
`0x60b961b6 → 0x60b9620c` finds key indices 15/16 (rows
`0x60da2210/2260`) and settings 47/571 (`0x60da0cd8/0ce4`).
`0x60b96320` reaches the +8 current getter `0x607359ef`.
`0x60b9647a` receives the assignment with no special override,
44 = 0 and RAM `0x6160a854` zero. The two test assignments supplied
directly to current each resolve to action 0 and command 1.
ISO/WB and WB/ISO resolve to actions 40 and 41, class 1.

**V.** The following bounds are encoded in instructions. Adding rows
alone cannot extend those loops.

| Function | Table and stock example | Pointer operands and bounds |
| --- | --- | --- |
| Assignment → action, alternate | 51 × 12 at `0x60da0da4`, 2346/2347 at `0x60da0f54/0f60` with alternate 2000 | `0x60b96252/6263` and alternate `0x60b964b4/64c5` |
| Action → class, name pointer | 87 × 12 at `0x60da0874`, 40/41 at `0x60da0a6c/0a78` | `0x60b961f5/6206` and diagnostic `0x60b9629c/62c2` |
| Class 2 ordinary action | `0x60ba4eed → 0x60ba4f4f`, 96 jumps at `0x60daad7c` | `0x60ba4f93`, actions 1–96. State `0x5101` uses `0x60ba52e7` and `0x60daaefc` for 7–36 |
| Class 1 direct state | `0x60ba4ef7 → 0x60bac7ff`, 26 × 8 at `0x60dadb50`, 40/41 at `0x60dadbc0/dbc8` | `0x60bac85d/c92b`, both select `0x5800` |
| Guard sets | `0x60b9a5c2`, 78 × 24 at `0x60da46ec` | `0x60b9a5c6/a5dc` |
| Cleanup sets | `0x60b9bbc4`, 71 × 12 at `0x60da5fc0` | `0x60b9bbc8/bbde` |

**I.** A table-driven implementation needs both assignment rows,
action/class/name handling and explicit alternate and release policies.
A toggle needs new behavior in the class 2 path or an equivalent
guarded branch. A direct action also needs the state pair, guards,
cleanup, selector and active-state behavior. Review comparisons at
`0x60bad354` (includes 40/41), `0x60bad027` and the selector switch.
Prefer a narrow private branch after normal state admission and key
identification. Keep the existing paths unchanged for stock bindings.
Match the original key as well as setting 571, which has aliases at
`0x60da0d08/0d14`. Preserve AFL overrides. **U.** No free code,
action, name, hold slot or selector is established. The [hold
hash](../MENU-STUDY.md#which-slots-are-free) is a separate mechanism.

### From ISO/WB down to its controls

1. **V, GNU.** `0x60bac7e0` clears the previous direct latch.
   `0x60b9a414` must return 1. Guard rows `0x60da4a64/4a7c` hold
   sentinel 2000, two candidate IDs at `0x60da3744/374c` (6, 9 or
   9, 6), and 13 predicates at `0x60da3f84/3fb8`. One available
   candidate suffices through `0x60b9a62d` (mode +0 and property
   +20 modeled true). All predicates must pass. Indices into
   `0x60da3504` at stride 8 are 6, 14, 33, 45, 48, 49, 50, 52,
   56, 60, 61, 62 and 63.
2. **V, GNU.** Disabling both candidates tries both IDs and reaches zero predicates.
   Separate trials stop at predicate 3 with held preview action 27
   in RAM slot 3 at `0x619a8d24`, at 4 with zoom state 3 at
   `0x6160ab54`, and at 11 with display changing at `0x619a8c04`.
   After all 13, `0x60b9e2fc` can still block with `0x6160a8f8` = 1
   and modeled `0x60ba88ca` returning 1. Every denial stays in still
   with command 1, no pending release, cleanup or context setter.
3. **V, GNU.** Success runs `0x60b9bade`. Rows `0x60da6260/626c`
   point to `0x60da5ed4/5ef0` with indices 0–4, 27 and 29 into
   `0x60da5658`. The seven calls are modeled (stop repeats and long
   keys, end REC info, abort movie effect, end preview, peaking
   and level). Starting at `0x60bac893` the action, original down
   and wait flag 1 reach RAM `0x619a8da8/8dac/8db0`. Command 157
   and next state `0x5800` pass through `0x60bb08d5` to machine
   +12/+76. The ordinary 12 held records remain empty.
4. **V, GNU.** `0x60b955d6` recognizes 157. At `0x60b9563d` the
   context method +40 from `0x60dc3a5c` enters `0x60bb5434`.
   The state lookup at `0x60bb59b0` uses `0x60dc3668` with key
   state minus `0x5001`. `0x60bb5a6f → 0x60bb5a83 → 0x60bac7f6`
   reads the action. The 38–96 jump table at `0x60dc357c` chooses
   selector 29/30, stored at payload +112 by `0x60bb5b30`.
   Stop after +48 at `0x60bb5fd0`, before outer delivery.
5. **V, GNU.** Fresh GUI invocations use the two pointers at
   `0x60f894f4/f8`. `0x60cf029e` calls real +44 `0x60bb5f66` and
   copies the same 144 bytes into RAM `0x61a92878`. At `0x60cf02e9`
   the 40 triples at `0x60f89534` (bound `0x60cf0320`) map 29/30
   via `0x60f89618/9624` to key 2346/2347 at `0x6161b81c`.
   Stop at `0x60d13765` with `0xa309`. Supplying the resulting RAM
   to `0x60cefa1d` finds a pair at `0x60f89780/9790`.
   `0x60cefbd9 → 0x60cd0342 → 0x60cd00c5 → 0x60c72f5b` opens
   group 21, type 29, viewer 67. `0x60cfa737 → 0x60cfa7fd →
   0x60cfa90b → 0x60c72fa3` reaches the first type 7 factory
   `0x60cafecc` with children (6, 9) or (9, 6). Stop before its
   body. Queue, rendering and actual service effects remain **U**.

### Release and ownership

**V, GNU.** In `0x5800`, `0x60bacfe3` re-reads the action on down
but returns while the wait flag is set. Other-key down and up and
another same-key down all leave the flag set. `0x60bacc28` takes
the saved down through `0x60b98c81 → 0x60b992c8` to find the up for
the same index. `0x60bacc6c` compares the original payload. A match
clears the flag and emits 173 even after assignment to Off. A second
up does nothing. Once released, another down for the same action
emits 158 even on the other button. Switching between 40 and 41
does nothing in this fixture. Other actions have separate cases
at `0x60bad027`. Command name pairs for 1, 157, 173 and 158 at
`0x60dcb3d4/b854/b85c/b39c` indicate no event, start direct,
start release timer and end direct. Timer delivery remains **U**.

**V, GNU.** Supplying still again before up selects `0x60ba51d7`
instead. `0x60ba55e8` re-reads the assignment and checks the ordinary
hold path. With no matching hold, the direct wait flag stays set.
An unpaired up with an empty fixture also yields 1. No test establishes
that stock tolerates every lost or unpaired edge.

**I.** Apply [B1–B4](../../penf_snap_integration/CONTROLLER.md#button-ownership)
as follows.

- **B1.** At an admitted down decide the owner using original key and
  binding. Save the owner through transitions and reassignment. Route
  repeat, long and up by that press. Never toggle twice or transfer
  ownership to a newly visible control. Respect stock denials.
- **B2.** Require C1 ordering for all input, including pass-through,
  and C2 generation for each press. Original key and a pending flag
  cannot establish either. Physical producers remain **U**.
- **B3.** Existing holds survive setup. Keep the setup draft and its
  OK/Menu rules separate. The live strip needs its own immediate-turn
  policy, one owner per signed unit step and no second setup commit.
- **B4.** A close cannot manufacture an up. On a missing release,
  duplicate down, orphan or invalid order apply C4, discard claims
  and selection, route to stock and retain required lock uncertainty.
  A stock repeat of the same action is insufficient proof of a new press.

## One strip with seven values

The [round thirty decision](../../penf_snap_integration/PLAN.md#round-thirty-digest-changes)
supersedes the nine-value trial at `1311ee5`. The current trace and
space estimate use the seven nominal presets. This proposed dial
control is separate from the [host shortcut](../../penf_snap_integration/CONTROLLER.md#fn1-and-fn2-as-snap-shortcuts)
that cycles the distance on Fn2 down.

In both the [2026-12-22 design](../../../docs/focus/pen-f/SNAP_UI_DESIGN.md)
and the host model, Fn2 keeps **Unavailable** visible. Only Fn1 can
dismiss an ordinary notice. The trial below tests the control with
all seven entries eligible. Lens-specific exclusions remain untested.

**V, GNU.** A separate fixture supplies a synthetic selector in request
+112, substitutes one lookup triple and supplies one group 18 item.
`0x60cf029e` now requests `0xa308`. On re-entry `0x60cefa1d`
misses the pair list and takes `0x60cefc0f → 0x60cd0242`.
Group 18 at `0x60f7ff74` normally points to 166 × 24 bytes at
`0x60f7e714`. Type 27, viewer 62 reaches the same `0x60cafecc`
as type 7 above. `0x60caffc9 → 0x60cb00cd → 0x60c72fa3 →
0x60c7eff2 → 0x60c7f19b` constructs a real single scalar. Defaults
come from `0x60208fc8`. Test IDs `0x7003/7004` exist only in the
fixture. The context method +44 retains supplied data here.

**V, GNU.** An isolated property double supplies +24 count 7, +28
ordinals 0–6, +36 eligible, +8 current 3 and +0 private write.
The order in metres is **0.3, 0.5, 1, 2, 3, 5, INF**. Index 3 means
2 m. No Off entry. No opening write.
Seven sub-dial +1 events (`0x9031`) visit 4,5,6,0,1,2,3.
Seven main +1 events (`0x9032`) visit 2,1,0,6,5,4,3.
Each event includes an internal OK and one `0x60c80911 →
0x60c80b07` call to +0 with operation 0 and the new index in a1.
After a turn, Menu, physical OK, end and half return 3, 2, 2 and
0 respectively with no extra write or reversal.

**V, GNU.** In an independent branch after construction, replacing
only child +76 with a modeled acknowledgement reaches it at
`0x60c80740` through the sub-dial calls at `0x60cb0eb4/0f22`.
It receives the child in a0 and `0x900c` in d0 with cursor 4 at
child +90. It returns 3 and bypasses both property read and write.
In the default path a rejecting setter leaves actual 3 (2 m),
cursor 4 (3 m), outer result 1. **I.** A per-instance commit adapter is
feasible. It must read and validate the selection, recheck Snap is on
and the owner is live, and restore the cursor or close on rejection.
The group item alone provides neither values nor this callback.
Never replace the shared property service on a camera.

**V, GNU.** With a supplied viewer object and seven 16-byte map rows,
`0x60c8e578 → 0x60c8e5f5` reads the constructed control and emits
test presentation codes 20–26 after every turn. **I.** A single viewer
needs its own selection and presentation route. See the [viewer
tables](../MENU-STUDY.md#values-current-selection-and-drawing) at
`0x60f54678`, `0x60f544e8` and `0x60f62784`. **U.** No new selector
registration, graphics, timeout, shutter handoff or end-to-end Snap
handler was tested. [All seven distances](../PERSISTENCE-AND-PRESETS.md)
await physical calibration and optical acceptance. Keep lens motion blocked.

## Space on 3101

**I.** Incremental bytes assume room for extra rows except the packed
conversion list. The copy case isolates both rule streams and retains
stock rows in each enlarged table. Both use a shared new conversion
list, existing descriptors where possible, no new icons and code
branches for the new behaviors. Counts come from `estimate()`.

| Read-only data | Incremental bytes | Full copies in bytes |
| --- | ---: | ---: |
| 26 u16 choices | 52 | 52 |
| Summary, labels and help, 12 per row | 72 | (36 + 35 + 35) × 12 = 1,272 |
| Pairs for 34 and 33 maps | 536 | (34 × 27 + 33 × 28) × 4 = 7,368 |
| Rule headers | 0 | 199 × 16 = 3,184 |
| Assignment, class, guards, cleanup, one state | 128 | 53 × 12 + 89 × 12 + 80 × 24 + 73 × 12 + 27 × 8 = 4,716 |
| Selector triples and group 18 | 36 | 41 × 12 + 167 × 24 = 4,500 |
| Viewer map descriptor and seven rows | 120 | 120 |
| Two names and two help strings, terminated ASCII | 72 | 72 |
| Six numbers, INF and m, terminated ASCII | 22 | 22 |
| **Total** | **1,038** | **21,306** |

Separate lists add 52. Two icons add 24 incremental or 240 copied
before artwork. The [camera model](../snap_focus_ui.py) uses INF because
all 34 surveyed indexes lack U+221E. This incremental estimate counts
the strip again, without assuming reuse of the UTF-16LE literals.
No allowance for additional languages, new predicates, viewer
registration, callbacks, code, alignment, reach or relocation work.
The single constructor requested 180 + 188 + 140 + 14 + 28 = 550
RAM bytes before viewer, stack or private state.

**I.** The [space study](../../penf_snap_integration/code_space/README.md#first-version-and-later-sd-step)
has 7,232 candidate bytes. Map copies alone exceed that by 136.
With English text, the smaller BIN estimate uses 5,852, leaving 1,380
across seven fragments (largest 376). The optimistic increment of
1,038 leaves 342 aggregate. The hybrid has 376 left in aggregate
and falls short by 662 with the increment. SD option A leaves 60 bytes
in section 8 and at most 92 in any one section before that increment.
A private implementation handling eligibility
and dispatch in code would remove 536 + 128 from that increment,
leaving 374 data bytes before pricing the code. **U.** No in-place
growth, placement, memory ownership or executable fit is qualified.

## Reproduction

Run serially at the repository root with the [pinned local inputs](../MENU-STUDY.md#reproduce-the-bounded-traces).

```sh
python3 -B -S research/penf_snap_focus/menu_trace/fn_entry.py --compare
python3 -B -S research/penf_snap_focus/test_fn_entry.py -v
```

[Saved evidence](fn-entry.json) records main and GNU SHA-256,
window digest, completed counts and input digests or ordered summaries.
The [test](../test_fn_entry.py) pins the report without private inputs.
The [base fixture](probe.py) supplies registries, current, LIVE,
aliases and Mode objects. `SERVICES` models unrelated gates, locks,
timers and diagnostics. Allocation sizes are checked. Synthetic data
replacements exist only in simulator inputs. Caps are 100,000 per
registry, 900,000 per picker, 40,000 per resolution, 3,000 per move,
5,000 per OK and 24,000 for other new calls. Large picker runs retain
the first rule and a trace tail. Unexpected stops, unmapped access
and exhausted budgets fail. No scheduler or physical test is implied.

## Suggested index lines

For `research/penf_snap_focus/README.md`, `SNAP-FOCUS-STATUS.md`
and `OFFLINE-PLAN.md` respectively in that directory.

```md
- [Two Fn entries and a seven-value strip](MENU-STUDY.md#adding-snap-entries)
- [Fn delivery and dial trials](menu_trace/FN-ENTRY.md) leave physical ownership and placement open.
- [ ] Verify [Fn release ownership and strip rejection](menu_trace/FN-ENTRY.md) across state changes.
```

For `RESEARCH.md`, `ROADMAP.md` and `research/penf_snap_integration/PLAN.md` respectively.

```md
- [Fn entry trials](research/penf_snap_focus/menu_trace/FN-ENTRY.md) trace both pickers and direct selection with modeled inputs.
- [ ] Qualify [Snap Button Function entries](research/penf_snap_focus/MENU-STUDY.md#adding-snap-entries) and display resources.
- [ ] Check the [immediate strip](../penf_snap_focus/menu_trace/FN-ENTRY.md#one-strip-with-seven-values) against B1–B4 and C4.
```
