# Research log

See the [Snap Focus status report](research/penf_snap_focus/SNAP-FOCUS-STATUS.md) for subsequent native execution, model tests and open physical questions.

## Initial upstream review
Sources: README.md, REPRODUCING.md, docs/README.md, tools/README.md, docs/boot/pen-f/RECOVERY.md.
Stock input: OLY_E_122_3101_0000_0000.BIN; SHA-256 77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c. Main payload SHA-256 a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4; CPU base 0x60021020.
Upstream documents GNU MN103 disassembly/emulation and optional IDA. No dedicated focus-engine map in the reviewed topic index. Candidate leads (not confirmed focus routines): docs/boot/pen-f/INPUTS.md, docs/features/pen-f/APERTURE_RING.md, tools/penf_aperture_ring_probe.py, tools/penf_capture_readiness_probe.py.
Next: trace manual focus input to dispatch, inspect lens packet handling, distinguish aperture and focus operations, record address/preimage/caller/arguments/evidence for each candidate. Determine whether native distance mapping exists before considering calibration.
Recovery: upstream reports specific successful restores, not independent immutable recovery. No physical tests or binary analysis performed in this initial review. No focus addresses verified.
