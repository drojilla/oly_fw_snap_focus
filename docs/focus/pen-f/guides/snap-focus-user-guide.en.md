# Snap Focus: a quick-shooting focus mode (owner's guide)

**Olympus PEN-F E122 · Stock 3.1 build 3101 · English guide, draft of 2026-12-26**

**Languages:** English · [Español](snap-focus-user-guide.es.md) · [日本語](snap-focus-user-guide.ja.md)

> **Draft preview — not yet available on any camera.** This guide describes the
> *planned* Snap Focus experience. No Snap firmware has been built, installed or
> tested on a camera, and no distance has passed an optical test yet. Lens
> support, especially the Panasonic Lumix G 14 mm f/2.5 II, is still being
> checked and is **not confirmed on hardware**. Read this as a preview of the
> intended behaviour; details may change once camera testing begins. The
> engineering status lives in
> [SNAP-FOCUS-STATUS.md](../../../../research/penf_snap_focus/SNAP-FOCUS-STATUS.md).
> This is the English guide; the Spanish and Japanese versions are linked above.

## What Snap Focus is and when to use it

Snap Focus sets the lens to one fixed distance so you can shoot at once, without
waiting for autofocus. It is made for street and snapshot photography, in the
spirit of a Ricoh GR snap mode. You pick a distance, choose an aperture for
enough depth of field, and shoot the moment it happens.

Use it when:

- You want the fastest possible shutter response with no autofocus delay.
- Your subjects sit at a roughly known distance (for example, 2 m on the street).
- You would rather pre-set focus than hunt for it shot by shot.

Snap Focus works only in still-photo mode and only with a recognised lens
(see [Supported lenses](#supported-lenses-and-the-snap-test-profile)).

## Turning Snap Focus on and off (Fn1)

Snap Focus lives on the **Fn1** button.

- **Press Fn1 to turn Snap on.** The camera switches to manual focus and sets
  the lens to your chosen distance. The screen shows **SNAP** and the distance.
- **Press Fn1 again to turn Snap off.** Your previous focus mode comes back.

There is no on/off entry in the menus and no separate OFF step: one Fn1 press
starts it, one more stops it. Every time you power the camera on, Snap starts
**off** and the distance returns to **2 m**. The distance you last chose is kept
only while the camera is on; it is not saved across a power cycle.

Before your first Fn1 press you assign the buttons once, in the stock menus:

- Custom Menu B → Button Function → **Fn1** = **Snap**
- Custom Menu B → Button Function → **Fn2** = **Snap distance**
- Custom Menu A → AF/MF → **Snap distance** sets the starting distance.

## Choosing the distance (Fn2) and reading the display

With Snap on, press **Fn2** to open the distance strip. It shows seven fixed
distances, with the unit shown once on the left:

```text
m   0.3   0.5   1   2   3   5   INF
```

`INF` means infinity (far distance). Turn the rear dial or use the arrows to
move along the strip. Each step you choose is applied straight away. Close the
strip with **OK**, **MENU**, or a half-press of the shutter; the distance you
picked stays set. Fn2 only opens the strip while Snap is on.

On the LCD and the viewfinder you see:

- **SNAP** in the status row, and the chosen distance at the top right
  (for example **2.0 m**).
- **Focusing** in amber while the camera is still setting the lens.
- **Ready** in green once the distance is confirmed for this attempt.
- A vertical distance bar on the left. When the shot is **Ready**, a shaded
  band on the bar shows the estimated in-focus zone (depth of field). Change the
  aperture and the band updates live: a smaller aperture widens it.

Wait for green **Ready** before you rely on the focus. **Focusing** means the
camera is still working. If you change the distance, **Ready** and the shaded
band disappear while the new distance is checked.

## Supported lenses and the SNAP TEST profile

Snap Focus only runs with a lens it recognises. Each lens needs its own
calibration, and no lens has passed optical testing yet.

- **Built-in lens (planned first):** the first-generation
  **M.Zuiko Digital 17 mm f/1.8**. This is the default target.
- **Second built-in lens (planned, not yet confirmed):** the
  **Panasonic Lumix G 14 mm f/2.5 II (H-H014A)**. It is still awaiting a
  physical compatibility check and may not make the final list.
- **SD card profiles (experimental):** a profile file on the SD card can add
  experimental lens support. When an SD profile is in use, the screen shows
  **SNAP TEST** and the distance controls are marked **TEST**. The
  **M.Zuiko Digital 25 mm f/1.8** is planned for an SD profile, and would take
  the second built-in slot if the Lumix has problems in testing.

A valid SD profile replaces the built-in table for that lens. If the SD profile
is empty, below the lens's minimum distance, or damaged, the camera falls back
to the built-in profile and shows plain **SNAP**. Do not expect lenses other
than the ones listed above; support beyond them is not decided.

**Greyed-out distances.** Any distance closer than the lens can focus, or with
no calibration for that lens, is shown greyed out. The strip skips grey entries
as you turn the dial. If you force a grey distance, Snap stops and shows
**Unavailable**; your last working distance is kept.

**Changing lenses turns Snap off.** Swapping the lens while Snap is on withdraws
it. Fit a supported lens and start again.

## What changes while Snap is on

- **Touch shutter is off (version 1).** Snap and touch shutter do not run
  together yet. Turn off **touch shutter** and **focus bracketing** before you
  press Fn1. If either is on, Fn1 shows **Turn off touch shutter** or
  **Turn off focus bracketing** instead of starting Snap. Turn the setting off
  and the notice clears; the next Fn1 press starts Snap.
- **Focus is manual and fixed.** The camera does not autofocus. The front dial
  still sets aperture, and the rear dial still sets exposure compensation when
  the distance strip is closed.
- **The exposure-lock button still works.** If you have assigned exposure lock
  (AEL) to a button, you can still meter a bright area and recompose while Snap
  is on.
- **All Snap text is in English.** The on-screen Snap labels are English even if
  the rest of your camera menus are in another language. This keeps the labels
  short on the camera screen.

## Limits and what is not in version 1

- **No touch shooting with Snap** (planned for a later version).
- **No full-press "snap to hyperfocal."** A GR-style jump to a far focus on a
  full shutter press is only a version-two idea, not in version 1.
- **The distance is not saved.** It returns to 2 m at every power-on.
- **Ready can drop before the shot.** Pressing the shutter part-way or fully can
  withdraw **Ready** if the focus cannot be confirmed; releasing the shutter
  does not bring it back. Start the distance again if you need a fresh
  **Ready**.
- **Snap fails safe.** If an input looks late, repeated or incomplete, Snap does
  not guess: it shows **Unavailable** and switches off. This is deliberate.

## Troubleshooting

- **Snap shows "Unavailable."** Press **Fn1** once to clear the notice, release
  the button, then press **Fn1** again to try the same distance. If you changed
  lenses, fit a supported lens first.
- **"Lens not supported."** The mounted lens is not recognised, or it has no
  usable distance. Fit a supported lens; the notice clears on its own when you
  do. Snap stays off until you start it again.
- **The distance I want is greyed out.** It is closer than the lens can focus,
  or that lens has no calibration for it. Pick another distance.
- **Fn1 says "Turn off touch shutter" / "Turn off focus bracketing."** Turn that
  setting off, then press **Fn1** again.
- **"SNAP TEST" is showing.** An experimental SD-card profile is in use for this
  lens. That is expected with an SD profile and marks test calibration.
- **It stays on "Focusing" and never reaches "Ready."** The camera could not
  confirm the distance for this attempt. Turn Snap off and on again, or choose a
  different distance.

## See also

- [Choose a Snap distance and take a shot](../SNAP_FLOW.md) — the detailed design walkthrough.
- [Snap Focus UI design](../SNAP_UI_DESIGN.md) — the interface decisions and open questions.
- [Interactive prototype](../prototype/snap-flow.html) — try the controls offline in a browser.
