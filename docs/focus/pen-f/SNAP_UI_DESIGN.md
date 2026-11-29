# Snap Focus UI design — proposal

Target: Olympus PEN-F 3.1 build 3101. These are design proposals, not verified firmware capabilities.

## 1. Focus mode
Long-term add SNAP to existing S-AF, C-AF, MF, S-AF+MF, C-AF+TR selector and Super Control Panel. MVP should reuse MF internally rather than introduce a new native enum.
![Focus selector](assets/focus-mode.svg)

## 2. Physical buttons
Assignable SNAP ON/OFF (suggested Fn1) restores previous focus mode when disabled. SNAP Distance (suggested Fn2) selects 1, 1.5, 2, 2.5, 3.5, 5 m or infinity. Investigate existing MF toggle as a candidate, not a confirmed hook.
![Buttons](assets/snap-buttons.svg)

## 3. Custom menu
Proposed AF/MF submenu: Snap Focus ON/OFF, Snap Distance, Snap Button (Fn1/Fn2/REC/None subject to availability), Show DOF indicator, Restore Snap on power-up. Default activation off.
![Menu](assets/snap-menu.svg)

## 4. LCD and EVF
Display SNAP and selected distance, distinguish pending/error from confirmed focus. Optional theoretical DOF from focal length, aperture and circle of confusion; not a measurement of actual focus. Illustration uses 17 mm, f/8, CoC 0.015 mm, 2 m.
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

Original supplied SVG with graphical focus-distance and depth-of-field scale (illustrative, not calibrated).

![Original Snap UI concept](assets/snap-ui-concept.svg)

## SF-011 offline contract

See the [interaction and persistence contract](../../../research/penf_snap_focus/SF-011.md) for the MVP state transitions, preference format, and offline checks.
