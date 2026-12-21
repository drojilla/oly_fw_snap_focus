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
The output is 1,568 bytes regardless of the event. The
[manifest](integration-evidence.json) pins its SHA-256. No cross-assembler
installation or standalone executable is required.

| Register or memory | Contract |
| --- | --- |
| a0 | 76 writable bytes at synthetic `0x20000000`. Initially all zero. |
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

The adapter assigns strictly increasing nonzero 32-bit sequences at the
source. Delivery can be out of order.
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

The controller retains the highest sequence it has reviewed. Late
positive evidence cannot advance a request. A late interruption from
the current session can withdraw evidence if it follows the recorded
confirmation, or the current attempt when no confirmation remains.
Movement must also identify that attempt. Loss and switch engagement
or uncertainty apply to the whole session. For instance, after callback
9 and tick 11, movement 10 clears the stop and position while keeping
11 as the highest sequence. Loss or switch engagement at 10 instead
ends the request. A clear level at 11 cannot be replayed to rearm it.

The virtual body's switch and key inputs have their own sequence
counter. When an intervening takeover is delivered after a newer clear
level, the body checks it against the most recent selection in that
input stream. It keeps the newer sequence as the clearance boundary.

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
| MOVEMENT | Withdraw both the stop and position. A later stop and fresh query must qualify again. |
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
target, tolerance, confirmation sequence and deadline after each event. The trace digest covers
the ordered input records and expected statuses. The comparison includes
all 120 permutations of A3 completion, stop, activation, copy and callback
without producer evidence. Only one order qualifies. The successful ACK
must precede the stop, the stop must precede activation and the live copy
must precede the successful callback. A matching position from a query
that started without a post-ACK stop remains pending.

The 426 scenarios contain 5,133 events. They include 22 delayed
interruption histories and seven replacements of a confirmed request
with an invalid tolerance. Other groups cover all seven
presets at numeric extremes, missing evidence, failures, retries,
query replacement, movement, late writes, stale envelopes, clock bounds
and seeded mixed sequences. Reproduce this part on GNU libsim without
any vendor image using `verify.py --controller-only`.

Synthetic fixture pulses, a one-pulse tolerance, the 100-tick request
budget and the two-retry policy are test choices. None is a measured
property of the M.Zuiko 17 mm f/1.8. Physical focus accuracy, motor
stop, motion limits and interoperability remain open.
