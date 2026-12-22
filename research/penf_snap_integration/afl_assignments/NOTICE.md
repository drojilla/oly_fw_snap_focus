# Proposed blocked-button notice and menu languages

Scope is Olympus PEN-F E122 stock 3.1 build 3101. [Reproduction and input
hashes](README.md#reproduction) apply throughout. S marks static data or
code, N a bounded run with modeled inputs. The offline preview implements
two notices in English, Spanish and Japanese. Every other stock menu
uses English. The camera keeps its own menu language. Physical display
and firmware integration remain open.

| Action suppressed | English (enu) | Spanish (esp) | Japanese (jpn) |
| --- | --- | --- | --- |
| Focus lock | AFL blocked | AFL bloqueado | AFL無効 |
| Entire assignment | Button blocked | Botón bloqueado | ボタン無効 |

## Try the virtual label

From the repository root, choose a new local HTML filename and run

```sh
mkdir -p research/penf_snap_integration/generated
python3 -B research/penf_snap_integration/preview.py research/penf_snap_integration/generated/locks.html
```

In the local page select **Exposure and focus locks · Text and icons**.
Step through a hold, both notices in each language, a German menu using
English, a simulated width failure and an escaped request. In **Explore
controls**, enable Snap, select **Menu language** and use **Try focus lock**
or **Try inseparable locks**. ESP and JPN select Spanish and Japanese.
All 32 other settings show English. The sandbox demonstrates appearance.
The replay uses decisions from the virtual button model.

The [lock model](../../penf_snap_focus/snap_focus_locks.py) selects the
text or icon once at the blocked press. Both virtual displays return
that asset. The [replay](../workflow.py) copies the displayed asset and
its remaining lifetime. The adapters, interactive preview and space study
share [one catalogue](../../penf_snap_focus/snap_focus_notices.py).
The [desktop timer](../notice.js) uses a separate monotonic millisecond
clock. Changing outputs keeps the deadline. Navigation away clears the
message.

## Behaviour and placement

Use two small, non-modal messages. **AFL blocked** means only the focus
action was suppressed. **Button blocked** means Snap consumed the entire
assignment because its effects could not be separated. Neither message
claims exposure lock succeeded. Keep the requested distance and current
status visible. A passed exposure lock, ordinary key, release, repeat or
orphan edge shows no notice. A request that escaped the filter follows the
[withdrawal rule](SPEC.md) even if an earlier notice is still visible.

* On the first consumed down edge, associate one message with this press,
  active selection and current display generation. Propose a one-second
  lifetime on a monotonic UI clock. A new distinct blocked press replaces it.
  Key repeat cannot extend it. Expire even without input. A late paint,
  missing clock or stale generation hides the message.
* Give Unavailable, transfer failure, timeout, lost focus and stock warnings
  priority. Cancel on disarm, selection change, loss of display ownership,
  sleep, menu/language change or takeover. Never change Ready, focus,
  deadline, exposure or lock state from a display event.
* Follow the [Live View study](../../penf_snap_focus/RENDERING.md#refresh-proposal).
  Sample the status and notice together near `0x60cb7e3b` on an eligible
  viewer pass. Use a separate line or icon in the proposed dedicated SNAP
  label. Mark both show and hide dirty. Redraw on initial panel setup and
  output changes using the remaining lifetime, including on the EVF. Clear
  previous output state. Check panels 10 and 13, INFO layouts, MF assist,
  clipping, contrast, the text layer and all relevant panel lifetimes.
* Leave child `0x19` and its magnification templates, the shared focus
  icon, HSL, refresh events and timers alone. No safe idle wakeup,
  placement rectangle, memory allocation, timer units or hardware paint
  has been established. A missed paint must never restore stale Ready.

### UI clock in the model

`Body.route` and `SnapFocusSession.key_event` treat an omitted `ui_ms`
as the last simulated UI tick, initially zero. Supply elapsed milliseconds
explicitly to advance time. An explicit `None`, a negative value or an
invalid type cancels the transient label. A lower valid sample cancels
the previous label and starts a new clock interval immediately. A blocked
press at that sample can show a fresh notice for 1,000 ms. A paint from a
retired generation cannot change the new deadline. The input sequence
and controller deadline use separate clocks.

The [differential replay](../lock_checks.py) compares both displays for
each stock ID, an unknown ID and a mismatched tag in Focusing and Ready.
Each of the 72 cases includes a focus press at `0xffffffff`, a simulated
whole-button block at zero, both releases and expiry. The wrap is a test
input. The PEN-F UI clock source, width, wrap and continuity across sleep
and wake remain open for physical testing.

## How the camera chooses a language

All addresses here are CPU addresses in main unless marked as decoded
OSD offsets or resource mappings. All table indices below are zero based.

1. **S**. The descriptor at `0x60f7c464` associates type 17 and setting
   1509 (`0x5e5`). Factory row `0x60f3b7e8` leads to `0x60c98c34` and
   the constructor at `0x60c98c54`. Its table `0x60f5f8a0` contains
   the index, count, value and confirm methods. The constructor stores
   the setting at +48, selects one of two arrays at +56, writes 34 at
   +50 and searches for the current value to initialise +52. Both arrays
   contain the same 34 values in different orders.
2. **N**. Starting at `0x60c98c7a` after a modeled query result, 0
   selects A (`0x60f5f790`) and 2 selects B (`0x60f5f818`). Results 3
   and 5 also select B statically. Their market or device meaning is
   unknown. Supply the selected index on a fresh stack at `0x60c98e0f`.
   For every index in both orders, event `0x900c` reaches the setting
   slot +0 at `0x607363b3` with d0 = 1509, a1 = the array value and
   d1 = 0. Stop before the setter. No settings are written.
3. **S**. The callback at `0x60d1c8b2` uses command 40. Subcommand 122
   reads 1509 and maps its value through `0x60fb34f4` to the notification
   code (LC). Subcommand 123 builds a 34-element support list from that
   column. Subcommand 124 searches in reverse before calling the setter.
   The 40 diagnostic entries at `0x6098ce6f` supply a cross-check on names.
   Six codes have no row in these menus or paired resource maps. They are
   Arabic (30), Farsi (32), Hebrew (33), Vietnamese (37), Brazilian
   Portuguese (38) and Hindi (39). They are excluded from this build's
   menu inventory. Portuguese (8) is present.
4. **S, N**. The call at `0x60c98e6c` requests a reload with d0 = 1.
   In independent runs from `0x60d1cbcc`, slot +8 at `0x607359ef` gets
   1509. Supply the confirmed value at the observed output pointer. The
   helpers `0x60d1cd7d` and `0x60d1cd2b` scan eight-byte rows at
   `0x60fb3914` (option 1) and `0x60fb37f4` until a match or key
   `0xffff0000`. Slot +52 at `0x60735e1c` receives the font bank with
   d1 = 0, then the string bank with d1 = 2. Supply the respective bases
   from the [text fixture](../../../tools/penf_color_text_probe.py). The
   first base goes to `0x61a8e32c`. The two words of the selected string
   bank header go to `0x6161886c` and `0x616188f8`. The probe checks all
   34 pairs through the successful return instruction at `0x60d1cd28`.
   Resource I/O, logging and the getter result are modeled. No callback
   scheduling, menu persistence or loading from storage is executed.
5. **N**. With English selected, null at either load returns failure.
   A failed second load can already have published the new font base.
   Invalid mode 34 yields a first request for bank 0, stopped with a
   modeled null result. This does not establish a safe fallback language.
   Require a coherent, successfully loaded pair for the active ID.

## Stock inventory

**S, N**. ID is setting 1509. A/B are menu positions. LC is the separate
notification code. Text and Font are 0101 directory indices. Face is the
ID shared by the style name and font headers. Slot identifies the primary
candidate glyph index. All rows also have slot 4 for at least basic Latin.
Glyphs counts unique candidate code points. Unmatched counts distinct
code points from the stock string pool absent from the inspected slots.
Notice gives the Snap text tag selected for each ID. Only IDs 0 and 4
select a language other than English.

| ID | Language | Tag | A/B | LC | Text | Font | Face | Slot | Script needed | Glyphs | Unmatched | Notice |
| ---: | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | --- |
| 0 | Japanese | jpn | 33/33 | 25 | 17 | 51 | 11 | 3 | Han + Kana | 682 | 30 | jpn |
| 1 | English | enu | 0/0 | 0 | 8 | 42 | 15 | 4 | Latin | 95 | 0 | enu |
| 2 | German | deu | 7/9 | 2 | 6 | 40 | 23 | 4 | Latin with accents | 104 | 0 | enu |
| 3 | French | fra | 9/6 | 1 | 12 | 46 | 19 | 4 | Latin with accents | 110 | 1 | enu |
| 4 | Spanish | esp | 15/3 | 3 | 9 | 43 | 27 | 4 | Latin with accents | 105 | 1 | esp |
| 5 | Simplified Chinese | chs | 2/27 | 26 | 2 | 36 | 31 | 1 | Han | 810 | 47 | enu |
| 6 | Traditional Chinese | cht | 3/30 | 27 | 3 | 37 | 35 | 2 | Han | 812 | 49 | enu |
| 7 | Korean | kor | 1/28 | 28 | 18 | 52 | 39 | 6 | Hangul | 614 | 26 | enu |
| 8 | Portuguese | ptg | 17/11 | 8 | 25 | 59 | 43 | 4 | Latin with accents | 112 | 2 | enu |
| 9 | Italian | ita | 16/10 | 4 | 16 | 50 | 47 | 4 | Latin with accents | 101 | 1 | enu |
| 10 | Russian | rus | 28/22 | 5 | 27 | 61 | 51 | 4 | Cyrillic | 156 | 0 | enu |
| 11 | Czech | csy | 10/4 | 10 | 4 | 38 | 55 | 4 | Latin with accents | 115 | 2 | enu |
| 12 | Dutch | nld | 11/5 | 9 | 22 | 56 | 59 | 4 | Latin with accents | 100 | 1 | enu |
| 13 | Swedish | sve | 22/16 | 7 | 31 | 65 | 63 | 4 | Latin with accents | 101 | 0 | enu |
| 14 | Danish | dan | 21/15 | 6 | 5 | 39 | 67 | 4 | Latin with accents | 102 | 0 | enu |
| 15 | Norwegian | nor | 25/19 | 11 | 23 | 57 | 71 | 4 | Latin with accents | 102 | 0 | enu |
| 16 | Finnish | fin | 27/21 | 12 | 11 | 45 | 75 | 4 | Latin with accents | 98 | 0 | enu |
| 17 | Croatian | hrv | 20/14 | 13 | 13 | 47 | 79 | 4 | Latin with accents | 103 | 2 | enu |
| 18 | Slovenian | slv | 14/8 | 14 | 29 | 63 | 83 | 4 | Latin with accents | 103 | 1 | enu |
| 19 | Hungarian | hun | 12/1 | 15 | 14 | 48 | 87 | 4 | Latin with accents | 113 | 0 | enu |
| 20 | Polish | plk | 8/2 | 16 | 24 | 58 | 91 | 4 | Latin with accents | 109 | 0 | enu |
| 21 | Greek | ell | 19/13 | 17 | 7 | 41 | 95 | 4 | Greek | 159 | 0 | enu |
| 22 | Slovak | sky | 13/7 | 18 | 28 | 62 | 99 | 4 | Latin with accents | 120 | 1 | enu |
| 23 | Turkish | trk | 31/25 | 19 | 33 | 67 | 103 | 4 | Latin with accents | 106 | 0 | enu |
| 24 | Latvian | lvi | 23/17 | 20 | 20 | 54 | 107 | 4 | Latin with accents | 116 | 0 | enu |
| 25 | Estonian | eti | 26/20 | 21 | 10 | 44 | 111 | 4 | Latin with accents | 105 | 0 | enu |
| 26 | Lithuanian | lth | 24/18 | 22 | 19 | 53 | 115 | 4 | Latin with accents | 110 | 0 | enu |
| 27 | Ukrainian | ukr | 29/23 | 23 | 34 | 68 | 119 | 4 | Cyrillic | 158 | 2 | enu |
| 28 | Serbian | srb | 18/12 | 24 | 30 | 64 | 123 | 4 | Latin with accents | 105 | 1 | enu |
| 29 | Thai | tha | 6/32 | 29 | 32 | 66 | 127 | 5 | Thai | 173 | 0 | enu |
| 30 | Bulgarian | bgr | 32/26 | 31 | 1 | 35 | 135 | 4 | Cyrillic | 151 | 0 | enu |
| 31 | Indonesian | ind | 4/31 | 34 | 15 | 49 | 143 | 4 | Latin | 95 | 0 | enu |
| 32 | Malay | msl | 5/29 | 35 | 21 | 55 | 139 | 4 | Latin | 95 | 0 | enu |
| 33 | Romanian | rom | 30/24 | 36 | 26 | 60 | 131 | 4 | Latin with accents | 104 | 1 | enu |

### What the resources establish

**S**. [languages.py](languages.py) checks the decoded OSD SHA-256, reads
16-byte directory records as in the [resource audit](../../../tools/penf_code_space_reference_audit.py)
and subtracts `0x41800020` from logical pointers to obtain decoded offsets.
Bank 0 is common. For every language, the two pointers at +0 and +4
in its text bank (mapping `0xa2ce3c00`) bound 2,892 ordered, aligned
string pointers. The data start at +8. The probe checks terminators,
reads the 16-bit style name 74 bytes after the second pointer and joins
it **by name** to the 78-byte records pointed to by bank 0 +12 (mapping
`0xa1fa6c00`). Indexing those records by setting ID would misidentify
German, French, Bulgarian, Indonesian and Romanian.

At the font mapping `0xa2c63c00`, both header pointers lead to the
matching face ID. Follow the second record's +8 pointer to seven candidate
slots. Each populated slot leads to 256 high-byte pointers and each
populated page to 256 eight-byte records indexed by the low byte.
Count a code point once if the width, height and in-bank pointer are
nonzero. These are structural checks. They do not prove glyph shape,
spacing, combining behaviour, substitution or the active draw style.
Script classifications use alphabetic characters in the string pools.
For example Serbian uses Latin letters in these strings. Chinese forms
are distinguished by LC and style name. The unmatched count excludes
NUL, CR and LF. Other resources, unused messages or additional formatting
may account for gaps. These counts cannot establish how many labels render correctly.

The probe verifies both selected notices and both English notices
against each active font. Bank 51 (face 11, slots 3 and 4) indexes all
eight distinct characters in the Japanese pair, including Latin AFL.
The [space study](../code_space/evidence.json) checks all nine Japanese
strings, including the three errors and possible later SD indicator.
All 36 distinct characters have descriptors, including 33 outside ASCII.
Its saved subset lists only the code points needed by our strings. The
[input-free test](../code_space/test_evidence.py) rejects unverified
characters and simulates a missing 効 (U+52B9). No inspected index
contains U+221E. See [stock OSD constraints](../../../docs/tooling/pen-f/RESOURCES.md).

## Proposed catalogue and fallback

Use setting 1509 and its resource tag. Only 0 with jpn selects Japanese
and 4 with esp selects Spanish. Every other combination, including an
unknown ID or a mismatched tag, selects English for a new blocked press.
Reloading cancels any old notice. The stock [resource check](languages.py)
still requires a valid pair. Selecting English for the virtual label gives
no assurance that a failed or partial load left a usable font on camera.
Verify the active font and load generation before physical drawing.

The [budget](../code_space/README.md#owner-language-policy-of-2026-12-22)
counts terminated UTF-16LE. The two strings take 54 bytes in English,
60 in Spanish and 24 in Japanese. The six offsets add 12 bytes, giving
150 bytes already included in the 328-byte title and message pool.
Reuse stock fonts with zero additional font bytes. No stock string ID,
placement address or writable camera storage is assigned here.

If the text cannot fit, the preview can show a crossed-out focus bracket
or a crossed-out button for the corresponding action. These original CSS
shapes are a separate layout control. If no asset is qualified, omit the
transient notice and keep the actual status.

**Open physical checks.** Review wording, shape, spacing, clipping, icon
comprehension and one-second legibility on LCD and EVF after language
and panel changes. If stock Japanese glyph reuse fails on the camera,
drop only Japanese and use English for ID 0. Keep Spanish for ID 4.
Recheck layout and the budget before proceeding. Do not add font data.
