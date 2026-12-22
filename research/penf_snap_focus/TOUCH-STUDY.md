# Touch shutter and Snap Focus on PEN-F 3101

**I — First release. Require touch shooting to be off while Snap owns
focus.** A tap in MF can request a shot without going through either
shutter key. Stock has a release check that explicitly accepts MF without
an AF success result. Neither that check nor Snap's existing key handling
guarantees that the lens stays put. A Ready-only touch shutter remains
plausible if focus continuity through exposure can be demonstrated.

The [mechanism study](TOUCH-MECHANISM.md) compares both alternatives
using stock code and synthetic RAM. It recommends refusing activation when
touch release is enabled. Even Off needs an independent check for other
release paths. The original static observations below remain separate.

Olympus PEN-F E122 stock 3.1 build 3101 only. **V** means verified in
static code, tables or the named model source. **I** means inference or
proposal. **U** means unresolved. Addresses are hexadecimal main CPU
addresses unless marked as RAM. Setting IDs and GUI status numbers are
decimal. Each path below is conditional on its guards, dispatch table and
receiver. No execution of camera code, modeled native run, device access
or physical test was performed for this study.

## What the three modes select

**V.** The 0106 parameter resource names 427 `MODE_TOUCH_ENABLE`.
The 0100 key table at `0x603fa158 + 4 × ID` gives `0x6de1`. Conversion
descriptor `0x603e27a4` points to three one-byte choices at `0x603df486`
in order **0, 2, 1**. A list index alone is ambiguous. The GUI reads
the setting via `0x60d43678` and setting slot +8.

| 427 value | 0106 suffix | Verified branch after the area and state checks |
| ---: | --- | --- |
| 0 | OFF | Neither shooting choice at `0x60d219e2`. |
| 1 | ON_SHOT | `0x60d219ef` requires a clear local inhibit, then writes status 57 at `0x60d21a18`. No touch action query on this arm. |
| 2 | ON_UNSHOT | `0x60d21a20` queries the shooting service. The result can request a frame, a frame with AF or target AF. |

**V.** The panel itself has another gate. Setting **426** maps to
`0x6b51` and a two-choice descriptor at `0x603e1d7c`. Although absent
as its own 0106 parameter row, 426 is named `MODE_TOUCH_PANEL_ONOFF`
among the choices of 51 and 53. `0x60ba1800` requires the user getter
for 426 to return 1, plus other conditions, before approving panel start.
`0x60ba5e29` calls the toggle at `0x60ba5e4b` and reevaluates panel
action. The GUI also tests 426 at `0x60d2f9e1`. The EVF touch pad has
its own 867 setting and display branches at `0x60ba1385` and
`0x60ba1b73`. **U.** Neither setting 427 to zero nor hiding the shutter
icon establishes that all panel work has stopped or the queues are empty.

## From contact to an application event

**V.** The callback at `0x6075b9d7` distinguishes gesture kinds at
`0x6075bb04`. For example, 16, 1 and 32 select touch, release and tap.
The callback path at `0x6075bf01` checks the destination and status,
then supplies command 83 (`CBC_TOUCH_EVENT`), status and a 16-byte
payload to `0x606b92a6` at `0x6075bf91`. The application supplies
`0x60ba18bf` as a callback at `0x60ba12cb`. For command 83 this
callback expands x, y and count from signed halfwords into words at
+12, +16 and +20 and calls `0x60bb8e2d` at `0x60ba19df`.

| Gesture | CBS status | Application callback | GUI gesture at `0x60bb8b91` |
| --- | ---: | --- | ---: |
| Touch | 225 | `0x03000065` | 1 |
| Long press | 226 | `0x03000066` | 2 |
| Release | 227 | `0x03000067` | 3 |
| Tap | 228 | `0x03000068` | 4 |
| Slide | 229 | `0x03000069` | 6 |
| Double tap | 230 | `0x0300006a` | 5 |
| Flick | 300 | `0x0300006b` | 7 |

**V.** There is a parallel publication opportunity. For touch, the
mask from `0x6075c044` is tested at `0x6075bb59`. Bit 0 permits
`0x606b84c1` to build type `0x2e32` with kind and three halfwords,
then `0x6075d564` can forward it. Release and tap test bits 2 and 3.
Type checks at `0x60875076` and `0x608878ce` exist. **U.** Delivery
and effects in stills remain open. A filter at the GUI alone cannot
certify exclusivity.

**V.** `0x60bb8b91` builds request 107 with the gesture and coordinates,
calls `0x60bb89c1` and checks the returned record for
`GUI_TOUCH_EV_RESPONCE` (stock spelling, `0x0400001a`). The loop
at `0x60bb8cd1` searches 54 status/event pairs in RAM at `0x6160b16c`
and replaces the event word on a match. Its initializer is `0x601f942c`.
Status names include the `STS_TOUCH_EV_` prefix. The following are
selected application rows, each with a handler pointer at +12.

| GUI status | Application event | Row → handler |
| ---: | --- | --- |
| 57 | `0x0200000e TOUCH_START_SHOOTING` | `0x60db39f4 → 0x60baf84d` |
| 58 | `0x0200000f TOUCH_START_SHOOTING_ICON` | `0x60db3a04 → 0x60baf8c3` |
| 59 | `0x02000010 TOUCH_RELEASE` | `0x60db3a14 → 0x60baf908` |
| 60 | `0x02000011 TOUCH_START_ZOOM_FRAME` | `0x60db3a24 → 0x60bab238` |
| 71 | `0x02000012 TOUCH_START_ZOOM_FRAME_AF` | `0x60db3a34 → 0x60bab238` |
| 67 | `0x0200001a TOUCH_START_TARGET_AF` | `0x60db3a54 → 0x60baf925` |
| 68 | `0x0200001b TOUCH_END_TARGET_AF` | `0x60db45a4 → 0x60bafae2` |
| 69 | `0x0200001c TOUCH_CHG_TOUCH_OPERATION` | `0x60db45b4 → 0x60bafae2` |

**U.** The active panel, hit region, state and queue order determine
which handler runs. A physical tap could start work on first contact.
Do not equate the callback called TAP with a complete shutter press or
assume every contact produces exactly one release.

## Target placement and AF in MF

**V.** Use raw setting 25 = **1** for MF. The converted MF value is
**2**, also the raw value for C-AF. See the [focus representations](../penf_snap_integration/coexistence_stock/README.md#focus-representations-and-aelafl).
The shooting object initialized at `0x60736a4a` uses table
`0x609a48b8`. Slot +`0x16c` goes through `0x60738f4c` to
`getTouchAction` at `0x606d920c`. It reads raw 25 and tracking 1251.
The success path with MF branches at `0x606d92e1` to store **1**
at `0x606d9312`. The diagnostic switch at `0x607082c9` names
0 target AF, 1 frame only, 2 frame AF and 3 AF frame.

* **Frame only.** `0x60d218b0` passes statuses 60 and 71 to
  `0x60d218f0`. Under 427 = 2 a successful query returning 1 selects
  the first at `0x60d21ac8`. Action 2 selects the second. The sibling
  `0x60d218d0` supplies 47 and 70 (move position and move position
  with AF). Another handler, `0x60d2b63f`, maps both 1 and 2 to 60
  and 0 to 67. The selected status matters more than the action name.
* **Frame movement.** `0x60bab238` tests specifically for
  `0x02000012` at `0x60bab273`. The plain frame arm calls
  `0x60babc76` and skips the local target AF call. On success
  `0x60ba92fc` passes the coordinate pair and control 9 through
  +`0x90` to `0x607381b0 → 0x606d9f31` (`moveZoomFrame`).
  **I.** A normal MF target touch should place the magnification
  frame without requesting AF on this arm.
* **AF request.** The AF variant can additionally call +`0xd4`
  at `0x60bab2da`. Status 67 can reach the same slot at
  `0x60baf995`. Both have guards including `0x60b9c1d5`.
  `0x6073824c → 0x606dcb19` (`touchTargetAf`) checks shooting
  state, key activity and zoom. An accepted start can build **`0x403e`**
  at `0x606bfd6a` with state at +32 and a point pointer at +36,
  then call `0x606f11e8`. This differs from key AFL (`0x4029`).
* **Downstream limits.** A `0x403e` match at `0x607f7663` with
  `0x606b75ff` nonzero can pass those fields via `0x607f7751 →
  0x607eb0ab → 0x6083dc67 → 0x6083de8b`. State 0 calls
  `startTouchAF` at `0x60763cd0`, including coordinate conversion.
  The state-0 call to `0x6079da95` returns immediately. Separately,
  reason 5 at `0x6093a0d2` selects the touch-target AF lock branch
  at `0x6093a12a`, calling `api_rec_AEAF_Lock` at `0x60307e33`
  with control 1, option 4 and factor 3. The submission at
  `0x60308043` uses selector 25 and length 16. **U.** No continuous
  trace establishes that an MF touch invokes reason 5 or produces a
  motor command. The independent lock branch is a conflict to watch.

**V — MF assist.** Settings 284 (magnification assist) and 567 (assist
peaking) participate in `0x60b9ab5f` with raw focus and zoom state.
`0x60b9c63d` and `0x60b9c659` also inspect `0x619a8c50`.
At `0x606dcbf2` raw 1207 = 1 takes the ThroughZoom ON rejection
of `touchTargetAf` and returns `0xf0000058`. This guard belongs
to that service. The zoom-related GUI handler at `0x60d2c947`
can still emit **57** for 427 = 1 after its area check.
**U.** Whether MF magnification sets that exact guard, which handler
owns the screen, peaking persistence, movement during zoom and any
queued AF or shutter action all require confirmation. Neither assist
preference certifies focus ownership.

## Touch shutter, take preparation and the AF release check

**V.** The still start handler `0x60baf84d` checks eligibility and
calls the [end-release helper](../penf_snap_integration/coexistence_stock/README.md#mode-dial-bank-recall-and-myset)
at `0x60baf86c`. In `0x60ba8c0c` raw focus 0 or 2 can go through
the touch zoom-frame setup at `0x60ba9209`. **MF skips that setup**
and returns 1. This allows the start path to continue. With recview
clear, `0x60baf89e` calls `0x60ba8c87`. The icon handler instead
passes 1 at `0x60baf8e8`. The end handler calls `0x60ba8cd1`.

1. **V — Gesture service.** The start, icon and end paths use shooting
   slot +`0x24c`, `0x607382e8 → 0x606da040` (`notifyGesture`),
   with (gesture, delay) of (0, 0), (0, 1000) and (1, 0) respectively.
   The guard at `0x606dd447` includes shooting type, movie, interval
   and exposure restrictions. On accepted branches, `0x606bfe64`
   builds **`0x4044`** with gesture at +32 and delay at +36 for
   `0x606f11e8`. No Snap readiness is supplied.
2. **V — Sequence.** The type test at `0x607e74fe` can reach
   `0x607ebfc0`. With table `0x609f7350`, slot +`0x45c` selects
   `0x608232c4`, then +`0x200` selects `0x60818a7d`. Gesture 0
   tests `0x6083425b`. On success with zero delay the branch at
   `0x60818b4b` sets the touch flag via `0x608311da`, records 1 via
   `0x608311f7` and dispatches by substate via `0x608422ca →
   0x608422fb`. Gesture 1 has separate paths including Trig1KeyOff
   in state 19 and a GestureRelease event (`0x6080db48`, type
   `0x45de`). The table's +`0xc8` method `0x608144de` operates on
   `0x61604838`. The set and query values `0x40008000` and
   `0x10008000` share bit `0x8000`. The query is `0x6082d75f`.
3. **V — Separate still sequence.** The take-ready call at
   `0x608154a0` supplies mask 1. In `0x6082fba0` a positive touch
   query selects 4. With the lock at `0x6079fd9f` granted, the mask-1
   arm calls `0x6079d78c` at `0x6082fc86`. It converts 4 to button 5
   for `0x603045cf → 0x6030e332` (`Take_Start_Shoot_Ready`).
   For control 4095 the path preserves 5 via `0x6030e2bf` and reaches
   selector 6 at `0x6030e6dc`. Later, MF class 5 can suppress the
   [StartFocus notification](../penf_snap_integration/coexistence_stock/README.md#still-and-movie-focus-notification)
   at `0x60815533`. Suppression occurs **after** the take request.
4. **V — Conditional release.** `0x60840ff8` calls `0x60829e06`
   with mask 375. A zero result waits. Success calls `0x6082fe9c`
   with (1, 0) at `0x60841037`. Its normal TRIG2 path reaches
   `0x6079d877` and `0x603045cf` with control `0x3327`.
   The test at `0x60829e0d` can wait for AF. Mask `0x02` separately
   uses `0x6082cd09`, where raw MF with flash bracketing 140 clear
   can bypass the S-AF/C-AF priority reads 79/80. That second test
   concerns the STB branch. Buffer, AEL and AFL processing can also
   delay release. Other paths use different masks, including 373
   before TRIG2 and 2 afterwards at `0x6082a0f7/0x6082a21f`.

### Why MF can pass without an AF result

**V.** The Wait AF test follows `0x6082bef8 → 0x6079d26a →
0x6030952c` (`Get_TakeReady_AF_Release_Status`) `→ 0x6025b77f →
0x60498438`. The two status conversions give a pass when the last
function returns 1. The refresh at `0x604976a5`, when byte +13 is
zero, reads key `0xc021` (raw 25) into byte +6 of the object pointed
to by `0xa1c5cbc4`. It also reads +MF and selects release priority.

At `0x60498454`, **cached +6 = 1 and the low byte of key `0xf0c1`
(762, pixel shift) = 0** take the MF branch directly to the common
return with 1. This skips the later +59 result checks, where an NG
case can return 0. **I.** In ordinary MF with that cache current, this
gate permits release without AF success. **U.** The live state, refresh
order, remaining checks, actual exposure, AF drive, lens traffic and
position through exposure are unverified. A skipped frame setup and
a permissive release check cannot rule out a lens command. None of
these separate blocks proves an uninterrupted tap-to-exposure path.

## Snap ownership and release policy

**V — Model source.** [Physical shutter inputs](../penf_snap_integration/controls.py)
`0x02000100/0x02000101` translate to logical `0x2c/0x30` with matching ups
`0x2d/0x31`. The [application presses](../penf_snap_integration/coexistence_stock/README.md#from-logical-keys-to-shooting-requests)
are `0x01000002/0x01000004`. Ordinary `ctrlRelease` can produce `0x4039`.
[Body.route](../penf_snap_integration/body.py) and
[SnapFocusSession.key_event](snap_focus_session.py) have no gesture
translation. [LockInputs](snap_focus_locks.py) checks shutter
`focus_neutral` only for recognized shutter controls. Unknown events
can pass through without advancing the clock or revoking Ready.
The [C1–C5, B1–B4 and R1–R4 rules](../penf_snap_integration/CONTROLLER.md#shared-input-clock)
cover recognized inputs and assignments. A touch count supplies neither
a verified input sequence nor a press generation. Touch release cannot
clear a key's warning. An independent `AFL_ON` observation would
withdraw Snap, but no producer for these touch paths is established.

**I — First release.** Require verified effective touch-off and no
pending gesture, AF, release or EVF-pad work before acquisition. Keep
touch shooting off through positioning, verification, Ready, exposure
and teardown. Prefer requiring stock Off or a qualified volatile inhibit
that preserves the owner's preferences. Refuse Snap if suppression or
queue drain cannot be verified. Recheck after a panel change, mode
recall, wake or reassignment. Preserve the physical shutter and stock
cleanup. Never restore stale settings over a new context.

**I — Conditions for later support.** Admit only a proven focus-neutral
shutter path, with the same Ready attempt, mount, MF clearance, settled
position and exclusive focus at first contact, dispatch and exposure.
Track an ordered gesture through release or cancellation across all
queues. Never replay a tap made while busy. Reject an unqualified touch
shot while Snap owns focus. If a gesture escapes, let stock finish its
own work and withdraw Snap before any possible AF, touch-driven lens
command, uncertain release or loss of ordering. Retire the attempt and
late callbacks, raise the body-wide focus warning, and mark uncertain
exposure under R3. A late observation invalidates the shot as Snap
evidence. Require positive reconciliation (`FOCUS_CLEAR`), fresh
manual clearance, explicit restart and new position evidence. A missed
touch or an already queued release could otherwise move the lens or
take a picture while Snap is not Ready.

## Physical evidence still needed

**U — Proposed tests only.** Follow the [physical plan](physical/TEST-PLAN.md)
and its separate approval gates. Use the first-generation 17 mm f/1.8
and record the exact build, settings, clutch position, panel and lens
session. Retain attempts without a photograph.

1. On stock, compare the physical shutter with all three touch modes
   in MF. Focus manually on a measured chart, tap high-contrast targets
   nearer and farther away, then a blank target. Compare frame location,
   sharpness plane, exposure count and timing. Use S-AF as a positive
   AF control. Repeat with release priority changed, magnify and peaking
   separately and together, including active zoom, exit and EVF switching.
2. With separately approved instrumentation, correlate contact, GUI
   status, both publication paths, active state, release checks, AF/AFL,
   lens requests including non-A3 traffic, fresh position samples and
   exposure time. Include icon delay, hold, slide, cancellation, rapid
   taps, a held half-press and conflicting AFL. An unchanged final
   position alone misses a move away and back.
3. In a separately approved Snap trial, repeat from both approach
   directions at every qualified preset. Try touches before Ready,
   during motion, at the confirmation boundary, during exposure and
   after timeout, wake, recall or lens loss. Require no escaped touch
   shot under suppression, no stale Ready or deferred replay, and normal
   stock behaviour after exit. For any future allowed shot require
   uninterrupted focus evidence and optical acceptance. Stop on
   unexpected movement, exposure or missing evidence.

## Reproduce the static checks

Use the [local decoded inputs](../../REPRODUCING.md) and stop on any
hash mismatch. The container SHA-256 from the [manifest](firmware-decode-manifest.json)
is `77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c`.
Only decoded 0100 and 0106 were needed. The GNU MN10300 opcode and
operand tables were read as data from the [pinned tool](penf-build-verified.json)
with SHA-256 `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267`.
The standalone objdump was absent. No simulator was run.

From the repository root, this reads the [schema](../../tools/penf_settings_backup_probe.py)
and the [initializer mapping](../../tools/penf_input_recovery_probe.py).
Compare the pairs to the rows above. Keep any local listings private.

```sh
python3 -B - <<'PY'
import hashlib, struct, sys
from pathlib import Path
sys.path.insert(0, "tools")
from penf_disasm import BASE, DEFAULT_IMAGE
from penf_settings_backup_probe import schema
from penf_input_recovery_probe import INITIALIZER_RAM, INITIALIZER_SOURCE

main = DEFAULT_IMAGE.read_bytes()
res = Path("analysis/penf_3.1/02_0106_42e00020.decoded.bin").read_bytes()
assert hashlib.sha256(main).hexdigest() == "a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4"
assert hashlib.sha256(res).hexdigest() == "be3c04d34297eeeb1ad84d8e186d8549e131080a65889e9ebbade77b6fcc078d"
data = schema(res[20710368:20710368 + 272896])
assert data["resource_sha256"] == "f22535f1869062bbbd2342e89c04cdc061af5d492102210f29f6b0e873d425db"
def word(address):
    return struct.unpack_from("<I", main, address - BASE)[0]
for row in data["parameters"]:
    key = row["id"]
    if key in (25, 51, 53, 284, 426, 427, 567, 762, 867):
        print(key, row["name"], hex(word(0x603fa158 + 4 * key)))
        for choice in row["values"]:
            if "TOUCH" in choice["label"]:
                print(choice["value"], choice["label"])
for desc in (0x603e1d7c, 0x603e27a4):
    key, choices = word(desc) & 0xffff, word(desc + 4) - BASE
    size, stride = struct.unpack_from("<HH", main, desc - BASE + 12)
    print(key, hex(word(0x603fa158 + 4 * key)), list(main[choices:choices + size:stride]))
table = INITIALIZER_SOURCE + 0x6160b16c - INITIALIZER_RAM
assert table == 0x601f942c
for i in range(54):
    p = table + 8 * i
    if word(p) in (47, 57, 58, 59, 60, 67, 68, 69, 70, 71):
        print(hex(p), word(p), hex(word(p + 4)))
for p in (0x60db39f4, 0x60db3a04, 0x60db3a14, 0x60db3a24, 0x60db3a34,
          0x60db3a54, 0x60db45a4, 0x60db45b4):
    print(hex(p), hex(word(p)), hex(word(p + 12)))
for base, slots in ((0x609a48b8, (0x90, 0xd4, 0x16c, 0x24c)),
                    (0x609f7350, (0xc8, 0x200, 0x45c, 0x1110))):
    for slot in slots:
        print(hex(base), hex(slot), hex(word(base + slot)))
PY
```

For independent review use [penf_disasm.py](../../tools/penf_disasm.py).
Raw pointer and relative call matches are candidates. Inspect the
surrounding instruction boundaries and follow branch targets. With a
separately available GNU MN10300 objdump these examples each cover one
function or a fragment. Stops are exclusive.

```sh
python3 -B tools/penf_disasm.py --refs 0x60ba18bf
python3 -B tools/penf_disasm.py --refs 0x606bfe64
python3 -B tools/penf_disasm.py --refs 0x604976a5
objdump=/path/to/mn10300-elf-objdump
python3 -B tools/penf_disasm.py --objdump "$objdump" --start 0x60d218f0 --stop 0x60d21b04
python3 -B tools/penf_disasm.py --objdump "$objdump" --start 0x606d920c --stop 0x606d936d
python3 -B tools/penf_disasm.py --objdump "$objdump" --start 0x60bab238 --stop 0x60bab311
python3 -B tools/penf_disasm.py --objdump "$objdump" --start 0x606dcb19 --stop 0x606dcd4b
python3 -B tools/penf_disasm.py --objdump "$objdump" --start 0x60baf84d --stop 0x60baf8c3
python3 -B tools/penf_disasm.py --objdump "$objdump" --start 0x606da040 --stop 0x606da12e
python3 -B tools/penf_disasm.py --objdump "$objdump" --start 0x60818a7d --stop 0x60818b81
python3 -B tools/penf_disasm.py --objdump "$objdump" --start 0x6082fba0 --stop 0x6082fcb3
python3 -B tools/penf_disasm.py --objdump "$objdump" --start 0x60829e06 --stop 0x60829f70
python3 -B tools/penf_disasm.py --objdump "$objdump" --start 0x604976a5 --stop 0x6049777f
python3 -B tools/penf_disasm.py --objdump "$objdump" --start 0x60498438 --stop 0x604985a4
```
