# Phase 3 · Observe each Lumix query at rest

**Proposal for stock PEN-F E122 3.1 build 3101 only.** Use the Panasonic
Lumix G 14 mm f/2.5 II (H-H014A), expected lens firmware 1.1. No physical
query has been tested. Neither query is known to be motion-free.

## Entry and stop rules

- [ ] Require a completed [phase 2](PHASE2-SHELL-OPEN-CLOSE.md) with two
      clean return checks, a reviewed way to observe motion, and the
      [owner's approval](TEST-PLAN.md#approval-for-later-phases) for each
      action at the time. Approval for the 17 mm, for opening a session
      or for A3 never covers a Panasonic query or repeat.
- [ ] In a **new**, separately approved session, repeat phase 2 preparation
      and isolation through the silent prompt. Keep the connection idle.
      Use the [session log](SESSION-LOG-TEMPLATE.md). Recheck identity
      after any restart or remount. Never resume an interrupted trial.
- [ ] Use a tripod, MF and the [14 mm sheet](TEST-PLAN.md#lens-limits-for-printing)
      at 2.0 m from the sensor plane. Manually focus with magnification
      and take a reference. Record the magnified rear display and sound
      on a phone with a visible time reference. Align phone and computer
      clocks and record uncertainty.
- [ ] Record **30 seconds with no query**. Note any change in framing,
      focus or sound. An unstable control cannot establish a comparison.

**Stop immediately** on movement or motor noise during a query, an error,
empty or unexpected output, uncertain delivery, a hang, warning, reboot,
unknown access or any doubt. Send nothing further. Close locally,
disconnect, switch off normally and remove the card only when fully off.
Follow [phase 2 closure](PHASE2-SHELL-OPEN-CLOSE.md#d--close-and-verify-twice)
after every session, including failures. Do not try another query to
diagnose a failure. No other commands, including `help`, `prm` or `flash`.

## One observation at a time

For **each** row, obtain separate approval immediately before the query.
Paste only the exact line and press Enter once. Capture the response as
it appears. The [8 KiB transmit ring](../../../docs/protocols/pen-f/WIFI_DEBUG.md)
can lose unread output. Watch and listen for 10 seconds, comparing with
the control. If clean, photograph the result at the same magnification
and compare sharpness and framing. Log each action and review it before
considering the next. Never resend a missing reply.

| Step | Exact line for review | Observation to record |
| --- | --- | --- |
| 3.1 | `lens focus b 0` | Compare with the silent control at 2 m. Stop on any anomaly before 3.2. |
| 3.2 | `lens focus 1003 0` | Compare at 2 m. Preserve any pulse value and the complete safe output separately. |
| Optional repeat | `lens focus 1003 0` | Only once after a clean 3.2 and new approval. Does the value repeat at rest? |

**Optional manual comparison, separately approved.** Within reviewed
manual travel, leave the shell idle, focus manually at a measured 1 m
using magnification and take a reference. Once stationary, repeat the
control and obtain new approval for one `lens focus 1003 0` observation.
Return manually to 2 m and repeat the reference, control and separately
approved observation. Compare the 2 m, 1 m and return 2 m readings in
order. Never query during manual movement.

## Interpret the result

[SF-006](../SF-006.md#lens-focus-diagnostic-arguments) identifies
`ASK_LD_PLS` (selector `000b`, B0/B1 AD) and `ASK_LD_PLS_RE`
(selector `1003`, D1/AD). The modeled packets are `b0 ad 00 00` or
`b1 ad 00 00` for 3.1 and `d1 ad 00 00` for 3.2. These are register
observations. Physical bus order remains unknown.
[SF-007](../SF-007.md#pulse-counts-in-a-reused-buffer) shows that the
D1 path can update pulses and a flag from an old buffer. A reported
length of four and success can coexist with zero bytes copied.
B0/B1 has no demonstrated fresh position here. Shell text cannot
identify a request, establish freshness or prove a stop.

Only coherent, motion-free observations of **both** queries permit
review of the [phase 4 proposal](PHASE4-LUMIX-FIRST-MOVES.md). A count
that changes at 1 m and repeats at 2 m is a candidate for further study.
It cannot verify arrival. Recheck the manual baseline before further
work and keep 17 mm results separate. Any failure or ambiguity blocks
progress for this lens. All presets remain unavailable.
