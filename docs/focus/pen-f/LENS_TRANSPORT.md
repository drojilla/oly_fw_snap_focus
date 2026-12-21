# PEN-F 3101 lens transport leads

The table records the initial source review of the [upstream aperture-ring analysis](../../features/pen-f/APERTURE_RING.md), [probe](../../../tools/penf_aperture_ring_probe.py) and [input map](../../boot/pen-f/INPUTS.md). The later emulation results are linked below.

| Address | Documented role |
|---|---|
| 0x60160fb1 / 0x60160fdf | Stock lens object getters |
| 0xa1c40090 | Lens descriptor pointer |
| 0x601636db | State predicate |
| 0x60173dd5 / 0x60175f48 | Request field / dispatch hook sites |
| 0x6016527e | Status parser hook site |
| 0x601651c7 | Stock parser entry reached by guarded calls in upstream probe |
| descriptor +0x240 | Six identity bytes |

The aperture-ring-specific capability bit, command forms and added cache are NOT established focus controls. The capture-readiness probe handles external flash and other capture prerequisites, not lens focus completion. The body input map covers buttons/dials, not lens ring events.

## Subsequent offline findings

- [SF-006](../../../research/penf_snap_focus/SF-006.md#lens-focus-diagnostic-arguments) documents the diagnostic parser and the conversion from millimetres to 5 mm units for selector `0003`.
- [SF-007](../../../research/penf_snap_focus/SF-007.md) traces D1/AD and Live View feedback, including replies that reuse stale data.
- [SF-008](../../../research/penf_snap_focus/SF-008.md) distinguishes a software notification from evidence that the lens has stopped. Lens compatibility, usable range and physical completion remain open.
