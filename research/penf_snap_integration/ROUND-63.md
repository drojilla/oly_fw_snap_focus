# Round 63 · Stock entry points for the round 60 external names

**1 resolved, 13 candidates, 9 not found.** Of the 23 names that the
[round 60 adapters](ROUND-60.md) leave undefined, only the observed
file client has a complete static contract on stock PEN-F 3101. The
adapter now links its one call site to `0x60ab6162`. The other 22 names
keep 51 unbound call sites. The layout still uses 5,216 measured bytes
and 1,608 estimated bytes. **The margin is not proven.**

Scope is Olympus PEN-F E122 stock 3.1 build 3101, main block SHA-256
`a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4`
at CPU base `0x60021020`. This round is static analysis only. The
[symbol probe](code_space/symbols.py) decodes bounded windows with the
pinned GNU objdump. It counts raw CALL, CALLS and JMP encodings and
32-bit literals. No stock instruction ran, and no camera, card, image
or physical test was involved. Boot, update, calibration and HSL paths
are unchanged.

## Method

For every entry and examined address the [saved record](code_space/symbols.json)
keeps the window, its SHA-256, the decoded instruction count, every return
frame, the direct callees, the absolute memory operands, the raw transfer
census and the 32-bit literal count. The window sweeps linearly from the
entry to the first return at or beyond every forward branch target, up
to 4,096 bytes. A raw caller counts as confirmed only when decoding from
64 and from 128 bytes before it yields a transfer to the entry at exactly
that address. The probe confirms every caller of a proposed resolution
and the first four callers of any other entry.

A name is **resolved** only if all of the following hold. Every direct
user is a CALL with one frame, all callers are confirmed, no literal
pointer refers to the entry and every return uses the frame that the
adapter encodes. The study must also document the arguments, result,
preserved and clobbered registers, stack use and the hardware boundary.
The [check](code_space/symbols.py) fails closed and its [tests](code_space/test_symbols.py)
remove each witness in turn. A **candidate** has a stock entry that does
part of the job, plus a stated confirmation step. A **not found** name
lists what was examined. Both stay external.

## Outcome per name

Frames are the MN10300 CALL register list and stack allocation. Every
unresolved adapter site still encodes the round 60 placeholder
`[d2,d3,a2,a3],20`. Every candidate entry uses a different frame or
argument shape, so none can be linked as written.

| Name | Outcome | Stock address | Static evidence |
| --- | --- | --- | --- |
| `file_client_60ab6162` | Resolved | `0x60ab6162` | Three confirmed CALLs at `0x60b4b2ec`, `0x60b52517` and `0x60b733a2`, all `[d2,d3,a2,a3],32`. Both returns use that frame. No literal pointer. Window `0x60ab6162..0x60ab6207` |
| `need_mount_snapshot` | Candidate | `0x60160fb1` | 155 CALLs, `[d2],8`. Channel in d0. Returns a live descriptor pointer (`0xa1c40090` or `0xa1c492d4`) or null, not a coherent 16-byte copy |
| `need_ui_tick` | Candidate | `0x60022ee7`, `0x60022eef` | 397 CALLs, `[],4`. Returns `0x3fffffff` minus MMIO `0x98900074`. Frequency and wrap unknown |
| `need_idle_worker` | Not found | — | File gate `0x6059a278` and task classification `0x6059c8db` test the current task and an unconfirmed input, not worker idleness |
| `need_copy_and_eof` | Candidate | `0x60599715`, `0x60599595`, `0x6059959e` | Handle read, open and close. 33, 51 and 67 CALLs with frames `[d2,d3,a2,a3],24`, `[],4` and `[d2,a2,a3],16`. Copy count and EOF are unproven |
| `need_lock_and_snapshot` | Candidate | `0x60086c0b` | 530 CALLs, `[d2],8`. Returns a token and reads `0x8ff003fc`. No input snapshot or cross-core exclusion |
| `need_ordered_dispatch` | Not found | — | Queue send `0x60069429` and synchronous request `0x6006d323` need a queue and a receiving task. Snap has neither |
| `need_withdraw_and_forget` | Not found | — | A Snap-side rule in the [AFL specification](afl_assignments/SPEC.md). No stock address is tied to it |
| `need_unlock` | Candidate | `0x60086c54` | 549 CALLs, `[d2],8`. Takes the token from the save. The adapter keeps no token yet |
| `need_serial_owner` | Not found | — | Queue `0x60170610` and submission `0x60180e67` arbitrate internally. Neither grants ownership to a caller |
| `need_fresh_query` | Candidate | `0x60180505` | One CALL from deferred work, `[a2],8`. Builds D1/AD into the static block `0x6184e3b8`. Freshness after A3 is unproven |
| `need_independent_stop` | Not found | — | Stop-check loops `0x6046d52c` and `0x6046db56` do not qualify an A3 stop ([SF-008](../penf_snap_focus/SF-008.md)) |
| `need_position_request` | Candidate | `0x6017bb6f` | Three CALLs, `[a2],16`. Takes a request object and blocks in the kernel wait `0x60069138`. Reaches lens packet programming |
| `need_cancel_or_drain` | Not found | — | Timer cancel `0x60087433`, busy clear `0x6017d43c` and cancellation path `0x60180410` give no terminal callback |
| `need_press_owner` | Not found | — | Registry writer `0x60ba5562` and release match `0x60ba55e8` both change the held-key registry |
| `need_lock_transition` | Candidate | `0x60737728`, `0x60737115` | AEL and AFL setters reached only through the receiver table, `[d2,a2],24`. Owner policy limits their use |
| `need_reconcile` | Candidate | `0x607375fc` | AEL level getter in the receiver table, `[d2,a2],16`. No AFL or FOCUS_CLEAR counterpart |
| `need_photo_and_assignment` | Candidate | `0x60b961b6`, `0x607359ef` | 43 CALLs to the key-to-action lookup, `[d2,d3],12`, and a table-only setting getter. Photo mode is unproven |
| `need_selection_event` | Not found | — | Raw delivery `0x600424dc` and the application callback `0x60bb6521` carry stock events only |
| `need_live_panel` | Candidate | `0x60b9739d`, `0x60cb83e5` | Output classifier (69 CALLs, `[d2],8`) and panel choice (one CALL, `[d2,d3,a2,a3],72`). Neither proves a drawable live view |
| `need_draw_view` | Candidate | `0x60bc1fbf` | 11 CALLs, `[d2,d3,a2,a3],252`. Needs a 684-byte context and ends in raster submission |
| `need_hide_view` | Candidate | `0x60bb9af0` | 286 table literals, no direct CALL, `[d2,a2,a3],56`. Never executed |
| `need_observation` | Not found | — | The target is Snap code. The 30 landmarks are hook sites, not callees |

Each row cites its earlier studies in the saved record. The main
sources are [SF-006](../penf_snap_focus/SF-006.md), [SF-007](../penf_snap_focus/SF-007.md),
[SF-008](../penf_snap_focus/SF-008.md), [the SD loading study](../penf_snap_focus/calibration_loading/README.md),
[external leads](../penf_snap_focus/EXTERNAL-EVIDENCE.md),
[rendering](../penf_snap_focus/RENDERING.md), [Fn entry](../penf_snap_focus/menu_trace/FN-ENTRY.md),
[AFL assignments](afl_assignments/README.md) and [boundaries](BOUNDARIES.md).
The string census records 15 searched fragments, for example
`chk_lens_stop` with 4 matches and `DFS_E_DETECTED_EOF` with one.

### The resolved file client

**Static.** On entry, a0 holds a NUL-terminated directory and 8.3 name.
a1 is the destination buffer. d0 is the drive number as a zero-extended
halfword. d1 points to the 32-bit requested count. The result in d0 is a
status halfword. Status zero writes the reported count back through d1.
Bit 0 of the gate result returns `0x1301` without a request. The RET
restores d2, d3, a2 and a3. d0, d1, a0, a1, MDR and the flags are not
preserved. The frame takes 32 bytes, including 16 for saved registers.
The deepest direct callee frame is 72 bytes at `0x6006d323`. Nested
kernel depth is unknown. The window reads the halfword at `0x600410de`
and the word at `0x61606e58`.

**Stop.** The client sends queue 34, command `0x72` to the file task
through `0x6006d323`. The probe stops there. Card access, transfer,
EOF and blocking time are not modeled. The [file fixture](../penf_snap_focus/calibration_loading/sd_reader.py)
remains the modeled evidence for the request shape.

**Still open.** Stock callers load d0 from halfword +10044 of a service
object. No direct 16-bit store to that offset was found. The adapter's
drive zero rests on the file fixture. The reported count is metadata.
`need_idle_worker` and `need_copy_and_eof` still guard the call.

## Link and bytes

The [link probe](code_space/native_adapters.py) reads the resolution
from the saved record. Its scripts define the absolute name, and the
adapter object must encode the stock frame `f0 20`. The partial link
now leaves 22 names undefined. A separate final link lets GNU ld apply
the relocation. GNU ld writes a zero target for the 51 unbound sites in
that link only, so the probe reads the bound site and section ends and
nothing else. The site must match the relocation offset in the partial
link and decode as `dd`, the signed displacement and `f0 20`.

| BIN lenses | Bound site | Encoding |
| ---: | --- | --- |
| 1 | `0x601cacfa` | `dd 68 b4 8e 00 f0 20` |
| 2 | `0x601cad26` | `dd 3c b4 8e 00 f0 20` |
| 3 | `0x601cad52` | `dd 10 b4 8e 00 f0 20` |
| 4 | `0x601cad7e` | `dd e4 b3 8e 00 f0 20` |

The CALL stays seven bytes, so no section changes size. All 9,029
replayed simulator calls, mapped regions and decision records equal
round 60 byte for byte. A [test](code_space/test_lens_layouts.py) pins
their round 60 digests for every lens count.
For the two-lens layout the figures are those of round 60.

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

That leaves 5,216 measured bytes, 1,608 estimated bytes and 408 bytes
overall. The one-, three- and four-lens layouts are also unchanged.

**The margin is not proven.** The 1,608 bytes are planning allowances,
not measurements. The 22 unbound services remain unpriced. Each candidate
would need its own frame and argument marshalling. Examples are a token
for the lock pair, a request object for `0x6017bb6f`, a deadline test for
the counter and a drawing context for the formatter. Neither the
150–300 displaced bytes at observation sites nor register replay and
rejoin are measured. No stack, RAM or task context is qualified.
Zero bytes are qualified for placement.

## Reproduction

Use Python 3.12, the [decoded stock inputs](../../REPRODUCING.md) and
the pinned GNU tools from binutils-gdb
`87ffb882e0f4d73401a0746177ffabb8e8bbe4ac`. The probe prints no
listing. To read a window locally, use the existing disassembly tool.

```sh
lab=research/penf_snap_integration
space="$lab/code_space"
build=toolchains/mn103-binutils-build
python3 -B -S "$space/symbols.py" --build "$build" --compare
python3 -B -S "$space/native_adapters.py" --build "$build" --compare
python3 -B -S "$space/lens_layouts.py" --compare
python3 -B -S "$space/native_sizes.py" --build "$build" --compare
python3 -B -S "$space/test_symbols.py" -v
python3 -B tools/ci_offline.py code_space
python3 -B tools/ci_offline.py published_counts
python3 -B tools/ci_offline.py
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B "$lab/verify.py"
# One window, printed locally only
python3 -B tools/penf_disasm.py --objdump "$build/binutils/objdump" \
  --refs 0x60ab6162 --start 0x60ab6162 --stop 0x60ab6207
```

To regenerate, run the symbol probe without `--compare` and save
`symbols.json`. Then follow the [round 60 order](ROUND-60.md#reproduction)
from `native_adapters.json` onward and update both pins.

## Verification

Round 63b reapplies `aeb880a` on round 60b, `9b01342747106c3463079a0d5ab581b8a6f0afd4`,
on top of round 62. The symbol record matches byte for byte. The adapter
evidence, lens layouts and GNU sizes changed only in source, study and
input hashes. The figures below come from the original run on `e11ca99`.

The full offline suite ran 22 steps and 877 tests counting repeated
suites. Of these, 876 passed and the GNU readiness case was skipped in
offline mode. The separate integration run of `verify.py` passed 262
tests with the same skip. The link checker verified 3,216 local links,
including 1,268 fragments, in 123 Markdown files.

| Check | Result |
| --- | --- |
| Symbol probe | Classification matches byte for byte. 20 entry and 15 examined windows, no stock instruction run |
| Native adapters | Objects, the bound and measured links and all differential results match byte for byte |
| Lens layouts and native sizes | Match byte for byte after the two pin updates |
| GNU binutils ELF check | Passed. The four-lens reserved link fails only its section 1 assertion |
| Code space | 12 study tests, 17 layout, size and adapter tests and 8 symbol tests passed |
| Focus | 313 main tests and the additional offline checks passed |
| Controller and preview | 685 scenarios, 9,262 events, 148 frames, 296 LCD/EVF views |
| Published counts | Match discovery, the integration record and this report |

## SHA-256 pins

| Input or evidence | SHA-256 |
| --- | --- |
| Stock container | `77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c` |
| Main 0100 | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| GNU objdump | `d484706475c1293874fde767b0cd5fa9a7bc2e1e5847f2ce324a2f34541dd289` |
| File client window | `2d521cca8b71695e3182845c695bec4c49409ed7705ad454ddeca7b62f1751d3` |
| Symbol record | `219b5950f188af4931367c8236ad64646e2a1989ff0f431381720b252baaeb75` |
| Native adapter evidence | `98d32d6ae923975126f5f038338765a907e788ce776969d5ec92ac886c638ee8` |
| Lens layouts | `579765c7469d5e4f099cc8aafef5004c2f7cfc54a9f35cda7e90556f7069e6de` |
| Controller and literal evidence | `af898367822aefdf0e995558666f0c39406e6e8500d3b5a45f766219e7a14286` |
