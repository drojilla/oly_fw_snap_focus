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
| Arrows, dials, menus and colour controls | Keep their usual jobs outside Snap setup. A simulated arrow assigned to focus lock follows the lock rule. |

In the simulated Snap setup menu, either dial edits the selected row
one click at a time. If the preview receives several clicks as a single
turn or cannot tell their direction or order, it leaves the row alone.
Turning a dial in this menu cannot change the simulated exposure.
If OK or Menu arrives late or tied with another input, the draft stays
open and unchanged. Release the key and press it again to apply or cancel.

These actions assume Snap can identify the press. The camera handles
a lock press that arrives out of order or follows a missed release. It also
receives a release that contradicts the original assignment. Snap cannot
predict the result. Possible focus lock ends the attempt.

If Snap handled an Fn1 or Fn2 shortcut, it keeps the release even if
you remove the shortcut while holding the key. Releasing it rearms the
shortcut even if the release arrives with an old or missing timestamp.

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
controls**, enable Snap and try the blocked buttons. In **Menu language**,
choose **ESP** for Spanish or **JPN** for Japanese. All other menus show
the notices in English. Snap also uses English if it cannot identify the
menu language. Switching between LCD and EVF keeps the same distance
and status.

| English | Spanish | Japanese | Meaning |
| --- | --- | --- | --- |
| **AFL blocked** | **AFL bloqueado** | **AFL無効** | Snap stopped focus lock. |
| **Button blocked** | **Botón bloqueado** | **ボタン無効** | Snap stopped the entire action. |

Neither notice confirms an exposure lock. The message lasts one second.
Holding the button or switching displays does not extend it. Warnings and
errors take priority. The replay also shows crossed-out focus brackets
and a crossed-out button for a simulated lack of space. Text and icons
still need checks on both physical displays. If the stock Japanese font
cannot display the notices, only Japanese will switch to English.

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

If the preview cannot verify that you released **Fn1** or **Fn2** after
using it for focus lock, there are two ways to recover.

- Return that key to its usual camera function. In still photo mode,
  press and release it once so the preview can recognise both events
  in order. A tap in video or during a mode change cannot clear the
  warning. A release on its own from the alternate AEL/AFL function
  also leaves the warning in place.
- Let the camera sleep. After waking, return to still photos and wait
  for the preview to identify the lens again.

In both cases, release both keys and remove any camera lock assignment
from **Fn1** and **Fn2** before assigning the shortcuts to Snap again.
Sleep keeps the camera lock assignments. Changing an assignment cannot clear a
warning. The preview must confirm that the camera has finished focusing
and check the MF switch again. With the shortcuts assigned,
press **Fn1** once to dismiss **Unavailable** if it is still showing,
then release the key. Press **Fn1** to start a new attempt and wait
for a new **Ready** indication.
