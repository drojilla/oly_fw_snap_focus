# Snap shows Ready only after a fresh position check confirms the preset

**Olympus PEN-F E122 · Stock 3.1 build 3101 · Offline model**

Snap lets you choose a fixed focus distance for still photos. This preview
uses a simulated lens. No Snap firmware has been built or tested on a camera.

## What you see

In the [LCD and EVF preview](../../../research/penf_snap_integration/README.md#lcd-and-evf),
**SNAP 2.0 m** is the distance you chose. **Focusing** means Snap is
still checking it. Only **Ready** confirms it for this attempt.
Switching displays alone leaves the result unchanged.

![Enlarged LCD and EVF labels for the same 2 m preset. Focusing waits for confirmation, Ready confirms this attempt and Unavailable means Snap is inactive.](assets/snap-displays.svg)

**Off** hides the label. **Unavailable** leaves the chosen distance visible
with Snap inactive. The [other results](../../../research/penf_snap_integration/CONTROLLER.md#identity-time-and-decisions)
are **Focus error**, **Timed out** and **Out of tolerance**. None confirms focus.
At **Timed out**, Snap still uses MF and blocks focus lock. The timeout
takes priority over the one-second notice. Press **Fn1** to turn Snap off,
then release it and press again to try the same distance.

## Choose a distance and start Snap

At [power-on](../../../research/penf_snap_focus/SF-011.md#interaction-and-states),
Snap is always off. A fresh simulation starts at 2 m with no shortcuts
assigned. With the [preview shortcuts](../../../research/penf_snap_focus/SF-011.md#logical-key-and-switch-events)
assigned, each key acts once per press. Release it before pressing again.

- **Fn2** cycles through 0.3, 0.5, 1, 2, 3 and 5 m, then infinity
  (**SNAP ∞**) and back to 0.3 m. You can choose a preset before
  enabling Snap. While active, Snap drops the old confirmation and checks the new preset.
- **Fn1** starts Snap if the checks pass. Snap remembers your focus mode
  and uses manual focus (MF). Press Fn1 again to turn Snap off and
  restore your mode.
- **After an ordinary interruption**, press Fn1 once to dismiss
  **Unavailable**. Release Fn1, resolve the interruption and press
  again to try. Holding Fn1 cannot do both.

If you change the assignment while holding Fn1 or Fn2, the original
function still handles a matching release.

**If an input is late, duplicated or missing its press information**,
Snap shows **Unavailable** and discards any open setup changes. The
camera gets the input and the remaining releases. Fn1 cannot dismiss
this warning. Release all buttons and return to still photo mode.
The preview needs a fresh check of the lens and a clear MF switch.
Once any focus lock is resolved and the warning clears, Snap is off.
Start a new attempt to obtain a new **Ready** indication.

![Off leads through the lens, focus lock, MF switch and calibration checks to Focusing. Ready requires A3 submission, successful A3 ACK, independent motion stop, D1/AD activation, full reply copy and successful callback, in that order. Failed checks lead to Unavailable.](assets/snap-flow.svg)

The [six steps](../../../research/penf_snap_focus/SNAP-FOCUS-STATUS.md#provisional-contract)
must belong to the same attempt. After the A3 acknowledgement, Snap
needs independent evidence that the lens stopped. A position query
(D1/AD) started before that stop cannot qualify, even if the reading
matches. Movement at or after the stop sends Snap back to **Focusing**
for a later stop and a fresh query under the original deadline.

## When Ready disappears

- **Both shutter stages** [remain available](../../../research/penf_snap_integration/USER-GUIDE.md#when-ready-disappears).
  A half or full press withdraws Ready before the shot unless the model
  can verify focus through exposure. Releasing the shutter cannot restore it.
- **Lens loss, remount or manual takeover** [end the attempt](../../../research/penf_snap_focus/SF-011.md#interaction-and-states).
  An uncertain MF switch does too. Snap restores the previous mode and
  shows **Unavailable**. Even the same lens needs a fresh switch check
  after remounting.
- **Changing modes** turns Snap off at the [first indication](../../../research/penf_snap_integration/CONTROLLER.md#remount-and-mode-indications).
  The new settings take precedence even if they also use MF. Back in
  photo mode, Snap needs a fresh switch check. Sleep also clears held
  keys and requires the model to identify the lens again.

## What the AEL/AFL button does

While Snap is active, the [button's function in MF](../../../research/penf_snap_integration/afl_assignments/README.md#per-assignment-result)
determines what happens on a verified press. To meter a bright area
and recompose, choose exposure lock. With one button, a hold lasts
until you release it. A toggle lasts until the next press.

![During Focusing or Ready, Snap keeps exposure lock and blocks focus lock when the two actions can be separated. A possible focus lock prevents activation. An unknown exposure level allows activation but prevents a toggle while Snap is active. The camera handles a new press after a lost release.](assets/snap-locks.svg)

The [one-second notices](../../../research/penf_snap_integration/afl_assignments/NOTICE.md#behaviour-and-placement)
describe what Snap blocked. Neither confirms exposure lock.
The [preview](../../../research/penf_snap_integration/USER-GUIDE.md#what-the-notices-mean)
shows Spanish or Japanese when the matching menu is selected. All other
menu languages use English. Both displays still need physical checks.
If the stock Japanese font cannot show the notices, only the Japanese
menu will switch to English notices. Spanish stays available.

[Sleep clears the simulated AEL toggle](../../../research/penf_snap_integration/afl_assignments/README.md#sleep-and-the-ael-toggle).

**When you release a button**, a matching release follows the original
press, even if you have switched Snap off. The model uses the saved
assignment if the lookup is missing. A changed assignment can prevent
the preview from telling which lock the camera released.

**If the lock function is unknown**, the camera handles the press.
A possible focus lock ends the attempt. An uncertain exposure level
alone leaves focus unchanged. The [input checks](../../../research/penf_snap_integration/CONTROLLER.md#shared-input-clock)
still apply to every press, even when it controls exposure alone.

**Before starting again**, release the button. If the preview cannot
verify that release, assigning the focus lock key to Snap leaves the
warning in place. Trying to start Snap shows **Unavailable**. Return
the key to the camera and press and release it once in still photo mode.
A tap in video or during a mode change leaves the warning in place.
You can also let the camera sleep and return to still photos after waking.
In either case, release both keys and remove any camera lock assignment
from Fn1 and Fn2 before assigning them to Snap. Snap needs confirmation
that the camera has finished focusing and a new MF switch check.
Follow the [recovery steps](../../../research/penf_snap_integration/USER-GUIDE.md#back-to-normal)
even if the camera may have locked focus while Snap was off.

**An unknown exposure level still lets you start Snap.** If the model
cannot tell which way a toggle would go, pressing it while Snap is
active shows **Unavailable**. This can happen after an uncertain release
or when you hold exposure lock on one button and try to toggle it on
another. With Snap off, the toggle goes to the camera. In the
[two-button simulation](../../../research/penf_snap_integration/afl_assignments/README.md#a-hold-and-a-toggle-on-different-keys),
that toggle cancels the first button's hold. Releasing it then sends
no extra unlock. A fresh exposure reading or a new, complete hold and
release gives the model a known level again.

## Verified offline and still to check on camera

The [offline checks](../../../research/penf_snap_focus/SNAP-FOCUS-STATUS.md#phase-status)
include static analysis and bounded GNU MN10300 runs with simulated inputs.
The [isolated controller and Python model](../../../research/penf_snap_integration/CONTROLLER.md#differential-evidence)
tested all 120 orders of the five events after submission. Only one
qualified. The [virtual tests](../../../research/penf_snap_focus/README.md#reproduce-the-published-checks)
cover buttons and both display previews.

**Camera tests are still pending.** The first-generation M.Zuiko Digital
17 mm f/1.8 needs [optical checks](../../../research/penf_snap_focus/physical/TEST-PLAN.md#what-would-close-each-open-question)
at every preset from both directions. Lens travel, stop detection, fresh
position feedback, focus through exposure, button assignments, exposure
lock and both displays still need physical tests.
