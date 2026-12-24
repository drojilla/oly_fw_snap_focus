# Round 66 · Closed state contracts for the two Snap-side not-found pieces

**1 resolved, 13 candidates, 9 not found. This round defines the closed
state contract for each of the two Snap-side not-found names so a later
round can measure them honestly.** [Round 65](ROUND-65.md) separated the
nine [round 63](ROUND-63.md) not-found names into two Snap-side pieces
(`need_withdraw_and_forget`, `need_observation`) and seven blocked ones,
but neither Snap-side piece could be measured because neither had a
closed, differential-testable contract plus model the way the
[round 64](ROUND-64.md) notice paint and reader staging did. Round 66
writes those contracts from the **existing** Python models and the
stock evidence already in the repository. It invents no behaviour, no
address and no API.

**The two pieces are not symmetric.** `need_withdraw_and_forget` has a
genuine measurable core — `Locks.reject`, pure Snap lock-state logic with
no blocked external and no lens motion — which a later round can write in
MN10300 and diff against the Python model once a bounded packed encoding
of the held table is defined. `need_observation` has **no** non-trivial
measurable core: `Body.observe` is built around a controller event whose
dispatch is the still-blocked serialized dispatch, and everything it
writes is gated on the status that only that event produces. Its blocker
is named below; a bare observation latch would be an invented model,
which the no-invent and fail-closed rules forbid.

**No bytes were measured this round, and the margin did not move.** It
stays at the [round 64](ROUND-64.md) / [round 65](ROUND-65.md) figures:
for two lenses 5,272 measured bytes, 1,568 estimated and **+392 overall**;
for one lens 5,228 measured, 1,568 estimated and **+436 overall**. **The
margin is still not proven.** This is a specification round: no
`code_space` source, JSON, pin, margin table or test changed; the round
adds only this report, as [round 65](ROUND-65.md) did.

Scope is Olympus PEN-F E122 stock 3.1 build 3101, main block SHA-256
`a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` at
CPU base `0x60021020`. This round is static specification only. No stock
instruction ran, and no camera, card, image or physical test was
involved. Boot, update, calibration and HSL paths are unchanged. The
[symbols record](code_space/symbols.json) is unchanged: both names stay
`not found` because neither has a stock entry; defining a Snap-side
contract does not add one.

## Method

For each piece the contract is read off the **existing** Python models
and the symbolic bridge sites already in the repository, never invented:

* the native call site and its frame in [adapters.s](code_space/adapters.s);
* the faithful Python behaviour named in [round 65](ROUND-65.md)
  (`Locks.reject` / `_withdraw_input` / `Oracle.withdraw`; `Body.observe`);
* the state those functions read and write, field by field, in
  [snap_focus_locks.py](../penf_snap_focus/snap_focus_locks.py),
  [body.py](body.py) and [lock_oracle.py](lock_oracle.py);
* the differential-test shape already used for the measured guard
  routines `accept` and `resolve` in
  [adapter_cases.py](code_space/adapter_cases.py).

A part is in the **measurable core** only when it reads and writes Snap's
own packed state with no call to a blocked external and no lens
transport, motion or physical behaviour. Every part that depends on the
controller/oracle event dispatch — which travels through the serialized
dispatch whose other callees stay blocked — is listed as a blocked
remainder, not measured.

## Piece 1 — `need_withdraw_and_forget`

### Native site and frame

The call sits in [`serialized`](code_space/adapters.s) at the
`.Lreject_edge` label: `serialized` calls `need_lock_and_snapshot`, then
the measured `accept`, and when `accept` returns ≠ 1 it calls
`need_withdraw_and_forget` before `need_unlock`. The frame is the round 60
placeholder `[d2,d3,a2,a3],20` (the caller object in `a2`, the input
record in `a3`). `serialized`'s three other callees —
`need_lock_and_snapshot` (candidate `0x60086c0b`), `need_ordered_dispatch`
(not found) and `need_unlock` (candidate `0x60086c54`) — are all group B,
so `serialized` itself cannot be replayed.

### Faithful Python behaviour

The site is the whole body of `LockInputs._reject_input(key, binding,
edge)` in [snap_focus_locks.py](../penf_snap_focus/snap_focus_locks.py):
it runs `Locks.reject(key, binding, edge)` and then `_withdraw_input()`
(defined on `Body` in [body.py](body.py)), whose controller event drives
the lock oracle's `Oracle.withdraw` in [lock_oracle.py](lock_oracle.py).

### Closed state contract

`Locks.reject(key=None, binding=None, edge=None)` — pure Snap lock state:

| Reads | Writes |
| --- | --- |
| `held[key].binding` (when `binding is None` and `key` is an int in `held`) | `latched`, `slot` → `None` (when `slot is not None`, or `route ∈ POSSIBLE_EXPOSURE`) |
| `slot` (is-set test) | `focus_keys` += `key` via `mark_conflict` (when `key ∈ SOURCES`, `route ∈ POSSIBLE_FOCUS`, `edge == "down"`) |
| `binding.resolve(key)` → `route` (pure; the measured `resolve`) | `held` → cleared |
| `key ∈ SOURCES`, `edge == "down"` | `notice.cancel()` (`generation += 1` iff an asset was shown; `asset`/`owner`/`until` → `None`) |
| | `fault` → `True` |

It returns `Decision(withdraw=True)` unconditionally. `POSSIBLE_FOCUS` is
`("focus", "mixed", "split", "unknown")`; `POSSIBLE_EXPOSURE` is
`("hold", "toggle", "split", "mixed", "unknown")`. `Binding.resolve` is a
pure function already measured as the native `resolve` routine
([adapter_cases.py](code_space/adapter_cases.py) `check_controls`).

`_withdraw_input()` then runs, in order:

1. `close_editors()` — `draft`, `picker` → `None`. Pure Snap state.
2. `trace.send(Op.SWITCH, seq=None, value=2)` — **blocked.** A controller
   event; its dispatch is the serialized/oracle path, and it drives
   `Oracle.withdraw` (`focus_pending → True`, `cleared → False`,
   `draft → None`, `status → "unavailable"` unless `"off"`).
3. `if self.locks.conflicting: self.focus_takeover()` — **blocked.**
   `focus_takeover` is `observe(Op.AFL_ON)`, a second controller event.
4. `_sync_mode()` — **blocked read.** Reads `self.status` (oracle-derived)
   and, on a non-`pending`/`ready` status, cancels the notice; on an
   `off`/`REFUSALS` status with an active attempt, closes editors,
   restores `mode` from `previous` and clears `previous`.

### Ordering and invariants

`reject` must clear `slot`/`latched` **before** classifying the route
(an exposure route and a non-null slot both clear the pair), mark the
focus conflict **before** clearing `held`, and set `fault` last;
`notice.cancel()` bumps the generation only when an asset was live. The
whole site withdraws unconditionally (`Decision(withdraw=True)`): a reject
never infers ownership, never leaves a pending cleanup and never keeps a
remembered binding. The controller event (step 2) must run after the
lock-state mutation, so the oracle's `withdraw` observes the already
faulted lock state.

### Measurable core

**`Locks.reject` is the measurable core.** It reads and writes only
Snap's packed lock state — the held table, `slot`, the `latched`
tri-state, the `focus_keys` set, the `notice` (generation/asset/owner/
until), and `fault` — and composes the already-measured `resolve` for the
route. It calls no controller, no lens transport and no blocked external.

A later round can write it in MN10300 and diff it against `Locks.reject`
with the same harness that pins `accept` and `resolve`: pack a lock-state
block (the held table as bounded per-key records keyed over `CONTROLS`,
like `accept`'s per-key record; `slot`; the `latched` tri-state; a
`focus_keys` bitset over `SOURCES`; the `notice` fields; `fault`), plus
`key`, a packed `Binding` in the shape `resolve` already consumes, and an
`edge` code; run `reject`; and compare `(withdraw flag, mutated block)`
against the Python model built from the same block. Defining that bounded
held-table encoding is the new contract work round 65 flagged — it is not
an estimate-to-measured conversion over an existing packed region, which
is why round 64's mechanical method did not reach it.

### Blocked remainder

Steps 2–4 of `_withdraw_input` — the `SWITCH value=2` controller event,
the conditional `focus_takeover`/`AFL_ON`, the `_sync_mode` status read
and the `Oracle.withdraw` mutation — depend on the controller/oracle
dispatch reached through `serialized`, whose `need_lock_and_snapshot`,
`need_ordered_dispatch` and `need_unlock` callees stay group B. They
cannot be in the measured piece until that serialized dispatch is bound.

## Piece 2 — `need_observation`

### Native site and frame

The target is shared by 30 `observe_\id` trampolines in
[adapters.s](code_space/adapters.s) (`observer` macro, units
`local_1`/`local_2`/`local_4`/`local_5`, ids 1–30). Each trampoline is
`cmp 1,d0; bne 1f; mov \id,d0; call need_observation,[d2,d3,a2,a3],20`:
it observes a supplied live flag (`d0 == 1`) and calls the shared target
with the landmark id. The 30 trampolines are **already measured** as
bridge text; only the shared target `need_observation` is unmeasured.

### Faithful Python behaviour

The shared target is `Body.observe(op, input_sequence=..., **args)` in
[body.py](body.py).

### Closed state contract

| Reads / validates | Writes (all gated on status or controller result) |
| --- | --- |
| `op ∉ {START, ATTACH, SWITCH, LOST, SAFETY}` (else `ValueError`) | `trace.send(op, **args)` — **the controller event** |
| `_observation(input_sequence)` gate → `_atomic` → `locks.accept` (measured); explicit `None` fails closed | `notice.cancel()` on `Op.MOVEMENT`, or when a `ready` status became non-`ready` |
| `op ∈ MODE_INDICATIONS`, `op == Op.AFL_ON`, `op == Op.PHOTO`, `op == Op.FOCUS_CLEAR`, `op == Op.DISABLE`, `op == Op.SLEEP` | `switch_clock = key_clock` on `FOCUS_CLEAR` (and not `focus_pending`), or on `MODE_INDICATIONS`/`PHOTO` |
| `was_ready = (status == "ready")` — **oracle-derived** | `close_editors()` on `DISABLE`/`AFL_ON`/`MODE_INDICATIONS`/`PHOTO` |
| `locks.conflicting` (short-circuits `FOCUS_CLEAR`) | `SLEEP`: `_sleep_inputs()`, `_mount(None, None, {})`, `switch_clock = 0` |
| `trace.oracle.focus_pending` | `_sync_mode()` |

`MODE_INDICATIONS` is `(MODE_DIAL, BANK, MYSET, MOVIE, PLAYBACK, SLEEP)`.

### Ordering and invariants

`observe` validates the op, passes the ordered-input gate (an explicit
`None` sequence fails closed and returns without sending), snapshots
`was_ready` **before** the controller event, sends the event, then
applies each conditional write by comparing the post-event status with
`was_ready` (the `ready → not ready` notice cancel) or by reading the
post-event oracle (`focus_pending`, the `_sync_mode` status). The whole
body is organised around the single `trace.send`: the pre- and post-event
status are the inputs to every write.

### Measurable core — none; blocker named

**`need_observation` has no non-trivial measurable core without a blocked
external.** Every field `observe` writes is gated on the pre/post
`status`, and `status` is produced only by the controller event
`trace.send`, whose dispatch is the still-blocked serialized dispatch.
The trampoline's own isolated job — observe a supplied live flag — is
already measured as bridge text, so the unmeasured remainder reduces to
`Body.observe`, which is the controller event. `_observation` reuses the
already-measured `accept`, but that gate is shared across the model and
is not unique to observation; it leaves no standalone observation routine
to diff. Carving out the shared `_sync_mode` helper would misattribute a
general helper as the observation target and would still need a supplied
`status`, which only the controller produces.

**Blocker:** the controller-event sink — `Trace.send`'s dispatch into the
stock controller/oracle (the same blocked serialized dispatch). Until a
located, qualified stock controller entry binds that event (still group
B), `need_observation` cannot be measured faithfully. A bare observation
latch over the live flag would be an invented model, not the ground-truth
`Body.observe`, which the no-invent and fail-closed rules forbid.

## Bytes and margins

No unit changed size, so the layout is identical to
[round 64](ROUND-64.md) and [round 65](ROUND-65.md). The partial link
still binds only the stock file client and leaves the 22 external names,
including the two Snap-side ones, undefined across 51 unbound call sites.

For two lenses: 5,272 measured bytes, 1,568 estimated, **+392 overall**.
For one lens: 5,228 measured, 1,568 estimated, **+436 overall**. The
three- and four-lens layouts add 44 and 88 table bytes to section 1,
giving +348 and +304 overall; the four-lens reserved link still fails
only its section 1 assertion.

**The margin is still not proven.** The 1,568 bytes are planning
allowances, the 22 external services remain unpriced, and the two
Snap-side names stay external until their cores are written and measured.
Zero bytes are qualified for placement.

## What a later round must do

| Piece | Next step | Python model to match |
| --- | --- | --- |
| `need_withdraw_and_forget` | Define the bounded packed encoding of the held table and `focus_keys`, write the MN10300 `reject` core, diff it against the model with the `accept`/`resolve` harness. The `_withdraw_input` controller event stays external until the serialized dispatch is bound. | `Locks.reject` (core); `_withdraw_input` + `Oracle.withdraw` (blocked remainder) |
| `need_observation` | Blocked. Bind the stock controller-event sink first (group B); no honest measurement before then. | `Body.observe` |

## Reproduction

Use Python 3.12, the [decoded stock inputs](../../REPRODUCING.md) and the
pinned GNU tools from binutils-gdb
`87ffb882e0f4d73401a0746177ffabb8e8bbe4ac`. The probes print no listing.
The commands reproduce the unchanged round 64/65 evidence.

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

Round 66 branches from round 65, `8f33952` on `research/focus-engine`. No
tracked evidence, pin, source or test changed; this round adds only this
report. The saved records match round 65 byte for byte.

| Check | Result |
| --- | --- |
| Symbol probe `--compare` | Matches byte for byte |
| Native adapters `--compare` | Objects, bound and measured links and all differential results match byte for byte |
| Lens layouts `--compare` | Matches byte for byte |
| Native sizes `--compare` | Matches byte for byte |
| `tools/ci_offline.py` | Exit 0; published counts match; 3,371 local links including 1,282 fragments in 129 Markdown files (six links added by this report) |
| `verify.py` | 264 tests, OK, 2 skipped |
| `test_records.py --native` | 7 tests, OK |

## SHA-256 pins

Unchanged from [round 64](ROUND-64.md) and [round 65](ROUND-65.md).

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
