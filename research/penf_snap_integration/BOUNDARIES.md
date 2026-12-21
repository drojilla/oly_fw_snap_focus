# SF-013 · Stock observation points

Olympus PEN-F E122 3.1 build 3101 only. The stock container SHA-256 is
`77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c`.
The [report](stock-evidence.json) pins the decoded payload, GNU engine,
CPU base, window and result digests. Addresses below are runtime CPU
addresses. Reproduce with the [local runner](README.md). Nothing in these
experiments reserves a hook, RAM, input assignment or settings key.

## Inputs

[stock_inputs.py](stock_inputs.py) checks the direct event table at
`0x609b50ac`, switch table at `0x609b54dc`, names relative to the row at
`0x6095af80` and 27 translations through `0x6075dd64..0x6075ddc7`.
[controls.py](controls.py) records the verified pairs. Main and sub dial
changes translate to 0xad and 0xae. Direction, detent count and which
physical dial is in front are separate assumptions.

The 88 key cases inject a six-byte snapshot into the queue at `0xa1c57fe4`
and enter at the call at `0x60197e26`. They compare the whole saved group,
trap delivery at `0x600424dc` and pass d0 into the UI translator on a fresh
stack. A repeated snapshot must reach the next poll without delivery.
The application dispatch between those stages, GPIO, IRQ timing, real key
ownership and still-photo mode are unmodeled. The two board variants use
initialized pointer data from the mapping in
[penf_input_recovery_probe.py](../../tools/penf_input_recovery_probe.py).

| Key | Group and bit | Active level | Press / release IDs |
| --- | --- | --- | --- |
| First release | 0.1 | 0 | 2c / 2d |
| Second release | 1.0 | 0 | 30 / 31 |
| Fn1 logical event | 1.2 and 7.14 | 0 and 1 respectively | 5c / 5d |
| Fn2 logical event | 1.1 | 0 | 60 / 61 |
| OK | 0.4 on variant 0, 1.13 on variant 1 | 0 | 44 / 45 |
| Menu | 5.0 | 1 | 48 / 49 |
| Up, down, left, right | 5.1 through 5.4 | 1 | 34, 38, 3c, 40 and the next IDs |

The Fn1 event has two candidate sources with opposite polarity. Treat it
as a logical edge. This does not identify two physical buttons. For the
shutter controls the model supplies worker ordinal 5, first-release state
at `0xa1c583d8` consistent with the edge and the second button up when
releasing the first. Neither shutter is assigned to Snap.

### Fn release follow-up

The [separate probe](../penf_snap_focus/fn_release/README.md) checks both
board variants and all three Fn sources. Its 24 snapshot cases preserve
the distinction between a repeated sample and a release. The following
stages replay the four distinct raw events in fresh fixtures.

- With the delivery gate open and the filter enabled, execution stops at
  `0x602edee8` before reading the destination for a possible indirect
  call at `0x602edef2`. With the filter disabled and empty mappings, the
  probe checks the 12-byte message for queue 6 at `0x60069429` and stops
  before the CPU configuration read at `0x6003921e`.
- The forwarder at `0x606bb606` receives the raw event separately. Under
  the A01 registration and inactive filter rows, the producer appends one
  item and stops before notification at `0x606b4fdc`. A fresh worker
  frame uses the captured item. At `0x606b9403` the command is 35 and
  the release status in d1 is `0x5d` or `0x61`. The destination comes
  from forwarder +28 via event +12. The probe stops before the call.
  A null registration does not queue an item in this fixture.

The active photo callback, its context and the application key state
after wake or restart are unresolved. The [saved results](../penf_snap_focus/fn_release/evidence.json)
do not establish the effect of an orphan release. The virtual routing
tests exercise the handoff decision without executing a stock action.

## MF switch

The [earlier worker probe](../penf_snap_focus/SF-005.md#switch-delivery)
supplies the event and argument. We start a fresh frame at `0x6019ba34`.
The row at `0x601c3ddc` contains 0x1519. The group at `0x601c3ec0`
uses 15 entries. Both variant pointers select `0x601c3d7c`.

1. Argument 0 sets bit 12 of the pending halfword at `0x61850594`.
   Argument 1 clears it. The producer queues two bytes with width 2,
   group 7. The test checks all 60 bytes and both pointers at slots 0 and 9.
2. Before consumption the user-state path still reports the **previous**
   switch level. The consumer updates the halfword at `0xa1c583e8`.
   With gate `0xa1c58028` set to 1, each changed level delivers the same
   event `0x02021519`. With gate 0 the saved level still changes but the
   probe reaches the next poll without delivering it.
3. Given that event, `0x6075ddaa` calls `0x60314faf`. With empty filter
   lists, diagnostics disabled, option byte `0xa1c5a770` zero and a modeled
   null result at `0x600750db` for key `0x9fd4`, the path reaches
   `0x60198e64`. A set bit returns 0 and selects 0xe7 (on). A clear bit
   returns 1 and selects 0xe8 (off). The early read and any poll without
   delivery are explicit synthetic calls. These cases do not establish
   that the camera polls on that schedule.

The 32 cases vary variant, prior and worker levels, gate and slot. The
last slot uses a worker with a changed pointed-to level. Paired calls to
`0x60086c0b` and `0x60086c54` are modeled with zero returns at checked
boundaries. The copy uses the same relocation as [SF-006](../penf_snap_focus/SF-006.md).
The [additional windows](input-windows.json) are half-open. None establishes
that these signals identify the physical clutch on the intended lens.
An off notification alone cannot authorize a movement.

## Positioning

[stock_lens.py](stock_lens.py) uses the existing stock probes. The
synchronous selector at `0x60ab0af2` reaches the A3 builder at
`0x6017bc8b`. The two prefixes, seven presets and two copy conditions
give 28 cases. Even with a different offered field, an inhibited copy
with the requested field already in memory can return a matching distance
and status zero. The result is transport evidence only.

The D1 builder at `0x60180505`, activation, reply handling and callback
at `0x60172799` use the existing bounded
[transport fixtures](../penf_snap_focus/check_focus_transport.py).
Twenty pairs vary pulses 98–102 and the low two flags. Each pair compares
a four-byte copy with zero writes over the same old value. The offered
pulse and flag bit 1 differ on the inhibited path. Upper count 4, callback
status, full lens descriptor, timestamp, ring decision and both stop
decisions match pairwise. The two checks at `0x6046d52c` and
`0x6046db56` reach zero with bit 1 clear or another service boundary
with it set. A two-pulse delta can produce a ring event without any user
action in the model. These observations cannot establish an independent
stop or manual takeover.

Allocator, wait, clock, notification and controller assumptions remain
those of [SF-006](../penf_snap_focus/SF-006.md),
[SF-007](../penf_snap_focus/SF-007.md) and [SF-008](../penf_snap_focus/SF-008.md).
Each result digest covers the ordered cases, including emulator input hashes.
No physical timing, optical calibration, lens limits, AF behavior on a body
or compatibility with the actual M.Zuiko 17 mm f/1.8 has been established.
