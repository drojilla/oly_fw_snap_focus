# SF-005 supplement · Deferred switch delivery

Olympus PEN-F E122 stock 3.1 build 3101. All addresses below use the main
CPU mapping at `0x60021020`. These are bounded GNU MN10300 executions with
synthetic lens data, RAM, stacks and service returns. No camera was used.

**An unchanged final level and an empty switch queue can conceal manual
switch activity.** This matters when deciding whether a previous Snap
Focus confirmation can still be trusted. The [existing switch checks](../SF-005.md#switch-delivery)
covered an empty pending store and the immediate path. The
[additional probe](probe.py) carries state across successive publications
and follows the deferred path through both queues.

## Reproduce

The checkout includes [test_evidence.py](test_evidence.py), [probe.py](probe.py)
and [evidence.json](evidence.json). The runner rejects a partial set. If all
three files are absent it reports the omission and runs the other suites.

The [main runner](../run_focus_checks.sh) runs the eleven tests in every mode
and compares this report with `--compare`. To run the supplement by itself
from the repository root, run the first command with Python alone.
The second command requires the [exact stock image and local GNU engine](../../../REPRODUCING.md).
Both commands leave the saved report unchanged.

```sh
python3 -B -S research/penf_snap_focus/deferred_switches/test_evidence.py -v
python3 -B -S research/penf_snap_focus/deferred_switches/probe.py --compare
```

The [report](evidence.json) has SHA-256
`5fd18c02f65a1c3d61c1dd83891eb2a53ee47be6c4ae6b6c1801d3f5fd5f12c3`.
The stock container is identified in the decoding manifest. The report
pins the decoded payload, GNU engine and 15 address ranges with exclusive ends.

| Input | SHA-256 |
| --- | --- |
| [Stock container](../firmware-decode-manifest.json) | `77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c` |
| Decoded main payload | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| [GNU engine](../penf-build-verified.json) | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |

The [evidence helper](../check_focus_status.py) hashes ordered emulator
inputs, including register values, stop points and memory region hashes.
Queue rotations and periodic passes use SHA-256 of ordered results with
sorted JSON keys and no extra whitespace. The [eleven evidence tests](test_evidence.py)
check the saved observations and replay a session counterexample without
executing firmware. An unexpected access stops native execution.

| Group | Cases | Scope |
| --- | ---: | --- |
| Storage | 54 | Six AF/MF starting states, three event types and three gate/flag combinations |
| Live View histories | 16 | Either starting level and every three-update sequence |
| Delivery order | 8 | Two arrival orders, AF on or off and stable or changed worker levels |
| Queue capacity | 192 | Six occupancy and event combinations rotated through all 32 read indices |
| Worker notification | 16 | Two gates, two service branches, two service results and two level histories |
| Timer registration | 2 | Free table and all 32 slots occupied |
| Software queue | 3 | Timer callback followed by insertion with 0, 30 or 31 entries |
| Total | 291 | Supplemental cases, counted separately from the [1,105-case report](../SF-010.md) |

## What survives in pending storage

The dispatcher at `0x6015e0e5` calls the [gate](../check_focus_wait.py)
at `0x60185629`. The probe executes the gate with modeled paired
exclusion services. With gate 1 or 2 and a clear flag at `0x6184d7dc`,
or gate 0 and a set flag, the following rules held in all 54 combinations.

- AF on and off use one word at `0x6184d7c8`. Repeating the same AF event
  preserves that entry. An opposite event clears it.
- MF uses the word at `0x6184d7d4`. Event `0x02021519` toggles its presence.
  The count at `0x6184d7d8` equals the number of occupied words in these
  controls. The probe checks the complete 44-byte block at `0x6184d7b4`.

The histories reuse the [Live View parser and update](../check_focus_callbacks.py).
Each uses a 100-pulse reference, synthetic variant 1, and status
`0x100` or `0x101`. The update calls the dispatcher only on a level
change and resumes at `0x6015d3b1`. The probe carries the 44-byte ring
cache and pending block across updates. It supplies fresh parser frames
and withholds the tail until after the third observation.

Starting low, the sequences 000, 010, 100 and 110 all end low with no
pending MF event. The latter three include a high level. When each level
is separately supplied as an authoritative observation to the
[session model](../snap_focus_session.py), those three histories disarm
Snap and restore S-AF. With only the final low level the model retains
its earlier synthetic confirmation. The firmware inputs do not identify
the physical clutch or establish that a real update follows this schedule.

## Drain and worker queue

The status tail at `0x6015d7f8` calls `0x6015e44c` with a nonzero gate,
positive count and clear flag in these fixtures. It skips this drain when
the flag is set. Tests use the update target `0x6015ffc2` established by
[callback initialization](../check_focus_wait.py). The scan processes AF
before MF even if MF arrived first. It writes the AF level from the stored
event and leaves the MF level intact. Both handlers receive pointers.
Changing a halfword before consumption can change the first delivered value.

The producer at `0x6017c7b0` advances the write index modulo 32 before
testing equality with the read index. On collision it leaves all slot
bytes intact and reaches `0x600241b5` with argument `0x140a0001`. The
probe uses the [existing diagnostic suppression model](../check_focus_pending.py)
with halfword 1 at `0xa1c5840c`. The producer returns 1. The drain clears
that pending entry. The consumer at `0x6017c779` takes the empty branch
to `0x6017c745` if both indices match.

| Entries before drain | Events to insert | Producer returns | First worker outcome |
| ---: | --- | --- | --- |
| 0 | MF | 0 | MF |
| 0 | AF then MF | 0, 0 | AF |
| 30 | MF | 0 | Existing AF |
| 30 | AF then MF | 0, 1 | Empty branch |
| 31 | MF | 1 | Empty branch |
| 31 | AF then MF | 1, 0 | MF |

The read index stays fixed during the drain. Existing entries use the AF
handler. The producer checks compare all 260 bytes of the queue. For each
row the report includes the read-index-zero example and a digest over all
32 rotations. Only the first consumer decision is exercised. A modeled
return of 1 from either wake service (`0x6006906e` or `0x600690e9`) also
yields producer return 1, this time with a newly written slot. The return
alone cannot distinguish these outcomes.

The probe predicts every rotation directly from occupancy, the read index
and the AF/MF insertion order, including rotation zero. It checks the wake
or collision return at the producer and the MF pointer in the queue.
The original queue fill cannot distinguish an AF write from an unchanged
slot containing that same pair. After matching the original report,
`--compare` repeats all 192 rotations. Each slot has a distinct marker
except the head of a nonempty queue, which holds the AF handler and level
pointer for the worker. Occupied and free markers use different ranges.
The first worker never needs to interpret a marker as an address.
The six `MARKED_TRIALS` digests in [the probe](probe.py) pin these separate
checks, including all input hashes. They add no rows to the 291-case file.

## Timer and software queue

With a nonzero gate after the drain, the code sets the flag at
`0x6184d7dc` and requests a timer with arguments 1 and 100 and callback
`0x6015e431`. The [timer service](../check_focus_timers.py) records 50 and
an initial countdown of 51 on CPU 0. With a free table the returned handle
is 257. With all slots occupied the wrapper returns zero after the modeled
diagnostic calls. The flag remains set in both cases. In a separate
update with one new MF event, the pending count remains one and no worker
entry appears. The probe cannot determine when another path clears the flag.

In the successful case the [periodic service](../check_focus_expiry.py)
releases the slot on scan 51. This count has no established duration on
the lens. The local callback passes `0x6015e447` to the software queue
at `0x60080530`. The probe preserves the actual timer stack and checks
the entire software ring before the IRQ request. With 31 entries the
insertion is rejected and leaves the indices and entries intact.

With zero or 30 entries the new record occupies slot zero. The probe
models IRQ delivery separately on a fresh stack. Existing filler callbacks
return zero without side effects. The real consumer reaches `0x6015e447`,
executes the pending drain with gate zero, returns through `0x60080741`
and reaches `0x600806a8` with the read index advanced to zero. A separate
worker run checks the resulting MF entry. Six additional controls within
the timer case inject the deferred function with zero or one pending event
and gate 0, 1 or 2. Only a waiting event with a nonzero gate reaches the
next timer request.

Exclusion, wake services, time between updates, scheduling and intervening
level changes are modeled. The producer stops before requesting the software
interrupt. No physical interrupt, clock rate, motion stop or camera action
is established by this report.
