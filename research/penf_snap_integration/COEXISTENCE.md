# SF-017 · Focus, shooting and COLOR coexistence

Scope is PEN-F E122 3.1 build 3101. The [integration checks](README.md#checks)
link to the current manifest selected by [`verify.BASELINE`](verify.py).
Run the full comparison to reproduce its result digests. Every address
below is a CPU address. The input state, RAM objects and call stacks are
synthetic. GNU MN10300 executes the bounded stock routines. No operation
changes the stock file, produces a package or contacts hardware.

The [stock coexistence survey](coexistence_stock/README.md) adds 195
bounded cases covering shutter, lock assignments, mode changes and power
transitions. The [MF source study](../penf_snap_focus/clutch_source/README.md)
traces when a level can outlive a mount. The [Fn release study](../penf_snap_focus/fn_release/README.md)
stops before the still-photo action.

## MF switch and setting

[stock_mode.py](stock_mode.py) enters at `0x60b9fc11` with d0 = 9 and
executes the branch identified by the diagnostic
`checkChangeFocusModeSubAppModuleFocusChange`. The trigger for that call
is outside this experiment. The fixture uses the [same saved switch
snapshot](BOUNDARIES.md#mf-switch) as the key tests.

Object construction uses the prefixes at `0x606f61c4` and `0x60735649`.
They install tables `0x609821a0` and `0x609a4660` in the fixture objects.
Name lookup at `0x606bc2c2` uses the relocated pointer initializer. The
calls select the following slots.

| Service | ID | Slot | Target | Observation |
| --- | --- | --- | --- | --- |
| `CameraCommon::getLensMfSwitchState` | `0x10148` | `+0xe4` | `0x606f75ac` | 1 for saved bit 12 set, 0 for clear |
| `SettingController::getLensMfMode` | `0x10227` | `+0x88` | `0x60735982` | 1 for byte 1, 0 for sampled bytes 0, 2 and 255 |
| `SettingController::setLensMfMode` | `0x10226` | `+0x84` | `0x6073634a` | Stop at entry with d0 equal to the switch result |

The first getter reaches `0x606bd3ba` and calls `0x60314faf` for
`0x02021519`. Its Boolean sense reverses the lower getter's result.
A pending opposite snapshot in the input queue leaves the saved level
unchanged. This is relevant when evaluating delayed takeover notifications.

The second getter reaches `0x6075f53b`, `0x602b9da3` and `0x602bad44`
with setting 599 (`0x257`). All three [registry
initializers](../../docs/color/pen-f/STRUCTURES.md#settings-registry-and-the-three-representations)
run on the stock descriptors. The row at `0x603faab4` contains
`(0xe8e1, 0)`. The cached pointer at `0xa1c59510` is supplied and
targets a single read-only byte. Injecting 2 and 255 tests the comparison.
It does not establish that either value is legal on a body.

The first 64 cases cross two board variants, two saved switch levels,
presence of the unconsumed opposite level, four bytes and two modeled
release returns. In 32 matching cases the branch skips the release call.
All 32 mismatches reach `0x60b9e2fc`. A modeled zero return proceeds to
`0x60b9fc94`, before a further lens check. With return 1, a modeled
successful clear at `0x60b9bade` leads to the setter boundary in 16 cases.
The setter body is never mapped for execution. The diagnostic calls,
parameter lookup and synchronization assumptions are explicit in
`BOUNDARIES` and the input probe.

## Why the release boundary matters

[stock_release.py](stock_release.py) repeats the mismatch and continues
from that actual call frame instead of supplying the release return.
It preserves the MF getter results, stack and registers. Only diagnostic
calls are skipped during the continuation, with checked return PCs and
frame sizes. Both switch directions and board variants use each pair
of words in {0, 1, 2} × {0, 1, 2}, giving 36 cases. The second word
is zero in the mapped initializer at `0x601f8bb8`. The other values are
controls. No real-time producer or hardware timing is assumed.

| Word at `0x619a8c88` | Word at `0x6160a8f8` | Cases | First stop | d0, d1 |
| --- | --- | ---: | --- | --- |
| 1 | Any tested value | 12 | `0x607383c7` · `Shooting::ctrlRelease` | 1, 0 |
| 0 or 2 | 1 | 8 | `0x60737115` · `Shooting::setAflState` | 0, 1 |
| 0 or 2 | 0 or 2 | 16 | `0x60ba6b24` · `ctrlMovieEffect` | `0x18`, `0x5d` |

The first branch preserves a nonzero witness at `0x619a8c8c` up to its
stop. The other branches clear it. The stock constructor at `0x60736a4a`
installs the shooting table at `0x609a48b8`. The first two calls use
offsets `0xe4` and `0x4c`. The name resolver verifies IDs `0x20106`
and `0x2012b` against their wrapper operands. The third stop is named
by a separate six-byte argument setup at its entry. No shooting method
is run past these boundaries.

On the third path the release service has returned 1 at `0x60b9fc82`.
The clear service receives ID `0x5d`. Its function-name lookup at
`0x60b96298` supplies **FOCUS_CHANGE**. The first dispatched helper at
`0x60b9bc06` then reaches the movie-effect boundary. The UI event table
uses the same number for a logical Fn1 release in a different namespace.
These results rule out treating the clear call as an unused key edge or
the release service as a side-effect-free permission test.

## COLOR and HSL

The [runner](verify.py) checks 24 HSL source hashes through
[evidence.py](evidence.py). Separately, [coexist.py](coexist.py)
checks all 153 stock preimages in `main_ranges` and the 99 `data_edits`
inputs. These two manifest lists include some of the same fields.
The comparison covers 130 focus, 19 input and 69 additional mode,
shooting and capture windows.

Within those 218 windows the only intersections are in the type conversion descriptors
at `0x603dffcc`. The check resolves the key from every 20-byte row and
accepts exactly the pointer at +4 and the length at +12 for each of
931–966. It requires the same 72 named fields and sizes in both lists.
A second 64-case matrix substitutes those fields in a temporary,
read-only descriptor table. Both the setup and execution input hashes
must change. Every observed MF decision, setter argument and stop must
match the stock case. The HSL executable and image processor are
outside this comparison. The [variant audit](variants/README.md#deferred-b--known-and-unresolved-conflicts)
finds three further intersections at two sites in the supplementary
windows. These HSL checks are compatibility controls. The first Snap
target uses stock COLOR.

The [COLOR probe](../../tools/penf_color_controls_probe.py) checks 13
pairs of editor and global routes, 12 arrow dispatches and 36 property
IDs. The GUI pre-filter uses its own event namespace. An unlisted editor
event gives no assurance that Fn1 or Fn2 is free. The separate static
check in `coexist.mode_filters()` covers 54 mode filters.

### Bank witnesses

Two groups in [`coexist.regressions()`](coexist.py) execute the stock RAM
store at `0x602f067a`, once per bank in each group. It copies ACTIVE into
a selected bank in simulated RAM. The load at `0x602f063e` copies the bank
back into ACTIVE. The [bank layout](../../docs/color/pen-f/STRUCTURES.md#settings-registry-and-the-three-representations)
uses two parts of 1,274 words per bank. The fixture maps nine banks
starting at `0x61b7bdc8`.

| Regression group | Cases | What the test exercises |
| --- | ---: | --- |
| `two_part_banks` | 9 | `roundtrips()` calls `bulk()` to store each synthetic record. It compares the source and all nine banks after each store, then recalls the records in reverse order and checks every byte. |
| `stock_filter_roundtrips` | 9 | [`filter_roundtrip()`](../../tools/penf_color_controls_probe.py) filters LIVE into ACTIVE, runs both stock RAM copy helpers and checks the full filtered record and the 36 part 0 COLOR values on recall. |
| `bank_selection` | 16 | The selector returns a bank index and mode data. It does not store a bank. |
| `bank_pairs` | 4 | `save_pair()` records the two requested indices and supplies the return at `0x602bdaa5`. Execution stops short of the [stock store](../../docs/color/pen-f/EDIT_AND_CAPTURE_MAP.md#4-bank-changes-and-publication-timing) on each call. |

The `two_part_banks` fixtures include 324 synthetic H/L cells in part 1
of keys 931–966, covering all 225 legal [axis pairs](../../docs/color/pen-f/SETTINGS_STORAGE.md#alternate-cells-used-by-the-hsl-extension).
The stock copies preserve these bytes. Neither group executes the HSL
extension or writes persistent camera settings.

Between the nine stores and the reverse recalls, [`protected_preferences()`](isolation.py)
replays 57 events covering a safety sample, a seven-distance
cycle, a C4 override, restart at 2 m and restoration of infinity on remount.
For each `guarded_preferences` call the harness adds a read-only copy of
the saved banks to the [synthetic controller map](native_controller.py),
checks the returned state and verifies the captured bank digest. The
controller has no pointer to the banks and never addresses them. The
unchanged snapshot demonstrates **test harness isolation**. Coexistence
with HSL during a firmware settings change remains untested.

The regular controller map omits the banks. Five separate `strict_memory`
controls remove the event or restrict access to the controller, caller,
stack or state. Each must fault at the expected address with the expected
access type. No bank or camera settings word is reserved for Snap.

## Capture and virtual ownership

The [capture transition probe](../../tools/penf_capture_transition_probe.py)
uses two initial fills. Twelve status cases test the first word's
`0x04008000` busy mask including unrelated bits and a nonzero second
word. Four cases reverse the two delivered commands. The harness stops
before the StlRdy2 body and supplies the upstream flags and messages.

[routing.py](routing.py) compares ten interaction histories and five
clock regressions with the session model. Each regression checks active
state, mode and notice through Fn1 activation, clock failure and dismissal.
The [739 interruption cases](CONTROLLER.md#interruption-ordering) include
early and late deliveries, idle loss of clearance and recovery after an
unsequenced notice.
The routing suite checks all five previous modes with explicit
disable and C1–C4 takeover, both shutter edges with explicit evidence of
focus continuity, 140 pass-through cases and seven isolated preference
lifecycles. [Without that evidence](coexistence_stock/README.md#shutter-ownership-and-the-mode-dial)
either press withdraws Ready while stock retains the event. These
are decisions of a virtual body. Physical button ownership, concurrency,
actual shutter timing, AF performance, power-loss persistence and
unchanged image rendering on a camera still need independent evidence.
