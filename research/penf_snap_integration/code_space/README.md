# Snap code space on stock PEN-F 3101

**The 17 mm design uses English, Spanish and Japanese notices.**
Keep the 1,370-byte controller experiment in one piece, use stock glyphs,
keep calibration in main and leave SD loading out. English is the default
for every other menu language. With the smaller adapter estimates this
uses **5,632 of 7,232 candidate bytes** including alignment. The total
margin is 1,600 bytes. Only 32 remain in the tightest group. If Japanese
glyph reuse fails on the camera, drop only Japanese. Keep Spanish.

**Zero bytes are qualified for use.** The larger adapter estimates exceed
supply even with English alone. A later SD design leaves 532 bytes in the
smaller three-language case before a verifier and unpriced dependencies.
Neither version is ready to build or test on a camera.

This study covers [variant A](../variants/README.md) only, Olympus PEN-F
E122 stock 3.1 build 3101 without the HSL extension. The original study
used revision `96d102dc3ad1f031f4fafb31e005f5f7c33f5db5`. The current
replay pins the [notice language integration report](../PLAN.md#notice-languages-digest-changes).
The [evidence](evidence.json)
separates static measurements, bounded execution on GNU MN10300 and
planning estimates. No Snap bytes were placed in a firmware image.
No BIN, device access, physical test or change to stock, HSL or existing
controller sources was involved. All intervals are half-open.

## What was measured

[The current ABI](../CONTROLLER.md) has a 72-byte input event and a
92-byte mutable state. The original function rebuilt in memory matches
`offline.controller` in [the integration record](../integration-evidence.json).
Each experiment uses the same event and state layout. The [builder](compact.py)
replays the original dispatch, request and feedback on a fresh emitter.
The unchanged encoding and exit path must first reproduce the original
bytes. Only the two final copies below were tested against the model here.

| Isolated function | Code | Additional read-only bytes | Code margin in section 3 | Code margin in section 8 |
| --- | ---: | ---: | ---: | ---: |
| Original | 1,918 | 0 | −622 | −30 |
| Short forms and shared jump targets, intermediate measurement | 1,422 | 0 | −126 | 466 |
| Inline preset tests and shared withdrawal path | 1,370 | 0 | −74 | 518 |
| Table lookup and shared withdrawal path | 1,266 | 60 | 30 | 622 |

The short forms use register clears, small signed immediates, zero-offset
loads and stores, immediate comparisons and reuse of a comparison operand
on straight-line paths. A reverse pass shortens conditional transfers
within signed byte reach. Of 84 shortened branches in the inline variant,
51 reach an existing jump to the same destination. Off and Unavailable
set status and share one attempt clear before returning. This changes
intermediate write order. Serialize the entire operation and publication
before considering it for concurrent users.

The other copy replaces the exact seven comparisons with seven pairs
of 32-bit words and a terminating zero key. It uses the
[SF-006 units and infinity rule](../../penf_snap_focus/SF-006.md#lens-focus-diagnostic-arguments).
The table is separate from the lens profile. It saves 44 net bytes but
needs an intact terminator, another read-only region and a saved a2.
It cannot fit with its own data in section 3. The inline version fits
section 1 alone by 22 bytes, leaving too little for the local observers.

**Modeled execution.** Both final copies match the Python model across
548 controller scenarios and 7,242 events, 2,620 routing cases and 132
display frames. The harness compares the state fields at every native
event and compares the resulting summaries with the pinned Python record.
There were 31,119 event calls per copy. Identical packed state and event
bytes reuse a result only within that copy, with 4,932 distinct inputs
run in fresh GNU processes. The longest observed calls used 131 and 155
instructions respectively, including the caller, under a limit of 500.
No camera or stock code runs in this part. The display comparisons
include both notices in all three languages and English fallback.
Desktop layout is checked separately in the [preview](../README.md#checks).

The caller supplies a0 for state and a1 for the read-only event. d0 returns
the status and d1 is scratch. The experiment checks a0, a1, d2, d3, a2,
a3, stack balance, return and status agreement. Inline uses the existing
CALL/RET mask 0 and frame 4 with eight mapped stack bytes. Table uses
mask `0x20`, frame 8 and twelve mapped bytes. These synthetic calls do
not qualify stock interrupt frames, flags, MDR or loop registers.
[The probe](probe.py) stops on a fault, unexpected result or budget overrun.

## Supply in main

**Static.** [The section reader](../variants/audit.py) checks eight
12-byte descriptors from `0x60026d7c` against main base `0x60021020`,
logical payload base `0x403a0020` and the [independently listed ends](../../../tools/penf_preset_startup_audit.py).
It clips the search to each load before counting trailing FF. For runs
of at least 256 bytes the [audit convention](../../../tools/penf_code_space_audit.py)
retains 64 bytes at each edge and aligns inward to 16. The margins have
no demonstrated protective effect. The FF runs within the loads total
8,176 bytes. The last column counts raw literal matches in main and in
all four components including main, then relative matches.

| Section | Logical source | CPU load | FF | Studied CPU interior | Bytes | Main / all / relative |
| ---: | --- | --- | ---: | --- | ---: | ---: |
| 1 | `404c1800` | `60142800..601cb000` | 1,532 | `601caa50..601cafc0` | 1,392 | 4 / 22 / 0 |
| 2 | `405a9800` | `6022a800..60428000` | 976 | `60427c70..60427fc0` | 848 | 32 / 34 / 0 |
| 3 | `407b1800` | `60432800..6069b800` | 1,428 | `6069b2b0..6069b7c0` | 1,296 | 10 / 37 / 7 |
| 4 | `40a33800` | `606b4800..60a50000` | 404 | `60a4feb0..60a4ffc0` | 272 | 1 / 5 / 0 |
| 5 | `40df5000` | `60a76000..60fdc800` | 1,380 | `60fdc2e0..60fdc7c0` | 1,248 | 4 / 16 / 0 |
| 6 | `4138f000` | `61010000..610f2000` | 428 | `610f1ea0..610f1fc0` | 288 | 0 / 4 / 0 |
| 7 | `4147f000` | `61100000..61100000` | 0 | Empty | 0 | — |
| 8 | `41483000` | `61104000..6115b800` | 2,028 | `6115b060..6115b7c0` | 1,888 | 7 / 26 / 0 |

[The census](supply.py) checks little-endian words at every alignment for
CPU, logical flash and both +`0x40000000` representations. It also runs
the upstream raw transfer scan across main and the 6 KiB helper relocated
to `0x47000800`. No additional relative matches came from the relocation.
The [section 3 reference review](../../../tools/penf_code_space_reference_audit.py)
places its branch patterns in CMIO data. The scan does not classify
every hit, distinguish all instruction boundaries or rule out computed
users. No stock function or data object has sufficient evidence of
unreachability to reclaim it.

**Modeled stock loading and initializers.** The [load fixture](../../../tools/penf_code_space_load_probe.py)
runs the callback at `0x600421e1` separately for each nonempty section
against a poisoned destination. The unmodified bytes, destination alias,
completion mask and stack match. Logical reads, locking, diagnostics and
completion services are modeled, as is the section 6 initialization call.
No modified load or execution from any candidate was attempted.
[Copy completion precedes readiness](../../../docs/boot/pen-f/FUNCTION_MAP.md#section-loading-and-cross-core-transport).

| Section | Bounded evidence | What it leaves open |
| --- | --- | --- |
| 1, 2 | For selectors 1 and 2, dispatcher `6006da8c..6006db18` returns without a constructor call. | Other initialization, adjacent data bounds and all later users. |
| 3 | Eleven slots from `6069b240` end at the FF suffix. In two [separate runs](../../../tools/penf_diagnostic_lifetime_probe.py) with object fill 0 or A5, all eleven bodies return with the interior unmapped. | Other RAM states, opaque references and later use. Strongest initializer evidence here. |
| 4 | 39 slots from `60a4fdd0` end at the suffix. | Bodies and later GUI users remain unchecked. |
| 5 | 63 slots from `60fdc1a0` end at the suffix. | Bodies and panel/resource lifetimes remain unchecked. |
| 6 | 14 slots from `610f1e1c` end at the suffix. | Bodies, separate dispatch timing and later ownership. |
| 7, 8 | Section 7 contributes nothing. Section 8 copies later in USTART4. | No constructor exclusion for 8 or proof of residency at early callbacks. |

For selectors 1–6 the table walk maps only the dispatcher and 256 preceding
data bytes per suffix in addition to the synthetic fixture. It validates
each pointer at `0x6006db0b`, models a register-preserving return at
`0x6006db0d` and requires consecutive entries up to the suffix when
present. The section 3 body tests are independent. None of these results
excludes other cores, DMA, cache incoherence, reload or later writes.

### Additional candidates excluded

The whole main census finds 19 FF runs and 221 zero runs of at least
256 bytes. Clipping to the eight sections leaves **only the seven FF
tails above** and 162 zero runs totaling 123,072 bytes. The latter
occur in sections 1, 2, 3, 5 and 6 with counts 1, 8, 19, 127 and 7.
Zeros can be active table entries. These are all the loaded zero runs
at least 2 KiB long, with the same inward margins applied for scanning.

| CPU interior | Bytes | Main / all / relative | Decision |
| --- | ---: | ---: | --- |
| `60dec540..60ded080` | 2,880 | 368 / 546 / 5 | Exclude, unresolved data and transfers |
| `60e868f0..60e87340` | 2,640 | 586 / 714 / 1 | Exclude, unresolved data and transfers |
| `610b20d0..610b3cf0` | 7,200 | 197 / 249 / 6 | Exclude, unresolved data and transfers |
| `610b70f0..610b7de0` | 3,312 | 153 / 189 / 0 | Exclude, unresolved data |

The evidence also counts 16–255 byte runs and gaps outside the eight
loads. No alignment gap is credited. The other 4,282,710 long-run FF
bytes lack this load evidence. The largest flat run starts at `6115e9e8`
inside the relocation source ending at `6115f200`. It also spans
[initialized globals](../../../docs/format/pen-f/ADDRESS_SPACES.md) and
the object pool in the runtime mapping. Exclude all other startup data,
kernel arenas, boot and update code, settings, calibration, DMA or
unknown destinations. No section extension or loader change is assumed.

**OSD 0101.** There are no FF runs of 256 bytes. Of 769 long zero runs,
768 intersect the 70 indexed banks. The 3,300,896-byte zero suffix begins
64 bytes inside the last bank. Only 3,300,832 bytes follow the last bank
end at decoded offset `0x12da1e0`. The [resource loader](../../../docs/tooling/pen-f/RESOURCES.md)
reads indexed extents. No callable main-to-OSD execution mapping, owned
resource allocation or continuous residency was established. Credit zero
bytes for either code or new assets. Keep OSD unchanged.

## Budget for the 17 mm version

**Estimates.** [The calculator](budget.py) prices one possible design.
Small and large cases are scenarios, not bounds. Only the isolated code,
record sizes, stock inventory and draft text lengths are measured.
The functions below have no accepted stock binding. Recount when their
implementations or observation points change.

### Stock transitions and local guards

Allow **40–64 bytes per observation** in its caller's section. Count
5–10 for replay of whole displaced instructions, 7 for a far adapter
call, 5 for rejoining stock, 11–15 for a local availability test and
12–27 for saving and restoring context, arguments and exits. A far
entry jump would also consume a whole 5–10 byte window at the original
site, counted separately. No such window has been approved. These are
CPU landmarks for the estimate, including entries and return boundaries.
They are not a list of instructions to overwrite. The probe fingerprints
eight bytes at each landmark solely to identify the study input.

| Section and observation roles in order | Stock landmarks | Count | Interior bytes |
| --- | --- | ---: | ---: |
| 1 · [Presence and MF](../../penf_snap_focus/clutch_source/README.md), [ring](../../penf_snap_focus/SF-005.md) | `6015c968`, `6015d3a0`, `6015dd0b` | 3 | 120–192 |
| 1 · [Submission and retry](../../penf_snap_focus/SF-006.md), activation | `60172788`, `60172b7b`, `6018121b` | 3 | 120–192 |
| 1 · [Actual copy, enqueue, upper callback, expiry, competing slot update](../../penf_snap_focus/SF-007.md) | `6017de8a`, `60180f4c`, `60172799`, `60181530`, `601651c7` | 5 | 200–320 |
| 2 · [Dial recall, Myset, temporary mode](../coexistence_stock/README.md) | `602ba07b`, `602ba0fb`, `602ba1bd` | 3 | 120–192 |
| 4 · [Translation and release](../BOUNDARIES.md), sleep, wake, external AFL, take | `6075dd64`, `606b9403`, `606f6338`, `606f63f4`, `60737115`, `608154a0` | 6 | 240–384 |
| 5 · [Application event, press/release, alternate press/release](../afl_assignments/README.md), MF change | `60bb6521`, `60ba4ea3`, `60ba51d7`, `60ba5298`, `60ba5364`, `60b9fc11` | 6 | 240–384 |
| 5 · [Viewer, panel, paint](../../penf_snap_focus/RENDERING.md), [language reload](../afl_assignments/NOTICE.md) | `60cb7e3b`, `60cb83cd`, `60bb95bd`, `60c98e6c` | 4 | 160–256 |
| Total | Plus 150–300 displaced site bytes outside the interiors | 30 | 1,200–1,920 |

The design assumes a common application event path covers setup, Fn,
movie, playback and shutter edges. It prices an actual copy witness
separately from callback status. The [stop study](../../penf_snap_focus/SF-008.md)
does not establish an independent stop signal. The budget assumes the
lens adapter can obtain one and the scheduler can deliver deadlines.
If either needs another trampoline, add its cost at the real caller.
Even a seventh small section 4 stub needs 280 bytes against 272. Stock
execution must remain possible when another section is absent. A local
guard cannot call an unavailable section to discover whether it is ready.

### Additional code

A check is a field comparison and conditional transfer, 11 or 15 bytes
using [the original emitter](../mn103.py). A store includes preparation,
5 or 9 bytes. A far CALL is 7 bytes. Counts are proposed static code
sites for shared, loop-based routines. Extra bytes cover arithmetic,
indexing, loops, literal addresses, prologues and exits. The two middle
columns give checks / stores / calls / extra bytes. Keep the 1,370-byte
measured function and local stubs separate.

| Adapter and responsibility | Small | Large | Code bytes |
| --- | --- | --- | ---: |
| Shared guards, initialization, serialization, generation and clock checks | 12 / 7 / 4 / 48 | 20 / 12 / 8 / 90 | 243–554 |
| Exact lens/session identity and validated profile lookup | 6 / 4 / 1 / 34 | 10 / 7 / 2 / 74 | 127–301 |
| Lens commands, retry, stop, live copy, feedback, timeout and cancellation | 23 / 16 / 9 / 120 | 38 / 26 / 16 / 200 | 516–1,116 |
| Opt-in, preset selection, mode restoration, manual takeover and input order | 14 / 10 / 4 / 70 | 24 / 16 / 10 / 112 | 302–686 |
| Lock classification, holds, toggle, release owner, reconciliation and shutter | 22 / 16 / 6 / 100 | 38 / 28 / 12 / 180 | 464–1,086 |
| SNAP label, status, distance, panel change, redraw and hide | 12 / 9 / 7 / 80 | 22 / 16 / 12 / 150 | 306–708 |
| Blocked action, priority, generation, expiry and fallback icon | 8 / 6 / 3 / 50 | 14 / 10 / 5 / 92 | 189–427 |
| Three-language selection including English fallback | 5 / 2 / 1 / 20 | 9 / 4 / 2 / 44 | 92–229 |
| English-only additional selection | None | None | 0 |
| Full direct index, comparison only | 4 / 2 / 1 / 24 | 8 / 4 / 2 / 52 | 85–222 |

For example, the small selector budgets two ID comparisons plus validity,
resource coherence and bounds checks, a getter call, two stores and
20 bytes of indexing and exits. The direct full index assumes contiguous
IDs. All options keep the display lifetime checks and language reload
observer. Stock functions, safe worker, usable timers, locking and
drawing services must already exist for these scenarios. A new task,
menu framework, independent transport or font backend would need new
measurements.

### Owner language policy of 2026-12-22

Use [setting 1509](../afl_assignments/NOTICE.md#stock-inventory), with ID 0
selecting Japanese and 4 Spanish. ID 1 and the other 31 menu IDs use
English. English alone and full localization are cost comparisons only.
Check a coherent active font and resource generation before painting.
A failed or partial load must suppress stale output. No change to menu
languages, lookup order or stock strings is proposed.

[The literal fixtures](catalogue.py) measure a shared SNAP title and
localized Focusing, Ready, Unavailable, AFL blocked and Button blocked.
They import the two [notice strings per language](../afl_assignments/languages.py)
from the preview catalogue. Together the six notices occupy 138 bytes
plus 12 bytes for offsets within the 328-byte pool. The other localized
states are sizing drafts. Store terminated UTF-16LE with five u16
offsets per language. The title occupies 10 bytes once. Excluding it,
the five strings take 108 English, 120 Spanish and 60 Japanese bytes.
The table also reserves the [existing error states](../../penf_snap_focus/snap_focus_ui.py)
Focus error, Timed out and Out of tolerance with their offsets. Off hides
the label. The later Experimental indicator has its own row of offsets.
For 34 languages, extrapolate the mean draft pool per group, rounded up
to a whole code unit. No translations for those 31 additional languages
are implied.

| Option | Six items including offsets, RO | Selector code | Six items plus selector | Extra error strings and offsets, RO | Later SD label, RO |
| --- | ---: | ---: | ---: | ---: | ---: |
| EN + ES + JA | 328 | 92–229 | 420–557 | 236 | 66 |
| EN only | 128 | 0 | 128 | 84 | 28 |
| All 34, comparison | 3,614 | 85–222 | 3,699–3,836 | 2,676 | 748 |

**Glyph cost.** Rebuilding the [resource inventory](../afl_assignments/languages.py)
and checking the selected text and English in every active bank found
zero missing candidate code points. Bank 51 covers all 36 distinct
characters in the nine Japanese strings. The [saved report](evidence.json)
pins the code points tested, the menu IDs for each notice language
and the byte counts. Budget **zero new glyph bytes**. An indexed
width, height and pointer do not prove the live style, glyph appearance,
spacing or legibility. Use the draft INF form pending review because
U+221E was absent in the surveyed indexes.

For comparison, the six items need 19 distinct
non-ASCII Japanese glyphs. Including the three errors gives 31 and
adding Experimental gives 33. At one bit per pixel plus a four-byte
code point and offset record per cell, a separate 16×16 set costs
684 / 1,116 / 1,188 bytes respectively. At 32×32 it costs
2,508 / 4,092 / 4,356. These exclude drawing code, alignment between
fragments and artwork qualification. Even 1,116 exceeds the largest
remaining first-version gap of 516. These hypothetical font costs
receive no allocation. If stock Japanese rendering fails on the LCD
or EVF, use English for ID 0 and keep Spanish for ID 4. Recheck that
two-language layout separately. Do not add font data.

### Other read-only data, writable state and stack

| Item | Bytes | Basis |
| --- | ---: | --- |
| 17 mm immutable profile | 60 RO | [12-byte header, 16-byte identity, seven u16 pulse/tolerance pairs and 4-byte CRC](../../penf_snap_focus/calibration_loading/README.md). No calibration values supplied. |
| Distance fragments | 48 RO | Eight terminated wide fragments including INF and the metre unit |
| Lock inputs | 72 RO | 18 logical sources × 4 bytes for compact key descriptors |
| Notice fallback icons | 64 RO | Two proposed 16×16 one-bit shapes, subject to comprehension tests |
| Controller and one event | 164 RAM | 92 + 72 measured. Event is read-only to the controller but assembled in private RAM. |
| Adapter state | 472 RAM | 18 × 4 words for key ownership and sequence, 8 mode/generation words, 12 transaction words, 10 display/notice words, 32 wide characters |
| Hybrid increment | 572 RAM | One aligned 512-byte sector, 44-byte selected row and four generation words |

The illustrative writable totals are **636 bytes** and **1,208 bytes**,
assuming serialized processing. No RAM is qualified. Add 72 bytes per
additional queued event, private snapshots, live transport buffers,
alignment, allocator overhead and any extra outstanding requests.
The stock [A3 fixture](../../penf_snap_focus/SF-006.md) already observes an
8 KiB allocation request. The [SD fixture](../../penf_snap_focus/calibration_loading/README.md)
observes 128- and 72-byte allocations. Reuse and peak concurrency are
unknown. Keep a copied [684-byte drawing context](../../../docs/tooling/pen-f/RESOURCES.md)
on separately qualified stack or scratch. Add actual saved registers,
nested callees, interrupts and high-water margin per task. The synthetic
stack mappings establish no such capacity. Keep all mutable data and
stack out of these interiors and out of settings and calibration storage.

## Options and recommendation

| Design choice | Demand versus available bytes | Risk |
| --- | --- | --- |
| Compact, keep the inline function intact | 1,370 / 1,888 in 8. The 1,266 + 60 alternative could exchange the section 3 and 8 groups below, with the table in 8. | Prefer inline. Only 44 bytes more in total, original stack contract, no pointer to an external preset table. Both designs require lifetime checks. |
| Split the original before START | Direct transfers need 971 + 1,031. Sharing some jumps gives 928 + 1,031. Each part fits 3 or 8 individually before other work. | Two resident sections on the same invocation, more transfer sites and ABI review. Only the graph and sizes were measured. No split binary was executed. |
| Separate read-only data | The three-language first case has 808 RO bytes. Putting them with 1,370 code needs 2,178 against 1,888. Distributing by consumer fits the smaller scenario. | Each data reference needs alignment, reach, stable contents and residency through last use. The 34-language RO estimate alone needs 6,534. |
| Defer the SD reader | Three-language first case saves 1,068 aligned bytes against the proposed hybrid. | Avoids card, worker and trust dependencies. Future promotion requires a new separately reviewed release. |

**Split arithmetic.** The original graph has no fall-through at offset
887. Its first part has 42 forward jumps to 15 destinations in the
remaining 1,031 bytes. The studied interiors are beyond signed 16-bit
jump reach. Widening each JMP16 from 3 to 5 bytes costs 84 bytes total.
Alternatively keep short jumps to local stubs where that wins. Summing
the smaller of 2 × incoming edges and 5 bytes per destination adds 41.
With the smaller three-language adapters this gives 6,249 or 6,206 raw
bytes against 7,232 before repacking. A different cut must also count
a 5-byte jump for each new fall-through. Keep the original CALL frame,
pointers, live scratch and flags across jumps and return once. Extracting
a callable routine instead would need a 7-byte far CALL per site plus a
3-byte RET per routine and any register saves, frame and MDR handling.
Recheck every relocated branch, including inverse skip lengths.

### Totals across the three language options

The first two columns of costs are unaligned and include all local
trampolines. Raw code includes the measured 1,370 bytes. Site windows,
RAM and stack are separate. The layouts round **each** item up to four
bytes inside its own section. Positive margins count all seven candidate
interiors. Neither the small nor the large estimate is a guarantee.

| Language option | First code small–large | First RO | First small aligned / margin | Hybrid small aligned / margin | Large first / hybrid, raw |
| --- | ---: | ---: | ---: | ---: | ---: |
| EN + ES + JA | 4,809–8,397 | 808 | 5,632 / +1,600 | 6,700 / +532 | 9,205 / 11,669 |
| EN only | 4,717–8,168 | 456 | 5,188 / +2,044 | 6,216 / +1,016 | 8,624 / 11,050 |
| All 34, comparison | 4,802–8,390 | 6,534 | 11,352 / −4,120 | 13,100 / −5,868 | 14,924 / 18,070 |

### First version and later SD step

The following groups are an arithmetic fit test. They allocate no
addresses. Keep preferences volatile, default off and unassigned,
retain the original stock COLOR and focus paths, and require a validated
first-generation M.Zuiko Digital 17 mm f/1.8 identity. Start with the
three-language design and verify physical glyph reuse on both displays.
Carry the inline copy forward only after revalidating it against the
controller revision chosen for integration.

| Section | Candidate | First group with three languages | Used / left | Later addition | Hybrid used / left |
| ---: | ---: | --- | ---: | --- | ---: |
| 1 | 1,392 | Local observers, lens adapter and calibration | 1,016 / 376 | Reader | 1,300 / 92 |
| 2 | 848 | Local observers, input, guards, identity | 796 / 52 | None | 796 / 52 |
| 3 | 1,296 | Locks, notice, selector, keys, icons, five localized messages and offsets | 1,204 / 92 | None | 1,204 / 92 |
| 4 | 272 | Local observers | 240 / 32 | None | 240 / 32 |
| 5 | 1,248 | Local observers, display, title, errors and distances | 1,004 / 244 | Path, key allowance and Experimental | 1,120 / 128 |
| 6 | 288 | Unused in first version | 0 / 288 | Worker and policy | 208 / 80 |
| 8 | 1,888 | One inline controller | 1,372 / 516 | Parser | 1,832 / 56 |

Excluding the unused section 6 leaves **1,312** bytes in the first
version's six groups. Without section 8 the full remaining 5,344 bytes
already fall short of the three-language raw 5,617. A missing section,
late load, failed ownership test or unguarded entry blocks this design.
At 64 bytes per local site, section 4 alone overflows by 112 even with
English only. Shrinking text elsewhere cannot fix that failure.

The [SD study](../../penf_snap_focus/calibration_loading/README.md#space-estimate)
estimates 272–744 bytes for the reader and 452–1,082 for the parser.
That is 724–1,826 bytes. The fragmented plan charges 7-byte calls even
in the smaller case, adding 2 bytes for each of ten previously near
calls. With the same cost method the additions are as follows.

| Added function | Small counts | Large counts | Code bytes |
| --- | --- | --- | ---: |
| Reader, gating, completion and invalidation | 12 / 10 / 6 / 60 | 24 / 20 / 12 / 120 | 284–744 |
| Parser, CRC, identity, conflicts and intervals | 22 / 12 / 4 / 130 | 36 / 24 / 8 / 270 | 460–1,082 |
| Worker handoff, generation, precedence and trust-service calls | 8 / 6 / 4 / 60 | 16 / 12 / 8 / 120 | 206–524 |
| Total code increment | | | 950–2,350 |

Add 16 bytes for a fixed short path, a provisional 32-byte public key
allowance and the Experimental label, totaling 114 RO bytes for three
languages. This assumes existing scheduling and media notifications.
There is **no qualified verifier**. Its code, workspace, key provisioning,
freshness policy and any extra card-change observers are unpriced.
The 532-byte margin is fragmented with at most 128 bytes together.
English alone raises it to 1,016 with at most 384 together. Defer SD
until the complete authenticated path fits and has independent evidence.
Built-in identities must win without reading a card. For experimental
identities require a bounded, authenticated read, actual copy proof,
rejection of conflicts and retirement on card or lens change. A directory
size can exceed a buffer. Never use it as proof of the transferred count.

## Open checks

1. **Before placement.** Apply [the placement policy](../../../docs/safety/CODE_SPACE.md)
   to every caller and data group. Classify references and neighboring
   tables, trace remaining constructors and exclude boot, update,
   calibration, alias and DMA users. Prove load, permissions, cache
   behavior, initialization, execution and reload under a reviewed model.
   Check preimages, instruction boundaries, incoming branches, rejoin,
   interrupt safety, register and flag preservation, task stack high-water
   marks, RAM ownership, serialization and unconditional stock bypass.
2. **Before motion.** Establish legitimate application bindings, safe
   travel and cancellation, clock and deadline units, physical clutch,
   lens loss, remount and exclusive focus through exposure. Require A3
   success, independent later stop and fresh D1/AD activation, four
   verified live bytes, successful delivery and an in-tolerance pulse.
   Start with the [stock reference plan](../../penf_snap_focus/physical/TEST-PLAN.md).
   No preset is optically accepted. Test both directions, infinity,
   repeats, power cycles and error paths only with separate authorization.
3. **On the camera after separate approval.** Check Fn press/release,
   hold and toggle, AEL/AFL, shutter, banks, mode changes, sleep, wake,
   normal AF/MF and stock COLOR. Validate all draft translations, English
   fallback, exact glyphs, focus/error semantics and icons on LCD and EVF,
   panels 10 and 13, assist, clipping, idle expiry and language switches.
   Never preserve Ready across lost focus or display ownership.
4. **Before release.** Establish the matching stock restore and review
   [recovery limits](../../../docs/boot/pen-f/RECOVERY.md). Require a
   [firsthand camera report](../../../CONTRIBUTING.md#hardware-testing-for-firmware-patches).
   For the hybrid also qualify DMA bounds, EOF, card swap, removal,
   stale replies, failure handling and the approved trust policy.

## Reproduction

Run from the root of this revision. Python 3.12 with
assertions enabled suffices for the first two commands. The complete CI
and focus suites also use Pillow and Node. The study's full comparison
requires the four [decoded stock inputs](../../../REPRODUCING.md) and
the [pinned GNU engine](../../penf_snap_focus/penf-build-verified.json).
The container hash is manifest provenance. The study reads the decoded
components directly. It does not need a camera, network or container.

```sh
python3 -B -S research/penf_snap_integration/code_space/test_evidence.py -v
python3 -B tools/ci_offline.py code_space
python3 -B -S research/penf_snap_integration/code_space/probe.py --compare
python3 -B tools/ci_offline.py
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B research/penf_snap_integration/verify.py
sh research/penf_snap_focus/run_focus_checks.sh --compare
```

Omit `--compare` to print the study JSON. CI runs the input-free
test and checks the integration hash before comparing controller
measurements. Both the test and the full probe fail on a stale pin.
After an integration change, rerun the comparison on both compact
copies and review the dependent evidence before updating the hashes.

| Input | SHA-256 |
| --- | --- |
| Integration report | `418232f41ce8303ea597f3171bf0e8636f6d2e94ca29836d4ced5093fa032eb2` |
| Stock container provenance | `77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c` |
| Main 0100 | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| OSD 0101 | `e06330df45867f192e708254c996f93f622793583dd52a938ac7414e8cbc076e` |
| GNU MN10300 engine | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |
| Original function | `83d5777eb72ae1a6bd5dce322ddc0c1332c78cea9d14f50ffb43e74f99b76448` |
| Inline experiment | `bd90efb682af802039ff791aa28371bc45b4d1c23c13f0739bf9a4e2def29c26` |
| Table experiment, code only | `dccdc4fcc795f4c007182a9797f6fa7fcfc4f9c2c423cf5f3d4ae3cb4e55e903` |

## Proposed index lines

Paths below are relative to each destination. Replace the old 33-translation
task in the roadmap and the earlier code-space study item.

`research/penf_snap_focus/SNAP-FOCUS-STATUS.md`

```md
- [Stock code space](../penf_snap_integration/code_space/README.md) leaves 1,600 estimated bytes with three languages and built-in 17 mm calibration. No placement is qualified.
```

`research/penf_snap_focus/OFFLINE-PLAN.md`

```md
| SF-010 and SF-011 | [Code space](../penf_snap_integration/code_space/README.md) compares compact controllers and three language budgets. Prove actual adapter sizes and residency. |
```

`research/penf_snap_focus/README.md`

```md
- [Stock 3101 code space, controller sizing and language options](../penf_snap_integration/code_space/README.md)
```

`RESEARCH.md`

```md
- [Stock code space](research/penf_snap_integration/code_space/README.md) measures a 1,370-byte isolated copy and seven unqualified section interiors.
```

`ROADMAP.md`

```md
- [ ] Check [Snap notices](research/penf_snap_integration/afl_assignments/NOTICE.md) in English, Spanish and Japanese and verify English fallback on both displays.
- [x] Study [stock code space](research/penf_snap_integration/code_space/README.md) for Snap without HSL.
- [ ] Qualify stock section ownership, actual adapter sizes, guards, stack and volatile RAM before placement.
```

`research/penf_snap_integration/PLAN.md`

```md
- [Code space](code_space/README.md) favors a single inline controller and built-in 17 mm table. Recheck sizing after controller changes and defer SD staging.
```
