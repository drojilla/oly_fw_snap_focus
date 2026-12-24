# Live View overlays on PEN-F E122 3.1 build 3101

Investigate a separate text control in the Live View panel, using the
stock magnification label as the example for text and the focus icon as the
example for visibility and refresh. The viewer finishes its callback loop at
`0x60cb7e3b`, before comparing the display records. That is a useful place to
observe one coherent update. Both stock controls are occupied. No reusable
field, safe insertion point, layout space or independent wakeup has been proved.

This extends [SF-011](SF-011.md#live-view-record-and-display-selection) and the
[offline integration boundaries](../penf_snap_integration/BOUNDARIES.md).
The [151 cases](rendering-results.json) exercise separate stock instruction
windows with synthetic inputs. They end before physical display access. No
firmware patch, new GUI registration, camera connection or physical test was made.

## Choosing the display

There are three values to distinguish. The device service supplies a raw code.
The application classifies that code. A Boolean halfword in the Live View information
record then describes a particular layout condition.

Static analysis shows that the call at `0x60b96ed8` before the SF-011 branch at `0x60b96edd`
and the call at `0x60bb5987` in the camera application data writer both target
`0x60b9739d`. It calls `0x60b9740d` and can retry for selector 7. The helper
at `0x60bb8fa0` calls `0x606f5d80`. The classification path invokes virtual
offset `+0x14` at `0x60b9742f`. The viewer also obtains that service and calls
the same slot at `0x60cb8427`, storing the raw return at viewer `+0x7d4`.
The call arguments differ. These samples can occur at different times.

In native emulation the `devices` cases supply the service result at
`0x60b97431`, use the table at `0x60da1e44`, supply the result for key `0x1d`
when requested, and check both the class in `d3` and its diagnostic label
at `0x60b974d3`. The final return of `d3` is static. The last column follows
the class through independent application and record windows.

| Raw input tested | Key `0x1d` | Diagnostic | Selector | `tft_display` |
| --- | --- | --- | --- | --- |
| 0 | – | `DISPLAY_OFF` | 1 | 0 |
| 1 | 1 | `TFT` | 2 | 0 |
| 1 | 0 | `LEGACY_SCP` | 3 | 1 |
| 2 | – | `EVF` | 5 | 0 |
| 5 | – | `INTERNAL_EVF` | 6 | 0 |
| 6 | – | `VIDEO` | 4 | 0 |
| 8 | – | `HDMI` | 7 | 0 |

The SF-011 diagnostic separates selector 6 from the other branch. Selector
5 reaches the EVF-off/TFT-on message there, even though its class is EVF.
A separate manager getter `0x60bd43cd` reads object `+0x0c`. Its comparison
with 5 near `OUTPUT_INTERNAL_EVF` at `0x60cceda3` recurs in panel setup at
`0x60c4eec8`. The actual eye sensor, display switch, output timing, hardware
routing and correspondence of the rendered surfaces remain unobserved.

### From the application to a viewer

Use `R` for the Live View record, `A` for the actuator, `S = A + 0x34` for
its snapshot and `V` for the viewer. Offsets below are bytes.

1. Static inspection places `setCameraAppData` at `0x60bb5434`. The payload starts at
   object `+4` (`0x60bb55f1`). The `mf_assist` store is at `0x60bb587c`.
   The getter at `0x60bb5f66` is in the table at `0x60dc3a5c` slot `+0x2c`.
   The update at `0x60cd0538` calls through that slot at `0x60cd0557` with
   owner `+0x24` as the destination.
2. The native cases show that at `0x60bb598e` payload `+0x68` becomes 1 exactly for
   selector 3. Payload `+0x6c` separately reflects the getter of `0x619a8d88`.
   Both levels of the latter were tested for every row. The copy at
   `0x60bb5fa2` transfers `0x90` bytes. At `0x60cd0720` the pointer saved at
   `sp+0xbc` refers to copy `+0x68`. The store at `0x60cd0d20` writes its
   low halfword to `R+0x1c`. Thus the usual TFT and internal EVF inputs
   both give zero here. This field cannot choose between them.
3. In the native `toggles` cases at `0x60ba685a`, selector 6 with
   a modeled setting result other than 3 toggles `0x619a8d88` and writes
   `0xae` to `a2+0x20`. The other tested branches clear the flag. The
   setting lookup (key `0x1c6`) and the separate copy of payload `+0x6c` to `R+0x2e`
   at `0x60cd0d6c` are static. This second field is outside `tft_display`.
4. The native layout cases start at `0x60cd0a1a`. For binary values of
   `tft_display` and `operate_custom` (copy `+0x3c`), only the pair (1, 1)
   selects scene 15. Other nonzero custom codes also match statically.
   The separate lookup at `0x60cd11b6` uses `0x60f7bab0`. Scene 0 selects
   actuator 0 and viewer 0. Scene 15 selects actuator 0 and viewer 13.
   `0x60c896bd` looks up the respective factory targets `0x60cb7925` and
   `0x60c99a20` in `0x60f4e518`. The rest of this study follows viewer 0.
   The scene tests do not cover every route into Live View.
5. Static inspection follows factory calls at `0x60cd11f5` and `0x60cd1218` to
   the actuator and viewer. The actuator table at `0x60f3b798` selects
   `0x60cb607f`. Construction at `0x60cb5f27` stores the record pointer at
   `A+0x30`, installs table `0x60f70e88` and clears the icon latch. Viewer
   construction at `0x60cb76ef` installs `0x60f73f04` and stores `A` at
   `V+0x798`.

## Refresh, snapshot and panel selection

Static inspection shows the controller at `0x60cd03cc` has a pre-update
callback at owner `+0x1c` (installation at `0x60cd1a31`). The actuator call
at `0x60cd0499` reaches `0x60c73065`. The default route through `0x60c73484`
has a gate at `0x61618eb0` and dispatches through slot `+0x44` to
`0x60cb609f`. These calls and the helper at `0x60cb624b` are outside the
event fixture. The helper can inspect MF and TFT state. Its side effects are
not inferred from the isolated event cases.

The native `events` cases expand halfwords at `0x60cb60ba` only with
`R+0` (`disable_update`) clear. The viewer copy at `0x60cb794d` calls
`0x60cb6233` to move `0x80` bytes from `S` to `V+0x540`. The first two
rows vary in the fixture. The next two are static correspondences with
zero inputs. The latch is separate from the record.

| Input | Record | Actuator word | Viewer word |
| --- | --- | --- | --- |
| `mf_assist` | `+0x16` | `+0x60` | `+0x56c` |
| `tft_display` | `+0x1c` | `+0x68` | `+0x574` |
| Adjacent flag | `+0x2e` | `+0x8c` | `+0x598` |
| `target_af` | `+0x30` | `+0x90` | `+0x59c` |
| Focus icon latch | – | `+0xac` | `+0x5b8` |

At `0x60cb61a7`, the table names at `0x60faeba4` and `0x60faebac`
identify two events. The fixture skips logging and stops at service calls.

| Event and argument | Observed effect |
| --- | --- |
| `EVT_ST_CHANGE_FOCUS_ICON` (`0x971e`, 1) | Sets the latch, presents `0x971d` to `0x60bcabb9`, then `0x1fa` and 200 to `0x60d13bbb`. |
| `EVT_REC_REFRESH` (`0x971d`, `0x1fa`) | Clears the latch. |
| `0x971e` with 0 or `0x971d` with `0x1fb` | Leaves a previously set latch high. |

The cancellation and rearm interpretation is static. `0x60d13bbb` calls
`0x60bcb817` then `0x60bcb7a1`. The queue fallback at `0x60cb61dc` checks
for `0x971e` through `0x60bcab44` and reads argument `+0x0c`. Timer units,
callback delivery, scheduling and ordering remain open.

The actuator returns 1 for enabled updates at `0x60cb6223`. At `0x60cd049b`,
`0x971d` also promotes a zero result. With a viewer present and `d3` clear,
a result of exactly 1 reaches `0x60cb7945` via the call at `0x60cd04bd`. A
blocked control skips it. The snapshot copy runs as an independent control
even on skipped paths. The report's `redraw` means entry to the viewer.

### Panel changes

The viewer calls `0x60cb83e5` at `0x60cb7983` and
retains the return in `a3` (static). The `panels` cases start at `0x60cb8503`
with snapshot words at offsets `+0x0c` and `+0x10` set to 3 and 1. Other
snapshot words apart from MF and TFT are zero. The result for setting
`0x29c` at `sp+0x30` varies, with the other modeled settings zero.

| TFT bit | MF assist | Setting | Mode `V+0x7a4` | Panel number |
| --- | --- | --- | --- | --- |
| 1 | 0, 1, 2 | 0, 1 | 0 | 10 |
| 0 | 1 | 0, 1 | 5 | 13 |
| 0 | 0, 2 | 1 | 9 | 13 |
| 0 | 0, 2 | 0 | 1 | 10 |

The probe skips two service calls at `0x60cb888c` and resumes at `0x60cb889a`.
A change from the previous number in `0x61619ebc` stores the new number and
returns zero. The independent tail at `0x60cb83c0` then reaches the
`ShowPanelEx` call at `0x60cb83cd` with the new number and 1. An unchanged
panel returns 1, enables the notification path below and skips that call.
Panel numbers and viewer factory indices have separate meanings.

## Two existing controls

The native initializer at `0x60cb65c9` builds 115 pairs
at `0x6161ae60`. The viewer loop at `0x60cb7df3` iterates over them
(statically traced). The probe checks the direct entries 50, 51 and 57
(zero based) and dispatches entry 51 from `0x6161aff8` through `0x60cb7dfa`.
The two candidates use different bytes of one shared record.

| Candidate | Viewer callback | Slot in display records | Panel consumer |
| --- | --- | --- | --- |
| Transient focus icon | 51, `0x60cbc7df` | Key `0x29` byte `+0x2c`, key `0x30` halfword `+6` | Child `0x31`, `0x60c4ff18` |
| Magnification text | 57, `0x60cbcfc6` | Key `0x29` byte `+0x1d`, halfword `+0x1e` | Child `0x19`, `0x60c4f51f` |

### Focus icon

In the native cases entry 51 clears `V+0x5f8` and four adjacent flags. After skipping
the diagnostic at `0x60cbc88f`, a zero latch or `V+0x7b8` equal to 1 stops
the selected path. The probe supplies the key `0x23a` query result at
`sp+0x3c`. Zero stops it. Modes 5 and 9 match the table at `0x60f738c4`.
The helper at `0x60cbfb5d` requires `V+0x474` equal to 1 for visibility.
When visible it sets `V+0x5f8` and selects the halfword at `V+0x60e`.

| Raw `V+0x7d4` tested | Other inputs | Resource ID |
| --- | --- | --- |
| 1 | Default | `0xaaa` |
| 5 | `V+0x578` is 1 or 2 | `0xaaa` |
| 5 | `V+0x578` is 0, `V+0x3d8` is 1 | `0xaab` |
| 0 | `V+0x3d8` is 0 or 1 | `0xaab` or `0xf9a` respectively |

Hidden controls can retain the previous ID (`0xaab` in the negative cases).
A resource ID alone cannot establish visibility. Raw 0 is a branch control.
It makes no claim about a powered display.

Static inspection reveals four earlier exits that test `V+0x4fc`, `+0x564`, `+0x584` and
`+0x588` against 1. These inputs are zero in the probe. A successful service
call at `0x60cb7999` fills the cache at `V+0x3dc`, including `+0x474`.
Other layouts have additional branches beyond the two tested modes.
The key's user-facing meaning, actual glyphs, layouts shown on each surface
and interactions with other AF indications need observation. A temporary
focus icon cannot express a persistent status and a distance on its own.

### Magnification text

The static path through entry 57 clears its fields and permits `V+0x7a8` equal to 1
or a mode in the table at `0x60f739ec` (4, 5, 6, 9). It queries keys `0x9c`
and `0x21`. It also maps 540 to 500 before the arithmetic. The panel caches
child `0x19` at `+0x410` during setup at `0x60c4ef46`.

Starting at `0x60cbd058`, the `numbers` cases supply 300/100,
1400/100, 15/10 and 25/10. The resulting `V+0x5ea` holds 100 times the
whole part plus the fractional digit in these cases. The byte at `V+0x5e9`
is 3 when `V+0x7a8` is 1 and `mf_assist` differs from 1, otherwise 2.
The probe transfers that record to synthetic panel memory and runs
`0x60c4f51f` with the style and number at `+0x467` and `+0x468`.
It verifies the destination `+0x440`, integer, optional fraction and
template pointer (`0x60eb1570` or `0x60eb1578`) before `0x60bdfa76`.

Beyond the native stop, both wide templates have a magnification suffix.
The calls at `0x60c4f582` and `0x60c4f5a1` set text and style (0x28 or
0x29). A zero style takes the hide branch through `0x60cfcb51`. This is
evidence for formatting magnification. Neither a metric distance label nor
buffer capacity for a SNAP string follows from those numbers. Font coverage
for infinity, clipping and collision with MF assist remain open.

## From changed records to paint

### Store and observer

Static analysis shows that the viewer reads through `0x60bba9e5` near `0x60cb7a69` and
`0x60cb7a93`, then snapshots records near `0x60cb7c7a` and `0x60cb7c9c`.
Each 16-byte descriptor is indexed from `0x6160b31c`. The fixture checks
the initialized backing address and size of each row.

| Key | Viewer | Bytes | Comparison copy | Backing RAM | Panel | Observer byte and mask |
| --- | --- | --- | --- | --- | --- | --- |
| `0x29` | `+0x5cc` | 54 | `0x61a921a0` | `0x619ac890` | `+0x44a` | 5, `0x02` |
| `0x30` | `+0x608` | 14 | `0x61a921dc` | `0x619ad83a` | `+0x570` | 6, `0x01` |

In native emulation at `0x60cb7fdf` and `0x60cb803f` the comparison
through `0x60145eb6` skips identical data unless `d3` or `V+0x5c8` forces
publication. The static source of `d3` is `0x60d2fba1`. The calls at
`0x60cb8008` and `0x60cb8068` use `0x60bba9fd` and `0x60bbab6f`.
With one synthetic observer, 211 descriptor slots and inactive mutex
callbacks, each write copies the data and `0x60bbb18c` sets the pending
bit. With the notification argument from `a3` set to 1, `0x60bbac33`
leads to `0x60bbb1c1` and the probe checks `GM_DB_REQUEST_UPDATE`
(`0x1900`) and its recipient before enqueue at `0x60bca68f`. With 0,
the pending bit still changes. No queue is run.

The static screen route at `0x60bbb438` uses slot
`+0x2f8` of `0x60dce0c8` to reach `0x60bbd9cf`. In a separate native pass,
`0x60bbd9f6` transfers 27 bytes of pending bits (observer pointer `+0x10`)
to the current set (`+0x0c`), clears pending and prepares
`GM_DB_SCREEN_NOTIFY_UPDATE` (`0x1902`). This pass is injected even for
suppressed notifications. Static code at `0x60bbda40` offers
`GM_DB_NOTIFY_UPDATE` (`0x1901`) to children. The dispatcher at
`0x60bb95bd` leads through slot `+0x190` of panel table `0x60eb158c`
to `0x60c4f1ea`.

The native blocks at `0x60c4f23a` and `0x60c4f3d4` check `0x60bbb083`
and reread the affected record. The unaligned 54-byte read fetches a final
aligned word at `0x47001582`. Two synthetic read-only tail bytes cover
that fetch and the entire destination is checked. Static code remembers a
successful flags read in `sp+4` at `0x60c4f270`. Injecting that value also
reaches the icon update with a clean resource bit. Initial panel setup
separately reads both records at `0x60c4f0a2` and `0x60c4f1b4`.

### Panel and child objects

Static inspection connects the factory row at `0x60de002c` for type `0x600d` to
`0x60be9607`, with construction at `0x60c4edab`. Setup at `0x60c4eeb8`
passes panel number 13 to `0x60bd1c92`. Together with the matching record
readers this makes it a candidate for the selected panel. The runtime
construction chain from `ShowPanelEx` was not executed.

The child loop at `0x60c4ee5c` uses the pointer table at `0x6161342c`
(initializer `0x602016ec`) and stores objects at panel `+0x318 + 4*i`.
The geometry reader at `0x60bb9e9d` uses four halfwords per index.
Both inspected tuples for each candidate agree. These are layout inputs.
Their units, transform and physical LCD/EVF bounds are unverified.

| Child index | Descriptor | Type and ID | Geometry pointer | Tuple |
| --- | --- | --- | --- | --- |
| `0x31` | `0x60eb136c` | `0x8003`, `0x131` | `0x60eb054c` | (220, 140, 200, 200) |
| `0x19` | `0x60eb063c` | `0x8013`, `0x12d` | `0x60eb02ac` | (18, 432, 62, 33) |

### Icon binding and paint

In the native cases at `0x60c4ff18`, `0x60c4ee47` retrieves child
`0x31`. The flag at panel `+0x476` and resource at `+0x576` must both be
nonzero. The path through `0x60cfcb9f`, `0x60bcb1eb` and `0x60bfd40d`
writes the resource table base from `0x61618a70` plus four times the ID to
child `+0xac` for index 0. The probe stops after that write. It tests the
visibility continuation separately. `0x60cfcb51` checks bit 0 of child
`+0x10` through virtual offset `+0x50` and reaches the setter `0x60bb9af0`
only on a transition. The setter is not executed. Statically, child 7
also uses `+0x576` via `0x60c4fee6` with its own flag at `+0x452`.
Overwriting this resource could change both controls.

Static construction of type `0x8003` leads via
`0x60be8eb6` and `0x60bfc7ef` to table `0x60de3ff8`. The `paint` probe
injects `GM_PAINT` (`0x1002`) at `0x60bb95bd`. Slots `+0x188` and `+0x9c`
lead to `0x60bba038`. After skipping context checks, the continuation at
`0x60bba073` calls `0x60bc013f` through `+0xa0`. With mask `0x20` clear,
slot `+0x238` reaches `0x60bfcc71`. Setting the bit blocks that call.
The separate mode 2, index 0 lookup at `0x60bfcda5` selects the bound
override when present and falls back to the style ID otherwise. The last
observation is a reference. There is no bitmap read, rasterization, display
driver execution or evidence that a paint was delivered on the camera.

## Proposed SNAP indication

The [2026-12-22 design](../../docs/focus/pen-f/SNAP_UI_DESIGN.md) separates
the status tag from the top-right distance. It requires a left vertical
bar if feasible. Paint the theoretical zone only during Ready and update
it on aperture changes. [Live aperture and panel coverage](EXTERNAL-EVIDENCE.md#new-pen-f-leads-and-static-results)
remain unverified. The [session](snap_focus_session.py) below models
the label and its lifetime.
Read `session.display(now)` or `body.display(now)` once per frame.
The [paint time](../penf_snap_integration/ROUND-62.md) evaluates the controller
deadline. Omitting `now` on the virtual body uses its last event status.
Both displays reuse the last UI tick when `ui_ms` is omitted.
A notice shown at 20 ms remains visible through 1,019 ms. A paint at
1,020 ms or with `ui_ms=None` hides it for that frame. Deliver UI timer
events with `observe_ui(ms)`. Expiry, invalid time and warning events
cancel the notice. Loss of focus continuity also withdraws the selection.
A future adapter would need equivalent qualified input and a
separately owned control. The panel matrix includes panel 10 even with
`tft_display` clear. A control on the candidate panel 13 alone could miss
ordinary still-photo layouts. Find the equivalent presentation on panel 10
and check viewer 13 separately before assuming coverage.

| State | Desired behavior on each eligible output |
| --- | --- |
| Off | Hide and invalidate previous content, including an old notice. |
| Focusing | Show the selected distance with pending text. Withdraw any former confirmation immediately. |
| Ready | Show the distance and explicit confirmation only while the current session and request qualify. |
| Unavailable | Keep or restore the previous focus mode and show the notice even when Snap is inactive. Dismissal leaves Snap off. |

Show the **requested** distance, for example `SNAP 2.0 m` or `SNAP INF`.
Keep the existing distinct timeout, transfer and tolerance errors. A matching
value, a focus icon, a timer, or a successful paint cannot authorize Ready.
Require a successful A3 acknowledgement, an independent subsequent stop,
a D1/AD query activated strictly after that stop, a complete fresh copy,
a successful callback and a pulse within tolerance before the deadline
for the same lens and request. Invalidate on new
movement, takeover, lost identity, unsupported state or stale evidence.
Follow [the session rules](SF-011.md#interaction-and-states) for recovery.

### Refresh proposal

Mark the dedicated presentation dirty whenever the
controller changes status, selection or validity, including timeout without
a key press. Clear stale state on shutdown, sleep, video entry and bank
changes. Re-evaluate on panel creation, output switch and return to Live
View even if the requested distance is unchanged. On the next eligible
viewer pass, take a coherent snapshot near `0x60cb7e3b` and compare it with
the last presentation for that panel. Use a separate label with the same
visibility transition discipline as child `0x31` and the formatting pattern
of child `0x19`. Initial panel setup and incremental changes both matter.
Do not retain a stale Ready on an unverified output or after a lost wakeup.

The stock refresh event is a useful observation trigger. Injecting
`0x971e`, borrowing `0x1fa`, forcing `0x971d` or posting `GM_PAINT` could
alter stock behavior. The modeled database notification happens **after**
a viewer pass starts. It does not establish a safe way to wake an idle
viewer from a controller transition. Prove independent scheduling,
coalescing, deadline handling and owner lifetimes before considering any
integration. Keep actual SNAP rendering disabled until those gaps close.

### Protected paths

Preserve the record layout, focus and magnification
controls, shared dispatch, timers, output selection, resources and display
drivers. Leave HSL rendering, [display records 179 and 209](../../docs/color/pen-f/STRUCTURES.md),
[settings 931–966 part 1](../../docs/color/pen-f/SETTINGS_STORAGE.md),
banks, normal AF, boot, update, recovery and calibration unchanged.

### Open physical checks

With separate authorization, first establish
which stock panels are visible on the rear LCD and internal EVF, including
eye-sensor switching during a transient icon. Verify MF assist, magnification,
INFO layouts, overlays, clipping, glyphs and hide timing on both. Check
whether skipped/coalesced updates can leave old content on either surface.
Any future integration would also require evidence for lens readiness,
timeout, interruption, sleep, video, bank changes, AF and HSL regressions.
The [preview's 264 LCD/EVF views](../penf_snap_integration/README.md#checks) are model checks.

## Reproduction and limits

Run from the repository root with Python 3.12. Pillow covers the optional
image tests. The first three commands need no vendor inputs. The last two
require the exact local decoded payload and verified GNU MN10300 engine.

```sh
python3 -B research/penf_snap_focus/test_focus_rendering.py -v
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B research/penf_snap_integration/verify.py
python3 -B research/penf_snap_focus/check_focus_rendering.py --compare
sh research/penf_snap_focus/run_focus_checks.sh --compare
```

The [new probe](check_focus_rendering.py) compares its own report separately
from the shared native runner. Without `--compare` it prints JSON to standard
output. The [nine tests](test_focus_rendering.py) check the saved digest and
invariants. [The report](rendering-results.json) includes 66 half-open CPU
windows with SHA-256 and ordered input digests for every case. The latter
cover mapped region hashes, registers, stops and instruction budgets via
[the existing helpers](check_focus_status.py).

| Input or result | SHA-256 |
| --- | --- |
| Stock container, provenance from [the manifest](firmware-decode-manifest.json) | `77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c` |
| `analysis/penf_3.1/00_0100_403a0020.decoded.bin` at `0x60021020` | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| `toolchains/mn103-gnu-build/penf-mn103` from [the verified build](penf-build-verified.json) | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |
| `rendering-results.json` | `3a13a6e7dce4486b976a17f09e1173f5d2a425a1889df95994634710abff252e` |

The engine is based on GNU revision `87ffb882e0f4d73401a0746177ffabb8e8bbe4ac`.
Each invocation stops at a checked boundary or fails on a fault, unexpected
access or exhausted budget. The limit is 600 instructions, 1,800 for
publication and 2,300 for registration. The stack, objects in `0x1810xxxx`,
service returns, observer list, settings and resource base are synthetic.
The copy and fill windows use `0x6115e68e` → `0x4700148e` and `0x6115e79a`
→ `0x4700159a` as in [the color fixtures](../../tools/penf_color_fixtures.py).
Initializer addresses use `0x601ea800` → `0x615fc540` from
[the input probe](../../tools/penf_input_recovery_probe.py).
No boot code is run.

| Case groups | Counts |
| --- | --- |
| Registration, devices, toggles, layouts, panels | 1, 14, 6, 4, 24 |
| Events, overlay, numbers | 33, 16, 16 |
| Publication, child, paint | 17, 16, 4 |

Static inspection used local reference searches, table reads and GNU
MN10300 opcode data. Raw references are candidates until checked in context.
Reproduce the searches with the decoded image. The final example is an
optional independent check with a local GNU MN10300 objdump. That standalone
tool was absent from the simulator build used here.

```sh
python3 -B tools/penf_disasm.py --refs 0x60b9739d
python3 -B tools/penf_disasm.py --refs 0x60cbc7df
python3 -B tools/penf_disasm.py --refs 0x60c4ff18
python3 -B tools/penf_disasm.py --objdump /path/to/mn10300-elf-objdump --start 0x60cb83e5 --stop 0x60cb8431
```

## Suggested index additions

The shared indexes are unchanged. Each block contains one proposed line.

`research/penf_snap_focus/SNAP-FOCUS-STATUS.md`

```md
| SF-011 follow-up | [Live View overlays](RENDERING.md) traced in 151 bounded cases. Physical LCD/EVF rendering remains open. |
```

`research/penf_snap_focus/OFFLINE-PLAN.md`

```md
- Reproduce [Live View rendering](RENDERING.md) with `python3 -B research/penf_snap_focus/check_focus_rendering.py --compare`.
```

`research/penf_snap_focus/README.md`

```md
- [Live View output selection, focus icon and magnification text](RENDERING.md)
```

`RESEARCH.md`

```md
- [PEN-F 3101 Live View overlays and refresh](research/penf_snap_focus/RENDERING.md)
```

`ROADMAP.md`

```md
- [Verify a dedicated SNAP label on LCD and EVF](research/penf_snap_focus/RENDERING.md) across panel changes and focus interruptions.
```

`research/penf_snap_integration/PLAN.md`

```md
- [Trace the stock Live View refresh](../penf_snap_focus/RENDERING.md) from the SF-015 display state through queue delivery and physical paint.
```
