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
The output is 1,659 bytes regardless of the event. The
[manifest](integration-evidence.json) pins its SHA-256. No cross-assembler
installation or standalone executable is required.

| Register or memory | Contract |
| --- | --- |
| a0 | 84 writable bytes at synthetic `0x20000000`. Initially all zero. |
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
Late positive evidence cannot advance a request. Three independent
rules cover negative evidence.

- A matching LOST ends the mount at any sequence. ATTACH supplies a
  unique session ID, so a loss from a retired session cannot end a newer one.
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
  both input counters. The deadline clock still advances. Zero is reserved
  for this withdrawal. A foreign mount cannot revoke the current clearance.
- MOVEMENT must match the attempt and session. Its lower bound is the
  qualifying stop, or submission before a stop exists. A tie invalidates
  the stop. With a stop at 8, query at 10, copy at 12 and callback at 14,
  movement 11 delivered after tick 15 discards the stop and query. The
  retained callback sequence still orders writes to the shared slot.

The virtual body orders switches and keys on an input counter. Supply
`input_sequence` to `Body.observe` or `Body.attach` when the lens observation
also has a position in that stream. This lets the adapter reject an
overtaken press without comparing independent hardware clocks. When the
mount has a known input sequence, both the body and session require the
first clear level to follow it strictly. A clear before or at the mount
cannot establish the state of the new lens.
A caller of `Body.manual` must supply a valid `sequence` for clearance.
`Trace.send` generates ordered test inputs when `seq` is omitted. An explicit
`None` simulates missing source data.

| Observation | Decision |
| --- | --- |
| ATTACH, LOST | Clear the previous clearance, query and stop. An interrupted attempt becomes unavailable. |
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
target, tolerance, confirmation sequence, both switch sequences and
deadline after each event. The trace digest covers
the ordered input records and expected statuses. The comparison includes
all 120 permutations of A3 completion, stop, activation, copy and callback
without producer evidence. Only one order qualifies. The successful ACK
must precede the stop, the stop must precede activation and the live copy
must precede the successful callback. A matching position from a query
that started without a post-ACK stop remains pending.

The 435 scenarios contain 5,256 events. They include 22 delayed
interruption histories, nine clearance histories and seven replacements
of a confirmed request with an invalid tolerance. Other groups cover all seven
presets at numeric extremes, missing evidence, failures, retries,
query replacement, movement, late writes, stale envelopes, clock bounds
and seeded mixed sequences. Reproduce this part on GNU libsim without
any vendor image using `verify.py --controller-only`.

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
