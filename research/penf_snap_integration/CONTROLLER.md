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
The output is 2,526 bytes regardless of the event. The
[manifest](integration-r62.json) pins its SHA-256. No cross-assembler
installation or standalone executable is required.

| Register or memory | Contract |
| --- | --- |
| a0 | 108 writable bytes at synthetic `0x20000000`. Initially zero except for `levels` = 12. |
| a1 | 80 read-only bytes at synthetic `0x21000000`. The host validates types and ranges. |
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
equality. A backwards event time invalidates the request. An old sequence
or foreign session cannot keep an expired indication visible. A real
adapter would have to extend a wrapping clock and handle sequence
exhaustion before submitting any further request.

The [display checks](ROUND-62.md) use the last delivered event time.
A read before that time shows Unavailable and a read on or past the
deadline shows Timed out. Neither commits a tick. The next delivered
event, including an explicit TICK, checks its own time against the same
boundary. For example, after START at 100, a paint at 110 leaves room
for an event at 105. An event at 104 after that event withdraws Snap.
An earlier terminal transfer error retains its priority.

Since round 62, `SnapFocusSession.display()` only reads the state. It
no longer deactivates the session when the controller reports Unavailable.
Session event methods such as `observe_movement` call
`SnapFocusSession.observe_time(now)`. That call withdraws Snap, restores
the previous focus mode and keeps the Unavailable notice. An adapter that
feeds controller events directly, such as `complete_a3`, `observe_stop`,
`activate_query` or `complete_query`, must also call
`session.observe_time(now)` with the same event time.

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
  both input counters. The deadline clock still advances. A controller switch notice
  for a foreign mount cannot revoke the current clearance. C4 still
  applies to an invalid stamp at the input boundary.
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

### Shared input clock

The [raw body](body.py) and [logical session](../penf_snap_focus/snap_focus_session.py)
use one [input contract](../penf_snap_focus/snap_focus_locks.py) for PEN-F
E122 3101. This supersedes the earlier recovery heuristics. The producer
must supply the following evidence.

1. **C1. Order every input.** Each recognized edge carries a Python
   integer `sequence` from 1 through `0xffffffff`, strictly greater than
   the last accepted input. Booleans are invalid. Keys, locks, both
   shutter stages, dials, rings, mode, lens and manual indications share
   this clock. Only a complete valid edge advances it. Only a verified
   queue drain at sleep permits a reset.
2. **C2. Identify the press.** Every down, repeat, long press and up
   carries a positive 32-bit integer `generation` equal to the sequence
   of that key's down. A down requires an idle key. All continuations
   require a live down on that key. A translated press without an
   explicit edge kind is a down. Repeats and long presses require their
   own kind. A turn or level is atomic and needs only a sequence.
   The [lens notifications](../penf_snap_focus/clutch_source/README.md#loss-remount-and-ordering),
   [MF levels](BOUNDARIES.md#mf-switch) and [mode dial change](BOUNDARIES.md#inputs)
   have no button phase. Ignore an incidental `edge` on these notices.
   A supplied generation must still equal the valid sequence.
3. **C3. Route conforming inputs.** Apply [B1–B4](#button-ownership)
   and [R1–R4](#per-key-state-machine). Preserve the down's owner through
   the matching up. A change of assignment can invalidate a service
   prediction without transferring button ownership.
4. **C4. Reject anomalies.** Missing, malformed, zero, negative,
   oversized, late, tied or duplicate sequences, missing or invalid
   generations, mismatches, second downs and orphan continuations all
   go to stock. Discard the entire draft, transient notice, selection,
   clearance and all live claims. Every later edge of the abandoned
   presses goes to stock. A later orphan is itself an anomaly.
   Before discarding a live press, use its saved binding to assess a
   rejected edge if the edge has no binding after lookup. This includes
   a second down. If stock could have engaged AFL, mark the key and
   block focus clearance even if Snap consumed the original down.
   Apply R3 to any possible exposure effect.
   Snap shows Unavailable even from idle. Only a fresh clear MF
   observation on the current mount in settled photo mode releases
   the block. Existing stock focus conflicts still need independent
   reconciliation. Recovery leaves Snap off. Start again explicitly.
   **Default REC exception.** [Unbound Movie](#movie-button-assignments)
   delivers independent stock events. Each recognized phase needs a
   fresh C1 sequence. REC requires no generation or release under C2
   or B4. Remember the last accepted REC down's valid generation, if
   supplied. A repeat, long press or up with that generation belongs
   to stock even if Movie has since acquired a shortcut. The next
   Movie down, including a bound down, or sleep clears the value.
   A bad phase or sequence still invokes C4.
   **Playback** accepts only the early mode notice without an `edge`.
   The [translator](#remount-and-mode-indications) distinguishes a Play
   press and release. An explicit button phase on the notice invokes C4
   because the model has no Play press record or release handler. Still
   deliver the warning to block selection until photo mode settles.
5. **C5. Bound the state.** A single table has at most one live record
   per logical key. An up retires that record. Sleep or C4 empties the
   table. The optional REC generation is one unsigned 32-bit value
   with no ownership or release obligation. Keep no generation history,
   release copies or per-key clocks.
   The [RAM estimate](code_space/README.md) counts the whole key set.

### Touch shutter and focus bracketing

The [stock study](../penf_snap_focus/TOUCH-MECHANISM.md#focus-bracketing-with-427-off)
motivates option B. The following additions apply to both host adapters,
the isolated ABI after input validation and the independent expectations.

* **C1.** Every separately delivered setting, transition, pending-work,
  drain or shooting status requires a strictly increasing non-boolean
  integer in `1..0xffffffff` on the shared input clock. Synchronous reads
  belong to the triggering input. No timer, callback or gesture supplies
  order. Commit the clock only for a complete ordered observation.
* **C2.** These are atomic stock notices. No button phase is allowed.
  An optional generation must equal the sequence. No press, release,
  owner or stock cleanup is inferred from a frame or message.
* **C3.** Require continuous coverage from before selection through
  retry, distance change, Ready, exposure and teardown. Validate current
  and LIVE 427 in 0–2, 605 and 864 in 0–1, the mount, settled photo
  context, count 1195 zero, verified bracket drain and independent
  exclusion of other brackets, AF, frame, EVF pad, touch, lens and release
  work. Refuse on either 427 = 1 or 2 before testing 864 = 1,
  regardless of 605. Only 427 = 0 can qualify. Withdraw on any change, including Off,
  configuration or context transition, coverage loss, pending work,
  57, 58, 59 or possible shooting. Status 69 invalidates the sample.
  Retire Ready, its zone and all old evidence. Preserve valid owners
  through release, leave cleanup to stock and apply R3 to any possible
  exposure. An affected shot cannot supply Snap evidence. Uncertainty
  outranks an ordinary notice. No setting is written, saved or restored.
* **C4.** A malformed, missing, stale or tied stamp, wrong generation
  or explicit phase triggers full rejection even while idle. Keep the
  clock, clear claims and drafts, latch Unavailable and retain hazards.
  Deliver the unusable observation to the controller before discarding
  the attempt so that interrupted work still needs reconciliation.
  A release, setting change or count zero cannot certify drain. After a
  possible focus conflict require verified drain, separate FOCUS_CLEAR,
  fresh manual clearance, explicit restart and new position evidence.
* **C5.** Retain only the latest levels, validity and conflict flags.
  There is no new key, frame history, clock or deferred replay. Context
  loss invalidates observations. Only verified sleep drain permits
  resetting input order.

`LockInputs.observe_safety` supplies synthetic evidence. SAFETY carries
`levels` at event offset 76, stored at state offset 100. Encode
`427 + 3 × 605 + 6 × 864` using the respective values. Word 12 means
unusable. The event value is 0 for a snapshot, 1 for a configuration
transition, 2 for escaped work, or the observed 57, 58, 59 or 69.
These are lab discriminators, never raw key IDs. A zero sequence only
withdraws. Start with unknown levels (12), also the default for an omitted
event field. Require an explicit usable SAFETY sample and fresh manual
clearance before selection. Transport fixtures provide a drained sample
of 0. Mount, mode transition or coverage loss invalidates it even if no
sample has arrived yet. `monitored` at state offset 104 records whether
monitoring was observed. It never grants permission to start.

Only the two settings refusals follow a new coherent reading while
idle. Check the mounted lens first. A zero availability mask yields
**Lens not supported**, including after a direct START with value 0
reported a setting conflict. On a supported lens, touch takes priority
over bracketing, including 427 = 2. Levels 0 and 3 clear the warning
to Off even if the selected distance is grey or the clutch is engaged.
This transition never submits a request, repeats a held Fn1 or grants
MF clearance. The next Fn1 checks the selected row and fresh clearance.
A later reading cannot auto-dismiss an unrelated Unavailable, unsupported
lens, input fault or shooting message.

Ordered escaped work, an undrained sample and messages 57–59 or 69
invalidate the levels and clearance silently while Off with no attempt
or refusal on screen. An active attempt or a visible refusal becomes
Unavailable. Possible competing focus work still requires reconciliation.
An empty or uncovered sample while idle, including a reading before
mount or during a mode transition, leaves `focus_pending` unchanged.
After settling in photo mode, supply a valid drained sample on the
current mount and then fresh manual clearance. Fn1 can now start if
no conflict was pending. A lost sample during an attempt, escaped work
or a 57–59 message sets the conflict flag. An earlier AFL also survives
the gap. A snapshot lacking drain evidence carries unknown levels.
Report known escaped work separately with value 2. Only an ordered
FOCUS_CLEAR after a valid sample can clear the conflict.
Status 69 alone invalidates evidence without asserting a new conflict.
Malformed input always follows C4.

The [bounded stock probe](../penf_snap_focus/touch_bracket/probe.py)
checks current and LIVE 427 at zero. With previous status 12 and 864
enabled, 57 and 59 remain reachable. The [static touch study](../penf_snap_focus/TOUCH-STUDY.md)
identifies a frame/target AF path for 427 = 2 at `0x60d21a20`.
Whether that value can trigger release remains unknown. Rejecting it
uses the touch notice and leaves the independent drain requirement intact.

This is a modeled input contract. No real capture, safety observer,
queue-drain witness or camera binding has been established.

The controller has its own sequence and deadline. Commands, lens
observations and callbacks on that stream alone never advance input
order. An explicit `input_sequence` also places an observation on the
input stream. A missing stamp on an actual input is a fault. A
controller-only observation omits the input argument entirely.
`Body.manual` and `SnapFocusSession.manual_switch` always require an
input stamp. The separate `controller_sequence` can order an observation
against callbacks. The readiness fixture supplies both domains.

The input gate runs before either the Python reference or GNU routine
receives a selection. On C4 the body sends the existing unknown SWITCH
with sequence zero for the current mount. This revokes controller
clearance and the active attempt without taking a controller ID. The
session revokes manual clearance directly. Both hosts latch Unavailable
across disable, mode and mount changes until the independent level is
accepted. The isolated controller consumes no raw key or generation.
Its transport rules for late callbacks and movement remain in force.

For example, select at 3 using clearance 2, release at 4 and observe
manual takeover at 5. A clear at 4 or 5 now fails C1. If clear 6
arrived before takeover 5, that late takeover itself triggers C4.
Replaying clear 6 cannot rearm Snap. [Both adapters](test_button_ownership.py)
require a newer input and a fresh selection. They need no saved copy
of the initial clearance. The controller still needs `clear_at_selection`
at offset 80 because its separate stream can deliver late interruptions.

**Physical assumption.** Stock must tolerate a release whose down it
never saw, including after Snap consumed a press and a different key
triggered C4. Verify this on the camera along with input sequencing,
generation availability, repeats, rollover and queue drain. No physical
binding or safe stock handling has been demonstrated.

### Button ownership

- **B1.** Choose Snap or stock at down. A matching repeat or long
  press does no new work. Release follows the owner across setup,
  assignment and mode changes.
- **B2.** Use C1 for every input, including a pass-through edge.
  Controller ticks and UI milliseconds cannot order buttons.
- **B3.** A new arrow, OK, Menu or dial turn in setup belongs to Snap.
  Only a signed integer unit step edits with a dial. A conforming Menu
  cancels and OK applies. Existing stock holds keep their owner.
- **B4.** Only live presses can receive continuations. A lost release
  followed by a second down triggers C4. Neither opening nor closing
  setup creates an up or substitutes an ID.

For example, after a dial at 8, OK at 7 discards the draft and goes
to stock. A valid down at 9 followed by up at 10 requires generation 9
on both. A copy of up 10 after another down at 11 revokes the new claim.
The test adapters cannot tell whether these delivery patterns occur
on a PEN-F.

### Sequence synthesis audit

No input adapter assigns a missing sequence or generation. A producer
in [workflow.py](workflow.py), [lab.py](lab.py) or a test can choose a
fresh down ID and carry it through the press. The [readiness replay](test_readiness.py)
uses two input positions per delivered controller record so that a
release has its own stamp. Its event IDs can still arrive out of order.
Only the [historical replay](readiness/replay_base.py) exercises the old
unsequenced release interface.

The [trace builder](traces.py) allocates IDs only on its own simulation
stream. A lock time check repeats the controller ID for a tick. The
[reference](reference.py) and [GNU routine](native_controller.py)
interpret an explicit missing controller ID as zero. For example, a
matching zero-ID callback retires an unfinished live query without
confirmation or advancing the controller clock. A foreign or retired
callback cannot close it. The next controller ID remains available.
A missing input ID independently invokes C4.

The following table concerns controller evidence.

| Observation | Decision |
| --- | --- |
| ATTACH, LOST | Clear the previous clearance, query and stop. An interrupted attempt becomes unavailable. |
| MODE_DIAL, BANK, MYSET, MOVIE, PLAYBACK, SLEEP | Withdraw immediately, including while idle. Sleep also retires the lens session. |
| PHOTO | Accept an ordered observation of the settled destination. Require new manual clearance before START. |
| AFL_ON (24) | Withdraw on any delivery, including ties and missing sequences. Never issue or acknowledge a lock. |
| FOCUS_CLEAR (25) | An ordered witness for the current session that stock focus work and conflicting holds are resolved. An unlock alone cannot establish this. Require a later clear SWITCH. |
| SWITCH | Only independent clearance for the current session permits a request. Uncertainty or engagement revokes it. |
| START | In this synthetic ABI `value` 1 identifies an Fn1 request, 0 an ordinary selection and 2 a rejected confirmation. Require a set eligibility bit and match the preset and session to the supplied profile. Check the deadline, 16-bit target and 16-bit tolerance. |
| RETRY | Accept at most two observed A3 resubmissions before completion. Drop old stop evidence and preserve the original deadline. A third retry fails the attempt. |
| ACK | Accept the first terminal A3 result only. Require status zero, two newly copied bytes and the selected encoded field. A failed transfer cannot be rescued by later evidence. |
| STOP | Accept an independently qualified value 1 only after the current attempt's successful ACK. Ignore pre-ACK idle reports so a later valid stop can be recorded. |
| QUERY | Require a successful A3. Each activation revokes earlier feedback and starts a fresh observation. |
| COPY | Require a single four-byte delivery, upper count four and the same 16-bit pulse from the live observation and reply. |
| ENQUEUE | Optional producer evidence. If present, require a successful insertion after the copy and before the callback. |
| CALLBACK | Use the first ordered terminal result. Older or tied numbered deliveries only check the clock. An unnumbered match closes the query without confirmation. Require success, a valid copy and a stop strictly between the successful ACK and query activation. Compare the pulse against the inclusive tolerance interval. |
| EXPIRE | Close the unfinished query. A later fresh query can qualify before the same request deadline. |
| SLOT | A conflicting write after confirmation withdraws position evidence, even when received out of order or still inside the tolerance. A malformed post-callback pulse also revokes it. |
| MOVEMENT | Discard a stop at or before the motion and withdraw its position. A strictly later qualified stop remains usable. |
| TICK, DISABLE | Re-evaluate the clock or explicitly clear the request and all confirmation. |

The default is Off at 2 m (index 3). By default, assigned Fn2 advances one eligible row
per press. Setup moves in either direction and wraps between infinity
and 0.3 m. Only OK applies a draft. The order and encodings are fixed.

| Distance | Millimetres | A3 field | Synthetic target pulse |
| --- | ---: | --- | ---: |
| 0.3 m | 300 | `003c` | 110 |
| 0.5 m | 500 | `0064` | 93 |
| 1 m | 1000 | `00c8` | 104 |
| 2 m | 2000 | `0190` | 100 |
| 3 m | 3000 | `0258` | 107 |
| 5 m | 5000 | `03e8` | 101 |
| Infinity | — | `ffff` | 98 |

### Availability by lens

The [nominal file](nominal-presets.json) groups **synthetic test rows**
by identity. Its only profile represents the first-generation 17 mm
f/1.8. All seven pulses above are arbitrary. A null minimum here means
the fixture makes no physical range claim. This file is local model
input, independent of SD staging and firmware calibration storage.

[Stock observations](../penf_snap_focus/clutch_source/README.md#from-a-lens-response-to-a-level)
show selector `0x20` copying six identity bytes into descriptor
`+0x240`. The MF comparisons use only the first four bytes. Neither
this comparison nor a focal length establishes a verified profile.
An adapter must supply a verified identity and travel range. Their
[physical mapping for the 17 mm](../penf_snap_focus/PERSISTENCE-AND-PRESETS.md#what-the-17-mm-reports)
remains open. The lab injects symbolic identities only.

The [host file selector](../penf_snap_focus/calibration_loading/README.md#file-proposal-and-failure-policy)
requires a valid mount and BIN inventory even if no SD file is present.
It ignores file-level damage including a failed CRC or invalid identity
directory. Only a malformed matching record in an otherwise valid
file vetoes BIN. A different lens's rows never decide this mount.

At each mount [mount_profile](../penf_snap_focus/snap_focus_calibration.py)
checks SD first for the exact identity. A mismatched identity, invalid
row or non-increasing distance anywhere in the matching SD record disables
both sources for that lens. Only a structurally valid record can lose
rows to the minimum distance filter. Infinity needs its own row. An
empty record or one entirely below minimum leaves BIN eligible. Even
one usable SD row selects SD alone. No other source may fill a gap.

For BIN, [the host](ROUND-48.md) ignores invalid rows and accepts
distances in any order. If multiple valid rows share a distance, only
that distance becomes unavailable. Ambiguous profile identities within
a source under review, an invalid minimum or an unknown source fail
closed. If neither profile supplies a row, the source is absent and
the mask is zero. The [partial fixture](workflow.py)
is synthetic only. Its minimum of 1 m excludes 0.3 and 0.5 m, and it
lacks 3 m. Its separate pulses exercise replacement of a valid row.

ATTACH carries this snapshot in `value`, one bit per table entry from
bit 0 (300 mm) to bit 6 (infinity). State word `available` at offset 92
holds the mask. Omission, a mask outside 0–127, session loss and sleep
leave no eligible bits. The host owns the identity and pulse lookup.
The isolated controller checks membership independently at START and
requires the calibration session to match. It cannot authenticate the
source of a mask or measure optical focus. Rejection withdraws the
previous attempt and shows **Unavailable** without submitting A3.
Changing lenses closes the editor, withdraws active Snap and requires
a new clear level and a fresh selection. An old callback cannot restore
Ready, even after remounting the same model.

In the [console](lab.py), `strip` switches from historical cycling to
the live Fn2 strip. Fn2 opens it only during an active attempt. Arrows
and the simulated rear dial (`MAIN_DIAL`) apply steps immediately.
Skip unavailable rows in either direction and stop at the ends. The
historical Fn2 cycle skips the same rows and wraps. If the distance
cannot change, preserve the current attempt, deadline and confirmation.
No START or DISABLE reaches the controller for that step.
Fn2, OK, MENU and the shutter close it. The simulated stock AF/MF row
(`distance`) previews a cursor, applies on OK and cancels on MENU.
Both show all seven positions. A grey selection leaves the last accepted
preference and store intact and cannot start focus. A setup change
to a grey distance rejects the whole draft even with Snap disabled.
An unchanged grey distance allows OK to apply the assignment without
writing the store or consuming a deferred restore. The preview also
applies the scale indicator. An attempt to enable that row still fails.
OK rejects the grey row before evaluating shooting settings. The body
sends START with value 2 and the session withdraws the request. Both show
**Unavailable** even with touch shutter or focus bracketing active.
Only an eligible setup request reaches the specific shooting warnings.

On restart the host selects the 2 m default and retains the exact saved
preference, including infinity, across any number of unsupported or
partial mounts. Consume it only when a matching row is applied or the
user commits a different eligible distance. Compare the final cursor or
draft with the current distance. Confirming the same usable fallback
in either editor keeps the stored bytes and the deferred row. Setup
can still enable that distance after clearance. The isolated controller never reads
preferences. An unrecognised mounted lens shows **Lens not supported**
on Fn1. A supported remount clears this notice to Off. The source
flag `sd` (event 72, state 96) identifies the
selected table. Show **SNAP TEST** throughout SD status and **TEST**
in both editors. Changing the source retires the old selection. A failed clock check or any
other withdrawal closes the strip, AF/MF editor or setup draft. New
arrows and dial turns go to stock. A press retains its owner
across a lens change under B4. Physical dial mapping, menu dispatch
and shutter handoff remain unverified.

Infinity uses host value `None`, event word `0xffffffff` and
the A3 field `0xffff`. The finite field is millimetres divided by five
without truncation. See [SF-006](../penf_snap_focus/SF-006.md#lens-focus-diagnostic-arguments).
The controller never interprets diagnostic text. The application must
supply the observed reply, identity, exact copy count and event order.
Supplying these in synthetic traces does not establish how to acquire
them on a body.

The [host mount](../penf_snap_focus/snap_focus_calibration.py) checks
each present BIN and SD row before any caller limit or distance filter.
With `radius = max(1, stored)`, require `radius <= pulse <= 65535 - radius`.
Invalid BIN rows are ignored. A malformed matching SD row vetoes BIN.
The [round 58 checks](ROUND-58.md) distinguish this eligibility rule
from raw START comparisons.

The adapter takes both the pulse and the inclusive tolerance from the
selected BIN or SD row. The host stores that limit in
`Calibration.observed_deviation`. The console JSON defaults a missing
`tolerance` to zero. A valid caller limit may narrow this window.
[Preparation](../penf_snap_focus/snap_focus_model.py) validates both
limits before taking the smaller and applying the [one-pulse minimum](../penf_snap_focus/SF-009.md#calibration).
An omitted session limit uses the row. Invalid explicit inputs fail
closed. START carries the row limit to the reference and GNU routine.
Both apply the same minimum after checking the field. A retry preserves
the resulting limit and deadline. Even if two rows overlap, only the
selected preset and a fresh reply for this attempt can establish Ready.

The Python target and the native controller both require an integer
tolerance of 0 through 65,535 pulses. A rejected START cancels any
previous confirmation and returns Unavailable. Raw `Event.pack()` still
requires unsigned 32-bit words. If a START tolerance cannot be encoded
as a word, `pack_for_controller()` sends 65,536, the first rejected
value, so the native controller receives the cancellation. The Python
target checks the original input. The trace hashes the actual ABI bytes.

The status words 0 through 6 correspond to Off, Focusing, Ready,
Unavailable, Focus error, Timed out and Out of tolerance. Statuses 7–9
mean **Lens not supported**, **Turn off touch shutter** and
**Turn off focus bracketing**. Snap text is English for every menu.
Only Ready
renders as confirmed. The controller adds both sides of the tolerance
comparison as unsigned 32-bit values to avoid subtraction underflow
at zero. With validated inputs each sum uses at most 17 bits.

### Native SD reader

[Round 60](ROUND-60.md) exercises the detached profile reader and
controller on GNU MN10300 with synthetic buffers. It validates the
[wire record](../penf_snap_focus/calibration_loading/README.md#file-proposal-and-failure-policy)
and both limits before applying `max(1, min(requested, stored))`.
A limit of 65535 leaves the stored deviation uncapped. The reader keeps
`(0, 0)` absent, rejects `(65535, 0)` and `(0, 1)`, and preserves
`(1, 0)` and `(65534, 0)`. For the [round 54 fixture](ROUND-54.md#stored-and-effective-tolerance),
a request of four and a stored deviation of zero produce a radius of
one. The supplied replies 1199 through 1201 pass with otherwise valid
evidence. The adjacent 1198 and 1202 fail. A stored five with a caller
limit of two includes both. Physical SD transfer and stock scheduling
remain open.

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
| Movie press `0x0200120a` without a shortcut assignment | Logical `0x50` | MOVIE |
| Play press `0x02000087` | Logical `0x4c` | PLAYBACK |
| Application sleep request `0x03000055` | Row `0x60dafc58`, session `sleep()` | SLEEP |

Bank and Myset use explicit observations. No physical binding is assumed.
Stock movie and playback entry are conservative warnings. Playback
translation has two rows at `0x609b5164` and `0x609b516c`. The virtual
adapter observes only the entry warning. It leaves the entire Play
button lifecycle to stock. The Movie pair at `0x609b51b4` and
`0x609b51bc` participates in [button ownership](#button-ownership)
when the key has a [shortcut assignment](#movie-button-assignments).

**Open physical questions on 3101.** Does the application receive a
phase with Play or a sleep request? Each phased Play press invokes C4
in the model. The raw body also rejects a phased sleep request while
delivering the sleep warning. Can stock deliver lens, MF or mode dial
codes as button edges with a matching release? C2 currently treats these
as atomic notices even if a phase tag is present. The [physical test
plan](../penf_snap_focus/physical/TEST-PLAN.md#what-would-close-each-open-question)
requires observations at the receiving boundary.

The [translator](../penf_snap_focus/check_focus_display.py) stops before
application handling. To repeat the four translations with
the pinned GNU engine and main image, run from the integration directory.

```sh
python3 -B - <<'PY'
from evidence import verify_stock
from check_focus_display import ui_translation
verify_stock()
print(ui_translation(0x0200120a, 0x50, "EV_PRESS_MOVIE_KEY"))
print(ui_translation(0x0201120a, 0x51, "EV_RELEASE_MOVIE_KEY"))
print(ui_translation(0x02000087, 0x4c, "EV_PRESS_PLAY_KEY"))
print(ui_translation(0x02010087, 0x4d, "EV_RELEASE_PLAY_KEY"))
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
shortcuts.

### Movie button assignments

The [3101 assignment study](afl_assignments/README.md#per-assignment-result)
maps logical `0x50` to application key `0x01000022` and setting 48 with
535 set to zero. In bounded GNU execution, ordinary action 7 with MF
composites 0 and 1 requested AEL alone. Composite 2 requested AFL alone
when the guard passed. A failed guard made no request. The target AF
context can remap to AFL. The [press and release cases](afl_assignments/README.md#press-and-release)
show a momentary AEL slot and a separate toggle that reads the current
level and clears that slot. These are service requests in supplied
application frames. They establish no movie entry or photo-mode notice.

For assigned Movie presses, both hosts use the current registration on
down `0x0200120a`, repeat, long press and release `0x0201120a`. They fall
back to the caller's lookup only when there is no registration.
A real change to the registration during a hold still invokes R2 if the
new assignment conflicts with the down. Every assigned press uses
the same lock path as the other keys, including C4 rejection. A verified
focus shortcut assigned before selection can be suppressed while Snap
is active. Registering it during a selection withdraws Snap and marks
`0x50` immediately. An ordinary stock
photo press and matching up can then retire the warning. While held,
the key blocks both `reconcile_focus()` and `Body.observe(Op.FOCUS_CLEAR)`.
After release, supply the independent witness, then a fresh MF clear.
Neither action starts Snap.

In settled photo mode an AEL hold takes the shared exposure slot.
A toggle with a known level and no outstanding hold reverses the level
once on down. For example, with action 8 on both keys and AEL initially
off, Fn3 → Movie → Fn3 predicts AEL(1), AEL(0), AEL(1). A denied AFL or
an unrelated assignment makes no lock request. None of these assignments
signals a mode change. R3 applies when the exposure effect is uncertain.

A bound repeat, long press or release follows the owner of `0x50`.
If both lookups are absent on a continuation, the live shortcut supplies
the binding. An orphan with an assignment or a second down during a
shortcut invokes C4. An independent mode indication always applies.

**Adapter contract for default REC.** Leave Movie unregistered and
supply no binding for recording. Registering `Binding("other")` selects
an unrelated function that requires pairing and leaves Snap active in
photo mode. The [paired test](test_lock_sequences.py) shows how that
registration suppresses the early movie warning.

With no assignment or live shortcut, each Movie event belongs to stock.
The [C4 exception](#shared-input-clock) requires a fresh sequence and
keeps the press table free. Each down (`edge=None` or `"down"` on
`0x50`) warns of a possible mode change and withdraws Snap.
Repeat, long press and up (including `0x0201120a`, logical `0x51`) only
advance the input clock. Starting and stopping recording without an
intervening up preserves every other hold, including a half-pressed
shutter. An invalid phase triggers C4 without a mode warning. An invalid
sequence on a recognizable down triggers C4 and still delivers the warning.

For example, after REC down at sequence 3 with generation 3, register
an AEL hold. Movie up at 4 with generation 3 still belongs to REC and
leaves the exposure level alone. The next Movie down uses AEL even if
that up never arrives. Only a matching positive 32-bit integer can
identify REC across reassignment. Without a match, an assigned edge
still needs a live shortcut under C2.

The [translation check](#remount-and-mode-indications) does not establish
which physical assignment will be active.
For keys with no verified physical edge use
`lock_edge` with the logical ID, never an inferred hardware event.

**Open physical questions on 3101.** Check both cases at the
[receiving application](../penf_snap_focus/physical/TEST-PLAN.md#what-would-close-each-open-question).

- After entering video mode, does the photo application receive Movie
  release `0x0201120a`? Record the recipient and timing relative to the
  stop press. The model preserves the shutter hold with or without that release.
- With Movie assigned to AEL in P/A/S/M, does a hold or toggle run AEL
  in still photo mode or enter movie mode? Does a photo-mode notice
  follow either action?

### Per-key state machine

The [input contract](#shared-input-clock) precedes service classification
even for direct lock calls. These rules apply to conforming histories.

1. **R1. Ownership.** While active, Snap consumes verified AFL, denied
   and inseparable actions. For a safe split only AEL runs. Exposure and
   unrelated actions pass through. Stock owns an inactive lock press.
   Only down can show a notice. A continuation follows the original owner.
2. **R2. Uncertainty.** A contradictory assignment, unknown route or
   shortcut conflict cannot predict service calls. Consider both possible
   effects. A missing continuation lookup uses the saved binding.
3. **R3. Exposure.** Uncertain exposure invalidates the latch and
   cleanup prediction. While active, a toggle with unknown direction
   withdraws Snap. Exposure uncertainty alone cannot certify or revoke
   independent focus clearance.
4. **R4. Lifetime.** Up ends the record. Only a matching stock photo
   release can end a focus warning outside sleep. C4 cannot certify
   cleanup. Sleep models the stock unlock. Focus reconciliation and
   a later manual clear remain separate requirements.

### Fn1 and Fn2 as Snap shortcuts

**B1 applies to the actual press.** In photo mode, a fresh assigned
Fn1 or Fn2 down gives Snap the shortcut until release, even if Snap was
off or the action failed. An explicit repeat keeps the owner. A second
down triggers C4.
Removing the assignment, disabling Snap or receiving a focus warning
during the hold leaves this ownership intact. Conversely, assigning
the shortcut during a pass-through press does not take its release.

**Of the two shortcuts, only Fn1 dismisses an ordinary Unavailable notice.**
In the historical cycling mode, while Snap is inactive, Fn2 advances to the next available distance
and keeps the notice visible. For example, with the MF clutch engaged,
a failed Fn1 selection shows `SNAP 2.0 m` and **Unavailable**. Fn2 changes
the label to `SNAP 3.0 m`. It sends neither START nor DISABLE while the
notice is present. Repeat, long and up preserve the new distance and
the notice. A fresh Fn1 down dismisses it without granting clearance.
Release Fn1 and press again to request the selected distance. The
request still needs a clear switch and valid calibration. With an active
selection, a change of preset still requires a new request and can fail.

**R4 keeps warnings separate from ownership.** The assignment setter
refuses a registered stock binding or a live lock record on either
shortcut. Setup OK drops the draft under the same conditions. A residual
`focus_keys` warning alone permits assignment. Neither assigning a
shortcut nor using it resolves a stock warning. If Fn1 previously
requested stock AFL and its up had no sequence, the preview shows
**Unavailable**. Fn1 cannot dismiss that indication or start a target
during an input fault. A separate focus warning during a conforming
Snap hold leaves the release with Snap.

To recover, return the key to stock. With a [known assignment](#focus-conflicts-and-exposure-uncertainty),
deliver an ordered press and matching release in settled photo mode.
Otherwise use sleep and re-establish photo mode and the mount.
A tap in video or during a mode change belongs
to that context. Its release cannot resolve an earlier photo warning.
A matching release for an existing photo lock still follows its owner
across the change. Both recovery paths need independent focus
reconciliation, a later clear MF switch observation and a new selection.

The adapters model a [stock assignment change](afl_assignments/README.md#changing-an-fn-assignment)
separately from a key release. With `assigned = False`, register an
effective lock using `bind_lock(key, Binding(9))`. The lookup survives
release and sleep. Once the key is up and an external observer verifies
removal of that lock assignment, call `bind_lock(key, None)`. This removes
only the registered lookup. A missing lookup on an input edge has no such
effect. A held key or an absent registration makes removal invalid.
Once both shortcuts are free, use setup OK or `assigned = True`. This
assumes a verified assignment change and exclusive control of both
shortcuts in the current context. The simulation writes no stock setting.

Both adapters use the [same button rules](#button-ownership).
Releasing a shortcut cannot certify stock cleanup. The [tap fixture](workflow.py)
supplies two fresh sequence numbers and uses the first as the generation
on both edges. Omission and explicit `None` have the same C4 outcome.

### Lock inputs in the proposed setup menu

**Stock evidence on 3101.** The [input checks](BOUNDARIES.md#inputs)
verify Menu, OK and the arrows through translation. They stop short of
application dispatch. In the [stock language menu](afl_assignments/NOTICE.md#how-the-camera-chooses-a-language),
the constructor stores the current index in the menu object. In bounded
GNU runs, a separate confirmation event uses the selected index in
both menu orders and stops before the setting write. These observations
distinguish editing from applying a choice. They establish no AFL cleanup.
The [assignment study](afl_assignments/README.md#press-and-release)
found a separate held-action array and a new profile lookup on release.
In the changed-profile controls an up can address the other service
and leave the original slot occupied. The [Fn setting lookup](afl_assignments/README.md#changing-an-fn-assignment)
provides no evidence that changing a setting resolves held work.
The Snap submenu below is a historical model with no stock binding.
The [2026-12-22 design](../../docs/focus/pen-f/SNAP_UI_DESIGN.md) uses
a stock AF/MF row and [two Button Function entries](../penf_snap_focus/MENU-STUDY.md#adding-snap-entries).
The draft's OK and Menu rules do not apply to the live distance strip.

**Model decision.** In [the setup workflow](workflow.py), explicit
`open_setup()` starts a draft, Menu cancels it and OK applies it.
Opening the draft preserves a live photo request and its deadline.
Both adapters keep their own draft using the same editing rules. A
fresh OK applies the enabled flag, preset and assignment. The body
saves a changed distance in its isolated record. The session needs the matching
calibration and tolerance on an OK that starts or replaces a request.
A stock Menu press alone never establishes this context.

After an ordinary interruption, setup opens with Snap disabled.
Enabling it and pressing OK requests the selected distance even if
it is unchanged. With a clear switch and a valid row the request
starts in Focusing. An engaged clutch keeps Snap unavailable.
OK with Snap disabled turns it off. Menu discards the draft and
preserves the original notice. [The setup histories](CONTRACT-ORACLE.md#round-thirty-two)
check these exits separately from C4, which prevents setup entry.

Both adapters reserve navigation for the open draft. An arrow press
that moved a row owns its up even after cancellation. A residual AFL
warning cannot divert that release or prevent the next press from
moving the row. New Fn shortcuts and photo lock services are ineligible
while editing. A matching continuation of an existing lock follows its
original owner. New locks in video, during a mode transition or in setup
cannot witness photo cleanup, even when released back in photo.
An unnumbered arrow, OK or Menu invokes C4. No partial change survives.
Both adapters reserve the setup dials (`0xAD` and `0xAE`) on a valid
turn. An invalid delta leaves the draft unchanged and advances the
clock. A timing anomaly passes the turn to stock and drops the draft.
Outside setup, valid turns advance input order and pass through.

For any press that reaches lock classification during setup,
a focus, mixed, split or unknown route can affect focus even before
the first selection. Both adapters discard the draft, withdraw any live
selection and record the conflict before passing the press to stock.
Holding AFL across a numbered OK cannot start Snap. The model predicts
no service call in setup. Recovery requires a matching, observed stock
photo pair or sleep, then independent reconciliation and a fresh switch clear.
Mode indications, lens loss, manual takeover and escaped focus work
discard the draft. [Physical menu dispatch and cleanup](../penf_snap_focus/physical/TEST-PLAN.md#what-would-close-each-open-question)
remain unknown.

### Input counter and sleep

**Static evidence, E122 3101.** The main block at CPU base `0x60021020`
has SHA-256 `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4`.
The four eight-byte rows at `0x609b5194..0x609b51b4` (end exclusive)
pair raw event codes with logical IDs `0x5c/0x5d` and `0x60/0x61`.
Their word widths establish the format of these constants only.
The [held array](afl_assignments/README.md#press-and-release) stores
action and key. Five literal matches for its base `0x619a8d24` fall
inside the reviewed assignment windows. The word at `0x61896e60`
called a counter in the [sleep fixture](afl_assignments/sleep.py) has
three literal matches in the sleep windows and none in the Fn or
assignment windows. The [boot model](../../tools/penf_boot_emulator.py)
also supplies four raw input channels at `0x6019d399/0x6019d3a7`.
Neither candidate establishes a shared key and switch sequence, its
width or a reset point. Literal searches miss computed references.
The [deferred callback](../penf_snap_focus/fn_release/README.md#static-gnu-inspection)
still lacks a verified still-photo consumer.

Repeat the static check from the repository root. This verifies 70 Fn,
77 assignment and 22 sleep window hashes before inspecting references.
No processor instructions execute in this check.

```sh
PYTHONPATH=tools:research/penf_snap_focus python3 -B - <<'PY'
import json, struct
from pathlib import Path
from check_focus_landmarks import verify_preimages
from penf_disasm import BASE, DEFAULT_IMAGE, MAIN_SHA256, refs, sha256

image = DEFAULT_IMAGE.read_bytes()
assert sha256(image) == MAIN_SHA256
sites = {v: refs(image, v)[0] for v in (0x619a8d24, 0x61896e60)}
for path in ("penf_snap_focus/fn_release/evidence.json",
             "penf_snap_integration/afl_assignments/evidence.json",
             "penf_snap_integration/afl_assignments/sleep.json"):
    rows = json.loads((Path("research") / path).read_bytes())["windows"]
    verify_preimages(image, rows)
    for value, hits in sites.items():
        print(path, len(rows), hex(value), [hex(a) for a in hits if any(
            int(r["start"], 16) <= a and a + 4 <= int(r["end"], 16) for r in rows)])
for a in range(0x609b50ac, 0x609b54dc, 8):
    raw, key = struct.unpack_from("<II", image, a - BASE)
    if key in (0x5c, 0x5d, 0x60, 0x61):
        print(hex(a), hex(raw), hex(key))
PY
```

**Model assumption.** Input IDs range from 1 to `0xffffffff`. A smaller
ID could be a delayed event. It cannot prove a wrap, authorize a new
press or establish clearance. R2 still applies to possible lock effects.
After a wrap or reset, use `Body.enter("sleep", inputs_drained=True)`
or `SnapFocusSession.sleep(inputs_drained=True)` only when old input
delivery has ended. The body also accepts this evidence at restart.
Sleep retires holds and the lens session. Only literal `True` resets
the input clock to zero. Controller IDs and a pending focus block
survive. Re-establish photo mode, the mount, any required focus witness
and a fresh switch level before selecting again.

**Physical questions.** Identify the source of order, its width and
reset conditions. Check delivery across wrap, sleep and restart,
including delayed Fn releases and switch samples. Establish whether
the producer and every deferred consumer have drained before reusing
IDs. Until then, ordinary wake retains the old input boundary.

### Focus conflicts and exposure uncertainty

Registering a possible focus assignment while Snap is active or the
key is held withdraws Snap and marks that key as conflicting. A first
assignment and a replacement have the same effect. This applies to
AFL, mixed, split and unknown routes. Registration alone neither
creates a press nor advances the input clock. A verified exposure-only
or unrelated assignment introduces no focus conflict.

For a newly assigned `focus`, `mixed` or `split` action, one observed
stock press and matching release in settled photo mode clears that
key's warning. If `Binding.resolve` returns `unknown` (for example,
`mf=False`, `current=False` or an unrecognised context), `_uncertain`
records the press with `observed=False`. Its release retires the press
but leaves the key in `focus_keys`. While the assignment remains
unknown, only sleep clears that warning.

Possible stock AFL withdraws the selection and marks the key as
conflicting. This includes unknown assignments and unverified overrides.
The observed arrow navigation override is unrelated. A contradictory
or unordered up can leave a conflict after ownership ends. Only an
ordered, unconflicted release matching a stock photo record on that
key or sleep clears the warning. A fresh down, removing an assignment
and releasing a key with no record all leave it in place. An independent
focus witness and then a new clear switch level are still required.
A confirmed AEL-only route cannot acquire a focus conflict through a
timing or generation error alone.

[Changed releases](afl_assignments/README.md#press-and-release) can
address the opposite service. Stock may already have acted on an
ambiguous up, so predicting the old cleanup on a later up would be
unsafe. [Two-key execution](afl_assignments/README.md#a-hold-and-a-toggle-on-different-keys)
shows one AEL slot. A successful hold replaces that slot and a stock
toggle clears it. Neither changes the other key's owner or AFL work.
While a hold occupies the slot the toggle getter remains unverified.
A toggle blocked by Snap before dispatch leaves the slot alone. A C4
rejection goes to stock and discards any outstanding slot. If that
input could affect exposure, the level becomes unknown even with no
slot. A new possible exposure press in setup or outside settled photo
mode also leaves the level unknown, since stock dispatch there is
unverified. A fresh level observation or
a complete new hold and release can resolve exposure without sleep.
The initial off level and [sleep unlock](afl_assignments/README.md#sleep-and-the-ael-toggle)
are modeled inputs. Combined actions remain hypothetical.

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

### Clearing-site audit

The [raw body](body.py) with either controller and the [logical session](../penf_snap_focus/snap_focus_session.py)
share [LockInputs and Locks](../penf_snap_focus/snap_focus_locks.py).
The [stock oracle](lock_oracle.py) tracks the same evidence with
symbolic assignments. Both start with AEL off and no conflicts.
AEL can also be explicitly seeded in the assignment matrix.

| Site | Rule and effect |
| --- | --- |
| `Locks.edge` | R1 and R4. Only a matching, observed stock photo release on an unchanged assignment can remove that key's focus warning. |
| `Locks._down` and `Locks._release` | R3. A successful hold or toggle supplies the level. Only the key holding the exposure slot predicts AEL off on release. Failure leaves the affected level uncertain. |
| `Locks._uncertain` | R2. Ambiguous assignments preserve the owner and can invalidate exposure or add a focus warning. |
| `Locks.reject` | C4. Clear every press, discard any pending exposure cleanup and keep focus warnings. A possible stock AFL down adds a warning. |
| `Locks.sleep` | R4. Clear the holds and key warnings and model stock unlock. The separate focus and input blocks survive. |

Assignment changes, OK, disable and a new selection cannot remove those
warnings. Both adapters require the warning set to be empty before
accepting an independent focus witness. The [reference](reference.py)
and [GNU controller](native_controller.py) require an ordered FOCUS_CLEAR
for the current session. A later fresh MF clearance is still necessary.

### Lock handling at the deadline

At the deadline any earlier Ready expires. The selection still owns
MF. R1 suppresses a verified AFL press and its matching release.
**Timed out** takes priority over a transient notice. A transfer
failure keeps **Focus error** even after the deadline.
Blocking AFL never extends the deadline. Fn1 disables the selection and a
subsequent stock press follows its normal route. Fn2 can start
a fresh attempt for a different preset.

The [boundary test](test_lock_sequences.py) delivers AFL one tick before,
at and one tick after expiry from Focusing, Ready and transfer failure.
Controller ticks have no measured relationship to camera time.

### Lock comparison coverage

[Lock checks](lock_checks.py) derive expected calls from the
[stock observations](afl_assignments/evidence.json). Each of 209 ordinary
pairs, 36 changed releases and 158 alternate handlers runs Off, Focusing,
Ready and in transfer error. The routing matrix also covers 12 synthetic
lock histories, 10 recovery cases, 24 arrow and movie histories, 30
initially inactive cases and 72 notice comparisons. The checks include
the reference and isolated GNU controller. Neither executes raw key code.

The [host generators](ROUND-49.md#lock-comparisons) inject
488,048 faulty deliveries at 20,952 positions in conforming button and
lock histories. They compare both adapters against two independent
oracles after each step, including 574,880 releases after withdrawal.
The lock walks cover photo, video, a pending mode change and a return
to photo with a key held. A [separate matrix](ROUND-50.md#photo-presses) varies the handler,
the results on down and up independently and the mode at release.
In [12,288 additional histories](ROUND-49.md#additional-host-checks),
one press starts in photo and the other in video or during a pending
dial change. Both remain held through the return to photo. The
[test](test_lock_sequences.py) checks the original context of each
press before releasing both keys in either order. These histories add
no injected faults.
Opening setup, switching assignments, focus reconciliation and sleep
have additional targeted tests. No physical input ordering, timing,
movement or exposure behavior is established.

## Differential evidence

[reference.py](reference.py) uses the existing
[Python controller](../penf_snap_focus/snap_focus_controller.py)
with immutable target, stop, query and copy objects. The adapter supplies
the additional A3 echo rule and record validation. Both layers enforce the
two-retry limit. The
controller retires the stop and query on movement. A synthetic trace supplies current IDs by default,
and adversarial cases override each one. The native function receives the
event and previous state only. It cannot read the Python decision.

[traces.py](traces.py) compares status, lens clearance, sequence,
session, attempt, activation, A3 field, retries, transfer success, stop,
target, tolerance, confirmation sequence, both switch sequences, mode and focus blocks,
clock, copy, pulse, queue, terminal flag, eligibility mask and
deadline after each event. The trace digest covers
the ordered input records and expected statuses. The comparison includes
all 120 permutations of A3 completion, stop, activation, copy and callback
without producer evidence. Only one order qualifies. The successful ACK
must precede the stop, the stop must precede activation and the live copy
must precede the successful callback. A matching position from a query
that started without a post-ACK stop remains pending.

The 685 scenarios contain 9,262 events. For each of the seven presets,
two additional cases check a one-pulse match at zero and a two-pulse
miss at 65,535 with zero recorded deviation. The 82 safety histories cover
all 12 combinations of 427, 605 and 864, missing evidence, grey
confirmations, touch messages and unordered notifications. Ten check
the remaining setting, automatic return to Off and fresh start. Five idle
gaps recover without FOCUS_CLEAR. Four explicit work notices still
block a new attempt after a gap until reconciliation. The 28 availability cases
cross all seven distances with an invalid mask, a missing bit, a single
eligible bit or no bits. The 19 `callback_checks` histories
cover missing, late and tied deliveries with and without producer evidence. After
QUERY 10, COPY 11 and ENQUEUE 12, CALLBACK 11 leaves the query open for
CALLBACK 13. An ordered error, an insertion before the copy or a full queue
with no later acceptance makes the first ordered callback terminal without
confirmation. The [direct controller test](../penf_snap_focus/test_snap_focus_controller.py)
and [adapter comparison](test_controller.py) exercise the same ordering
with immutable observations. In four added histories SWITCH 13 overtakes
CALLBACK 12 or 13 after COPY 11. Success and error both leave the query
open for CALLBACK 14. In two histories an unnumbered foreign callback
leaves the live query intact. An unnumbered match then closes it with
no confirmation. Both carry zero in the ABI sequence word.
The [independent comparison](readiness/PLAN.md) checks
the controller, both adapters, the reference and the GNU routine at
every step.

The remaining groups include 58 AFL histories, six remount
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
with a drained SAFETY sample at 2 and clearance at 3. The baseline path uses the following source sequences.

| Idle | START | ACK | STOP | QUERY | COPY | CALLBACK | Idle | Clear | Idle |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 5 | 7 | 9 | 11 | 13 | 15 | 17 | 19 | 21 | 23 |

Insert one MOVEMENT, LOST or engaged SWITCH at each sequence from 3
through 24. Even numbers test gaps and odd numbers test ties. Deliver
each at all 11 positions before, between and after the ten steps.
Every press reaches both input adapters. The test retains the original
response IDs after withdrawal. It checks status, active state, mode,
notice and the displayed indication against an independent expectation.
For controllers without a UI it projects the status and attempt onto
the same C-AF and MF modes. Both the raw trace and the virtual body run
on GNU MN10300 with `--native` or `--controller-only`.

For the raw controller alone, the first 726 cases cover 10,164 raw events. A separate set of 11
cases inserts an unsequenced SWITCH at each delivery point. All end
Unavailable. Two more start with mount 1, sample 2, clear 3 and a missing sequence.
The real press at 4 reaches Unavailable. In the other case the real clear
at 4 permits a press at 6 to enter Focusing. Neither path loses event 4.

The 739 cases cover 10,329 raw controller events. Controller totals are 424 Unavailable, 129
Focusing, 108 Off and 78 Ready. Off means the critical input overtook
the press. Every Ready result has movement strictly before the qualifying
stop. No loss, takeover or movement at or after the stop leaves Ready.
The host expectation separately applies C1–C4 to the press at 7, the
level at 21 and the inserted input. A fault withdraws Snap. A later
valid clearance can leave the host Off if the mount survived. The
test checks both host clocks and fault flags in addition to the UI.
These are synthetic delivery orders. Physical scheduling remains unknown.

Synthetic fixture pulses, a one-pulse tolerance, the 100-tick request
budget and the two-retry policy are test choices. None is a measured
property of the M.Zuiko 17 mm f/1.8. Physical focus accuracy, motor
stop, motion limits and interoperability remain open.
