# Snap Focus and your camera controls

**Draft for the Olympus PEN-F, firmware 3.1 build 3101.** This describes proposed
behaviour. Button assignments, exposure lock and the display still need checks
on a camera. The offline preview does not implement these lock rules yet.

Snap holds a chosen distance for still photos. **Ready** means Snap has
confirmed that distance for this attempt. If Ready disappears, you can still
take a picture. Check focus yourself or start Snap again and wait for a fresh
confirmation.

## Which controls change while Snap is on?

Check what your button does in manual focus (MF). The same **AEL/AFL** label can
mean exposure lock (AEL) or focus lock (AFL). The setting names and numbers you
see on the camera have yet to be verified. The rule follows the function you
get when you press the button.

| What you use | What Snap does |
| --- | --- |
| A button that locks just exposure | Keeps exposure lock, including its usual hold or toggle behaviour. You can meter, lock exposure and recompose. |
| AEL/AFL set to lock focus in MF, or a focus lock control | Blocks focus lock. In the paths tested, that press has no separate exposure lock to keep. To lock exposure, use a control set to AEL. |
| A button offering both locks | If the two actions can be told apart, exposure lock still works and only focus lock is blocked. If they cannot be separated, the whole action is blocked. No combined press has been confirmed yet. |
| Fn1, Fn2, another custom button, the movie button used as a shortcut, or a lens button | The same lock rules apply wherever the button is assigned to a lock. A shortcut that becomes focus lock when selecting an AF target is also blocked, even if its usual job is different. Other shortcuts keep their usual jobs. |
| Arrow keys, dials, menus and colour controls | Keep their usual functions. Ordinary arrow presses are unaffected. A forced focus lock shortcut would be blocked. Changing shooting mode is covered below. |
| Shutter button | Both stages still work. A half-press that starts AF, or might do so, clears Ready before shooting. Snap cannot promise focus through the exposure if another function can move the lens. |
| Mode dial, C1–C4 or Myset recall | The change goes ahead and clears Ready immediately, even if the new settings also use MF. The new settings take priority. |
| Movie recording, playback or sleep | These still work and end Snap confirmation. Returning to still photos or waking the camera does not bring Ready back. |
| Moving the focus ring, engaging the manual focus clutch, or changing the lens | Movement clears Ready. Manual takeover, an uncertain clutch position or losing the lens stops Snap. Check the lens and start again. |
| Switching between the screen and viewfinder | A display change alone keeps Ready if focus and lens identity remain confirmed. If that cannot be checked, Ready disappears. |

In the tests, selecting an AF target could turn a shortcut into focus lock
even if you assigned it to RAW, one-touch white balance, AF/MF switching,
exposure preview, HDR bracketing, the bracketing menu, a test shot, AF home,
magnification, the viewfinder level or no function. Snap blocks the focus
lock in that situation. You can still use the shortcut for its usual job
when it does not request focus lock.

A blocked press may briefly show **AFL blocked** or **Button blocked**. If the
camera stops the press before it can affect focus, it can keep Ready. If a
focus lock request gets through, or Snap cannot tell what happened, Ready
disappears. Releasing the button does not restore it.

## Back to normal

Turn **Snap Focus off** and release any held buttons. Ordinary focus and lock
functions are available again on the next press. If you also assigned a
button to turn Snap on or change the distance, restore its previous assignment
to use its old shortcut. Snap starts off after a restart.
