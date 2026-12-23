# PEN-F 3101 GNU simulator build and two-lens plan

Starting point `25e3176`, Olympus PEN-F E122 stock 3.1 build 3101.
**The regenerated module registry matches the verified build byte for
byte. The new host executable has a different SHA-256.** The
[research pins](../penf_snap_focus/penf-build-verified.json) remain in
force. No firmware was generated and no camera tests were performed.

## Clean build

The local binutils-gdb source for revision
`87ffb882e0f4d73401a0746177ffabb8e8bbe4ac` passed the
[builder's Git tree check](../../tools/build_mn103_emulator.py) before
preparation and again after the build. Both checks returned
`059d50a3cc76bd13dc10f21023863674e6da515c`.
This check identifies the extracted contents. No archive was downloaded
or assumed. The configuration, wrapper, preparation script, strict patch
and both patched source hashes match the verified build.

On Darwin arm64, GNU make 3.81 produced an empty installer array on a
clean `make -j2 all-sim MAKEINFO=true`. The library already defined
`sim_install_engine`, `sim_install_profile` and `sim_install_trace`.
The [builder](../../docs/tooling/EMULATOR.md#simulator-modules-and-executable-identity)
read the link inputs from make and scanned these five static archives
with the host `nm -g`, relative to the build's `sim` directory.

- `mn10300/libsim.a`
- `../bfd/.libs/libbfd.a`
- `../opcodes/.libs/libopcodes.a`
- `../libiberty/libiberty.a`
- `../gnulib/import/libgnu.a`

The corrected build recompiled `modules.o`, recreated `libsim.a` and
linked `penf-mn103`. A second pass found the same definitions, ignored
the undefined references from `modules.o` and left the executable
unchanged. The [recorded symbol fixture](../../tests/test_build_mn103_emulator.py)
also checks both symbol spellings, ordering, duplicates, missing and
extra definitions. The generated manifest records the adjustment,
archive paths, module names and hashes.

| Artifact | SHA-256 |
| --- | --- |
| Empty GNU `modules.c` | `d499b8b98666e80c02582730b0caa5f965f94339dfee470f3c6516ffc10e10cf` |
| Regenerated and verified `modules.c` | `027e6d534c7051610cb19059a26daa5102ed2cd3c0baf75eb3a139aadf84ad9d` |
| Verified `penf-mn103` | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |
| Fresh `penf-mn103` | `5b787796229fb503829f363c4c14b12bdfc6e47a3673564ed6181b0de5db0736` |
| Builder at `a34ef7a` | `bfec1ab46f751752abc5182ebc8fd8c86167a6ef74badc4ff2e81d0bfdd18605` |
| Local `penf-build.json` after the second pass | `70da7e79d91fd380f71dc871bfd6e11f02d9dde6ae9ae8560ad6cd236c330fdd` |
| Strict patch | `26283b057b03549c3073e4066187ab76b5c7d72bd8018adad810af6d70f88738` |
| Stock 3101 main | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| [Integration record](integration-r50.json) | `224351628dc117040072749f717d0c18e6fc184062d1d712aef147a255ccfee9` |
| [Lens layouts](code_space/lens_layouts.json) | `cdcf4cc352f93e3455f0cbc2934ffbca506ec173011ad9da0a8eccf1bec367ad` |

### Why the executable differs

These are observations from the two arm64 Mach-O files. Both contain
the three installer definitions. The new build used Apple Clang 21.0.0.
The exact original compiler invocation is unknown.

| Observation | Verified engine | Fresh engine |
| --- | ---: | ---: |
| Minimum macOS version | 26.0 | 27.2 |
| SDK | 26.5 | 27.3 |
| Linker version in `LC_BUILD_VERSION` | 1267.0 | 27200.0 |
| `__TEXT,__text` bytes | 1,081,336 | 1,084,132 |
| Total bytes | 1,894,120 | 1,904,888 |

The SDK and linker versions alone change the encoded load command.
The files also contain different absolute source paths and object
timestamps in the debug map. The code section differs in size, so
removing debug paths alone cannot reproduce the pinned executable.
Nine synthetic [emulator tests](../../tests/test_penf_emulator.py)
passed on the new binary across 22 executions, including strict
memory faults, traps and an instruction limit. This result cannot
establish full engine equivalence. All comparisons against saved
native evidence use the original verified engine.

## Lens decision and link limits

On 2026-12-23 the owner chose the first-generation M.Zuiko Digital
17 mm f/1.8 first and the Panasonic Lumix G 14 mm f/2.5 II (H-H014A)
second for the default BIN. Each requires independent calibration and
acceptance on camera. The M.Zuiko Digital 25 mm f/1.8 goes on SD
(**SNAP TEST**, up to four profiles). It takes the second BIN slot if
Lumix testing reveals problems and the 25 mm passes. If real adapter
costs prevent two profiles, keep only the 17 mm in the BIN.

The [round 52 matrix](code_space/README.md#one-to-four-built-in-lenses)
uses synthetic identities. With two BIN records and SD option A, the
table takes 104 bytes. Section 1 uses 1,344 of 1,392 bytes, leaving
**48 bytes** there and 332 overall. Section 5 still has only 16 bytes
left. The card profile count does not consume BIN slots.
The [GNU ELF check](code_space/binutils_check.py) matched all seven
fitting layouts. For four records with SD option A, GNU ld exited 1
with `Section 1 overflow` as required. Section 1 exceeds its limit by
40 bytes despite 244 bytes left overall. The overflowing layout was
never executed. Actual residency, adapter costs, lens identity,
compatibility and optical performance remain open.

## Reproduction

For a writable toolchain directory and an archive, follow the
[ordinary build instructions](../../docs/tooling/EMULATOR.md#build).
To reproduce this local check from an extracted tree, start at the
repository root with a **new** ignored directory. Here `toolchains`
is read-only. Link unchanged inputs into the temporary source tree
and prepare only the two local files touched by the strict patch.

```sh
set -e
python3 -B -S - <<'PY'
from pathlib import Path
from shutil import copyfile
from tools import build_mn103_emulator as b

source = Path('toolchains/mn103-binutils-src').absolute()
tree = b.git_tree(source)
if tree != b.GIT_TREE:
    raise SystemExit(tree)
root = Path('generated/r53')
root.mkdir(parents=True)
(root / 'tools').mkdir()
for name in ('build_mn103_emulator.py', 'prepare_mn103_sim.py', 'mn103_runner.c'):
    copyfile(Path('tools') / name, root / 'tools' / name)
target = root / 'toolchains/mn103-gnu-src'
(target / 'sim/mn10300').mkdir(parents=True)
for parent in ('.', 'sim', 'sim/mn10300'):
    for path in (source / parent).iterdir():
        rel = path.relative_to(source)
        if str(rel) in ('sim', 'sim/mn10300'):
            continue
        if str(rel) in ('sim/mn10300/interp.c', 'sim/mn10300/mn10300.igen'):
            copyfile(path, target / rel)
        else:
            (target / rel).symlink_to(path)
PY
(
  cd generated/r53
  python3 -B -S tools/prepare_mn103_sim.py
  cmp tools/mn103_strict.patch ../../tools/mn103_strict.patch
  python3 -B -S - <<'PY'
from tools import build_mn103_emulator as b

b.BUILD.mkdir()
b.run([str(b.SRC / 'configure'), *b.CONFIGURE], b.BUILD / 'configure.log')
for log in ('build.log', 'repeat.log'):
    b.run(['make', '-j2', 'all-sim', 'MAKEINFO=true'], b.BUILD / log)
    print(b.sha(b.BUILD / 'sim/mn10300/modules.c'))
    b.build_harness(dict(git_tree=b.GIT_TREE, revision=b.REVISION))
    print(b.sha(b.BUILD / 'penf-mn103'))
PY
  cat toolchains/mn103-gnu-build/penf-build.json
)
for base in . generated/r53; do
  engine="$base/toolchains/mn103-gnu-build/penf-mn103"
  shasum -a 256 "$engine"
  nm -g "$engine" | grep sim_install_
  nm -ap "$engine" | grep ' OSO ' | head -2
  otool -l "$engine" | grep -A8 -E 'LC_BUILD_VERSION|sectname __text'
done
```

The following smoke test selects only synthetic inputs. The temporary
engine path applies to this Python process alone.

```sh
python3 -B -S - <<'PY'
from pathlib import Path
import sys, unittest
sys.path[:0] = ['tools', 'tests']
import penf_emulator
penf_emulator.ENGINE = Path('generated/r53/toolchains/mn103-gnu-build/penf-mn103').resolve()
import test_penf_emulator as checks
cases = unittest.defaultTestLoader.loadTestsFromTestCase(checks.EmulatorTests)
suite = unittest.TestSuite(t for t in cases if not t._testMethodName.startswith(
    ('test_checksum', 'test_suffix', 'test_filename')))
result = unittest.TextTestRunner().run(suite)
print(len(checks.OBSERVATIONS))
raise SystemExit(not result.wasSuccessful())
PY
```

## Verification

Run the [offline checks](../../docs/tooling/OFFLINE_CHECKS.md) and
[GNU comparisons](../../REPRODUCING.md) at the repository root. Supply
the verified research engine, the decoded 3101 inputs, the local
[binutils build](code_space/README.md#gnu-binutils-elf-check) and Chrome
Headless Shell on PATH. Use a fresh report path in the ignored directory.

```sh
focus=research/penf_snap_focus
lab=research/penf_snap_integration
space="$lab/code_space"
python3 -B -S "$space/binutils_check.py" --build toolchains/mn103-binutils-build
python3 -B -S tests/test_build_mn103_emulator.py -v
sh "$focus/run_focus_checks.sh" --offline
python3 -B "$lab/verify.py"
python3 -B -S tools/check_snap_counts.py
python3 -B tools/ci_offline.py
python3 -B "$lab/verify.py" --browser "$(command -v chrome-headless-shell)"
python3 -B tools/run_checks.py --native
sh "$focus/run_focus_checks.sh" --compare
python3 -B "$focus/calibration_loading/probe.py" --compare
python3 -B "$lab/test_records.py" --native
python3 -B -S "$space/probe.py" --compare
python3 -B -S "$space/link_layout.py" --compare
python3 -B -S "$space/lens_layouts.py" --compare
python3 -B "$lab/verify.py" --native --report generated/r53/integration.json &&
  cmp generated/r53/integration.json "$lab/integration-r50.json"
```

The full offline workflow and [published counts](../../tools/check_snap_counts.py)
passed. The builder is outside the [integration source inventory](verify.py).
The controller, stock probes, model, UI and HSL sources are unchanged.
The GNU replay passed all 788 regression checks. The complete generated
report matched [integration-r50.json](integration-r50.json) byte for byte
across the offline, isolated controller and stock sections. No round 53
integration baseline is needed.

| Check | Coverage |
| --- | --- |
| Builder | Five tests in the offline tooling step, including two module tests |
| Upstream | 63 default tests and 87 with GNU |
| Focus | 312 main tests and 56 supplementary checks |
| Nested suites | 34 calibration loading tests and 15 code space tests |
| Offline integration | 259 passed, GNU readiness skipped |
| Integration tests with GNU | All 260 passed, including 9,564 distinct readiness calls, 613 additional histories and 8,032 host inputs |
| Model | 685 scenarios, 9,262 events, 148 frames and 296 LCD/EVF views |
| Chromium | 296 views at each of 320, 420 and 820 px |
| Host adapters | 77,336 histories and 332,600 steps each, zero differences |
| Native focus | 1,105 bounded cases, 291 deferred switch cases and 192 additional queue rotations |
| Calibration and transport | Calibration loading matched byte for byte. Five GNU tests covered 140 recorded inputs. |
| Compact controllers | 35,461 events and 5,441 distinct GNU inputs per copy, including 2,692 routing cases |
| Layouts | [Code space](code_space/evidence.json), [linked sections](code_space/linked.json) and seven [lens captures](code_space/lens_layouts.json) matched byte for byte. Each fitting lens layout ran for 140 instructions. |

## Proposed index entries

The [roadmap](../../ROADMAP.md#additional-lenses-after-the-17-mm-passes-on-camera)
already records the lens decision. Suggested entries for the shared indexes follow.

```md
<!-- research/penf_snap_focus/README.md, replace the loading and code space count lines -->
17 [loading tests](calibration_loading/test_evidence.py) and 17 [profile and table tests](calibration_loading/test_profiles.py),
12 [code space tests](../penf_snap_integration/code_space/test_evidence.py), three [lens layout tests](../penf_snap_integration/code_space/test_lens_layouts.py) and

<!-- research/penf_snap_focus/OFFLINE-PLAN.md and SNAP-FOCUS-STATUS.md -->
| SF-004 | [Round 53](../penf_snap_integration/ROUND-53.md) reproduces the pinned GNU module registry. The host executable differs. Exact replays still require the verified engine. |
| SF-009 | Two built-in profiles with [SD option A](../penf_snap_integration/ROUND-53.md#lens-decision-and-link-limits) leave 48 bytes in section 1. Adapter costs and per-lens calibration remain open. |

<!-- RESEARCH.md -->
- [PEN-F 3101 simulator rebuild](research/penf_snap_integration/ROUND-53.md) verifies the module registry and explains the host binary differences.

<!-- research/penf_snap_integration/README.md and PLAN.md -->
- [Round 53](ROUND-53.md) checks GNU module regeneration, the two-lens BIN plan and the linker rejection for four records with SD option A.
```
