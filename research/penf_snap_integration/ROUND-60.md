# Round 60 · Native Snap adapter sizes on PEN-F 3101

**Two built-in lenses with SD option A fit the partial budget.** Section 1
has 616 bytes left for unfinished work. Including the remaining small
estimates leaves **48 bytes in section 1** and **408 bytes overall**.
Section 5 would have only 16 bytes left. Four lenses exceed section 1
by 40 bytes with estimates. The [owner's fallback](../../ROADMAP.md#additional-lenses-after-the-17-mm-passes-on-camera)
is the first-generation 17 mm alone if the final section 1 cost rules
out the Lumix 14 mm II. This saves 44 bytes only in that section.

The [GNU replay](code_space/native_adapters.json) records 9,029 simulator calls.
No release margin is established. Zero bytes are qualified for placement.

## Layout decision

Scope is Olympus PEN-F E122 stock 3.1 build 3101, revision
`83e90348df7ba465bd154094a5277423b76e7325`. The table compares
the [detached GNU objects](code_space/native_adapters.json) in the seven
[candidate interiors](code_space/README.md#supply-in-main) with the
remaining [small allowances](code_space/budget.py). Figures include
four-byte alignment. The number of SD profiles is independent.

| BIN lenses | Table | Measured | Section 1 left | Total left | Section 1 after estimates | Total after estimates |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 60 | 5,172 | +660 | +2,060 | +92 | +452 |
| 2 | 104 | 5,216 | +616 | +2,016 | +48 | +408 |
| 3 | 148 | 5,260 | +572 | +1,972 | +4 | +364 |
| 4 | 192 | 5,304 | +528 | +1,928 | −40 | +320 |

The [two-record case](code_space/lens_layouts.json) contains 4,391
bytes of text, 795 read-only bytes and 30 padding bytes. All objects
have empty writable sections. Section 7 has no load. Its absence and
the section boundaries prevent using total slack to cover a local
shortfall.

| Section | Capacity | Measured | Remaining estimate | Measured margin | Margin with estimates |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1,392 | 776 | 568 | +616 | +48 |
| 2 | 848 | 384 | 412 | +464 | +52 |
| 3 | 1,296 | 984 | 192 | +312 | +120 |
| 4 | 272 | 96 | 144 | +176 | +32 |
| 5 | 1,248 | 956 | 276 | +292 | +16 |
| 6 | 288 | 192 | 16 | +96 | +80 |
| 8 | 1,888 | 1,828 | 0 | +60 | +60 |
| Total | 7,232 | 5,216 | 1,608 | +2,016 | +408 |

Round 60b reapplies `e11ca99` to `909b837e188b6db1141d080226a455d9ef838081`
(round 62). Regenerating the evidence changed only source, study and
input hashes. The objects, mapped regions, simulator inputs, results
and margins match `e11ca99`. Since [round 62](ROUND-62.md) the Python
notice paint leaves the UI clock alone. The native `notice` entry still
delivers the tick on a paint or a bad clock. The [reference cases](code_space/adapter_cases.py)
therefore deliver the same tick with `advance` before they paint.

## What replaced each estimate

[Round 57](ROUND-57.md#missing-native-implementations) measured 2,440
aligned bytes for two records, leaving 4,460 estimated. The first
numeric column below gives its raw small estimates. Each partial item
keeps the positive difference between its previous aligned estimate
and its measured aligned bytes. This planning assumption prevents
crediting savings for missing implementations. The 384-byte parser
replaces a 460-byte reservation and releases 76 bytes in section 3.
Full-file auditing is charged to the reader. A partial item with zero
reserve can still grow. Implementation of the external services is
unpriced. No release bound follows from these numbers.

| Section and item | Old raw | Text | RO | Aligned | Still estimated | External sites | Status |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 · 11 observers | 440 | 176 | 0 | 176 | 264 | 11 | Partially measured |
| 1 · lens transaction, lookup and cancellation | 516 | 261 | 0 | 264 | 252 | 5 | Partially measured |
| 1 · SD reader and file audit | 284 | 229 | 0 | 232 | 52 | 3 | Partially measured |
| 2 · 3 observers | 120 | 48 | 0 | 48 | 72 | 3 | Partially measured |
| 2 · input and preset routing | 302 | 86 | 0 | 88 | 216 | 2 | Partially measured |
| 2 · guards and serialization | 243 | 117 | 0 | 120 | 124 | 4 | Partially measured |
| 2 · mount identity and BIN lookup | 127 | 126 | 0 | 128 | 0 | 1 | Partially measured |
| 3 · lock routing and remap values | 464 | 272 | 24 | 296 | 168 | 3 | Partially measured |
| 3 · English notices | 189 | 165 | 0 | 168 | 24 | 1 | Partially measured |
| 3 · 18 key descriptors | 72 | 0 | 72 | 72 | 0 | 0 | Measured |
| 3 · two prototype icons | 64 | 0 | 64 | 64 | 0 | 0 | Measured |
| 3 · SD parser, CRC, row policy and distances | 460 | 369 | 12 | 384 | 0 | 0 | Measured |
| 4 · 6 observers | 240 | 96 | 0 | 96 | 144 | 6 | Partially measured |
| 5 · 10 observers | 400 | 160 | 0 | 160 | 240 | 10 | Partially measured |
| 5 · display and message selection | 306 | 270 | 0 | 272 | 36 | 3 | Partially measured |
| 5 · terminated SD path | 16 | 0 | 15 | 16 | 0 | 0 | Measured |
| 6 · SD worker and policy | 206 | 191 | 0 | 192 | 16 | 0 | Partially measured |

[The symbol inventory](code_space/native_adapters.py) checks 52 seven-byte
external CALL sites (364 bytes included above) for 23 undefined names.
Thirty use one observation dependency. The [30 landmarks](code_space/README.md#stock-transitions-and-local-guards)
supply only roles and section counts. Each observer checks a supplied
availability flag and passes a role number. Site-specific register
preservation, instruction replay, rejoin and the 150–300 displaced
bytes outside these interiors remain unmeasured.

[The file fixture](../penf_snap_focus/calibration_loading/sd_reader.py)
observed the file client at `0x60ab6162` with drive zero, a path,
buffer and count pointer. The [transfer study](../penf_snap_focus/calibration_loading/README.md#2-a-runtime-sd-file)
explains why reported size cannot establish a copy. The client stays
undefined in the link. All `need_*` names describe missing evidence
or adapter responsibilities. None claims an Olympus API. In particular,
the worker has no qualified scheduling context. It depends on the
reader's idle, transfer and EOF witnesses, independent identities,
generation continuity and cancellation. The [positioning study](../penf_snap_focus/SF-006.md)
and [reply evidence](../penf_snap_focus/SF-007.md) supply no independent
physical stop or safe Snap ownership contract.

## Modeled native execution

[profiles.s](code_space/profiles.s) checks the v4 envelope, reflected
CRC-32, ordered 16-byte directory, mount identity and independent BIN
inventory. A framing error or missing match leaves BIN eligible. A bad
matching row vetoes BIN even below the minimum. Valid empty or fully
filtered SD falls back to BIN. A usable SD profile replaces every slot.
A full-file audit visits every record and rejects an empty selection.
The comparison covers both observed and synthetic identity policy.
The diagnostic pointer in the selection result only identifies the
matching bytes during the call. All seven retained pairs are copied.
Generation and quiescence faults clear the output before use.

[adapters.s](code_space/adapters.s) consumes a private typed snapshot.
A caller supplies exact byte counts and aligned buffers, a 16-byte key,
a positive session, an independently verified minimum or zero for none,
and a valid request limit (65535 for no tighter limit). The harness
maps invalid Python types to invalid descriptors or absent card data.
The explicit-row test interface accepts up to 32 entries with a slot
number and two unsigned halfwords. It checks SD order and duplicate
vetoes. BIN permits reordering, drops bad rows and suppresses repeated
valid slots, including third copies. Only wire (0, 0) means absence.
Stored zero survives when the effective interval fits. The START
adapter rejects requests above 65535 before applying the caller cap
and the one-pulse minimum. No calibration is inferred from a model name.

[presentation.s](code_space/presentation.s) selects terminated UTF-16LE
messages, joins the heading and distance and returns the strip value,
unit, TEST mark and notice. The [English catalogue](code_space/catalogue.py)
supplies exact strings, including **SNAP TEST**, **INF**, **2.0 m**,
**AFL blocked** and **Button blocked**. Two 16×16 one-bit prototypes
follow the [preview shapes](preview.py). Physical glyphs, painting and
legibility remain open. The clock model uses unsigned ticks and
generation tokens. Real scheduling, wrap ownership, press history,
shutter behavior and full lock reconciliation remain open.

### Evidence limits

All comparisons use [the existing GNU harness](../../tools/penf_emulator.py)
and [Python reference cases](code_space/adapter_cases.py). The replay
maps no vendor code, card, camera, MMIO or external targets. It checks
return, saved registers, stack balance, instruction cap and byte equality
of the decision records. The synthetic stack has 132 bytes mapped.
No stock stack or RAM region is qualified. The assembly uses private
20-byte frames, 40 for row processing, smaller helpers and the existing
four-byte controller frame. The 80-byte staging descriptor, 40-byte
selection plus session word and 88-byte view are caller-owned. Their
lifetimes and reuse with the [existing RAM estimate](code_space/README.md#other-read-only-data-writable-state-and-stack)
remain open. No unmodeled access occurred. No firmware image, patch
or physical test was produced. HSL, boot, update and calibration storage
are unchanged.

## Differential coverage

The regular harness compares 8,261 calls under 50,000 instructions each.
The two-record layout runs 8,153 of them and the other three run 36
each. A further 768 batch calls compare 393,206 distinct pairs on
**each** of the SD and BIN paths. Each batch contains up to 1,024
rows and has a 500,000-instruction cap. The test loop uses the existing
[isolated code address](native_controller.py) and calls the linked
`rows` entry. Its bytes and synthetic caller are excluded from the
layout. Every comparison checks the return word separately from the
cleared or populated row buffer.

- For each unsigned 16-bit pulse, try stored tolerances 0, 1, 2,
  the nearest endpoint distance, one beyond that distance and 65535.
  After deduplication there are 262,130 valid present pairs, one absent
  marker and 131,075 invalid windows. Invalid SD rows veto the selection.
  BIN discards them. These are boundary cases across every pulse value.
- The [file matrix](../penf_snap_focus/calibration_loading/file_cases.py)
  contributes all 75 fixtures. The 363 file cases include both saved
  hex fixtures, all 128 masks, a bit change in every byte of a valid
  60-byte file, ordered 1–4 record directories and all seven positions
  for pulses 0, 1, 65534 and 65535 with tolerance 0–2. Each runs both
  [read_sd](../penf_snap_focus/calibration_loading/make_sd_profile.py)
  policies and [select](../penf_snap_focus/calibration_loading/calibration_file.py).
  Four independent minimum distances repeat all existing fixtures.
- Another 429 explicit-row comparisons include all ordered slot pairs,
  duplicate and triple rows, invalid precedents and infinity. Each of the
  four linked BIN tables also runs 13 publication cases covering
  transfer status, length, EOF, generation changes and loss of quiescence.
- The [round 54 example](ROUND-54.md#stored-and-effective-tolerance)
  retains a stored deviation of zero with nominal pulse 1200. Requesting
  four allows exactly 1199–1201. With stored five and requested two
  the interval is 1198–1202. Seven replies per profile run through
  the existing acknowledgment, stop, query, copy, enqueue and callback
  sequence. Another 210 START preparations cover selection, invalid
  limits and session mismatch. All seven distances also run five replies.
- The UI tests cover 154 state, source and distance combinations and
  151 notice calls with all 34 language pairs, unknown menu fallback,
  clipping, cancellation, stale paints, timeout and wrap. The adapter
  tests check 3,584 cycle decisions, 120 input order cases and 1,368
  binding classifications. These checks cover isolated decisions.
  The complete multi-key history oracle remains a host test.

## Reproduction

Use Python 3.12 and the [pinned GNU tools](code_space/README.md#gnu-binutils-elf-check)
from binutils-gdb `87ffb882e0f4d73401a0746177ffabb8e8bbe4ac`.
Only the existing assembler toolchain was available offline. The
[object probe](code_space/native_adapters.py) uses the same release
sizing flags as round 57. GNU as runs with `--fatal-warnings`.
GNU ld runs with `--no-relax --fatal-warnings`, using `-r` for the
partial links and `--no-undefined` for the separate executable replay.
No compiler optimization or compiler stack report is assumed.

GNU size `-A -d` must match objdump `-h`. GNU nm checks undefined names,
symbol addresses and the table length. The probe checks the external
relocations against the CALL encodings using objdump `-drw`. Each
candidate link asserts the exclusive end of every section. Four
measured links and three links with estimates pass. The fourth reserved
link must fail only its section 1 assertion. The replay discards every
unresolved bridge and leaves unmapped holes of the same size. Only the
measured layout runs. The test harness extracts each synthetic section
inside an ignored temporary directory and records hashes only.

```sh
lab=research/penf_snap_integration
space="$lab/code_space"
build=toolchains/mn103-binutils-build
python3 -B -S "$space/native_adapters.py" --build "$build" --compare
python3 -B -S "$space/lens_layouts.py" --compare
python3 -B -S "$space/native_sizes.py" --build "$build" --compare
python3 -B -S "$space/link_layout.py" --compare
python3 -B -S "$space/binutils_check.py" --build "$build"
python3 -B tools/ci_offline.py code_space
python3 -B tools/ci_offline.py calibration_loading
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B "$lab/verify.py"
python3 -B tools/ci_offline.py published_counts
python3 -B tools/ci_offline.py
# Separate GNU and exact-stock comparisons
python3 -B "$lab/test_readiness.py" --native -v
python3 -B -S "$space/probe.py" --compare
sh research/penf_snap_focus/run_focus_checks.sh --compare
```

For refreshed measurements, review the study inputs first. Generate
`native_adapters.json` then `lens_layouts.json` by omitting `--compare`.
Pin the latter in [lens_table.py](../penf_snap_focus/calibration_loading/lens_table.py),
regenerate `native_sizes.json` and update its pin in
[test_lens_layouts.py](code_space/test_lens_layouts.py). Repeat the
comparisons. The [historical study](code_space/evidence.json) and
[old links](code_space/linked.json) changed only in source and input
hashes. The focus and integration reports are unchanged.

## Verification

The full offline suite ran 22 steps and discovered 867 tests counting
repeated suites. Of these, 866 passed and the GNU readiness case was
skipped. A separate GNU run passed all 22 readiness tests, including
9,564 distinct calls, 613 histories and 8,032 host inputs. The offline
server tests use only the local loopback interface. The link checker
verified 3,188 local links including 1,266 fragments in 122 Markdown files.

| Check | Result |
| --- | --- |
| Focus | 313 main tests and 56 additional checks passed |
| Integration | 261 passed, one skipped in offline mode |
| Host adapters | 77,336 histories and 332,600 steps per adapter, zero differences |
| Controller and preview | 685 scenarios, 9,262 events, 148 frames, 296 LCD/EVF views |
| Code space | 12 study tests and 15 layout, size and adapter tests |
| Calibration loading | 18 evidence tests and 20 profile and table tests |
| Stock comparison | 1,105 bounded cases and four phase 4 parser cases matched byte for byte. Switch and Fn evidence matched, including 192 additional switch queue rotations |
| Published counts | Matched discovery, generated histories, the integration record and the native adapter report |

## SHA-256 pins

The tool and source hashes, object hashes, mapped region hashes and
per-layout input and output digests appear in the native adapter record.
The container hash identifies provenance. The synthetic links require
no decoded vendor input.

| Input or evidence | SHA-256 |
| --- | --- |
| Stock container | `77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c` |
| Main 0100 | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| GNU engine | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |
| Integration R62 | `808ee32ee702d2470f741e25607eb76052fae84fc0cadc3be66819e51b435519` |
| Space study | `ffe4d6a8538b77209fa2d47f9c70f6fa656d89f0a7eb3d71c09a547fb7d205dd` |
| Reference links | `c5a47032d5146aad304a322fbcdef4d58c13caa43b33f51d6681728e749c7e30` |
| Native adapter evidence | `fdee72b8ea8a150b43239771ac9fa4b1da64a70a12cd678ea057a7dfca332fc7` |
| Lens layouts | `0ac4819539abb77de19ea5f156701e75555265f5ae80af6d29ff62977f36901c` |
| Controller and literal evidence | `aeca902c050781e8007809bf250093c05f0f1a827cb7fa5048827381cc3dfeab` |
