# Round 56 · Lumix 14 mm II and stock diagnostic delivery

Olympus PEN-F E122 stock 3.1 build 3101, starting at
`70d7056dd679ce8991c53e91f8331920dc35358e`. See the
[Lumix report](../penf_snap_focus/LUMIX-STOCK-PATHS.md) for the address
trace and [phase 3 and 4 decisions](../penf_snap_focus/LUMIX-STOCK-PATHS.md#risk-table).
The owner’s tokens and proposed distance order are unchanged. The two
plans link to the findings. No camera, lens, physical measurements,
firmware output or changes to HSL or the existing native and integration
records were involved.

## Findings and scope

The static path from type 5 replies to the lens descriptor identifies a
Panasonic family test. A private flag can select a different Live View
request. The diagnostic handler uses the same fixed A3 scale and AD
selectors in the traced paths. No direct maker or clutch requirement
was found. ID and capability can still change MF state and suppress A3.
The six-byte ID, setup data and response of a real H-H014A remain unknown.

The [new GNU probe](../penf_snap_focus/clutch_source/focus_queue.py)
extends coverage through the queue omitted from the earlier
[synchronous A3 experiment](../penf_snap_focus/SF-006.md#from-selector-to-transport).
Each of 22 synthetic states gets independent runs for selectors
`0003`, `b` and `1003`. These counts describe the selected cases.
They do not estimate the probability of any outcome.

| Outcome in the [saved evidence](../penf_snap_focus/clutch_source/focus-queue.json) | Runs | Observation |
| --- | ---: | --- |
| Reached send entry | 26 | Completion supplied by the harness |
| Local zero status and result | 12 | No packet constructed |
| Queue status `6508` | 15 | D1/AD blocked before construction |
| Queue status `6505` | 10 | Conflict before construction |
| State status `650A` | 3 | Packet constructed, send entry never reached |

* Compare `pana_2`, `pana_3` and `pana_flag_clear` with `idle`.
  Live View chooses `54`, `54`, `45` and `45` respectively in hex.
  The three diagnostic outcomes match across these four cases.
* Compare `pana_mf`, `zero_prefix` and `no_capability`. With state bit
  28 set, A3 reaches send only in the middle case. In
  `pana_no_capability` the state bit is clear and A3 reaches send.
  In `zero_reply` the A3 callback gives the same first five print
  values as the local return in `pana_mf`.
* Compare `pana_2` and `pana_first`. Changing one queue halfword lets
  D1/AD reach send and blocks both other requests. The body alone can
  explain this combination. The actual origin of the failures reported
  on other cameras remains unresolved.

## Simulation boundaries

1. The probe verifies 130 focus and 19 input preimages. It pins 31
   additional named code or table ranges and hashes each case's ordered
   simulator inputs, including helper regions, registers, stops and
   limits. The [existing runner](../penf_snap_focus/deferred_switches/probe.py)
   allows 900 instructions per step. Faults and unexpected stops fail
   the run. The only modeled hardware read is the existing clock fixture.
2. Defaults include a present, enabled main lens, channel `0x110a`, ID
   prefix word 1, bit 0 set at descriptor offset `+0x2114`, bit 29 set
   at `+0x8574` and clear at `+0x85bc`, state `0x8000`, one available
   reply slot, idle queue and clear override, option and debug flags.
   The case dictionary specifies all variations. These are isolated
   combinations, without evidence that every combination occurs at mount.
3. The setup fragment at `0x6015d261..0x6015d271` keeps the initial
   setting when a read is requested. A separate Live View selection
   at `0x601802cd..0x60180323` starts with private count and request
   flag zero and stops before submission. The probe unmaps the ID,
   private flag, count and Live View inputs before the diagnostic.
   Neither characteristic table is mapped.
4. The four-token handler starts at `0x60166ab1` with two null leading
   arguments and a fresh stack. The probe models successful allocations,
   locking and buffer release. It stops at `0x60180e67` if reached and
   starts the registered callback separately on a fresh stack with
   status zero. The synthetic reply has low word 400 for A3 or 125 for
   AD, followed by `47 01` in hex, or four zero bytes in the zero control.
   The probe checks the first five print arguments and skips output.
   No command recognition, scheduler, controller traffic, actual reply
   writes, shell transcript, motion or optical result is simulated here.

## Reproduction

Run from the repository root using the existing read-only
[local inputs](../../REPRODUCING.md). The container hash comes from
the [manifest](../penf_snap_focus/firmware-decode-manifest.json).
Only the decoded main image at CPU base `0x60021020` is read.

| Input or record | SHA-256 |
| --- | --- |
| Stock container | `77398610b379f80238117f31a6d5bbf65d608b49ec563666c64d84367e969f2c` |
| Decoded main | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| GNU MN10300 engine | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |
| GNU objdump 2.47.50.20260923 | `d484706475c1293874fde767b0cd5fa9a7bc2e1e5847f2ce324a2f34541dd289` |
| Queue probe | `1d347e0043d8310e743a6b23655099cd4526a04569ce60c22e12cfc36619478e` |
| Queue evidence | `b46b76f5eae3e0856c5e96dd0ccad157eaf7c1dded7dcb472b1b255a918cf89e` |
| MF evidence | `d9a44b9f8e993ade8ebd3d2be7df2ad41df3e50f7c2f6adcc25dec0f8fa0bb1d` |
| Focus native results | `f74917ec3fc8f46f9e80382ef20e7250a84fda04882b5994169cf22ef48ae79c` |
| [Integration](integration-r50.json) | `224351628dc117040072749f717d0c18e6fc184062d1d712aef147a255ccfee9` |

For private static inspection, keep the output local. The additional
windows below cover setup and identity, table loads, output formatting
and the type 6 follow-up. Stops are exclusive.

```sh
focus=research/penf_snap_focus
lab=research/penf_snap_integration
image=analysis/penf_3.1/00_0100_403a0020.decoded.bin
objdump=toolchains/mn103-binutils/bin/mn10300-elf-objdump
shasum -a 256 "$image" "$objdump" toolchains/mn103-gnu-build/penf-mn103 \
  "$focus/clutch_source/focus_queue.py" "$focus/clutch_source/focus-queue.json" \
  "$focus/clutch_source/evidence.json" "$focus/focus-native-results.json" "$lab/integration-r50.json"
python3 -B "$focus/check_focus_landmarks.py" "$image"
python3 -B tools/penf_disasm.py --refs 0x60163a11
PYTHONPATH=tools python3 -B -S - <<'PY'
from collections import Counter
from penf_disasm import BASE, DEFAULT_IMAGE, MAIN_SHA256, sha256, window
from pathlib import Path
import json
data = DEFAULT_IMAGE.read_bytes()
assert sha256(data) == MAIN_SHA256
objdump = Path('toolchains/mn103-binutils/bin/mn10300-elf-objdump')
for address in (0x601b84fa, 0x601b8539, 0x601bbc29, 0x601bbc58, 0x601bbcb7, 0x601bbce7):
    start = address - BASE
    print(hex(address), data[start:start+128].split(b'\0')[0].splitlines()[0])
start = 0x601b1b78 - BASE
print(Counter(int.from_bytes(data[p+2:p+4], 'little') for p in range(start, start+19*16, 16)))
pairs = """6015678d-60156819 60156880-601568b4 6016162e-601616c7
60157a4d-60157a81 60174d81-60174f90
6016108b-6016109e 601612be-601615f3 60161b0c-60161c08
601627b5-60162810 60163afa-60163d5f 60164584-60164663
60168285-60168301 6016847d-60168537 6016a4ca-6016a661
60158b00-60158b70 60156bc0-60156c41 60165345-60165454
60180505-601805b8 6017bb96-6017bd75 60166ab1-60166c31
6002331e-60023378 60027b10-60027b40 601751ef-6017540b"""
queue = json.loads(Path("research/penf_snap_focus/clutch_source/focus-queue.json").read_bytes())
for r in queue["windows"]:
    if not r["name"].endswith("table"):
        print(window(data, DEFAULT_IMAGE, objdump, int(r["start"], 16), int(r["end"], 16)))
for pair in pairs.split():
    a,b = [int(x,16) for x in pair.split('-')]
    print(window(data, DEFAULT_IMAGE, objdump, a, b))
PY
```

## Verification

```sh
python3 -B -S "$focus/clutch_source/test_focus_queue.py" -v
sh "$focus/run_focus_checks.sh" --offline
python3 -B "$lab/verify.py"
python3 -B -S tools/check_snap_counts.py
python3 -B tools/ci_offline.py
# Separate checks with the pinned stock image and engine
sh "$focus/run_focus_checks.sh" --compare
python3 -B -S "$focus/clutch_source/probe.py" --compare
python3 -B -S "$focus/clutch_source/focus_queue.py" --compare
python3 -B "$lab/test_readiness.py" --native -v
```

All 22 [offline CI steps](../../docs/tooling/OFFLINE_CHECKS.md) passed.
Counting repeated suites, 848 tests passed and the GNU readiness test
was skipped in the input-free workflow. Published counts matched.
The six new [queue tests](../penf_snap_focus/clutch_source/test_focus_queue.py)
run in the `clutch_source` CI step alongside the ten existing tests.

| Check | Result |
| --- | --- |
| Focus | 312 main and 56 supplementary tests passed |
| Integration | 259 passed, one GNU skip, all requested digests matched |
| Model | 685 scenarios, 9,262 events, 148 frames and 296 LCD/EVF views |
| Host adapters | 77,336 histories and 332,600 steps each, zero differences |
| Native focus | 1,105 bounded cases matched byte for byte |
| Switches and Fn | Saved evidence, 192 extra rotations, Fn registration, 24 snapshots, 12 deliveries and 8 forwarding cases matched |
| MF and diagnostic queue | 68 and 66 cases respectively matched byte for byte |
| Separate GNU readiness replay | All 22 tests passed, including the CI skip. GNU matched 9,564 distinct calls, 613 histories and 8,032 host inputs |

## Proposed index entries

```md
<!-- research/penf_snap_focus/README.md -->
- [Lumix 14 mm II on stock 3101](LUMIX-STOCK-PATHS.md) · [66 diagnostic queue cases and six offline tests](../penf_snap_integration/ROUND-56.md#verification)

<!-- research/penf_snap_focus/OFFLINE-PLAN.md and SNAP-FOCUS-STATUS.md -->
| SF-006 and SF-007 | [Lumix 14 mm II](LUMIX-STOCK-PATHS.md) covers the Panasonic status variant, indirect A3 suppression and local query errors. Physical support remains open. |

<!-- research/penf_snap_focus/SNAP-FOCUS-STATUS.md, replace the paragraph beginning "The common D1 callback" -->
The common D1 callback calls `0x60162810` from `0x601728ec` for selector `0x1003` (D1/AD). The [separate type 6 path](LUMIX-STOCK-PATHS.md#reading-the-shell-fields) builds D1/00 at `0x601751ef`. Its callback `0x60175274` can call the D2 builder `0x60175319` at `0x601752be`. The D2 callback `0x601753a4` calls `0x60162968` at `0x60175400`.

<!-- RESEARCH.md -->
- [PEN-F 3101 and the Lumix 14 mm II](research/penf_snap_focus/LUMIX-STOCK-PATHS.md) traces lens ID, diagnostic delivery and the limits of shell output.

<!-- ROADMAP.md -->
- [x] Check [Panasonic handling in the three stock focus diagnostics](research/penf_snap_focus/LUMIX-STOCK-PATHS.md) offline.

<!-- research/penf_snap_integration/PLAN.md -->
- [Round 56](ROUND-56.md) compares 66 synthetic diagnostic paths through the stock queue and records the limits of Lumix evidence.
```
