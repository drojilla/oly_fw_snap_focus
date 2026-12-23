# Snap distance after shutdown and two close presets

Olympus PEN-F E122, stock 3.1 build 3101, first-generation M.Zuiko Digital
17 mm f/1.8. Source snapshot `cda5b3fb44b6a2e519f721a9ac68e28b2eb29334`.

The [round thirty decision](../penf_snap_integration/PLAN.md#round-thirty-digest-changes)
supersedes the nine-preset proposal below. The study and its hashes
refer to the original snapshot. The current model uses seven nominal
presets at 0.3, 0.5, 1, 2, 3, 5 m and infinity. Physical acceptance
remains open for every preset.

**Keep the last confirmed distance in private RAM for the first design.**
Start off, unassigned, displaying 2 m. No persistent slot passed the
ownership check. **300 and 500 mm are exact A3 requests.** Keep both
unavailable until separately calibrated. The camera code distinguishes a
reported object distance from a minimum-distance field. The latter's
value for this lens is unknown.

**V** denotes a static observation from the pinned files. **V, prior model**
identifies an existing bounded GNU MN10300 result with synthetic inputs.
**I** denotes an inference, estimate or proposal. **U** marks an open
question. This study only read files. It ran no firmware or simulator and
made no camera measurements. Addresses are hexadecimal main CPU addresses
unless identified as RAM, logical flash or file offsets. IDs and indices
are decimal, indices start at zero and ranges in brackets are half-open.

## What happens to Focus Ring

### From the editor to Mode RAM

**V.** The [setting registries](../../docs/color/pen-f/STRUCTURES.md)
and [Mode layout](STORAGE.md#static-survey) give the following map for
ID 38. The 0106 backup name is `MODE_FOCUS_RING`, with flag 1.

| Representation | Location and use |
| --- | --- |
| Typed current | `0x603fa1f0` maps to key `0x8481`, index 0. Default header `0x6010cc48`, one byte, default 0. Directory entry `0x61c2c424` points to working byte `0x61b7bd96`. Two independent index-zero reads call `0x600750ee` at `0x60495f0f` and `0x6049601e`. |
| LIVE | Key `0x8b54`, word `0x61b92564`. Getter `0x602f073c`, setter `0x602f0762`. |
| ACTIVE | Key `0x8b64`, part 0 at `0x61b93950`, part 1 at `0x61b94d38`. Getter `0x602f06e7`, setter `0x602f0710`. |
| Saved in RAM | Key `0x85d4`. Add `bank × 0x27d0` to `0x61b7be60` or `0x61b7d248` for part 0 or 1. Bank 0 is Current. |
| Staging and reset | Staging words `0x61896f78` and `0x61898a60`. The independent reset table at `0x603c8bb0 + 4 × 38 = 0x603c8c48` also supplies 0. |

**V, prior model.** In the [Focus Ring edit](MENU-STUDY.md#focus-ring-from-the-list-back-to-the-list),
highlight and cancel leave both values alone. Idle OK passes 1 through
`0x607363b3 → 0x6075fbed → 0x602b9dac → 0x602badc5 → 0x602bb63a →
0x602bad1c`. LIVE changes first, then current via `0x602f029d`. Both
reach `0x600751c5`. The callback in descriptor `0x60373750` at +24
reaches `0x602bfca9 → 0x603069b1` (service modeled). Busy rejection
leaves both at 0. Both OK paths request timer 522. The edit flag,
timer and editor release cannot certify a save.

**V.** Mode is a `0x20000`-byte image at `0x61b7bac0`. Its working
header has a u16 type `0x54`, u16 checksum and u32 counter, little endian.
In the default object at `0x6010c444`, the 873 records after +8 each have
a u16 key, u16 count and data padded to four bytes. In working RAM the
values are aligned by element width from +8. The separate directory at
`0x61c281e4 + 8 × (key >> 4)` holds key, count and a pointer.
The [directory reconstruction](storage/probe.py) accounts for all 4,096
entries. The typed records and all three arrays share the same save.

### Save trigger, comparison and backing copies

1. **V.** The [shutdown study](../../tools/penf_profile_context_probe.py)
   identifies `CameraCommon::shutDown`. Calls into `0x606efb9e` include
   `0x606f034c`. The fragment sets 1516 and 4021, calls `0x602f0d88`
   at `0x606efbb6`, then `0x602f0d1d` at `0x606efbcc`. Each has a
   wait helper `0x607609d4`. The addresses `0x602f0d83` and `0x602f0d18`
   passed to that helper precede the direct entries by five bytes.
   The two six-u16 requests to `0x6007561f` are respectively
   `(1,1,0,0,0,0)` at `0x602f0db8` and `(1,0,0,1,1,0)` at
   `0x602f0d4d`. Only the latter selects Mode at byte offset +8.
2. **V.** For operation 1 the previous store must succeed before the
   +8 test at `0x600756f6`. The dispatcher loads the descriptor pointer
   from `0x61b9db10` and calls `0x600733d8` at `0x60075703`.
   In the observed configuration the descriptor at `0xa1c281a8`
   has one backing pointer, `0xa1ef2c00`, and a null second pointer.
   On this path the change test is a **content comparison**. At
   `0x600733ff..0x60073416` both pointers advance by 8 and the length
   is reduced by 12 before `0x60023d15` at `0x6007340a`. This compares
   offsets `[8,0x1fffc)`, including both edits above. Equality takes
   the early return. The skipped header and last word are unavailable
   for allocation.
3. **V, prior model.** The [save controls](STORAGE.md#bounded-gnu-mn10300-results)
   and [dispatcher case](calibration_loading/README.md#save-reset-workspace-and-stock-restoration)
   show one changed word advancing counter 7 to 8, checksum repair and
   the full image reaching `0x600720e1` from `0x6007343a`. The halfword
   sum over the **entire** image must be zero modulo 65,536
   (`0x60073540`, validator `0x600734e3`). The fixtures stop at entry.
   Reload via `0x6007333e` used a separately supplied RAM copy.
4. **V, static continuation only.** For the observed zero operation
   argument the wrapper has a route via `0x60072120 → 0x6013024b`.
   Address translation `0x60071561` has the Mode alias triple at
   `0x60094dfc`. Classifier `0x600715c0` groups `0x61ef2c00`,
   `0xa1ef2c00` and both logical destinations and their aliases as
   class 2. That branch calls `0x6007136f` at `0x601302e7`.
   It updates byte `0x61171185` to `(old + 1) & 1` **before** the
   request and indexes `0x6117114c + 28 × selection`. The
   [initializer mapping](../../docs/format/pen-f/ADDRESS_SPACES.md)
   puts the triples at `0x6002f18c/0x6002f1a8` into these RAM rows.
   Both specify length `0x20000` and buffer `0xa1ef2c00`, with
   logical flash `0x400e0000/0x40100000`. The call at `0x60071395`
   reaches the [erase then program wrapper](../../tools/penf_preset_startup_audit.py)
   `0x60071267`. Its success path leads to read service `0x600224c2`
   at `0x600713a9`. This describes stock behaviour only.
5. **V.** The separate selection path from `0x60071658` requests
   two 512-byte reads at `0x60071676/0x60071699`, compares words at
   +4, and has full-read and sum-check paths via `0x60071b37` at
   `0x600716fd/0x600717ad`. The application reload at `0x600758f1`
   has a failure path to `0x600749c2` with selector 7.
   **V, prior model.** Injecting that failure restored all 873 defaults.

**I.** This supports alternating Mode copies on a normal save request.
**U.** No per-ID dirty bit or direct save on closing the Focus Ring
editor was established. The comparison answers whether a requested save
continues. It cannot say when callers request one. The direct entry
`0x602f0d1d` has 15 relative-call candidates, including eight in
`0x60748701..0x6074d3b4` outside the identified shutdown sequence.
Other tasks, delayed saves, counter wrap, interrupted writes, fallback
selection, physical programming and wear remain open. No evidence makes
power loss safe.

### C1–C4 and reset

**V.** All 54 mode/submode filters select part 0 for 38. Its entries
in the 856- and 855-ID transfer lists are `0x603cb414` and `0x603cbac4`.
`0x602c5f5d` reads LIVE and writes ACTIVE. `0x602c5e7b` reads ACTIVE
and writes LIVE. The [registered save and recall map](../../docs/color/pen-f/EDIT_AND_CAPTURE_MAP.md#4-bank-changes-and-publication-timing)
places the whole-bank store at `0x602f067a`, load at `0x602f063e`,
and dial recall at `0x602ba07b → 0x602bd80f → 0x602bd5f0`.
ACTIVE may already be the destination at `0x602bd696`. Committing
changed typed records at `0x602f0b80` and publishing LIVE at
`0x602f0c58` occur later. Temporary recall also has its own paths.

**V, prior model.** Separate [bank and reset fixtures](STORAGE.md#bounded-gnu-mn10300-results)
show registration routing for C1–C4 to (1,5), (2,6), (3,7), (4,8),
copies of both 1,274-word parts and filtered transfers for two contexts.
The bank-0 case at `0x602bdd92` calls `0x602c6125` and then stores
ACTIVE to Current. Both parts of 855 IDs including 38 receive defaults.
`0x602bde5b..0x602bde98` resets both ACTIVE parts and two staging arrays
for all 1,274 IDs. **I.** Expect registered part 0 of 38 to follow
the selected pair on these routes, with reset value 0 where covered.
**U.** Which physical Reset menu choice invokes each path, which banks
survive, subsequent publication and when a reset is persisted need testing.

## Looking for a spare

**V.** The [six lookup maps and filter counts](STORAGE.md#static-survey)
cover 1,722 IDs. No ordinary ID has a zero key. Of 1,274 distinct
ordinary (key, index) pairs, 1,272 fit their typed Mode records.
The exceptions 1202 and 1203 point to `0x9ff1` and `0xa001`, absent
from this Mode directory. Both occur in the 1,315-ID list and both
have resolver call candidates at `0x602befb2/0x602befa5` respectively.
Their current backing remains unresolved.

**V. Five zero-key map entries** occur at 4003 (`0x603fb592`),
10050 (`0x603fb6ae`), 10056 (`0x603fb6c6`), 10061 (`0x603fb6da`)
and 10073 (`0x603fb70a`). All lack backup names and have flag 0.
The last four occur at `0x603caf7c`, `0x603caf88`, `0x603caf92` and
`0x603cafaa` in the list starting at `0x603ca5ca`, duplicated at
`0x61139ede`. The two references to the
first list are `0x602c5ada` (1,315 entries passed to `0x602c5cfd`)
and `0x602c67ef` (membership scan). The loop at `0x602c5b21` also
covers 10000–10120 and calls the current setter at `0x602c5b2c`.
The typed paths at `0x602f0280` and `0x602f02e5` skip scalar access
for a zero key. No dedicated reader or writer of storage for 4003
was identified. **I.** A hole in the lookup has no demonstrated
payload, default or ordinary bank cell. No evidence identifies these
as reserved for expansion or as leftovers from a particular model.

### Ordinary IDs with little metadata

**V.** Exclude settings 931–966 in both parts and all other COLOR/HSL
state, 19 part 1, 451 and key `0x83b4` throughout. The latter three
have [documented stock conflicts](MENU-STUDY.md#4-what-can-survive-power-off).
Screening all ordinary IDs for absence from the 54 filters, callback,
rule-owner and conversion registries and named backup leaves 75. Also
removing the seven selection lists leaves **22**. All have backup flag
0. Absence from a rule's owner column still permits use as a condition.

**Every one of the 22 has a stock access path.** In the all-ID loop
at `0x602c5ae9`, calls at `0x602c5aeb`, `0x602c5af5`, `0x602c5aff` and
`0x602c5b0b` get defaults, set current, set LIVE and set both ACTIVE
parts respectively. The bank loop beginning
at `0x602c5bd3` includes a store at `0x602c5bdb`. A separate diagnostic
routine at `0x61106978` has a descending 1273-to-0 pass through
`0x611069aa` (current setter) and `0x611069b3` (LIVE setter), then an
ascending comparison at `0x611069d2` (current getter) and
`0x611069dc` (LIVE getter). The corresponding targets are
`0x602f029d/0x602f0762` and `0x602f024a/0x602f073c`. These loops
also cover the 408 ordinary IDs outside the filters as a group.
A call can be rejected. Physical invocation is unknown.

**V, reference candidates.** Additional call sites from the bounded
literal search below are grouped by target. This table includes all
matches of that ID search among the 22. R covers `0x602f024a`,
`0x602b9f84` or `0x602b9da3`. W covers `0x602b9f33`, `0x602b9dac`
or `0x602badc5`. The script prints the individual targets. Nearby
instructions may use the constant for another purpose or replace it
before the call. A dash means no extra match in this screen.

| ID | R call PCs | W call PCs |
| --- | --- | --- |
| 484 | `606d31e5 607722e9 60833747` | `6075f989 60824220 60832f94 608333eb` |
| 485 | `6030c927 606d4b83 606d5349 6075c52b 60762b50 60817cbc 608241ee 6082b116 6082c95f 6083388f` | `6075f994 6082b122 60832f7c 608333e0` |
| 522 | `60765360` | — |
| 529 | `608142eb 6081be20 6082c1b6` | — |
| 579 | `6081430e 6082c1db` | — |
| 599 | `6075f53e` | `6075fbe2` |
| 697 | `6093fb31` | — |
| 863 | `61107769` | `60802116 6081418e 60816310 60825110 608251f5 61107826 61107865` |
| 1123 | `606d4ba0 6082c97c` | `606d4be0` |
| 1271 | `606d6446 606d6522 606d664d 606d6775 608273b8` | `602c11df` |
| 57, 483, 527, 528, 548, 628, 666, 667, 834, 850, 1272, 1273 | — | — |

Conditions at `0x6038426c` and `0x603992a0` use 599 for 290/291 and
863 for 864. IDs 529 and 579 share button record `0xecc2` at indices
10 and 11. Constants 666 and 667 also appear in address-register
loads immediately before calls to `0x602bc3e3` at `0x602c51ba` and
`0x602c51c9`. Their role there is unresolved.

The separate key search finds scalar getter calls for `0xde84` (485)
at `0x60254582/0x60254606`, `0xdfd1` (522) at `0x6018ebce` and
`0xd721` (1271) at `0x6024c914/0x6025383e`. Calls for `0xe281` at
`0x60253d55/0x60af40a0` need an index check before attribution to
548 or 628 (indices 1 and 4). Even the unnamed part-0 filter example 39
has getter candidates `0x60831342/0x60831469` and setter candidates
`0x60825dcf/0x60826408/0x60831421`. For the 592 first-part-only,
non-HSL filter entries, whole-bank copies and the reset loops still
touch part 1. The [complete direct ACTIVE call census](storage/evidence.json)
lists 15 getter and 14 setter candidates, including the generic diagnostic
`0x6110924c` write and `0x61109261` read.

### Typed records and array tails

**V.** Among the 873 Mode keys, 20 are outside the six maps. Remove
the three arrays and the [disproved candidate](calibration_loading/README.md#ownership-and-capacity)
`0x83b4`. For the remaining 16 the search found no exact cached or
uncached pointer literal in main for a record start, its directory entry
or the corresponding backing start. It did find these uses.

| Keys | Stock references and disposition |
| --- | --- |
| `0xbac1` | Read at `0x606bb2d3 → 0x602f0fa1`, write at `0x606bb402 → 0x602f1045`, forwarding to `0x600750ee/0x600751c5`. Comparison and selection at `0x602f11f0/0x602f121b`. |
| `0xfa64` | Pointer at `0x60179c65`, reads at `0x60179c93/0x60179cae/0x60179cc9`. Setter candidates at `60179cf7 60179d2f 60179d58 60179e3a 60179e6c 60179fc3 60179fe6 6017a017 6017a045 6017a072 6017a088 6017a0af 6017a0e1`. Preserve the 27-word array. |
| `0x8844`, `0x83f2` | `0x6107f07c/0x6107f4d9 → 0x6108312f` with a comparison at `0x6108315a` for the first. The second number is passed in d1 at `0x6082af37 → 0x608366f6`. The helpers' roles as Mode users are unresolved. |
| `0x83d1 0x8822 0x9954` | Nonzero defaults. No dedicated access identified by the direct d0 key search. |
| `0x6bcd 0x8031 0x83e4 0x8511 0x8521 0x8831 0x8921 0x94c1 0x94f1` | Zero defaults. No dedicated access identified by that search. |

All are covered by directory construction, object unpacking, comparison
of packed data, save and reload. Numeric lookup, pointer getter
`0x600750c4`, scalar getter/setter, parameter overrides and diagnostics
are independent of ordinary IDs. No claim that every key has been
exercised through each service.

**V.** Among mapped records with explicit indices only, **65 elements
in 15 records** have no matching index. The reproduction prints each
index and nearby access candidates. For example, `0x8f22[0]` defaults
to 2000, but the other elements include named white balance settings.
`0x9812[0]` defaults to 540 and the pointer getter is called at
`0x6048670e/0x60557665/0x605d81ae`. Even an apparent match for the
desired default does not establish ownership. Exclude these records,
the 18/1/2 trailing words of banks/LIVE/ACTIVE and all padding.
**U.** Computed addresses, aliases into the middle of records,
external tooling, other processors and migration remain outside this
census. **Zero slots have positive evidence of exclusive use.**

## Persistence choices and acceptance

| Option | Evidence and risks |
| --- | --- |
| Private volatile selection | **I, preferred.** No write to Mode or card. Keep a draft separate, commit only after acceptance, retain the confirmed value while its context is valid. Disarm on bank change, sleep or lens loss. Discard on shutdown or reset. **U.** Private RAM ownership and wake lifetime. |
| Stock Mode | **V.** Whole-image save and bank/reset paths above. **I.** A global word could survive a bank reset or a return to stock, a banked word could reappear on recall. A torn save puts unrelated settings at risk. [HSL retention](../../docs/color/pen-f/HSL_TABLES.md#extended-range-integration) gives reason to plan for stale data. **U.** Ownership, wear, backup, downgrade and recovery. Reject. |
| Separate SD preference | **V.** [N08–N09](EXTERNAL-EVIDENCE.md) match proposed open/read/close at `0x60599595/0x60599715/0x6059959e` and a write call candidate `0x600781c3 → 0x60599615`. **I.** A user-prepared read-only default could survive stock restoration on that card. Saving the last selection would require a distinct, qualified writer. Card swaps, lock, removal, stale data and torn file or directory updates apply. No automatic C-bank semantics. **U.** Handle contract, actual counts, ordering, flush and atomicity. |
| Reuse calibration loading | **V, prior model.** The [combined SD reader](calibration_loading/README.md#running-main-and-task-context) can report 513 for a 512-byte request without proof of a copy. The separate host format checks a fixed table with CRC only. **I.** At most reconsider validated read infrastructure later. Keep preference data independent of calibration identity, trust, files and lifetime. A card change must invalidate pending reads. No calibration changes or writes. |

**I.** For any later preference format, store only a validated distance
in mm or an explicit infinity value, version and scope. An old index
would change meaning when rows are inserted. Reject unknown versions,
ambiguous identity, corruption and obsolete card or bank context. Use
2 m as display fallback, off and unassigned. Missing calibration keeps
Snap unavailable. The [desktop preference](snap_focus_ui.py) and
[virtual DistanceStore](../penf_snap_integration/body.py) deliberately
support a simulated restart. This differs from the proposed cold start.

**U. Physical checks under separate approval.** Establish stock Focus
Ring baselines for cancel, busy rejection, OK, exiting the menu, sleep,
clean shutdown and restart, including battery removal after shutdown.
Compare Current and each C1–C4 registration, a later edit, dial and
temporary recall, each Reset scope and supported backup/restore. Record
readback, actual ring direction, AF/MF, Fn, COLOR and any existing HSL
controls independently. Verify no Snap movement or Ready on any of
these transitions. Any later persistence proposal needs independent
evidence of interrupted-save recovery, stale values after return to stock
and unchanged unrelated settings. Start fault testing off-device. For
SD include absent, locked, full, swapped, short, corrupt and stale media.
No live power interruption or firmware transition is part of this study.

## Two near distances

### What the body can represent

**V.** Applying the [SF-006 parser and conversion](SF-006.md#lens-focus-diagnostic-arguments)
gives the following synthetic examples. The selector token is `0003`.
Both tokens are bare hex. A token of `300` or `500` would mean 768 or
1280 mm respectively. The byte order below is in the descriptor.

| Distance | Argument token | Finite quotient | A3 u16 | Low byte first |
| --- | --- | ---: | --- | --- |
| 0.3 m | `0000012C` | 300 / 5 = 60 | `003c` | `3c 00` |
| 0.5 m | `000001F4` | 500 / 5 = 100 | `0064` | `64 00` |
| Infinity control | `FFFFFFFF` | special −1 | `ffff` | `ff ff` |

The parser `0x60188bfa` supplies numbers to the diagnostic handler.
The selector-3 builder at `0x6017bcc1..0x6017bce0` handles −1, otherwise
uses signed division by five, truncation toward zero and the low halfword.
The reviewed construction at `0x6017202e`, command branch `0x60172268`,
A3 selection at `0x601724a9` and B0/B1 packing show no minimum-distance
test. **V, prior model.** Even the malformed token `7xD0` produced 7
and field 1 in separate parser and conversion windows. The saved seven
preset sweep did not test these two requests. **U.** No guarantee about
untraced callers, intervening tasks, bus delivery, lens-side clamping,
safe travel or optical arrival. A successful echo can come from stale
data. The [synchronous reply cases](SF-006.md#actual-copy-and-return-value)
include a match after zero bytes copied.

### What the 17 mm reports

**V.** There are two different fields.

- [SF-007](SF-007.md#timestamp-and-private-state) identifies the full
  descriptor's **+0x0c** as the 32-bit `obj_dst`. Live View parser
  `0x601651c7` scales reply bytes 6–7 by five to mm, with `ffff` mapping
  to −1. This is a changing status estimate. The smallest sample seen
  there would still be insufficient to establish a mechanical limit.
- The lens-characteristics diagnostic calls `0x60160fb1` at
  `0x6016847d`, checks for null, reads a count at descriptor +`0x266`
  and indexes 16-byte rows at +`0x280` (`0x60168497..0x601684c4`).
  Row +`0x0c` corresponds to `ld_max_min`. **Row +`0x0e` is the u16
  printed as `dst_min`**. The load at `0x60168529` is followed by the
  label reference `0x6016852e → 0x601bb164` and call to `0x6016c18d`
  at `0x60168532`. The resulting descriptor offset is
  `0x28e + 16 × row`. Independently, the copy loop at
  `0x6016160d..0x6016162e` transfers eight halfwords from RAM
  `0xa1c40080` into the first row via the pointer at `0xa1c40090`.

**U.** The diagnostic prints a hex number. Its units, validity, source
for each row and value for an identified first-generation 17 mm f/1.8
are unverified. No such lens response is present in the evidence used.
Neither A3 units nor reports for the [17 mm f/2.8](EXTERNAL-EVIDENCE.md)
can supply it. A later observation needs confirmed [lens identity and
session](clutch_source/README.md#from-a-lens-response-to-a-level),
row count, raw minimum, units and independent nearest sharp plane.
Leave the lower operating limit unknown.

## What a nine-preset experiment would change

**I, future work only.** Use ascending
`(300, 500, 1000, 1500, 2000, 2500, 3500, 5000, None)`.
Default 2000 moves from index 2 to 4. Check wrap in both directions
through infinity, 300, 500 and 1000. Keep infinity distinct from zero.
Below, F means [focus](README.md) and L means the
[integration lab](../penf_snap_integration/README.md). No source,
fixture, baseline or specification was changed.

| Area | Source and verification impact |
| --- | --- |
| Model | F `snap_focus_calibration.py` owns `PRESETS_MM` and strict membership. `snap_focus_model.py` already encodes positive multiples of five through 327670, but `prepare_a3` also requires a matching calibrated preset. Check `snap_focus_controller.py`, `snap_focus_session.py`, `snap_focus_locks.py` and `snap_focus_ui.py`. Extend F `test_snap_focus_{calibration,model,controller,session,ui}.py` for both fields, missing or wrong rows, stale callbacks, cancellation, wrap, invalid neighbours and the 2 m fallback. |
| Calibration | Two more independent nominal pulse and tolerance pairs per identity. No extrapolation. L [workflow.py](../penf_snap_integration/workflow.py) uses a strict zip with seven synthetic pulses. Preserve every existing distance-to-pulse association and supply two distinct synthetic fixtures before importing the module. Audit `PROFILES` and `body.py` where the virtual tolerance is 1. These values have no optical meaning. |
| Controller and oracles | L [native_controller.py](../penf_snap_integration/native_controller.py) has its own unrolled allowlist in `request`. Add both comparisons and field assignments. Keep `protocol.py` infinity, 72-byte event, 92-byte state and session checks. Compare with `reference.py` and extend the independent tuples in `button_oracle.py` and `contract_oracle.py`, including `Contract.preset = 2` at present. Check `test_button_ownership.py`, `test_contract_oracle.py` including numeric draft indices, `test_body.py`, `readiness/adapter_inputs.py`, `test_readiness.py` and `variants/check_model.py`. Preserve historical replay inputs. |
| Controller cases | L `traces.py` and `test_controller.py` have seven pulse cases and six invalid ACKs per distance. Expect 49 → 63 preset checks and 71 → 83 invalid checks with other controls fixed. Recompute seeded random traces as well. Require exact agreement on fresh copy, stop, timeout, interruption, selection change and rejection. |
| Stock evidence | F `check_focus_native.py` has an explicit finite encoding list and diagnostic token cases. The separate `a3_presets` sweep grows from 14 to 18. Cover both prefixes and the synchronous path in `check_focus_a3.py`. L `stock_lens.py` crosses two prefixes with two copy outcomes, 28 → 36 A3 cases. Its D1 controls are separate. Check F `test_probe_controls.py`, `test_focus_workflow.py`, `test_focus_landmarks.py` and L `test_records.py`. |
| Charts and evidence audit | F `physical/focus_chart.py` derives pages from the tuple. Check `physical/test_focus_chart.py`, `focus_trace.py`, `focus_replay.py`, `analyze_focus_measurements.py`, `focus_audit.py` and `test_focus_{trace,measurements,audit,workflow}.py`. Replace positional assumptions such as `presets[2]`, seven centres and tolerances, and the slice that assumes 1000 first. Nine references, 18 groups for two sessions, 54 shots per six-shot session and 36 window pairs change overlap and shot assertions. |
| Display | The [historical prototype](../../docs/focus/pen-f/prototype/index.html) at the study revision had scale marks for 0.3/0.5 but seven buttons, arrays and a seven-column grid. Review the first-mark clamp, initial and fallback index 2, embedded replay and simulated restart. L `preview.py` pins the page revision and digest. Check `test_lab.py`, `dom_test.js` and `browser.js`. Two extra ten-frame status groups and two four-frame sweep steps would take 132 frames to 160 if the remaining scenarios stay fixed. Check LCD and EVF. |

**V → I. Evidence dependencies.** The present hashes are below. Any
future comparison needs independently reviewed nine-row evidence.
Keep seven-row results reproducible. Account for the 1,105-case count
and report digest in F `test_focus_landmarks.py` and `RECORD_HASH` in
L `test_records.py`. L `verify.py` compares `stock-evidence.json` before
the native integration report. `integration-evidence.json` includes
source, controller, scenario, routing, demo, stock and display digests.
Review `readiness/coverage.json` if its histories change. F
`calibration_loading/probe.py` pins the original controller size.
L `code_space/probe.py` pins the integration digest and inventories inputs.
Both directories have their own `evidence.json` and `test_evidence.py`.
Changing an expected digest alone cannot establish equivalence.

### Space arithmetic

**V** baselines come from [code_space](../penf_snap_integration/code_space/README.md).
**I** projections below assume the same emitter, draft strings and adapter
estimates. No controller was built for this study.

| Item | Seven → nine, bytes | Reason |
| --- | ---: | --- |
| One built-in profile | 60 → 68 | Header 12, identity 16, nine u16 pairs, CRC 4. The record itself grows 44 → 52. |
| Optional host envelope | 192 → 224 maximum | F `calibration_loading/calibration_file.py` independently fixes the order and `16s14H` layout. Nine pairs require 18 halfwords and explicit format versioning. Four records plus 16 bytes of header and CRC exceed the current cap. Reject old layouts, revisit length and overlap tests. No SD loader is assumed. |
| Uncompressed isolated function | 1,940 → 1,986 | L `mn103.py` emits 15 bytes for each comparison, 5 for a small field store and 3 for the jump. Both fields fit 7 bits. Still exceeds 1,888. |
| Compact inline | 1,384 → about 1,418 | L `code_space/compact.py` uses 3 + 3 + 1 + 2 bytes for load, immediate, compare and short skip, then 5 + 3 for store and jump. Other branch spans may change. |
| Table alternative | 1,280 code plus 60 → 76 data | Nine 8-byte key/field pairs plus a 4-byte terminator. Check `request_copy` against all nine and remeasure code and stack. This table is separate from calibration. |
| Distance labels | 48 → 64 | L `code_space/catalogue.py` would add two terminated UTF-16 strings, `0.3` and `0.5`. Verify glyphs and layout. |

The following projection uses the smaller budget at `cda5b3f`. The
[current English-only estimate](../penf_snap_integration/code_space/README.md#totals-for-english-notices)
supersedes it. Under the original assumptions,
four-byte rounding adds 8 in section 1, 16 in section 5 and about 36
in section 8. This would change 5,644/7,232 to about 5,704/7,232,
leaving 368, 228 and 468 respectively in those groups. Section 4
still has only 32. Remeasure branch relaxation, alignment, all groups,
stack and lifetimes. **Zero bytes are qualified for placement.**

## Optical work required

**I.** Use the [prototype's planning convention](../../docs/focus/pen-f/SNAP_UI_DESIGN.md)
with focal length 17 mm and circle of confusion 0.015 mm. For nominal
distance `s` in mm and f-number `N`, let `q = (s − 17) × N × 0.015 / 17²`.
Near and far are `s / (1 + q)` and `s / (1 − q)`. Values in mm, rounded
independently. The model approximates object distance by the nominal
setting. Real principal-plane location, internal focusing and magnification
can matter at short range.

| Aperture | 300 near–far | Width | 500 near–far | Width |
| --- | ---: | ---: | ---: | ---: |
| f/1.8 | 292.3–308.1 | 15.9 | 478.4–523.6 | 45.2 |
| f/2 | 291.4–309.1 | 17.6 | 476.1–526.4 | 50.3 |
| f/2.8 | 288.1–312.9 | 24.7 | 467.2–537.7 | 70.5 |
| f/4 | 283.4–318.7 | 35.4 | 454.4–555.7 | 101.3 |
| f/5.6 | 277.2–326.9 | 49.7 | 438.4–581.7 | 143.2 |
| f/8 | 268.5–339.9 | 71.5 | 416.5–625.4 | 209.0 |

**I.** At 300 mm and f/1.8 the nearer allowance is only about 7.7 mm.
Use a **proposed combined setup uncertainty of at most ±1 mm** at both
targets, below one A3 step. Record the measured distance, datum, tilt,
flatness and uncertainty separately. The analyzer compares integer
distance to the preset. Keep off-target trials labelled separately.
Neither the 5 mm command step nor depth of field defines an acceptance
tolerance in pulses.

**U.** Follow the [physical phase gates](physical/TEST-PLAN.md).
Only a separately approved extension could add these targets.

1. Establish safe range and both approach directions first. Use a fixed
   tripod, axis through the cross, sensor plane parallel to a flat print,
   and measure **from the sensor plane**. Check both print scales at
   100%. A 0.5° tilt contributes about 0.44 mm over 50 mm. Keep the
   centre clear, use a measured small region if A4 is cropped, and place
   the optional [45° strip](physical/READING-RESULTS.md#read-the-45-strip)
   with zero at the same depth. Axial displacement is strip distance
   divided by √2.
2. Start with independent magnified stock MF references at f/1.8 and
   three freshly focused approaches per side, per target. Record failures,
   clutch position, lens identity, lighting and exposure. Repeat at
   stopped-down apertures to check focus shift. A sharp f/8 frame can
   conceal a poor wide-open result. Stop for review. Do not force a
   near-side approach or infer it from the other direction.
3. Later instrumented evidence would need exact request identity,
   actual A3 response copy, independent stop and fresh D1/AD pulse
   through exposure. Repeat after remount and restart in a separate
   session. Review optical results independently, estimate median and
   worst deviation in each series and freeze tolerances before validation.
   For the proposed nine presets, record overlaps across all 36 pairs
   for information. Check each repeat against its selected preset's
   own window. Reject uncertain attribution, clipping, stale samples
   or inconsistent results. No preset has physical acceptance.

## Reproduction

Run at repository root with existing decoded inputs only. No package,
emulation, hardware or network access is needed. The container SHA-256
in the [manifest](firmware-decode-manifest.json) is
`77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c`.
Main base `0x60021020`. The table query below checks both component
hashes. The local standalone MN10300 objdump was absent. For instruction
forms I consulted the GNU opcode table in the pinned tool as data,
alongside [the project emitter](../penf_snap_integration/mn103.py)
and stock probe addresses. No GNU executable was run.

| Input or prior record | SHA-256 |
| --- | --- |
| GNU MN10300 tool, opcode reference | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |
| [Menu](menu_trace/evidence.json) | `a75634bbc2f20af30c18c29994e45a647d504770f64b0d681a28cd27df193c32` |
| [Storage](storage/evidence.json) | `e09138286587a9c912fc471480c1724361954755daad8ef301bf81a9b827f58e` |
| [Calibration loading](calibration_loading/evidence.json) | `b38d872df2871994b9384c3c0ee26822ada7981c6cc7c9bfeb9f178fed603ed0` |
| [Focus](focus-native-results.json) | `b68c78cf4021825215ef47a157290c65c8de58a44da69e02abc47f480b04c5ed` |
| [Stock integration](../penf_snap_integration/stock-evidence.json) | `4acfb40e5cf38d234e53461ad6db23d9558951bee2ab663d74d6714a1f339c67` |
| [Integration](../penf_snap_integration/integration-evidence.json) | `543bee39a160f8b50b7d0688d3a74947fe4adab3ac298ef73458e0b4798d74ea` |
| [Space](../penf_snap_integration/code_space/evidence.json) | `82c5b470b816a79b697c1aa6b428133d1bb5b3c707717736c972f2fc269ebff0` |

```sh
f=research/penf_snap_focus
l=research/penf_snap_integration
shasum -a 256 toolchains/mn103-gnu-build/penf-mn103 "$f"/menu_trace/evidence.json \
  "$f"/storage/evidence.json "$f"/calibration_loading/evidence.json \
  "$f"/focus-native-results.json "$l"/stock-evidence.json \
  "$l"/integration-evidence.json "$l"/code_space/evidence.json
for t in 0x602f0d18 0x602f0d1d 0x6007561f 0x600733d8 0x6007136f \
  0x602c5ae9 0x61106978 0x602f06e7 0x602f0710 0x601bb164
do
  python3 -B tools/penf_disasm.py --refs "$t"
done
```

For independent review with a separate MN10300 objdump, use the
[one-window command](SF-005.md#reproduction) on each relevant interval.
Keep output local. These additional half-open windows pin the principal
new observations.

| Window | SHA-256 |
| --- | --- |
| `600733d8..60073443` | `f42fa8c92e419513292eb517bc665e266e04b50e2b3b8592411e3c100abed8ed` |
| `6007136f..600713b8` | `26c81ce3db46a0ebac8637214c86a2ffe208abe0d093f055b0d2151b2b831d7a` |
| `602c5ae9..602c5b21` | `21594a60dcc2a1e931cff64110e24c08612096f09ad1bbc618f9276d86a2fbb8` |
| `61106978..61106a3c` | `135eefe9e37777a3e42716475f733e6ba8e66f5b904904dd262b5b4bc23f1665` |
| `60168479..60168554` | `ade9b79347004277e426a292bd7e523a51359e83706a30c36d627f534ad16ce7` |

The read-only query parses only the two literal tables in
[storage/probe.py](storage/probe.py). For each immediate ID or key
pattern, it takes the first in-image relative call candidate within
the indicated short span and reports matches for the selected services.
This is a reproducible screen. It does not decode intervening control
flow, prove which index reaches a service or exclude computed users.
Use Python 3.12.

```sh
python3 -B - <<'PY'
from ast import Assign, literal_eval, parse
from hashlib import sha256
from pathlib import Path
from struct import calcsize, pack, unpack_from
import re

root = Path("analysis/penf_3.1")
b = (root / "00_0100_403a0020.decoded.bin").read_bytes()
r = (root / "02_0106_42e00020.decoded.bin").read_bytes()
if (sha256(b).hexdigest() != "a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4"
    or sha256(r).hexdigest() != "be3c04d34297eeeb1ad84d8e186d8549e131080a65889e9ebbade77b6fcc078d"):
    raise SystemExit("Wrong input")
base = 0x60021020
def get(a, fmt="I"):
    return unpack_from("<"+fmt, b, a-base)
def rows(a, n, fmt):
    return [get(a+i*calcsize("<"+fmt), fmt) for i in range(n)]
def hits(data):
    return [base+m.start() for m in re.finditer(re.escape(data), b)]
tree = parse(Path("research/penf_snap_focus/storage/probe.py").read_text())
tables = {node.targets[0].id: literal_eval(node.value) for node in tree.body
          if isinstance(node, Assign) and getattr(node.targets[0], "id", "") in ("MAPS","LISTS")}
mapping = {i+j: t for i,n,a,f in tables["MAPS"] for j,t in enumerate(rows(a,n,f))}
src, dst, rec = 0x6010c44c, 0x61b7bac8, {}
while src < 0x601286b8:
    k,n = get(src,"HH")
    w = {1:1,2:2,4:4,5:1}[k & 7]
    dst += -dst % w
    rec[k] = (src,dst,n,w)
    dst += n*w
    src += 4 + ((n*w+3) & ~3)
schema = 20710368
n,off,_,_,nf,fo = unpack_from("<6I", r, schema)
names = {unpack_from("<H",r,schema+off+72*i)[0] for i in range(n)}
flags = dict(unpack_from("<HB",r,schema+fo+4*i) for i in range(nf))
filters = [dict((i,p) for i,p,_ in rows(a,n,"HBB"))
           for _,_,a,n,_ in rows(0x603c891c,54,"HHIHH")]
sparse = set(range(1274)) - names - set().union(*filters)
for a,n,stride in [(0x60372a6c,460,60),(0x603a0508,275,20),(0x603dffcc,968,20)]:
    sparse -= {get(a+stride*i,"H")[0] for i in range(n)}
print("Before lists", len(sparse))
for a,n in tables["LISTS"]:
    sparse -= {i for i, in rows(a,n,"H")}
    print("List copies", [hex(p) for p in hits(b[a-base:a-base+2*n])])
zero = {i for i,t in mapping.items() if not t[0]}
print("Sparse", sorted(sparse), "zero", sorted(zero))
print("Missing ordinary keys", [i for i in range(1274) if mapping[i][0] not in rec])
print("Ring", mapping[38], rec[0x8481], flags[38], {f[38] for f in filters})
print("Banks", rows(0x6002f18c,2,"3I16x"))
print("Minimum label", [hex(p) for p in hits(pack("<I",0x601bb164))])
for parent,_,rules,n,_,_ in rows(0x603a0508,275,"HHIIII"):
    for c,nc,_,_ in rows(rules,n,"4I"):
        for i,_,_,_ in rows(c,nc,"4H"):
            if i in sparse:
                print("Condition", hex(c), i, parent)
keys = {t[0] for t in mapping.values()}
outside = rec.keys() - keys - {0x85d4,0x8b54,0x8b64,0x83b4}
gaps = {}
for k,(a,p,n,w) in rec.items():
    if k in outside:
        ptrs = (p,0x61c281e4+8*(k>>4),p-0x61b7bac0+0x61ef2c00)
        print("Unmapped", hex(k), hex(p), n, w, any(b[a+4-base:a+4-base+n*w]),
              [hex(h) for v in ptrs for d in (0,0x40000000) for h in hits(pack("<I",v+d))])
    if k in keys and (k,) not in mapping.values():
        missing = [j for j in range(n) if (k,j) not in mapping.values()]
        if missing:
            gaps[k] = missing
            print("Index gaps", hex(k), missing)
print("Total gaps", sum(map(len,gaps.values())))

def report(k, starts, skip, span, targets):
    found = set()
    for p in starts:
        for x in re.finditer(rb"[\xcd\xdd]", b[p+skip-base:p+span-base]):
            pc = p+skip+x.start()
            to = pc + get(pc+1,"h" if x[0]==b"\xcd" else "i")[0]
            if base <= to < base+len(b):
                if to in targets:
                    found.add((pc,to))
                break
    if found:
        print(k, [(hex(a),hex(t)) for a,t in sorted(found)])
ids = {0x602f024a,0x602b9f84,0x602b9da3,0x602b9f33,0x602b9dac,0x602badc5,
       0x602f029d,0x602f073c,0x602f0762,0x602f06e7,0x602f0710,0x602bd488}
for i in sorted(sparse | zero | {38,39,1202,1203}):
    starts = hits(pack("<BH",0x2c,i))
    if i < 128:
        starts += hits(bytes((0x80,i)))
    report(i, starts, 2, 18, ids)
for i in (666,667):
    report(i, hits(pack("<BH",0x24,i)), 3, 10, {0x602bc3e3})
for k in sorted(outside | gaps.keys() | {mapping[i][0] for i in sparse} | {0x8481}):
    starts = hits(pack("<BBI",0xfc,0xcc,k))
    report(hex(k), starts, 6, 30, {0x600750c4,0x600750ee,0x600751c5,0x602f0fa1,0x602f1045})
for reg in range(0x24,0x28):
    report("0xfa64 via address register", hits(pack("<BH",reg,0xfa64)), 3, 26, {0x600751c5})
for N in (1.8,2,2.8,4,5.6,8):
    for s in (300,500):
        q = (s-17)*N*0.015/17**2
        near, far = s/(1+q), s/(1-q)
        print(N, s, *(round(x,1) for x in (near,far,far-near)))
PY
```
