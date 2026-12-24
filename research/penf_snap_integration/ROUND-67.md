# Round 67 · `Locks.reject` stops: its lock-state layout is not implied by the model

**1 resolved, 13 candidates, 9 not found. This round attempted the
measurement [round 66](ROUND-66.md) scoped — write the MN10300 for the
`Locks.reject` core of `need_withdraw_and_forget` and diff it byte-equal
against the Python model — and stopped before measuring.** The
prerequisite round 66 flagged, a bounded packed encoding of the `held`
and `focus_keys` lock state that `Locks.reject` reads and writes, cannot
be pinned from the existing Python model and the encodings already used
by the measured pieces without inventing a packed state layout. The
no-invent and fail-closed rules forbid fabricating one to force a
measurement, so no bytes were written and none were measured.

**No bytes were measured this round, and the margin did not move.** It
stays at the [round 64](ROUND-64.md) / [round 65](ROUND-65.md) /
[round 66](ROUND-66.md) figures: for two lenses 5,272 measured bytes,
1,568 estimated and **+392 overall**; for one lens 5,228 measured, 1,568
estimated and **+436 overall**. **The margin is still not proven.** This
is a negative-result specification round: no `code_space` source, JSON,
pin, margin table or test changed; the round adds only this report, as
[round 65](ROUND-65.md) and [round 66](ROUND-66.md) did.

Scope is Olympus PEN-F E122 stock 3.1 build 3101, main block SHA-256
`a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` at
CPU base `0x60021020`. This round is static specification only. No stock
instruction ran, and no camera, card, image or physical test was
involved. Boot, update, calibration and HSL paths are unchanged. The
[symbols record](code_space/symbols.json) is unchanged: `need_withdraw_and_forget`
stays `not found`; no stock entry was added.

## What was required

A faithful byte-equal measurement of `Locks.reject` with the
[`accept`/`resolve` harness](code_space/adapter_cases.py) needs a packed,
mutable lock-state block that the native routine reads and writes, built
so the Python model can produce the same block from the same inputs. The
model is the whole body of `Locks.reject(key, binding, edge)` in
[snap_focus_locks.py](../penf_snap_focus/snap_focus_locks.py):

| Reads | Writes |
| --- | --- |
| `held[key].binding` (when `binding is None` and `key` is an int in `held`) | `latched`, `slot` → `None` (when `slot is not None`, or `route ∈ POSSIBLE_EXPOSURE`) |
| `slot` (is-set test) | `focus_keys` += `key` (when `key ∈ SOURCES`, `route ∈ POSSIBLE_FOCUS`, `edge == "down"`) |
| `binding.resolve(key)` → `route` (the measured `resolve`) | `held` → cleared |
| `notice.asset` (inside `cancel`) | `notice.cancel()`; `fault` → `True` |

It returns `Decision(withdraw=True)` unconditionally. In the real
firmware the native caller is the `.Lreject_edge` site in
[`serialized`](code_space/adapters.s), which passes **no** binding, so
the `held[key].binding` read is the primary path, not an edge case.

## Why the encoding cannot be pinned without inventing

The block has six fields. Only one has an encoding already pinned by a
measured piece.

* **`notice` (5 words)** — pinned. The measured `notice` adapter in
  [presentation.s](code_space/presentation.s) already fixes the layout
  (generation, last tick, start tick, owner, asset pointer) and
  `notice.cancel()` reuses it unchanged. No invention here.
* **`fault` (bool)** — a single truth word; trivial but still needs a
  word position relative to the others.

The other four fields have **no** existing packed encoding anywhere in
the measured `code_space`, and the Python model (a dict, a set, an
int-or-`None`, a tri-valued bool) does not imply a byte layout for any of
them:

1. **`held` (`{key: Press}`)** — `reject` reads `held[key].binding` and
   then `held.clear()`. Packing it requires choosing a key→offset map
   over the ~35 `CONTROLS` keys, a per-key record width and field order
   (`Press` has six fields), how the per-key `Binding` is embedded or
   referenced (the eleven-field shape `resolve` consumes), and a
   present/absent sentinel. None of these is implied by the model or
   present in any measured region.
2. **`slot` (`None` or a key int)** — needs a word plus a chosen
   `None` sentinel. Not pinned anywhere.
3. **`latched` (tri-state `False` / `None` / `True`)** — needs a chosen
   three-value encoding. Not pinned anywhere.
4. **`focus_keys` (`set` of raw key ids)** — a "bitset over `SOURCES`"
   requires a chosen key→bit ordering and word position. The model
   stores raw ids and `mark_conflict(key)` adds a raw id; the id→bit
   mapping is a free choice, not a derivation.

The [`accept`](code_space/adapters.s) adapter does not supply any of
this. It keeps no persistent held table: it takes the prior press's
generation as a single scalar input word and writes only the input
clock. There is no measured region a `reject` block could reuse, so
defining offsets, widths, orderings and sentinels for fields 1–4 would
be inventing a packed state layout the model does not imply — exactly
what [AGENTS.md](../../AGENTS.md) (no invented addresses or APIs,
fail-closed) and this round's task forbid.

This confirms the [round 66](ROUND-66.md) prediction that the held-table
encoding "is not an estimate-to-measured conversion over an existing
packed region, which is why round 64's mechanical method did not reach
it." [Round 64](ROUND-64.md) converted estimate to measured only where a
packed region already existed (the notice paint reused the five-word
notice block; the reader staging reused the snapshot layout). `reject`
has no such region.

## Decision

**Stop. No measurement.** Fail closed: an invented layout would make the
byte count look proven while resting on a fabricated contract. The
`Locks.reject` core therefore stays external and unmeasured, together
with the already-blocked remainder of `need_withdraw_and_forget` (the
`SWITCH value=2` controller event, the conditional `focus_takeover` /
`AFL_ON`, the `_sync_mode` status read and `Oracle.withdraw`), which
round 66 listed as the blocked part.

## What a later round needs to unblock it

| Path | What it requires |
| --- | --- |
| Located stock lock state | A qualified stock lock-state structure (addresses, field offsets, widths) for the held table, `slot`, `latched` and the focus-warning set, so the packed encoding is read off firmware evidence, not chosen. Still group B until such an entry is located. |
| Recorded synthetic contract | An explicit, owner-approved synthetic layout decision, recorded as a contract the way the input encodings were, accepted as a modeling choice rather than a derivation. Not taken here: the task scoped a derivation, and no owner decision authorises inventing one. |

Until one of these holds, `Locks.reject` cannot be measured faithfully.

## Bytes and margins

No unit changed size, so the layout is identical to
[round 64](ROUND-64.md), [round 65](ROUND-65.md) and
[round 66](ROUND-66.md). The partial link still binds only the stock
file client and leaves the 22 external names, including the two Snap-side
ones, undefined across 51 unbound call sites.

For two lenses: 5,272 measured bytes, 1,568 estimated, **+392 overall**.
For one lens: 5,228 measured, 1,568 estimated, **+436 overall**. The
three- and four-lens layouts add 44 and 88 table bytes to section 1,
giving +348 and +304 overall; the four-lens reserved link still fails
only its section 1 assertion.

**The margin is still not proven.** The 1,568 bytes are planning
allowances, the 22 external services remain unpriced, and the two
Snap-side names stay external until their cores are written and measured.
Zero bytes are qualified for placement.

## Reproduction

Use Python 3.12, the [decoded stock inputs](../../REPRODUCING.md) and the
pinned GNU tools from binutils-gdb
`87ffb882e0f4d73401a0746177ffabb8e8bbe4ac`. The probes print no listing.
The commands reproduce the unchanged round 64/65/66 evidence.

```sh
lab=research/penf_snap_integration
space="$lab/code_space"
build=toolchains/mn103-binutils-build
python3 -B -S "$space/symbols.py" --build "$build" --compare
python3 -B -S "$space/native_adapters.py" --build "$build" --compare
python3 -B -S "$space/lens_layouts.py" --compare
python3 -B -S "$space/native_sizes.py" --build "$build" --compare
python3 -B tools/ci_offline.py
python3 -B "$lab/verify.py"
python3 -B "$lab/test_records.py" --native
```

## Verification

Round 67 branches from round 66, `bc3a7b6` on `research/focus-engine`. No
tracked evidence, pin, source or test changed; this round adds only this
report. The saved records match round 66 byte for byte.

| Check | Result |
| --- | --- |
| `verify.py` | 264 tests, OK, 2 skipped |
| `test_records.py --native` | 7 tests, OK |
| `tools/ci_offline.py` | Exit 0; published counts match |

## SHA-256 pins

Unchanged from [round 64](ROUND-64.md), [round 65](ROUND-65.md) and
[round 66](ROUND-66.md).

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
