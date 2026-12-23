# Choose a Snap distance and take a shot

**Olympus PEN-F E122 · Stock 3.1 build 3101 · Design of 2026-12-22**

**Open [snap-flow.html](prototype/snap-flow.html) for the agreed design.**
The pinned [HISTORICAL prototype](prototype/index.html) preserves the
earlier settings preview for controller tests.

Choose the first-generation 17 mm f/1.8. The mockup simulates a successful
focus check at all seven nominal presets. The [design and evidence](SNAP_UI_DESIGN.md)
describe what still needs verification. No Snap firmware has been built
or tested on a camera.

## Choose a distance and start Snap

1. **Start off at 2 m.** The proposed [stock menus](../../../research/penf_snap_focus/MENU-STUDY.md#adding-snap-entries)
   put **Snap** on Fn1 and **Snap distance** on Fn2 in Button Function.
   Custom Menu A → AF/MF → **Snap distance** sets the starting distance.
   The mockup starts with both buttons assigned. The distance stays in
   [RAM until power-off](../../../research/penf_snap_focus/PERSISTENCE-AND-PRESETS.md).
2. **Press Fn1** (key **1**). The camera would use MF. Look for SNAP in
   the status row and **2.0 m** and **Focusing** at the top right. The left bar
   marks the target. Wait for **Ready** before relying on the indication.
3. **Change aperture** with the front dial (**Q/W** or click an f-number).
   With Ready, the painted zone on the vertical bar widens or narrows
   immediately. It estimates depth of field for 17 mm and a 0.015 mm
   circle of confusion. The scale is roughly logarithmic. The centre
   stays clear. This layout is required if [live aperture and display support](../../../research/penf_snap_focus/EXTERNAL-EVIDENCE.md#new-pen-f-leads-and-static-results)
   can be verified on both LCD and EVF.
4. **Press Fn2** (**2**) while Snap is on. The proposed ISO/WB-style strip
   reads **m 0.3 0.5 1 2 3 5 INF**. Use the rear dial or arrows to move.
   Each accepted turn applies immediately. Ready and its zone disappear
   while the new distance is checked. From 2 m, turn left once to try
   **1 m**. Wait for Ready. See [grey presets](#grey-presets) before
   trying a blocked distance.
5. **Close the strip** with **OK** (Enter), **MENU** (Esc) or a half-press
   (**H**). MENU keeps the applied change. The [direct control trial](../../../research/penf_snap_focus/menu_trace/FN-ENTRY.md#one-strip-with-seven-values)
   found a write on the turn and no undo on MENU. Physical closing and
   the front dial while open remain unverified. The mockup allows aperture
   changes with the strip open.
6. **Use the shutter button.** Half-press, then shoot (Space).
   With Snap on, the target behaviour
   is no AF and stock AEL/AFL exposure handling. Suppress AFL and keep AEL
   when requested. The mockup assumes uninterrupted focus. The [controller
   preview](#when-ready-disappears) withdraws Ready if that cannot be proven.
7. **Press Fn1 again** to switch off and restore your focus mode. There
   is no OFF entry. Fn2 cannot open the strip while Snap is off.

With the strip closed, Snap never takes the mode A controls. The front
dial sets aperture, the rear dial changes exposure compensation and the
camera arrows select the AF target. The mockup's **←/→** keys stand in
for the rear dial, so they change compensation with the strip closed.

**Turn off touch shutter and focus bracketing before pressing Fn1.**
The [model](../../../research/penf_snap_focus/TOUCH-MECHANISM.md)
leaves both settings alone. Try enabling either in the mockup. Fn1 shows
**Turn off touch shutter** first if both are on. With focus bracketing
alone it shows **Turn off focus bracketing**. After a refusal or
withdrawal, turning off touch shutter reveals the bracketing warning
if it still applies. With both settings off, a mounted lens with no
usable distances shows **Lens not supported**. If the lens supports
any distance, the setting warning clears to **Off** and Fn1 reads
**Snap on/off**. This also happens when the selected distance is grey.
The next Fn1 press checks that distance and the MF switch. A grey
distance then shows **Unavailable**. A usable distance can start a
new request after a fresh safety and MF switch check.
A setting change cannot dismiss a lens, grey distance, touch message
or input fault notice. A change during focusing,
a touch shooting message or pending bracket lens work removes Ready and
the green zone. **Touch AF (427 = 2)** also blocks Snap because release
in this mode remains unverified. With Snap off and no notice, a touch
message quietly invalidates the simulated sample. **Missing safety sample**
models a cold start or loss of coverage. While Off, tick it and clear it
again. The next Fn1 press should show **Focusing**. Clearing the box
simulates a valid sample, verified drain and fresh manual clearance.
This also works if the first sample arrived before mounting the lens.
After a conflict the preview assumes separate confirmation that the
competing work has ended. The desktop examples otherwise start cleared.

Try **Send sample without ID** while Off. Changing lenses leaves
**Unavailable** on screen and the Snap shortcuts disabled. Clear
**Missing safety sample** and any pending lens work, then choose
**Check sample and MF switch**. The preview returns to Off.

## Grey presets

The strip greys out distances below the lens's minimum focus distance or
without a calibration row for that lens. Arrows and the rear dial skip
grey entries and stop at either end. Confirming a grey entry in AF/MF
stops Snap, closes the strip, cancels any pending check and shows
**Unavailable**. The previously accepted distance stays stored.
In [the historical settings preview](prototype/index.html), changing the distance
to a grey row rejects the entire draft. To return both Fn buttons to
stock, leave the distance unchanged and choose **None**. The assignment
and **Distance scale** apply even with no lens or an unrecognised lens.
If you also try to enable Snap on that grey row, expect **Unavailable**
even with touch shutter or focus bracketing on. The saved distance is preserved.

Save 5 m on the 17 mm, switch to the 14 mm and choose **Simulate restart**.
The mockup keeps its test record in memory across simulated restarts
and displays 2 m. Switch back to the 17 mm to restore 5 m.

Repeat with 3 m and the partial synthetic profile. Confirm the displayed
2 m in AF/MF or change only the Fn assignment in the settings preview.
Switch back to the 17 mm and check that 3 m returns. Starting Snap at
2 m also keeps the saved 3 m. Repeat the test and choose 1 m instead.
This time the 17 mm keeps 1 m.

Select **M.Zuiko Digital 17 mm f/1.8 · SD test profile** to try all seven
simulated rows. A matching SD profile with at least one usable distance
replaces the entire built-in table for that lens.
**SNAP TEST** marks the status and **TEST** marks both distance controls.
Missing SD rows stay grey.

With Snap off, choose **17 mm · empty SD** or **17 mm · SD below minimum**.
Neither card record has a usable distance. Press Fn1 to see **SNAP** with
all seven built-in distances and no TEST marks. If neither source has a
usable distance for the mounted lens, Fn1 shows **Lens not supported**
and leaves Snap off.
Press **Fn1** to dismiss this notice. Fitting a supported lens also
clears it. Snap stays off until you start it again.

Both mockups simulate the file decision without reading a card. Snap v1
assumes the owner's card. CRC detects accidental corruption only and
does not protect against tampering. With **17 mm · bad SD file**, the
whole file is ignored. Fn1 starts from the built-in profile with plain
**SNAP**. With **SD only · bad SD file**, there is no built-in profile
and Fn1 shows **Lens not supported**.

With **17 mm · malformed SD row**, a duplicate 0.3 m entry invalidates the
profile even though both copies fall below the minimum. All distances
stay grey and Fn1 shows **Lens not supported**. Fix or remove that
profile to use Snap with this lens again.

Two distances may share part of their pulse range, especially 5 m and
infinity. Both remain available. The [offline controller](../../../research/penf_snap_focus/SF-009.md#calibration)
checks the selected distance with a minimum tolerance of one pulse.
The mockups illustrate the result without measuring a lens.

- **M.Zuiko Digital 17 mm f/1.8** (first generation) comes first in
  the planned BIN. All seven nominal rows are simulated.
  Select **Synthetic test lens** to grey out **0.3, 0.5 and 3 m** in both
  the AF/MF row and the Fn2 strip. Press Fn1, then Fn2. Turn right
  once from 2 m to reach 5 m. Choose 3 m in AF/MF while **Focusing**
  to see **No calibration at 3.0 m**. Switch to the 17 mm. The notice
  clears, Snap stays **Off** and the last accepted distance is still
  5 m. If you keep the synthetic lens mounted, press Fn1 to dismiss,
  release it and press again to retry.
- **Panasonic Lumix G 14 mm f/2.5 II (H-H014A)** is next for the
  second built-in profile once the 17 mm passes on camera. It
  awaits a [physical compatibility check](../../../research/penf_snap_focus/physical/TEST-PLAN.md#optional-stock-observations).
  Selecting it shows all seven presets in grey in a read-only preview.
  No strip step can change the distance. Changing lenses during a focus
  check cancels it. Switching back to the 17 mm after **Lens not
  supported** returns to Off. It cannot restore Ready.
- **M.Zuiko Digital 25 mm f/1.8** is planned for the SD file, which
  holds up to four experimental profiles (**SNAP TEST**). If the Lumix
  has problems in testing, the 25 mm takes its BIN slot.

Each lens needs its own calibration on camera. No preset has passed
optical tests yet. If two profiles do not fit with the final adapters,
only the 17 mm will be built in.

## What you see

The rest of this guide describes the [offline controller preview](../../../research/penf_snap_integration/README.md#lcd-and-evf).
It tests a simulated lens and retains the historical setup draft and Fn2
cycling behaviour. The historical diagrams below illustrate those tests.
The controller preview lacks the new strip and painted bar.

**SNAP 2.0 m** is the distance you chose. Amber **Focusing** means Snap
is still checking it. Only green **Ready** confirms it for this simulated
attempt. A green button indicates a selection or a press.
Switching displays alone leaves the result unchanged.

![Enlarged LCD and EVF labels for the same 2 m preset. Focusing waits for confirmation, Ready confirms this attempt and Unavailable means Snap is inactive.](assets/snap-displays.svg)

**Off** hides the label. **Unavailable** leaves the chosen distance visible
with Snap inactive. The [other results](../../../research/penf_snap_integration/CONTROLLER.md#identity-time-and-decisions)
are **Focus error**, **Timed out** and **Out of tolerance**. None confirms focus.
At **Timed out**, Snap still uses MF and blocks focus lock. The timeout
takes priority over the one-second notice. Press **Fn1** to turn Snap off,
then release it and press again to try the same distance.

After an ordinary interruption, the lab's Fn2 shortcut changes the
distance and keeps **Unavailable** visible. Press Fn1 once to dismiss.
Release Fn1, resolve the interruption and press again to try. Holding
Fn1 cannot do both.

If you change the assignment while holding Fn1 or Fn2, the original
function still handles a matching release.

**If an input is late, duplicated or missing its press information**,
Snap shows **Unavailable** and discards any open setup changes. The
camera gets the input and the remaining releases. Neither Fn1 nor a
lens change clears this warning. Release all buttons and return to still photo mode.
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
  after remounting. In the controller preview a lens change also ends a
  selection showing **Focus error**, **Timed out** or **Out of tolerance**.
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
uses English for every Snap notice, whatever the stock menu language.
Both displays still need physical checks.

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
