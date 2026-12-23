# PEN-F 3101 SD profiles and built-in lens tables

Olympus PEN-F E122 stock 3.1 build 3101, starting at `e225a0a`.
The [SD generator](../penf_snap_focus/calibration_loading/README.md#prepare-an-sd-profile-offline)
and [BIN preview](../penf_snap_focus/calibration_loading/README.md#bin-table-preview)
work entirely on the host. The [owner's follow-up](../../ROADMAP.md#additional-lenses-after-the-17-mm-passes-on-camera)
on 2026-12-23 selects two built-in profiles after individual camera
calibration, the first-generation M.Zuiko Digital 17 mm f/1.8 and the
Panasonic Lumix G 14 mm f/2.5 II (H-H014A). Use the M.Zuiko Digital
25 mm f/1.8 on SD (**SNAP TEST**, up to four profiles). If the Lumix
has problems in testing, the 25 mm takes its BIN slot after independent
acceptance. Keep only the 17 mm if real adapters rule out two profiles.
The [phase 0 record](../penf_snap_focus/PHASE0-PLAN.md)
does not establish any binary lens token, pulse or optical acceptance.

## Data checks

The explicit JSON summary separates operator-reviewed rows from
unaccepted presets. Each null occupies the existing absent pair.
For observed rows the operator supplies the measured nominal pulse
and observed deviation. Since [round 54](ROUND-54.md), the writer and
reader both preserve zero deviations. The model applies the
[one-pulse floor](ROUND-47.md#effective-pulse-limit) to the mounted row.
Each identity must mount at least one row by itself. Generated files
round-trip through the actual host selector before exclusive creation.
SD precedence is whole-profile. No missing row inherits a BIN value.

The [tests](../penf_snap_focus/calibration_loading/test_profiles.py)
cover all 127 nonempty masks, CRC, directory order, per-row failures,
provenance, rejected edits and exact agreement with [file cases](../penf_snap_focus/calibration_loading/file_cases.py).
The one- and four-lens goldens are text hex. All fixture identities
and windows come from the synthetic cases. The BIN preview keeps the
model row shape, checks the CRC of the canonical table and requires an
explicit provenance declaration on SD import. Wire v4 carries no such
field. CRC detects accidental changes only.

## Space

In the [layout matrix](code_space/README.md#one-to-four-built-in-lenses)
the selected two-record table takes 104 bytes. With SD option A,
48 bytes remain in section 1 and 332 overall. For comparison,
three records take 148 bytes. BIN alone has 288 bytes left in section 1
and 1,292 overall. SD option A leaves 4 and 288 respectively. The
four-record SD layout exceeds section 1 by 40 despite 244 bytes left
overall. The [evidence](code_space/lens_layouts.json) records seven
bounded GNU captures and one rejected layout. The [round 53 link check](ROUND-53.md#lens-decision-and-link-limits)
reproduced GNU ld's rejection. Only the isolated controller ran. Real adapter costs,
concurrent residency, transfers and physical focus remain open.
There were zero camera tests, firmware outputs or qualified bytes.

## Verification

[The current integration record](integration-r50.json) still matches all
three sections checked by [verify.py](verify.py). The new tools and tests
are nested outside its source inventory. The controller, UI, stock probes,
HSL behavior and prior evidence are unchanged. No r52 integration baseline
is needed. [Published counts](../../tools/check_snap_counts.py) use the
same discovery roots. The new suites run explicitly under
`calibration_loading` and `code_space` in [offline CI](../../tools/ci_offline.py).

| Check | Coverage |
| --- | --- |
| New offline tests | 17 profile and table tests, 3 layout tests |
| Combined suites | 34 calibration loading tests, 15 code space tests |
| Focus | 312 main tests and 56 supplementary checks |
| Integration | 260 tests with GNU. Offline discovery skips the GNU readiness case. |
| Controller | 685 scenarios, 9,262 events and 148 frames |
| Chromium | 296 LCD/EVF views at each of 320, 420 and 820 px |
| Host adapters | 77,336 histories and 332,600 steps each, zero differences |
| GNU readiness | 9,564 distinct calls, 613 additional histories and 8,032 host inputs |
| Native checks | 1,105 bounded focus cases, 788 regression checks and 140 recorded transport inputs |
| Upstream | 63 default tests and 87 with GNU |

The [one-lens golden](../penf_snap_focus/calibration_loading/synthetic-1.hex)
uses the second fixture identity, matching the documented example.
The [four-lens golden](../penf_snap_focus/calibration_loading/synthetic-4.hex)
uses the first four. The size study uses prefixes of those four. Both
goldens are checked against the independent fixture builder.

| Input or result | SHA-256 |
| --- | --- |
| Stock 3101 main | `a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4` |
| GNU MN10300 engine | `12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267` |
| Integration | `224351628dc117040072749f717d0c18e6fc184062d1d712aef147a255ccfee9` |
| Symbolic model fixture | `f6d5df62cbf090c5735cf2fb36c9e9024f3ec9ba5525a75225b596ee797576ac` |
| Original code space study | `75f917b962594710688e706bfdee4345c69257abcef8ffe7b4ae84b9bee9b716` |
| Lens layout captures | `cdcf4cc352f93e3455f0cbc2934ffbca506ec173011ad9da0a8eccf1bec367ad` |
| SD generator | `20a9ee93dde78a4461986824010cbb3fa93bd7a41756b8838b30f5397f337c0e` |
| BIN table tool | `94825036b5fe9cd4936b7d2ce7ea8bea425b6da9677bd53c6f71e5d34942118a` |

## Reproduction

Run at repository root with the [offline prerequisites](../../docs/tooling/OFFLINE_CHECKS.md)
and Chrome Headless Shell on PATH for the browser check.
The native comparisons also need the [pinned 3101 inputs](../../REPRODUCING.md)
and [GNU tools](code_space/README.md#gnu-binutils-elf-check). The assembler
reported 2.47.50.20260923. The three binutils hashes match that inventory.
The detached link check uses temporary synthetic objects. The SD example
and JSON preview are [documented separately](../penf_snap_focus/calibration_loading/README.md#prepare-an-sd-profile-offline).

```sh
focus=research/penf_snap_focus
lab=research/penf_snap_integration
python3 -B tools/ci_offline.py calibration_loading
python3 -B tools/ci_offline.py code_space
sh "$focus/run_focus_checks.sh" --offline
python3 -B "$lab/verify.py"
python3 -B -S tools/check_snap_counts.py
python3 -B tools/ci_offline.py
python3 -B "$lab/verify.py" --browser "$(command -v chrome-headless-shell)"
python3 -B tools/run_checks.py --native
sh "$focus/run_focus_checks.sh" --compare
python3 -B "$focus/calibration_loading/probe.py" --compare
python3 -B "$lab/test_records.py" --native
python3 -B "$lab/verify.py" --native
python3 -B -S "$lab/code_space/probe.py" --compare
python3 -B -S "$lab/code_space/link_layout.py" --compare
python3 -B -S "$lab/code_space/lens_layouts.py" --compare
python3 -B -S "$lab/code_space/binutils_check.py" --build toolchains/mn103-binutils-build
```

## Proposed index entries

The integration README links rounds 51 and 52. The roadmap and language
exception are in place. Suggested lines for the remaining shared indexes
follow.

```md
<!-- research/penf_snap_focus/README.md, replace the loading and code space count lines -->
seventeen [loading tests](calibration_loading/test_evidence.py) and seventeen [profile and table tests](calibration_loading/test_profiles.py),
twelve [code space tests](../penf_snap_integration/code_space/test_evidence.py), three [lens layout tests](../penf_snap_integration/code_space/test_lens_layouts.py) and

<!-- research/penf_snap_focus/OFFLINE-PLAN.md and SNAP-FOCUS-STATUS.md -->
| SF-009 | The [profile tools](../penf_snap_integration/ROUND-52.md) cover all 127 nonempty masks. Two built-in records with SD option A leave 48 bytes in section 1. Residency and optical calibration remain open. |

<!-- RESEARCH.md -->
- [PEN-F 3101 profile tools](research/penf_snap_integration/ROUND-52.md) check SD data, preview BIN tables and compare one to four synthetic records.

<!-- research/penf_snap_integration/PLAN.md -->
- [Round 51](ROUND-51.md) checks distance logs and compares the lock oracle with 158 saved cases.
- [Round 52](ROUND-52.md) checks SD and BIN data tools and seven fitting layouts. The four-record SD option A layout exceeds section 1 by 40 bytes. The round 50 manifest still applies.
```
