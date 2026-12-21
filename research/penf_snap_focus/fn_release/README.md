# Fn release boundaries on PEN-F E122 3.1 build 3101

A release can reach the argument of a deferred callback in a controlled
fixture. The still-photo callback and its key state after wake or restart
remain unknown. The results cannot decide whether a release without a
matching press is ignored, changes state or invokes an assigned action.

## Reproduction

From the repository root, the first command reads only the checked-in
report and manifests. The second requires the verified local main block
and GNU MN10300 engine.

```sh
python3 -B -S research/penf_snap_focus/fn_release/test_evidence.py -v
python3 -B -S research/penf_snap_focus/fn_release/probe.py --compare
```

Both are included in [run_focus_checks.sh](../run_focus_checks.sh) in
`--compare` mode. The `--offline` mode runs the first only. The
[probe](probe.py) checks the [integration inputs](../../penf_snap_integration/evidence.py)
and pins 70 additional half-open CPU windows before execution.
The [report](evidence.json) contains SHA-256 values for the decoded block,
engine, windows and ordered simulator inputs for each case. Each input
digest covers the registers, memory region hashes and permissions, stops
and instruction limits for all segments, including the fresh frames.
A fault, unexpected stop or changed evidence fails comparison.

## Static GNU inspection

The local GNU engine's linked `print_insn_mn10300` decoded the windows at
CPU base `0x60021020`. The same ranges can be inspected with GNU MN10300
objdump using [penf_disasm.py](../../../tools/penf_disasm.py). Examples
for a local binutils build follow. The reference scan alone only lists
candidates. Confirm the instruction boundaries and table contents.

```sh
python3 -B tools/penf_disasm.py --refs 0x6075dd69 --start 0x6075dd64 --stop 0x6075de25
python3 -B tools/penf_disasm.py --refs 0x600424dc --start 0x600424dc --stop 0x60042546
python3 -B tools/penf_disasm.py --refs 0x6075e969 --start 0x606bd5b7 --stop 0x606bd5d9
python3 -B tools/penf_disasm.py --start 0x606b936b --stop 0x606b9409
```

- The constructor at `0x6075dd11` installs `0x609b5574` in a 40-byte
  object. Slot 0 enters `0x606bb606`. The calls at `0x606bb614` and
  `0x606bb62f` use slots +12 and +16, selecting `0x6075dfbb` and
  `0x6075e069`. Slot +32 points to `0x6075dd64`. The first method calls
  the inner entry `0x6075dd69` directly at `0x6075dfc9`. For the four
  Fn edges the word in d2 at `0x6075ddc7` is returned in d0 at
  `0x6075dfce`. The forwarder stores it at +36.
- The row at `0x60986c90` names A01 `initializeApi` and points to
  `0x606fbb08`. Its call at `0x606fbb1d` uses slot 0 of `0x609821a0`.
  The wrapper at `0x606f60f9` saves a1 and d0, then passes them to
  `0x606bd5b7`. Its call at `0x606bd5d2` selects `0x6075e969`.
  The setter writes command 35 at +12, context zero at +24 and
  `0x606fb36d` at +28 for this command. The callback prefix formats
  command and status information. Nothing establishes this registration
  as the active still-photo one.
- The queue manager constructor at `0x606b8d77` sets a capacity of 20,
  clears the halfword at +820 and supplies task entry `0x606b9055`.
  For a single item, the worker copies the pointer, skips the path for
  more than four items and reaches `0x606b9238`. With +820 clear, the
  call at `0x606b9254` uses slot 0 of `0x60954ad8`. The method at
  `0x606b936b` reads the destination at event +12 and calls it at
  `0x606b9403`. This is the unresolved indirect call for photo mode.

## Bounded native execution with modeled RAM

The stages below have separate entry conditions. The probe does not run
a connected scanner, RTOS and application.

1. The [snapshot harness](../../penf_snap_integration/stock_inputs.py)
   runs 24 cases across variants 0 and 1, Fn1 at 1.2 low and 7.14 high,
   Fn2 at 1.1 low, both edges and unchanged samples. An unchanged sample
   emits no edge. Each release starts with the scanner bit in its pressed
   state. This says nothing about a press seen by the application.
2. The 12 delivery cases replay the four distinct raw words from
   `0x6019a2e4` with d3 zero. At `0x600424dc` d1 and a0 are zero.
   With `0xa1c588ba` clear the function returns to `0x6019a2f0`.
   With the initialization value 119, the fixture uses CPU 0, setting
   1508 mapped to a zero byte, and zero secondary gate and mapping ends.
   With `0xa1c58bac` set to 1 the probe stops at `0x602edee8` before
   reading the callback at `0xa1c58ba8`. A nonzero value would be called
   at `0x602edef2`. With the filter disabled, the probe checks the
   12-byte message and queue ID 6 at `0x60069429`. It stops at
   `0x6003921e` before reading the CPU configuration pointer at
   `0x8ff00004`. No send completion, task wakeup or receiver is inferred.
3. Two independent A01 slices capture the arguments at `0x606f6102`
   and run the setter call from `0x606bd5cd` through `0x606bd5d9`.
   The intervening wrapper and initialization services are static links.
   Eight forwarding cases enter `0x606bb606` on a fresh stack with
   either a null registration or that captured object. With a null
   destination, no item is queued by this method. The A01 fixture uses a
   present filter singleton and three inactive rows at `0x618d6e28`.
   The native check at `0x607472fc` returns zero. This assumption does
   not establish the real filter contents or any key assignment.
4. For A01 the 28-byte record carries the ID at +24. With an empty
   vector and a clear manager gate the producer appends exactly one
   pointer and stops before notification at `0x606b4fdc`. A separate
   worker frame at `0x606b9238` uses the captured item, record and gate.
   A synthetic debug buffer has one slot, timing disabled and diagnostic
   output suppressed. At `0x606b9403`, d0 is 35, d1 is the logical ID,
   a0 and a1 are zero, and a2 is `0x606fb36d`. No callback is executed.

The allocator runs with CPU 0, cursor −1 and an empty first bitmap word.
The four exclusion calls follow the checked argument, link and result
convention in [penf_processing_job_probe.py](../../../tools/penf_processing_job_probe.py).
Queue insertion models uncontended mutex entry at `0x606b4d81` for
manager +808, following [penf_color_notification_probe.py](../../../tools/penf_color_notification_probe.py).
Scheduling, notification and timing remain outside the experiment.

## Remaining experiment

First identify the actual photo registration and context, filter rows,
held-key guards, assignment mapping and action services. Reconstruct
separate reproducible RAM states after wake and restart. For each source,
variant and active or inactive assignment, compare no event, release
alone with the key unmarked, press alone, a retained press and release,
repeated release and a consumed pre-transition press. Check the positive
action, flags, timers and deferred work before interpreting a negative
result. Those controls have not run against a photo consumer. No physical
test has been performed.
