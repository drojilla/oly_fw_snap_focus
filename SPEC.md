# Snap Focus MVP (proposed)

The [first target](research/penf_snap_integration/variants/README.md) is Snap
on stock 3101 without the HSL extension. Keep preferences volatile and
verify stock COLOR, AF/MF, banks and restoration. No combined HSL variant
is planned. [Physical acceptance](research/penf_snap_focus/physical/TEST-PLAN.md)
remains open for every preset.

Target PEN-F E122 build 3101 and the first-generation M.Zuiko Digital 17 mm f/1.8. Provide an opt-in fixed-distance focus mode with presets 0.3, 0.5, 1, 2, 3, 5 m and infinity. Start off at 2 m. All seven distances are nominal and pending physical calibration. The minimum focus distance reported through this lens remains unverified.

On selection, request native lens positioning without AF search and verify completion before reporting ready. On unsupported lens, timeout, lens removal or unknown position, show unavailable/error and do not claim focus readiness. Disable restores ordinary focus behavior. Default off. Physical UI bindings remain open. No changes to normal AF, HSL, boot or updater intended.

Acceptance: repeatable measured focus at each supported preset within a tolerance to be established through optical calibration; test approach from both directions, power cycle, lens change and error handling. Offline tests cannot establish physical focus accuracy. Full Press Snap and aperture automation excluded from MVP.
