# Snap settings in the stock PEN-F menu

**Recommendation for E122 stock 3.1 build 3101.** Investigate a distance row in
Custom Menu A and explicit shortcut choices under B → Button Function.
The stock lists can describe more than seven values. Using the stock
editor would leave navigation with the camera. **No Snap binding, action slot or persistent
preference is qualified.** Retain the [current setup model](../penf_snap_integration/CONTROLLER.md#lock-inputs-in-the-proposed-setup-menu)
as the reference for behaviour. Keep the [first target](../penf_snap_integration/variants/README.md)
off, at 2 m and unassigned on a fresh start.

**V** means verified from this build's static data or an identified prior
static finding. **I** means inferred from those observations. **U** means
unresolved. Addresses are main CPU addresses unless marked as offsets or
RAM. IDs, counts, field offsets and zero-based indices are decimal.
This study only read local data and searched references. No firmware
execution, camera access, setting writes or firmware output. Earlier
modeled results are identified separately. GNU MN10300 objdump was
unavailable in this worktree. A literal or relative-call match verifies
the reference candidate alone.

The [E-PM2Mod design](EXTERNAL-EVIDENCE.md#evidence-from-other-bodies-and-lenses)
by cfu288 (MIT, source M, §§2.1, 5.8–5.11) suggested checking separate
picker, rule, press and release paths. Its addresses and camera results
have no evidentiary weight for 3101.

## 1. Button assignments and dispatch

### The same choices in three separate records

**V.** The [application lookup](../penf_snap_integration/afl_assignments/README.md#changing-an-fn-assignment)
uses the key index to find a setting. The key rows start at `0x60da1e78`
with stride 20. Each release row follows its press with the key incremented
by one, the same index and edge 1. The 17 selector rows at `0x60da0cd8`
have stride 12. All three below allow conversion.

| Logical button | Application press and row | Index and selector row | Setting | Conversion record → choice list | Decoded 0106 field offset |
| --- | --- | --- | ---: | --- | --- |
| Fn1 (`0x5c`) | `0x0100002e` at `0x60da2210` | 15 at `0x60da0cd8` | 47 | `0x603e0c4c` → `0x603dea98` | `0x13c0d00` |
| Fn2 (`0x60`) | `0x01000032` at `0x60da2260` | 16 at `0x60da0ce4` | 571 | `0x603e2e34` → `0x603df6fe` | `0x13c7a68` |
| Movie as shortcut (`0x50`) | `0x01000022` at `0x60da2120` | 11 at `0x60da0d68` | 48 | `0x603e0c60` → `0x603deac8` | `0x13c0d48` |

**V.** In the [conversion registry](../../docs/color/pen-f/STRUCTURES.md#settings-registry-and-the-three-representations)
each 20-byte record gives the ID at +0, pointer at +4, byte count 48
at +12 and stride 2 at +14. All three lists have the same 24 u16 values
in the same order. Their 0106 fields share a single enumeration at
relative offset 4816 (decoded offset `0x13d50d0`). The 60-byte callback
records for 47, 571 and 48 at `0x60374d1c`, `0x60374e48` and `0x60374d58`
share current and staged callbacks `0x602c03cb` and `0x602c3d0d`.

| List positions | Assignment values in order, by function |
| --- | --- |
| 0–5 | 2247 AEL/AFL, 44 movie recording, 106 preview, 84 one-touch WB, 85 AF area, 2134 AF home |
| 6–11 | 88 AF/MF switch, 22 RAW, 2111 test picture, 2255 exposure controls, 34 digital zoom, 684 keystone |
| 12–17 | 2268 magnify, 473 HDR, 605 bracketing, 2346 ISO/WB, 2347 WB/ISO, 437 multi-function |
| 18–23 | 568 peaking, 2351 level, 453 view selection, 774 simulated optical finder, 1082 lens information, 2000 off |

The [earlier modeled Movie lookup](../penf_snap_integration/CONTROLLER.md#movie-button-assignments)
supplied setting 535 = 0. Its reset entry is 1. Fn2 also shares setting
571 with selector indices 20 and 21. A physical button, a logical key
and a setting have different scopes. **U.** Exclusivity remains open.

### Button Function and the picker

**V.** Custom Menu B descriptor `0x60f52d90` points to `0x60f51dd4`,
key 2270, title 96, help 1118. Its two routes at `0x60f40e1c` and
`0x60f40ef4` pair 2270 with target 33. At `0x60f7dbd4`, item 33
has type 22, page 36 and list 19. Item 56 at `0x60f7e21c` pairs page 79
with the same list. Descriptor `0x60f9a428` selects nine 36-byte rows
at `0x60f977cc` and title record `0x60f99410` (96). Rows for 47, 571
and 48 at `0x60f977cc`, `0x60f97838` and `0x60f97814` share the
34-entry value display table `0x60f94a6c`. Eight of the nine rows use it.

**V.** The two page records `0x60f44824` and `0x60f44e54` each specify
12 routes at `0x60f3f7fc` and `0x60f41ee4`. For the three keys, the
route target at +16 identifies a 24-byte item with the setting at +8,
group 30 at +12 and selector at +16.

| Setting | Page 36 target → item | Page 79 target → item | Selector → description | Title ID |
| ---: | --- | --- | --- | ---: |
| 47 | 168 → `0x60f7d094` | 205 → `0x60f7d2ec` | 6 → `0x60fa0324` | 1224 |
| 571 | 43 → `0x60f7c11c` | 43 → `0x60f7c11c` | 1 → `0x60fa0308` | 2159 |
| 48 | 44 → `0x60f7c134` | 206 → `0x60f7d304` | 2 → `0x60fa0394` | 379 |

**V.** The factory table pairs types 5 and 33 with `0x60c7eff2` and `0x60c85359`
at `0x60f3b7b8` and `0x60f3b848`. Fifteen 28-byte descriptions at
`0x60fa02ec` share 33 label records (`0x60f9fecc`), 18 icon records
(`0x60fa0058`) and 33 help records (`0x60fa0130`). Records have a
u32 value, u16 kind, u16 resource ID and a pointer. MF has text 3 in
both `0x60f94ac0` and `0x60f9ff20`, help 2400 at `0x60fa0184` and
no separate icon here. Value 2247 has icon 1720. Each array includes
a zero entry. **I.** The matching titles and selectors connect the page
records to these shared presentation lookups. Their counts
and order differ from the actual assignment lists. **U.** Which page is
active, how it enumerates and filters entries, the meaning of the zero
records and the complete confirm/cancel path remain open.

### Which slots are free?

**V.** The [ordinary application path](../penf_snap_integration/afl_assignments/README.md#from-the-key-to-a-request)
uses `0x60b961b6`, `0x60b9620c` and `0x60b96320`. The 51 reviewed
12-byte rows from `0x60da0da4` map a value to an action and an
alternate value. All have a nonzero input. The first maps Off to
action 0. The next words have a different layout at `0x60da1008`. MF at `0x60da0e1c`
selects action 12, class 2 at `0x60da0904`, with alternate **69**
(AFL). Even Off has alternate 69. The [target-AF cases](../penf_snap_integration/afl_assignments/README.md#other-callers-that-reach-afl)
previously reached AFL with both choices under modeled conditions.

| Static observation | Interpretation and limit |
| --- | --- |
| **V** Press handlers `0x60ba4ea3` and `0x60ba5298` reference `0x60daad7c` and `0x60daaefc` at `0x60ba4f93` and `0x60ba52e7`. The contiguous 96 and 30 targets contain no nulls. | **I** With first actions 1 and 7 as anchored by action 7, action 12 points to `0x60ba5025` and the shared `0x60ba5361` respectively. The former has a call candidate at `0x60ba502c` to `0x60ba68c4`, then `0x60ba68ef` to `0x60ba5562`. Repeated targets also serve assigned actions. |
| **V** At `0x60daaf74`, 32 pairs of u32 key and target have a literal reference at `0x60ba5509` inside the held-action helper `0x60ba54f4`. Nonzero keys match their index modulo 32. Key 12 at slot 12 points to `0x60ba5550`. | **I** This resembles a hash of **actions** for tracking holds. The [prior modeled press/release study](../penf_snap_integration/afl_assignments/README.md#press-and-release) associates that helper with 12 held records at `0x619a8d24`. A direct hash of assignment code minus 21 would put 88 at index 3, which has key zero. |

**V.** Slots 3–6, 11, 18–21, 23–26 and 28–30 have key zero and
the same target `0x60ba555e`. **U.** None of those 16 slots is
qualified for insertion. For example action 11 already means AF home.
An empty key here grants neither a press handler nor a release owner.
No free assignment slot or replacement for the stock MF toggle is proven.

## 2. Visibility and effective values

**V.** The [consistency registry](../../docs/color/pen-f/STRUCTURES.md#settings-registry-and-the-three-representations)
has 275 descriptors at `0x603a0508`, stride 20. The initializer
`0x602bd565` and lookup `0x602bd53b` use the registry at `0x61885d50`.
The [earlier registration work](../../tools/penf_profile_followup_probe.py)
checks the lookup with ID 111 in a model. Here each descriptor has a
u16 ID, a second halfword of 2000, a rule pointer at +4 and count at +8.
Each 16-byte rule has a pointer and count for 8-byte conditions, then
a pointer and count for u16 input/output pairs. The conditions here
contain an ID, a comparison value and two zero halfwords.

| Setting | Descriptor → rules | Rules | Pairs per rule | Output for input 88 across rules |
| ---: | --- | ---: | ---: | --- |
| 47 | `0x603a0c60` → `0x6038666c` | 100 | 25 | 70 unchanged, 30 to 2000 |
| 571 | `0x603a0c88` → `0x60388158` | 99 | 26 | 70 unchanged, 28 to 2000, one to 2344 |
| 48 | `0x603a0c74` → `0x60386da0` | 101 | 25 | 70 unchanged, 30 to 2000, one to 44 |

**V.** Among inputs present in all 300 rules, **88, 106, 1205 and 2351**
are the complete set with the same behaviour as MF for each setting.
When MF maps to itself, the candidate must map to itself. Otherwise it
must change to the same replacement as MF. This excludes 2000. Preview
106 and level 2351 are stock choices. **1205** is the only additional
match outside the 24 choices. It is absent from the three conversion
lists, the shared display, label, icon and help arrays and the reviewed
51 action rows. The E-PM2 candidate 621 fails the common-input test.
**I.** 1205 merits further tracing. **U.** Its ownership and validity
outside these maps are unknown. Setting ID 1205 independently maps to
key `0x9821`. The numeric coincidence gives no storage rights.

**V. Scope check.** Settings 573 and 49 point at the same rules as
47. Setting 56 has 100 rules at `0x60389558` with the same four matches.
The three rules each for arrows 51 and 53 at `0x60394f10` and
`0x60394f80` lack 1205 in their common inputs. Sharing a GUI table
does not grant a common assignment policy.

**V. Picture modes.** Each setting has 15 rules with just ID 111 and
a value in 100–109 or 119–123, plus 15 with the additional terms
832 = 1 and 680 = 1. These codes coincide with the 15 named filters
in the 0106 ART dial enumeration (908). Use the raw field. Conversion
record `0x603e02b0` pairs 64-byte tuples at `0x603d5a78` with outputs
at `0x603cd014`. For example tuple 18 begins with 101 and yields 9.

- At 111 = 101 alone the zero-based rule numbers for 47, 571 and 48
  are 74, 73 and 75. Maps `0x60386540` (47 and 48) and `0x60388020`
  (571) replace RAW 22 with Off 2000. MF and 1205 stay unchanged.
- With both extra terms, rules 24, 24 and 25 use `0x60385e9c` for 47 and
  48 and `0x603879a0` for 571. They also replace
  view selection 453 with Off. Both Fn2 maps send 2344 to Off.
  The same two sets of maps cover all 15 filter codes.

**V. Movie-related conditions.** ID 442 is the movie effect and 793
the movie shutter button in 0106. Setting 44 in a condition is distinct
from assignment value 44. With the term 44 = 1 the maps can suppress
MF and 1205 or force an entirely different action.

| Setting | Rule index | Additional terms | Map and result |
| ---: | --- | --- | --- |
| 47 | 50 and 51 | 442 = 1 or 0 respectively | `0x60385fc8` and `0x6038602c` replace both with 2000 |
| 571 | 0 | 442 = 1 | `0x603873f0` sends every input to 2344, movie teleconverter (action 25 at `0x60da0ea0`) |
| 571 | 50 | 442 = 0 | `0x60387ad8` replaces both with 2000 |
| 48 | 0 | 793 = 0 | `0x60386d3c` forces 44, movie recording |
| 48 | 51 and 52 | 793 = 1 and 442 = 1 or 0 respectively | Same two maps as 47 |

**I. Resolver path.** Relative-call candidates from `0x602bd488` and
`0x602bd4c8` lead to `0x602bcf7c` at `0x602bd4a2` and `0x602bd4e2`,
then to lookup `0x602bd53b` at `0x602bcf92`. Both callers also have
candidates for `0x602bd40e` at `0x602bd4b1` and `0x602bd4f1`.
The [recall consistency pass](../../docs/color/pen-f/EDIT_AND_CAPTURE_MAP.md)
at `0x602bd508` has a reference to `0x602bd4c8` at `0x602bd51a`.

**U.** An effective substitution could hide, disable or override a
choice. Physical visibility, rule priority when terms overlap, handling
of missing inputs and the call from the active picker to the resolver
remain unverified. In particular these tables cannot establish what
happens to an arbitrary new code in ART or during recording.

## 3. Custom Menu A and seven distances

**V.** The menu list at `0x60f48400` begins with 2118 and 2119.
`0x60f4bd64` associates them with 54 and 55. The 20-byte page
descriptions starting at `0x60f52d40` have a reference at `0x60c8bced`.
Entry `0x60f52d7c` gives key 2118, count 14, title 528 (A. AF/MF)
and row pointer `0x60f51bdc`. Fourteen 36-byte rows end exactly at
B's first row `0x60f51dd4`. There is no gap for a fifteenth row.

The row key is at +0. The counts at +2 and +4 correspond to lists
at +24 and +32. Label and help use kind 4 at +8 and +16 and text IDs
at +10 and +18. Each value record takes 12 bytes with the same fields
as the button presentation records. **I.** The two lists support value
presentation in different contexts. **U.** Their precise use by the
editor and parent, and which actions commit an edit, need tracing.

| Row at CPU address | Key | Label / help IDs | Counts | Evidence for binding |
| --- | ---: | --- | --- | --- |
| AF Mode `0x60f51bdc` | 2357 | 51 / 422 | 0 / 0 | Child target 31 |
| Full-time AF `0x60f51c00` | 98 | 539 / 423 | 2 / 2 | Setting 98 |
| AEL/AFL `0x60f51c24` | 65 | 44 / 432 | 3 / 3 | Setting and child variants 38–40 |
| Reset Lens `0x60f51c48` | 81 | 224 / 426 | 2 / 2 | Setting 81 |
| Bulb/Time Focusing `0x60f51c6c` | 169 | 1545 / 2386 | 2 / 2 | Setting 169 |
| Focus Ring `0x60f51c90` | 38 | 139 / 428 | 2 / 2 | Setting 38 |
| MF Assist `0x60f51cb4` | 5009 | 172 / 2189 | 0 / 0 | Child target 50 |
| Set Home `0x60f51cd8` | 238 | 47 / 430 | 4 / 4 | Setting and child variants 35–37 in one array |
| AF Illuminator `0x60f51cfc` | 1042 | 50 / 431 | 2 / 2 | Setting 1042 |
| Face Priority `0x60f51d20` | 241 | 130 / 1172 | 5 / 0 | Child target 34 |
| AF Area Pointer `0x60f51d44` | 570 | 1183 / 2326 | 2 / 2 | Setting 570 |
| C-AF Lock `0x60f51d68` | 598 | 1196 / 2327 | 4 / 4 | Setting 598 |
| AF Targeting Pad `0x60f51d8c` | 1109 | 2659 / 2656 | 2 / 2 | Setting 1109 |
| MF Clutch `0x60f51db0` | 1043 | 2674 / 2675 | 2 / 2 | Setting 1043 |

**V.** Page record `0x60f44b84` pairs 54 with group 67. It points to
11 setting records at `0x60f4396c` (12 bytes, ID at +4) and two route
arrays at `0x60f40cb4` and `0x60f40d8c` (9 and 6 records of 24 bytes,
key at +4, target at +16). Taking the low halfword of each route key
and the 11 IDs accounts for all 14 row keys. Some appear in both.
Group 67 at `0x60f48514` also references a count of **13** and RAM
`0x61619048` via `0x60f484bc`. **U.** The source and capacity of that
RAM list and the active route variant remain unresolved. Treating every
row key as a scalar setting or increasing one visible count would miss
other structures.

**V.** C-AF Lock uses two four-value lists at `0x60f4f2cc` and
`0x60f508e0`. MF Clutch uses `0x60f4f368` and `0x60f50928` with
values 0, 1, while conversion record `0x603e466c` orders them 1, 0.
In Custom Menu E, Bulb/Time Timer (`0x60f52500`, setting 173) has
**eight** choices in both `0x60f4f9f8` and `0x60f50eec`. They agree
with conversion record `0x603e1890`. Its backup enumeration has 20
entries. The schema alone cannot predict picker length or order.

**V.** The [OSD language inventory](../penf_snap_integration/afl_assignments/NOTICE.md#stock-inventory)
identifies English as 0101 directory entry 8. The bank starts at decoded
offset `0x81cbe0`, with text base `0xa2ce3c00`. Its 2,892 UTF-16LE
string pointers start at decoded offset `0x83f364`. The English titles
and help above resolve through that index. **U.** No unused string IDs
or layout space have been established. A stock row still needs readable
values and help across languages, LCD and EVF.

**I.** A pair of seven-value lists could represent 1, 1.5, 2, 2.5,
3.5, 5 m and infinity with a stock list editor. A separate two-choice
row could express enable/disable, or an assigned shortcut could toggle
the live state. **U.** A seven-choice edit in A, its visibility, a safe
setting binding and a commit notification are all unproven. Never move
the lens on highlight, cancel, power-up or bank recall.

## 4. What can survive power-off?

**V.** The [Mode store](STORAGE.md#static-survey) is type `0x54`,
size `0x20000`, working RAM `0x61b7bac0`. Starting from the default
object at `0x6010c444` and packing by field width gives the 12 u16
elements of key `0xecc2` at RAM `0x61b963f6` (header `0x60127fb0`).
The ordinary mapping is at `0x603fa158 + 4 × ID`. Reset values below
come from `0x603c8bb0 + 4 × ID`, a separate source from the typed
object defaults.

| Button | Mapping row | Index in `0xecc2` | Computed current RAM | Reset value |
| --- | --- | ---: | --- | --- |
| Fn1 | `0x603fa214` | 0 | `0x61b963f6` | 2247 AEL/AFL |
| Fn2 | `0x603faa44` | 4 | `0x61b963fe` | 2268 magnify |
| Movie | `0x603fa218` | 1 | `0x61b963f8` | 44 record |

**V.** All 54 mode filters at `0x603c891c` select part 0 for each
of these IDs. LIVE (`0x61b924cc`), ACTIVE (`0x61b938b8`) and nine
saved banks (`0x61b7bdc8`, stride `0x27d0`) also belong to Mode.
A bank has two parts of 1,274 words. The [shutdown references](STORAGE.md#save-and-reload-references)
lead toward save preparation at `0x600733d8` and reload at `0x6007333e`.

**Prior modeled evidence.** The [storage study](STORAGE.md#bounded-gnu-mn10300-results)
observed backing pointer `0xa1ef2c00`, stopped before backend execution
and separately supplied a prepared RAM image to reload. **I.** Normal
assignment changes could follow the bank and Mode lifecycle. **U.**
This does not locate a physical flash cell for Snap or establish dirty
scheduling, persistence on real power loss, C1–C4 recall, resets, backup
compatibility or behaviour after restoration to stock.

- **I. Assignment.** Another value of 47 or 571 would reuse its setting
  ID. It would still need controller acceptance, presentation, effective
  rules, dedicated dispatch and cleanup. A persisted unknown value could
  outlive the modification. The first target requires volatile overrides
  or a different interface until stock compatibility is established.
- **I. Distance and enable.** An independent stock preference needs its
  own verified binding. A volatile adapter could avoid a new persistent
  ID. **U.** No unused ID or supported way to extend the ordinary range
  is established. In particular 451 maps to `0x7b51`, has values 1 and
  2 at `0x603df4d2` (record `0x603e286c`), reset value 2 and two Menu K
  routes (`0x60f418e4`, `0x60f41a34`) to item 193 at `0x60f7d154`.
  Exclude it even if absent from the displayed row list.
- Preserve both parts of 931–966, stock COLOR and HSL. Exclude ID 19
  part 1 and [key `0x83b4`](calibration_loading/README.md#ownership-and-capacity)
  because stock can already access them. Keep activation, readiness,
  previous mode and request identities volatile.

## 5. Design comparison and recommendation

| Question | Custom Snap screen in the current model | Stock AF/MF row and Button Function entry |
| --- | --- | --- |
| Editing | **V, model** One draft holds enable, distance and assignment. OK applies all three. Menu cancels. | **I** Put distance in A and assign a toggle in B. An independent enable row or a second assignable action for cycling distance needs its own contract. Separate commits lose the single draft. |
| Navigation owner | **V, model** Snap owns arrows, OK, Menu and both dials while editing. Consumed button presses retain their matching releases after exit. | **I** Stock owns arrows, OK, Menu, both dials and button releases throughout. Snap observes a confirmed change and settled photo context. No Snap navigation capture is needed. |
| Shortcut and lock owner | **V, model** Original press owns the release. A possible AFL press during setup discards the draft and withdraws the selection. | **I** Preserve down/up ownership through reassignment and exit. Never infer cleanup of a held lock from a stock commit. Reconcile conflicting or deferred AFL before accepting any activation. Keep Movie with stock. |
| Physical UI unknowns | **U** Safe screen entry, focus and redraw, navigation timing, stale releases, dial direction, cancel and an AFL press held across OK. | **U** Actual page and filter selection in ART and video, text and icons, scrolling, cancel versus commit, live callbacks, assignment lifetime and bank/reset effects. |
| Shared physical unknowns | **U** Confirm the real Fn sources, press IDs, focus and exposure ownership, release after wake and loss of lens clearance. | **U** The same tests still apply, including target AF, profile changes during a press, stock MF restoration and the independent optical acceptance of every distance. |

**Recommendation.** Investigate the stock row first for navigation.
Trace one unmodified scalar row through confirm and cancel and follow the
active Button Function picker into rule resolution. Compare MF, RAW
and Off in ordinary photo, ART and movie contexts before evaluating
1205. One candidate code cannot establish two independent assignable
functions. Require an explicit user action in a cleared photo context
to start Snap. Retain the custom setup model until the stock path can
preserve its [input and lock guarantees](../penf_snap_integration/CONTROLLER.md#fn1-and-fn2-as-snap-shortcuts).
The [physical plan](physical/TEST-PLAN.md) and release gates are unchanged.

## Reproduce the static observations

Run at repository root with the pre-existing [decoded inputs](../../REPRODUCING.md).
Stop on any identity mismatch. The container digest is provenance from
the [decode manifest](firmware-decode-manifest.json). Only the three
decoded components were read here. The local E-PM2 design file used
for hypotheses had SHA-256
`4021618a8d0cf40413c0472b9866e9cc3b07e7350d29a5d888def2227c673950`.

| Input | SHA-256 |
| --- | --- |
| E122 3101 container | `77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c` |
| 0100 main | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| 0101 OSD | `e06330df45867f192e708254c996f93f622793583dd52a938ac7414e8cbc076e` |
| 0106 resources | `be3c04d34297eeeb1ad84d8e186d8549e131080a65889e9ebbade77b6fcc078d` |

```sh
shasum -a 256 analysis/penf_3.1/00_0100_403a0020.decoded.bin \
  analysis/penf_3.1/01_0101_41800020.decoded.bin \
  analysis/penf_3.1/02_0106_42e00020.decoded.bin
for target in 0x603a0508 0x602bd53b 0x602bcf7c 0x602bd40e 0x602bd488 0x602bd4c8 \
  0x60daad7c 0x60daaefc 0x60daaf74 0x60ba68c4 0x60ba5562 0x60ba54f4 \
  0x60f52d40 0x60f9a2c0 0x60fa02ec
do
  python3 -B tools/penf_disasm.py --refs "$target"
done
```

The following read-only table queries use Python 3.12. Keep their output
local. They report the stored conditions and substitutions without
assuming an evaluation order or running the firmware.

```sh
python3 -B - <<'PY'
from collections import Counter
from pathlib import Path
from struct import unpack_from

root = Path("analysis/penf_3.1")
main = (root / "00_0100_403a0020.decoded.bin").read_bytes()
osd = (root / "01_0101_41800020.decoded.bin").read_bytes()
schema = (root / "02_0106_42e00020.decoded.bin").read_bytes()
def read(a, fmt="I"):
    return unpack_from("<" + fmt, main, a - 0x60021020)
def word(a):
    return read(a)[0]
def half(a):
    return read(a, "H")[0]
def rows(a, n, stride):
    return range(a, a + n * stride, stride)

text = unpack_from("<I", osd, 8 * 16)[0] - 0x41800020
index = text + unpack_from("<I", osd, text)[0] - 0xa2ce3c00
def label(i):
    p = text + unpack_from("<I", osd, index + 4*i)[0] - 0xa2ce3c00
    return osd[p:p+120].decode("utf-16le", "replace").split("\0")[0][:22]

base = 20710368
n, off, _, enums = unpack_from("<4I", schema, base)
fields = {unpack_from("<H", schema, a)[0]: a for a in rows(base+off, n, 72)}
ids = (47, 571, 48)
for k in (*ids, 908, 442, 793, 1043, 173):
    a = fields[k]
    start, count = unpack_from("<IH", schema, a+56)
    print(k, hex(a), schema[a+4:a+56].split(b"\0")[0], start, count)
    if k in (47, 908):
        for p in rows(base+enums+start, count, 56):
            print(unpack_from("<I", schema, p)[0], schema[p+4:p+56].split(b"\0")[0])

for a in rows(0x603dffcc, 968, 20):
    k, _, ptr, _, size, width = read(a, "HHIIHH")
    if k in (*ids, 451, 1043, 173, 111):
        print(k, hex(a), hex(ptr), size, width)
        if k == 111:
            print([(word(ptr+64*i), word(0x603cd014+4*i)) for i in (15, 18, 54)])
        else:
            print(read(ptr, str(size//width) + {1:"B", 2:"H"}[width]))
for a in rows(0x60372a6c, 460, 60):
    if word(a) in ids:
        print(word(a), hex(a), hex(word(a+24)), hex(word(a+48)))

for a in rows(0x603a0508, 275, 20):
    k, _, rules, n = read(a, "HHII")
    if k not in (*ids, 573, 49, 56, 51, 53):
        continue
    maps = []
    for i, r in enumerate(rows(rules, n, 16)):
        cond, nc, ptr, nv = read(r, "4I")
        terms = [read(c, "4H") for c in rows(cond, nc, 8)]
        pairs = [read(p, "HH") for p in rows(ptr, nv, 4)]
        m = dict(pairs)
        if len(m) != nv:
            raise ValueError("Repeated input")
        maps.append(m)
        if k in ids and any(s == 44 or (s == 111 and v >= 100) for s,v,_,_ in terms):
            print(k, i, terms, hex(ptr), m[88], m[1205], m[22], m[453])
    common = set.intersection(*(set(m) for m in maps))
    peers = [x for x in common if all(
        (m[x] == x if m[88] == 88 else m[x] == m[88] != x) for m in maps)]
    print(k, hex(a), hex(rules), n, len(common), sorted(peers),
          Counter(m[88] for m in maps), common.intersection({621, 1205}))

for a in rows(0x60da1e78, 120, 20):
    if word(a) in (0x0100002e, 0x01000032, 0x01000022):
        print(hex(a), hex(word(a)), read(a+4, "II"), hex(word(a+20)), read(a+24,"II"))
for a in rows(0x60da0cd8, 17, 12):
    if word(a+4) in ids:
        print(hex(a), read(a, "3I"))
actions = [read(a, "3I") for a in rows(0x60da0da4, 51, 12)]
print([r for r in actions if r[0] in (88, 621, 1205, 2000, 2247, 2344)])
print(len({r[1] for r in actions}), read(0x60da1008, "3I"))
for a in (0x60da08f8, 0x60da0904, 0x60da09a0):
    p = word(a+8) - 0x60021020
    print(hex(a), read(a,"II"), main[p:p+32].split(b"\0")[0])
for a, first, n in [(0x60daad7c, 1, 96), (0x60daaefc, 7, 30)]:
    targets = read(a, str(n)+"I")
    print(hex(a), targets.count(0), hex(targets[12-first]), Counter(targets).most_common(1))
slots = [read(a, "II") for a in rows(0x60daaf74, 32, 8)]
print([i for i,(k,p) in enumerate(slots) if k == 0 and p == 0x60ba555e])
print([(i,k) for i,(k,p) in enumerate(slots) if k and (k & 31) != i])
print(hex(slots[12][1]))

for a,fmt in [(0x60f48400,"2H"), (0x60f4bd64,"4I"), (0x60f48514,"HHI"),
              (0x60f484bc,"HHI"), (0x60f9a428,"5I"), (0x60f99410,"HHI"),
              (0x60f3b7b8,"II"), (0x60f3b848,"II")]:
    print(hex(a), *map(hex, read(a,fmt)))
for a in (0x60f44aac, 0x60f44b84, 0x60f44ba8, 0x60f44824, 0x60f44e54, 0x60f44cec):
    print(hex(a), read(a, "3I"))
    for offset, step in [(12,12), (20,24), (28,24)]:
        ptr, n = read(a+offset, "II")
        print(hex(ptr), n, [(word(p+4), word(p+16) if step == 24 else None)
                            for p in rows(ptr, n, step)])
for a in (0x60f7dbd4, 0x60f7e21c, 0x60f7d094, 0x60f7c11c, 0x60f7c134,
          0x60f7d2ec, 0x60f7d304, 0x60f7d154):
    print(hex(a), read(a, "6I"))
for a in rows(0x60f977cc, 9, 36):
    print(hex(a), word(a), label(half(a+6)), hex(word(a+12)), word(a+16))
for a in rows(0x60fa02ec, 15, 28):
    print(hex(a), read(a, "4H"), label(half(word(a+8)+2)), *map(hex,read(a+12,"3I")))
for a,n in [(0x60f94a6c,34), (0x60f9fecc,33), (0x60fa0058,18), (0x60fa0130,33)]:
    print(hex(a), [(hex(p), read(p, "IHH")) for p in rows(a,n,12)
                   if word(p) in (0, 88, 621, 1205, 2247, 2344)])
print(hex(text), hex(index), label(3), label(96), label(2400))
for a in (0x60f52d7c, 0x60f52d90, 0x60f52dcc):
    print(hex(a), half(a), label(half(a+6)), half(a+2))
    for p in rows(word(a+12), half(a+2), 36):
        if a == 0x60f52d7c or half(p) in (173, 2270):
            print(hex(p), read(p,"3H"), half(p+10), label(half(p+10)), half(p+18),
                  label(half(p+18)), hex(word(p+24)), hex(word(p+32)))
        if half(p) in (598, 1043, 173):
            for off, count in [(24, half(p+2)), (32, half(p+4))]:
                print([read(q, "IHH") for q in rows(word(p+off), count, 12)])

p, dest = 0x6010c44c, 0x61b7bac8
while p < 0x601286b8:
    key, n = read(p, "HH")
    width = {1:1, 2:2, 4:4, 5:1}[key & 7]
    dest += -dest % width
    if key in (0xecc2, 0x85d4, 0x8b54, 0x8b64, 0x7b51):
        print(hex(p), hex(key), n, hex(dest))
    dest += width*n
    p += 4 + ((width*n+3) & ~3)
filters = []
for a in rows(0x603c891c, 54, 12):
    ptr, n = read(a+4, "IH")
    filters.append(dict(read(p,"HH") for p in rows(ptr,n,4)))
for k in (*ids, 451, 1205, 535):
    key, i = read(0x603fa158+4*k, "HH")
    print(k, hex(key), i, word(0x603c8bb0+4*k), Counter(f.get(k) for f in filters))
PY
```
