# Snap Focus and your camera controls

**Offline preview for the Olympus PEN-F, firmware 3.1 build 3101.** Everything
below describes the simulation. The real buttons, menu labels, exposure lock,
lens movement, focus accuracy and both displays still need camera tests.

Snap holds a chosen distance for still photos. **Ready** means the simulated
lens has confirmed that distance for this attempt. If Ready disappears, you
can still take a picture. Check focus yourself or start Snap again and wait
for a fresh confirmation.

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
| Fn1, Fn2, another custom button, the movie button used as a shortcut, or a lens button | The same rule follows the function of the button when pressed. A button already assigned to Snap cannot also be assigned to a stock lock. |
| Arrows, dials, menus and colour controls | Keep their usual jobs. A simulated arrow assigned to focus lock follows the lock rule. Normal navigation stays available. |

These actions assume Snap can identify the press. The camera handles
a lock press that arrives out of order or follows a missed release. It also
receives a release that contradicts the original assignment. Snap cannot
predict the result. Possible focus lock ends the attempt.

If Snap handled an Fn1 or Fn2 shortcut, it keeps the release even if
you remove the shortcut while holding the key. An unnumbered release
also lets you press the key again.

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
controls**, enable Snap and try the blocked buttons. Switch between LCD and
EVF to see the same distance and status.

| English notice | Icon in the other 33 menu languages | Meaning |
| --- | --- | --- |
| **AFL blocked** | Crossed-out focus brackets | Snap stopped the focus action. |
| **Button blocked** | Crossed-out button | Snap stopped the entire action. |

Neither notice confirms an exposure lock. The message lasts one second.
Holding the button or switching displays does not extend it. Warnings and
errors take priority. Translations and how well the icons work on the
physical displays still need checking.

## When Ready disappears

- Both shutter stages stay available. If either could start autofocus or
  focus might change during exposure, Snap withdraws Ready before the shot.
- If a focus lock gets through or an uncertain press or release could
  affect focus, Snap shows
  **Unavailable**. Let go of the button and check the lock settings. A release
  or a late focus result cannot bring Ready back.
- Changing shooting mode, selecting C1–C4 or recalling Myset clears Ready
  immediately, even when the new settings also use MF. The new settings win.
- Movie recording, playback and sleep end Snap. Returning to still photos
  or waking the camera does not bring Ready back.
- Movement clears Ready. Taking manual control, an uncertain clutch position
  or losing the lens stops Snap. Check the lens before starting again.
- Switching between screen and viewfinder alone keeps Ready while Snap can
  still confirm focus and lens identity.

## Back to normal

Turn Snap off and release held buttons. Snap still handles the matching
release of a blocked press. The next press uses the normal assignment. To restore a shortcut
you assigned to Snap, change its assignment back. Snap starts off after a restart.

With the preview's default shortcuts, press **Fn1** once to dismiss
Unavailable. Wait for any other focusing or lock operation to finish.
Once the lens and switches have been checked again, press **Fn1** a second
time to start a new attempt. Wait for a new Ready indication.
