# Proposed blocked-button notice and menu languages

Scope is Olympus PEN-F E122 stock 3.1 build 3101. [Reproduction and input
hashes](README.md#reproduction) apply throughout. S marks static data or
code, N a bounded run with modeled inputs. The offline preview implements
the two messages below. Physical display, translations and firmware
integration remain open.

## Try the virtual label

From the repository root, choose a new local HTML filename and run

```sh
mkdir -p research/penf_snap_integration/generated
python3 -B research/penf_snap_integration/preview.py research/penf_snap_integration/generated/locks.html
```

In the local page select **Exposure and focus locks · Text and icons**.
Step through the hold, the two English notices, their icon equivalents
and an escaped request. In **Explore controls**, enable Snap and use
**Try focus lock** or **Try inseparable locks** with any menu language.
The sandbox only demonstrates appearance. The replay uses the virtual
button model and the same dedicated SNAP label in both views.

The [catalogue](../../penf_snap_focus/snap_focus_locks.py) uses the setting
ID and checks the stock tag. English has both strings. Each of the other
33 entries explicitly selects both icons pending translation. The
[desktop timer](../notice.js) uses a separate monotonic millisecond clock.
Each new replay step samples its recorded remaining lifetime. Changing
outputs keeps that deadline. Navigation away clears the message.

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
The final two columns count unique candidate glyphs and distinct string
code points without a match in the inspected slots. See the limits below.

| ID | Language | Tag | A/B | LC | Text | Font | Face | Slot | Script needed | Glyphs | Unmatched |
| ---: | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: |
| 0 | Japanese | jpn | 33/33 | 25 | 17 | 51 | 11 | 3 | Han + Kana | 682 | 30 |
| 1 | English | enu | 0/0 | 0 | 8 | 42 | 15 | 4 | Latin | 95 | 0 |
| 2 | German | deu | 7/9 | 2 | 6 | 40 | 23 | 4 | Latin with accents | 104 | 0 |
| 3 | French | fra | 9/6 | 1 | 12 | 46 | 19 | 4 | Latin with accents | 110 | 1 |
| 4 | Spanish | esp | 15/3 | 3 | 9 | 43 | 27 | 4 | Latin with accents | 105 | 1 |
| 5 | Simplified Chinese | chs | 2/27 | 26 | 2 | 36 | 31 | 1 | Han | 810 | 47 |
| 6 | Traditional Chinese | cht | 3/30 | 27 | 3 | 37 | 35 | 2 | Han | 812 | 49 |
| 7 | Korean | kor | 1/28 | 28 | 18 | 52 | 39 | 6 | Hangul | 614 | 26 |
| 8 | Portuguese | ptg | 17/11 | 8 | 25 | 59 | 43 | 4 | Latin with accents | 112 | 2 |
| 9 | Italian | ita | 16/10 | 4 | 16 | 50 | 47 | 4 | Latin with accents | 101 | 1 |
| 10 | Russian | rus | 28/22 | 5 | 27 | 61 | 51 | 4 | Cyrillic | 156 | 0 |
| 11 | Czech | csy | 10/4 | 10 | 4 | 38 | 55 | 4 | Latin with accents | 115 | 2 |
| 12 | Dutch | nld | 11/5 | 9 | 22 | 56 | 59 | 4 | Latin with accents | 100 | 1 |
| 13 | Swedish | sve | 22/16 | 7 | 31 | 65 | 63 | 4 | Latin with accents | 101 | 0 |
| 14 | Danish | dan | 21/15 | 6 | 5 | 39 | 67 | 4 | Latin with accents | 102 | 0 |
| 15 | Norwegian | nor | 25/19 | 11 | 23 | 57 | 71 | 4 | Latin with accents | 102 | 0 |
| 16 | Finnish | fin | 27/21 | 12 | 11 | 45 | 75 | 4 | Latin with accents | 98 | 0 |
| 17 | Croatian | hrv | 20/14 | 13 | 13 | 47 | 79 | 4 | Latin with accents | 103 | 2 |
| 18 | Slovenian | slv | 14/8 | 14 | 29 | 63 | 83 | 4 | Latin with accents | 103 | 1 |
| 19 | Hungarian | hun | 12/1 | 15 | 14 | 48 | 87 | 4 | Latin with accents | 113 | 0 |
| 20 | Polish | plk | 8/2 | 16 | 24 | 58 | 91 | 4 | Latin with accents | 109 | 0 |
| 21 | Greek | ell | 19/13 | 17 | 7 | 41 | 95 | 4 | Greek | 159 | 0 |
| 22 | Slovak | sky | 13/7 | 18 | 28 | 62 | 99 | 4 | Latin with accents | 120 | 1 |
| 23 | Turkish | trk | 31/25 | 19 | 33 | 67 | 103 | 4 | Latin with accents | 106 | 0 |
| 24 | Latvian | lvi | 23/17 | 20 | 20 | 54 | 107 | 4 | Latin with accents | 116 | 0 |
| 25 | Estonian | eti | 26/20 | 21 | 10 | 44 | 111 | 4 | Latin with accents | 105 | 0 |
| 26 | Lithuanian | lth | 24/18 | 22 | 19 | 53 | 115 | 4 | Latin with accents | 110 | 0 |
| 27 | Ukrainian | ukr | 29/23 | 23 | 34 | 68 | 119 | 4 | Cyrillic | 158 | 2 |
| 28 | Serbian | srb | 18/12 | 24 | 30 | 64 | 123 | 4 | Latin with accents | 105 | 1 |
| 29 | Thai | tha | 6/32 | 29 | 32 | 66 | 127 | 5 | Thai | 173 | 0 |
| 30 | Bulgarian | bgr | 32/26 | 31 | 1 | 35 | 135 | 4 | Cyrillic | 151 | 0 |
| 31 | Indonesian | ind | 4/31 | 34 | 15 | 49 | 143 | 4 | Latin | 95 | 0 |
| 32 | Malay | msl | 5/29 | 35 | 21 | 55 | 139 | 4 | Latin | 95 | 0 |
| 33 | Romanian | rom | 30/24 | 36 | 26 | 60 | 131 | 4 | Latin with accents | 104 | 1 |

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

Both short English drafts have candidate glyphs in every pair. No
inspected index contains U+221E. Do not rely on an infinity character,
a generic Unicode font, scaling or English text as a universal fallback.
See [stock OSD constraints](../../../docs/tooling/pen-f/RESOURCES.md).

## Proposed catalogue and fallback

Keep an original, separately versioned UTF-8 catalogue with the Snap
presentation sources. Key entries by validated mode ID, cross-check
the tag, and require both message meanings for all 34 entries. Never
index by menu position or LC. Generate bounded, terminated wide strings
only after reviewing translations, glyph coverage, shaping, escaping
and maximum rendered width per style and layout. Use immutable, separately
owned resources. No stock string ID, free space, installation format
or persistent storage is assigned here.

When the string is absent, unsafe or too wide, use a small original
monochrome pictogram in the same dedicated area. A crossed-out focus
bracket means focus lock suppressed. A crossed-out button outline means
the whole press was blocked. Use shape and a visible slash without text
or colour dependence. Avoid the stock focus-confirmation symbol and any
suggestion that exposure has locked. Check legibility and interpretation
on both surfaces, including low contrast and short display times.
If neither asset is qualified, omit the transient notice and keep the
true status. The icon cannot replace translation coverage. The preview
uses original CSS shapes. Translation review, icon comprehension and
physical display tests remain open.
