# Snap code space on stock PEN-F 3101

**The [two-record BIN with SD option A](#one-to-four-built-in-lenses)
fits the partial budget.** [Round 60](../ROUND-60.md) measured 5,216
aligned bytes; [round 64](../ROUND-64.md) makes the notice paint
read-only and gives the reader its own staging buffer, raising it to
5,272 aligned bytes. Another 1,568 bytes remain estimates. Section 1 has
600 bytes left before those estimates and 48 afterwards. Section 5
has only 16 after estimates. The release margin is unknown.
[Round 63](../ROUND-63.md) binds only the stock file client. The other
22 external names stay unbound and unpriced, and round 64's read-only
paint measures 16 bytes over its round 60 allowance, so the overall
margin narrows to +392.

**Zero bytes are qualified for use.** The isolated controller handles
supplied observations. Acquiring coherent settings and proving that
all competing work has drained on stock remain unpriced dependencies.
No placement, loader or camera trial is authorised.

This study covers [variant A](../variants/README.md) only, Olympus PEN-F
E122 stock 3.1 build 3101 without the HSL extension. The original study
used revision `96d102dc3ad1f031f4fafb31e005f5f7c33f5db5`. The current
replay pins the [round 58 integration report](../ROUND-58.md).
The [evidence](evidence.json)
separates static measurements, bounded execution on GNU MN10300 and
planning estimates. No Snap bytes were placed in a firmware image.
No BIN, device access, physical test or change to stock or HSL was involved. All intervals are half-open.

## What was measured

[The current ABI](../CONTROLLER.md) has an 80-byte input event and a
108-byte mutable state. The original function rebuilt in memory matches
`offline.controller` in [the integration record](../integration-r62.json).
Each experiment uses the same event and state layout. The [builder](compact.py)
replays the original dispatch, request and feedback on a fresh emitter.
The unchanged encoding and exit path must first reproduce the original
bytes. Only the two final copies below were tested against the model here.

| Isolated function | Code | Additional read-only bytes | Code margin in section 3 | Code margin in section 8 |
| --- | ---: | ---: | ---: | ---: |
| Original | 2,526 | 0 | −1,230 | −638 |
| Short forms and shared jump targets, intermediate measurement | 1,877 | 0 | −581 | 11 |
| Inline preset tests and shared withdrawal path | 1,825 | 0 | −529 | 63 |
| Table lookup and shared withdrawal path | 1,712 | 88 | −416 | 176 |

The 300 and 500 mm fields are 60 and 100. Both fit a signed byte.
This saves eight bytes in the original emitter and two in the short
forms. The inline copy now includes one eligibility test per distance.
The state now holds the source flag, current shooting levels and
whether explicit monitoring has begun.

The short forms use register clears, small signed immediates, zero-offset
loads and stores, immediate comparisons and reuse of a comparison operand
on straight-line paths. A reverse pass shortens conditional transfers
within signed byte reach. Of 109 shortened branches in the inline variant,
67 reach an existing jump to the same destination. Off and Unavailable
set status and share one attempt clear before returning. This changes
intermediate write order. Serialize the entire operation and publication
before considering it for concurrent users.

The other copy replaces the exact seven comparisons with seven triples
(millimetres, field, eligibility bit) of 32-bit words and a zero key. It uses the
[SF-006 units and infinity rule](../../penf_snap_focus/SF-006.md#lens-focus-diagnostic-arguments).
The table is separate from the lens profile. It saves 25 net bytes but
needs an intact terminator, another read-only region and a saved a2.
Even the table code alone exceeds section 3. The inline version exceeds
section 1 by 433 bytes before any local observers.

**Modeled execution.** Both final copies match the Python model across
685 controller scenarios and 9,262 events, 2,692 routing cases and 148
display frames. The harness compares the state fields at every native
event and compares the resulting summaries with the pinned Python record.
There were 35,461 event calls per copy. Identical packed state and event
bytes reuse a result only within that copy, with 5,441 distinct inputs
run in fresh GNU processes. The longest observed calls used 152 and 172
instructions respectively, including the caller, under a limit of 500.
No camera or stock code runs in this part. The display comparisons
include the English notices, SD marks and exposure controls.
The [72 additional routing cases](../afl_assignments/NOTICE.md#ui-clock-in-the-model)
compare the text returned by both host adapters before and after a
simulated UI clock wrap.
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
The load fixture never inserts or executes Snap code. The separate
[layout test](#detached-links-on-gnu-mn10300) maps synthetic sections only.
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
columns give checks / stores / calls / extra bytes. Keep the 1,825-byte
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
| English text selection | None | None | 0 |

Keep the display lifetime checks and language reload observer. Stock
functions, a safe worker, usable timers, locking and drawing services
must already exist for these scenarios. The original adapter counts
are held fixed to isolate changes to measured code and literals.
Setting observation, drain verification and complete coverage of
competing focus and exposure routes need independent measurements.

### Owner language policy of 2026-12-22

Every stock menu uses English Snap text. [The catalogue](catalogue.py)
counts each terminated UTF-16LE string and a two-byte offset per
message. The heading costs 10 bytes. Focusing, Ready, Unavailable,
AFL blocked, Button blocked, Lens not supported, Turn off touch shutter
and Turn off focus bracketing total 244 bytes plus 16 for offsets.
The three additional errors and their offsets cost 84 bytes.
The SD option adds **SNAP TEST** and **TEST** for 34 bytes including
offsets. AF/MF and the strip share the second string.

The [font survey](../afl_assignments/NOTICE.md#stock-inventory) checks
the active index for all 34 menu IDs. Every English notice is covered.
The previous separator U+00B7 was absent in all 34 indexes.
Using a space in **SNAP TEST** leaves no missing SD characters in any
of them. Both separators occupy one UTF-16 code unit. The 34-byte SD
estimate still covers the strings and offsets only.
A working glyph, space on the panel, a live font generation and
one-second legibility still require physical checks. No extra font
bytes are budgeted.

The [round 50 audit](../ROUND-50.md#distance-labels) found **no U+221E
in any of the 34 indexes**, including English mode 1. The model
and both interactive views use **INF**. The [display formatter](../../penf_snap_focus/snap_focus_ui.py)
supplies the exact labels for the audit, estimates and detached links.
The [evidence](evidence.json) records the missing modes, the required
code points and the ordered distance fragments. Every required point
occurs in every candidate index. This checks index entries only.

| Camera text | Terminated UTF-16LE bytes |
| --- | ---: |
| Status distances `0.3 m`, `0.5 m`, `1.0 m`, `2.0 m`, `3.0 m`, `5.0 m` | 72 |
| Strip values `0.3`, `0.5`, `1`, `2`, `3`, `5` and unit `m` | 36 |
| Shared `INF` | 8 |
| Total | 116 |

The estimate stores each distinct distance once in preset order,
followed by the remaining strip fragments. The display adapter joins
the heading and distance with U+0020. Assume sequential access to the
terminated strings and a space supplied by the adapter. No separate
distance offset table or run-time numeric formatter is priced.

### Other read-only data, writable state and stack

| Item | Bytes | Basis |
| --- | ---: | --- |
| 17 mm immutable profile | 60 RO | [12-byte header, 16-byte identity, seven u16 pulse/tolerance pairs and 4-byte CRC](../../penf_snap_focus/calibration_loading/README.md). No calibration values supplied. |
| Distance fragments | 116 RO | Fourteen distinct status and strip strings, including the shared INF and the strip unit |
| Lock inputs | 72 RO | 18 logical sources × 4 bytes for compact key descriptors |
| Notice fallback icons | 64 RO | Two proposed 16×16 one-bit shapes, subject to comprehension tests |
| Controller and one event | 188 RAM | 108 + 80 measured. Event is read-only to the controller but assembled in private RAM. |
| Adapter state | 568 RAM | 24 × 4 words per live key, 8 words for mode, clock and fault state, 12 transaction words, 10 display/notice words, 32 wide characters |
| Hybrid increment | 572 RAM | One aligned 512-byte sector, 44-byte selected row and four generation words |

The [shared table](../CONTROLLER.md#shared-input-clock) covers 18 lock
sources, two shutter stages, OK, Menu and two dial controls. Allow 16
bytes per record for the down ID, compact assignment and owner, service
and origin flags. The table therefore costs 384 bytes, 96 more than the
previous 18-key estimate. The [optional REC generation](../CONTROLLER.md#movie-button-assignments)
and a live Movie shortcut are mutually exclusive. The packed estimate
assumes they can share the Movie record's down ID with a flag for REC.
There is no per-generation history. This layout remains a planning
assumption.

The illustrative writable totals are **756 bytes** and **1,328 bytes**,
assuming serialized processing. No RAM is qualified. Add 80 bytes per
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

Keep the measured inline controller intact for the planning exercise.
The 1,712-byte alternative also needs the 88-byte lookup and an extra
saved register. Cutting the original at START gives 1,262 and 1,264 bytes,
with 52 crossing edges to 17 destinations. Separate long jumps add
104 bytes, or 47 under the shared-stub estimate. Each branch, lifetime
and alignment assumption would still need proof.

### Totals for English notices

These are the original planning scenarios. See the [updated SD option A measurements](#one-to-four-built-in-lenses) for the current estimate.

These single-record estimates use 7,232 candidate bytes. Round each
component up to a multiple of four for the small grouped estimates.
The larger estimates below are raw, before alignment. The site windows
are separate.

| Design | Small raw | Aligned use | Aligned margin | Large raw | Large margin |
| --- | ---: | ---: | ---: | ---: | ---: |
| BIN | 5,838 | 5,852 | +1,380 | 9,289 | −2,057 |
| BIN and SD | 6,838 | 6,856 | +376 | 11,689 | −4,457 |

**What the shortfall means for v1.** The [round forty-four figure](../PLAN.md#round-forty-four-digest-changes)
of **4,367 bytes** was the difference between the large BIN plus SD
scenario (11,599 raw bytes) and all seven candidate interiors (7,232).
It assumes the higher costs for the 30 observation sites, adapters,
SD reader, parser and worker. Relative to round 44, the current inline
controller adds 18 raw bytes and the status distances add 72.
That scenario now exceeds supply by 4,457 bytes before alignment.
It would rule out that implementation at those sizes, even with perfect
packing. The first 17 mm BIN-only design excludes the SD components.
Its own large estimate also fails, by 2,057 bytes. The two small
layouts still fit arithmetically, so neither large estimate blocks
the v1 design study. Real adapter sizes, section ownership and the
other [open checks](#open-checks) still block placement.

### First version and later SD step

On **2026-12-23** the owner chose **option A for SD**. The SD profile
parser reservation moves from section 8 to 3. The eight English messages
and their offsets move together from 3 to 5. All other items retain
their sections. BIN keeps the message pool in 3 and the inline controller
in 8. Section 7 has no load or interior.

The last three columns give aligned **used / left** bytes. The old SD
column is the failed arithmetic plan at `482678e`. The two reference
columns use [GNU simulator captures](linked.json) of the single-record fixtures.
Unused interiors contribute no occupied bytes.

| Section | Candidate | BIN group | SD changes to BIN | BIN | Previous SD | SD option A |
| --- | ---: | --- | --- | ---: | ---: | ---: |
| 1 | 1,392 | Local observers, calibration, lens | Add reader | 1,016 / 376 | 1,300 / 92 | 1,300 / 92 |
| 2 | 848 | Local observers, input, guards, identity | None | 796 / 52 | 796 / 52 | 796 / 52 |
| 3 | 1,296 | Locks, notice, descriptors, icons, messages and offsets | Replace 260 bytes of messages and offsets with 460 for parser | 1,052 / 244 | 1,052 / 244 | 1,252 / 44 |
| 4 | 272 | Local observers | None | 240 / 32 | 240 / 32 | 240 / 32 |
| 5 | 1,248 | Local observers, display, heading, errors and distances | Add path, TEST labels, messages and offsets | 920 / 328 | 932 / 316 | 1,232 / 16 |
| 6 | 288 | Empty | Add worker and policy | 0 / 288 | 208 / 80 | 208 / 80 |
| 7 | 0 | Empty load | None | 0 / 0 | 0 / 0 | 0 / 0 |
| 8 | 1,888 | One inline controller | None | 1,828 / 60 | 2,268 / −380 | 1,828 / 60 |
| Total | 7,232 | | | 5,852 / 1,380 | 6,796 / 436 | 6,856 / 376 |

The [round thirty-six](../PLAN.md#round-thirty-six-digest-changes)
figure of 456 bytes used a 1,786-byte controller, aligned to 1,788.
The current controller takes 1,825 bytes, aligned to 1,828. Under the owner's
CRC-only v1 decision, removing the 32-byte key reservation raised the
SD section 5 margin from 56 to 88 bytes. Counting the complete distance
labels reduces it to 16. The 64-byte trailer was on the
card and never occupied code space. The maximum file shrinks from
256 to 192 bytes within the same 512-byte scratch sector. BIN still
has its smallest margin in section 4 at 32 bytes. The [negative control](test_evidence.py) restores the former
SD groups in memory and rejects the resulting 400-byte overflow in section 8.

### One to four built-in lenses

[Round 60](../ROUND-60.md) updates the two-lens decision with
[GNU measurements](native_adapters.json) for all 17 formerly estimated
items. [The budget](budget.py) charges the actual aligned size of each
complete unit. For a partially measured unit it keeps any unused part of
the original small allowance. A larger measured routine always pays
its full size. The [layout rows](lens_layouts.json) name this comparison
`native_sd_a`. The table gives signed margins in bytes.

| BIN lenses | Table | Measured use | Still estimated | Measured section 1 margin | Measured total margin | Section 1 with estimates | Total with estimates |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 60 | 5,228 | 1,568 | +644 | +2,004 | +92 | +436 |
| 2 | 104 | 5,272 | 1,568 | +600 | +1,960 | +48 | +392 |
| 3 | 148 | 5,316 | 1,568 | +556 | +1,916 | +4 | +348 |
| 4 | 192 | 5,360 | 1,568 | +512 | +1,872 | −40 | +304 |

[Round 64](../ROUND-64.md) adds the read-only notice paint in section 3
and the reader staging buffer in section 1. Both raise the measured use
and lower the remaining estimate; the notice paint crosses its section 3
allowance, so the total with estimates falls 16 bytes from round 60.

The [assembler sources](profiles.s) implement CRC-32, ordered identity
checks, strict and tolerant row handling and whole-profile selection.
[The UI](presentation.s) uses the measured English catalogue. [Adapter
code](adapters.s) also contains 52 call sites for 23 external names.
[Round 63](#stock-entry-points-for-the-external-names) binds one site
to the stock file client. The [link probe](native_adapters.py) keeps the
other 51 sites and 22 names undefined in GNU relocatable links. The
[differential replay](adapter_cases.py) maps only
the routines with closed dependencies and their data. No external
call site or stock instruction runs in that replay. All four measured
layouts link. With the estimates included, only the four-lens layout
fails its section 1 assertion.

The [owner's default](../../../ROADMAP.md#additional-lenses-after-the-17-mm-passes-on-camera)
remains the first-generation 17 mm and Lumix 14 mm II. Reducing the BIN
to the 17 mm recovers 44 bytes in section 1 only. A deficit in section 5
would remain. Each lens still requires independent acceptance. The SD
file can carry up to four experimental profiles regardless of the BIN
count. **No release margin or stock placement is established.**

### Stock entry points for the external names

[Round 63](../ROUND-63.md) classifies all 23 names by static analysis of
stock main. [The symbol probe](symbols.py) records windows, hashes,
frames, callers and literal pointers in [symbols.json](symbols.json).
**1 resolved, 13 candidates and 9 not found.** Only the file client at
`0x60ab6162` meets every condition. Its three confirmed callers and both
returns use `[d2,d3,a2,a3],32`, which the adapter already encodes.

The link probe reads that resolution and defines the absolute name in
each layout script. A final GNU link applies the relocation. The probe
compares the bound site with the partial relocation and reads nothing
else from that link. All sections keep their measured ends, and the
replay equals round 60 byte for byte. The candidates use other frames
or argument shapes, so each needs its own marshalling before a link.
No candidate or missing service is priced. The client stops at the
file task request `0x6006d323`. Card transfer and EOF remain unmodeled.

### Earlier estimates and object subset

The [round 52 study](../ROUND-52.md) replaces the single zero reservation
in section 1 with [synthetic profiles](lens_layouts.py). Both small layouts
share one v4 header and CRC. Each additional built-in lens costs 44 bytes.
The number of lenses **on the card** does not change these figures.
The [captured evidence](lens_layouts.json) gives bytes, signed margins
and SHA-256 per section. The following pairs show **used / left** bytes
for the small estimates, including placeholders. Fits means arithmetic
fit in every section.

| BIN records | Table | BIN section 1 | BIN total | Fits | SD option A section 1 | SD option A total | Fits |
| ---: | ---: | ---: | ---: | :---: | ---: | ---: | :---: |
| 1 | 60 | 1,016 / 376 | 5,852 / 1,380 | Yes | 1,300 / 92 | 6,856 / 376 | Yes |
| 2 | 104 | 1,060 / 332 | 5,896 / 1,336 | Yes | 1,344 / 48 | 6,900 / 332 | Yes |
| 3 | 148 | 1,104 / 288 | 5,940 / 1,292 | Yes | 1,388 / 4 | 6,944 / 288 | Yes |
| 4 | 192 | 1,148 / 244 | 5,984 / 1,248 | Yes | 1,432 / −40 | 6,988 / 244 | No |

**Measured SD option A subset.** [Round 57](../ROUND-57.md) also links
the [individual GNU objects](native_sizes.json) with all reservations
removed. In section 1 only the synthetic table has bytes. The third and
fourth columns below are the capacity remaining for missing pieces.
The last two columns subtract the same aligned estimates as above.

| BIN records | Measured total | Section 1 before reservations | Total before reservations | Section 1 after estimates | Total after estimates |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 2,396 | 1,332 | 4,836 | 92 | 376 |
| 2 | 2,440 | 1,288 | 4,792 | 48 | 332 |
| 3 | 2,484 | 1,244 | 4,748 | 4 | 288 |
| 4 | 2,528 | 1,200 | 4,704 | −40 | 244 |

The `measured_sd_a` rows separate code, read-only data, writable sections,
alignment and reserved space. All four subset links succeed. The only
executable object is the 1,825-byte inline controller. Its three alignment
bytes leave 60 bytes in section 8. The 504 bytes of literals and offsets
take 508 bytes in section 5. All measured objects have empty `.data`
and `.bss`. The [state, event and adapter RAM](#other-read-only-data-writable-state-and-stack)
still require separate storage. The [stack check](../ROUND-57.md#stack-and-volatile-ram)
finds no nested calls in the controller. No task has a qualified stack budget.

Sections 2 through 8 retain the [single-record sizes and margins](#first-version-and-later-sd-step)
in every row of the first table. GNU as, ld and objcopy matched the seven fitting links.
Each returned Pending in 140 GNU simulator instructions. The controller
uses the original synthetic event. It does not parse the profile or
execute the zero-filled adapters. GNU ld rejected section 1 for four
records with SD. Its figures above are the pre-link extents. We did
not map that layout in the simulator. The remaining aggregate space
cannot cover an overflow in that section.

The two earlier tables preserve the reference values for
`first`, `hybrid` and `measured_sd_a`. They predate the adapter
measurements above. The large scenarios exceed total supply even for
one lens.

```sh
space=research/penf_snap_integration/code_space
python3 -B -S "$space/test_lens_layouts.py" -v
python3 -B -S "$space/test_symbols.py" -v
python3 -B -S "$space/symbols.py" --build toolchains/mn103-binutils-build --compare
python3 -B -S "$space/native_sizes.py" --build toolchains/mn103-binutils-build --compare
python3 -B -S "$space/native_adapters.py" --build toolchains/mn103-binutils-build --compare
python3 -B -S "$space/lens_layouts.py" --compare
python3 -B -S "$space/binutils_check.py" --build toolchains/mn103-binutils-build
```

### Detached links on GNU MN10300

The original [link probe](link_layout.py) verifies the study hash, source hashes,
integration record and both compact encodings. It takes each origin and
exclusive end from the [pinned interiors](evidence.json). The repository
emitter resolves the controller branches. The probe packs each section
in memory, aligns each item to four bytes and resolves the synthetic
caller's signed displacement to the inline controller. It stops on an
overflow, changed origin, capture mismatch, fault or unexpected return.
It never loads stock code into these calls.

The measured fixtures contain actual controller bytes, terminated
UTF-16LE literals and 16-bit byte offsets relative to their string pools.
The other items are zero-filled size reservations. This includes the
460-byte parser, the reader and all stock adapters. BIN has 2,295 bytes
of code and literals, 3,543 reserved bytes and 14 alignment bytes.
SD has 2,329, 4,509 and 18 respectively. The [calibration loading
study](../../penf_snap_focus/calibration_loading/README.md#space-estimate)
uses the uncompressed controller and a separate cost model.

GNU libsim captures each nonempty input section after a synthetic 2 m
request. Only the caller and controller are executable. Both inline calls
return Pending in 140 instructions under a 500-instruction limit. A third
call checks the separate 1,712-byte table copy and its 88 read-only bytes
at the existing synthetic addresses in [compact.py](compact.py). It
returns Pending in 151 instructions. The table copy has no assigned
stock location. The [full differential](#what-was-measured) uses its
original isolated mappings.

These results establish the size of the fixtures. Actual adapter size,
cross-section references, simultaneous availability, task integration
and safe card handling remain open.
No bytes are qualified for use.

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
   normal AF/MF and stock COLOR. Validate English text, TEST marks,
   exact glyphs, focus/error semantics and icons on LCD and EVF,
   panels 10 and 13, assist, clipping, idle expiry and language switches.
   Never preserve Ready across lost focus or display ownership.
4. **Before release.** Establish the matching stock restore and review
   [recovery limits](../../../docs/boot/pen-f/RECOVERY.md). Require a
   [firsthand camera report](../../../CONTRIBUTING.md#hardware-testing-for-firmware-patches).
   For the hybrid also qualify DMA bounds, EOF, card swap, removal,
   stale replies, file bounds, CRC and per-lens failure handling.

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
python3 -B -S research/penf_snap_integration/code_space/link_layout.py --compare
python3 -B -S research/penf_snap_integration/code_space/probe.py --compare
python3 -B -S research/penf_snap_integration/code_space/symbols.py --build toolchains/mn103-binutils-build --compare
python3 -B tools/ci_offline.py
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B research/penf_snap_integration/verify.py
sh research/penf_snap_focus/run_focus_checks.sh --compare
```

The link probe needs only the pinned engine and tracked inputs. Omit
`--compare` on either probe to print its JSON. CI rebuilds the synthetic
sections without GNU and checks their sizes, margins and hashes against
the saved captures. It also checks the integration hash before comparing
controller measurements. The probes reject stale pins.
After an integration change, rerun the comparison on both compact
copies and review the dependent evidence before updating the hashes.

### GNU binutils ELF check

For an independent ELF check, [binutils_check.py](binutils_check.py)
accepts `mn10300-elf-as`, `mn10300-elf-ld` and `mn10300-elf-objcopy` on
PATH or a local GNU binutils build
via `--build`. Use the tools alone. This check creates temporary objects
under the lab's ignored `generated/` directory, resolves the caller and
table references, checks each upper limit in the linker script and
compares each extracted section against the in-memory link. The
controller body keeps the emitter's relaxed instruction bytes. The
assembler handles CALL, RET, the table address and alignment.

Claude built these tools from binutils-gdb revision
`87ffb882e0f4d73401a0746177ffabb8e8bbe4ac`. The extracted source
matches Git tree `059d50a3cc76bd13dc10f21023863674e6da515c`.
The Googlesource archive SHA-256 was
`bbc70228f777bf7e73a73adf63f85f3ab6476cc4562bae67240e03b13d7fc5b1`.
The [earlier package](../../../docs/tooling/EMULATOR.md#build) had
`a5e7cd02f844bb2873c25e0ac8e9a5b50a72c3e8e6570a6b7821d2e4c21178ad`.
Use the extracted tree for identity. GNU as reports **2.47.50.20260923**.
Version 2.45 belongs to the separate [HSL verification](../../../patches/hsl/pen-f/README.md).

For a fresh build only, run the following in a writable checkout
with the verified source at `toolchains/mn103-binutils-src`. Reuse an
existing build read-only for the last two commands.

```sh
mkdir -p toolchains/mn103-binutils-build
(
  cd toolchains/mn103-binutils-build
  ../mn103-binutils-src/configure --target=mn10300-elf --disable-gdb \
    --disable-gdbserver --disable-sim --disable-gprof --disable-gprofng \
    --disable-nls --disable-werror --without-debuginfod --with-system-zlib --disable-shared
  make all-gas all-ld all-binutils MAKEINFO=true
)
toolchains/mn103-binutils-build/gas/as-new --version
python3 -B -S research/penf_snap_integration/code_space/binutils_check.py --build toolchains/mn103-binutils-build
```

On `f3e8fdd` Claude recorded exit 0 for first, hybrid and detached
table. Hybrid margins were 92/52/44/32/88/80/80 bytes in sections
1/2/3/4/5/6/8. The [round forty-five check](../PLAN.md#round-forty-five-digest-changes)
also exited 0 for all three links. The [round 50 check](../ROUND-50.md#section-margins)
matched all three links with hybrid margins of 92/52/44/32/16/80/60
bytes in the same section order. This compares ELF sections and
the caller against synthetic inputs. It does not qualify stock placement.

| Input | SHA-256 |
| --- | --- |
| GNU as-new | `cca47f2f685bec52fae993756a6d07c3c63355aa7f177994428e2dd150f3c576` |
| GNU ld-new | `d700295eaa21165083ff55b5267171ef8252b797aedc24d93913ba56106315cc` |
| GNU objcopy | `bd90984ff6202b7c89bc3cb8b839c7020e67b9f18fcacf5f604219a0717fd544` |
| Integration report | `808ee32ee702d2470f741e25607eb76052fae84fc0cadc3be66819e51b435519` |
| Stock container provenance | `77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c` |
| Main 0100 | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| OSD 0101 | `e06330df45867f192e708254c996f93f622793583dd52a938ac7414e8cbc076e` |
| GNU MN10300 engine | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |
| Original function | `fd2bfb7f103c7f25b4c2a71231e750939ca69471b5b09d1063c5811fc5b1c408` |
| Inline experiment | `3d865fd05d22474c03adaaf9b8b0d58d44764d56a1070a7c43cf840bf1cee15b` |
| Table experiment, code only | `ec4640315b99e4cc9e51241e6cec60271bcd0a333e6fb133a09b14a005f02b27` |
