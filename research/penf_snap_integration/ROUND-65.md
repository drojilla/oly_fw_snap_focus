# Round 65 · Triage the nine not-found adapter names and measure the writable ones

**1 resolved, 13 candidates, 9 not found. Of the nine, 2 are Snap-side
logic and 7 are blocked.** Round 65 separates the nine
[round 63](ROUND-63.md) not-found names into those that are purely
Snap's own logic, needing no undocumented stock entry and no lens motion,
and those that are genuinely blocked by a missing stock service or by
lens transport, motion or physical qualification. Only `need_withdraw_and_forget`
and `need_observation` are Snap-side. The other seven are blocked.

**No new bytes were converted to measured this round, and the margin did
not move.** It stays at the [round 64](ROUND-64.md) figures: for two
lenses 5,272 measured bytes, 1,568 estimated and **+392 bytes overall**;
for one lens 5,228 measured, 1,568 estimated and **+436 overall**. **The
margin is still not proven** while any estimate or group-B name remains.
The two Snap-side names are classified writable but were not measured:
unlike the round 64 notice paint and reader staging, which refined
routines that already had a closed packed-state contract and a Python
model (`notice`/`Notice.paint` and `stage`), neither Snap-side name yet
has a closed, differential-testable contract. Measuring them faithfully
needs that contract defined first; a shortcut model would invent a
contract, which fail-closed and the no-invent rule forbid. The precise
contract each one needs is stated below.

Scope is Olympus PEN-F E122 stock 3.1 build 3101, main block SHA-256
`a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4`
at CPU base `0x60021020`. This round is static classification only. No
stock instruction ran, and no camera, card, image or physical test was
involved. Boot, update, calibration and HSL paths are unchanged. The
[symbols record](code_space/symbols.json) is unchanged: all nine stay
`not found` because none has a stock entry, independent of whether Snap
can supply the logic itself.

## Method

The triage asks one question per name: does the job need an undocumented
stock entry, or any lens transport, motion or physical behaviour? If
neither, the job is Snap's own logic and is **group A, writable now**. If
either, it is **group B, blocked**, and the row states exactly what is
missing and what would unblock it. The evidence is the
[round 63](ROUND-63.md) and [round 64](ROUND-64.md) static studies, the
adapter call sites in [adapters.s](code_space/adapters.s), and the Python
models (`Locks`, `LockInputs`, `Body`, the lock oracle and the isolated
controller). No stock address or API is invented to move a name from B to
A. "Not found" in the [symbols record](code_space/symbols.json) means no
stock entry was located; it does not by itself decide A versus B.

## Triage of the nine

| Name | Group | Call site | Reason | What would unblock it |
| --- | --- | --- | --- | --- |
| `need_withdraw_and_forget` | **A — Snap-side** | `serialized` reject edge | A Snap-owned AFL withdrawal rule over Snap's own selection, held-key and notice state ([AFL spec](afl_assignments/SPEC.md)). No stock entry, no lens motion. | Already Snap-side. To **measure** it, define a closed packed-state contract and model for the guard-level withdraw (see below). |
| `need_observation` | **A — Snap-side** | 30 `observe_*` trampolines | Snap's own hook body. The 30 landmarks are hook sites, not stock callees. No stock entry, no lens motion. | Already Snap-side. To **measure** it, define the closed id-to-event contract and model for the observation sink (see below). |
| `need_idle_worker` | B — blocked | `request_snapshot` gate | Needs a stock query for photo/file **worker idleness**. The located gate `0x6059a278` and classifier `0x6059c8db` test the current task and an unconfirmed input, not worker idleness. Idleness is a property of the stock subsystem Snap dispatches into, not of Snap. | A located, confirmed stock quiescence/idle contract for the file or photo worker. |
| `need_ordered_dispatch` | B — blocked | `serialized` after accept | Needs a stock **queue and a receiving task** to run the accepted work in order. Queue send `0x60069429` and synchronous request `0x6006d323` both require a receiving task; Snap has neither. | The stock dispatch/queue contract qualified with a receiving task that executes Snap's accepted work. |
| `need_serial_owner` | B — blocked | `drive` gate | Needs exclusive ownership of the stock **serial lens transport**, which stock arbitrates internally (queue `0x60170610`, submission `0x60180e67`) and does not grant to a caller. Gates lens motion. | A stock transport-ownership grant plus phase-3 lens-transport access. |
| `need_independent_stop` | B — blocked | `drive` wait | Depends on a **physical A3 stop** that the located stop-check loops `0x6046d52c`/`0x6046db56` do not qualify ([SF-008](../penf_snap_focus/SF-008.md)). Lens motion / physical. | Phase-3 A3 motion qualification on the camera. |
| `need_cancel_or_drain` | B — blocked | `drive` cancel | Needs a stock **terminal cancel/drain callback**. Timer cancel `0x60087433`, busy clear `0x6017d43c` and cancellation path `0x60180410` give no terminal callback. Lens-motion domain. | A located stock terminal drain/cancel callback plus phase-3 lens access. |
| `need_press_owner` | B — blocked | `route_lock` gate | The ownership value is Snap-derived, but it is **inseparable from the unbound stock AEL/AFL lock transition** (`need_lock_transition`, a candidate) and the stock-coupled deliver oracle. No closed Snap routine exists to measure in isolation; the located registry writer `0x60ba5562` and release match `0x60ba55e8` only change the stock held-key registry. | Bind `need_lock_transition`/`need_reconcile` (the AEL/AFL setters), closing the ownership-to-transition path. |
| `need_selection_event` | B — blocked | `select_input` after cycle | Needs a stock **event-delivery carrier** to notify consumers of a strip-selection change. Raw delivery `0x600424dc` and application callback `0x60bb6521` carry stock events only and cannot be injected. | A stock event-injection contract, or a qualified Snap display/observer path (itself still unbound). |

So the two Snap-side names are `need_withdraw_and_forget` and
`need_observation`. Seven are blocked: five by a missing stock service
(`need_idle_worker`, `need_ordered_dispatch`, `need_selection_event`,
`need_cancel_or_drain` in part, `need_press_owner`) and three by lens
transport, motion or physical qualification (`need_serial_owner`,
`need_independent_stop`, `need_cancel_or_drain`). `need_cancel_or_drain`
is blocked on both counts.

## Why the two Snap-side names were not measured this round

Round 64 measured its two pieces because each refined a routine that
**already had** a closed packed-state contract and a Python model: the
notice paint reworked operation 0 of the `notice` routine against
`Notice.paint` over the existing 20-byte notice state, and the reader
staging added the four-instruction `stage` helper with the trivial
`CONTEXT + 80` invariant. The conversion was mechanical: estimate to
measured over an existing contract.

Neither Snap-side name has such a contract yet.

* **`need_withdraw_and_forget`.** Its call sits in `serialized`, whose
  other three callees (`need_lock_and_snapshot`, `need_ordered_dispatch`,
  `need_unlock`) stay blocked, so `serialized` itself cannot be replayed.
  The withdrawal's faithful behaviour is `Locks.reject` plus
  `_withdraw_input` and the lock oracle's `withdraw`, which mutate state
  spread across `Locks` (held table, slot, latched, focus keys, notice,
  fault), `LockInputs` and `Body`. There is no single packed region and
  model the way `accept` has (`a0` clock, `a1` record, returning a bool
  and the clock). A closed, differential-testable `withdraw` routine does
  not exist; building one is new contract work, not an estimate-to-measured
  conversion.
* **`need_observation`.** The 30 trampolines are already measured as
  bridge text in the `local_1/2/4/5` units; only the shared external
  target is unmeasured. Its faithful behaviour is `Body.observe`, which
  closes editors, cancels the notice, advances the switch clock and runs
  `_sync_mode` around a controller event, spanning `Body`, `Locks` and
  controller state and depending on the still-blocked serialized dispatch.
  The trampoline's isolated job, observing a supplied live flag, has no
  non-trivial closed model to diff against; a bare observation latch would
  be an invented model, not the ground-truth `Body.observe`.

Forcing either into a measured routine would require inventing a
contract, which the no-invent and fail-closed rules forbid. The honest
result is the triage plus the concrete contract each one needs; the
measurement is the next step.

## Bytes and margins

No unit changed size, so the layout is identical to
[round 64](ROUND-64.md). The partial link still binds only the stock file
client and leaves the 22 external names, including the two Snap-side ones,
undefined across 51 unbound call sites.

For two lenses:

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

For one lens only section 1 differs, with 44 fewer table bytes: 748
measured, 552 estimated, +644 measured and +92 after estimates; the
totals are 5,228 measured, 1,568 estimated, +2,004 measured and **+436
overall**. The three- and four-lens layouts add 44 and 88 table bytes to
section 1, giving +348 and +304 overall; the four-lens reserved link
still fails only its section 1 assertion.

**The margin is still not proven.** The 1,568 bytes are planning
allowances, the 22 external services remain unpriced, and the two
Snap-side names stay external until their contracts are defined and
measured. Zero bytes are qualified for placement.

## Group-B names and what blocks each

| Name | Blocker |
| --- | --- |
| `need_idle_worker` | Missing stock worker-idleness query. |
| `need_ordered_dispatch` | Missing stock queue plus receiving task. |
| `need_serial_owner` | Stock serial-transport ownership not granted; lens transport (phase 3). |
| `need_independent_stop` | Physical A3 stop qualification (phase 3/4). |
| `need_cancel_or_drain` | Missing stock terminal drain callback; lens motion (phase 3). |
| `need_press_owner` | Inseparable from the unbound stock AEL/AFL lock transition. |
| `need_selection_event` | Stock event carriers cannot be injected. |

## Reproduction

Use Python 3.12, the [decoded stock inputs](../../REPRODUCING.md) and the
pinned GNU tools from binutils-gdb
`87ffb882e0f4d73401a0746177ffabb8e8bbe4ac`. The probes print no listing.
The commands reproduce the unchanged round 64 evidence.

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

Round 65 branches from round 64,
`4df6542` on `research/focus-engine`. No tracked evidence, pin, source or
test changed; this round adds only this report. The saved records match
round 64 byte for byte.

| Check | Result |
| --- | --- |
| Symbol probe `--compare` | Matches byte for byte |
| Native adapters `--compare` | Objects, bound and measured links and all differential results match byte for byte |
| Lens layouts `--compare` | Matches byte for byte |
| Native sizes `--compare` | Matches byte for byte |
| `tools/ci_offline.py` | 22 steps, exit 0; 2 skips (GNU readiness/native); links 3,365 including 1,282 fragments in 129 Markdown files |
| `verify.py` | 264 tests, OK, 2 skipped |
| `test_records.py --native` | 7 tests, OK |

## SHA-256 pins

Unchanged from [round 64](ROUND-64.md).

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
