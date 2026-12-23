# MN103 emulator and native-call harness

The harness executes original MN103 instructions from an exact firmware image.
It uses GNU's instruction engine with explicit mapped memory, stop addresses
and modeled hardware/service boundaries. It is useful for checking dataflow,
calling conventions and parameter ownership; it is not a complete TruePic or
camera emulator.

For a complementary system model, see cmdada's
[E-M10 I emulator and plugin work](e-m10/PLUGINS.md). It reaches a rendered GUI
with modeled peripherals; its published revision also begins at main, not reset.
For interactive menus across newer models, see [flatpanda's om-emu](OM_EMU.md)
and the [PEN-F editor integration](pen-f/OM_EMU.md). That tool runs selected
firmware services with modeled hardware rather than a complete reset boot.

## Build

Python 3.12, a C/C++ build environment, GNU make, a host `nm` supporting
`-g` and the GNU simulator's host build dependencies are required.
IDA and Wine are not needed. The builder
performs no downloads and installs nothing outside `toolchains/`.

Supply a local [binutils-gdb archive](https://gnu.googlesource.com/binutils-gdb/+archive/87ffb882e0f4d73401a0746177ffabb8e8bbe4ac.tar.gz)
for revision `87ffb882e0f4d73401a0746177ffabb8e8bbe4ac`, with the source
files at its root. The [verified Git tree](../../research/penf_snap_focus/penf-build-verified.json)
is `059d50a3cc76bd13dc10f21023863674e6da515c`. Googlesource repacks
can have different SHA-256 values. The original archive had
`a5e7cd02f844bb2873c25e0ac8e9a5b50a72c3e8e6570a6b7821d2e4c21178ad`.
The [ELF check](../../research/penf_snap_integration/code_space/README.md#gnu-binutils-elf-check)
used `bbc70228f777bf7e73a73adf63f85f3ab6476cc4562bae67240e03b13d7fc5b1`.

Run from the repository root with a writable local toolchain directory.
Use a separate build directory to preserve the verified research engine.

```bash
python3 -B -S tests/test_build_mn103_emulator.py -v
build=toolchains/mn103-gnu-rebuild
python3 -B tools/build_mn103_emulator.py --build-dir "$build" --jobs 2 \
  --archive /path/to/binutils-gdb-87ffb882.tar.gz
```

Keep the same `--build-dir` on subsequent runs. Omitting it selects
`toolchains/mn103-gnu-build`, the directory used by native checks.
The builder checks the destination executable before preparation and
again just before installation. If its SHA-256 matches the verified
engine below, the build stops unless you explicitly pass
`--overwrite-verified`. Git cannot restore that executable. Keep the
verified copy for evidence comparisons.

Fresh extraction uses a temporary directory and Python's data filter.
The builder checks the pristine Git tree, including file names, contents,
executable bits and symlink targets, before publishing any source for
preparation. A mismatch stops the build. The local provenance marker
records the revision, tree and actual archive SHA-256. Existing prepared
trees retain their original marker. A legacy marker without a tree must
match the original revision and archive SHA-256. Reuse assumes a trusted
local checkout because preparation changes the tree. The preparation tool saves
verified pristine MN103 sources inside the extracted tree and applies the
[reproducible patch](../../tools/mn103_strict.patch). Repeated preparation accepts
only the pinned original or known patched content. Subsequent builds may omit
`--archive`.

### Simulator modules and executable identity

GNU's source scan can produce an empty `sim/mn10300/modules.c` even when
the module installers compiled successfully. After `make all-sim`, the
[builder](../../tools/build_mn103_emulator.py) asks the simulator Makefile
for the harness archives, resolves libtool's static archives and runs
`nm -g` on them. It keeps global text definitions of `sim_install_*`,
removes the Mach-O leading underscore and ignores undefined references.
It sorts the unique names and generates the registry in GNU
`sim/common/local.mk` format. This configuration yields `sim_install_engine`,
`sim_install_profile` and `sim_install_trace`. A changed registry forces
a rebuild of `modules.o`, `libsim.a` and the harness. No manual edit is needed.
The harness makefile disables the implicit `stamp-modules` scan for
`mn10300/modules.c` during linking. The builder checks the registry
hash before writing and again after linking into a temporary directory
inside the chosen build tree. A mismatch discards the staged executable
and preserves the installed engine and manifest, even with the override.
The [offline regression test](../../tests/test_build_mn103_emulator.py)
uses recorded symbols and temporary stand-ins for the engine and build tools.

Check the manifest and both files from the repository root.

```sh
build=toolchains/mn103-gnu-rebuild
cat "$build/penf-build.json"
shasum -a 256 "$build/sim/mn10300/modules.c" "$build/penf-mn103"
```

`penf-build.json` records the source identity, configuration, local
adjustment, archives, installers and SHA-256 values. Compare with
[the verified research build](../../research/penf_snap_focus/penf-build-verified.json).

| File | Reference SHA-256 |
| --- | --- |
| `sim/mn10300/modules.c` | `027e6d534c7051610cb19059a26daa5102ed2cd3c0baf75eb3a139aadf84ad9d` |
| `penf-mn103` | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |

The registry is reproducible from the pinned sources and definitions.
The executable also depends on the host toolchain, SDK, absolute paths
and object timestamps. A fresh build can pass the registry check and
still differ from the research executable. Exact evidence comparisons
require the recorded executable hash. Preserve the verified engine and
use a separate writable build tree for experiments. A different binary
requires independent qualification before it can support new evidence.

GNU sources retain their upstream notices. The native wrapper
[mn103_runner.c](../../tools/mn103_runner.c), simulator patch and
[preparation script](../../tools/prepare_mn103_sim.py) are GPL-3.0-or-later.
Preserve the corresponding source and license obligations if distributing a
built engine. See [licenses and attribution](../../RIGHTS-AND-PROVENANCE.md).

## Input and execution contract

Follow [REPRODUCING](../../REPRODUCING.md) to decode the pinned PEN-F 3101 main
payload. `penf_emulator.firmware()` rejects any other hash. Individual regions
have exact extents, initial bytes, read/write/execute permissions and optional
coherent aliases. There is no implicit board RAM or default MMIO response.

`Region` and `execute` provide the basic interface;
[ProbeState](../../tools/penf_probe.py) adds native calls, bounded stack/RAM,
register state and reviewed diagnostic hooks. Each experiment starts a fresh
native process. A synthetic caller executes the real call/return convention;
reaching its declared return address means that scoped call completed.

Unknown instructions, unmapped accesses, permission violations, traps/syscalls
and instruction limits stop execution. A host timeout adds a second bound.
Results retain final and pre-instruction registers, fault address/access/size,
bounded traces, captured memory and dependency hashes. A fault does not undo
side effects from earlier instructions. Reading logically uninitialized bytes
inside an explicitly mapped region is not detected automatically.

Example commands:

```bash
python3 tools/penf_emulator.py checksum --hex 01000000ffffffff02000000
python3 tools/penf_emulator.py match E1229999BIN
python3 tools/penf_emulator.py color --saturation=7,0,0,0,0,0,0,0,0,0,0,0
python3 tools/penf_emulator.py --trace 100 boot-prefix
python3 tools/run_checks.py --native
```

The checksum example returns `d0=2`; a successful filename match returns
`d0=0`. `boot-prefix` stops intentionally on a four-byte controller read at
`0x98e00060`, from instruction `0x600210ef`. This starts at the downloaded main
entry `0x60021020`, not hardware reset.

The `color --override RECORD:FIELD:VALUE` interface changes native table values
in emulator RAM only. It uses native record order and coefficients, not GUI
slider values. A successful call is indicated by its declared return boundary,
not the final scratch value in `d0`.

## Connected startup and focused probes

The `penf_boot_*` modules compose a cooperative three-core startup model with
private internal memory and shared global RAM. Section copies, allocation,
RTOS bookkeeping and selected callbacks execute natively. Reviewed controller,
DMA, storage, peer and interrupt responses are explicit models. Interrupts are
delivered at admitted boundaries; physical scheduling and timing are not
reconstructed. `penf_boot_sd_mount.py` is the most advanced retained connected
SD-transport driver; `--out` writes a new trace/checkpoint directory.

Other probes begin at selected functions with deliberately bounded synthetic
state. They are not continuations of the complete boot path. The creative-job
matrix, for example, models dimensions, buffer allocation, service replies and
request acceptance while executing native list selection and request building.
This establishes request structure and CPU ordering, not ISP pixel order.

Use `penf_emulator_benchmark.py` to time a driver and
`penf_replay_compare.py` to compare generated traces/checkpoints. The comparator
allows only explicitly accounted source-hash changes; other differences fail.
Legacy checkpoint-dependent fixtures remain exact-input analyses and may need
requalification after changing the model or source. Missing private checkpoints
are not replaced by sanitized public JSON summaries.

## Fidelity limits

The largest known CPU-model gap is **data alignment**: GNU word/half-word
helpers accept unaligned loads that the supplied MN103 documentation requires
to be naturally aligned. An incorrectly aligned text-style structure passed
offline execution but caused a camera restart; correcting the structure fixed
it. General data-alignment enforcement is still absent. Check alignment and
calling conventions independently, especially for data passed to stock code.

The engine also uses GNU's interpretation of instruction extensions. Three
MAC context-transfer instructions were added for observed native context
operations; undefined flag behavior is modeled deterministically, not measured
on silicon. Strict access checks do not imply complete ISA fidelity.

No NAND physics, ECC, cache timing, real interrupt races, sensor behavior or ISP
pixel pipeline is reproduced. Modeled successful hardware responses can hide
real failures. Pre-main boot code and physical OK+power updater activation are
not established by this model. Passing tests or stopping at an RTOS wait is not
a proof of camera bootability, recoverability or hardware safety.
