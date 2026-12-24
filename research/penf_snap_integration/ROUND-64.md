# Round 64 · Measure the Snap-owned fixes and keep the external names external

**1 resolved, 13 candidates, 9 not found.** Round 64 does not resolve a
new external name. It makes the Snap presentation notice paint read-only
in native code, gives the reader its own staging buffer, extends the
stock symbol scan to short tail branches, proves the file client zero-
extends its status, and corrects the offline check count. The 22
undefined names from [round 60](ROUND-60.md) keep their 51 unbound call
sites. Writing the read-only paint and the staging helper turns planning
allowance into measured bytes: the two-lens layout now holds 5,272
measured bytes and 1,568 estimated bytes, up 56 measured and down 40
estimated. **The margin is still not proven, and it narrowed from +408
to +392 bytes overall** because the read-only notice paint measures 16
bytes over its round 60 allowance.

Scope is Olympus PEN-F E122 stock 3.1 build 3101, main block SHA-256
`a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4`
at CPU base `0x60021020`. This round mixes static analysis with modeled
native execution in the pinned GNU simulator. No stock instruction ran
on hardware, and no camera, card, image or physical test was involved.
Boot, update, calibration and HSL paths are unchanged.

## What this round changes

Round 63 left two defects in the Snap-owned native code and three gaps
in the static tooling. Round 64 closes all five. None of them binds a
new external service; they change Snap's own routines, the measurement
scripts and one document.

| Item | Area | Kind | Effect on bytes |
| --- | --- | --- | --- |
| Read-only notice paint | `presentation.s` `notice`, section 3 | Native code | +41 text, +40 measured in section 3 |
| Reader staging buffer | `adapters.s` `request_snapshot`/`stage`, section 1 | Native code | +17 text, +16 measured in section 1 |
| Short tail-branch scan | `symbols.py` `scan`/`static` | Static tool | None; 0 short branches target a studied entry |
| Status zero-extension | `symbols.py` file client `result` | Static proof | None; the 32-bit compare stays exact |
| Offline check count | `OFFLINE_CHECKS.md`, `check_snap_counts.py` | Document | None |

### Read-only notice paint

Since round 62 the Python `Notice.paint` has been a read-only read of
the current frame: it never advances the UI clock. The native `notice`
routine still committed the UI tick on a paint, because operation 0 fell
through into the tick-advancing block. Round 64 splits the two. Operation
0 now runs its own visibility block that reads the generation guard, the
asset pointer and the `[last, start+1000)` window and returns the asset
or zero, writing nothing and cancelling nothing. Operation 3 still
reports an invalid clock, and the tick-advancing block keeps operations
1 and 2.

The differential oracle returns to a plain observe-and-paint: the round
62 compensation that advanced the model clock after a native paint is
removed, because the native paint no longer advances it. A new
differential case paints the same frame repeatedly without a tick and
confirms the native read and the model stay equal and unchanged across
the repeats. The eleven-operation notice sequence still issues the same
number of replay calls.

The read-only block is 41 bytes of new text. The notice unit now
measures 208 aligned bytes against a round 60 planning allowance of 192,
so its estimate falls to zero and section 3's margin after estimates
drops from +120 to +104 bytes. The notice is 16 bytes larger than the
round 60 estimate assumed; the layout still fits with a positive margin.

### Reader staging buffer

`request_snapshot` passed `(28,a3)` as the file client's destination but
never set it, and `checked_read` zeroes `(28,a1)` whenever it ignores a
file. A reused snapshot therefore reached the file client with a null
destination, which the client would fill up to 512 bytes from address
zero. Round 64 adds a `stage` helper that returns the caller-owned
staging sector at `a0 + 80`, and `request_snapshot` calls it to set the
destination on every request before it loads the length and the handle.
The caller's snapshot is the 80-byte header followed by the 512-byte
staging sector, so the destination is always inside the caller's own
storage. A new differential case runs `stage` over a null, a mid-range
and an all-ones prior destination and checks it writes `CONTEXT + 80`
each time.

The helper and the rewired bridge add 17 bytes of reader text and move
the bound file client site 17 bytes later in section 1. Section 1's
measured margin drops from +616 to +600 bytes for two lenses; its margin
after estimates is unchanged at +48.

### Short tail-branch scan

The stock symbol scan found only CALL, CALLS and JMP d16/d32 transfers.
It missed the MN10300 short branch forms `bra`/`Bcc` with an 8-bit
displacement (opcodes `0xC0`–`0xCA`), so a short tail branch into a
studied entry would have gone uncounted. Round 64 adds the one-byte short
form to the scan, confirms each hit from 64 and 128 bytes back with the
pinned objdump, and records the confirmed short branches per entry. The
scan finds no short branch that targets any resolved or examined entry,
so no resolution changes. The saved record now carries an empty
`short_branches` list for every entry.

### Status zero-extension

The stock file client returns a status halfword in d0, the adapter
stores the whole d0 and `checked_read` compares 32 bits. Round 64
inspects the epilogue of `0x60ab6162` statically: the normal return
applies an unsigned halfword extension to the status before the RET, and
the gate return loads `0x1301`, which is below `0x8000`, so the upper
half is proven zero on both paths. The adapter's 32-bit compare of the
stored status is therefore exact, and no code changes.

### Offline check count

`OFFLINE_CHECKS.md` described "15 lens layout, native size and adapter
tests (131 tests counting each suite once)". The code space has 17
`test_lens_layouts.py` tests and 8 `test_symbols.py` tests, 25 together,
and the table of per-suite counts sums to 141. The sentence now reads 25
and 141, and `check_snap_counts.py` discovers both suites and sums the
table so the two figures stay honest.

## Outcome per name

Frames are the MN10300 CALL register list and stack allocation. The
outcomes are unchanged from [round 63](ROUND-63.md): every unresolved
adapter site still encodes the round 60 placeholder `[d2,d3,a2,a3],20`,
and no candidate was rewritten to its documented frame this round. Round
64 only revises the resolved file client's documented result and records
that no short branch reaches any studied entry.

| Name | Outcome | Stock address | Static evidence |
| --- | --- | --- | --- |
| `file_client_60ab6162` | Resolved | `0x60ab6162` | Three confirmed CALLs, all `[d2,d3,a2,a3],32`. Both returns use that frame and zero-extend the status halfword. No literal pointer. Window `0x60ab6162..0x60ab6207` |
| `need_mount_snapshot` | Candidate | `0x60160fb1` | 155 CALLs, `[d2],8`. Channel in d0. Returns a live descriptor pointer or null, not a coherent 16-byte copy |
| `need_ui_tick` | Candidate | `0x60022ee7`, `0x60022eef` | 397 CALLs, `[],4`. Returns `0x3fffffff` minus MMIO `0x98900074`. Frequency and wrap unknown |
| `need_idle_worker` | Not found | — | File gate `0x6059a278` and task classification `0x6059c8db` test the current task and an unconfirmed input, not worker idleness |
| `need_copy_and_eof` | Candidate | `0x60599715`, `0x60599595`, `0x6059959e` | Handle read, open and close. Frames `[d2,d3,a2,a3],24`, `[],4` and `[d2,a2,a3],16`. Copy count and EOF are unproven |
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

The string census records 15 searched fragments, for example
`chk_lens_stop` with 4 matches and `DFS_E_DETECTED_EOF` with one. Each
row cites its earlier studies in the [saved record](code_space/symbols.json).

## Link and bytes

The [link probe](code_space/native_adapters.py) still reads the single
resolution from the saved record and leaves the 22 external names
undefined, so the partial link keeps 51 unbound call sites and the final
link binds only the file client. The staging helper moves the bound site
17 bytes later; the CALL stays seven bytes, so no section changes size
from the binding itself.

| BIN lenses | Bound site | Encoding |
| ---: | --- | --- |
| 1 | `0x601cad0b` | `dd 57 b4 8e 00 f0 20` |
| 2 | `0x601cad37` | `dd 2b b4 8e 00 f0 20` |
| 3 | `0x601cad63` | `dd ff b3 8e 00 f0 20` |
| 4 | `0x601cad8f` | `dd d3 b3 8e 00 f0 20` |

The replay now issues 9,032 simulator calls across 393,206 distinct
pairs, three calls more than round 63, from the new `stage` differential.
Every other replayed routine, mapped region and decision record equals
round 63 byte for byte; a [test](code_space/test_lens_layouts.py) pins
the round 64 digests for every lens count.

For the two-lens layout:

| Section | Capacity | Measured | Remaining estimate | Measured margin | Margin with estimates |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 1,392 | 792 | 552 | +600 | +48 |
| 2 | 848 | 384 | 412 | +464 | +52 |
| 3 | 1,296 | 1,024 | 168 | +272 | +104 |
| 4 | 272 | 96 | 144 | +176 | +32 |
| 5 | 1,248 | 956 | 276 | +292 | +16 |
| 6 | 288 | 192 | 16 | +96 | +80 |
| 8 | 1,888 | 1,828 | 0 | +60 | +60 |
| Total | 7,232 | 5,272 | 1,568 | +1,960 | +392 |

That leaves 5,272 measured bytes, 1,568 estimated bytes and +392 bytes
overall, with +600 bytes free in section 1 and +48 bytes after estimates
in that section. Sections 1 and 3 absorb the round 64 code; every other
section equals round 63.

For the one-lens layout the only difference from two lenses is section 1,
which has 44 fewer bytes of table: 5,228 measured bytes, 1,568 estimated,
+2,004 measured margin and +436 bytes overall, with section 1 at +644
measured and +92 after estimates. The three- and four-lens layouts add 44
and 88 bytes of table to section 1, giving +348 and +304 bytes overall;
the four-lens reserved link still fails only its section 1 assertion.

**The margin is still not proven.** The 1,568 bytes are planning
allowances, not measurements, and the 22 external services remain
unpriced. Round 64 converts 56 bytes of allowance into measured Snap code
and, in doing so, shows the read-only notice paint is 16 bytes larger
than its round 60 estimate, which narrows the overall margin from +408 to
+392. Every candidate would still need its own frame and argument
marshalling, and the displaced bytes at the observation sites, register
replay and rejoin, stack, RAM and task context are still unmeasured. Zero
bytes are qualified for placement.

## Reproduction

Use Python 3.12, the [decoded stock inputs](../../REPRODUCING.md) and
the pinned GNU tools from binutils-gdb
`87ffb882e0f4d73401a0746177ffabb8e8bbe4ac`. The probes print no listing.

```sh
lab=research/penf_snap_integration
space="$lab/code_space"
build=toolchains/mn103-binutils-build
python3 -B -S "$space/symbols.py" --build "$build" --compare
python3 -B -S "$space/native_adapters.py" --build "$build" --compare
python3 -B -S "$space/lens_layouts.py" --compare
python3 -B -S "$space/native_sizes.py" --build "$build" --compare
python3 -B -S "$space/test_lens_layouts.py" -v
python3 -B -S "$space/test_symbols.py" -v
python3 -B tools/ci_offline.py
python3 -B "$lab/verify.py"
python3 -B "$lab/test_records.py" --native
```

To regenerate, run the symbol probe without `--compare` and save
`symbols.json`, then follow the [round 60 order](ROUND-60.md#reproduction)
from `native_adapters.json` onward, updating the lens-layout pin in
`research/penf_snap_focus/calibration_loading/lens_table.py` and the
native-size evidence.

## Verification

Round 64 branches from round 63, `61fedb9b557af75c50efec1c90173a2685850d4e`.
The symbol record changes only in the file client result, the empty
short-branch lists and the source and input hashes. The adapter evidence,
lens layouts and GNU sizes change only where the notice, the reader and
the regenerated pins require.

| Check | Result |
| --- | --- |
| Symbol probe | Classification matches byte for byte. 20 entry and 15 examined windows, no stock instruction run |
| Native adapters | Objects, the bound and measured links and all differential results match byte for byte |
| Lens layouts and native sizes | Match byte for byte after the layout and native-size pin updates |
| GNU binutils ELF check | Passed. The four-lens reserved link fails only its section 1 assertion |
| Code space | Study, 17 layout, size and adapter tests and 8 symbol tests passed |
| Record replay | Native decision records replay byte for byte |
| Published counts | Match discovery, the integration record and this report |

## SHA-256 pins

| Input or evidence | SHA-256 |
| --- | --- |
| Stock container | `77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c` |
| Main 0100 | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| GNU objdump | `d484706475c1293874fde767b0cd5fa9a7bc2e1e5847f2ce324a2f34541dd289` |
| File client window | `2d521cca8b71695e3182845c695bec4c49409ed7705ad454ddeca7b62f1751d3` |
| Symbol record | `4732807421480486678c68e7a3983fc44b76e21ffb966ac9764fb77cd337850e` |
| Native adapter evidence | `5267d02cae386f1fa48222aa31a9a1e4ff7895c9a4a531a5b54b75dc4766a6f4` |
| Lens layouts | `f68418e8d22898057ef4e62d832ba1ac0f7ccdeb48bbf957ae868b44bf705066` |
| Controller and literal evidence | `6c8faade0429d67e4383f04f4a10bbf616a3841ac4922ee9d3a51fa1cb8eed31` |
