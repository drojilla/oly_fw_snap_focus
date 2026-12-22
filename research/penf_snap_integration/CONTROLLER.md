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
The output is 1,940 bytes regardless of the event. The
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

### Shared input clock

The [raw body](body.py) and [logical session](../penf_snap_focus/snap_focus_session.py)
keep the same high-water mark for a given input stream. For every
recognized control, a positive unsigned 32-bit integer above the current
mark advances it, including a press or turn passed to stock. Missing,
malformed, tied and older stamps leave the mark unchanged. A boolean is
invalid. An unknown event cannot reserve an ID. Only a proven queue drain
permits [resetting the counter](#input-counter-and-sleep).

| Input | Effect in both adapters |
| --- | --- |
| Main and sub dials | Record a fresh stamp even for a rejected delta. Setup owns every turn. Only an integer step of +1 or −1 on a fresh turn edits the draft. |
| Focus and zoom rings | Pass through and order subsequent keys. A turn alone supplies no direction or proof of focus. |
| Arrows, Fn keys, OK and Menu | Track each press, including stock and unnumbered presses. Only a fresh press can start or apply a selection. Local unnumbered navigation can edit the open draft. A delayed release belongs to its own press. |
| Both shutter stages | Pass down and up through to stock. A press without independent focus continuity withdraws Snap even when unnumbered. |
| Assigned locks and movie shortcut | Follow the original owner through release. Use the same input mark for press eligibility and keep uncertain work blocked. |
| Mode dial, playback, movie, sleep, lens and MF indications | Stock retains the event. Invalidate affected evidence even without a new ID. Neither logical MF indication (`0xE7`, `0xE8`) grants clearance. |

For example, after a turn at 8 the press at 7 cannot start or dismiss
Snap, even when the dial belonged to stock or delivered a two-detent
delta. [Paired histories](readiness/adapter_inputs.py) check the raw
routing result against `SnapFocusSession.last_consumed`. The return
value of `key_event` remains the optional controller request.

The input counter is independent of controller order and elapsed time. Supply
`input_sequence` to `Body.observe` or `Body.attach` when the lens observation
also has a position in that stream. Movement in both `Body.observe`
and `SnapFocusSession.observe_movement` has independent controller order
by default. Pass an explicit `input_sequence` when the movement also
orders keys, as in the interruption experiment. Neither a supplied
nor a generated trace ID can supply that stamp. This lets the adapter reject an
overtaken press without comparing independent hardware clocks. When the
mount has a known input sequence, both the body and session require the
first clear level to follow it strictly. With a missing or delayed stamp
they retain the highest observed input sequence as a lower bound. A
session token must identify the mount at acquisition. Retagging a queued
snapshot at delivery would violate that assumption.
A caller of `Body.manual` must supply a valid `sequence` for clearance.
When a switch also has an independently known position in the controller
stream, supply it as `controller_sequence` to both `Body.manual` and
`SnapFocusSession.manual_switch`. A key ID alone cannot order a callback.
The virtual body generates its own next trace ID when that argument is
omitted. A session without that timestamp applies only the input observation.
`Trace.send` generates ordered test inputs when `seq` is omitted. An explicit
`None` simulates missing source data.

### Button ownership

These are host rules for the proposed controls on E122 3101. The
translator supplies press and release codes and dial changes. The test
producer can separately identify a press generation, repeat or long
press. Their availability on a camera is unknown. Assigned lock work
still follows [R1–R4](#per-key-state-machine).

1. **B1. Decide once per press.** A down gives one key generation to
   Snap or stock. Its repeat, long press and up follow that owner across
   context changes without repeating the action. An up ends its own
   generation even with an older, tied, malformed or missing stamp.
   A duplicate or delayed up for that generation cannot release another.
2. **B2. Order inputs independently.** Only a fresh positive 32-bit
   input sequence advances the shared clock. A controller tick, movement
   ID, generation tag or local change of context cannot advance it. Only
   a fresh assigned photo Fn down can toggle Snap or cycle the distance.
3. **B3. Reserve setup navigation.** While the draft is open, Snap owns
   new arrows, OK, Menu and both dials regardless of order. An older,
   tied or malformed press leaves the draft unchanged. A missing stamp
   permits local arrow editing or cancellation with OK or Menu. Only
   fresh OK can apply. Each dial turn is atomic and only a fresh signed
   unit step edits. Earlier stock presses retain their continuations.
4. **B4. Recover independently per key.** Sleep clears all press state.
   Opening or closing setup lets a new down replace a lost hold. Neither
   transition transfers an existing continuation to the new context.
   Releasing a key never requires a higher stamp to rearm it.

For both adapters, supply the same positive 32-bit `generation` on all edges
of a press when deliveries may overlap. Tags are unique per key until
sleep. A fresh numbered down can use its own stamp as the default tag.
The host remembers one owner per numbered generation until sleep solely
to route late copies. The history grows with the number of presses.
A physical implementation would need a proven delivery bound to discard
old tags safely. Only a live press can be released. An untagged up,
`edge="repeat"` or `edge="long"` refers to the current press. After a
lost up, supply a new generation or `edge="down"` to identify a new
press even in the same context. Otherwise repeated press codes during
the same hold are repeats. A new setup context or the first ordered
press after an unordered down also starts a new hold. Untagged events
cannot disambiguate overlapping generations from stamps alone. With no
live press, an exact copy of the last untagged up keeps the original
owner until the next down or sleep.

For example, stock can receive Menu at 7 before setup opens. A new
unnumbered Menu down with generation 8 cancels the draft locally.
A delayed up labeled generation 7 goes to stock and leaves 8 held.
The up for 8 stays with Snap even though setup is closed. Neither
generation tag reserves an input ID. These transitions run on the host
in the [button comparison](PLAN.md#round-twenty-two-digest-changes).

### Sequence synthesis audit

**An unsequenced event may close or reject only the state it unambiguously
belongs to. It never advances shared order or reserves a future ID.**
This applies to the controller, both input adapters and each key's last
numbered edge. The independent delivery time still checks expiry and
rollback. A missing stamp cannot confirm a position, qualify a new mount
or certify stock cleanup.

| Site | Source of order and justification |
| --- | --- |
| [Python controller](../penf_snap_focus/snap_focus_controller.py), `begin`, `_Order.advance`, `_LiveQuery` | Submission initializes the attempt boundary. Only a supplied later integer advances it, including on an ordered foreign delivery. Request and retry increments distinguish local handles and retries only. |
| `complete_query` | After the time check, a missing ID, zero or any value outside the positive unsigned 32-bit integer domain closes only the exact unfinished query object without advancing order. A foreign, retired or duplicate callback leaves the slot alone. A stale positive ID cannot close a query. |
| [Session](../penf_snap_focus/snap_focus_session.py), lens, mode, switch, movement, lock and takeover inputs | Maxima retain actual supplied stamps. A snapshot of the key clock provides a lower bound for later switch clearance. Zero initializes the key clock and a proven queue drain permits reset. Lens session counters name objects only. |
| [Both adapters](../penf_snap_focus/snap_focus_locks.py), `_route_control` and `Locks.edge` | Local ownership pairs an unnumbered menu down with its up. Neither edge writes a clock or per-key order without a stamp. Zero is the empty lower bound. A missing lock generation stays unknown. Button, selection and notice generations identify local lifetimes only. |
| [Body](body.py), `route` | Only an omitted virtual Fn down explicitly requests the next synthetic key ID. Explicit `None` cannot start a shortcut. Dial changes and pass-through edges receive no substitute ID. Raw mode, switch and loss notices have no controller stamp and can only withdraw. |
| `Body.attach`, `manual`, `observe`, `_lock_context`, `enter` | Input maxima use supplied stamps. Switch snapshots and drained resets follow the session rule. A lock's time check repeats the current controller ID for a clock-only tick. An omitted controller stamp on a modeled mount or ordered switch requests a trace fixture. Explicit `None` cannot establish either. |
| [Trace builder](traces.py), [workflow](workflow.py) and [console](lab.py) | Omission in `Trace.send` requests a new ordered simulation event. It stops at the unsigned limit. Fixtures explicitly number taps, dial edits, levels and lock edges. The independent default time step and selection deadline are ticks. |
| [ABI](protocol.py), [reference](reference.py) and [GNU routine](native_controller.py) | Removed `last_seq + 1` from callback conversion. Sequence zero denotes a withdrawal or a terminal rejection. A zero-ID CALLBACK checks time, session, attempt, activation and the finished flag. It can only close that query, even with result zero. Maxima and the native ordered branch advance only on supplied higher IDs. Zero also marks absent identities. Retry count and queue evidence cannot assign IDs. |
| [Readiness generator](readiness/histories.py), [lock generator](test_lock_sequences.py) and their oracles | Only the producer of a numbered test input allocates the next ID. Missing deliveries leave it available. Deliberate gaps, ties and reversals test independently supplied order. The [historical replay](readiness/replay_base.py) excludes histories unsupported by the old record ABI. |

With submission 1, ACK 2, stop 3, activation 4 and copy 5, an unidentified
callback leaves 6 available for the real confirmation. A matching unnumbered
callback instead leaves 6 available for a new activation. Neither case
extends the deadline. The [readiness checks](test_readiness.py) compare
the boundaries before and after each missing ID.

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
| CALLBACK | Use the first ordered terminal result. Older or tied numbered deliveries only check the clock. An unnumbered match closes the query without confirmation. Require success, a valid copy and a stop strictly between the successful ACK and query activation. Compare the pulse against the inclusive tolerance interval. |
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

The input clock advances only on positive unsigned 32-bit sequences.
Fresh means strictly above that clock. A down's sequence is its generation.
An explicit generation must be valid and identify that down. Compare the
whole assignment except the service result. A missing follow-up lookup
uses the stored binding. An unassigned key outside lock routing remains
a normal control.

1. **R1, ownership.** From idle, a fresh, current, conflict-free down
   with a known route establishes one owner. With Snap active, consume
   AFL, denied and inseparable actions. For a safe split, run only AEL.
   Pass exposure and unrelated actions through. With Snap off, stock
   owns a lock press. A matching up follows its owner across disable or
   selection changes. Matching repeats and long events run nothing.
   Only the original down can display a notice. A valid up whose source
   sequence precedes the held generation cannot release that press.
   Ignore it, retaining the current routing decision, AEL slot and level.
   For a Snap owner this keeps both a duplicate up and the real release
   from reaching stock.
2. **R2, uncertainty.** Pass ambiguous edges to stock without predicting
   calls. This includes an up after the down but behind another key,
   tied or unsequenced input, contradictory generation or binding,
   shortcut conflicts, unknown routes, orphan events and a new down
   before release. After excluding older releases under R1, only an
   exact replay of a Snap down or a consistent continuation with an
   explicit matching generation can retain Snap ownership without
   fresh order. Consider both routes when assessing possible effects.
3. **R3, exposure.** An incompletely observed stock operation that
   could affect AEL invalidates the level and the predicted AEL cleanup.
   Only successful, ordered, classified operations supply a new level.
   An otherwise classified toggle with unknown direction passes through
   while off. While active, Snap owns that toggle, runs nothing and
   withdraws. Exposure uncertainty alone never prevents focus clearance.
4. **R4, lifetime.** Except for an up proven to predate the press, an
   up retires the lock record. A missing stamp cannot prove age or
   certify cleanup. An ambiguous press leaves only stock ownership
   with no predicted cleanup. A new down replaces the old record
   even after a lost up. Sleep clears keys
   and models the stock sleep unlock. Neither disable nor start invents
   a release. The clock survives sleep unless the adapter has independent
   evidence that the old input stream has drained.

### Fn1 and Fn2 as Snap shortcuts

**B1 applies to the actual press.** In photo mode, a fresh assigned
Fn1 or Fn2 down gives Snap the shortcut until release, even if Snap was
off or the action failed. A repeated down cannot toggle or cycle twice.
Removing the assignment, disabling Snap or receiving a focus warning
during the hold leaves this ownership intact. Conversely, assigning
the shortcut during a pass-through press does not take its release.

**R4 keeps warnings separate from ownership.** The assignment setter
refuses a registered stock binding or a live lock record on either
shortcut. Setup OK drops the draft under the same conditions. A residual
`focus_keys` warning alone permits assignment. Neither assigning a
shortcut nor using it resolves a stock warning. If Fn1 previously
requested stock AFL and its up had no sequence, a Snap start shows
**Unavailable** and creates no target. Dismissing that indication and
trying again leaves the warning in place. A warning during a Snap hold
also leaves the release with Snap.

To recover, return the key to stock and deliver an ordered press and
matching release in settled photo mode, or use sleep and re-establish
photo mode and the mount. A tap in video or during a mode change belongs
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
Releasing a shortcut cannot certify stock cleanup. A missing down ID
cannot start Snap. In the virtual body,
omitting the argument on a shortcut press requests a synthetic ID.
An explicit `None` supplies missing data. The [tap fixture](workflow.py)
supplies consecutive IDs for both edges.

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
The [Snap submenu](variants/README.md) has no verified stock binding.

**Model decision.** In [the setup workflow](workflow.py), explicit
`open_setup()` starts a draft, Menu cancels it and OK applies it.
Opening the draft preserves a live photo request and its deadline.
Both adapters keep their own draft using the same editing rules. A
fresh OK applies the enabled flag, preset and assignment. The body
saves the distance in its isolated record. The session needs the matching
calibration and tolerance on an OK that starts or replaces a request.
A stock Menu press alone never establishes this context.

Both adapters reserve navigation for the open draft. An arrow press
that moved a row owns its up even after cancellation. A residual AFL
warning cannot divert that release or prevent the next press from
moving the row. New Fn shortcuts and photo lock services are ineligible
while editing. A matching continuation of an existing lock follows its
original owner. New locks in video, during a mode transition or in setup
cannot witness photo cleanup, even when released back in photo.
An unnumbered arrow can edit only the open draft. An unnumbered OK or
Menu closes it without applying changes. A fresh OK is required to
commit. With key clock 6, an unnumbered OK leaves both the clock and
the previous OK stamp intact. Release 7 ends the hold.

Both adapters own the setup dials (`0xAD` and `0xAE`). A missing,
invalid, tied or older sequence consumes the turn without changing the
draft or any clock. On a fresh turn the [shared input clock](#shared-input-clock)
advances even for a rejected delta. Multiple detents, zero, a missing
direction, floats and booleans leave the draft unchanged. Outside
setup, the dials pass through to stock.

An arrow reserved for navigation stays consumed even if its down is
stale. For any press that reaches lock classification during setup,
a focus, mixed, split or unknown route can affect focus even before
the first selection. Both adapters discard the draft, withdraw any live
selection and record the conflict before passing the press to stock.
Holding AFL across a numbered OK cannot start Snap. The model predicts
no service call in setup. Recovery requires a matching stock photo pair, independent
reconciliation and a fresh switch clear.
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
A rejected toggle leaves the slot alone. A fresh level observation or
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
The [oracle](lock_oracle.py) tracks the same evidence independently.
`conflicting` is derived from `focus_keys`. The oracle calls this set
`blocked`. The exposure level `latched` (oracle `exposure`) is separate.
`False` means known off and `None` means unknown. Neither value certifies
that AFL stopped.

| Site | Rule and effect |
| --- | --- |
| `Locks.__init__` and `Oracle` defaults | A new fixture assumes no held keys, no warnings and AEL off. The assignment matrix in `lock_checks.lock_matrix` can seed a stock level before the press. |
| `Locks.edge` at `released` | R1, R2 and R4. Require a fresh up, matching generation if supplied, no conflict and a matching stock record from photo, including an uncertain one. The press stores its origin. An orphan up, even with an ordinary navigation lookup after unbinding, cannot discard a warning. |
| `Oracle.edge` in the ordered continuation and fallback branches | R1 and R2. Both require a matching record outside the oracle's set of non-photo presses. Only an observed stock owner predicts cleanup. An ordered matching up of an uncertain stock record can end the conflict without predicting a call. |
| `Locks.sleep` via `Body.observe(SLEEP)` or `SnapFocusSession.mode_indication("sleep")`, and the sleep branch in `LockSequences.step` | R4. Clear all warnings and holds, reset AEL to off and empty the slot. The generator constructs a new oracle carrying the pending focus block. Restart uses sleep. |
| `Locks._down` and `Oracle.edge` on a classified press | R1 and R3. A successful toggle can turn AEL off. A successful hold or toggle supplies its level, including the exposure part of a safe split. An unsuccessful service, a stock toggle with unknown direction or an inseparable stock action invalidates the level. An active blind toggle runs no service. |
| `Locks._release` and `Oracle.edge` on a matching release | R1 and R3. Only the key holding the exposure slot predicts AEL off. Failure leaves the level unknown. This includes a split where Snap consumed AFL but stock ran AEL. |
| `Locks._uncertain` and the fallback in `Oracle.edge` | R2 and R3. If either route could have changed exposure, drop both the level and the predicted cleanup. |
| `Locks.edge` and `Oracle.edge` on an identified but unordered Snap up | R2 and R3. A split can still own the exposure slot. Invalidate that prediction without asserting an unlock. |
| `LockInputs.lock_edge` with an invalid source | R2. No usable key identity exists. Invalidate the exposure prediction and withdraw focus. The oracle generates known source IDs only. |

`Body.route`, `SnapFocusSession.key_event`, `Oracle.shortcut`, the shared
assignment setter, setup OK and `bind_lock` (including removal) have no clearing authority.
A rebind can add a warning during a blocked lock press. Its matching
Snap up ends the press and preserves the warning, even when a split
also releases AEL. Start and disable can cancel transient
messages without changing either kind of lock evidence.

`Body.observe` gates FOCUS_CLEAR and `SnapFocusSession.reconcile_focus`
gates `focus_reconciled()` on an empty set. Only an independent witness
can then clear `focus_pending`. The [reference](reference.py) and
[GNU controller](native_controller.py) require an ordered FOCUS_CLEAR
for the current session. They have no assignment input. The generator
models that witness and a later switch sample in its reconcile step.

### Lock handling at the deadline

At the deadline any earlier Ready expires. The selection still owns
MF. R1 suppresses a verified AFL press and its matching release.
**Timed out** takes priority over a transient notice. A transfer
failure keeps **Focus error** even after the deadline.
Blocking AFL never extends the deadline. Fn1 disables the selection and a
subsequent stock press follows its normal route. Fn2 can start
a fresh attempt for a different preset.

The [generator](test_lock_sequences.py) orders each input against the
current trace time, including ticks used by callbacks and recovery.
It advances by 100 synthetic ticks to cross deadlines and compares
both target deadlines with the oracle after each step. The boundary
test delivers AFL one tick before, at and one tick after expiry from
Focusing, Ready and transfer failure. These ticks have no measured
relationship to camera time.

### Lock comparison coverage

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
without sleep. [Round fourteen](PLAN.md#round-fourteen-digest-changes)
compares both adapters against a [symbolic oracle](lock_oracle.py).
[Round fifteen](PLAN.md#round-fifteen-digest-changes) adds service
results, ordinary, alternate and target-AF contexts, denied guards
and both shortcuts. A denied guard predicts no service or cleanup.
Only a successful ordinary stock AFL press predicts AFL off on release.
A failed AFL cleanup withdraws focus. A failed AEL cleanup leaves the
exposure level unknown. Changing only the result preserves ownership.
[Round sixteen](PLAN.md#round-sixteen-digest-changes) checks residual
warnings across assignment changes, blocked releases and deadline
expiry. [Round seventeen](PLAN.md#round-seventeen-digest-changes) adds
alternate orphan releases, registered shortcut recovery, video and
unsettled mode taps. The [backlog comparison](PLAN.md#backlog-digest-changes)
adds cross-context lock presses, duplicate releases after a new press,
menu navigation and recovery after unbinding. [Round nineteen](PLAN.md#round-nineteen-digest-changes)
adds 36 menu histories and 72 possible focus presses in setup.
[Round twenty](PLAN.md#round-twenty-digest-changes) extends the press
matrix to 96 by including Snap off and checks 72 rejected dial turns.
[Round twenty-one](PLAN.md#round-twenty-one-digest-changes) also
injects loss of photo context before normal withdrawal. Until withdrawal
completes, a possible focus press must register a conflict even outside
setup. This is a conservative test of an inconsistent input snapshot.
The input adapter runs on the host.
Only the isolated controller executes on GNU. No button or display hook,
hardware timing, movement or physical exposure result is implied.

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
clock, copy, pulse, queue, terminal flag and
deadline after each event. The trace digest covers
the ordered input records and expected statuses. The comparison includes
all 120 permutations of A3 completion, stop, activation, copy and callback
without producer evidence. Only one order qualifies. The successful ACK
must precede the stop, the stop must precede activation and the live copy
must precede the successful callback. A matching position from a query
that started without a post-ACK stop remains pending.

The 554 scenarios contain 7,303 events. The 19 `callback_checks` histories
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
