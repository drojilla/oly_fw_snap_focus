# SF-014 · Isolated controller contract

This is an experimental ABI for software tests. It has no camera address,
event assignment, device interface or reserved storage. The native routine
is built in memory and runs on the repository's GNU MN10300 simulator.
No firmware region is mapped during controller execution.

## Call and records

[protocol.py](protocol.py) defines little-endian unsigned words in dataclass
order. [mn103.py](mn103.py) emits the fixed set of arithmetic, comparison,
branch, load, store and return instructions used by [native_controller.py](native_controller.py).
It accepts only forward jumps and derives field offsets from those records.
The output is 1,918 bytes regardless of the event. The
[manifest](integration-evidence.json) pins its SHA-256. No cross-assembler
installation or standalone executable is required.

| Register or memory | Contract |
| --- | --- |
| a0 | 92 writable bytes at synthetic `0x20000000`. Initially all zero. |
| a1 | 72 read-only bytes at synthetic `0x21000000`. The host validates types and ranges. |
| d0 | Returned status, checked against the first state word |
| d1 | Scratch |
| d2, d3, a2, a3 | Distinct canaries must survive every call |
| sp | Synthetic caller stack with eight mapped bytes. Must return to the incoming value. |
| Code | Read and execute at synthetic `0x19000000`. One CALL wrapper returns to its next instruction. |

Each event runs in a fresh process with a 500-instruction bound. Only
the context passes between calls. Unmapped access, incorrect permissions,
wrong registers or an unexpected return fail the test. The negative
[memory checks](isolation.py) reproduce faults without any hardware access.

## Identity, time and decisions

The adapter orders source events by nonzero unsigned 32-bit sequence.
Delivery can be out of order.
The sequence of ATTACH identifies a lens session. START and accepted
RETRY sequences identify attempts. QUERY identifies the activation.
Every response is tied to those IDs. A repeated lens label after removal
never recovers the old identity. No sequence wrap is permitted.

`now` is the current adapter time even when reviewing a delayed event.
The clock and deadline are unsigned ticks in a common domain. The test
adapters supply a monotonic clock and an open deadline. Expiry includes
equality. A backwards reading invalidates the request. An old sequence
or foreign session cannot keep an expired indication visible. A real
adapter would have to extend a wrapping clock and handle sequence
exhaustion before submitting any further request.

The controller retains the highest reviewed sequence in `last_seq`.
Late positive evidence cannot advance a request. Five independent
rules cover negative evidence.

- A matching LOST ends the mount at any sequence. ATTACH supplies a
  unique session ID, so a loss from a retired session cannot end a newer one.
  An ATTACH at or after the current mount but no later than `last_seq`
  can only invalidate the mount. An unordered ATTACH also invalidates it.
  An ATTACH known to predate the current mount cannot replace it.
- `switch_seq` (state offset 76) records ATTACH or the highest accepted
  switch sequence for the mount. A negative level at or after this
  sequence withdraws clearance even while idle. An unrelated tick, a
  rejected start and DISABLE cannot advance or erase this boundary.
  At START, `clear_at_selection` (offset 80) captures the clear level
  used for selection. It survives retries. A conflicting switch at or
  after that level disarms the selection even behind a newer clear.
  The higher sequence still prevents replaying the clear. Only a fresh
  clear can authorize a subsequent request.
  An invalid or missing source sequence cannot establish a level. The host
  encodes this as SWITCH with `seq = 0` and `value = 2` (unknown). For the
  current mount it revokes clearance, closes any selection and leaves
  `last_seq` and `switch_seq` unchanged. The body and session likewise keep
  both input counters. The deadline clock still advances. A switch notice
  for a foreign mount cannot revoke the current clearance.
- MOVEMENT must match the attempt and session. Its lower bound is the
  qualifying stop, or submission before a stop exists. A tie invalidates
  the stop. With a stop at 8, query at 10, copy at 12 and callback at 14,
  movement 11 delivered after tick 15 discards the stop and query. The
  retained callback sequence still orders writes to the shared slot.
- Mode indications apply to the body, even with a foreign lens ID or
  a late sequence. They clear the attempt and set `mode_pending` at
  offset 84. DISABLE, ATTACH, a new level or an old PHOTO cannot release
  this block. Only an ordered PHOTO attests to a settled photo mode.
  It withdraws any intermediate clearance and leaves Snap off.
- AFL_ON is a body-wide warning, including deferred work, a rejected
  setter or any other possible loss of exclusive focus. It clears the
  entire attempt and clearance and sets `focus_pending` at offset 88.
  An inactive body stays inactive. No session or attempt ID alone
  disproves a current effect. The block survives disable, mode changes,
  sleep and remount until positive reconciliation and fresh clearance.

The host converts an unusable source sequence on SWITCH, LOST, ATTACH, AFL_ON
or a mode indication to zero. This can only withdraw evidence. It
cannot open a session, advance the sequence or certify a return to
photo mode. Exhausting the generated trace sequence is an error.

The virtual body orders switches and keys on an input counter. Supply
`input_sequence` to `Body.observe` or `Body.attach` when the lens observation
also has a position in that stream. This lets the adapter reject an
overtaken press without comparing independent hardware clocks. When the
mount has a known input sequence, both the body and session require the
first clear level to follow it strictly. With a missing or delayed stamp
they retain the highest observed input sequence as a lower bound. A
session token must identify the mount at acquisition. Retagging a queued
snapshot at delivery would violate that assumption.
A caller of `Body.manual` must supply a valid `sequence` for clearance.
`Trace.send` generates ordered test inputs when `seq` is omitted. An explicit
`None` simulates missing source data.

| Observation | Decision |
| --- | --- |
| ATTACH, LOST | Clear the previous clearance, query and stop. An interrupted attempt becomes unavailable. |
| MODE_DIAL, BANK, MYSET, MOVIE, PLAYBACK, SLEEP | Withdraw immediately, including while idle. Sleep also retires the lens session. |
| PHOTO | Accept an ordered observation of the settled destination. Require new manual clearance before START. |
| AFL_ON (24) | Withdraw on any delivery, including ties and missing sequences. Never issue or acknowledge a lock. |
| FOCUS_CLEAR (25) | An ordered witness for the current session that stock focus work and conflicting holds are resolved. An unlock alone cannot establish this. Require a later clear SWITCH. |
| SWITCH | Only independent clearance for the current session permits a request. Uncertainty or engagement revokes it. |
| START | Require the selected preset and session to match the supplied profile. Check the deadline, 16-bit target and 16-bit tolerance. |
| RETRY | Accept at most two observed A3 resubmissions before completion. Drop old stop evidence and preserve the original deadline. A third retry fails the attempt. |
| ACK | Accept the first terminal A3 result only. Require status zero, two newly copied bytes and the selected encoded field. A failed transfer cannot be rescued by later evidence. |
| STOP | Accept an independently qualified value 1 only after the current attempt's successful ACK. Ignore pre-ACK idle reports so a later valid stop can be recorded. |
| QUERY | Require a successful A3. Each activation revokes earlier feedback and starts a fresh observation. |
| COPY | Require a single four-byte delivery, upper count four and the same 16-bit pulse from the live observation and reply. |
| ENQUEUE | Optional producer evidence. If present, require a successful insertion after the copy and before the callback. |
| CALLBACK | Use the first terminal result. Require success, a valid copy and a stop strictly between the successful ACK and query activation. Compare the pulse against the inclusive tolerance interval. |
| EXPIRE | Close the unfinished query. A later fresh query can qualify before the same request deadline. |
| SLOT | A conflicting write after confirmation withdraws position evidence, even when received out of order or still inside the tolerance. A malformed post-callback pulse also revokes it. |
| MOVEMENT | Discard a stop at or before the motion and withdraw its position. A strictly later qualified stop remains usable. |
| TICK, DISABLE | Re-evaluate the clock or explicitly clear the request and all confirmation. |

The allowed millimetres are 1000, 1500, 2000, 2500, 3500, 5000 and
infinity. Infinity uses host value `None`, event word `0xffffffff` and
the A3 field `0xffff`. The finite field is millimetres divided by five
without truncation. See [SF-006](../penf_snap_focus/SF-006.md#lens-focus-diagnostic-arguments).
The controller never interprets diagnostic text. The application must
supply the observed reply, identity, exact copy count and event order.
Supplying these in synthetic traces does not establish how to acquire
them on a body.

The Python target and the native controller both require an integer
tolerance of 0 through 65,535 pulses. A rejected START cancels any
previous confirmation and returns Unavailable. Raw `Event.pack()` still
requires unsigned 32-bit words. If a START tolerance cannot be encoded
as a word, `pack_for_controller()` sends 65,536, the first rejected
value, so the native controller receives the cancellation. The Python
target checks the original input. The trace hashes the actual ABI bytes.

The status words 0 through 6 correspond to Off, Focusing, Ready,
Unavailable, Focus error, Timed out and Out of tolerance. Only Ready
renders as confirmed. The controller adds both sides of the tolerance
comparison as unsigned 32-bit values to avoid subtraction underflow
at zero. With validated inputs each sum uses at most 17 bits.

## Remount and mode indications

The [loss and setup observations](../penf_snap_focus/clutch_source/README.md#loss-remount-and-ordering)
show how a complete MF excursion can disappear. `Body.route` treats
`0x04060000` and trouble `0x04060060` as loss, passes both through to
stock and discards the profiles and draft. A new `Body.attach` always
opens a new session. `SnapFocusSession.key_event` treats logical
`0x16/0x17/0x18` as interruptions. With independent evidence of a remount,
pass `remount=True` to `observe_lens` even if the ID is unchanged.
Ordinary polls of a stable label cannot detect a hidden remount.

The [stock paths](coexistence_stock/README.md#mode-dial-bank-recall-and-myset)
can start changing settings before the destination is published. The
virtual inputs below withdraw Snap before button filtering or menu
handling. Names in the last column are isolated controller operations.

| Observed input | Adapter indication | Operation |
| --- | --- | --- |
| Mode dial `0x02021901` | Logical `0xac` | MODE_DIAL |
| Bank or Myset recall begins | `Body.observe(Op.BANK)` or `Body.observe(Op.MYSET)`, session reason `bank` or `myset` | BANK, MYSET |
| Movie press `0x0200120a` | Logical `0x50` | MOVIE |
| Play press `0x02000087` | Logical `0x4c` | PLAYBACK |
| Application sleep request `0x03000055` | Row `0x60dafc58`, session `sleep()` | SLEEP |

Bank and Myset use explicit observations. No physical binding is assumed.
Movie and play presses are conservative warnings even if reassigned.
The [translator](../penf_snap_focus/check_focus_display.py) stops before
application handling. To repeat the three additional translations with
the pinned GNU engine and main image, run from the integration directory.

```sh
python3 -B - <<'PY'
from evidence import verify_stock
from check_focus_display import ui_translation
verify_stock()
print(ui_translation(0x0200120a, 0x50, "EV_PRESS_MOVIE_KEY"))
print(ui_translation(0x0201120a, 0x51, "EV_RELEASE_MOVIE_KEY"))
print(ui_translation(0x02000087, 0x4c, "EV_PRESS_PLAY_KEY"))
PY
```

In the virtual photo context, `change_mode` and `external_mode` publish
the actual mode, including an unchanged MF destination. They also
withdraw clearance when no earlier indication arrived. After leaving
photo mode use `enter("photo")` or `set_photo(True)` only upon verified
return. Sleep requires re-identification. Recheck assignment and lens
continuity externally. Stock remains responsible for mode and bank
selection. Restoring the previous value in virtual state has no effect
on stock RAM. No physical event order or reliable observer is established.

The low-level transport fixtures assume an independently qualified
first mount. The session, body and raw ABI require an explicit clear
even on that mount. After loss, remount or mode interruption the Python
engine itself also refuses `begin` until the adapter calls
`manual_clearance` for the current session. A raw MF hint or translated
level alone cannot authorize this call.

## MF lock inputs and reconciliation

[The lock specification](afl_assignments/SPEC.md) is implemented at the
logical assignment boundary. [Binding](../penf_snap_focus/snap_focus_locks.py)
supplies an effective action, the context and override, MF and composite
profile where applicable, hold or toggle behaviour, and independent
currency and focus ownership checks. Guard and service results are
synthetic inputs. This is separate from the proposed Fn1 and Fn2 Snap
shortcuts. Only an explicit binding on movie press `0x0200120a` models a
shortcut. An ordinary movie indication still withdraws immediately. Release
`0x0201120a` (logical `0x51`) returns to the owner of `0x50`. If neither
an explicit nor a registered assignment is available on release, the
press supplies the binding and its saved cleanup calls. A release
without an owner passes to stock. The [translation check](#remount-and-mode-indications)
does not establish which physical assignment will be active.
For keys with no verified physical edge use
`lock_edge` with the logical ID, never an inferred hardware event.

### Per-key state machine

Each logical press ID has one owner. A fresh sequence exceeds the input
clock. Late and tied sequences are ordered but stale. Missing, zero and
invalid sequences are unordered and never advance the clock. An explicit
generation identifies the down event. On down it must equal the sequence.
Each key remembers its latest ordered up, even without an assignment.

| State | Input | Output and next state |
| --- | --- | --- |
| Idle | Up | Pass to stock without predicting a call. Stay idle. |
| Idle | Down with Snap off | Pass to stock. Save the original assignment and any successful hold cleanup in Stock. Flag possible focus work. |
| Idle | Fresh, verified down with Snap active | Pass an exposure or unrelated action to Stock. Consume focus, denied and combined actions in Snap. Only a safe split runs its AEL part. Show the applicable notice once. |
| Idle | Stale, unordered or unresolved candidate, orphan repeat or long, or toggle without a known level | With Snap active, reject and withdraw. Enter Rejected unless an ordered up already covers this down. With Snap off, use Stock and predict only established calls. |
| Stock, Snap or Rejected | Duplicate down, repeat or long | Keep the owner. Never repeat a setter or notice. Only a fresh down with a consistent generation can replace Rejected and start again from Idle. |
| Stock | Any up, including stale, tied, unordered or after a replacement | Always pass to stock and return to Idle. Report saved cleanup once if consistent. A contradictory generation or assignment cancels the prediction and requires review. |
| Snap or Rejected | Up | Consume. For an ordered press, a mismatched generation or a sequence at or before the press cannot close it. Otherwise return to Idle and report only matched split cleanup. |
| Any | Sleep | Drop ownership, retain sequence history and assume the modeled sleep unlock completes. Starting or disabling Snap preserves ownership. |

The adapters record ownership before reporting a modeled service call.
`Decision.calls` lists wrapper operations and their arguments. A failed
press or denied guard creates no cleanup. Both combined examples are
hypothetical. Passing an up to stock does not certify which service ran
after a profile change. See the [changed releases](afl_assignments/README.md#press-and-release).

### Focus conflicts and exposure uncertainty

Only a possible focus effect can prevent reconciliation. Stock AFL,
mixed and split actions count even with an unordered press. Missing or
invalid profiles, inconsistent assignment values, unknown actions,
unverified overrides outside the arrow case and failures of currency,
MF or exclusive ownership can hide AFL. Treat them as possible focus
work until release. A rejected focus candidate can also drain on a
fresh replacement. Require an independent focus witness and a new
clear switch level after withdrawal.

A verified hold, toggle, denied guard or unrelated action cannot acquire
a focus conflict just because the edge, shortcut or generation is
ambiguous. A newer explicit down that may involve focus while the key
is held withdraws the selection and preserves its original up owner.
Repeats and long edges without an owner supply no setter evidence.
The qualified arrow override is navigation. An uncertain AEL level
affects toggle prediction only. With Snap off, pass an uncertain toggle
without guessing its direction. With Snap active, reject the toggle and
withdraw the selection. Reconciliation remains available even before its up.
A successful AEL hold and its matched release supply on and off levels.
A fresh stock level also resolves uncertainty. Neither a release nor
focus reconciliation alone supplies a missing toggle level.

[Two-key execution](afl_assignments/README.md#a-hold-and-a-toggle-on-different-keys)
shows a single AEL slot. A second successful hold replaces the first
key's AEL cleanup. A stock toggle clears that cleanup without affecting
any AFL obligation. A hold on another key leaves the toggle input
unverified, even if the virtual hold reported AEL1. A rejected toggle
never changes the slot. The next complete hold and release can restore
a known level without sleep.

For either shutter stage the caller must explicitly
supply `focus_neutral=True` to attest to continued exclusive focus.
The shutter always passes through. The same loss of continuity on a
display change revokes confirmation. A pure display change has no effect
on the selection.

AFL_ON can arrive without a key. The controller retires the target and
any retained position evidence, even after a retry. The input adapter
accepts `reconcile_focus()` only after conflicting holds end. An ordered
FOCUS_CLEAR is separate from the new clear switch level and explicit
START. The [timed log](../penf_snap_focus/focus_trace.py) accepts
`afl_on` and `focus_clear` with empty payload. The latter is a combined
witness of stock reconciliation and a fresh independent switch check.
An AFL warning rules out every shot at that tick, even when logged after
the shot. A later tick cannot change an earlier exposure.

[Lock checks](lock_checks.py) derive expected calls from the
[stock observations](afl_assignments/evidence.json), independently of
the button resolver. Each of 209 ordinary pairs, 36 changed releases
and 158 alternate handlers runs Off, Focusing, Ready and in transfer
error. Twelve additional histories cover both combined controls,
unrelated functions, invalid profiles, stale evidence, loss of focus
ownership and a deferred request. Ten recovery histories exercise late,
tied, missing and zero press sequences and toggle–sleep–toggle from
Focusing and Ready. [Round eleven](PLAN.md#round-eleven-digest-changes)
adds 24 comparisons of raw and logical events on the up arrow and movie
key, including a lost release and a release delivered before its press.
[Round twelve](PLAN.md#round-twelve-digest-changes) adds 30 initially
inactive cases and a [bounded test](test_lock_sequences.py) of both
adapters against a separate stock model. [Round thirteen](PLAN.md#round-thirteen-digest-changes)
extends the comparison to unknown assignments, two keys and recovery
without sleep.
The input adapter runs on the host.
Only the isolated controller executes on GNU. No button or display hook,
hardware timing, movement or physical exposure result is implied.

## Differential evidence

[reference.py](reference.py) uses the existing
[Python controller](../penf_snap_focus/snap_focus_controller.py)
with immutable target, stop, query and copy objects. The adapter supplies
the additional A3 echo rule, retry ceiling and record validation. The
controller retires the stop and query on movement. A synthetic trace supplies current IDs by default,
and adversarial cases override each one. The native function receives the
event and previous state only. It cannot read the Python decision.

[traces.py](traces.py) compares status, lens clearance, sequence,
session, attempt, activation, A3 field, retries, transfer success, stop,
target, tolerance, confirmation sequence, both switch sequences, mode and focus blocks,
clock, copy, pulse, queue, terminal flag and
deadline after each event. The trace digest covers
the ordered input records and expected statuses. The comparison includes
all 120 permutations of A3 completion, stop, activation, copy and callback
without producer evidence. Only one order qualifies. The successful ACK
must precede the stop, the stop must precede activation and the live copy
must precede the successful callback. A matching position from a query
that started without a post-ACK stop remains pending.

The 535 scenarios contain 7,113 events. They include 58 AFL histories, six remount
histories, 36 mode interruptions, 22 delayed
interruption histories, nine clearance histories and seven replacements
of a confirmed request with an invalid tolerance. Other groups cover all seven
presets at numeric extremes, missing evidence, failures, retries,
query replacement, movement, late writes, stale envelopes, clock bounds
and seeded mixed sequences. Reproduce this part on GNU libsim without
any vendor image using `verify.py --controller-only`. The six additional
`early_indications` routing cases compare both adapters, including a fresh
selection after publication. GNU execution checks `mode_pending` alongside
the existing fields at every step.

### Interruption ordering

The [generated comparison](interruption_order.py) runs separately as
the `interruption_order` routing group. Each case starts with ATTACH 1
and clearance 2. The baseline path uses the following source sequences.

| Idle | START | ACK | STOP | QUERY | COPY | CALLBACK | Idle | Clear | Idle |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 4 | 6 | 8 | 10 | 12 | 14 | 16 | 18 | 20 | 22 |

Insert one MOVEMENT, LOST or engaged SWITCH at each sequence from 2
through 23. Odd numbers test gaps and even numbers test ties. Deliver
each at all 11 positions before, between and after the ten steps.
Every press reaches both input adapters. The test retains the original
response IDs after withdrawal. It checks status, active state, mode,
notice and the displayed indication against an independent expectation.
For controllers without a UI it projects the status and attempt onto
the same C-AF and MF modes. Both the raw trace and the virtual body run
on GNU MN10300 with `--native` or `--controller-only`.

The original 726 cases still cover 9,438 raw events. A separate set of 11
cases inserts an unsequenced SWITCH at each delivery point. All end
Unavailable. Two more start with mount 1, clear 2 and a missing sequence.
The real press at 3 reaches Unavailable. In the other case the real clear
at 3 permits a press at 5 to enter Focusing. Neither path loses event 3.

The 739 cases cover 9,590 raw events. Totals are 424 Unavailable, 129
Focusing, 108 Off and 78 Ready. Off means the critical input overtook
the press. Every Ready result has movement strictly before the qualifying
stop. No loss, takeover or movement at or after the stop leaves Ready.
These are synthetic delivery orders. Physical scheduling remains unknown.

Synthetic fixture pulses, a one-pulse tolerance, the 100-tick request
budget and the two-retry policy are test choices. None is a measured
property of the M.Zuiko 17 mm f/1.8. Physical focus accuracy, motor
stop, motion limits and interoperability remain open.
