# PEN-F 3101 distance labels and stock font coverage

Olympus PEN-F E122 stock 3.1 build 3101, starting at `69ad753`.
**Use INF for infinity in the camera model.** None of the 34 candidate
stock font indexes contains U+221E. All 34 cover the English text used
in the revised estimate. The small SD layout has **16 bytes left in
section 5**. No placement or camera use is qualified.

## Distance labels

The [display model](../penf_snap_focus/snap_focus_ui.py) formats all
seven [nominal presets](../penf_snap_focus/snap_focus_calibration.py).
The status line uses one decimal place and a unit. The strip shows
the unit once. Infinity remains `None` in Python and `null` in JSON.

| View | Text in preset order | Storage |
| --- | --- | ---: |
| Distance after SNAP or SNAP TEST | `0.3 m`, `0.5 m`, `1.0 m`, `2.0 m`, `3.0 m`, `5.0 m`, `INF` | 80 bytes |
| Strip | `m` with `0.3`, `0.5`, `1`, `2`, `3`, `5`, `INF` | 36 additional bytes |

The [catalogue](code_space/catalogue.py) counts 14 distinct terminated
UTF-16LE fragments. INF costs eight bytes shared by both views.
The former 44 bytes covered only the short strip and its unit. Six
finite status strings add 12 bytes each, for **116 bytes**. The
[budget](code_space/budget.py) assumes sequential access, a space
inserted by the display adapter and separate storage for headings.
The [linker](code_space/link_layout.py) packs the same strings.
The separate [Fn entry estimate](../penf_snap_focus/menu_trace/FN-ENTRY.md#space-on-3101)
counts 22 bytes for an ASCII strip. Its GNU trial works with ordinals
and synthetic presentation codes. Only the seventh choice label
changed in the [saved result](../penf_snap_focus/menu_trace/fn-entry.json).

**Static evidence.** The [stock inventory](afl_assignments/languages.py)
matches the [pinned 34 rows](afl_assignments/evidence.json). English
Snap text uses the active bank for each menu ID. The audit checks
U+221E directly against each index and compares the result with the
row's `infinity` flag. Menu IDs 0–33 all lack it, including English
mode 1. Adding U+221E to the requested set causes the audit to reject
all 34 modes. The [study](code_space/evidence.json) records the missing
modes, fragments and empty gap maps for the 40 required BIN code
points and 41 with SD. Index membership does not establish glyph appearance,
live font selection, clipping or readability.

**Desktop evidence.** The [console](lab.py) uses the same distance
formatter. The [generator](../../docs/focus/pen-f/prototype/replay.py)
embeds and checks both forms in the [LCD/EVF page](../../docs/focus/pen-f/prototype/index.html)
and the [Fn2 mockup](../../docs/focus/pen-f/prototype/snap-flow.html).
Both previews use INF on the scale. The archived desktop concept
in the [design history](../../docs/focus/pen-f/SNAP_UI_DESIGN.md)
retains its superseded scale. The [strip test](test_lab.py) selects
all seven distances with BIN and SD. The [catalogue test](code_space/test_evidence.py)
extracts actual labels across all presets, both sources, nine states
and the unknown-state fallback. It compares characters against the
saved audit and whole fragments against the linked pool and both
budget estimates. A spelling change can fail even if all its characters
are individually covered.

## Section margins

[GNU MN10300 captures](code_space/linked.json) use detached synthetic
sections. The controller, instructions executed and reservations
for unimplemented adapters remain unchanged. Only section 5 grows.
Each cell gives aligned bytes used and bytes left.

| Section | BIN | SD option A |
| --- | ---: | ---: |
| 1 | 1,016 / 376 | 1,300 / 92 |
| 2 | 796 / 52 | 796 / 52 |
| 3 | 1,052 / 244 | 1,252 / 44 |
| 4 | 240 / 32 | 240 / 32 |
| 5 | 920 / 328 | 1,232 / 16 |
| 6 | 0 / 288 | 208 / 80 |
| 8 | 1,828 / 60 | 1,828 / 60 |
| Total | 5,852 / 1,380 | 6,856 / 376 |

Section 7 is empty. The [binutils check](code_space/binutils_check.py)
with GNU as 2.47.50.20260923, ld and objcopy matched both layouts and
the separate table variant byte for byte. The synthetic 2 m requests
returned Pending after 140 instructions for each inline link and 151
for the table. Both compact controller copies matched 35,461 event
calls each, with 5,441 distinct inputs per copy.

The [large estimates](code_space/README.md#totals-for-english-notices)
exceed the 7,232 candidate bytes by 2,057 and 4,457 bytes before
alignment. Aggregate space elsewhere cannot compensate for a local
overflow. Stock bindings, residency, actual adapter sizes, RAM and
stack remain open.

## Photo presses

The [round 49 two-key script](ROUND-49.md#additional-host-checks)
returns to photo before releasing either key. The
[service matrix](test_lock_sequences.py) now starts every press
in photo and releases it in photo, video or during a pending dial
change. The [oracle](lock_oracle.py) and both host adapters retain
the original photo owner across the transition. A successful ordinary
stock AFL down still requires its release service outside photo.
A failed release withdraws clearance and leaves focus work pending.

Four starting states, four keys, eight assignments, three handlers,
two down results and two up results give 1,536 pairs per release
context. The **4,608 pairs** include 3,072 new releases outside photo.
The [five mode sequences](ROUND-49.md#lock-comparisons) for 240
single-key and 512 two-key walks remain separate. The combined
button and lock walks inject 488,048 anomalies at 20,952 positions
and check 574,880 later releases per adapter. The GNU lock replay
passed 26 methods with 388 distinct calls and 1,414,600 cache hits.
Physical dispatch, timing and cleanup remain unverified.

## Verification

The [integration runner](verify.py) selects the current report via
`verify.BASELINE`. Against round 49 the controller and native sections
change only in their display digests. The offline section also updates
the UI identity and five source hashes. Substituting the old infinity
spelling in memory reproduces the previous scenario digest. The new
records differ in 13 visible labels and one scenario title. Traces,
routing, stock observations, the console demo and HSL hashes agree.

The first verification jobs finished discovery while the baseline
was still being generated. The input-free and browser checks were
rerun after generation. For GNU the test suite and the independent
`verify.run(native=True)` comparison ran separately. The command
below combines those steps.

In separate in-memory controls the new checks rejected a strip-only
budget, `2.00 m`, U+221E, a missing decimal point in the audit and
loss of the photo origin before release. At each browser width a
separate check selected the seven BIN and seven SD rows in the
standalone mockup and checked the heading, distance, current strip
entry and screen bounds.

| Check | Coverage |
| --- | --- |
| Focus | 312 main tests and 56 supplementary checks |
| Saved evidence | 89 tests across nine suites, including the 56 above, 17 loading and 12 code space tests |
| Upstream | 63 default tests and 87 with GNU |
| Integration | 260 tests with GNU. The input-free run skips the GNU readiness comparison. |
| Input contract | 77,336 histories and 332,600 steps per host adapter with zero differences |
| Readiness | 5,995 histories and 63,286 events per path, 605,495 additional steps per host |
| GNU readiness | 9,564 distinct calls, 613 additional host histories and 8,032 inputs |
| Controller | 685 scenarios, 9,262 events, 2,692 routing cases and 140 saved transport records |
| Regression | 788 integration checks, 1,105 bounded focus cases, 291 deferred switch cases and 192 additional queue rotations |
| Desktop | 64 embedded frames, 148 integration frames and 296 LCD/EVF views at each of 320, 420 and 820 px |

## Reproduction

Run at repository root with Python 3.12, Pillow, Node.js, a local
Chrome Headless Shell and the [pinned 3101 inputs and GNU tools](code_space/README.md#reproduction).
The CI client uses a loopback fixture. The command below uses a new
ignored directory for the comparison report. Use the same
[isolated GNU lock replay](ROUND-49.md#reproduction) for the service
matrix.

```sh
focus=research/penf_snap_focus
lab=research/penf_snap_integration
python3 -B docs/focus/pen-f/prototype/replay.py "$focus"
sh "$focus/run_focus_checks.sh" --offline
python3 -B "$lab/verify.py"
python3 -B -S tools/check_snap_counts.py
python3 -B tools/ci_offline.py
python3 -B "$lab/verify.py" --browser "$(command -v chrome-headless-shell)"
python3 -B tools/run_checks.py --native
sh "$focus/run_focus_checks.sh" --compare
python3 -B -S "$focus/menu_trace/fn_entry.py" --compare
python3 -B "$focus/calibration_loading/probe.py" --compare
python3 -B "$lab/test_records.py" --native
mkdir -p "$lab/generated"
run=$(mktemp -d "$lab/generated/check.XXXXXX")
baseline=$(cd "$lab" && python3 -B -c 'from verify import BASELINE; print(BASELINE)')
python3 -B "$lab/verify.py" --native --report "$run/integration.json" &&
  cmp "$run/integration.json" "$baseline"
python3 -B -S "$lab/code_space/probe.py" --compare
python3 -B -S "$lab/code_space/link_layout.py" --compare
python3 -B -S "$lab/code_space/binutils_check.py" --build toolchains/mn103-binutils-build
```

To repeat the negative font check, add U+221E to the requested literals
in memory only. The stock indexes stay unchanged.

```sh
(cd research/penf_snap_integration/code_space && python3 -B -S - <<'PY'
from unittest.mock import patch
import probe
from probe import catalogue

probe.verify_stock()
audit = catalogue.glyphs()
assert audit["infinity_missing_modes"] == list(range(34))
assert not audit["missing"] and not audit["sd_missing"]
with patch.object(catalogue, "DISTANCES", (*catalogue.DISTANCES, "\u221e")):
    try:
        catalogue.glyphs()
    except ValueError as exc:
        missing = {str(i): [0x221E] for i in range(34)}
        assert str(exc).endswith(str(missing))
        print("U+221E missing in all 34 indexes")
    else:
        raise AssertionError("Unexpected coverage for U+221E")
PY
)
```

## Input and result hashes

| Record | SHA-256 |
| --- | --- |
| Main 0100 | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| OSD 0101 | `e06330df45867f192e708254c996f93f622793583dd52a938ac7414e8cbc076e` |
| GNU MN10300 engine | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |
| Stock font inventory and assignment study | `088bb47afc30343aaa9e70914644a71f949b313eb3adbbcfdf11b2149b60c070` |
| Camera model | `7c3aca1369205e3bd21c53c2a591f62be78b84889e420016087f1f91253718af` |
| Fn entry | `b3826b079ebc04c1df4f67dc1a438f6d63ded2a4302b3ee8a25201611e5da03e` |
| Prototype generator | `6029d0e1220bf8f61d9aeaf831007e6ca4958ac676421ba8205ae912a969eab5` |
| LCD and EVF page | `8d90df7d8f4b843288bd78a1eb87c49a83195b100ee1cd9bb63b4da00d32f2c4` |
| Strip page | `b3a896c2a85a1f8cd8064a950814ca99a1cfa55368dd7cf2281177542622af65` |
| Integration | `224351628dc117040072749f717d0c18e6fc184062d1d712aef147a255ccfee9` |
| Lock sequence tests | `46418958b104bb0f79744d6c1fcdb0178aed21599248c083d20f075be85e55f3` |
| Lab tests | `03deabe357b5c13dbb0e309378bac250b2b5030e5d896273baed8785f4bcc2f9` |
| Code space tests | `0679f2f13e254a06dbca21d5f13ff36997fbd848885f42fca9cfde33edd9620c` |
| Space study | `75f917b962594710688e706bfdee4345c69257abcef8ffe7b4ae84b9bee9b716` |
| Linked captures | `d6f96ba40368de0b11fd1fb78d8f5724e1702731f06dab666a1df861516f4556` |

The [tool hashes](code_space/README.md#gnu-binutils-elf-check) identify
the detached build. No device access, physical test or firmware output.
Boot, update, calibration storage and HSL behavior are unchanged.
All seven presets still need optical acceptance on the target lens.

## Proposed index entries

The status and offline plan already include the current report link
and the five mode sequences. The status includes the new margins.
The integration plan now gives the current anomaly count. For the
remaining shared indexes, replace the eleven-test line and add the
following entries.

```md
<!-- research/penf_snap_focus/README.md, replace the code space test count -->
twelve [code space tests](../penf_snap_integration/code_space/test_evidence.py) and

<!-- research/penf_snap_focus/README.md -->
- [Check distance labels and the stock font inventory](../penf_snap_integration/ROUND-50.md#distance-labels)

<!-- research/penf_snap_focus/OFFLINE-PLAN.md and SNAP-FOCUS-STATUS.md -->
| SF-011 | The [distance audit](../penf_snap_integration/ROUND-50.md#distance-labels) covers 14 fragments in 34 stock indexes. INF and the finite distances still need LCD and EVF checks. |

<!-- RESEARCH.md -->
- [PEN-F 3101 distance labels](research/penf_snap_integration/ROUND-50.md) use INF in all 34 menu languages. Exact status and strip fragments cost 116 bytes.

<!-- ROADMAP.md -->
- [x] Check [status and strip labels](research/penf_snap_integration/ROUND-50.md) against all 34 stock indexes and both detached layouts.

<!-- research/penf_snap_integration/PLAN.md -->
## Round fifty digest changes

The [round 50 study](ROUND-50.md) uses INF and budgets the exact status and strip strings. Section 5 has 328 bytes left in BIN and 16 in SD option A. The lock matrix adds 3,072 releases outside photo. Use `verify.BASELINE` for the [current comparison](#reproduce-the-current-report).
```
