# Proposed lock handling for the next offline implementation

Applies only to PEN-F E122 3.1 build 3101. [The observations](README.md)
show two distinct requests. In MF, profile 2 of action 7 requests **only
AFL**. It has no on-press AEL component to preserve. Keep actual exposure
actions. Never convert a focus press to a new exposure lock, change the
profile, simulate success for a blocked setter or edit the held-key registry.
No combined action with two independent components was observed.

This is a behavioural specification. The inputs below are facts to supply
in the virtual experiment. They are neither new Olympus APIs nor an ABI
allocation. Firmware interception and physical readiness remain unqualified.

## Decision before dispatch

1. Synchronise time, lens identity, focus ownership, switch clearance and
   any pending takeover first. A blocked button cannot extend a deadline,
   rescue an error or restore a confirmation. Snap is active while it owns
   the selection in still-photo mode, including pending and retryable states.
   An inactive Unavailable notice does not imply ownership.
2. Resolve a **new press** using the current application context, logical
   source, assignment, override state, real MF selection, composite lock
   profile and hold/toggle rules. A normal button name, a stored assignment
   or raw setting 68 alone is insufficient. Require coherent, current inputs.
   Treat unknowns, invalid values and unresolved conflicts as uncertain.
   Reject simultaneous Snap and stock bindings at setup. Do not steal an
   existing stock press when enabling Snap.
3. Apply the following decision before clear, preview changes, service calls,
   held-action writes or repeat generation. Preserve the controller clock,
   invalidation and command priority rules for concurrent events.

| Current evidence | Dispatch and ownership | Confirmation |
| --- | --- | --- |
| Snap off, non-photo context, or unrelated control | Preserve normal routing and existing Snap setup shortcuts. Honour an already owned release. | No new evidence. Apply any independent takeover. |
| Verified exposure-only route, including normal action 7 with MF composite 0 or 1, or qualified action 8 | Pass original exposure operation and its own hold, release or latch behaviour through once. No new Snap action. | Keep current state only while focus remains independently qualified. |
| Verified focus-only route, including action 7 with MF composite 2, action 9 or a direct AFL path | Consume the press and all corresponding edges. No stock lock, AEL substitute, clear, preview or bookkeeping side effects. Show the proposed focus notice once. | May keep state only if blocked before **any** request or conflicting effect. |
| Both parts independently identifiable and safely routable | Pass only the original AEL component with its matched lifecycle. Consume AFL. A single boolean pass-through of the original combined event is insufficient. | Same pre-dispatch rule. This is a future control case. No such stock route qualified here. |
| Known mixed action without a safe split | Consume the entire assignment including matching release. No synthetic AEL. Show the proposed button notice once. | Keep state only with proof of complete interception and exclusive focus ownership. |
| Uncertain edge or contradictory release | Pass to stock without predicting a call. Keep only a proven Snap press. Discard any affected AEL prediction. | Withdraw if focus could be affected. |
| AFL-on request observed anywhere, including re-entry or deferred work after a blocked press | Withdraw before any further dispatch. Suppress the request if still possible and safe. Never report success on behalf of stock. | Retire the entire selection even if rejected, apparently stationary or followed by AFL-off. |
| Genuine stock cleanup or unlock for an earlier stock press | Let the owner finish. Never generate an unlock for a suppressed down edge. | Unlock cannot confer Ready. Revoke if origin or focus continuity is uncertain. |

For a context-dependent remap, use the action that would actually execute.
One target-AF handler can turn even an unassigned shortcut into AFL. A
regular press of that same key with a different function remains available.
The forced-arrow tests do not justify intercepting navigation or colour
editing. A blocked action must not suppress ordinary shutter, mode, movie,
playback or sleep events. A separate stock takeover always wins.

### Notice selection

Localize a live focus or whole-button decision once in `Notice.show`.
Both displays return the selected asset. Use Japanese for setting 1509
pair 0/jpn and Spanish for 4/esp. Show English for every other pair,
including an unknown ID or mismatched tag. A reload cancels the old
notice. Check the physical font and load generation separately against
the [stock inventory](NOTICE.md#stock-inventory). Use a qualified icon
only if text cannot fit. Keep the [one-second lifetime](NOTICE.md#ui-clock-in-the-model)
and warning priority on both displays. Never change lock ownership,
exposure or focus status to accommodate the notice.

Reuse stock glyphs. Verify the [six strings](NOTICE.md) on the LCD and
EVF in the physical phase. If Japanese rendering fails, drop only
Japanese and route ID 0 to English. Keep Spanish and add no font data.

### Edge ownership

Match each release to the key, original binding and down generation.
A missing lookup uses the original binding. Starting or disabling Snap
preserves the owner. Ignore a numbered up that predates the held
generation. Other ups retire the record, including a contradictory
release passed to stock. An orphan up cannot clear a stock warning.
The [changed-profile cases](README.md#press-and-release) show why
a contradictory release cannot certify cleanup. A second down after a lost
up belongs to stock. Uncertain exposure invalidates the AEL prediction,
and possible stock AFL requires separate focus reconciliation. See
the [orphan-release evidence](../../penf_snap_focus/fn_release/README.md)
after wake or restart.

An unknown exposure level alone never blocks focus. With Snap off,
pass an uncertain toggle to stock without predicting a level. With Snap
active, reject the toggle and withdraw. A verified AEL-only rejection
owns its release but permits immediate focus reconciliation. A possible
stock AFL effect remains a conflict. See the [per-key state machine](../CONTROLLER.md#per-key-state-machine)
and [two-key results](README.md#a-hold-and-a-toggle-on-different-keys).

## Withdrawal and recovery

Handle a possible current AFL request as negative evidence even if it is
late, repeated, tied with a positive callback, unsequenced or seen outside
the button path. Never let a monotonically increasing callback watermark
discard that warning. Only an independently proven obsolete event with
no possible current effect may be ignored. Do not invent a sequence number
or advance input/clearance counters for an unsequenced warning.

* Atomically close the current selection and retries. Invalidate target,
  ACK, qualifying stop, query, copy, queue and confirmation. Drop any
  assumption of exclusive control. A late successful callback, new stop,
  matching pulse, timer or release cannot revive that attempt. Present
  **Unavailable** on an interrupted active selection. When already off,
  stay off. Block any new selection while stock focus work may be outstanding.
* Restore the saved focus mode only while Snap still owns it. A mode dial
  indication, C1–C4 change, Myset recall or other external mode change
  revokes at the first indication, including MF to MF. Let stock choose
  the destination. Never write back a superseded mode. Ordinary disable
  clears the indication and returns normal control.
* Leave both shutter stages to stock. Revoke before half-press AF, any
  unresolved AF/take path or loss of exclusive focus through exposure.
  A verified focus-neutral press or display-only switch is harmless only
  with uninterrupted evidence. Movie, playback and sleep revoke before
  entry. No automatic Ready on exit. Sleep and lens loss retire the mount.
  Preserve the existing rules for manual takeover, movement, clock failure
  and deadlines.
* Before a fresh explicit selection, re-establish still-photo context,
  current mode, no conflicting held action, lens identity, switch
  clearance and calibration. Require a new attempt and the entire
  [acquisition sequence](../../penf_snap_focus/SNAP-FOCUS-STATUS.md#provisional-contract).
  Never infer lens position from the lock event or notice.

## Implementation and test obligations

Keep the same observable decisions across all paths. The input adapter
knows button assignments. Lower layers need an explicit invalidation
that can be delivered independently of input routing.

| Component | Required work in the next task |
| --- | --- |
| Virtual `Body` and its routing tests | Model effective assignment separately from Snap shortcuts. Record consumed/pass-through edges, dispatched components and notices. Inject escaped AFL independently. Exercise both Python and GNU controller modes. |
| `SnapFocusSession` | Make the same ownership, clock, mode and notice decisions. Withdraw before handing off and synchronise both displays. |
| `SnapFocusController` | Close the acquisition and reject retry or completion on the retired target. An AFL takeover is stronger than movement awaiting a later stop. |
| `snap_focus_model.py` and timed replay | Require a live selection for any readiness evaluation. Retire it at the interruption even with perfect old feedback. Replay invalidation before a same-time shot. |
| `Reference` and trace oracle | Independently predict interruption, clock order, state and subsequent eligibility. Feed consumption and withdrawal decisions into the trace without using controller outputs as expectations. |
| Isolated MN10300 controller | Mirror the invalidation and late-event precedence on the virtual protocol. Review any ABI change, enforce the state bounds and compare all outputs on GNU. No firmware mapping. |

Test the full key matrix in [evidence.json](evidence.json) and use separate
synthetic cases for safe split, unsplittable and unknown. Check off, pending,
Ready and error states. Assert exact AEL and AFL call counts and arguments,
paired and orphan releases, toggle twice, repeats, guard failure, profile
change during hold, owner conflict, blocked press followed by an escaped
request, and expired or reversed clocks. Inject AFL before and after each
acquisition step, at equal sequence, after a newer tick, around retry,
on remount and at exposure. Check both late positives and an independently
qualified new attempt. Compare mode, activity, notice, deadline, session,
attempt and Ready on every step. Re-run shutter, dial, bank, Myset, movie,
playback, sleep, display and HSL regressions. None of these proposed changes
is implemented by the stock probes.
