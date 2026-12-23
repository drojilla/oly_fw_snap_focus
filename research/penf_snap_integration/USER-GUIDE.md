# Snap Focus and your camera controls

**Olympus PEN-F E122 · Stock 3.1 build 3101 · 2026-12-22**

[Try the interactive mockup](../../docs/focus/pen-f/prototype/snap-flow.html)
to practise choosing a fixed distance for still photos. The first section
describes the [proposed controls](../../docs/focus/pen-f/SNAP_UI_DESIGN.md).
The later sections explain the separate offline lab. All camera controls,
focus accuracy, exposure behaviour and both displays still need physical tests.

## Choosing a distance

Power-on starts with Snap **off at 2 m**. The distance stays in
[RAM](../penf_snap_focus/PERSISTENCE-AND-PRESETS.md) for this session.
In **Button Function**, assign **Snap** to Fn1 and **Snap distance** to
Fn2. Use **Custom Menu A → AF/MF → Snap distance** to choose a starting
distance. These [stock menu additions](../penf_snap_focus/MENU-STUDY.md#adding-snap-entries)
are proposed. The mockup assumes the two assignments.

- Press **Fn1** to turn Snap on or off. With Snap on, press **Fn2** to
  open the [ISO/WB-style strip](../penf_snap_focus/menu_trace/FN-ENTRY.md#one-strip-with-seven-values).
  It shows **m 0.3 0.5 1 2 3 5 INF**. The strip has no OFF entry.
- Turn the rear dial or press an arrow. Each change applies immediately.
  The strip skips grey distances and stops at the last usable entry in
  either direction. A turn at the limit keeps the current focus check.
  **OK**, **MENU** or a **half-press** closes the strip. MENU keeps the
  change. The front dial's function while open remains unverified.
- Grey distances are below your lens's minimum focus distance or lack
  a calibration row for that lens. Choosing one in AF/MF stops Snap and shows
  **Unavailable** without moving the lens or confirming focus. Fn2 keeps
  the notice visible. Press **Fn1** to dismiss it. Release Fn1 and press
  again to try a usable distance. Changing lenses while Snap is inactive
  also clears this notice and leaves Snap off.
- With the strip closed, mode A keeps aperture on the front dial,
  exposure compensation on the rear dial and AF target on the arrows.
  Look for **SNAP** in the status row and the distance at top right.
  **Focusing** means wait. Only **Ready** paints the theoretical
  depth-of-field zone on the left bar. It updates as you change aperture.
- Half-press with Snap on to keep the distance without autofocus.
  Exposure should follow your AEL/AFL setting, keeping exposure lock
  (AEL) and suppressing focus lock (AFL). [Focus through exposure](coexistence_stock/README.md#evidence-and-recommended-policy)
  remains unverified.

**Use the physical shutter.** Leave touch shutter and focus bracketing
off. Leave touch AF off too. Both touch modes trigger the same refusal
because release with touch AF remains unverified. Snap never changes
these settings. If both are on, Fn1 shows
**Turn off touch shutter** first. After turning it off, check for
**Turn off focus bracketing**. If Fn1 refused to start or Snap stopped
because of either setting, the warning updates as you change them.
If the lens has no usable distances, you will see **Lens not supported**.
Otherwise, once both settings are off and no other interference remains,
the warning clears by itself. Snap stays **Off** even if your selected
distance is grey or the MF clutch is engaged. Pressing **Fn1** in
either case shows **Unavailable**. Choose a usable distance and release
the clutch. After a fresh MF switch check, **Fn1 · Snap on/off** starts
a new attempt from **Off**. Changing either setting during Snap or receiving
a touch shooting message removes Ready. Pending bracket lens work
also prevents confirmation, even after the setting is off.

Turning a setting off cannot clear a lens, grey distance or touch
message notice. Dismiss that notice with Fn1 before trying again.
Input faults still require the separate recovery below.

With Snap off, toggle **Missing safety sample** on and off in the
preview. The next Fn1 press starts a fresh attempt. This simulates a
new sample, verified drain and manual clearance. If focus work was
already pending, the model also requires confirmation that it ended.

To try a missing input ID, choose **Send sample without ID**. The
**Unavailable** warning survives a lens change. Fn1 and Fn2 stay
disabled. Clear **Missing safety sample** and any pending lens work,
then select **Check sample and MF switch**. The preview simulates
a fresh check and returns to Off. Press Fn1 to start again.

**Check the profile.** Snap v1 assumes you control the card. Its CRC
detects accidental corruption only. It offers **no protection against
tampering**. Use only profiles you prepared or obtained from a trusted
source. A passing CRC says nothing about focus accuracy.

- **SNAP TEST** on LCD and EVF and **TEST** in AF/MF and the strip mean
  Snap is using the card profile. One usable distance replaces the entire
  built-in table for this lens. Missing card distances stay grey.
- **SNAP** without TEST means the built-in profile is in use during
  focusing. Snap ignores a missing file, a bad header, size, count, CRC
  or list of lens identities. It also uses the built-in profile if the
  lens has no entry or every distance is absent or below the lens minimum.
- **Lens not supported** appears on Fn1 if neither source offers a usable
  distance. This includes a lens that depends on a damaged card file.
  A malformed row in this lens's record in an otherwise valid file also
  blocks the built-in profile. Fix or remove that record. A bad row for
  another lens has no effect. Switching to a supported lens clears the
  notice and leaves Snap off.

Setup, AF/MF, Fn2 and restart never adopt or save a grey distance.
Changing the setup distance to a grey entry stops
Snap with **Unavailable** and discards the entire draft. To return Fn1
and Fn2 to stock, leave the distance alone. The assignment and the
preview's scale setting still apply without a supported lens. Trying to
enable a grey distance shows **Unavailable** even with touch shutter or
focus bracketing on.

After a simulated restart the lab shows 2 m until the saved distance is
available again. Suppose you saved 3 m and the partial lens supports 2 m
but lacks 3 m. You can change the Fn assignment, confirm 2 m in AF/MF or
start Snap at 2 m. When you mount the 17 mm, 3 m returns. Choosing 1 m
replaces the saved preference. Changing lenses or switching sources
requires a new check and a fresh request.

**Try the SD profile.** In the [standalone mockup](../../docs/focus/pen-f/prototype/snap-flow.html)
choose **M.Zuiko Digital 17 mm f/1.8 · SD test profile** and press Fn1.
Look for **SNAP TEST** and seven simulated positions. Turn Snap off,
choose **17 mm · empty SD** or **17 mm · SD below minimum** and press
Fn1 again. All seven built-in positions are available under **SNAP**.
Try **17 mm · bad SD file** for the same built-in result. With **SD only ·
bad SD file** or **17 mm · malformed SD row**, Fn1 shows **Lens not
supported** and all seven positions are grey. The preview uses synthetic
profiles and reads no card.

**Try the lens selector.** The first-generation 17 mm f/1.8 has seven
[simulated rows](nominal-presets.json). No distance has passed optical
checks. Select **Synthetic test lens** to see a 1 m minimum and a missing
3 m row. The same three distances appear grey in the Fn2 strip and
the AF/MF row. Turn right once from 2 m to reach 5 m. Choose 3 m in
AF/MF to cancel the check and retain 5 m. Switch lenses while
the strip is open to close it and cancel the attempt.

An unidentified lens has seven grey entries. The 14 mm preview
illustrates this pending a
[physical compatibility check](../penf_snap_focus/physical/TEST-PLAN.md#optional-stock-observations).

The [planned BIN](../../ROADMAP.md#additional-lenses-after-the-17-mm-passes-on-camera)
has two built-in profiles. The first-generation M.Zuiko Digital 17 mm
f/1.8 comes first, then the Panasonic Lumix G 14 mm f/2.5 II (H-H014A).
Each must pass its own calibration on camera. The SD file can hold up
to four experimental profiles (**SNAP TEST**), including the M.Zuiko
Digital 25 mm f/1.8. If the Lumix has problems in testing, the 25 mm
takes its place after calibration. If the final code leaves room for
only one built-in profile, it will be the 17 mm.

The M.Zuiko Digital 45 mm f/1.8 could only be tried with an experimental
SD profile (**SNAP TEST**).

## How the offline lab differs

The [controller preview](README.md#lcd-and-evf) uses simulated evidence.
**Ready** requires a fresh position reading within the tolerance for
the selected distance. The model allows at least [one pulse](../penf_snap_focus/SF-009.md#calibration)
even if all calibration readings were identical. At a nominal 100 pulses
with zero deviation, 99 through 101 pass. The 5 m and infinity ranges
can overlap on the same lens. Both presets remain available. A reading
inside only the infinity range cannot confirm 5 m.
Ready applies only to the current attempt. If it disappears, check focus
yourself or start Snap again and wait for fresh confirmation.

Run this example from the repository root to open the strip,
change to an unidentified lens and select a grey entry in AF/MF.

```sh
python3 -B research/penf_snap_integration/lab.py strip fn1 fn2 right unknown clear distance left ok
```

With `strip` enabled, **Fn2** opens the live strip during Focusing or
Ready. Use **left** or **right** to change distance. The `distance`
command opens the simulated AF/MF row. **OK** applies the highlighted
entry and **MENU** cancels. See **Lens availability · Fn2 and AF/MF**
in the preview to compare the same states on LCD and EVF.

By default the lab keeps its historical Fn2 shortcut. It cycles
through available presets even with Snap off. It wraps at the end.
It does nothing if there is no other usable preset. During an ordinary **Unavailable**
notice it [changes the distance](CONTROLLER.md#fn1-and-fn2-as-snap-shortcuts)
without starting Snap or dismissing the notice. **Fn1** dismisses it
without starting a new request.

In the [console](README.md#try-it), edit the [setup draft](CONTROLLER.md#lock-inputs-in-the-proposed-setup-menu)
with either dial, one click at a time. OK applies the draft and MENU
discards it. Fn1 has no Snap action while you edit.

After an MF clutch interruption, setup opens with Snap off. Release the
clutch, turn Snap on in the first row and press **OK** to request focus
again, even at the same distance. If the clutch stays engaged, Snap
remains **Unavailable**. **MENU** keeps the original notice.

Those rules apply only to the lab. The following lock, notice and
recovery instructions describe that preview.

## Using exposure lock

Check what your button does in manual focus (MF). The **AEL/AFL** label can
mean exposure lock (AEL) or focus lock (AFL). For example, to meter a bright
part of a scene and then recompose, choose a button that locks exposure in MF.
A button set to focus lock will not lock exposure for you.

| What you press while Snap is on | What happens in the preview |
| --- | --- |
| Exposure lock | A hold lasts until you let go. A toggle stays on until you press it again. |
| AEL/AFL set to lock focus in MF, or a focus lock button | Snap blocks focus lock. In the paths tested, that press has no separate exposure lock to keep. |
| A button offering both locks | If the actions can be separated, only exposure lock runs. Otherwise Snap blocks the whole press. Both examples are simulated. No combined press has been confirmed on the PEN-F. |
| Fn1, Fn2, another custom button or a lens button | The same rule follows the function of the button when pressed. A button already assigned to Snap cannot also be assigned to a stock lock. |
| Movie button | If you assign [exposure or focus lock](CONTROLLER.md#movie-button-assignments), the preview follows the same rules as for any other button. With no shortcut, pressing Movie turns Snap off. We still need to check what the camera does. |
| Arrows, dials, menus and colour controls | Keep their usual jobs outside Snap setup. A simulated arrow assigned to focus lock follows the lock rule. |

If you change a shortcut while holding Fn1 or Fn2, the function that
handled the press still handles a matching release.

**If the preview loses track of an input**, Snap shows **Unavailable**
and discards unsaved setup changes. This can happen when an event arrives
late, repeats unexpectedly or lacks a matching press. The camera gets
that input and any remaining releases. Neither Fn1 nor a lens change
clears this warning.
Let go of all buttons, return to still photo mode and wait for a fresh
check that the lens is present and the MF switch is clear. Once the
warning clears, Snap is off. Press Fn1 to start again.

If the camera may still have focus locked on that key, assigning it to
Snap and pressing it again cannot clear the lock. A start attempt shows
**Unavailable**. See [how to recover](#back-to-normal).

An unknown exposure lock level still lets you start Snap. If you try
to toggle exposure lock while that level is unknown, the preview blocks
the press and shows **Unavailable**. This can happen when another button
is holding exposure lock. Release the buttons and use a complete exposure
hold and release to give the model a known level again.

In the tests, selecting an AF target could turn a shortcut into focus lock,
even for RAW, one-touch white balance, AF/MF switching, exposure preview,
HDR bracketing, the bracketing menu, a test shot, AF home, magnification,
the viewfinder level or no function. Snap blocks the focus lock in that
situation. You can still use the shortcut for its usual job elsewhere.

## What the notices mean

Choose **Exposure and focus locks** in Controller replay, or use **Explore
controls**, enable Snap and try the blocked buttons. Snap uses English
with every menu language. LCD and EVF share the distance and status.

| Notice | Meaning |
| --- | --- |
| **AFL blocked** | Snap stopped focus lock. |
| **Button blocked** | Snap stopped the entire action. |

Neither notice confirms an exposure lock. The message lasts one second.
Holding the button or switching displays does not extend it. Warnings and
errors take priority. The replay also shows crossed-out focus brackets
and a crossed-out button for a simulated lack of space. Text and icons
still need checks on both physical displays.

When **Timed out** appears, any earlier **Ready** has expired. Snap still
uses MF and blocks focus lock. Pressing the lock button leaves the timeout
visible. Press **Fn1** to turn Snap off and restore the previous focus
mode. Release it and press again to retry.

## When Ready disappears

- Both shutter stages stay available. If either could start autofocus or
  focus might change during exposure, Snap withdraws Ready before the shot.
- If a focus lock gets through or an uncertain press or release could
  affect focus, Snap shows
  **Unavailable**. Let go of the button and check the lock settings. A release
  or a late focus result cannot bring Ready back.
- If you give **any button** a function that might lock focus while
  Snap is on, the preview shows **Unavailable** even if you never press
  the button. If the preview cannot tell what the button does, the
  warning stays until sleep. See [how to recover](#back-to-normal).
- Changing shooting mode, selecting C1–C4 or recalling Myset clears Ready
  immediately, even when the new settings also use MF. The new settings win.
- Pressing **Movie** to record turns Snap off. If you hold the shutter
  halfway while starting and stopping recording, the preview keeps track
  of that half-press even if it misses the Movie release. If you assign
  a lock while holding Movie, the preview still recognises a matching
  release as part of recording. The new function applies on the next
  press. Playback and sleep also end Snap. Returning to still photos
  or waking the camera does not bring Ready back.
- Movement clears Ready. Taking manual control, an uncertain clutch position
  or losing the lens stops Snap. Check the lens before starting again.
- Changing lenses during **Focus error**, **Timed out** or **Out of tolerance**
  ends the selection. The controller preview shows **Unavailable** and
  **Lens changed**. Manual notices stay hidden during replay.
- Switching between screen and viewfinder alone keeps Ready while Snap can
  still confirm focus and lens identity.

## Back to normal

For a normal stop, turn Snap off and release held buttons. Snap still
handles the matching release of a blocked press. The next press uses
the normal assignment. To restore a shortcut you assigned to Snap,
change its assignment back. Snap starts off after a restart.

If you changed a button to a function that might lock focus while Snap
was on, or the preview missed a focus lock release, choose one of these
ways to recover. This applies to every affected button, including Movie.

- If the preview recognises the button's function as focus lock, alone or
  combined with exposure lock, let go of the button. Return it to camera
  control if Snap uses it as a shortcut. In still photo mode, close the
  menu and press and release that same button once. Repeat for each
  affected button. A release alone or a tap in video cannot clear the warning.
- Let the camera sleep. Use this option if the preview cannot identify
  the function. Pressing and releasing the button cannot clear the
  warning in that case. After waking, return to still photos and wait
  for the preview to identify the lens again.

Sleep keeps your button assignments. Changing an assignment alone cannot
clear the warning. Wait for the preview to confirm that the camera has
finished focusing and check the MF switch again. If you want to use
**Fn1** and **Fn2** for Snap, release both buttons and remove any camera
lock functions from them before assigning the shortcuts. With the shortcuts
assigned, press **Fn1** once to dismiss **Unavailable** if it is still showing,
then release the key. Press **Fn1** to start a new attempt and wait
for a new **Ready** indication.
