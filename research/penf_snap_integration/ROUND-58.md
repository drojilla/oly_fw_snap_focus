# PEN-F 3101 effective pulse windows and phase 4 parser checks

Olympus PEN-F E122 stock 3.1 build 3101, starting at `76d374a`.
The host now checks the entire pulse window before accepting a profile.
All rows and identities used here are synthetic. No camera access,
firmware output, installation or changes to HSL, boot, update or
camera calibration storage. No preset has optical acceptance.

## Profile eligibility

[Round 54](ROUND-54.md#stored-and-effective-tolerance) allowed zero
measured deviation. The old writer and selector validated the stored
interval, so `(65535, 0)` passed even though the one-pulse minimum
would take the upper endpoint to 65536. The host mount checked the
two fields individually, allowing both extremes in explicit rows.

The [shared predicate](../penf_snap_focus/snap_focus_calibration.py)
uses the same effective tolerance as A3 without a tighter request.
For a present row, `radius = max(MIN_TOLERANCE, stored)`.
Require `radius <= pulse <= 65535 - radius`. This form avoids computing
an overflowing sum. Keep the original measured deviation in the file
and the mounted row. Apply a valid caller limit only after acceptance.

| Pulse | Stored | Effective window | Explicit row | Wire v4 slot |
| ---: | ---: | --- | --- | --- |
| 0 | 0 | −1..1 if present | Reject | Absent |
| 1 | 0 | 0..2 | Accept | Present |
| 65534 | 0 | 65533..65535 | Accept | Present |
| 65535 | 0 | 65534..65536 | Reject | Veto matching record |

**The v4 absence marker is unambiguous on the wire.** JSON `null`
encodes `(0, 0)`. The [selector](../penf_snap_focus/calibration_loading/calibration_file.py)
turns it into `None` before applying the floor. No presence bit exists
to distinguish an intended zero target. Rejecting that marker as damage
would invalidate every sparse file. The strict import tool rejects a
record with no usable rows. At runtime a valid empty SD profile still
allows BIN fallback. A zero pulse with positive deviation is malformed.

The [loading tests](../penf_snap_focus/calibration_loading/test_evidence.py)
check all seven slot positions, including damage below the lens minimum.
The [CLI tests](../penf_snap_focus/calibration_loading/test_profiles.py)
use independently packed files with correct CRCs, explicit BIN JSON and
a round trip through SD generation, selection, BIN import and A3 preparation.
The two usable rows retain zero and display the ranges above.

## Audit

| Path | Finding |
| --- | --- |
| [SD writer and full import](../penf_snap_focus/calibration_loading/make_sd_profile.py) | Check present rows before packing. Remount all identities before writing. A malformed row in any record blocks import. |
| [Wire selector](../penf_snap_focus/calibration_loading/calibration_file.py) | Check every present slot of the matching record before filtering. A malformed matching row vetoes BIN. |
| [Explicit rows](../penf_snap_focus/snap_focus_calibration.py) | Apply the same rule to SD and BIN. Reject a damaged SD record. Ignore an invalid BIN row before counting valid duplicates. |
| [BIN preview](../penf_snap_focus/calibration_loading/lens_table.py) | Both SD import and revalidation of JSON delegate to the shared SD tools. Only the layout report pin changes here. |
| [Session](../penf_snap_focus/snap_focus_session.py) and [virtual body](body.py) | Both select from the validated mount. The console's synthetic JSON also passes through this mount. |
| [Measurement audit](../penf_snap_focus/focus_audit.py) and [replay](../penf_snap_focus/focus_replay.py) | Diagnostic comparisons already use the effective limit. The audit clips the observable range. Measurement candidates still require a separate profile eligibility check. |
| [Python target](../penf_snap_focus/snap_focus_model.py) and [GNU START](native_controller.py) | Raw transport tests deliberately supply the full u16 range independently of profile eligibility. Direct `prepare_a3` calls can construct boundary targets without mounting a profile. Python compares absolute differences. GNU applies the floor and compares two 32-bit sums needing at most 17 bits. Neither wraps at 65536. |
| [Compact copies](code_space/compact.py) and [prototypes](../../docs/focus/pen-f/SNAP_FLOW.md) | The copies reuse the controller comparison. Both pages simulate profile outcomes. Neither parses SD pairs. The embedded replay pins the changed calibration source. |

The isolated controller receives prepared fields. A native SD reader
remains [open](CONTROLLER.md#native-sd-reader). Future implementations
must check eligibility before any 16-bit endpoint arithmetic.

## Reproduce the boundary checks

The [round 54 sweep](ROUND-54.md#stored-and-effective-tolerance) now
has an independent expectation and also checks explicit SD and BIN.
It samples every nominal pulse at zero, its maximum symmetric radius,
the next value and 65535, removing duplicates. Of **262,142 pairs**,
131,068 are present, one is absent and 131,073 are invalid. The only
change in wire decisions is `(65535, 0)`.

```sh
(cd research/penf_snap_focus/calibration_loading && python3 -B -S - <<'PY'
from collections import Counter
import file_cases as f
import make_sd_profile as sd
counts = Counter()
key = f.IDS[1]
for pulse in range(65536):
    edge = min(pulse, 65535 - pulse)
    for tol in {0, edge, edge + 1, 65535}:
        pair = pulse, tol
        data = f.fixture(f.record(key, (pair, *f.absent[1:])))
        slots = sd.wire.select(data, key, firmware_ids=frozenset())
        fits = 1 <= pulse <= 65534 and tol <= edge
        row = sd.Calibration(key.hex(), 300, pulse, tol)
        try:
            sd.validate_row(row)
            accepted = True
        except ValueError:
            accepted = False
        assert accepted == fits, pair
        if fits or pair == (0, 0):
            assert slots == (pair if fits else None,) + (None,) * 6, pair
        else:
            assert slots is sd.wire.REJECTED, pair
        for source in ("SD", "BIN"):
            explicit = sd.LensProfile(key.hex(), (row,), source=source)
            result = sd.mount_profile(key.hex(), (explicit,))
            assert result == ((source, {300: row}) if fits else (None, {})), pair
        counts["row" if fits else "absent" if pair == (0, 0) else "invalid"] += 1
print(counts.total(), counts)
PY
)
```

The following **32 raw START histories** compare Python with GNU on
synthetic inputs, including the two extremes excluded from profiles.
Both paths retain a radius of one. No opposite endpoint can confirm.

```sh
(cd research/penf_snap_integration && python3 -B -S - <<'PY'
from verify import verify_engine
from traces import mounted, ready_path
verify_engine()
for target in (0, 1, 65534, 65535):
    for pulse in (0, 1, 2, 3, 65532, 65533, 65534, 65535):
        tr = mounted(native=True)
        tr.begin(target=target, tolerance=0)
        ready_path(tr, pulse)
        assert tr.state.tolerance == 1
        tr.finish("ready" if abs(pulse - target) <= 1 else "out_of_tolerance")
print("32 raw START histories matched.")
PY
)
```

## Physical checklist review and bounded native execution

[Phase 2](../penf_snap_focus/physical/PHASE2-SHELL-OPEN-CLOSE.md)
requires zero client application bytes, including automatic Telnet
negotiation. Stock IAC handling is unknown. [Phase 3](../penf_snap_focus/physical/TEST-PLAN.md#phase-3--characterize-the-stock-queries-separately)
rechecks the session lens's own manual reference. The 17 mm phase 0
series cannot supply the Lumix reference.

The [four additional cases](../penf_snap_focus/phase4-arguments.json)
reuse the [stock parser and conversion](../penf_snap_focus/SF-006.md#lens-focus-diagnostic-arguments)
under GNU MN10300 with synthetic arguments and stack. At CPU base
`0x60021020`, argument handling starts at `0x60166ab1` and stops at
allocator entry `0x6017e4dc`. A separate conversion runs from
`0x6017bcc1` to `0x6017bce0`. The [test](../penf_snap_focus/test_probe_controls.py)
matches each literal to the phase 4 table and the ordered input hashes
to the first two stages of both B0 and B1 preset runs. These are four
additional records for existing windows. No command delivery, bus
traffic, lens motion or safe travel is established.

| Selector | Token | Parsed mm | A3 field |
| --- | --- | ---: | --- |
| `0003` | `000003E8` | 1000 | `00C8` |
| `0003` | `00000BB8` | 3000 | `0258` |
| `0003` | `000001F4` | 500 | `0064` |
| `0003` | `00001388` | 5000 | `03E8` |

## Verification and provenance

The [integration manifest](integration-r58.json) differs from
[round 50](integration-r50.json) in five offline fields. Three source
hashes changed for calibration, preview and the manifest selector.
The UI blob and hash changed because the embedded replay records the
calibration source. Replacing that one digest reproduces the new page
exactly. All 64 embedded frames and both label sets are unchanged.

The GNU and stock sections came from `verify.run(native=True)` after
the mount fix. Both matched round 50. After refreshing the UI and
manifest references, the offline run reproduced every behavioral result.
The three rendered page hashes also matched using the refreshed source.
The [space study](code_space/evidence.json), [linked sections](code_space/linked.json)
and [lens layouts](code_space/lens_layouts.json) changed only in input
and source hashes. Each reproduced byte for byte with GNU. The
2,526-byte controller, section sizes and margins are unchanged.

The earlier [adapter fixture](test_body.py) treated `(0, 3)` and
`(65535, 0)` as usable. It now keeps those invalid controls and uses
`(3, 3)` and `(65534, 0)` for the two available slots. A separate Fn1
test exercises the four boundary rows from each source on both adapters.

All 22 offline CI steps passed. Counting repeated suites, 848 tests
passed and one GNU readiness test skipped. That test passed separately
with the pinned GNU engine. Published counts matched discovery.
The link check covered 3,068 links and 1,233 fragments in 118 Markdown files.

| Check | Result |
| --- | --- |
| Focus | 313 main tests and 56 supplementary checks passed |
| Calibration and sizing | 18 loading, 20 profile and table, 12 code space and three layout tests passed |
| Offline integration | 262 discovered, 261 passed and the GNU readiness test skipped |
| Host adapters | 77,336 histories and 332,600 steps per adapter with zero differences |
| GNU readiness | 22 tests passed, including 9,564 distinct calls and 613 body histories with 8,032 host inputs |
| Controller | 685 scenarios, 9,262 events, 2,692 routing cases and 140 recorded transport inputs |
| Display | 148 frames and 296 LCD/EVF views. Chromium checked all 296 at each of 320, 420 and 820 px |
| Stock comparisons | 788 integration regressions, 1,105 main focus cases, four additional parser cases, 291 deferred switch cases and 192 additional queue rotations |

| Input or report | SHA-256 |
| --- | --- |
| Stock container, manifest provenance | `77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c` |
| Main 0100 | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| GNU MN10300 engine | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |
| Calibration model | `de98d84b56b07f3561e1c7b2bb3291c75319a48181e409b469506970e7c47706` |
| SD generator | `cabdea6c72a2428733d7a9457e836124fae112ab50748ed565ba2e282b5c99aa` |
| SD selector | `1444f6cfaa648d5c8a72d47bde652ce606840040edfee5ad8b295cffc73f9b37` |
| BIN preview | `cfd258bb63ee3d7c806b7f0e9e674e5bcc46cc9eeff237336198340f63cb44a8` |
| Original focus report | `f74917ec3fc8f46f9e80382ef20e7250a84fda04882b5994169cf22ef48ae79c` |
| Phase 4 supplement | `51df4a2935d4cb863521968524f5dca5050a2d522d14a9027f28bfe2c3c4da02` |
| Integration | `002f0908ea519ed3eb1ba30ee85d8bdc6bdae8ef882e8e2ec6fa13d5f3527ab4` |
| Space study | `37f4cb473ff9f5bc6c0b111b8935eec5aa0e0a370802ecd0ef1b596c94be9a8d` |
| Linked sections | `0bb010c2dac1c8b0010be5c562fa1ede04b294482379e7cfa4311b3085b73973` |
| Lens layouts | `2b1848f9063888e330596671dabb232b84f5d38fe8e3a63534e8b5958e31d6a8` |

### Reproduction

From the repository root with the [local prerequisites](../../docs/tooling/OFFLINE_CHECKS.md),
run the offline suites first. The remaining commands need the
[pinned native inputs](code_space/README.md#reproduction) or a local
Chrome Headless Shell. The last command combines discovery with the
native comparison.

```sh
focus=research/penf_snap_focus
lab=research/penf_snap_integration
python3 -B docs/focus/pen-f/prototype/replay.py "$focus"
sh "$focus/run_focus_checks.sh" --offline
python3 -B "$lab/verify.py"
python3 -B -S tools/check_snap_counts.py
python3 -B tools/ci_offline.py
sh "$focus/run_focus_checks.sh" --compare
python3 -B "$focus/calibration_loading/probe.py" --compare
python3 -B "$lab/test_records.py" --native
python3 -B "$lab/test_readiness.py" --native
python3 -B -S "$lab/code_space/probe.py" --compare
python3 -B -S "$lab/code_space/link_layout.py" --compare
python3 -B -S "$lab/code_space/lens_layouts.py" --compare
python3 -B -S "$lab/code_space/binutils_check.py" --build toolchains/mn103-binutils-build
python3 -B "$lab/verify.py" --browser "$(command -v chrome-headless-shell)"
python3 -B "$lab/verify.py" --native
```
