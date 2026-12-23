# Snap Focus UI for the Olympus PEN-F

**Design decisions · 2026-12-23 · E122 stock 3.1 build 3101 · First-generation M.Zuiko Digital 17 mm f/1.8**

**[snap-flow.html](prototype/snap-flow.html) shows the agreed design.**
The [pinned HISTORICAL prototype](prototype/index.html) supplies the
controller replay. See the [walkthrough](SNAP_FLOW.md) to try the current controls.

The controls and layout below are requirements for a proposed still-photo
feature. No Snap firmware exists. All camera behaviour and all seven
distances await physical verification. The linked studies distinguish
static observations from bounded GNU MN10300 runs with simulated inputs.

## 1. Focus mode

**Fn1 toggles Snap.** Save the current focus mode, use stock MF while
active and restore the previous mode on a normal stop. Keep the Snap flag
separate from MF. Leave the five AF choices and the Super Control Panel
(SCP) unchanged. The [overlay study](../../../research/penf_snap_focus/MENU-STUDY.md#focus-mode-readers)
found incompatible readers of a proposed sixth AF value.

**Half-press with Snap on** must close the strip and keep the selected
focus without AF. Follow the stock AEL/AFL setting for exposure, keeping
AEL when requested and suppressing AFL. The [stock shutter paths](../../../research/penf_snap_integration/coexistence_stock/README.md#evidence-and-recommended-policy)
and [lock assignments](../../../research/penf_snap_integration/afl_assignments/README.md#per-assignment-result)
show why MF alone cannot guarantee this. Keep both shutter stages available.
Withdraw Ready and the painted zone if focus through exposure is uncertain.

**Leave touch shutter and focus bracketing to the photographer.**
[Option B](../../../research/penf_snap_focus/TOUCH-MECHANISM.md#proposed-c1c5-wording-for-the-next-round)
refuses Snap with **Turn off touch shutter** for either nonzero mode of 427 (1 or 2) or
**Turn off focus bracketing** for 864 = 1, even with 605 Off.
Touch shutter takes priority when both are On. Snap never writes, saves
or restores either setting. Withdraw on a change, any touch shooting
message (57, 58 or 59), coverage loss or possible competing work.
Clear the zone and retire the request before accepting another result.
A zero count alone cannot rule out a pending bracket lens request.
The model requires verified drain, independent focus reconciliation
after a conflict and fresh manual clearance before explicit restart.
Start with unknown levels and refuse Fn1 until the first usable sample.
Ordered shooting notices while Off silently invalidate the sample and
clearance unless a refusal is already shown. When idle, an empty or
uncovered observation, a pre-mount reading or a reading during a mode
transition needs a fresh drained sample on the settled mount, then a
new manual clearance. Any earlier focus conflict still needs independent
reconciliation. If the safety input has no sequence ID, keep **Unavailable**
across a lens change and a clean sample. Clear the fault only after any
pending work has ended and a fresh MF check succeeds. Release with 427 = 2,
real observation and physical exclusion remain open. See the
[current input contract](../../../research/penf_snap_integration/CONTROLLER.md#touch-shutter-and-focus-bracketing).

## 2. Physical buttons and distance strip

Use the [two Button Function entries](../../../research/penf_snap_focus/menu_trace/FN-ENTRY.md#two-choices-in-button-function)
below. One press performs one action. A held key retains its
[original owner through release](../../../research/penf_snap_focus/menu_trace/FN-ENTRY.md#release-and-ownership).

| Control in mode A | Strip closed | Strip open |
| --- | --- | --- |
| Fn1 · Snap | Toggle on or off. Touch shutter and focus bracketing warnings clear when the last conflict ends. Dismiss other ordinary notices first. | Close and switch off or dismiss the visible notice |
| Fn2 · Snap distance | Open only while Snap is on. Keep Unavailable visible. | The mockup lets Fn2 close the strip without dismissing a notice. Repeat-press routing is unverified. |
| Front dial | Stock aperture | Unverified. The mockup keeps aperture control. |
| Rear dial | Stock exposure compensation | Change distance |
| Arrows | Stock AF target | Change distance |
| OK or MENU | Stock function | Close and keep the applied distance |
| Half-press | Stock shutter with the Snap rule above when active | Close and follow the same shutter rule |

Snap never takes the dials or arrows in ordinary live view. Reuse a single
control from the [stock ISO/WB direct overlay](../../../research/penf_snap_focus/MENU-STUDY.md#6-overlay-option).
Show the unit **once on the left**, with no OFF entry.

```text
m   0.3   0.5   1   2   3   5   INF
```

The [font audit](../../../research/penf_snap_integration/ROUND-50.md#distance-labels)
found no infinity symbol in any of the 34 candidate indexes. Both displays
use **INF**. Finite status labels include a decimal and unit, as in **2.0 m**.

Each accepted step applies immediately and clears the old confirmation.
OK adds no commit. MENU closes without undoing a turn. In the
[GNU strip trial](../../../research/penf_snap_focus/menu_trace/FN-ENTRY.md#one-strip-with-seven-values)
both dials traversed all seven synthetic values from index 3 (2 m).
A rejected write could leave the cursor ahead of the value. Read back
the accepted selection. The [1,038-byte estimate](../../../research/penf_snap_focus/menu_trace/FN-ENTRY.md#space-on-3101)
covers incremental data only. Placement, the Snap binding, dial mapping and
[half-press handoff](../../../research/penf_snap_focus/MENU-STUDY.md#who-owns-each-event)
remain unverified.

### Availability by lens

Keep all seven positions visible. Grey out any preset below the mounted
lens's minimum focus distance or without a valid calibration row for
that lens. Block any position with uncertain compatibility or travel.
**Skip grey entries** on each arrow press or rear dial step. Stop at
the first and last usable positions. The lab's historical Fn2 cycle
also skips grey entries and wraps to the first usable position. If
there is no next position, keep the cursor, stored distance, current
request and any confirmation unchanged.

An explicit choice in AF/MF, a restored preference or the 2 m default
must pass the same eligibility check before use. If the requested row
is grey, show **Unavailable**, cancel any pending confirmation, restore
normal focus and issue no move. A rejected confirmation in either
editor leaves the previous distance, Fn assignment and stored record
intact. In the setup preview, this rejection applies when the draft
changes the distance to a grey row. Leave a grey distance unchanged
to edit the Fn assignment and scale alone, even with no lens. This
preserves a deferred distance and cannot enable Snap on a grey row.
Check the row before evaluating shooting settings on OK. A grey row
with enable requested shows **Unavailable** even if touch shutter or
focus bracketing is on. A usable row can show the specific shooting warning.

Restart at 2 m even when the previous session used another
distance. Carry the saved value across partial and unsupported mounts.
Defer restoration until the mounted profile admits that exact value.
Only a change to a different usable distance replaces the saved value.
Confirming the displayed 2 m in either editor preserves the original
record, including after moving the cursor away and back. Never substitute
a nearby distance.

Snap v1 assumes the owner's card. CRC detects accidental corruption
only and offers no tamper protection. Ignore the whole file for a bad
magic, version, model, build, size, count, CRC or lens directory. Treat
it as absent. Use BIN with plain **SNAP** and clear both TEST marks,
or show **Lens not supported** on Fn1 for an SD-only lens. Invalid
mount metadata or a bad BIN inventory disables both sources even
with no card file.

Validate every row of the [profile for the mounted lens](../../../research/penf_snap_focus/calibration_loading/README.md#3-hybrid-staging-and-promotion)
before filtering by minimum distance. A valid SD record with at least one usable
row replaces the entire BIN profile for that identity. Leave its gaps
grey. Show **SNAP TEST** on LCD and EVF and **TEST** in AF/MF and the strip.
If a valid SD record is empty or entirely below the minimum, use the
built-in profile. Show **SNAP** and clear both TEST marks. If neither source
offers a usable row, Fn1 shows **Lens not supported**. Mounting a supported
lens clears that notice and leaves Snap off. A malformed row in a matching
record blocks BIN fallback for that lens alone, even below the minimum. Grey all seven distances, clear TEST and show **Lens not
supported** on Fn1. Ready requires a fresh position inside the selected
row's inclusive tolerance. The caller may only narrow this window.
Re-evaluate on every source change. All Snap messages are English,
independent of the stock language. All 34 [surveyed font indexes](../../../research/penf_snap_integration/code_space/README.md#owner-language-policy-of-2026-12-22)
cover the characters of the tag with a space. Physical rendering
still needs verification.

Whenever Snap withdraws, close its editors. New arrows and dial turns
return to stock. A held press keeps its owner through release.

The default BIN plan starts with the first-generation **M.Zuiko Digital
17 mm f/1.8**. Once it passes on camera, assess the **Panasonic Lumix G
14 mm f/2.5 II (H-H014A)** for the second slot. It still needs a
[physical compatibility check](../../../research/penf_snap_focus/physical/TEST-PLAN.md#optional-stock-observations).
The **M.Zuiko Digital 25 mm f/1.8** is planned for SD (**SNAP TEST**,
up to four profiles). It replaces the Lumix in the BIN if testing
reveals problems with the Lumix. Each lens requires independent camera
calibration. If actual adapter costs rule out two built-in profiles,
keep only the 17 mm.

The [offline model](../../../research/penf_snap_integration/CONTROLLER.md#availability-by-lens)
uses a verified identity as its lookup key. Its only nominal profile
represents the first-generation 17 mm and includes all seven test rows.
The [stock ID field](../../../research/penf_snap_focus/clutch_source/README.md#from-a-lens-response-to-a-level)
still needs a physical identity mapping and range checks. No preset
has optical acceptance.

Both displays, the Fn2 strip and the AF/MF row show seven positions.
Choose **Synthetic test lens** in the mockup to grey out 0.3 and 0.5 m
(below a synthetic 1 m minimum) and 3 m (missing row). The 14 mm
preview illustrates an unidentified lens with no usable positions.
No strip step changes its distance. The closed strip leaves exposure
compensation on the rear dial.
A change of lens closes the strip, cancels pending confirmation and
rebuilds the list. A held key keeps its owner through release. Starting
again requires fresh evidence for the new mount. The offline adapters
use MAIN_DIAL for the proposed rear dial in these tests. The physical
binding and half-press handoff still need verification.

## 3. Settings in the stock menus

| Location | Proposed entry |
| --- | --- |
| Custom Menu B → Button Function → Fn1 | **Snap** (on/off) |
| Custom Menu B → Button Function → Fn2 | **Snap distance** (live strip) |
| Custom Menu A → AF/MF | **Snap distance** (same seven presets) |

Use the [stock list editor](../../../research/penf_snap_focus/MENU-STUDY.md#3-custom-menu-a-and-seven-distances)
for the starting distance. Stock owns menu navigation. Accept only a
successful edit. Highlighting, cancelling or leaving the menu cannot start
Snap. A [Focus Ring trace](../../../research/penf_snap_focus/MENU-STUDY.md#focus-ring-from-the-list-back-to-the-list)
shows that even OK can close an editor after a failed write.

Keep the last accepted distance in **RAM only**. Every power-on starts
**off at 2 m**. The [storage study](../../../research/penf_snap_focus/PERSISTENCE-AND-PRESETS.md#persistence-choices-and-acceptance)
found no qualified persistent slot. The [first design](../../../research/penf_snap_focus/menu_trace/FN-ENTRY.md)
also proposes volatile opt-in assignments that preserve the underlying
stock choices. The mockup assumes both shortcuts are already assigned.
Only the offline restart simulation carries a preference record across
sessions to exercise delayed restoration. It uses no camera storage.

## 4. LCD and EVF

Keep the centre clear, as in the GR III layout reference. Put **SNAP** in
the status row, show **Focusing** in amber and **Ready** in green, and
show the requested distance at the top right. A pressed or selected
control may use a green background. Keep the key name in the button's
normal text colour.

**A vertical distance bar on the left with a painted theoretical depth-of-field
zone is required if the firmware allows it.** Use a roughly logarithmic
scale with a separate infinity mark. Keep the target mark visible while
pending. Paint the zone only with Ready, recompute it live on aperture
changes and clear it immediately when Ready ends. Hide the bar when off.

The mockup assumes 17 mm and a 0.015 mm circle of confusion. The
[optical estimates](../../../research/penf_snap_focus/PERSISTENCE-AND-PRESETS.md#optical-work-required)
cannot measure focus. A [third-party PEN-F display report and our static checks](../../../research/penf_snap_focus/EXTERNAL-EVIDENCE.md#new-pen-f-leads-and-static-results)
identify leads for drawing and aperture conversion (N01–N05). Live aperture
units, update timing, space, glyphs and [both physical displays](../../../research/penf_snap_focus/RENDERING.md#open-physical-checks)
remain unverified. Omit the zone if the inputs are uncertain.

## 5. Implementation order

1. Verify both assignments, key ownership and volatile state in the stock
   menus. Qualify the AF/MF row and readback without disturbing stock COLOR or HSL.
2. Check explicit Fn1 activation at 2 m, restoration, shutter and lock
   handling against the [offline controller](../../../research/penf_snap_integration/CONTROLLER.md#identity-time-and-decisions).
3. Check the Fn2 strip, immediate changes, rejected values, rapid turns
   and exit routes against the same readiness rules.
4. Verify the status row, distance, vertical scale and live aperture updates
   on each display path. Test clearing on every loss of confirmation.
5. Keep [physical acceptance](../../../research/penf_snap_focus/physical/TEST-PLAN.md#what-would-close-each-open-question)
   separate. Every distance, including infinity, needs its own optical checks.

**Superseded or discarded.** The custom Snap submenu, Fn2 cycling while
off and the one-button strip with OFF are [earlier alternatives](../../../research/penf_snap_focus/MENU-STUDY.md#binding-and-input-ownership).
Drop the sixth SCP mode and [code 1205](../../../research/penf_snap_focus/MENU-STUDY.md#can-1205-carry-snap),
which neither stock picker offers. Holding Fn1 to switch off is also
out of scope. [Physical long-press delivery](../../../research/penf_snap_focus/menu_trace/FN-ENTRY.md#release-and-ownership)
is unverified. Ricoh-style **Full Press Snap** is only a version-two
candidate if [shutter timing and ownership](../../../research/penf_snap_focus/EXTERNAL-EVIDENCE.md#physical-questions-still-open)
allow it. A full press in this design never enables Snap.

## 6. Edge cases

- After withdrawal or a refused Fn1 press, recheck both settings.
  If 427 moves from 1 to 2 the touch warning stays. With 427 off
  and 864 on, show **Turn off focus bracketing**. On a coherent
  reading, a mounted lens with no usable rows takes priority and
  shows **Lens not supported**. With the lens removed, Fn1 shows
  **Unavailable** and clearing either setting leaves it visible.
  On a supported lens with both settings
  off, clear the setting warning to **Off** and **Snap on/off**.
  Keep the selected distance even if it is grey. The next Fn1 press
  checks the distance and MF switch. Only an eligible distance and
  fresh clearance allow a new request. A held press cannot restart it.
- A setting change cannot dismiss a lens, uncalibrated distance,
  touch message (57–59) or input fault notice. Keep the existing
  recovery rules, including a separate check for **Missing input ID**.
- Unsupported lens, missing calibration, uncertain clutch or lens loss
  prevent Ready. Reject stale results after a change. Never show a zone
  for a timeout, error or out-of-tolerance result.
- Manual takeover, sleep and mode changes end the attempt. Respect the
  destination mode, including video. Require fresh clearance before restarting.
- Preserve the [controller's interruption and lock rules](../../../research/penf_snap_focus/SF-011.md#interaction-and-states).
  Fn1 dismisses an ordinary **Unavailable** notice. Release Fn1 and press
  again for a new attempt. A lens change clears an ordinary idle notice and
  leaves Snap off. During **Focusing**, **Ready**, **Focus error**, **Timed out**
  or **Out of tolerance**, it ends the selection and shows **Unavailable**
  with **Lens changed**. Replay hides manual notices until the user returns
  to the controls. [Fn2 in the lab](../../../research/penf_snap_integration/CONTROLLER.md#fn1-and-fn2-as-snap-shortcuts)
  cycles the distance while inactive and keeps the notice. An input fault
  needs [separate recovery](../../../research/penf_snap_integration/USER-GUIDE.md#back-to-normal).

## Check the standalone mockup offline

The [English page](prototype/snap-flow.html) adapts section 5 of the
owner's Spanish mockup of 2026-12-22. Its 900 ms delay illustrates a
successful check. Only the [controller](../../../research/penf_snap_focus/SNAP-FOCUS-STATUS.md#provisional-contract)
tests the order of the evidence. Run these checks from the repository root.

```sh
sed -n '/^<script>$/,/^<\/script>$/p' docs/focus/pen-f/prototype/snap-flow.html | sed '1d;$d' | node --check
python3 -B tools/ci_offline.py
python3 -B tools/ci_offline.py browser
```

The [optional browser step](../../tooling/OFFLINE_CHECKS.md#local-viewport-checks)
checks both pages with a local Chrome Headless Shell. Try these flows by hand
in [snap-flow.html](prototype/snap-flow.html).

1. Select **Synthetic test lens**. Press **1**, **2**, then **→** before the timer
   finishes. The strip should jump from 2 m to 5 m. Press **←** twice
   to reach 1 m. After Ready, another **←** should leave Ready visible.
2. Return to 5 m with two **→** steps. Choose **3 m** in AF/MF during
   Focusing. Expect Unavailable, a closed strip and no painted zone.
   The warning must survive **2**. The rear dial now changes exposure.
   Press **1** to dismiss, release it and press again to try 5 m. After
   Ready, click **1.8** and **8** to compare the painted ranges.
3. Switch to **14 mm** during Focusing or Ready. Check for seven grey
   values in the read-only preview, no distance change on a turn,
   normal AF and no delayed Ready.
   Dismiss with Fn1. A new Fn1 attempt should show **Lens not supported**.
   Switch back to **17 mm** and check that the notice clears to Off.
   The next Fn1 press starts a new check.
4. Check that the AF/MF row now shows seven usable positions. Switch
   to **Synthetic test lens**, choose 0.5 m in AF/MF and wait past the
   timer. Expect Unavailable, normal AF and no painted zone.

Expand the font notice at the bottom of the [page](prototype/snap-flow.html)
for the Inconsolata source, copyright and SIL Open Font License 1.1.

## Historical illustrations and prototype

The [pinned prototype](prototype/index.html) and the SVGs below preserve
earlier concepts, including the retired selector, submenu and scale.
The [integration replay](../../../research/penf_snap_integration/README.md#lcd-and-evf)
uses the pinned page for controller tests. The [standalone mockup](prototype/snap-flow.html)
illustrates the design independently. Both pages apply the 2026-12-23
decision. Enable touch shutter and focus bracketing, press **Fn1**,
then switch off touch shutter. The bracketing warning replaces it.
Switch off bracketing and check for **Off**. Press **Fn1** once to
see **Focusing**. Other ordinary notices still take a separate dismissal.

![Historical sixth focus choice](assets/focus-mode.svg)
![Earlier button layout](assets/snap-buttons.svg)
![Superseded custom Snap submenu](assets/snap-menu.svg)
![Earlier EVF concept](assets/snap-evf.svg)
![Original desktop concept with the historical scale and retired infinity symbol](assets/snap-ui-concept.svg)
