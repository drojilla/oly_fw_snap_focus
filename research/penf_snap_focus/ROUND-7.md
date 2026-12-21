# Round seven review for PEN-F E122 3.1 build 3101

This review starts at `a73dfc5966af823eb6aa8be45f38ceab51afef44`.
The [digest log](../penf_snap_integration/PLAN.md#round-seven-evidence)
records changes to the saved evidence. The [group index](SF-010.md#saved-result-index)
maps every main probe family to its evidence. All observations below come
from source inspection, synthetic model tests or bounded GNU MN10300
execution. No camera, lens, update operation or firmware output was involved.

## Input order and local files

With an attachment at 1 and a clear level at 2, the old adapter gave an
unsequenced notice the next real ID, 3. The first new tests observed clocks
of 3 instead of 2. A real clear or press at 3 was then discarded. The
session and virtual body now disarm without advancing either input counter.
The raw protocol uses SWITCH sequence 0 with unknown level 2 for this case.
The reference and isolated controller accept it only for the current
mount. Neither controller sequence advances. An active selection is
withdrawn, and a menu draft in the virtual body is closed.

The [ordering matrix](../penf_snap_integration/interruption_order.py) retains
all 726 original traces. Eleven new placements withdraw clearance. In
two more cases a real press at 3 reaches Unavailable or a real clear at 3
allows a press at 5 to start focusing. The combined 739 cases contain
9,590 raw events. All 78 Ready outcomes retain the existing stop rule.
Tests also cover a missing ID, zero, a negative, a boolean, a float, a
string, an integer beyond the 32-bit range and a foreign session.

Only the root `analysis/penf_3.1` input is ignored under `analysis/`.
The eight tracked reference files stay visible to Git. The same read-only
`git status --porcelain --ignored analysis/` command reported the input
directory as ignored in the main checkout and its symlink as ignored in
this worktree. The root `toolchains` symlink and `artifacts/` output
directory are ignored. A hypothetical `analysis/new-reference.json` is
visible under the new rules.

## Audit dispositions

| Finding | Evidence and limits |
| --- | --- |
| F01, F02 | The [orphan-release check](#orphan-releases) covers Fn1 and Fn2 after sleep and restart without an intervening press. F01 remains open at the stock photo consumer. The separate `research/focus-engine-fn-release` branch investigates that path. |
| F03, F07 | [SF-005](SF-005.md) separates static registration and diagnostic links, the producer at `0x602ee9bf` and the post-receive consumer at `0x6015b706`. No 16-byte message crosses the gap. A pending switch history ends at the first worker decision. |
| F04, F26 | One signed halfword comparison now governs short, callback, transport and integration predictions. Both directions of `0x7fff` versus `0x8000` publish, `0xffff` versus 0 stays quiet and `0xfffe` versus 0 publishes. The gate input and subsequent selected level are captured. |
| F05 | Both D1 selectors use the opposite initial AF halfword. The AF update consumes the measured level. Eight matched pairs keep producer and fixed worker inputs identical while changing only the pointed-to value, with four separate pending controls. |
| F06 | The [supplement](deferred_switches/README.md) checks returns, MF addresses and an independent formula for every rotation. A second pass uses distinct slot markers across 192 rotations. Its six hashes are separate from the original 291 cases. |
| F08–F10 | [SF-006](SF-006.md) identifies the four-argument entry, allocator stop, separate conversion and submission windows. Nine argument cases include digit limits and partial tokens. The first request word is precharged. The six-token path, original dispatcher and intervening services remain static or omitted. |
| F11 | The probe captures status at `0x60172799` and verifies the requested number of errors before accepting a retry history. |
| F12 | [SF-007](SF-007.md) distinguishes preloaded `d2` from the 32 isolated conversions. Arithmetic assumes the captured `d2` and `d3` survive an omitted service. The real unmapped write ends the IRQ run. The separate `0x1002` cases follow the setter and measure 0, 1, 0, 1 for flags 0, 1, 128, 129. |
| F13, F14 | The D1 map distinguishes static links, omitted services and observed outputs. The six field checks verify diagnostic pointers and map only the claimed byte or word range. Allocator reuse and the timing of the D1 request remain open. |
| F15, F16 | Each of 100 and 102 pulses is replayed with identical old and offered bytes, a full or omitted copy and both stop conditions. Only a full copy after an independent stop qualifies. The 23 histories check 2000 mm at all 92 updates and at the initial observation. |
| F17 | Queue schedules reuse earlier fragments. [SF-007](SF-007.md) describes the captured pending record, relocated objects, supplied registers and omitted calls. The schedules do not establish continuous hardware transfers. |
| F18, F19 | Timer checks require the cancellation result and the exhaustion diagnostic. Local dispatch requires both mapped table regions. Standalone and remote callbacks with unmapped tables give no preservation evidence. |
| F20, F21 | [SF-008](SF-008.md) distinguishes two invalid reply words with retained pulses from two slots overwritten in RAM. Both controls return zero. All 32 combinations of high nibble and low code at state 2 follow the 12-bit mask. |
| F22 | Each caller receives only one possible context pointer. Two additional substitutions on the eleventh wait distinguish the saved marker from the current descriptor. |
| F23, F24 | The harness seeds each live status cell, checks full waiting stacks and counts signal, registration and return boundaries. All 48 notification combinations stop before the kernel calls. Scheduling and signal effects remain modeled. |
| F25 | Calibration, deadlines, request identity, copy and stop policy are model choices. No result establishes motor behavior or optical focus. |
| F27 | Shared checks require the expected stop reason and a common engine. Generic hardware traps check width and both PCs. Each D1 receive disposition has a specific PC. |
| F28 | Selectors 6 and 5 stop at `0x60b96eeb` and `0x60b96f12`. Four Live View controls require the same 24 distinct pointers and field names in order, starting at `0x60f80052`. The report stores a digest of compact JSON pairs. No physical overlay was rendered. |
| F29 | The [coverage audit](audit_focus_windows.py) requires the full supplement, verifies the image and engine and measures the intervals outside both selected lists. The general runner retains its optional core-only mode. |
| F30 | Explicit markers distinguish zero writes, retained gate inputs, untouched channels, null pointer binding, reply bytes and copied counts. Equal input and output values alone establish preservation, without identifying a store instruction. |
| F31 | [SF-010](SF-010.md#saved-result-index) gives all 125 keys, their counts and the differential controls. |

## Orphan releases

The press at 5 belongs to the virtual body. After sleep or restart the
release at 6 passes through for both keys without another press. It
generates no controller event. The host routes the key even when GNU
executes the isolated controller. This check ends before the stock photo
consumer and cannot establish whether a physical assigned action follows.
The existing release-after-restart test also contains a new press, so it
covers a different order.

```sh
(cd research/penf_snap_integration && python3 -B - <<'PY'
from itertools import product
from test_body import FN1, FN2, RELEASE, fixture

for native, raw, restart in product((False, True), (FN1, FN2), (False, True)):
    body = fixture(native)
    assert body.route(raw, sequence=5)
    if restart:
        body.restart()
    else:
        body.enter("sleep")
        body.enter("photo")
    before = len(body.trace.history)
    assert not body.route(raw + RELEASE, sequence=6)
    assert len(body.trace.history) == before and not body.active
PY
)
```

## Coverage of requested ranges

The [coverage audit](audit_focus_windows.py) reruns both native suites,
including the marked rotations, and requires exact agreement with the saved
reports. It collects each returned `image_region` range, merges overlaps
and adjacent intervals and subtracts the applicable preimage lists.
Every range is half-open and uses CPU addresses.

| Suite | Selected windows | Unique bytes requested | Bytes outside selection | Disjoint gaps |
| --- | ---: | ---: | ---: | ---: |
| Main | 130 | 27,718 | 2,639 | 49 |
| Deferred switches | 130 main and 15 supplemental | 7,654 | 978 | 22 |

All 978 supplemental bytes outside the selection also occur among the
2,639 main bytes. The two counts overlap completely on that subset.
The entire image is still checked by SHA-256. Mapping a range may expose
data or unexecuted instructions. This audit excludes direct image reads
outside `image_region`. It cannot establish instruction coverage or
authorize a patch. The command below prints the individual ranges as
JSON. Its UTF-8 output, including the final newline, has SHA-256
`58c69a2a05c218cfb58b74ccc9c4d0da77244650cae04167ba0cf17668aadc47`.

## Reproduce

Use Python 3.12 with Pillow, Node.js and the exact local image and GNU
engine from [the reproduction guide](../../REPRODUCING.md). The first
two suites can run without stock inputs. Run these commands from the
repository root with the assertions enabled.

```sh
set -eu
f=research/penf_snap_focus
for input in probe.py evidence.json test_evidence.py
do
    test -f "$f/deferred_switches/$input"
done
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B research/penf_snap_integration/verify.py
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B research/penf_snap_integration/verify.py --native
python3 -B research/penf_snap_integration/test_records.py --native -v
python3 -B tools/run_checks.py --native
python3 -B -S research/penf_snap_focus/audit_focus_windows.py
git status --porcelain --ignored analysis/
git check-ignore --no-index analysis/penf_3.1 toolchains artifacts/example.html
if git check-ignore --no-index analysis/new-reference.json
then
    exit 1
fi
```

The main suite runs 254 tests with Pillow. The supplement has 11 tests.
Native comparison covers 1,105 main and 291 supplemental cases plus 192
marked repetitions. Integration runs 87 tests, 435 scenarios with 5,256
events and 115 frames with 230 LCD/EVF views. The pinned inputs are
the decoded main payload `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4`
and GNU engine `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267`.
The additional five record tests replay 140 saved transport rows on GNU.
The repository's separate native configuration runs 87 tests.

## Proposed index updates

These replacements are for the coordinator. The shared indexes remain
unchanged here, apart from the requested digest log in the integration plan.

### `research/penf_snap_focus/SNAP-FOCUS-STATUS.md`

Replace the SF-010 row and the sentence about ordering.

```md
| SF-010 | [Offline validation](SF-010.md) passed 254 main and 11 supplemental tests. The 1,105 main and 291 supplemental cases matched byte for byte. The runner also checked 192 marked queue rotations and 130 plus 15 selected window hashes. |
The [739 ordering cases](../penf_snap_integration/CONTROLLER.md#interruption-ordering) include withdrawal without consuming a real switch or key sequence.
```

### `research/penf_snap_focus/OFFLINE-PLAN.md`

Replace the report comparison sentence, the supplemental SF-010 row,
the SF-008 and SF-009 comparison row and the two later SF-010 rows.

```md
The runner compares 291 deferred switch cases separately from the 1,105 main cases and checks 192 marked queue rotations.
| SF-010 | Pin supplemental observations, replay without firmware and compare native output | 11 tests passed, 15 windows verified and all 291 supplemental cases reproduced byte for byte. |
| SF-008 and SF-009 | The [controller comparison](../penf_snap_integration/CONTROLLER.md#differential-evidence) covers 435 scenarios. The [ordering matrix](../penf_snap_integration/CONTROLLER.md#interruption-ordering) checks 739 cases including the next real clear and press after a missing switch sequence. |
| SF-010 | The isolated and upstream suites passed. All 1,105 native cases reproduced byte for byte. |
| SF-010 | Compare saved evidence and pinned windows | [254 main tests and 11 supplemental tests](SF-010.md) passed with 130 main and 15 supplementary window hashes. |
```

### `research/penf_snap_focus/README.md`

Replace the two count summaries in the reproduction sections.

```md
The focus runner covers 254 main tests and 11 [deferred switch checks](deferred_switches/README.md). Without Pillow, 37 image tests are skipped.
The runner checks [130 selected windows](focus-preimages.json) and compares [1,105 main cases](focus-native-results.json) and [291 supplemental cases](deferred_switches/evidence.json) byte for byte. It also checks 192 additional marked queue rotations.
```

### `RESEARCH.md`

```md
[Round seven](research/penf_snap_focus/ROUND-7.md) isolates signed ring comparisons, AF level delivery, masked stop codes and actual copy counts. An unordered switch notice revokes clearance without consuming the next input ID.
```

### `ROADMAP.md`

```md
- [x] Verify [round seven offline controls](research/penf_snap_focus/ROUND-7.md) and preserve the separate SF-012 physical acceptance gate.
```

### `research/penf_snap_integration/COEXISTENCE.md`

Replace the sentence about the ordering count when integrating the coexistence work.

```md
The [739 interruption cases](CONTROLLER.md#interruption-ordering) include early and late deliveries, idle loss of clearance and recovery after an unsequenced notice.
```
