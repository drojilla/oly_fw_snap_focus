# PEN-F 3101 zero-deviation profiles and verified engine protection

Olympus PEN-F E122 stock 3.1 build 3101, starting at `045423e`.
This round used synthetic host data, saved evidence and GNU make dry
runs. No simulator build, native replay, firmware output or camera test
was performed. Lens identity, physical focus accuracy and the SD loader
on the camera remain unqualified.

## Stored and effective tolerance

The [analyzer](../penf_snap_focus/analyze_focus_measurements.py) passes
two synthetic near and two far samples of 1200 pulses at 2 m to
[`qualify()`](../penf_snap_focus/snap_focus_calibration.py). The median
is 1200 and the maximum absolute deviation is zero. The round 52 writer
rejected that result even though the reader accepted the same pair.

The [generator](../penf_snap_focus/calibration_loading/make_sd_profile.py)
now accepts integer pulses in 1..65535 and stored tolerances in 0..65535
when both interval endpoints fit in 0..65535. JSON `null` still reserves
`(0, 0)` for absence. The [end-to-end test](../penf_snap_focus/calibration_loading/test_profiles.py)
passes the candidate through the reviewed JSON format, the CLI, the v4
reader and the mount. The second fixture identity selects only the 2 m
slot, mask `0x08`. The output includes this line.

```text
2000 pulse=1200 stored_tolerance=0 effective_tolerance=1
```

The 60-byte file and the mounted row preserve zero. With a caller limit
of four, the [model](../penf_snap_focus/snap_focus_model.py) prepares
a target at 1200 with a one-pulse tolerance. The preview assumes no
tighter request. A caller can narrow a larger deviation according to
[round 47](ROUND-47.md#effective-pulse-limit). The minimum supplies no
evidence of optical repeatability.

The tests cover all 127 nonempty masks and round-trip five complete
valid files from the [independent fixtures](../penf_snap_focus/calibration_loading/file_cases.py).
These include a missing mount key and a filtered record. A different
mounted lens or an independent minimum distance can still prevent use.
Malformed records elsewhere in the directory still block generation.

A separate boundary sweep compared writer and reader for every 16-bit
pulse at zero tolerance, the largest in-range tolerance, the next value
and 65535. After removing duplicate pairs, all 262,142 decisions agreed.
There were 131,069 present rows, one absent slot and 131,072 invalid
windows. Run this from the repository root.

```sh
(cd research/penf_snap_focus/calibration_loading && python3 -B -S - <<'PY'
from collections import Counter
from hashlib import sha256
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
        present = slots is not sd.wire.REJECTED and slots[0] == pair
        try:
            sd.validate_row(sd.Calibration(key.hex(), 300, pulse, tol))
            accepted = True
        except ValueError:
            accepted = False
        assert accepted == present, pair
        counts["row" if present else "absent" if pair == (0, 0) else "invalid"] += 1
print(counts.total(), counts)
example = f.fixture(f.record(key, (*f.absent[:3], (1200, 0), *f.absent[4:])))
print(len(example), sha256(example).hexdigest())
PY
)
```

## GNU make and installation

In the pinned source, `sim/common/local.mk` lines 140–160 give
`%/modules.c` an implicit dependency on `%/stamp-modules`. Its recipe
scans source text and can replace the registry via `move-if-change`.
`sim/mn10300/local.mk` adds order-only prerequisites for generated files
and makes `modules.o` depend on `modules.c`. The configured round 53
`sim/Makefile` retains both rules at lines 4934–4954 and 5634–5639.

An existing stamp older than the Makefile can trigger another scan
during the harness link even with `-W mn10300/modules.c`. The scan
produced an empty registry during the [round 53 build](ROUND-53.md#clean-build).
The [builder](../../tools/build_mn103_emulator.py) gives the registry an
explicit empty recipe during the harness step. This suppresses the
implicit scan while retaining the order-only prerequisites. On GNU make
3.81 the following dry run prints `SCAN` and `COMPILE` for the original
rules and only `COMPILE` for the guarded rules.

```sh
python3 -B -S - <<'PY'
from pathlib import Path
import os, subprocess, tempfile
with tempfile.TemporaryDirectory(dir=".") as tmp:
    sim = Path(tmp)
    (sim / "mn10300").mkdir()
    (sim / "Makefile").write_text("""%/modules.c: %/stamp-modules ; @true
%/stamp-modules: Makefile ; @echo SCAN
mn10300/modules.c: | mn10300/stamp-igen
mn10300/modules.o: mn10300/modules.c ; @echo COMPILE
""")
    for path, time in (("mn10300/stamp-igen", 10), ("mn10300/stamp-modules", 10),
                       ("Makefile", 20), ("mn10300/modules.c", 30)):
        (sim / path).touch()
        os.utime(sim / path, (time, time))
    for rule in ("", "mn10300/modules.c: ;"):
        (sim / "harness.mk").write_text(rule + "\n")
        command = ["make", "-n", "-f", "Makefile", "-f", "harness.mk",
                   "-W", "mn10300/modules.c", "mn10300/modules.o"]
        print(subprocess.check_output(command, cwd=sim, text=True).splitlines())
PY
```

The [documented command](../../docs/tooling/EMULATOR.md#build) selects
`toolchains/mn103-gnu-rebuild`. The CLI checks the destination before
source preparation and again just before replacement. A matching
[verified engine hash](../penf_snap_focus/penf-build-verified.json)
requires the full `--overwrite-verified` option. The linker writes to
a temporary directory within the selected build tree. A changed
`modules.c` discards the candidate even with the override. The builder
renames the checked candidate and its manifest separately. Use one
writer per build directory. Real host binary reproducibility remains open.

## Evidence and verification

The [layout report](code_space/lens_layouts.json) pins the generator
source. Recomputing all eight layouts offline changed only that source
hash. The four table hashes, every section hash, margins and the seven
previously recorded GNU instruction counts remain identical. The
[BIN preview](../penf_snap_focus/calibration_loading/lens_table.py)
pins the updated report. The integration record and native probes are
unchanged.

| File or fixture | SHA-256 |
| --- | --- |
| Synthetic 2 m file | `c79ec141b06bb211b1539644d616b870eacb362d765ae1920f03d4a08c9a3766` |
| SD generator | `c8b390165116ccd17b5e8b86cc1ead3e04f493badb9f3011ab63c6df9cd0115d` |
| Lens layouts | `8930a629e1cc9e0f9621ba7b0dfc83a9b94ccee9d1500d8ed36801cfaa817526` |
| BIN preview | `57ca8dd5c94777aea646fb67bddc9222476a7d948a7c085dcbd263b216b37038` |
| [Integration](integration-r50.json) | `224351628dc117040072749f717d0c18e6fc184062d1d712aef147a255ccfee9` |
| Builder | `96ace53178764ccab78181a52b6bbfc87672283b641469f309c50e04a0f9e692` |
| GNU `sim/common/local.mk` | `46e8bb9689d3065c88a7a5a73c928131d5b6df088dd1bab2d77cc850df446d29` |
| GNU `sim/mn10300/local.mk` | `33150c2e9472f96a836d9937a9203c3e44f67d22e9a54eedcde6540ea0554745` |
| Registry pin | `027e6d534c7051610cb19059a26daa5102ed2cd3c0baf75eb3a139aadf84ad9d` |
| Engine pin | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |

Run from the repository root with the [offline prerequisites](../../docs/tooling/OFFLINE_CHECKS.md).
The [builder tests](../../tests/test_build_mn103_emulator.py) use temporary
files and simulated commands. The layout diff should show one source hash.

```sh
focus=research/penf_snap_focus
lab=research/penf_snap_integration
python3 -B -S tests/test_build_mn103_emulator.py -v
python3 -B tools/ci_offline.py calibration_loading
python3 -B tools/ci_offline.py code_space
git diff 045423e -- "$lab/code_space/lens_layouts.json"
sh "$focus/run_focus_checks.sh" --offline
python3 -B "$lab/verify.py"
python3 -B -S tools/check_snap_counts.py
python3 -B tools/ci_offline.py
# Optional local layout check with Chrome Headless Shell on PATH
python3 -B "$lab/verify.py" --browser "$(command -v chrome-headless-shell)"
```

All 22 offline workflow steps passed, including the published counts
and local link checks. Counting repeated suites, the test runners
reported 842 passes and one skip. The browser check ran separately.

| Check | Coverage |
| --- | --- |
| Upstream | 63 default tests |
| Tooling | 8 CI tests and 10 builder tests |
| Calibration loading | 17 evidence tests and 18 profile and table tests |
| Code space | 12 evidence tests and 3 layout tests |
| Focus | 312 main tests and 56 supplementary checks |
| Integration | 259 passed, one GNU readiness test skipped |
| Model | 685 scenarios, 9,262 events, 148 frames and 296 LCD/EVF views |
| Chromium | 296 views at each of 320, 420 and 820 px |
| Host adapters | 77,336 histories and 332,600 steps each, zero differences |

## Proposed index entries

```md
<!-- research/penf_snap_focus/README.md, replace the loading and code space count lines -->
17 [loading tests](calibration_loading/test_evidence.py) and 18 [profile and table tests](calibration_loading/test_profiles.py),
12 [code space tests](../penf_snap_integration/code_space/test_evidence.py), three [lens layout tests](../penf_snap_integration/code_space/test_lens_layouts.py) and

<!-- research/penf_snap_focus/OFFLINE-PLAN.md and SNAP-FOCUS-STATUS.md -->
| SF-009 | [Round 54](../penf_snap_integration/ROUND-54.md) preserves zero deviation on SD and checks the one-pulse minimum in the host model. |

<!-- RESEARCH.md -->
- [PEN-F 3101 profile and simulator checks](research/penf_snap_integration/ROUND-54.md) cover zero-deviation rows and protection of the verified GNU engine.

<!-- ROADMAP.md -->
- [x] Check [zero-deviation SD profiles and engine replacement](research/penf_snap_integration/ROUND-54.md) offline.

<!-- research/penf_snap_integration/README.md and PLAN.md -->
- [Round 54](ROUND-54.md) preserves zero-deviation SD rows and checks the module registry before replacing a host engine.
```
