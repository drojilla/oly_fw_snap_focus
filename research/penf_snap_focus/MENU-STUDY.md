# Snap settings in the stock PEN-F menu

**Recommendation for E122 stock 3.1 build 3101.** Pursue menu option B
with a volatile distance row in A → AF/MF and a volatile toggle assignment
in B → Button Function. The [Focus Ring trace](#focus-ring-from-the-list-back-to-the-list)
shows that OK can close an editor even when the write fails. The
[Fn picker](#which-assignments-can-the-cursor-reach) skips disallowed
values. **1205 passes the same rule checks as MF, but neither stock picker
offers it. No Snap binding, action slot or persistent preference is qualified.**
Retain the [current setup model](../penf_snap_integration/CONTROLLER.md#lock-inputs-in-the-proposed-setup-menu)
as the reference for behaviour. Keep the [first target](../penf_snap_integration/variants/README.md)
off, at 2 m and unassigned on a fresh start.

**V** means static evidence for this build unless marked **V, GNU** for
bounded stock execution with modeled inputs or **V, model** for the separate
desktop model. **I** means inferred or proposed. **U** means
unresolved. Addresses are main CPU addresses unless marked as offsets or
RAM. IDs, counts, field offsets and zero-based indices are decimal.
All edits in these experiments occur in synthetic RAM. No device I/O,
firmware output or physical tests. A literal or relative-call match
verifies the reference candidate alone.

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
and order differ from the actual assignment lists.

**V, GNU.** With page 55 selected and row availability supplied, Right
on its first row (2270) runs `0x60c778c0 → 0x60c78a33 → 0x60c72f3a`.
The result is 4 and the route in RAM at `0x61618eb4` is (14, 33).
Supplying this pair to `0x60cd0242` selects item 33. The controller
at `0x60ccfef5` calls `0x60c72f5b` and type 22 opens **page 36**.
Its group 35 list at `0x60f47d30` has nine entries. Right at index 0
returns (8, 168). Three Down events and Right from the same start return
(8, 43). Each observed pair supplied to the controller reaches the
type 5 factory `0x60c7eff2`, constructor `0x60c7f039` and Fn-specific
initializer `0x60c7f4ac`. These are separate stack invocations linked
by their actual route results. Both controller runs stop before viewer
construction at `0x60ccff92`.

**V, GNU.** A separate ART control supplies (8, 205) from page 79's
Fn1 table. Type 33 adds a wrapper at `0x60c85359`. It reaches
`0x60c855e6 → 0x60c85521` and the same inner value factory and skips.
**U.** The entry conditions for page 79, physical page availability,
rendering of disabled entries and the meaning of the zero resources
are still open.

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
**U.** Ownership and validity of assignment 1205 outside these maps
are unknown. Setting ID 1205 independently maps to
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

**V. Resolver references.** Relative-call candidates from `0x602bd488` and
`0x602bd4c8` lead to `0x602bcf7c` at `0x602bd4a2` and `0x602bd4e2`,
then to lookup `0x602bd53b` at `0x602bcf92`. Both callers also have
candidates for `0x602bd40e` at `0x602bd4b1` and `0x602bd4f1`.
The [recall consistency pass](../../docs/color/pen-f/EDIT_AND_CAPTURE_MAP.md)
at `0x602bd508` has a reference to `0x602bd4c8` at `0x602bd51a`.

### Which assignments can the cursor reach?

**V, GNU.** The Fn initializer fills 24 words through the property
service's count and value methods. Each choice goes through slot +36
at `0x60c7f639`. The observed path is `0x6073567b → 0x6075f6ad →
0x602b9ef3 → 0x602bd488 → 0x602bcf7c → 0x602bd53b`. The first
matching rule wins in these cases, including ART and movie when the
ordinary 405 = 0 term also matches. With argument d1 = 0 the loop at
`0x602bd2e8` tests membership among the rule's **outputs**. A miss
returns 256 internally and the GUI eligibility method returns 0.
The child stores 1 for a skipped entry at the array pointed to by +96.
Down and Up at `0x60c807ac` and `0x60c80745` traverse the other
entries, including wrap. Both directions were checked against every
flag from each opening index.

**V, GNU.** The following cases start with reset values for the tested
fields, including 24 = 3, 44 = 0, 111 = 2, 405 = 0, 442 = 1,
832 = 1 and 680 = 0. The mode names describe the supplied fields.
The table gives eligible stock choices and the **complete** set skipped
in list order. Rule numbers are zero-based. The first three rows
apply to both buttons.

| Context and change | Rule for Fn1 / Fn2 | MF 88 | RAW 22 | Off 2000 | Skipped assignment values |
| --- | --- | --- | --- | --- | --- |
| Photo | 98 / 97 | Yes | Yes | Yes | 44 |
| ART, raw 111 = 101 | 74 / 73 | Yes | No | Yes | 44, 22 |
| Movie, 44 = 1 and 442 = 0 | 51 / 50 | No | No | Yes | 44, 106, 84, 2134, 88, 22, 2111, 684, 2268, 473, 605, 2351 |
| Movie effect, 44 = 1 and 442 = 1, Fn1 | 50 / — | No | No | Yes | Same as movie plus 34 |
| Movie effect, 44 = 1 and 442 = 1, Fn2 | — / 0 | No | No | No | All 24. Up and Down stay at index 12 |

**V, GNU.** A separate check at `0x60c7f589` and `0x60c7f64b`
excludes recording value 44 when another assignment in the nine-ID
list at `0x60f4989c` holds it. Changing only setting 48 from 44 to
2000 in the Fn1 photo control makes all 24 reachable. The indicator
for movie context (setting 44) is independent of this duplicate check.

**V, GNU.** With d1 = 1, supplying the test value in both LIVE and
current RAM instead runs the consistency calculation. The probe stops
at `0x602bd2ae`, before any corrective write. Among MF, RAW and Off,
each accepted choice compares equal. Each rejected choice maps to Off
except under Fn2 rule 0, where all three map to 2344. The list excludes
2344. **U.** The outer page might itself become inaccessible in that
state. An immobile cursor in the isolated child establishes neither a
visible empty menu nor behaviour while actually recording.

### Can 1205 carry Snap?

**V, GNU.** After the stock controls, the same eligibility method accepts
1205 for both buttons in photo and ART. Both movie cases reject it.
The LIVE comparison gives 1205 in photo and ART, 2000 in movie and
2344 for Fn2 with movie effect. This matches MF's policy. **It cannot
be selected on stock.** Neither 24-entry traversal contains it.
Injecting 1205 as the current assignment in synthetic photo RAM leaves
both controls at index 0. Menu returns 3 without a setter. OK goes
through `0x60c8244b` and stops at `0x607363b3` requesting **2247
(AEL/AFL)**. The value 1205 would be lost if that request succeeded.

**V, GNU.** Stock code **does read** a supplied 1205 as setting 47
or 571. The consistency path reads LIVE via `0x602bb81a → 0x602f073c`
and current via `0x602bad44`. In an independent ordinary application
lookup, `0x60b961b6` resolves the key, reads the current assignment
through `0x60b96472 → 0x60b9c98e → 0x607359ef` and passes 1205
through `0x60b9647a` to `0x60b9624d`. The 51-row scan falls through
to action 0. With remapping off and no prior substitution, MF gives
12, RAW 13 and Off 0. With setting 44 = 1, Off becomes 69 (action 9)
while 1205 still returns 0. These isolated reads do not simulate
press delivery or a preceding movie consistency pass.

**V, static.** No little-endian 1205 halfword occurs in
`[0x602b9d40, 0x602c6cf0)` or `[0x60b94000, 0x60bb8300)`.
Of 11 full-word matches in main, nine overlap possible long calls.
The other two, `0x60ea327c` and `0x60ef8734`, occur among numbered
records near 1204 and 1206. Neither was linked to setting 47.
**U.** No dedicated 1205 action was identified. Computed comparisons,
other readers, alternate AF paths and ownership outside the scan remain
open. **I.** Keep this value out of stock settings and saved banks.
Rule parity alone gives no press/release contract.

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
presentation in different contexts. **U.** The renderer's use of the
two lists remains open.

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
`0x61619048` via `0x60f484bc`. The trigger and the cursor list
therefore need separate checks.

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

### Focus Ring from the list back to the list

**V, GNU.** With page ID 54 supplied to `0x60c7703d`, the page override
at `0x60c7724d` constructs the group 67 cursor through `0x60c7dd0c`.
The [startup initializer mapping](../../tools/penf_input_recovery_probe.py)
places the list from `0x60207308` at RAM `0x61619048`. The stock
routine at `0x60c7e37d` requests two 26-byte arrays and uses the
relocated copy at `0x4700148e`. With every row available, the cursor
contains 13 keys. They match A's presentation order except for **598
(C-AF Lock)**. The next two halfwords at `0x60207322` repeat the
first two keys, 2357 and 98.
**U.** Later changes to the RAM list and physical row visibility remain
open. Neither allocation gives room for another key.

**V, GNU.** From index 0, five Down events reach Focus Ring. OK enters
`0x60c7816d`. The route check at `0x60c78a33` finds no child-page
match for 38. The scalar record at `0x60f43984` selects type 0 in
`0x60c72fa3`. This factory table starts at `0x60f3b8f8` and also
reaches `0x60c7eff2`. The 140-byte child obtains values 0 and 1
through `0x60c7f19b`. The parent holds the cursor at +88 and the child
at +92, with depth 2 at +80. The table follows three branches from the same
draft. All input events are supplied directly to `0x60c73065`.

| Delivered event | Editor and parent | LIVE / current for 38 |
| --- | --- | --- |
| Open with OK `0x900c` | Child index +90 starts at 0 | 0 / 0 |
| Down `0x9006` | `0x60c77641` forwards to the child. `0x60c807ac` moves index to 1 without a setter | 0 / 0 |
| Menu `0x900e` | Child cancel goes through `0x60c80913`. Parent releases both arrays and child, clears +92, returns to depth 1 and rebuilds the cursor via `0x971d` at index 5 | 0 / 0, no rollback write |
| OK, idle | Setter requests value 1. The write and current callback run before the parent requests timer 522 with argument 10 | 1 / 1 |
| OK, busy control | Same setter request. Take-status result 2 reaches rejection at `0x606b4aa6`. The parent still requests the timer | 0 / 0, no current callback |

**V, GNU.** In the idle branch, the child calls `0x607363b3` with
ID 38, operation 0 and value 1. The path runs through `0x6075fbed`,
`0x602b9dac`, `0x602badc5`, `0x602bb63a` and `0x602bad1c`.
`0x602f0762` first writes LIVE key `0x8b54`, index 38
(RAM `0x61b92564`). Then `0x602f029d` writes current key `0x8481`,
index 0 (RAM `0x61b7bd96`). Both reach `0x600751c5`. After the
dependency pass at `0x602bba66`, the registered current callback
`0x602bfca9` (descriptor `0x60373750`, +24) requests `0x603069b1`.
That service is modeled. There is no staged callback in this descriptor.
`0x602bbfed` then invokes the supplied observer `0x6075fedb` with
ID 38. The manager reaches the modeled `0x607607a1` boundary for 38.
The edit flag goes 1 then 0. Listener delivery and physical ring
behaviour are outside the trace.

**V, GNU.** Both OK branches leave event gate `0x61618eb0` set to
`0x9ac6`. Supplying this event twice increments the parent's +118
counter once, then releases the editor, resets the counter and clears
the gate. The cursor refresh request `0x971d` reaches the queue
boundary `0x60bca68f` while gated. Delivery is untested. Menu instead
refreshes synchronously here. **I.** A Snap editor needs a successful
commit signal. OK, editor closure and a scheduled refresh are each
insufficient. **U.** The origin, timing and ordering of the two supplied
events on a body remain unresolved.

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

### Distance lifetime for option B

**I. Prefer RAM for the first 17 mm design.** Use a validated default
index in the proposed built-in, lens-specific calibration table. Keep
2 m as the fresh display default, Snap off and shortcuts unassigned.
Missing or invalid calibration leaves the feature unavailable. A default
index grants no optical clearance. Keep the last confirmed index in
dedicated RAM until power-off. A highlight belongs only to the editor.
Cancel or a rejected commit must preserve the previous index. Reopening
the menu reads the RAM index. Keep a shortcut override separate from
the stock assignment so removing it restores the stock choice. Neither
selection may enter LIVE, current Mode fields, ACTIVE or saved banks.
This requires a separate binding for the stock-style control, including
readback, cancel, redraw and lifetime management.

**I.** A persistent preference would avoid reselecting after power-off
and might allow per-bank defaults. It would also require an exclusively
owned ID and key, current and bank representations, rules, defaults,
save scheduling, backup compatibility and a safe downgrade. The
[storage survey](STORAGE.md) and [key ownership check](calibration_loading/README.md#ownership-and-capacity)
provide no such ID. A persisted assignment in 47 or 571 has a separate
compatibility problem even if the distance is volatile. The 1205
reopen experiment gives a concrete failure case.

**U. Physical acceptance.** No RAM allocation or sleep lifetime is
qualified. In a separately approved phase, first record stock behaviour
for A and B on LCD and EVF. Check both dials, arrows, back, OK, held
keys across exit, busy rejection, mode changes and deferred callbacks.
Confirm the actual Fn choices in photo, ART, movie standby and recording,
including effect on/off and recording assigned elsewhere. A later
approved implementation would need these checks as well.

- Reopen after each confirmed distance, cancel and failed edit. Check
  that focus never moves on highlight or exit. Verify wake retains only
  the preference if its lifetime is established. Disarm on loss of
  context, lens removal, sleep and C1–C4 changes. Require fresh clearance
  and explicit activation after return.
- Check clean shutdown, battery removal after shutdown and restart.
  Expect off, default distance and no override. Compare stock AF/MF,
  Fn, COLOR, bank recall, resets and backup/restore before and after.
  Verify return to stock leaves no unknown assignment. A persistent
  proposal would additionally need retained values, interrupted-save
  behaviour, reset scope and migration evidence under separate approval.
- Preserve the [physical test sequence](physical/TEST-PLAN.md).
  Independently measure all seven presets from both directions on the
  first-generation 17 mm f/1.8. A remembered distance never proves focus.

## 5. Design comparison and recommendation

| Question | Custom Snap screen in the current model | Stock AF/MF row and Button Function entry |
| --- | --- | --- |
| Editing | **V, model** One draft holds enable, distance and assignment. OK applies all three. Menu cancels. | **I** Put distance in A and assign a toggle in B. An independent enable row or a second assignable action for cycling distance needs its own contract. Separate commits lose the single draft. |
| Navigation owner | **V, model** Snap owns arrows, OK, Menu and both dials while editing. Consumed button presses retain their matching releases after exit. | **I** Stock owns arrows, OK, Menu, both dials and button releases throughout. Snap observes a confirmed change and settled photo context. No Snap navigation capture is needed. |
| Shortcut and lock owner | **V, model** Original press owns the release. A possible AFL press during setup discards the draft and withdraws the selection. | **I** Preserve down/up ownership through reassignment and exit. Never infer cleanup of a held lock from a stock commit. Reconcile conflicting or deferred AFL before accepting any activation. Keep Movie with stock. |
| Physical UI unknowns | **U** Safe screen entry, focus and redraw, navigation timing, stale releases, dial direction, cancel and an AFL press held across OK. | **U** Actual page and filter selection in ART and video, text and icons, scrolling, cancel versus commit, live callbacks, assignment lifetime and bank/reset effects. |
| Shared physical unknowns | **U** Confirm the real Fn sources, press IDs, focus and exposure ownership, release after wake and loss of lens clearance. | **U** The same tests still apply, including target AF, profile changes during a press, stock MF restoration and the independent optical acceptance of every distance. |

### What option B needs

- [ ] Qualify a seven-value row, both display lists, cursor capacity,
  localized labels and help. Preserve all existing rows and routes.
- [ ] Prove private RAM ownership and a successful commit notification
  independent of OK and exit. Exercise busy, cancel, wake and resets.
- [ ] Qualify a volatile Fn choice, its filtering, both edges and cleanup
  through reassignment. One code cannot provide two independent actions.
- [ ] Preserve the [input and lock guarantees](../penf_snap_integration/CONTROLLER.md#fn1-and-fn2-as-snap-shortcuts)
  of the reference model. Require explicit activation in a cleared photo
  context and separate physical acceptance. Leave Movie and HSL intact.

## Reproduce the bounded traces

The [probe](menu_trace/probe.py) uses `tools/penf_emulator.py` and the
existing GNU MN10300 simulator `toolchains/mn103-gnu-build/penf-mn103`
through its binary input protocol. The [build record](penf-build-verified.json)
pins revision `87ffb882e0f4d73401a0746177ffabb8e8bbe4ac`, configured
with `--enable-sim` and `--disable-binutils`. The wrapper for standalone
objdump is `tools/penf_disasm.py`. Its default
`toolchains/binutils-2.45-build/binutils/objdump` was absent. The local
simulator contains GNU opcode and disassembly symbols. Execution and
comparison require only the simulator and Python.

```sh
shasum -a 256 analysis/penf_3.1/00_0100_403a0020.decoded.bin toolchains/mn103-gnu-build/penf-mn103
find -L toolchains -name '*objdump*' -type f
nm toolchains/mn103-gnu-build/penf-mn103 | grep -E 'mn10300_opcodes|print_insn_mn10300'
python3 -B -S research/penf_snap_focus/menu_trace/probe.py --compare
python3 -B -S research/penf_snap_focus/test_menu_trace.py -v
```

The pinned engine SHA-256 is
`12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267`.
The main identity appears below. [Saved evidence](menu_trace/evidence.json)
contains scenario inputs, instruction counts and digests, with an
[input-free test](test_menu_trace.py). Probe execution is serial.
Each invocation shares one budget across all resumptions. Limits are
100,000 per registry, 30,000 per page event, 900,000 per picker
construction, 2,000 per cursor step, 40,000 per rule query, 5,000
per injected exit and 10,000 per application lookup. Unmapped access,
fault, unexpected stop or budget exhaustion fails the run.

**Model boundaries.** The fixture runs the three stock registry
initializers. It supplies CPU 0, packed Mode objects with populated
pointer cache, LIVE, singleton receivers, the first observer and
relocated initializers. The allocator checks requested sizes. The
probe lists modeled calls in `MODELS` and `METHODS`. These cover
diagnostics, timers, queue submission, frees, page context, mode and
capture guards, unrelated consistency predicates, manager coordination
and the ring service. Default replies are zero except the row availability
method (1) and the separate busy test (2). The application lookup
supplies no special override or alternate remap. Selected page IDs,
GUI events, timer inputs and controller handoffs are supplied. No
scheduler, viewer rendering, flash backend or lens runs in this probe.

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
