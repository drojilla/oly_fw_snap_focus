# PEN-F 3101 lens transport leads

Source review only; no new native execution. See [upstream aperture-ring analysis](../../features/pen-f/APERTURE_RING.md), [probe](../../../tools/penf_aperture_ring_probe.py), [input map](../../boot/pen-f/INPUTS.md).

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

## Next offline experiment
Use exact main SHA from RESEARCH.md. Run upstream tools/penf_disasm.py --refs separately for getters, parser and dispatch sites. Review instruction boundaries and callers before classifying references. Search diagnostics for focus-related strings; trace callers and packet fields without sending commands. Record native argument contracts and distinguish absolute/relative movement, feedback and completion. No arbitrary address-window assumptions or hardware writes. Until verified, all focus commands and distance mapping remain unknown.
