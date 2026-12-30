# Phase 4 · Proposed first Lumix movements

**Blocked. No motion procedure is qualified.** This is a review sheet for
the stock Olympus PEN-F E122 3.1 build 3101 and Panasonic Lumix G 14 mm
f/2.5 II (H-H014A), expected lens firmware 1.1. The owner chose the
lower-cost Lumix for the first diagnostic trials. Acceptance of that
risk supplies no travel limit, emergency stop or recovery method.

[O07](../EXTERNAL-EVIDENCE.md) reports failures with other Lumix lenses
on another body. It does not cover this 14 mm. A3 support and the
[minimum distance](TEST-PLAN.md#lens-limits-for-printing) remain unknown.
Even requesting the current distance could cause movement.

## Required before any movement

- [ ] Meet **all** [phase 4 safeguards](TEST-PLAN.md#phase-4--a3-motion-settling-and-optical-qualification).
      Review safe limits for the entire path in both directions, a
      qualified independent motion and stop observer, timing, abort
      procedure and established [recovery](../../../docs/boot/pen-f/RECOVERY.md).
      These remain open. Obtain explicit owner approval for each lens,
      range and action at the time. Consent cannot fill a missing safeguard.
- [ ] Verify [phase 2 closure](PHASE2-SHELL-OPEN-CLOSE.md) and review
      [phase 3](PHASE3-AT-REST-QUERIES.md) on this same Lumix. Require
      separately approved `lens focus b 0` and `lens focus 1003 0` with
      coherent output and no observed movement or noise. Keep separate
      references. Recheck manual focus before proceeding.
- [ ] Use a new, individually approved and isolated session with the
      [session log](SESSION-LOG-TEMPLATE.md), full battery and verified
      identities. Select body MF without assuming a sliding clutch.
      Disable stabilization and touch AF. Keep touch shutter and
      bracketing off.
- [ ] Use a tripod. Set the 14 mm chart at 2.0 m measured from the
      sensor plane. Manually establish a magnified 2 m reference.
      Provide measured detail at each other cleared plane. Record the
      magnified rear screen and audio on a phone. Show phone and computer
      clocks together at the start and record timing uncertainty.
      Video alone cannot identify a request or verify the actual copy.

## Proposed order for review only

[SF-006](../SF-006.md#lens-focus-diagnostic-arguments) gives bare
hexadecimal millimetres for selector `0003`. Divide the finite values
below by five for the A3 field. The sentinel `FFFFFFFF` maps to `ffff`.
**Never send the parser traps.** `3 2000` means 8192 mm. With
`0x0003 0x07d0` both tokens parse as zero. Never add a `0x` prefix.

| Step | Nominal target | Exact line if independently cleared | A3 field | Question |
| --- | --- | --- | --- | --- |
| 4.1 | 2 m | `lens focus 0003 000007D0` | `0190` | What happens at the current manual target? |
| 4.2 | 1 m | `lens focus 0003 000003E8` | `00C8` | Does the sharp plane move closer? |
| 4.3 | 2 m | `lens focus 0003 000007D0` | `0190` | Does the original plane return? |
| 4.4 | 3 m | `lens focus 0003 00000BB8` | `0258` | Does the sharp plane move farther away? |
| 4.5 | 2 m | `lens focus 0003 000007D0` | `0190` | Does it return from this side too? |
| Later, separate review | 0.5 m | `lens focus 0003 000001F4` | `0064` | Is the near approach cleared? |
| Later, separate review | 5 m | `lens focus 0003 00001388` | `03E8` | Is the far approach cleared? |
| Last, separate review | Infinity | `lens focus 0003 FFFFFFFF` | `ffff` | Is the endpoint cleared with an independent distant reference? |
| Excluded | 0.3 m | No request | — | Defer to separate calibration review. |

## One step per decision

1. Record the starting plane, magnified reference photo, video and sound.
   Confirm that the last step has been reviewed and the lens is at rest.
2. Obtain approval for this exact step. Only if all requirements are met,
   paste the reviewed line unchanged and press Enter **once**. Never
   resend on silence. Do not type values by hand or send other commands.
   The guarded host helper [`phase4_lumix_move.py`](phase4_lumix_move.py)
   enforces exactly this: it previews with `--step <id>` and sends one
   whitelisted line only with `--approved-step <id> --host <addr>`, once
   per run, refusing hand-typed values, a `0x` prefix and any unreviewed
   line. The helper does not clear a step or relax any safeguard above.
3. Observe for 10 seconds, stopping immediately on any anomaly. Capture
   output as it arrives, movement, noise, time to last movement and
   stable detail. The 10 seconds are an observation window. A shorter
   approved deadline still applies. Track any stock retry separately.
4. Only after a successful acknowledgment and independently verified stop
   may a **newly approved** phase 3 `lens focus 1003 0` observation be
   considered. Require [current D1 evidence](../SF-007.md#correlating-a3-d1ad-and-the-copy-in-the-model).
   A missing observation leaves arrival unverified.
5. Record the final photo, video, sharp plane, timing and uncertainty.
   Keep the [ordered trace](READING-RESULTS.md#independent-events) separate
   from the session notes. Require submission, successful A3 acknowledgment,
   independent stop, fresh D1 activation for this attempt, four actual
   bytes copied, successful callback and stable focus through exposure.
   A [matching echo](../SF-006.md#a3-response-on-the-synchronous-path)
   alone cannot qualify a step.

## Stop and close

Stop on no reply within 10 seconds, expiry, an error, unexpected output,
missing evidence, continuous or repeated movement, impact, unusual motor
noise, no visible change when expected, warning, restart, freeze, unknown
access or doubt. Send nothing further. Follow the agreed abort plan,
close locally and disconnect. When safe, switch off normally and wait
for shutdown, allowing for possible parking. Remove the card only when
off. Finish [both return checks](PHASE2-SHELL-OPEN-CLOSE.md#d--close-and-verify-twice)
even after a clean trial.

If still on after 30 seconds, stop and seek help. The owner's proposed
battery removal after that threshold has no verified recovery basis.
Do not pull a live battery under this plan.

## Outcome

Repeatable movement and returns to 2 m permit review for the Lumix's own
calibration study. They leave all presets pending. If a changed target
gets a reply without the expected movement, or returns fail to repeat,
hold the Lumix out of the BIN. Under the [owner's lens plan](../../../ROADMAP.md#additional-lenses-after-the-17-mm-passes-on-camera)
the 25 mm can take that slot only after independent acceptance.
Review any anomaly before even considering the first-generation 17 mm
f/1.8. Start its approvals, observations and qualification from scratch.
