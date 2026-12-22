# Snap Focus UI design — proposal

These Olympus PEN-F 3.1 build 3101 mockups are historical. See [the current Snap flow](SNAP_FLOW.md) for the controls and display states in the offline model.

## 1. Focus mode
The initial design uses MF internally. A later version could add SNAP to the existing S-AF, C-AF, MF, S-AF+MF and C-AF+TR selector and the Super Control Panel.
![Focus selector](assets/focus-mode.svg)

## 2. Physical buttons
Assignable SNAP ON/OFF (suggested Fn1) restores previous focus mode when disabled. SNAP Distance (suggested Fn2) selects 0.3, 0.5, 1, 2, 3, 5 m or infinity. Investigate existing MF toggle as a candidate, not a confirmed hook.
With Snap inactive and `Unavailable` visible, Fn1 dismisses the notice and leaves the previous focus mode in control. Release Fn1 and press again to request activation. A held key cannot dismiss and start a request on the same press.

![Buttons](assets/snap-buttons.svg)

## 3. Custom menu
The proposed AF/MF submenu includes a Snap Focus toggle, distance selection, button assignment and an optional depth-of-field indicator. Button availability still needs verification. The power-up option in the original concept is outside the current model.
![Menu](assets/snap-menu.svg)

## 4. LCD and EVF
Display SNAP and selected distance, distinguish pending/error from confirmed focus. Optional theoretical DOF from focal length, aperture and circle of confusion; not a measurement of actual focus. Illustration uses 17 mm, f/8, CoC 0.015 mm, 2 m.
The [pinned prototype](prototype/index.html) uses the current presets and a 2 m default. Its manual sandbox still shows the historical retry action. The [integrated preview](../../../research/penf_snap_integration/README.md#lcd-and-evf) applies the current dismissal behavior and label in memory. Its replay requires a successful A3 ACK, an independent stop and a fresh subsequent D1/AD reading before showing Ready.

![EVF](assets/snap-evf.svg)

## 5. Implementation order
1. Fn1 toggle (medium).
2. Fixed 2 m positioning (medium after native control is understood).
3. Fn2 distance selection (medium).
4. LCD/EVF indicator (medium).
5. Custom submenu (high).
6. Native sixth AF mode (high).
7. Ricoh-style Full Press Snap (high, later milestone).

Estimates are qualitative. Native focus research and safe offline validation are prerequisites to hardware implementation.

## 6. Edge cases
Power-up defaults off; remember last selected distance if safe persistence is established. Invalidate readiness on lens change or sleep; revalidate before reporting ready. Manual-focus clutch conflict disables Snap and warns. Define photo/video transitions; initially disable in video. Unsupported lenses, timeouts and unknown position must not report ready. Preserve normal AF and HSL. No flashing without explicit approval.

## Visual provenance
SVGs are static reconstructions of the chat UI concepts, not screenshots of a real PEN-F or copies of the external camera photograph. Interactive controls are not implemented. See SPEC.md and ROADMAP.md for project scope.

## Original PEN-F interface concept

The original supplied SVG retains its historical scale. The interactive prototype places a 3 m tick at the former 3.5 m mark. Both scales are illustrative.

![Original Snap UI concept](assets/snap-ui-concept.svg)

## SF-011 offline contract

See the [interaction and persistence contract](../../../research/penf_snap_focus/SF-011.md) for the MVP state transitions, preference format, and offline checks.
