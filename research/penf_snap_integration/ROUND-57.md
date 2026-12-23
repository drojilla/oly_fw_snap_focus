# Round 57 · GNU object sizes for PEN-F 3101

**The two-lens BIN with SD option A still fits the small estimate. Its
release margin is unknown.** GNU measured 2,440 aligned bytes for the
available controller, strings, offsets and two synthetic records.
The plan adds 4,460 aligned bytes for missing parts. With those
reservations it leaves 48 bytes in section 1 and only 16 in section 5.
Adding a fourth record overflows section 1 by 40 bytes. **Zero bytes
are qualified for placement.**

Round 57b reapplies `ea1e821` to `03c58f3d42be336f1148c6c55d2f8573178ac7c6`
for Olympus PEN-F E122 stock 3.1 build 3101. GNU binutils measured
synthetic ELF objects. Separate GNU simulator runs checked the linked
layouts. No firmware image, hook, stock symbol binding or hardware
address was added. HSL, boot, update and camera calibration are unchanged.

The [round 58 effective window check](ROUND-58.md#profile-eligibility)
applies to the SD and BIN inputs. Regenerating the layouts changed the
hashes of the SD generator, link probe and underlying study. Remeasuring
all 11 objects reproduced their SHA-256 values, sizes, stack results and
section margins from `ea1e821`. Only the four input and source hashes
changed in the GNU size report.

## SD option A margins

The [layout evidence](code_space/lens_layouts.json) retains the original
`first` and `hybrid` estimates and reproduces the simulator step counts.
`measured_sd_a` describes a separate link of the available bytes only.
Its slack is capacity for the missing components. The final two columns
include all small reservations. The totals combine seven separate
interiors and cannot compensate for a local shortfall. Figures are bytes.

| BIN records | Table | Measured aligned use | Section 1 before reservations | Total before reservations | Section 1 with estimates | Total with estimates |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 60 | 2,396 | 1,332 | 4,836 | +92 | +376 |
| 2 | 104 | 2,440 | 1,288 | 4,792 | +48 | +332 |
| 3 | 148 | 2,484 | 1,244 | 4,748 | +4 | +288 |
| 4 | 192 | 2,528 | 1,200 | 4,704 | −40 | +244 |

Only section 1 changes. The [pinned candidate interiors](code_space/evidence.json)
give the origins and exclusive ends for both links. These are the
two-record results. The estimates column includes alignment of each
missing item to four bytes. Section 7 has no load.

| Section | Capacity | .text | .rodata | .data | .bss | Padding | Left before estimates | Estimates | Left after estimates |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1,392 | 0 | 104 | 0 | 0 | 0 | 1,288 | 1,240 | +48 |
| 2 | 848 | 0 | 0 | 0 | 0 | 0 | 848 | 796 | +52 |
| 3 | 1,296 | 0 | 0 | 0 | 0 | 0 | 1,296 | 1,252 | +44 |
| 4 | 272 | 0 | 0 | 0 | 0 | 0 | 272 | 240 | +32 |
| 5 | 1,248 | 0 | 504 | 0 | 0 | 4 | 740 | 724 | +16 |
| 6 | 288 | 0 | 0 | 0 | 0 | 0 | 288 | 208 | +80 |
| 8 | 1,888 | 1,825 | 0 | 0 | 0 | 3 | 60 | 0 | +60 |
| Total | 7,232 | 1,825 | 608 | 0 | 0 | 7 | 4,792 | 4,460 | +332 |

The [owner's default](../../ROADMAP.md#additional-lenses-after-the-17-mm-passes-on-camera)
remains a plan for the first-generation 17 mm and the Lumix 14 mm II.
For two records, section 1 allows **1,288 bytes** for its observers,
lens adapter and SD reader combined, including alignment. If these
occupy 1,292–1,332 aligned bytes, keeping **only the 17 mm** recovers 44 bytes.
Above 1,332 even one record fails. Dropping the second record cannot fix
a shortfall elsewhere. No camera calibration or placement is approved.

## Object inventory

The [integration runner](verify.py) emits one function in Python.
[The emitter](mn103.py) and [controller builder](native_controller.py)
supply the instruction stream and [record layout](protocol.py).
The [compact builder](code_space/compact.py) with `short=True, share=True`
produces the inline candidate. Its 2,526-byte original and the alternative
1,712-byte function with an 88-byte lookup are separate experiments.
Neither is linked alongside the inline copy.

The [probe](code_space/native_sizes.py) wraps the following existing bytes
in individual assembler units to give GNU size and symbol boundaries.
Each link takes one of the four table objects. All eleven objects have
zero .data and .bss bytes. [Unit hashes and measurements](code_space/native_sizes.json)
cover the payload before padding.

| Generated unit | Section | .text | .rodata | Coverage |
| --- | ---: | ---: | ---: | --- |
| controller | 8 | 1,825 | 0 | Supplied event dispatch, safety and sequence checks, request, retry, feedback and status |
| calibration (1–4) | 1 | 0 | 60 / 104 / 148 / 192 | [Synthetic v4 table](code_space/lens_layouts.py) with one header and CRC plus 44 bytes per identity |
| heading | 5 | 0 | 10 | SNAP |
| other_states | 5 | 0 | 84 | Three error strings and offsets |
| labels | 5 | 0 | 116 | Fourteen distance and strip fragments |
| experimental | 5 | 0 | 34 | SNAP TEST and TEST with offsets |
| messages | 5 | 0 | 244 | Eight English strings including the two lock notices |
| offsets | 5 | 0 | 16 | Eight byte offsets into the message pool |

[The catalogue](code_space/catalogue.py) and [pool encoder](code_space/link_layout.py)
supply terminated UTF-16LE literals and offsets. The table uses
[fixture identities](../penf_snap_focus/calibration_loading/file_cases.py)
and the [host encoder](../penf_snap_focus/calibration_loading/make_sd_profile.py).
The synthetic seven-byte CALL in [the reference check](code_space/binutils_check.py)
belongs to the harness. The simulator runner is host code. The archived
readiness controller is a comparison baseline.

### Missing native implementations

The [budget](code_space/budget.py) prices the following items. All numbers
inside the middle column are raw small estimates. The last column includes
per-item alignment. The probe puts zeros in a separate reservations object
only for the second link. No reservation implements a function.

| Section | Missing units and estimated bytes | Aligned |
| ---: | --- | ---: |
| 1 | 11 local observers 440, lens transaction and cancellation 516, SD reader 284 | 1,240 |
| 2 | 3 local observers 120, input routing 302, guards and serialization 243, identity lookup 127 | 796 |
| 3 | Lock routing 464, notice logic 189, key descriptors 72, icons 64, SD parser 460 | 1,252 |
| 4 | 6 local observers 240 | 240 |
| 5 | 10 local observers 400, display 306, SD path storage 16 | 724 |
| 6 | SD worker and policy 206 | 208 |

[Body](body.py), [session](../penf_snap_focus/snap_focus_session.py),
[lock handling](../penf_snap_focus/snap_focus_locks.py),
[notices](../penf_snap_focus/snap_focus_notices.py), [display](../penf_snap_focus/snap_focus_ui.py)
and [SD parsing](../penf_snap_focus/calibration_loading/calibration_file.py)
run on the host. The [SD read probe](../penf_snap_focus/calibration_loading/sd_reader.py)
exercises existing stock behavior. It provides no native Snap worker.
The path remains a reservation in the reference layout. Settings
acquisition and proof that competing work has drained remain unpriced.
The 150–300 displaced site bytes lie outside these interiors.

## Stack and volatile RAM

The only emitted entry is `controller`. The synthetic caller issues
`CALL [],4` and the controller returns with `RET [],4`. GNU objdump
decoded all 764 instructions, with 115 distinct forward branch targets
on instruction boundaries. There are no callees, local stack operations,
indirect branches or other return sites. Explicit memory accesses stay
within the supplied state and event records. Worst additional stack
inside the entry is **0 bytes** on every path. The call frame is **4 bytes**.
The [existing simulator fixture](CONTROLLER.md#call-and-records) maps
eight bytes around the initial SP and checks balance on return. This
gives no high-water mark for a stock task. Every missing entry, its
stock callees, possible nesting, interrupt cost and available headroom
remain unknown.

There is no Snap C/C++ translation unit or release compiler invocation.
`-Os` and `-fstack-usage` do not apply to the emitted instruction stream.
No compiler stack report was inferred from assembler output.

The ABI requires 108 writable state bytes and an 80-byte event supplied
read-only to the entry. Neither belongs to the ELF's writable sections.
[The RAM plan](code_space/README.md#other-read-only-data-writable-state-and-stack)
adds 568 estimated bytes for adapters and 572 for SD, giving 1,328
bytes for one serialized event. Add 80 per queued event and budget any
drawing context, transport buffers, concurrency and stack separately.
No writable region is qualified. The seven code interiors and synthetic
simulator mappings provide no private RAM allocation.

## Reproduction

Use the [pinned GNU mn10300-elf build](code_space/README.md#gnu-binutils-elf-check)
from binutils-gdb `87ffb882e0f4d73401a0746177ffabb8e8bbe4ac`, version
2.47.50.20260923. [The record](code_space/native_sizes.json) lists all
six tool SHA-256 values. The probe checks them before execution. It also
checks the [original study](code_space/evidence.json), [linked captures](code_space/linked.json)
and layout inputs. The stock main SHA-256
`a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4`
identifies the build. The object measurements and synthetic links need
no private image.

GNU as uses `--fatal-warnings` and the existing short instructions.
GNU ld uses `--no-relax --no-undefined --fatal-warnings -T layout.ld`.
Both passes align each item to four and assert the end of each occupied
section. The probe checks `size -A -d` against `objdump -h`, uses
`nm -P -S -t d` to validate symbols, sizes and offsets, and checks
`objdump -dw --insn-width=8` on the controller alone. It hashes each
linked section extracted with `objcopy -O binary --only-section=NAME`
in an ignored temporary directory. Unknown operations, out-of-range
accesses, unresolved symbols and unexpected link failures stop the
probe. Four subset links and three links including reservations match.
Only the four-record reserved link fails. Its margins are pre-link
arithmetic. No overflowing image was executed.

```sh
lab=research/penf_snap_integration
space="$lab/code_space"
build=toolchains/mn103-binutils-build
python3 -B -S "$space/link_layout.py" --compare
python3 -B -S "$space/lens_layouts.py" --compare
python3 -B -S "$space/native_sizes.py" --build "$build" --compare
python3 -B -S "$space/binutils_check.py" --build "$build"
python3 -B tools/ci_offline.py code_space
python3 -B tools/ci_offline.py calibration_loading
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B "$lab/verify.py"
python3 -B tools/ci_offline.py published_counts
python3 -B tools/ci_offline.py
# Separate checks with the pinned stock image and simulator
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B "$lab/test_readiness.py" --native -v
```

To regenerate the reports, omit `--compare` on `lens_layouts.py` and
save its JSON as `lens_layouts.json`. Set `LAYOUT_HASH` in the
[BIN preview](../penf_snap_focus/calibration_loading/lens_table.py) to
the SHA-256 of that file. Check `LINKED` in `native_sizes.py` against
`linked.json` before running the size probe without `--compare`. Save
its output as `native_sizes.json` and pin that file's SHA-256 in
`NativeSizes.setUpClass`. Run both comparisons again.

The [input-free tests](code_space/test_lens_layouts.py) regenerate all
layout fields except the instruction counts. They pin those
seven counts separately at 140, exercise rejection paths and check the
GNU measurements. Only the layout hash changed in the BIN preview.
The existing focus and integration reports are unchanged.

| Input or result | SHA-256 |
| --- | --- |
| Layouts | `eddc06e71c55929e458bddc6a3a0097fbd11372d87ab13c0da87d2b057f0bed6` |
| GNU size evidence | `4459be8efe66ba3f4e12160d54a1131cfef22e6cdece5dc929c3b3b75285fde7` |
| Measurement probe | `a48ce3dfd1df2093cf02872047524bf80cf3f0a6c91642ffa219753e5970a3eb` |
| Integration | `002f0908ea519ed3eb1ba30ee85d8bdc6bdae8ef882e8e2ec6fa13d5f3527ab4` |

## Verification

All 22 offline CI steps passed. Counting repeated suites, the test
runners reported 860 passes and one skip. The link checker verified
3,139 local links, including 1,258 fragments in 121 Markdown files.

| Check | Result |
| --- | --- |
| GNU MN10300 | 11 objects, four subset links, three matching links with estimates and one expected rejection. No unreviewed access or unresolved symbol. |
| Code space | 12 evidence, 3 lens layout and 6 native size tests |
| Calibration loading | 18 evidence and 20 profile and table tests |
| Focus | 313 main tests and 56 additional checks |
| Integration | 261 passed, one GNU readiness comparison skipped in offline mode |
| Separate GNU readiness run | All 22 passed, including the offline skip. GNU matched 9,564 distinct calls, 613 histories and 8,032 host inputs. |
| Separate stock replay | 1,105 bounded cases and four phase 4 parser cases matched byte for byte. Deferred switch and Fn results matched, including 192 additional queue rotations. |
| Model | 685 scenarios, 9,262 events, 148 frames and 296 LCD/EVF views |
| Host adapters | 77,336 histories and 332,600 steps each, zero differences |
| Published counts | Matched test discovery, generated histories and the [round 58 integration record](integration-r58.json) |

GNU MN10300 reproduced all seven fitting BIN and SD layouts at 140
instructions each. The four-record SD layout with reservations failed
the section 1 bound before simulation. These synthetic calls check return
and stack balance. No physical camera test ran.

The [round 58 boundary sweep](ROUND-58.md#reproduce-the-boundary-checks)
reproduced 131,068 valid rows, one absence marker and 131,073 invalid
pairs across 262,142 cases. Both SD and BIN reject a present row with
pulse 65535 and stored deviation zero.

## Proposed index entries

```md
<!-- research/penf_snap_focus/README.md, replace the line beginning "three [lens layout tests]" -->
nine [lens layout and native size tests](../penf_snap_integration/code_space/test_lens_layouts.py) and

<!-- research/penf_snap_focus/OFFLINE-PLAN.md and SNAP-FOCUS-STATUS.md -->
| SF-010 and SF-011 | [Round 57](../penf_snap_integration/ROUND-57.md) measures 2,440 aligned bytes for the two-record SD option A subset. Another 4,460 bytes are estimated. Actual adapter sizes and placement remain open. |

<!-- RESEARCH.md, replace the stock code space bullet -->
- [GNU measurements for PEN-F 3101](research/penf_snap_integration/ROUND-57.md) give 1,825 bytes of controller code, 504 bytes of literals and offsets and 104 bytes for two synthetic records. No placement is qualified.

<!-- ROADMAP.md, before the open placement item -->
- [x] Measure the [controller, literals and one to four synthetic BIN records with SD option A](research/penf_snap_integration/ROUND-57.md). The two-record section 1 margin of 48 bytes still depends on estimated adapters.

<!-- research/penf_snap_integration/README.md and PLAN.md -->
- [Round 57](ROUND-57.md) separates GNU object sizes from SD option A reservations and checks the isolated controller stack. The stock task budget remains unknown.
```
