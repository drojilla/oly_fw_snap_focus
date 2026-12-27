# PEN-F E122 3101 offline integration plan

All five offline phases passed their checks. The integration uses the
included [engine sources](ENGINE-SOURCES.md) and
the [pinned historical prototype](README.md#ui-source-and-provenance).
The [agreed design](../../docs/focus/pen-f/prototype/snap-flow.html) has
its own [browser check](snap_flow/check.py). No camera,
firmware output or change to upstream files, HSL, boot, update or
calibration storage is in scope.

| Order | Phase | Acceptance | Progress |
| --- | --- | --- | --- |
| 1 | SF-013 | Pin stock observations at input, lens and completion boundaries. Exercise controls for stale status, switch delivery and ambiguous ring changes. | Verified in 215 stock cases. |
| 2 | SF-014 | Execute an isolated MN10300 controller on GNU libsim. Compare against the Python model, including failures and session invalidation. | Verified in 685 scenarios (9,262 events), including [remount and mode indications](CONTROLLER.md#remount-and-mode-indications). A separate [ordering test](CONTROLLER.md#interruption-ordering) covers 739 cases (10,329 raw events). |
| 3 | SF-015 | Reuse the interactive LCD/EVF work and exercise the shared indication contract from controller output. | 296 desktop views matched across Python and GNU runs. The [preview](afl_assignments/NOTICE.md#try-the-virtual-label) uses English for every stock menu language. |
| 4 | SF-016 | Connect translated controls, simulated focus, display and isolated preference lifecycle. Test each preset, takeover and bank transitions. | The preview matched 47 workflow frames, 8 lock frames, 10 lens frames, 13 shooting frames and 70 preset frames. The console demo produced 26 frames. |
| 5 | SF-017 | Check virtual AF pass-through, MF decisions, stock RAM copies and test harness isolation. | 128 MF cases passed. All 36 release-service continuations stopped before shooting operations. Two [regression groups](COEXISTENCE.md#bank-witnesses) each wrote all nine simulated banks using the stock RAM helper. Five memory guards passed. |

[The first Snap target](variants/README.md) uses stock COLOR. HSL remains
a regression reference for SF-017. No combined variant is planned.
The [physical test plan](../penf_snap_focus/physical/TEST-PLAN.md) starts
with [phase 2](../penf_snap_focus/physical/PHASE2-SHELL-OPEN-CLOSE.md)
before the manual series with [printable A4 charts](../penf_snap_focus/physical/focus_chart.py).
No preset has physical acceptance.

**Related evidence and open integration work**

- SF-013 needs independent verification of [MF sources and loss](../penf_snap_focus/clutch_source/README.md) and the [Fn release consumer](../penf_snap_focus/fn_release/README.md) in photo mode.
- Trace the [stock Live View refresh](../penf_snap_focus/RENDERING.md) from the SF-015 display state through queue delivery and physical paint.
- [Storage evidence](../penf_snap_focus/STORAGE.md) is separate from SF-016. The virtual preference still has no firmware binding.
- [Calibration staging](../penf_snap_focus/calibration_loading/README.md) needs a qualified worker and measured adapter sizes. A qualified SD record wins for the matching lens only.
- [x] Verify the [native controller's SD input](CONTROLLER.md#native-sd-reader) for the [round 54 zero-deviation case](ROUND-54.md#stored-and-effective-tolerance). [Round 60](ROUND-60.md) checks the stored window before filtering and applies the one-pulse floor after the caller cap. Physical data acquisition remains open.
- [Code space](code_space/README.md) keeps the inline controller and built-in 17 mm table. [Round forty-two](#round-forty-two-digest-changes) selects SD option A for sizing. Actual adapters and staging remain unqualified.
- The [stock coexistence survey](coexistence_stock/README.md) extends SF-017 to shutter, lock, mode and power transitions. Focus through exposure remains open.
- Both virtual adapters implement [lock rules R1–R4](CONTROLLER.md#per-key-state-machine). The [independent oracle](lock_oracle.py) checks [ownership, recovery and deadlines](CONTROLLER.md#lock-comparison-coverage) on the host. Physical button assignments, exposure retention, glyph reuse and display delivery remain open.
- [Input rules C1–C5](CONTROLLER.md#shared-input-clock) define one input clock and one live record per key. The [paired generators](ROUND-49.md#lock-comparisons) check 488,048 anomalies per adapter.
- The [C1–C5 comparison](CONTRACT-ORACLE.md) checks 77,336 histories and 332,600 steps per adapter, including [overlapping SD presets](CONTRACT-ORACLE.md#round-forty-seven), [idle lens warnings](CONTRACT-ORACLE.md#round-forty-six), [automatic setting notice recovery](#round-forty-five-digest-changes), [CRC and per-lens failures](#round-forty-four-digest-changes), [file rejection through Fn1](#round-forty-three-digest-changes), [damaged SD profiles and idle remounts](#round-forty-one-digest-changes), [SD qualification](#round-thirty-nine-digest-changes), [deferred distances and grey warnings](#round-thirty-eight-digest-changes), [idle recovery and unchanged distances](#round-thirty-seven-digest-changes), [cold starts, restart and grey setup](#round-thirty-six-digest-changes), [profile selection and shooting conflicts](#round-thirty-five-digest-changes), [withdrawal during editing](#round-thirty-four-digest-changes), [lens changes and grey presets](#round-thirty-three-digest-changes), [setup from Unavailable](#round-thirty-two-digest-changes), [Fn2 during Unavailable](#round-thirty-one-digest-changes), [rejected lock presses and reassignment during REC](#round-twenty-nine-digest-changes) and [default REC without a release](#round-twenty-eight-digest-changes).
- See the [offline CI guide](../../docs/tooling/OFFLINE_CHECKS.md) for the current checks and exclusions.

In `guarded_preferences`, the harness replays 57 events on the synthetic
Snap controller with a read-only bank snapshot. The controller never
addresses the banks. The unchanged snapshot verifies isolation in the
harness. HSL behavior with Snap running in firmware remains unverified.

All [314 main focus tests](../penf_snap_focus/README.md#reproduce-the-published-checks)
and 1,105 main native comparisons passed. The [phase 4 supplement](../penf_snap_focus/phase4-arguments.json)
checks four more arguments. The switch supplement
passed 11 tests, 291 native comparisons and 192 additional marked rotations.
The [upstream checks](../penf_snap_focus/SF-010.md#upstream-checks) include
63 default tests and 87 with `--native`.

The [runner](verify.py) discovers 264 local tests. The GNU readiness
comparison and native Fn1 boundary test require `--native`. The saved-input
comparison covers 140 transport records on both Python and GNU MN10300.
The isolated controller replay uses synthetic memory only.
The [integration checks](README.md#checks) link to the current report.
The runner and the [published counts check](../../tools/check_snap_counts.py)
both use `verify.BASELINE` to select it. For the [round 48 checks](ROUND-48.md#verification),
see the hashes and counts in the [full report](integration-r48.json)
and [stock report](stock-evidence.json).

The full view counts require the pinned UI. If the vendored file is
missing, the runner still verifies the 148 frame records from 14 scenarios.
It marks LCD/EVF rendering as skipped and gives the reason in the console
and JSON report. An exact local page supplied with `--source` restores
the rendering check. An explicit `--browser` requires a page.

## Recent checks

- [Round 63](ROUND-63.md) resolves the stock file client statically and links its call site. The other 22 names stay external.
- [Round 64](ROUND-64.md) makes the notice paint read-only and stages the reader buffer, turning 56 planned bytes into measured ones. The 22 external adapters stay unpriced; the margin narrows to +392 and is still not proven.
- [Round 65](ROUND-65.md) triages the nine not-found names into 2 Snap-side (withdraw/observation) and 7 blocked, with what unblocks each. No bytes measured this round; the margin stays +392 and is still not proven.
- [Round 66](ROUND-66.md) writes the closed state contract for the two Snap-side names: `need_withdraw_and_forget` has a measurable core (`Locks.reject`) a later round can diff; `need_observation` has none and stays blocked on the controller-event sink. No bytes measured; the margin stays +392 and is still not proven.
- [Round 67](ROUND-67.md) attempts the `Locks.reject` measurement and stops: the bounded held/focus_keys encoding is not implied by the model or any measured packed region, so it cannot be defined without inventing a layout. No bytes measured; the margin stays +392 and is still not proven.
- [Round 68](ROUND-68.md) encodes the measured 17 mm and 14 mm BIN tables into the wire format and sizes them at 104 bytes (fixed-width records, so no byte moves); the margin stays +392 and is still not proven. The 14 mm far distances collapse to one documented hyperfocal step; the pinned qualify() sample floor is left unmodified.
- [Round 69](ROUND-69.md) encodes the measured Olympus 25 mm f/1.8 table as a single-lens SD profile (SNAP TEST) and sizes it at 60 bytes across all seven distances (no far collapse); the margin stays +392 and is still not proven. BIN promotion is deferred; a third BIN record would still fit at +348. The pinned qualify() sample floor is left unmodified.
- [Round 70](ROUND-70.md) adds an offline BIN/SD lens-roster tool (`lens_roster.py`: list, size, swap) and a non-technical lens-profile guide; it only reads and rewrites host-side roster JSON. No bytes measured; the margin stays +392 and is still not proven.
- [Round 62](ROUND-62.md) checks that painting leaves the controller clock, notice and editors intact.
- [Round 61](ROUND-61.md) checks the Fn1 adapter at both ends of the pulse range on GNU MN10300.
- [Round 60](ROUND-60.md) measures the detached adapters and tests SD selection, BIN fallback, notices and distance labels on GNU MN10300.
- [Round 59](ROUND-59.md) checks the agreed design and historical replay separately in Chromium at three widths.
- [Round 58](ROUND-58.md) checks SD and BIN windows with the one-pulse minimum before filtering and replays four phase 4 tokens.
- [Round 55](ROUND-55.md) adds a regression for two keys pressed in different modes and records the Lumix procedures for owner review.
- [Round 54](ROUND-54.md) covers stored zero deviations and protection of the verified GNU engine.
- [Round 53](ROUND-53.md) compares GNU builds and checks the two-lens layout.
- [Round 52](ROUND-52.md) checks SD profile generation and BIN table sizes.
- [Round 51](ROUND-51.md) checks distance logs, manifest selection and the lock oracle.

## Round forty-five digest changes

**Olympus PEN-F E122 stock 3.1 build 3101, starting at `baf1fef`.**
On 2026-12-23 the owner chose automatic dismissal for the two settings
warnings. The [input contract](CONTROLLER.md#touch-shutter-and-focus-bracketing)
still requires ordered, coherent observations. After a refused Fn1 or
withdrawal from Snap, show the current cause. Both nonzero 427 modes
take priority over 864. With both off and no other interference, the
display returns to Off and Fn1 shows **Snap on/off**. Require fresh MF
clearance and one new press. Keep unrelated notices and input faults
under their existing recovery rules. The two [prototypes](../../docs/focus/pen-f/SNAP_FLOW.md)
exercise the same transition. They never restore a withdrawn Ready.

**Comparisons.** The [input oracle](CONTRACT-ORACLE.md#round-forty-five)
adds 285 histories, including Fn1 held while the warning changes.
The [readiness comparison](readiness/PLAN.md#round-forty-five) adds
176 histories. The five implementations agree on every event. The
new [integration record](integration-r45.json) retains the
[previous report](integration-r44.json) for comparison. Only the safety
group changes in the controller traces, adding ten histories and 120
events. Routing, console, stock observations, all native regression
groups and HSL hashes match. Two additional frames show Off and a new
request. Both rendered pages change with the UI source and frame data.

| Comparison | Scope |
| --- | --- |
| C1–C5, B4, R1–R4 | 77,328 histories and 332,504 steps per host adapter |
| Five readiness paths | 5,898 histories and 62,462 events each, 9,309 distinct GNU calls |
| GNU body with host inputs | 605 histories and 7,936 inputs |
| Controller and routing | 671 scenarios, 9,122 events and 2,692 routing cases |
| Compact inline and table copies | 35,321 events and 5,392 distinct GNU inputs each |
| Display | 148 frames and 296 LCD/EVF views at each of 320, 420 and 820 px in Chromium, plus 64 standalone replay frames |
| Stock regression | 788 integration checks, 1,105 focus cases, 291 deferred switch cases and 192 additional queue rotations |

**Size and ELF.** The 80-byte event and 108-byte state are unchanged.
After rejecting unknown levels, the emitter checks 0/3 for no setting
conflict and 6/9 for bracketing. All other valid levels have touch on.
The original function shrinks by eight bytes to 2,510. Each compact copy
grows by six to 1,813 inline and 1,700 with a separate 88-byte table.
The [loading report](../penf_snap_focus/calibration_loading/evidence.json)
changes only in controller size, hash and subtotals. Keep the v1
CRC-only format and [option A](code_space/README.md#first-version-and-later-sd-step).
Alignment costs eight more bytes in section 8. The small BIN and hybrid
estimates leave 1,464 and 460 bytes. The large hybrid shortfall changes
from 4,367 to 4,373 bytes. These estimates qualify no placement.

Claude built GNU mn10300-elf as, ld and objcopy from binutils-gdb
`87ffb882e0f4d73401a0746177ffabb8e8bbe4ac`. The [ELF build record](code_space/README.md#gnu-binutils-elf-check)
gives the configure options and `make all-gas all-ld all-binutils MAKEINFO=true`.
GNU as reports 2.47.50.20260923. The extracted tree was independently
checked here against `059d50a3cc76bd13dc10f21023863674e6da515c`.
The observed Googlesource archive SHA-256
`bbc70228f777bf7e73a73adf63f85f3ab6476cc4562bae67240e03b13d7fc5b1`
differs from the prior
`a5e7cd02f844bb2873c25e0ac8e9a5b50a72c3e8e6570a6b7821d2e4c21178ad`.
The [emulator builder](../../docs/tooling/EMULATOR.md#build) now verifies
the pristine extracted tree and records the actual archive digest.
Claude's successful `f3e8fdd` check left 92/52/44/32/88/80/80 bytes
for hybrid sections 1/2/3/4/5/6/8. The R45 repeat exited 0 for first,
hybrid and detached table, with hybrid margins of 92/52/44/32/88/80/72.

**Phase 0.** The [chart generator](../penf_snap_focus/physical/TEST-PLAN.md#lens-limits-for-printing)
defaults to the 17 mm and separates the 25, 45 and 14 mm sets.
All four exact minima remain pending without local specifications.
The [manual series](../penf_snap_focus/PHASE0-PLAN.md#m--manual-reference-series)
includes print detail, scale checks and measured depth targets for
3 and 5 m. No camera access, physical test or firmware output.

| Report | SHA-256 |
| --- | --- |
| Integration | `3ff8198a6691dc9b53ef8869471b4cf20696787053bd6fff38d7317aa83c9cfd` |
| Readiness | `d4084b263d2331df07edcd1b09ce4d9d28a81bd7db7663aba23fe18c53c8f31f` |
| Calibration loading | `f903abbc9996d38cdcd29c594afbf4a8564397c9153ad1916cd0d15c1352244d` |
| Code space | `141ff4fe942534a2177051b40a75e303e5e2448bad01580688e18f16fd112499` |
| Linked section captures | `491ffa7665b1e23b47b49f07a3d8386015cb2dfb5867785cf4b0479a9aa650b3` |

**Reproduction.** Run sequentially with the pinned local inputs.
On the shared macOS host wait for one-minute load below 10 before
running full offline CI once.

```sh
focus=research/penf_snap_focus
lab=research/penf_snap_integration
python3 -B -S tests/test_build_mn103_emulator.py
python3 -B -S "$focus/physical/test_focus_chart.py"
python3 -B docs/focus/pen-f/prototype/replay.py "$focus"
python3 -B "$lab/test_readiness.py" --native
python3 -B "$lab/test_records.py" --native
python3 -B "$lab/verify.py" --native
python3 -B "$focus/calibration_loading/probe.py" --compare
python3 -B "$lab/code_space/probe.py" --compare
python3 -B -S "$lab/code_space/link_layout.py" --compare
sh "$focus/run_focus_checks.sh" --compare
python3 -B -S "$lab/code_space/binutils_check.py" --build toolchains/mn103-binutils-build
sysctl -n vm.loadavg
python3 -B tools/ci_offline.py
```

## Round forty-four digest changes

**PEN-F E122 stock 3.1 build 3101, starting at `0883919`.** The owner
decided on 2026-12-23 that Snap v1 uses CRC only and ignores whole-file
damage. The card belongs to the owner. CRC detects accidental corruption
and provides no tamper protection. [Version two](../../ROADMAP.md#per-lens-calibration-before-the-second-lens)
can restore signature verification if a suitable stock routine or enough
space becomes available. These decisions supersede the earlier
experimental formats described in the historical entries below.

**Host format.** The [file](../penf_snap_focus/calibration_loading/README.md#file-proposal-and-failure-policy)
uses wire revision 4 to avoid reinterpreting earlier experimental
layouts. The 12-byte header, one to four 44-byte records and four-byte
CRC occupy 60 to 192 bytes. Check the mounted identity and BIN inventory
first. Invalid metadata disables both candidates even without a file.
A bad header, length, count, CRC or identity directory discards the file.
Check the entire directory before interpreting any row. A malformed
matching row blocks that lens before minimum filtering. Damage to a
different lens's rows cannot veto the current mount. All users of
`REJECTED` import the same package module.

Both [prototypes](../../docs/focus/pen-f/SNAP_FLOW.md) simulate plain SNAP
after file damage with BIN and **Lens not supported** without BIN.
A malformed matching row disables all seven positions. The [guide](USER-GUIDE.md)
explains these outcomes. The prototypes use distance lists only.

**Ready.** Use the smaller of the selected BIN or SD tolerance and a
valid caller limit. Reject invalid limits before the comparison. The
session defaults to the row limit. The raw body supplies that limit
on START. The reference preserves the ABI window and the existing GNU
controller checks it. With caller limit 5, the 1 m row at 100 ± 0
rejects pulse 104, including after retry. The 2 m row at 104 ± 0 accepts
it with fresh evidence. See [the 54 histories](readiness/PLAN.md#round-forty-four).
The D1 copy control now puts its original two-pulse limit on the
synthetic row so that it still isolates actual copy evidence.

**Verification.** The [input oracle](CONTRACT-ORACLE.md#round-forty-four)
covers 77,043 histories and 329,749 steps per adapter under C1–C5, B4
and R1–R4. The [readiness replay](readiness/coverage.json) covers
5,722 histories and 60,382 events per implementation. All five agree.
GNU executed 9,068 distinct calls and the GNU body matched 5,181 host
inputs in 320 histories. The [lock tests](test_lock_sequences.py)
check all 83 SD cases. Chromium passed 292 views at each of 320, 420
and 820 pixels. All 140 transport records passed on GNU. The 1,105
main and 291 deferred switch cases reproduced their saved reports
byte for byte. All 192 marked queue rotations passed separately.

**Digest changes.** The [new report](integration-r44.json) preserves
the [previous run](integration-evidence.json) as a separate file.
Nine routing groups and the console event stream changed in both
Python and GNU. Replaying with the old one-pulse body limit restored
their previous digests. The same change affects the 57 controller
events in `guarded_preferences`. The read-only banks stayed unchanged.
The prototype changes affect both rendered page hashes. The 146 frame
records, controller bytes, ABI and stock observations are unchanged.

| SHA-256 | Report |
| --- | --- |
| `2612cba588fcbf1004924de0dbededee4fbee01cc2f8b59b9229c7ff30e18def` | Previous integration |
| `06bdfc61818a3817a04de15d7cfc0cea7de0262ae14f0c207da182631a8a7594` | Round 44 integration |
| `d3e795ecb7693fae4e6a2334cc4c2c6b083294195cf04128d7dbfcccb1d84e86` | Readiness coverage |
| `76f98b0f2ff58c6895e95a9f23704d0ef3f8c913c331f056a6f4e9327e1c87b2` | Calibration loading |
| `e81e5c6322f35fc08072f14deee39daa7588ba98abea40cf5741cce6001232ae` | Code space |
| `d5954f58c95c9c5696b482081bf846e371c71c09d219bb2eed971cdb9540f56e` | Linked section captures |

**Space.** [SD option A](code_space/README.md#first-version-and-later-sd-step)
keeps the parser in section 3, English messages and offsets in 5 and
the inline controller in 8. Removing the 32-byte key reservation raises
section 5 slack to 88 and total slack to 468. Section 4 remains the
tightest at 32. The 64-byte reduction on the card saves no additional
code space. The sector buffer stays at 512 bytes. BIN still leaves
1,472 bytes. The large SD estimate exceeds capacity by 4,367 bytes.
The parser and other adapter sizes are reservations. No placement,
real SD reads, physical tests, HSL changes or firmware output.

**Reproduction.** Run each command separately from the repository root
with the pinned local inputs and GNU tools. The native integration
check compares each section with the new report. On the shared macOS
host, start the final offline CI run only below a one-minute load of 10.

```sh
focus=research/penf_snap_focus
lab=research/penf_snap_integration
python3 -B -S "$focus/calibration_loading/test_evidence.py" -v
python3 -B "$focus/calibration_loading/probe.py" --compare
python3 -B "$lab/test_readiness.py" --native
python3 -B "$lab/test_records.py" --native
python3 -B "$lab/verify.py" --native
python3 -B -S "$lab/code_space/probe.py" --compare
python3 -B -S "$lab/code_space/link_layout.py" --compare
sh "$focus/run_focus_checks.sh" --compare
sysctl -n vm.loadavg
python3 -B tools/ci_offline.py
```

## Round forty-three digest changes

**PEN-F E122 stock 3.1 build 3101 at `9f4540e`.** One matching record
with a first pair of (203, 1) and another of (200, 2) reproduced the
failure. The windows meet at 202. The [parser](../penf_snap_focus/calibration_loading/calibration_file.py)
returned `None` and the host selected the built-in 2 m row. The same
happened with (0, 1), (1, 2) and (65535, 1).

**Host fix.** The parser checks membership across the verified file
before a bad record can hide a later match. Rejection produces a
`REJECTED_SD` profile keyed to the mount. The existing source check
blocks both candidates for that key. The result is `(None, {})`, mask
zero and **Lens not supported** on Fn1 after a clean sample and
clearance. The [loading policy](../penf_snap_focus/calibration_loading/README.md#3-hybrid-staging-and-promotion)
treats a supplied file with unverifiable framing or trust as a rejection
because absence cannot be established. Only a missing file or a verified
inventory without that identity returns `None`. A valid empty or fully
filtered profile still permits BIN.

**Audit.** Both adapters and the direct readiness client use
`mount_profile`. The [file inputs](readiness/adapter_inputs.py) retain
every non-`None` result. The JSON lab fixture supplies synthetic rows
directly. The two manual pages model distance lists. Neither format
loads binary SD files. The reference and GNU controller receive a
mask and source through the unchanged ABI. File checks and trust
decisions run on the host. A non-binary identity stops before a key
can be formed.

| [Synthetic cases](../penf_snap_focus/calibration_loading/file_cases.py) | Count | Expected selection |
| --- | ---: | --- |
| Pulse, closed intervals, sibling records, duplicate, reserved or unsorted identities | 16 | Neither |
| Byte type, length, header fields, counts and CRC | 14 | Neither |
| Missing, refusing, non-boolean or failing verifier | 4 | Neither |
| Invalid built-in inventory or mounted identity | 9 | Neither |
| No file, no match, damage outside the mounted identity with no match, empty or below minimum | 5 | BIN |
| One usable SD row at 2 m | 1 | SD |

The [mount tests](../penf_snap_focus/calibration_loading/test_evidence.py)
also check 105 invalid window placements and all 128 valid presence
masks with a synthetic 1 m minimum.

**Comparisons.** The [input checks](CONTRACT-ORACLE.md#round-forty-three)
cover 76,965 histories and 328,527 steps per adapter with zero differences
under C1–C5, B4 and R1–R4. Both adapters retain the 112,048 anomalies
and 129,760 follow-up releases. The [readiness replay](readiness/PLAN.md#round-forty-three)
agrees across all five paths in 5,484 histories and 58,212 events each.
GNU executed 8,894 distinct inputs. The GNU body and logical session
also matched 242 histories with 3,959 inputs.

**Layout and limits.** Only the parser hash changes in the [space study](code_space/evidence.json).
The [detached captures](code_space/linked.json) update the study and
link probe hashes. Both compact copies match 35,202 calls each with
5,360 distinct inputs per copy. Every section retains its size and
hash. SD option A leaves 436 bytes overall and at least 32 per section.
The parser reservation has no executable behavior. [Offline CI](../../docs/tooling/OFFLINE_CHECKS.md)
lists the GNU-only link comparison as skipped. The saved integration
and native focus reports are unchanged. No physical tests, card reads,
production verifier, HSL changes or firmware output.

| SHA-256 prefix | At `9f4540e` | Round forty-three |
| --- | --- | --- |
| `calibration_loading/calibration_file.py` | `4aef21420270` | `3b8678c25878` |
| `calibration_loading/file_cases.py` | New | `e4fd5ceabb85` |
| `calibration_loading/test_evidence.py` | `8efebd62a097` | `c7ee99101d01` |
| `readiness/adapter_inputs.py` | `9d05e0e3e4aa` | `8276bc8d977b` |
| `readiness/histories.py` | `01dd279a6b88` | `317833dfa198` |
| `readiness/coverage.json` | `76f6ceeb6d36` | `67f16054044c` |
| `test_button_ownership.py` | `600a811bdc2c` | `88d267f75d36` |
| `test_lock_sequences.py` | `c013f080ac59` | `cfa4a3309f19` |
| `test_contract_oracle.py` | `e92c3922ab59` | `fc30233dab68` |
| `test_readiness.py` | `fa5c8a266999` | `ab2b34e4dc97` |
| `code_space/evidence.json` | `5c3f8ea11b75` | `2c6d0903da62` |
| `code_space/link_layout.py` | `8d29ec3eda23` | `79c23c803891` |
| `code_space/linked.json` | `084e2857ddab` | `03422ac07c2b` |
| `code_space/test_evidence.py` | `856fdecef44b` | `05ca44eddbee` |
| `tools/ci_offline.py` | `fa84619ff51e` | `691629a97d44` |
| `tests/test_ci_offline.py` | `98b820395dad` | `4da11a726289` |

### Reproduce round forty-three

Run serially with [the pinned inputs](../../REPRODUCING.md). The last
command includes the offline focus runner and the integration tests
with the local preview page.

```sh
lab=research/penf_snap_integration
python3 -B -S research/penf_snap_focus/calibration_loading/test_evidence.py -v
(cd "$lab" && python3 -B -m unittest -v test_button_ownership.ButtonHistories.test_fn1_after_file_selection test_lock_sequences.LockSequences.test_lock_services_follow_fn1_after_sd_filtering)
python3 -B "$lab/test_readiness.py" --native
python3 -B "$lab/test_records.py" --native
python3 -B research/penf_snap_focus/calibration_loading/probe.py --compare
python3 -B -S "$lab/code_space/probe.py" --compare
python3 -B -S "$lab/code_space/link_layout.py" --compare
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B tools/ci_offline.py
```

## Round forty-two digest changes

**Owner decision on 2026-12-23.** For PEN-F E122 stock 3.1 build 3101
at `482678e`, use [option A in the SD estimate](code_space/README.md#first-version-and-later-sd-step).
Move the 460-byte parser reservation from section 8 to 3. Move the
244-byte English message pool and its 16 bytes of offsets from 3 to 5.
Keep the BIN groups intact. This decision covers offline sizing only.

| SD section | Previous used / left | Option A used / left |
| --- | ---: | ---: |
| 3 | 1,052 / 244 | 1,252 / 44 |
| 5 | 932 / 316 | 1,192 / 56 |
| 8 | 2,268 / −380 | 1,808 / 80 |
| All seven interiors | 6,796 / 436 | 6,796 / 436 |

The [detached links](code_space/README.md#detached-links-on-gnu-mn10300)
match the small estimates in every section. Both designs have 32 bytes
left in section 4, the tightest interior. BIN uses 5,760 bytes and has
1,472 left. The older 456-byte SD margin used 20 fewer aligned controller
bytes. Both compact copies match the model in 35,202 calls each, including
5,360 distinct inputs per copy. The linked calls use synthetic observations
and the existing GNU simulator. Parser and adapter reservations have no
executable behavior. The [separate binutils check](code_space/binutils_check.py)
still needs the MN10300 assembler, linker and objcopy. No placement,
physical test, card I/O, firmware output or change to HSL is involved.

**Comparisons.** The [input oracle](CONTRACT-ORACLE.md#round-forty-one)
covers 76,818 histories and 326,224 steps per host adapter under C1–C5,
B4 and R1–R4. The [readiness replay](readiness/PLAN.md#round-forty-one)
matches 5,139 histories and 55,085 events per path with 8,892 distinct
GNU inputs. The 95 recovery, editor and SD histories also match on
1,656 host inputs. The 1,105 focus and 291 deferred switch cases
reproduce the saved reports byte for byte.

**Evidence.** The [space report](code_space/evidence.json) changes only
the SD groups, their local totals, the arithmetic fit flag and the budget
source hash. Both controller encodings, the integration and focus reports,
the stock interiors and all 30 observation windows retain their hashes.
The [new captures](code_space/linked.json) pin the simulator, study,
source and per-section hashes.

| SHA-256 | At `482678e` | Round forty-two |
| --- | --- | --- |
| `code_space/budget.py` | `d7f8c173c41e5124592bd89a28ec23a5871dec714b2a1f0aee3b68da8f97abec` | `dbe2f3759b4dbc7180f80a090f00dba2c7daaa8b949ad69a28de62c0fe826747` |
| `code_space/evidence.json` | `18909abc7ce324d70a9040632985d1701459864787972dd18eefa8755c6a0ddd` | `5c3f8ea11b7519799906b6d118bcf395bdae0557bc3695c2fe8b49e9efd27a8e` |
| `code_space/link_layout.py` | New | `8d29ec3eda23fc2f8f8b8e3775af7d9d856a275ababaa8e69fff74f552cdde51` |
| `code_space/linked.json` | New | `084e2857ddabfb24acef14ed08b1643eedb2d03e90f5004bf914b5231b917a0f` |

### Reproduce round forty-two

Run serially with the [local inputs](code_space/README.md#reproduction).
The final command includes the offline focus and integration checks.

```sh
lab=research/penf_snap_integration
python3 -B -S "$lab/code_space/test_evidence.py" -v
python3 -B -S "$lab/code_space/link_layout.py" --compare
python3 -B -S "$lab/code_space/probe.py" --compare
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B "$lab/test_readiness.py" --native
python3 -B "$lab/test_records.py" --native
python3 -B tools/ci_offline.py
```

## Round forty-one digest changes

**PEN-F E122 stock 3.1 build 3101 at `e3d7ed5`.** The previous
[mount lookup](../penf_snap_focus/snap_focus_calibration.py) treated a
row for the wrong lens as an empty SD record and returned BIN. It
could also select surviving rows from a damaged record. The lookup
now validates every SD row before excluding distances below the
minimum. A malformed row disables both sources for this identity.
The result is `(None, {})`, mask zero and **Lens not supported** on
Fn1 after clearance. The [file and host tests](../penf_snap_focus/calibration_loading/README.md#3-hybrid-staging-and-promotion)
cover both input orders and an unaffected second identity. A valid
empty or entirely below-minimum record still allows BIN. Any usable
row in a valid SD record selects SD alone.

**Remount and recovery.** An ordered observation with missing coverage
revokes clearance. A lens change clears an ordinary Fn1 refusal at
rest. An unnumbered sample instead latches an input fault. The
[session](../penf_snap_focus/snap_focus_session.py) and raw body keep
**Unavailable** across remount, Fn1 and a fresh sample. Pending bracket
work also needs independent reconciliation before the next manual
clearance. Both [manual pages](../../docs/focus/pen-f/SNAP_FLOW.md#grey-presets)
let the user send a sample without an ID separately from simulating
missing readings. Clearing the pending work control simulates the end
of that job. **Check sample and MF switch** simulates recovery and
leaves Snap off.

**Displays.** The controller preview used to return to Off when a
lens changed during **Focus error**, **Timed out** or **Out of tolerance**.
All three still own the selection. They now show **Unavailable** and
**Lens changed**. [DOM checks](dom_test.js) exercise each outcome,
hide both manual lens notices throughout replay and restore the
original notice on exit. Both prototypes grey all seven distances
when the SD profile repeats 0.3 m below a 1 m minimum alongside a
usable 2 m entry. Chromium checked 292 LCD/EVF views at each of 320,
420 and 820 px. Local checks of both standalone pages at those widths
and 1,280 px also covered damaged SD, idle remount and fault recovery.

**Comparisons.** The [input oracle](CONTRACT-ORACLE.md#round-forty-one)
adds 13 histories and 191 steps. Both adapters match all 76,818 histories
and 326,224 steps each. The paired generators retain 112,048 anomalies
and 129,760 follow-up releases per adapter. No divergences under C1–C5,
B4 or R1–R4. The [readiness replay](readiness/PLAN.md#round-forty-one)
adds 25 histories and 231 events. All five paths agree on 5,139 histories
and 55,085 events each. GNU executed 8,892 distinct inputs. The host
supplies the resolved mask and source. No controller ABI change was needed.
The GNU body and logical session also matched the input oracle on 95
recovery, editor and SD histories covering 1,656 inputs.

**Modeled execution and limits.** The 1,105 bounded focus cases and
291 deferred switch cases reproduced their saved reports byte for byte.
The 140 transport records passed on GNU. The [integration run](integration-evidence.json)
matched 661 controller scenarios, 9,002 events, 2,692 routing cases and
146 frames. Identical state and event pairs were reused within this
build only, with 5,396 distinct GNU inputs. The 215 stock cases, 788
regressions, 24 HSL hashes and 2,518-byte controller are unchanged.
Only the UI revision, UI hash, six source hashes and three rendered page
hashes changed in the integration report. The 62 embedded frames are
unchanged. Both [compact copies](code_space/README.md#reproduction)
matched 35,202 calls with 5,360 distinct inputs each. Only the integration
and probe hashes changed in the space study. Section 8 exceeded its SD
allowance by 380 bytes before [round forty-two](#round-forty-two-digest-changes).
No camera, card I/O, optical qualification or firmware output.

| SHA-256 prefix | At `e3d7ed5` | Round forty-one |
| --- | --- | --- |
| Profile selection | `e3ced13a4dc5` | `b750e828462e` |
| Calibration loading tests | `82bdede9d5fa` | `8efebd62a097` |
| Button oracle | `bcd91f91e048` | `5850aa0f6011` |
| Contract oracle | `64ff51b99e1f` | `84055ff6f1ad` |
| Contract tests | `c9a7fbdaf6f3` | `e92c3922ab59` |
| Readiness inputs | `794ae66b07ef` | `9d05e0e3e4aa` |
| Readiness histories | `6f4870c66cc3` | `01dd279a6b88` |
| Readiness coverage | `05e416329459` | `76f6ceeb6d36` |
| Standalone mockup | `5a107d50d314` | `a838fe261406` |
| UI source | `deb88762fcfd` | `dcd8f604ca5d` |
| Browser checks | `081e2e094d5c` | `e70992887ae9` |
| DOM checks | `a065fda04eec` | `fd5f1750c38f` |
| Standalone DOM tests | `5c03bf8975a5` | `b07dab89b046` |
| Preview | `6d6a297213ee` | `ad3b17452c37` |
| Integration evidence | `42daa3cbe796` | `2612cba588fc` |
| Code space probe | `26eacbf6c4b8` | `081a05c5e2cb` |
| Code space evidence | `d17a1d6d055d` | `18909abc7ce3` |

### Reproduce round forty-one

Use the [pinned 3101 image and engine](../../REPRODUCING.md) and run
the checks serially from the repository root. The [local viewport
check](../../docs/tooling/OFFLINE_CHECKS.md#local-viewport-checks)
needs Chrome Headless Shell. The last command includes the offline
focus checks, the input oracle, both DOM tests and the model replay.

```sh
lab=research/penf_snap_integration
python3 -B -S research/penf_snap_focus/calibration_loading/test_evidence.py
python3 -B docs/focus/pen-f/prototype/replay.py research/penf_snap_focus
(cd "$lab" && python3 -B -c 'from test_contract_oracle import Differential, Driver; Differential().check_idle_lens_notices(Driver(native=True))')
python3 -B "$lab/test_readiness.py" --native
python3 -B "$lab/test_records.py" --native
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B "$lab/verify.py" --native
python3 -B -S "$lab/code_space/probe.py" --compare
python3 -B tools/ci_offline.py browser
python3 -B tools/ci_offline.py
```

## Round forty digest changes

**PEN-F E122 stock 3.1 build 3101 at `b1ef410`.** Both DOM tests
reproduced the same failure before the fix. On the synthetic lens,
start at 5 m and select the grey 3 m row while Focusing. The selection
fails with **No calibration at 3 m**. The previous request ends.
Mounting the 17 mm used to leave **Unavailable** on screen. Both
[manual pages](../../docs/focus/pen-f/SNAP_FLOW.md#grey-presets)
now clear the notice, keep 5 m and show Off. A change during Focusing
or Ready still interrupts the attempt and reports **Lens changed**.
The [browser check](browser.js) restores the nominal 17 mm after the
empty and fully filtered SD controls.

The [input comparison](CONTRACT-ORACLE.md#round-forty) checks two
additional histories outside the generated totals. Both adapters match
the oracle at all 26 steps, including the raw body with the isolated GNU
controller. An unnumbered Fn1 press latches a fault that survives loss,
remount and a clean sample. Only fresh clearance resolves it in this
history. The manual pages do not inject input faults.

**Notice audit.** The [lock diagram](../../docs/focus/pen-f/assets/snap-locks.svg)
and its accessible description now agree with the [English catalogue](../penf_snap_focus/snap_focus_notices.py).
[The assignment test](afl_assignments/test_evidence.py) checks both
against **AFL blocked** and **Button blocked**. All 34 stock menu IDs
use the same text. The 72 routing cases include two invalid resource
pairs in Focusing and Ready. Icon fallback still depends on available
space. No stock menu tags, resource observations or recorded frames changed.

The repository review corrected the following language references.

- `RESEARCH.md`, `ROADMAP.md`, the [focus README](../penf_snap_focus/README.md),
  [status](../penf_snap_focus/SNAP-FOCUS-STATUS.md) and [offline plan](../penf_snap_focus/OFFLINE-PLAN.md)
  now describe English notices and the current text budget.
- The [menu study](../penf_snap_focus/MENU-STUDY.md), [Fn estimates](../penf_snap_focus/menu_trace/FN-ENTRY.md)
  and [variant checks](variants/README.md) cover English text after menu
  changes. The [superseded preset study](../penf_snap_focus/PERSISTENCE-AND-PRESETS.md#space-arithmetic)
  separates its original arithmetic from the current estimate.
- The [language inventory](afl_assignments/NOTICE.md#stock-inventory)
  and test inputs still identify the stock menu languages. The original
  mockup credit and earlier round records retain their historical context.

**Verification.** Both adapters matched the C1–C5, B4 and R1–R4
comparisons with zero divergences. The input oracle covers 76,805
histories and 326,033 steps per adapter. The paired generators retain
112,048 anomalies and 129,760 follow-up releases per adapter. The
[five readiness paths](readiness/PLAN.md#round-thirty-nine) agree on
5,114 histories and 54,854 events per path. GNU executed 8,878 distinct
inputs. The 62 embedded frames and 146 integration frames are unchanged.
Chromium checked 292 LCD/EVF views at each of 320, 420 and 820 px.
Separate local checks at those widths and 1,280 px exercised the
grey-row rejection, remount and touch refusal in both pages. Every
text box in the lock diagram stayed inside the SVG viewBox.

The [native run](integration-evidence.json) reproduced 661 controller
scenarios, 9,002 events, 2,692 routing cases, 215 stock cases, 788
regressions and 24 HSL hashes. Only the UI revision, UI hash, three
source hashes and three rendered page hashes changed in that report.
Both [compact copies](code_space/README.md#reproduction) matched 35,202
calls with 5,360 distinct inputs each. Only the integration and probe
hashes changed in the space report. The layout retained the 380-byte
excess in section 8 until [round forty-two](#round-forty-two-digest-changes). No
hardware tests, optical acceptance or firmware output.

| SHA-256 prefix | At `b1ef410` | Round forty |
| --- | --- | --- |
| Standalone mockup | `7bff145e616f` | `5a107d50d314` |
| UI source | `ff75bc4fac3c` | `deb88762fcfd` |
| Lock diagram | `3dfa3f24b465` | `ec6947bbf61d` |
| Browser checks | `0ee2fd185458` | `081e2e094d5c` |
| DOM checks | `1d4926a23702` | `a065fda04eec` |
| Standalone DOM tests | `a095a1d25bdc` | `5c03bf8975a5` |
| Contract tests | `929195a184f4` | `c9a7fbdaf6f3` |
| Assignment tests | `8acdd2c86752` | `2b3a8eb294f2` |
| Preview | `c37988cb1de0` | `6d6a297213ee` |
| Integration evidence | `48854cfcb27e` | `42daa3cbe796` |
| Code space probe | `36449b8ef18c` | `26eacbf6c4b8` |
| Code space evidence | `2a3579f2938d` | `d17a1d6d055d` |

### Reproduce round forty

Use the [pinned 3101 inputs](../../REPRODUCING.md) and run serially from
the root. The [browser checks](../../docs/tooling/OFFLINE_CHECKS.md#local-viewport-checks)
require Chrome Headless Shell. The last command includes the offline
focus checks and both DOM tests.

```sh
lab=research/penf_snap_integration
python3 -B docs/focus/pen-f/prototype/replay.py research/penf_snap_focus
python3 -B -S "$lab/afl_assignments/test_evidence.py"
(cd "$lab" && python3 -B -c 'from test_contract_oracle import Differential, Driver; Differential().check_idle_lens_notices(Driver(native=True))')
python3 -B "$lab/test_readiness.py" --native
python3 -B "$lab/test_records.py" --native
python3 -B "$lab/verify.py" --native
python3 -B -S "$lab/code_space/probe.py" --compare
python3 -B tools/ci_offline.py browser
python3 -B tools/ci_offline.py
```

## Round thirty-nine digest changes

**PEN-F E122 stock 3.1 build 3101 at `aed455c`.** With seven BIN rows for
lens `L` and an empty SD record for `L`, [mount_profile](../penf_snap_focus/snap_focus_calibration.py)
returned `("SD", {})`. Both adapters dropped the empty source and Fn1
reported **Lens not supported** even after a clean sample and clearance.
The same failure occurred with only 0.3 and 0.5 m below a synthetic 1 m
minimum. The lookup now filters each candidate before selecting the
first usable table. In both cases the host supplies mask `0x7f` and
`sd=0`. Fn1 starts at 2 m with **SNAP**. The first state is Focusing.

**Selection and controls.** Without a usable BIN profile either case
leaves mask zero and Fn1 reports **Lens not supported**. One usable
SD row selects only that row and shows **SNAP TEST**. The [file tests](../penf_snap_focus/calibration_loading/README.md#3-hybrid-staging-and-promotion)
check both input orders, absent slots, filtering and ambiguity. The
[button and lock comparisons](CONTRACT-ORACLE.md#round-thirty-nine)
cover label, mask, release ownership and focus takeover. The new
AEL and AFL paths exposed two stale outputs in the input oracle.
A sample cannot repeat a release service, and a competing focus job
supersedes a visible refusal. Both hosts match in 76,805 histories
and 326,033 steps each. The paired generators retain 112,048 anomalies
and 129,760 releases per adapter. No divergences under C1–C5, B4 or R1–R4.

**Readiness.** The [37 new histories](readiness/PLAN.md#round-thirty-nine)
add 355 events. All five paths agree with the independent oracle in
5,114 histories and 54,854 events per path. Each host also received
516,514 follow-up inputs. The isolated GNU run executed 8,878 distinct
inputs. The GNU body and logical session passed 82 recovery, editor
and SD histories with 1,465 steps each. The host resolves the profile.
The reference and GNU controller check its mask, source and requests
through the existing ABI. Neither reads a card.

**Reproduction and limits.** The 2,518-byte controller, 80-byte event
and 108-byte state are unchanged. The Python and bounded GNU replays
matched in 661 scenarios, 9,002 events and 2,692 routing cases. The
215 stock cases, 24 HSL hashes and 788 regression results are unchanged.
The [saved transport replay](test_records.py) also passed on GNU.
Both [compact copies](code_space/README.md#reproduction) matched 35,202
calls with 5,360 distinct inputs each. Only input hashes changed in
the space study. The 380-byte excess in section 8 persisted until
[round forty-two](#round-forty-two-digest-changes). No physical tests, qualified card reader,
optical acceptance, HSL changes or firmware output.

The [embedded replay](../../docs/focus/pen-f/prototype/replay.py) checks
62 frames, including a return to the built-in profile. The 146 integration
frames produce 292 LCD/EVF views at each of 320, 420 and 820 px in
Chromium. Both [prototypes](../../docs/focus/pen-f/SNAP_FLOW.md#grey-presets)
also passed the empty and filtered SD controls at those widths and 1,280 px.

| SHA-256 prefix | At `aed455c` | Round thirty-nine |
| --- | --- | --- |
| Profile selection | `8252c8d9d7c5` | `e3ced13a4dc5` |
| Button oracle | `a3ff47f46e58` | `bcd91f91e048` |
| Contract oracle | `dfe543c02ec7` | `64ff51b99e1f` |
| Readiness inputs | `057af603f238` | `794ae66b07ef` |
| Readiness histories | `03dd3515b0cb` | `6f4870c66cc3` |
| Readiness coverage | `6b34f9d3abb7` | `05e416329459` |
| Embedded replay | `119c2c3a4fec` | `6eaefb2a1938` |
| Standalone mockup | `ddbe182131a1` | `7bff145e616f` |
| UI source | `451592a2a0ff` | `ff75bc4fac3c` |
| Browser checks | `5f463dbbb6da` | `0ee2fd185458` |
| DOM checks | `34ec7b2e4421` | `1d4926a23702` |
| Preview | `2e11fb7edfff` | `c37988cb1de0` |
| Integration evidence | `d81834a8fabc` | `48854cfcb27e` |
| Code space probe | `1eb260c874bb` | `36449b8ef18c` |
| Code space evidence | `7f30b97e0adf` | `2a3579f2938d` |

### Reproduce round thirty-nine

Use the [pinned 3101 image and engine](../../REPRODUCING.md) and run
one command at a time from the root. The [local browser check](../../docs/tooling/OFFLINE_CHECKS.md#local-viewport-checks)
requires Chromium. The last command includes the offline focus runner.

```sh
lab=research/penf_snap_integration
python3 -B -S research/penf_snap_focus/calibration_loading/test_evidence.py
python3 -B docs/focus/pen-f/prototype/replay.py research/penf_snap_focus
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B "$lab/test_records.py" --native
python3 -B "$lab/test_readiness.py" --native
python3 -B "$lab/verify.py" --native
python3 -B -S "$lab/code_space/probe.py" --compare
python3 -B tools/ci_offline.py browser
python3 -B tools/ci_offline.py
```

## Round thirty-eight digest changes

**PEN-F E122 stock 3.1 build 3101 at `3c4149e`.** Save 3 m, restart
and mount a partial lens with 2 m available and 3 m missing. The two
[editors](CONTROLLER.md#availability-by-lens) used to replace the saved
record with 2 m on OK. They now compare the final distance with the
one displayed before editing. Changing only the Fn assignment, enabling
Snap at 2 m or confirming 2 m in AF/MF keeps the original bytes. Mount
the complete 17 mm profile to restore 3 m. Choosing 1 m supersedes it.
The 2 m case in `preference_lifecycle` no longer creates a record.
This accounts for the only changed routing digest.

**Which warning appears.** The [button oracle](button_oracle.py)
reported a shooting conflict when setup tried to enable an unchanged
grey 2 m. Both adapters already rejected the row. The [UI rule](../../docs/focus/pen-f/SNAP_UI_DESIGN.md#availability-by-lens)
requires **Unavailable** on a grey confirmation. The assignment still
applies. A usable row reaches the shooting checks, with touch shutter
first and focus bracketing second. Five pairs of controls compare these
outcomes. Neither setting changes and no request starts.

**Comparisons.** All five [readiness paths](readiness/PLAN.md#round-thirty-eight)
agree with the independent oracle in 5,077 histories and 54,499 events
each. Sixteen new histories add 160 events. Each host also received
512,777 follow-up inputs. The isolated GNU run used 8,838 distinct
inputs. The raw body with the GNU controller and the logical session
also passed 67 recovery and editor histories with 1,230 inputs each.
The [input comparison](CONTRACT-ORACLE.md#round-thirty-eight) includes
the deferred row in every observation. Both hosts match in 76,790
histories and 325,798 steps per adapter. The paired button and lock
tests retain 112,048 anomalies and 129,760 releases per adapter. No
divergences under C1–C5, B4 or R1–R4.

**Modeled execution and display.** The isolated controller is unchanged
at 2,518 bytes, with 80-byte events and 108-byte states. All 661
scenarios, 9,002 events and 2,692 routing cases matched. The full
comparison used the same 215 stock cases, 24 HSL hashes and 788
regression results. The [embedded replay](../../docs/focus/pen-f/prototype/replay.py)
retains 62 frames. The 146 integration frames and 292 views agree across
the Python, isolated GNU and modeled stock workflows. Chromium checked
all 292 views at each of 320, 420 and 820 px. Both desktop
[prototypes](../../docs/focus/pen-f/SNAP_FLOW.md#grey-presets) exercise
a deferred 3 m record and a changed distance. Both passed local
Chromium checks at 320, 420, 820 and 1,280 px. The strip mockup has
preassigned shortcuts and no setup menu.

**Placement and limits.** The [compact comparison](code_space/README.md)
retains the same sections and sizes. The inline and table copies each
matched 35,202 calls with 5,360 distinct inputs. The SD estimate exceeded
section 8 by 380 bytes before [round forty-two](#round-forty-two-digest-changes).
The store is volatile and the profiles are synthetic. No camera tests,
firmware output, physical storage qualification or optical acceptance.

| SHA-256 prefix | At `3c4149e` | Round thirty-eight |
| --- | --- | --- |
| Session | `c3401c748840` | `738e1614578a` |
| Body | `97a8c7a3fc5c` | `e7a0eacd4e9d` |
| Button oracle | `b84f96e68413` | `a3ff47f46e58` |
| Contract oracle | `bf7e860071a3` | `dfe543c02ec7` |
| Readiness oracle | `8e9dea5fb96c` | `69e1c6bb1dd9` |
| Readiness histories | `bf5e819f396d` | `03dd3515b0cb` |
| Readiness coverage | `528936cec374` | `6b34f9d3abb7` |
| Routing | `929c9622ecad` | `13cfbbaa9b2f` |
| Standalone mockup | `ea8e0cb8e894` | `ddbe182131a1` |
| UI source | `779f43670d14` | `451592a2a0ff` |
| DOM checks | `4a28a76267b0` | `34ec7b2e4421` |
| Preview | `b4c58dd01fd3` | `2e11fb7edfff` |
| Integration evidence | `4425de6668c6` | `d81834a8fabc` |
| Code space probe | `44d986bdd36c` | `1eb260c874bb` |
| Code space evidence | `38a37802f395` | `7f30b97e0adf` |

### Reproduce round thirty-eight

Use the [pinned 3101 image and engine](../../REPRODUCING.md).
Run from the root, one command at a time. The native readiness check
also replays the host histories on the GNU body. The last command
includes the input-free focus runner and verifies the pinned page.

```sh
lab=research/penf_snap_integration
python3 -B docs/focus/pen-f/prototype/replay.py research/penf_snap_focus
python3 -B "$lab/test_readiness.py" --native
python3 -B "$lab/verify.py" --controller-only
python3 -B "$lab/verify.py" --native
python3 -B -S "$lab/code_space/probe.py" --compare
python3 -B tools/ci_offline.py
```

## Round thirty-seven digest changes

**PEN-F E122 stock 3.1 build 3101 at `21134a1`.** An invalid observation
used to set `focus_pending` before the first mount and while idle.
The [controller](CONTROLLER.md#touch-shutter-and-focus-bracketing) now
revokes levels and clearance while retaining any existing conflict.
Without outstanding work, a complete drained reading on the settled
mount followed by fresh manual clearance allows Fn1. An interrupted
attempt, escaped work or messages 57–59 still require FOCUS_CLEAR
after the new reading. A missing reading cannot clear earlier AFL work.
Classify an interrupted attempt before the C4 withdrawal discards it.
Six missing or tied observations test that order from Off, Pending
and Ready. Only the idle cases can recover without reconciliation.

**Setup.** OK on an unchanged grey distance applies the Fn assignment
even without a lens. It preserves the saved bytes and any deferred
restore. An enable request still fails on a grey row. Changing the
draft to a grey row rejects the entire edit. The historical settings
preview also applies the scale indicator. Selecting None releases
both shortcuts, including their keyboard mappings. In the strip mockup
the shortcuts remain preassigned.

**Comparisons.** All five [readiness paths](readiness/PLAN.md#round-thirty-seven)
agree on 5,061 histories and 54,339 events each, including the outstanding
focus flag. The GNU replay used 8,730 distinct inputs. Each host also
received 511,161 follow-up inputs. Both hosts match the independent
[contract oracle](CONTRACT-ORACLE.md#round-thirty-seven) in 76,765
histories and 325,321 steps each. Four additional lock histories span
a coverage gap during a stock press. The paired generators retain
112,048 anomalies and 129,760 releases per adapter. No divergence
under C1–C5, B4 or R1–R4.

**Displays.** The [embedded replay](../../docs/focus/pen-f/prototype/replay.py)
checks 62 frames. The integration replay matches 146 frames across
Python, GNU and the workflow with modeled stock boundaries. Chromium
checked 292 LCD/EVF views at each of 320, 420 and 820 px, including
amber Focusing, green Ready and distinct error text. Both standalone
pages also passed local checks at these widths and 1,280 px. Try the
[grey preset sequence](../../docs/focus/pen-f/SNAP_FLOW.md#grey-presets).
Check that returning to a supported lens after **Lens not supported**
leaves Snap Off. In the [strip mockup](../../docs/focus/pen-f/prototype/snap-flow.html)
press Fn1 and then Fn2. Both key names inherit their button text colour
on the green background.

**Modeled execution.** The isolated controller grew from 2,485 to 2,518
bytes. Event and state sizes remain 80 and 108 bytes. Nine new safety
histories add 79 events. All 661 scenarios, 9,002 events and 2,692
routing cases matched on GNU MN10300. The run reused identical state
and event pairs within this build, with 5,396 distinct inputs. Only the
safety group changed among the controller trace digests. The 215 stock
observations, 24 HSL hashes and all 788 regression results are unchanged.
All 140 saved transport records also passed. After the C4 ordering
change, a second GNU run reproduced the controller decisions, routing,
console, stock workflow and rendered pages. The final accessibility
check clears both keyboard shortcuts on None. A further replay matched
every decision and frame, with new UI source and rendered page hashes.

**Static budget.** The [compact comparison](code_space/README.md)
measures 1,807 bytes inline and 1,694 with an 88-byte table.
Each compact copy matched 35,202 calls with 5,360 distinct GNU inputs.
The same section assignments leave 1,472 aligned bytes overall for BIN
and 436 for SD. Section 8 exceeded its SD allowance by 380 bytes.
The owner later selected [option A](#round-forty-two-digest-changes).
The [calibration loading estimate](../penf_snap_focus/calibration_loading/README.md)
changes only in controller size, hash and dependent totals. No placement,
device access, optical acceptance or firmware output. Real coverage,
focus cleanup, button routing and physical display delivery remain open.

| SHA-256 prefix | At `21134a1` | Round thirty-seven |
| --- | --- | --- |
| Controller | `7fac11f7b71f` | `024284685dc8` |
| Controller emitter | `d65d168c3aba` | `ad72266369ea` |
| Shared controls | `84975cdb58b3` | `75a2290b939c` |
| Session | `0f0a037a0a97` | `c3401c748840` |
| Body | `778a83b50281` | `97a8c7a3fc5c` |
| Readiness oracle | `2500a563a762` | `8e9dea5fb96c` |
| Readiness coverage | `4ff68d334e96` | `528936cec374` |
| Button oracle | `7866ce576757` | `b84f96e68413` |
| Contract oracle | `4deb4cbccb3a` | `bf7e860071a3` |
| Standalone mockup | `84a4206dd3ee` | `ea8e0cb8e894` |
| UI source | `73a5e9b1df99` | `779f43670d14` |
| Integration evidence | `e437e9ac4448` | `4425de6668c6` |
| Calibration loading | `eff86d9d155f` | `fba9d31dca62` |
| Code space probe | `fe1b253495a9` | `44d986bdd36c` |
| Code space evidence | `edf61c1e8e98` | `38a37802f395` |

### Reproduce round thirty-seven

Supply the [pinned 3101 image and engine](../../REPRODUCING.md).
Run from the root, one command at a time. The native readiness check
also sends all 729 steps from the 40 new input histories through
the GNU body. The browser check needs a local Chrome Headless Shell.

```sh
lab=research/penf_snap_integration
focus=research/penf_snap_focus
python3 -B docs/focus/pen-f/prototype/replay.py "$focus"
python3 -B "$lab/test_readiness.py" --native
python3 -B "$lab/test_records.py" --native
python3 -B "$lab/verify.py" --native
python3 -B "$lab/verify.py" --browser "$(command -v chrome-headless-shell)"
sh "$focus/run_focus_checks.sh" --compare
python3 -B "$focus/calibration_loading/probe.py" --compare
python3 -B "$lab/code_space/probe.py" --compare
python3 -B tools/ci_offline.py
```

## Round thirty-six digest changes

**PEN-F E122 stock 3.1 build 3101 at `66b8c23`.** On restart, the
offline body starts Off at 2 m. A saved distance, including infinity,
waits for the first profile containing that exact row. A further restart
or a grey choice preserves it. A new accepted choice supersedes it.
Validate setup before applying the button assignment, distance or
record. A grey confirmation still withdraws the attempt. The host
models storage in memory. The isolated controller only sees eligible
rows and selection events. No persistent slot is qualified.

**Shooting.** State and missing event levels default to 12 (unknown).
Fn1 before the first valid SAFETY sample refuses. The transport fixtures
supply an explicit drained sample and clearance. While Off without a
notice, ordered shooting messages, escaped work or incomplete drain
silently invalidate the evidence. An active selection or a visible
refusal becomes Unavailable. C4 still rejects malformed inputs. Follow
the [recovery sequence](CONTROLLER.md#touch-shutter-and-focus-bracketing)
before starting again.

The [static study](../penf_snap_focus/TOUCH-STUDY.md#what-the-three-modes-select)
identifies 427 = 2 as ON_UNSHOT and shows frame and AF actions. The
[bracket probe](../penf_snap_focus/TOUCH-MECHANISM.md#focus-bracketing-with-427-off)
exercises current and LIVE 427 at zero. With 864 enabled and prior
state 12, 57 and 59 remain possible. Release with 427 = 2 remains
**unknown**. Refuse both nonzero modes with the touch notice, ahead
of the bracket notice. Even 427 Off needs independent exclusion and
drain. No setting is written.

**Display.** Both prototypes and all LCD/EVF views use **SNAP TEST**.
The space has a candidate in all 34 surveyed indexes. English SD
labels and offsets still cost 34 bytes. Chromium checked 284 views
at each of 320, 420 and 820 px, including selected distances and green
controls. The [standalone mockup](../../docs/focus/pen-f/prototype/snap-flow.html)
offers an SD test profile with seven synthetic rows for the 17 mm f/1.8.
A separate local Chromium check at 320, 420, 820 and 1,280 px covered
the status and editor tags, horizontal bounds, 5 m restoration and
the touch AF refusal. Follow the [mockup steps](../../docs/focus/pen-f/SNAP_FLOW.md#grey-presets)
to repeat these observations. No card or physical lens was used.

**Oracles.** The [readiness replay](readiness/PLAN.md#round-thirty-six)
agrees on all 5,051 histories and 54,190 events per path across the
controller, session, body, reference and GNU MN10300. The replay uses
8,678 distinct GNU inputs and 510,151 follow-up inputs per host. The
[input contract](CONTRACT-ORACLE.md#round-thirty-six) agrees on 76,725
histories and 324,592 steps per adapter. The button oracle covers 28
new cold restores with grey setup and 54 histories holding Fn2 across
a shooting observation. The paired generators retain 112,048 anomalies
and 129,760 releases per adapter. No divergence under C1–C5, B4 or R1–R4.

**Modeled execution.** The controller grew from 2,463 to 2,485 bytes.
State and event sizes remain 108 and 80 bytes. GNU libsim matched 652
scenarios, 8,923 events, 2,692 routing cases and 142 frames. Identical
state and event pairs reuse their GNU result within a run. The 215 stock
observations, 24 HSL hashes and 1,105 saved transport results are unchanged.
All 788 regression checks passed. Only the protected preference digest
changed. The 57 events now check the 2 m fallback and restoration of
infinity after remount. The read-only bank snapshot stayed intact.
Both native display paths were replayed after the final UI changes.

**Static budget.** The [compact study](code_space/README.md#first-version-and-later-sd-step)
still measures 1,786 bytes inline. Both compact copies matched the model
on 35,115 calls each with 5,323 distinct GNU inputs. The BIN estimate
leaves 1,492 bytes overall. SD leaves 456 overall and exceeds section 8
by 360. The two alternatives move the parser to section 3 or 5 and move
one text group in the opposite direction. Their minimum margins are 32
and 20 bytes. They are arithmetic proposals only. No layout changed.
Observation costs, concurrent availability, physical safety and display
delivery remain open. No firmware, boot, update, calibration or HSL
behavior changed. No physical tests were run.

**Probe comparisons.** Calibration loading, touch bracketing and code
space matched the pinned reports byte for byte. Relative to `66b8c23`,
only the controller size, hash and dependent subtotals changed in the
calibration loading measurements. The code space study preserves stock
supply, all 30 observation windows, writable estimates and layout costs.

| SHA-256 prefix | At `66b8c23` | Round thirty-six |
| --- | --- | --- |
| Controller source | `dc1bdf011a7d` | `7fac11f7b71f` |
| Controller emitter | `813f581b1ca1` | `d65d168c3aba` |
| Shared controls | `743abd076ce2` | `84975cdb58b3` |
| Session | `b6df4b8c4771` | `0f0a037a0a97` |
| Body | `cc21adcecc68` | `778a83b50281` |
| Reference | `558a515f8ea4` | `87f2126e61e1` |
| Readiness oracle | `8a07fbfbaeda` | `2500a563a762` |
| Readiness coverage | `77a3e1c19fc4` | `4ff68d334e96` |
| Button oracle | `9ccd7aa275f5` | `7866ce576757` |
| Contract oracle | `0b8e9a1520d8` | `4deb4cbccb3a` |
| Calibration loading | `672b3b714755` | `eff86d9d155f` |
| Touch bracket | `ba855c829465` | `ba855c829465` |
| Standalone mockup | `685c5f3737ea` | `84a4206dd3ee` |
| UI source | `43e0964ffbdd` | `73a5e9b1df99` |
| Integration evidence | `98f678dece94` | `e437e9ac4448` |
| Code space probe | `10002c3ea955` | `fe1b253495a9` |
| Code space evidence | `0854d451d1d9` | `edf61c1e8e98` |

### Reproduce round thirty-six

With the [pinned inputs](../../REPRODUCING.md), run serially from the
repository root. The offline suite includes the focus and integration
checks. For local viewport checks, supply a Chromium executable with
`--browser PATH` to `verify.py`.

```sh
lab=research/penf_snap_integration
focus=research/penf_snap_focus
sh "$focus/run_focus_checks.sh" --compare
python3 -B "$focus/touch_bracket/probe.py" --compare
python3 -B "$focus/calibration_loading/probe.py" --compare
python3 -B "$lab/test_readiness.py" --native
python3 -B "$lab/test_records.py" --native
python3 -B "$lab/verify.py" --native
python3 -B "$lab/code_space/probe.py" --compare
python3 -B tools/ci_offline.py
```

## Round thirty-five digest changes

**PEN-F E122 stock 3.1 build 3101.** At `e277413`, confirming a
grey distance could replace the preference before eligibility was
checked. Setup, the AF/MF row, the strip and Fn2 now preserve the last
accepted distance and stored bytes. Only a matching row can be restored.
A rejected confirmation retires the attempt with **Unavailable**.
An assigned Fn1 press on an unsupported mounted lens shows **Lens not
supported**. A remount invalidates the previous selection.

**Profiles and display.** A qualified SD record replaces BIN only for
its exact identity. Absent SD rows stay absent. Both adapters label
the status **SNAP TEST** and mark the menu and strip **TEST**. The
[host file proposal](../penf_snap_focus/calibration_loading/README.md#file-proposal-and-failure-policy)
requires an independent verifier. No card reader or trust service is
bound. All Snap notices are English across the 34 stock menu IDs.

**Shooting.** The [shared input clock](CONTROLLER.md#touch-shutter-and-focus-bracketing)
orders stock observations. Refuse activation at 427 = 1 or 864 = 1,
with touch first if both are On. Withdraw on level or configuration
changes, messages 57–59, escaped work or lost coverage. Status 69
invalidates the sample. Require independent bracket drain, including
lens requests, before Ready. A zero count alone is insufficient. The
model makes zero setting writes. Older synthetic traces supply a
continuous drained Off fixture. Once explicit observation begins,
context loss requires fresh evidence. Continuous monitoring, real
queue drain, timing, physical lens accuracy and panel delivery remain
open. There were no physical tests.

**Differential checks.** The [readiness generator](readiness/PLAN.md)
adds 122 histories. The five paths agree on 5,024 histories and 48,659
events each, with 8,519 distinct GNU inputs and 507,424 follow-up
inputs per host adapter. The [contract comparison](CONTRACT-ORACLE.md#round-thirty-five)
adds 159 histories and 1,797 steps, reaching 76,677 histories and
323,614 steps per adapter. The button tests add 48 histories with a held Fn2. The button and
lock tests retain 112,048
anomalies and 129,760 releases per adapter under C1–C5, B4 and R1–R4.

**Modeled execution.** The controller grew from 1,982 to 2,463 bytes.
Event and state now occupy 80 and 108 bytes. The GNU replay covers 645
scenarios, 8,174 events and 2,692 routing cases. Both display paths
agree on 138 frames. Chromium checked all 276 LCD/EVF views at each of
320, 420 and 820 px. All 786 regression checks passed. The stock
evidence and 24 HSL hashes match `e277413`. The two changed regression
digests cover the five intentional memory faults in the rebuilt code
and 55 packed states with read-only banks. The bank snapshot was
unchanged throughout.

**Static budget.** The [inline copy](code_space/README.md#what-was-measured)
uses 1,786 bytes. Of the 7,232 candidate bytes, the aligned BIN plan
leaves 1,492 in total and 32 in the tightest section. Adding SD leaves
456 in total but exceeds section 8 by 360. Neither layout qualifies
for use. Both compact copies matched the model on 32,781 calls each,
including 5,231 distinct GNU inputs. All English notices have candidate
glyphs. None of the 34 surveyed indexes included the former separator
U+00B7. Round thirty-six uses a space. Physical rendering remains open. The stock HSL behavior and boot,
update and calibration paths are unchanged.

**Probe comparisons.** The calibration loading, menu trace and touch
bracket probes matched the saved reports byte for byte. The regenerated
code space report retains the same stock supply, observation windows
and component hashes. The controller, English budget, font findings,
replay and integration pin changed with this design.

| SHA-256 prefix | At `e277413` | Round thirty-five |
| --- | --- | --- |
| Controller source | `e2f3fece2d4d` | `dc1bdf011a7d` |
| Controller emitter | `b042e4cd3f22` | `813f581b1ca1` |
| Shared controls | `3a7f451b0f5b` | `743abd076ce2` |
| Session | `98109d9d8940` | `b6df4b8c4771` |
| Body | `8eedcd3e5182` | `cc21adcecc68` |
| Reference | `c02152c87c87` | `558a515f8ea4` |
| Readiness oracle | `0908d5c5b8d7` | `8a07fbfbaeda` |
| Readiness coverage | `a86575d2485c` | `77a3e1c19fc4` |
| Button oracle | `f44eb9a85ee9` | `9ccd7aa275f5` |
| Contract oracle | `5acc97c0f9f3` | `0b8e9a1520d8` |
| Calibration parser | `a53d97cb2505` | `4aef21420270` |
| Calibration loading | `c1c418450ebe` | `672b3b714755` |
| Standalone mockup | `2ed5a0d34615` | `c9e2dba9b4f7` |
| UI source | `07260c50738f` | `43e0964ffbdd` |
| Integration evidence | `0c797eeda24f` | `98f678dece94` |
| Code space probe | `f15561401161` | `10002c3ea955` |
| Code space evidence | `89b7c1dd41b1` | `0854d451d1d9` |

### Reproduce round thirty-five

With the [pinned inputs](../../REPRODUCING.md), run serially from the
repository root. The [full report procedure](#reproduce-the-current-report)
also checks the stock snapshots and coexistence evidence.

```sh
lab=research/penf_snap_integration
focus=research/penf_snap_focus
sh "$focus/run_focus_checks.sh" --offline
python3 -B "$focus/calibration_loading/probe.py" --compare
python3 -B "$focus/menu_trace/probe.py" --compare
python3 -B "$focus/touch_bracket/probe.py" --compare
python3 -B "$lab/test_readiness.py" --native Readiness.test_generated_gnu
python3 -B "$lab/test_records.py" --native
python3 -B "$lab/code_space/probe.py" --compare
sh "$focus/run_focus_checks.sh" --compare
python3 -B "$lab/verify.py" --native
python3 -B tools/ci_offline.py
```

## Round thirty-four digest changes

**PEN-F E122 stock 3.1 build 3101, offline only.** At `22de60b` a
strip step from 1 m towards 0.3 m could withdraw Snap at a missing
0.5 m row. The [live strip](../../docs/focus/pen-f/SNAP_UI_DESIGN.md#availability-by-lens)
now goes straight to 0.3 m. Another left step preserves the request,
deadline and any confirmation. Fn2 cycling also skips unavailable rows
and wraps. A menu confirmation or restored distance still requires an
exact eligible row. The 14 mm preview has no eligible rows.

**Ownership.** A controller clock rollback could leave the strip, AF/MF
editor or setup draft open after focus returned to stock. Both adapters
now close editors on withdrawal. The [contract comparison](CONTRACT-ORACLE.md#round-thirty-four)
adds 12 histories and 148 steps with and without a held arrow. A held
press keeps its owner. New arrow and dial inputs go to stock. Both
adapters match in 76,518 histories and 321,817 steps each. The
[button tests](test_button_ownership.py) add 2,688 navigation histories
covering every seven-bit mask. C1–C5, B4 and R1–R4 still cover 112,048
anomalies and 129,760 subsequent releases per adapter.

**Five entry points.** The [readiness generator](readiness/histories.py)
adds 42 histories and 595 events. For each eligible start on the partial,
two-row and single-row fixtures, step twice from Pending or Ready.
Both host adapters receive simulated key presses and releases. The independent
[oracle](readiness/oracle.py) predicts the corresponding START for the
Python controller, reference and GNU MN10300 controller. For an unchanged
distance the harness sends a separate TICK and verifies that the keys
submit nothing. All five agree across 4,902 histories and 47,181 events
each, including 8,116 distinct GNU inputs. The host checks add 495,102
follow-up inputs per adapter. There were zero divergences.

**Host file proposal.** [Version 3](../penf_snap_focus/calibration_loading/README.md#file-proposal-and-failure-policy)
reserves the pair `(0, 0)` for absence. A missing slot returns `None`
and has no acceptance interval. One missing 0.3 m row gives `0x7e`
in the synthetic 45 mm example. Two missing rows and seven missing
rows give `0x3d` and `0x00` in the other fixtures. Versions 1 and 2
are rejected. The 44-byte record and 256-byte file limit remain
unchanged. The [budget check](../penf_snap_focus/calibration_loading/probe.py)
still expected the 1,932-byte controller at the start of this round.
It now measures the 1,982-byte build already present at `22de60b`.
The saved-size test checks the integration report's controller hash
and size as well. The 1,888-byte interior falls short by 94 bytes.
Only the budget fields changed in the loading report. No camera storage
or loader was modified.

**Bounded GNU evidence.** The [integration run](integration-evidence.json)
keeps the same 1,982-byte controller, 589 scenarios, 7,667 events,
2,692 routing cases and 786 regression checks. It reused results for
identical packed state and event bytes within this build only (5,131
distinct inputs). Stock observations, 24 HSL hashes and all regression
digests match `22de60b`. The updated [lens scenario](workflow.py) shows
the jump across 3 m and the limit at 1 m. All 140 frame records agree
across Python and GNU, yielding 280 LCD/EVF views. Chromium checked all
280 at each of 320, 420 and 820 px. The HTML digests
begin `dc446acf735e` and `61074503a9d5`. The two [compact variants](code_space/README.md#what-was-measured)
each matched over 32,246 calls with 5,102 distinct inputs. No physical tests ran.
Lens identity, travel, optical results, input delivery and physical
display behaviour remain open.

| SHA-256 prefix | At `22de60b` | Round thirty-four |
| --- | --- | --- |
| Shared controls | `3a7c0e0af2e3` | `3a7f451b0f5b` |
| Session | `403aa768a8fa` | `98109d9d8940` |
| Body | `cae08b340d48` | `8eedcd3e5182` |
| Readiness oracle | `d94455a74f89` | `0908d5c5b8d7` |
| Readiness coverage | `49f6d168179f` | `a86575d2485c` |
| Button oracle | `682e10937ef8` | `f44eb9a85ee9` |
| Contract oracle | `57871222f818` | `5acc97c0f9f3` |
| Calibration parser | `07bfa0b2fbc8` | `a53d97cb2505` |
| Calibration loading | `bf7cd34144a4` | `c1c418450ebe` |
| Standalone mockup | `f6ee9952f841` | `2ed5a0d34615` |
| UI source | `84df790b4109` | `07260c50738f` |
| Integration evidence | `2a51fc852278` | `0c797eeda24f` |
| Code space probe | `99120de45aa8` | `f15561401161` |
| Code space evidence | `7e953c7e0c42` | `89b7c1dd41b1` |

### Reproduce round thirty-four

Use the [pinned inputs](../../REPRODUCING.md) and run serially from the
root. The [full report procedure](#reproduce-the-current-report)
replays each GNU call without reuse.

```sh
lab=research/penf_snap_integration
python3 -B docs/focus/pen-f/prototype/replay.py research/penf_snap_focus
python3 -B -S research/penf_snap_focus/calibration_loading/test_evidence.py
python3 -B research/penf_snap_focus/calibration_loading/probe.py --compare
python3 -B "$lab/test_readiness.py" --native Readiness.test_fn2_preserves_unavailable_until_fn1 Readiness.test_generated_gnu
python3 -B "$lab/test_records.py" --native
python3 -B -S "$lab/code_space/probe.py" --compare
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B "$lab/verify.py"
python3 -B tools/ci_offline.py
```

## Round thirty-three digest changes

**Per-lens model for PEN-F E122 3101.** At `1b76ffa` the virtual body
and the logical session used different ways of supplying calibration.
Both now snapshot [rows by identity](CONTROLLER.md#availability-by-lens)
on mount. A change of lens discards the editor and old evidence. An
active request is withdrawn, even if the new lens has a row for the
same distance. A fresh switch observation and request are required.

| Model input | Eligible distances in metres | ATTACH mask |
| --- | --- | --- |
| [First-generation 17 mm f/1.8](nominal-presets.json), nominal test rows only | 0.3, 0.5, 1, 2, 3, 5, ∞ | `0x7f` |
| [Synthetic partial fixture](workflow.py), 1 m minimum and missing 3 m row | 1, 2, 5, ∞ | `0x6c` |
| Unknown, absent or ambiguous profile | None | `0x00` |

The [stock ID copy](../penf_snap_focus/clutch_source/README.md#from-a-lens-response-to-a-level)
establishes a six-byte field. No numeric lens ID, travel bound or
measured pulse follows from this observation. Identity is injected at
the adapter boundary. The local JSON fixture changes no firmware or SD
format. There were no physical tests. ID mapping, travel, repeatability,
dial and button delivery, the two real displays and optical focus remain
open.

**Oracle comparisons.** The [readiness generator](readiness/histories.py)
adds 21 mount cases and 42 swaps across all seven distances. The strip
marker is a tick on the transport interface. Actual Fn2 presses, live
step changes and AF/MF edits run separately through both adapters.
The Python controller, logical session, raw body, reference and GNU
controller agree with the [independent oracle](readiness/oracle.py)
over 4,860 histories and 46,586 events each. This includes 7,764 distinct
GNU inputs, 10 zero-ID closures and 490,860 follow-up adapter inputs.
The [contract](CONTRACT-ORACLE.md#round-thirty-three) adds 324 histories
and 5,652 steps. Both adapters match all 76,506 histories and 321,669
steps each. The [button tests](test_button_ownership.py) add 48 histories.
C1–C5, B4 and R1–R4 still cover 112,048 anomalies and 129,760 subsequent
releases per adapter with zero differences.

**Virtual controls and displays.** The [eight new frames](workflow.py)
show the same eligibility in the live strip and AF/MF row. Grey choices
give Unavailable, cancel the old confirmation and issue no lens move.
The historical cycling shortcut remains the console default. Select
`strip` for the live controls. Chromium checked all 280 LCD/EVF views
at each of 320, 420 and 820 px, including grey text and cursor bounds.
The [standalone mockup](../../docs/focus/pen-f/prototype/snap-flow.html)
also cancels its confirmation timer on rejection or lens change.

**Bounded GNU MN10300 execution.** The [controller](native_controller.py)
uses 96 bytes of state, 72 bytes of input and 1,982 bytes of code.
The [replay](integration-evidence.json) adds 28 tests of the eligibility mask, giving
589 scenarios, 7,667 events, 2,692 routing cases and 140 display frames.
The native run reused results only for identical packed state and event
bytes within the same isolated build (5,130 distinct inputs). Stock
evidence, all 24 HSL source hashes and the saved focus comparison remain
unchanged. Of 786 regression checks, only the digest for the 55 guarded
preference events changes with the controller records. The 140 saved
transport records also pass. Python and GNU HTML hashes now begin
`f221b429b1c6` and `7b13ce7adf18`.

The [compact copies](code_space/README.md#what-was-measured) each
matched in 32,245 calls with 5,101 distinct inputs. The inline variant
is 1,428 bytes. The table variant needs 1,315 bytes of code and 88
bytes of data. The illustrative hybrid layout now exhausts section 8.
No space is qualified for use.

| SHA-256 prefix | At `1b76ffa` | Round thirty-three |
| --- | --- | --- |
| Nominal profiles | `absent` | `f6d5df62cbf0` |
| Readiness coverage | `1ac4452fa41b` | `49f6d168179f` |
| UI source | `a412d27b9e34` | `84df790b4109` |
| Controller builder | `1d9341a9f237` | `b042e4cd3f22` |
| Button oracle | `cae2d1a33b79` | `682e10937ef8` |
| Contract oracle | `f7ba94e6d265` | `57871222f818` |
| Integration evidence | `dcd4d862432e` | `2a51fc852278` |
| Code space probe | `278d22a23ac8` | `99120de45aa8` |
| Code space evidence | `a31645007eb4` | `7e953c7e0c42` |

### Reproduce round thirty-three

Use the [pinned inputs](../../REPRODUCING.md) and the [native report
procedure](#reproduce-the-current-report). Run the comparisons serially.
The full native report command replays every call without memoization.

```sh
lab=research/penf_snap_integration
python3 -B "$lab/lab.py" strip fn1 fn2 right unknown clear distance left ok
python3 -B docs/focus/pen-f/prototype/replay.py research/penf_snap_focus
python3 -B "$lab/test_readiness.py" --native Readiness.test_fn2_preserves_unavailable_until_fn1 Readiness.test_generated_gnu
python3 -B "$lab/test_records.py" --native
python3 -B -S "$lab/code_space/probe.py" --compare
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B "$lab/verify.py"
python3 -B tools/ci_offline.py
```

## Round thirty-two digest changes

**Host simulation for PEN-F E122 3101.** At `40a82d7`, the
[button oracle](button_oracle.py) predicted two wrong outcomes when
enabling Snap in setup after the MF clutch interrupted Ready. With a
fresh clear level it kept Unavailable at 2 m. With the clutch still
engaged it predicted Pending after a change to 3 m. Both adapters
already agreed. The oracle now treats an ordinary Unavailable notice
as inactive on OK and checks clearance on every request.

| Clutch on OK | Keep 2 m | Change to 3 m |
| --- | --- | --- |
| Released and observed clear | Focusing | Focusing |
| Engaged | Unavailable | Unavailable |

The [raw body test](test_body.py) checks for exactly one START with
the committed distance. The [logical session test](../penf_snap_focus/test_snap_focus_session.py)
checks that only a cleared session returns a target. Both withhold
Ready. The [button tests](test_button_ownership.py) add 40 histories.
The [independent contract](CONTRACT-ORACLE.md#round-thirty-two) adds
216 histories and 3,132 steps, covering cancellation, Fn1 held through
exit, sleep, lens changes, REC, AFL and malformed OK. Both adapters
matched all 76,182 histories and 316,017 steps each. The C1–C5, B4
and R1–R4 sweeps still check 112,048 anomalies and 129,760 subsequent
releases per adapter.

**Nominal presets.** The [workflow](workflow.py) already supplied
110, 93 and 107 synthetic pulses for 300, 500 and 3000 mm respectively.
It now builds one row per declared preset. The [paired readiness
inputs](test_readiness.py) use all seven rows while the historical
comparison keeps its 2 m fixture. Fourteen paired retries check the
complete table and a separate fixture missing all three rows.
The [single-row omissions](test_body.py) still withdraw an earlier
Ready indication. All seven distances remain nominal, pending physical
calibration. A future [lens profile](CONTROLLER.md#identity-time-and-decisions)
may disable individual distances. No per-lens profiles or optical
measurements were added.

**Desktop preview.** The [prototype](../../docs/focus/pen-f/prototype/index.html)
now defines the Fn1 dismissal action, label and help. [Preview generation](preview.py)
no longer substitutes them. A [standalone DOM test](test_lab.py) verifies
that dismissal leaves the request counter unchanged at either clutch
level. The 54 embedded session frames are unchanged.
Chromium checked 264 LCD/EVF views at each of 320, 420 and 820 px.
The manual HTML settings dialog still disables its enable checkbox
while Unavailable. Use the [console](README.md#try-it) for the setup
retry cases above.
Physical button delivery, display behavior and focus remain unverified.

**Bounded GNU MN10300 execution.** The [integration report](integration-evidence.json)
retains the previous controller and native results, including 561 scenarios,
7,415 events, 2,692 routing cases, 132 frames and 786 regressions.
The 24 HSL source hashes matched. The generated Python and GNU HTML
hashes remain `79440e69e029` and `26ab9c6005f7` respectively.
Both [compact copies](code_space/evidence.json) matched the model
in 31,973 calls each, including 4,948 distinct inputs per copy.
Only the integration and probe hashes changed in that report.
The [readiness replay](readiness/coverage.json) matched across
4,797 histories, 45,662 events and 7,387 distinct GNU calls. Its
484,497 follow-up inputs compare the two host adapters separately.
The [transport comparison](test_records.py) passed all 140 saved records.

| SHA-256 prefix | At `40a82d7` | Round thirty-two |
| --- | --- | --- |
| `button_oracle.py` | `0207c21226e2` | `cae2d1a33b79` |
| `contract_oracle.py` | `34d5b82b9f6e` | `f7ba94e6d265` |
| `workflow.py` | `751b9e0377a0` | `f944e4787621` |
| `preview.py` | `98077b64cf64` | `8e51e3202943` |
| UI source | `d8759ab3e1c7` | `a412d27b9e34` |
| `integration-evidence.json` | `2c52c8926fe0` | `dcd4d862432e` |
| `code_space/probe.py` | `bb03132d9c6e` | `278d22a23ac8` |
| `code_space/evidence.json` | `0b68f952d464` | `a31645007eb4` |

Use the [native report procedure](#reproduce-the-current-report)
and run the checks serially with the [pinned inputs](../../REPRODUCING.md).
The first two commands reproduce the 2 m case with and without clearance.

```sh
lab=research/penf_snap_integration
python3 -B "$lab/lab.py" fn1 manual clear setup right ok
python3 -B "$lab/lab.py" fn1 manual setup right ok
python3 -B docs/focus/pen-f/prototype/replay.py research/penf_snap_focus
python3 -B "$lab/test_readiness.py" --native Readiness.test_fn2_preserves_unavailable_until_fn1 Readiness.test_generated_gnu
python3 -B "$lab/test_records.py" --native
python3 -B -S "$lab/code_space/probe.py" --compare
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B tools/ci_offline.py
```

## Round thirty-one digest changes

At `fcda4c0`, a first Fn1 press with the MF clutch engaged showed
**Unavailable** at 2 m. Fn2 advanced to 3 m and hid the notice.
[SnapFocusSession](../penf_snap_focus/snap_focus_session.py) cleared its
notice directly. [Body](body.py) sent DISABLE. Both now keep the
[ordinary notice](CONTROLLER.md#fn1-and-fn2-as-snap-shortcuts) visible
through Fn2 down, repeat, long and up. Fn1 dismisses it without starting
a request. C4 faults still require independent recovery.

The [independent contract](CONTRACT-ORACLE.md#round-thirty-one) adds
six histories. Each adapter previously differed from the corrected
oracle on 51 of the 61 new steps. Both now agree on all 75,966 histories
and 312,885 steps each. The [button check](test_button_ownership.py)
also covers setup entry and cancellation after Fn2. The button and lock
sweeps retain 112,048 anomalies and 129,760 subsequent releases per
adapter under C1–C5, B4 and R1–R4.

**Modeled execution.** The [readiness test](test_readiness.py) compares
the Python controller, session, body, reference and isolated GNU MN10300
controller with the independent oracle. The blocked selection produces
ATTACH, SWITCH, START and finally DISABLE on Fn1. Fn2 adds no controller
event in between. This case is separate from the [generated replay](readiness/coverage.json)
of 4,797 histories, 45,662 events, 484,497 paired host inputs and
7,387 distinct GNU calls. Both comparisons passed.

**Stock 3101 with synthetic inputs.** The [single control trial](../penf_snap_focus/menu_trace/FN-ENTRY.md#one-strip-with-seven-values)
starts at index 3 (2 m). Each dial traverses the seven presets and
returns to 2 m. Only the strip and estimate changed in the report.
The estimated incremental data fell from 1,080 to 1,038 bytes and the
observed constructor requests from 562 to 550 bytes. The [calibration
loading report](../penf_snap_focus/calibration_loading/evidence.json)
matched byte for byte. The [overlay comparison](../penf_snap_focus/MENU-STUDY.md#reproduce-the-overlay-checks)
matched its static scan and 76 GNU cases. Physical switch state, button
delivery, display behavior and optical acceptance remain open. No camera
test ran.

The [integration run](integration-evidence.json) matched the previous
561 scenarios, 7,415 events, 2,692 routing cases, 132 frames, 786
regressions and 24 HSL source hashes. The [transport replay](test_records.py)
checked 140 records. The [focus comparison](../penf_snap_focus/README.md#reproduce-the-native-results)
matched 1,105 main cases and 291 deferred switch cases byte for byte,
plus 192 marked queue rotations.

The [prototype](../../docs/focus/pen-f/prototype/index.html) also hid
Unavailable on a distance change. Its manual control now preserves the
notice. Regenerating the embedded replay changed the session source hash
and left all 54 frames intact. The [DOM](dom_test.js) and [Chromium](browser.js)
checks verify Fn2 at 3 m with the clutch engaged. They expect 5 m,
Unavailable and no new request. Chromium checked 264 LCD/EVF views at
each of 320, 420 and 820 px.

The [space study](code_space/evidence.json) ran once. Both compact
copies matched model digest `ea13c4eb1639` over 31,973 calls each,
including 4,948 distinct inputs per copy. After the preview fix, the
verifier rendered the same confirmed frame records again for both
Python and GNU pages. The controller, traces, routing, frame counts
and scenario hashes used by the space study were unchanged. Only the
integration and probe source hashes needed refreshing in its report.
No placement is qualified.

| SHA-256 prefix | At `fcda4c0` | Round thirty-one |
| --- | --- | --- |
| `snap_focus_session.py` | `ddcd19edf77d` | `c9de5bd69b45` |
| `body.py` | `1fe94a39eb1a` | `16d76c9741cf` |
| `button_oracle.py` | `9ce9b4f88a21` | `0207c21226e2` |
| `contract_oracle.py` | `e88685f3c98b` | `34d5b82b9f6e` |
| `menu_trace/fn-entry.json` | `fb753ba9e8ba` | `0c1030e1ba1f` |
| UI source | `58e094bd0140` | `d8759ab3e1c7` |
| Python HTML | `de7f3010afcd` | `79440e69e029` |
| GNU HTML | `662c5608d7a3` | `26ab9c6005f7` |
| `integration-evidence.json` | `5affab0979cf` | `2c52c8926fe0` |
| `code_space/probe.py` | `303a852b4698` | `bb03132d9c6e` |
| `code_space/evidence.json` | `8c0a9f1ae41b` | `0b68f952d464` |

Use the [native report procedure](#reproduce-the-current-report)
and run these commands serially from the repository root with the
[pinned inputs](../../REPRODUCING.md).

```sh
f=research/penf_snap_focus
lab=research/penf_snap_integration
python3 -B docs/focus/pen-f/prototype/replay.py "$f"
python3 -B "$f/calibration_loading/probe.py" --compare
python3 -B -S "$f/menu_trace/overlay.py" --compare
python3 -B -S "$f/menu_trace/fn_entry.py" --compare
python3 -B "$lab/test_readiness.py" --native Readiness.test_fn2_preserves_unavailable_until_fn1 Readiness.test_generated_gnu
python3 -B "$lab/test_records.py" --native
python3 -B -S "$lab/code_space/probe.py" --compare
sh "$f/run_focus_checks.sh" --compare
python3 -B tools/ci_offline.py
```

## Round thirty digest changes

The owner selected **0.3, 0.5, 1, 2, 3, 5 m and infinity** on 2026-12-22.
A fresh body starts off at 2 m. The [distance table](CONTROLLER.md#identity-time-and-decisions)
gives the A3 fields and arbitrary test pulses. Existing distances retain
their pulses. Assigned Fn2 wraps from infinity to 0.3 m. The menu row
also wraps backwards. The host-only distance record still stores
millimetres, so retired choices restore 2 m. The separate [calibration
file proposal](../penf_snap_focus/calibration_loading/README.md#file-proposal-and-failure-policy)
rejects version 1 because its seven positional pairs have different meanings.

All seven distances are nominal, pending physical calibration. The
[minimum reported by the 17 mm f/1.8](../penf_snap_focus/PERSISTENCE-AND-PRESETS.md#what-the-17-mm-reports)
remains unverified. These experiments have no physical lens adapter.
The [missing-row tests](test_body.py) withdraw Ready on a switch to
300, 500 or 3000 mm without matching calibration. Seven negative
histories replace a confirmed selection with 295, 305, 495, 505,
1500, 2500 or 3500 mm and replay completion. Each stays Unavailable.

**Bounded execution on PEN-F E122 stock 3101 and synthetic state.**
The [focus sweep](../penf_snap_focus/SF-006.md#a3-preset-coverage) checks
14 B0/B1 packets. The [lens-drive gap map](../penf_snap_focus/SF-013.md) records that the set-to-step path is commanded by A3 distance and that every drive/confirm external name (need_position_request, need_fresh_query, need_independent_stop) is candidate or not found. Only `encoding` and `a3_presets` changed in the
1,105-case report. Of the 215 [stock observations](BOUNDARIES.md),
only the 28-case synchronous A3 group changed. The 40 D1 controls
retain their previous digest. In the 786 integration regressions only
the 55-event guarded preference trace changed. All bank snapshots
and 24 HSL source hashes matched. No camera tests ran.

**Model and isolated GNU comparison.** The 49 preset cases and 78
invalid cases contribute to 561 histories and 7,415 events. The seeded
mixed cases and replacement histories also changed. Of 2,692 routing
cases, only the model session and preference groups changed digest.
All 132 frames matched on the model, isolated controller and stock
workflow. Chromium checked 264 LCD/EVF views at each of 320, 420 and
820 px. The [standalone prototype](README.md#ui-source-and-provenance)
replays 54 synthetic session frames separately.

The [readiness replay](readiness/PLAN.md) covers 4,797 histories,
45,662 events and 484,497 paired inputs with 7,387 distinct GNU calls.
The [input contract](CONTRACT-ORACLE.md) covers 75,960 histories
and 312,824 steps per adapter. C1–C5, B4 and R1–R4 remain in force.
The independent button and lock tests cover 112,048 anomalies and
129,760 subsequent releases per adapter. No oracle differences remain.

The [space study](code_space/README.md) measures 1,932 bytes for the
isolated function, 1,382 inline and 1,280 plus 60 data bytes for table
lookup. Both copies match model digest `ea13c4eb1639` over 31,973
calls with 4,948 distinct inputs per copy. The smaller three-language
plan uses 5,640 of 7,232 candidate
bytes after alignment. No placement is qualified.

| SHA-256 prefix | At `304fcd0` | Round thirty |
| --- | --- | --- |
| Focus report | `b68c78cf4021` | `f74917ec3fc8` |
| Stock integration | `4acfb40e5cf3` | `8afb6acf6279` |
| Isolated function | `ece8f2b8e758` | `27b9e56a6ddc` |
| Calibration loading | `b38d872df287` | `bf7cd34144a4` |
| UI source | `ea1ec34249a0` | `58e094bd0140` |
| Display scenarios | `bf0c5c432c90` | `28fe52d50e16` |
| Integration report | `543bee39a160` | `5affab0979cf` |
| Code space | `82c5b470b816` | `8c0a9f1ae41b` |

Use the [native report procedure](#reproduce-the-current-report)
and the following commands at the repository root with the pinned
inputs. The [menu checks](../penf_snap_focus/MENU-STUDY.md#reproduce-the-overlay-checks)
run separately from offline CI. The overlay comparison checks the
static output and all 76 GNU case lines against the original digest.

```sh
f=research/penf_snap_focus
lab=research/penf_snap_integration
python3 -B docs/focus/pen-f/prototype/replay.py "$f"
sh "$f/run_focus_checks.sh" --compare
python3 -B -S "$f/menu_trace/probe.py" --compare
python3 -B -S "$f/menu_trace/overlay.py" --compare
python3 -B "$f/calibration_loading/probe.py" --compare
python3 -B "$lab/test_readiness.py" --native Readiness.test_generated_gnu
python3 -B "$lab/test_records.py" --native
python3 -B "$lab/variants/check_model.py"
python3 -B -S "$lab/code_space/probe.py" --compare
python3 -B tools/ci_offline.py
```

## Round twenty-nine digest changes

At `75955d3b77ce963766a94cdbde942a6d09aabbcb`, both host adapters
consumed an UP arrow press with caller-supplied AFL while Snap was
pending. They rejected a second down without a lookup and failed to
record that stock might have engaged AFL. A fresh MF clear could then
allow Fn1 to restart Snap.
[C4](CONTROLLER.md#shared-input-clock) now checks the live press's
service before discarding it. A possible AFL down blocks restart
until [reconciliation](CONTROLLER.md#per-key-state-machine). A possible
AEL toggle makes the exposure level uncertain. In 1,440 direct lock
comparisons, omitting the lookup on rejection gave the same result
as repeating it. These cover 18 keys, eight assignments, five phases
and two starting states.

The [paired tests](test_lock_sequences.py) also start default REC at
sequence 3, register an AEL hold and release Movie at 4. Previously
both hosts reported Unavailable. The optional REC generation now
identifies that release and any matching repeats or long presses.
The next down can use AEL even if the release never arrives. Sleep
also clears the value. C1–C3, C5, B4 and R1–R4 still apply.

The [independent oracle](CONTRACT-ORACLE.md#round-twenty-nine) adds
252 histories and 1,308 steps. The previous adapters each differed
in 148 histories and 452 steps. Both now match the oracle and each
other across 75,960 histories and 312,824 steps per adapter.
The [readiness replay](readiness/PLAN.md) matches over 4,797 histories,
45,662 events and 484,497 paired inputs, including 7,387 distinct
GNU MN10300 calls. All 140 [transport records](test_records.py) match.
The [button and lock checks](#host-oracle-coverage) cover 112,048
anomalies and 129,760 subsequent releases per adapter.

The new cases use synthetic host inputs. The [physical checks](../penf_snap_focus/physical/TEST-PLAN.md#what-would-close-each-open-question)
for Movie release delivery, button assignments and focus through
exposure remain open. No camera tests ran.

Only the two host source hashes changed in the [integration report](integration-evidence.json).
The isolated GNU controller, 786 regression cases including HSL and
264 LCD/EVF views match the previous run. The [focus comparison](../penf_snap_focus/README.md#reproduce-the-native-results)
reproduced 1,105 main cases and 291 deferred switch cases byte for byte
and verified 192 additional queue rotations.

The [space study](code_space/evidence.json) changed only its integration
and probe hashes. Both compact copies match model digest `7d525d1d2d73`
over 554 scenarios, 7,303 events, 2,692 routing cases and 132 frames.
Each replay used 31,861 calls with 4,941 distinct inputs.

| File | SHA-256 prefix at `75955d3` | Round twenty-nine |
| --- | --- | --- |
| `../penf_snap_focus/snap_focus_locks.py` | `c27e43cac07c` | `10baf7f2b1c1` |
| `contract_oracle.py` | `ebef948509bf` | `5ad1980c035d` |
| `test_contract_oracle.py` | `c1ed589c035a` | `085843a203ac` |
| `test_lock_sequences.py` | `0176100d53d4` | `147e0dc06ded` |
| `integration-evidence.json` | `db2e14b8d4d3` | `543bee39a160` |
| `code_space/evidence.json` | `128e8489b500` | `82c5b470b816` |
| `code_space/probe.py` | `a8e9987a2319` | `2e6b44f49529` |
| `code_space/test_evidence.py` | `064d6344ff2b` | `a0cfec2eee26` |

Full SHA-256 for integration is
`543bee39a160f8b50b7d0688d3a74947fe4adab3ac298ef73458e0b4798d74ea`
and for the space study it is
`82c5b470b816a79b697c1aa6b428133d1bb5b3c707717736c972f2fc269ebff0`.

Run from the root with the [pinned inputs](readiness/PLAN.md#coverage-and-reproduction).
The [native report procedure](#reproduce-the-current-report) reproduces
the integration manifest. The offline CI command includes all three
host oracles.

```sh
lab=research/penf_snap_integration
python3 -B "$lab/test_readiness.py" --native Readiness.test_generated_gnu
python3 -B "$lab/test_records.py" --native
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B -S "$lab/code_space/probe.py" --compare
python3 -B tools/ci_offline.py
```

## Round twenty-eight digest changes

At `30f0448df2fa14d7d772a04adf265412154ceb08` both host adapters
recorded a live press for default REC. In the simulation, omitting the
release after recording started made the stop press trigger C4 and
discard a half-pressed shutter. The [paired test](test_lock_sequences.py)
now verifies one MOVIE indication per down and a normal shutter release
with its original generation. The [physical test plan](../penf_snap_focus/physical/TEST-PLAN.md#what-would-close-each-open-question)
still asks which application receives `0x0201120a`. No camera tests ran.

The [C4 exception](CONTROLLER.md#movie-button-assignments) covers only
the default REC function. Both hosts check C1 and the phase without
pairing or keeping a press. A malformed phase faults without signaling
movie entry. A registered or supplied function, including `Binding("other")`,
still follows the shared lock path. C1–C3, C5, B4 and R1–R4 are unchanged.

The [independent oracle](CONTRACT-ORACLE.md#round-twenty-eight) adds
132 histories and 432 steps. Against the previous hosts it found 6,780
divergent histories and 11,856 divergent steps per adapter. Both hosts
now match each other and the oracle in 75,708 histories and 311,516 steps
each. [Readiness](readiness/PLAN.md) matches over 4,797 histories,
45,662 events and 484,497 paired inputs, with 7,387 distinct GNU MN10300
calls. All 140 [transport records](test_records.py) match.
The [button and lock oracles](#host-oracle-coverage) check 112,048
anomalies and 129,760 subsequent releases per adapter.

In the [native integration report](integration-evidence.json) only
the host routing and oracle source hashes changed. The isolated GNU
controller, stock observations, HSL checks and all 264 LCD/EVF views
match the previous report. The [focus comparison](../penf_snap_focus/README.md#reproduce-the-native-results)
reproduced 1,105 main cases and 291 deferred switch cases byte for byte,
plus 192 marked queue rotations.

The [space study](code_space/evidence.json) changed only its integration
and probe hashes. Both compact copies match the model digest `7d525d1d2d73`
over 554 scenarios, 2,692 routing cases and 132 frames. Each replay uses
31,861 calls with 4,941 distinct inputs.

| File | SHA-256 prefix at `30f0448` | Round twenty-eight |
| --- | --- | --- |
| `../penf_snap_focus/snap_focus_locks.py` | `3106bf814b29` | `c27e43cac07c` |
| `contract_oracle.py` | `930bb90e5c09` | `ebef948509bf` |
| `test_contract_oracle.py` | `74b95651af18` | `c1ed589c035a` |
| `test_lock_sequences.py` | `0bc502231727` | `0176100d53d4` |
| `integration-evidence.json` | `c34821dfb46c` | `db2e14b8d4d3` |
| `code_space/evidence.json` | `27efa97cc60f` | `128e8489b500` |
| `code_space/probe.py` | `a2eeab1eb46f` | `a8e9987a2319` |
| `code_space/test_evidence.py` | `4d8acb7562e9` | `064d6344ff2b` |

Full SHA-256 for integration is
`db2e14b8d4d377573ec3789767a72ede77a1085dc3f8a55b697d7a5506ffeed2`
and for the space study it is
`128e8489b5005db49b06bede66b6877ef1ccf0008ad19ae9d5db7c8e8cdc78ad`.

Run from the root with the [pinned inputs](readiness/PLAN.md#coverage-and-reproduction).
The [full report check](#reproduce-the-current-report) reproduces the
native integration manifest. Offline CI includes the three host oracles.

```sh
lab=research/penf_snap_integration
python3 -B "$lab/test_readiness.py" --native Readiness.test_generated_gnu
python3 -B "$lab/test_records.py" --native
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B -S "$lab/code_space/probe.py" --compare
python3 -B tools/ci_offline.py
```

## Round twenty-seven digest changes

At `e6e0a310a4090d2142409f5087e36c3ffbc1cb92` a stale caller lookup
could override a registered Movie shortcut after down. Both hosts now
prefer the current registration on down, repeat, long and up. With
AFL registered and an old AEL lookup at release, both predict AFL(0)
and retire the key warning. If the registration actually changes to
AEL during the press, a stale AFL lookup cannot certify cleanup.
[The paired test](test_lock_sequences.py) checks both outcomes. Both
still require an independent focus witness and fresh MF clearance.
C1–C5, B4 and R1–R4 are unchanged.

The [independent oracle](CONTRACT-ORACLE.md#round-twenty-seven) adds
96 histories with a stale lookup and 24 controls without registration.
The old routing differed in 54 histories and 108 steps per adapter.
Both hosts now match each other and the oracle in 75,576 histories and
311,084 steps each. The [button and lock checks](#host-oracle-coverage)
still match on 112,048 anomalies and 129,760 subsequent releases per
adapter. [Readiness](readiness/PLAN.md) matches over 4,797 histories,
45,662 events and 484,497 paired inputs, including 7,387 distinct
GNU MN10300 calls. All 140 [transport records](test_records.py) match.

The [guide](USER-GUIDE.md#back-to-normal) explains why an unknown
assignment leaves a warning until sleep. Delivery of Movie release to
the photo application after video entry remains a [physical question](../penf_snap_focus/physical/TEST-PLAN.md#what-would-close-each-open-question).
Without it the stop press triggers C4 in the model. No camera tests ran.

Only two source hashes change in the [integration report](integration-evidence.json).
The [space study](code_space/evidence.json) changes only the integration
pin and its probe hash. Both compact copies retain replay digest
`7d525d1d2d73` across 554 scenarios, 2,692 routing cases and 132 frames.
The isolated controller, stock evidence, display and HSL results are unchanged.

| File | SHA-256 prefix at `e6e0a31` | Round twenty-seven |
| --- | --- | --- |
| `../penf_snap_focus/snap_focus_locks.py` | `e83ce05bc56c` | `3106bf814b29` |
| `contract_oracle.py` | `bcf04e83a9e9` | `930bb90e5c09` |
| `test_contract_oracle.py` | `c218b6e9b711` | `74b95651af18` |
| `test_lock_sequences.py` | `60d0f4d60977` | `0bc502231727` |
| `integration-evidence.json` | `b2d44bae29a0` | `c34821dfb46c` |
| `code_space/evidence.json` | `7224bcc0fbdd` | `27efa97cc60f` |
| `code_space/probe.py` | `a8322459c36b` | `a2eeab1eb46f` |
| `code_space/test_evidence.py` | `3cdf55c476f8` | `4d8acb7562e9` |

Full SHA-256 for integration is
`c34821dfb46ce3a5fc5b17b16adc8d76ff7626f18e23fd0a7147eeb77632c661`
and for the space study it is
`27efa97cc60ff14ea9526a1464135550100e0761c9d4c8a02f490cc246ebe579`.

Run from the repository root with the [pinned inputs](readiness/PLAN.md#coverage-and-reproduction).
The [full native report procedure](#reproduce-the-current-report)
checks the integration manifest byte for byte.

```sh
lab=research/penf_snap_integration
python3 -B "$lab/test_readiness.py" --native Readiness.test_generated_gnu
python3 -B "$lab/test_records.py" --native
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B -S "$lab/code_space/probe.py" --compare
python3 -B tools/ci_offline.py
```

## Round twenty-six digest changes

At `8fa76e69fc2e33f56adc7bfc1deb2dca5f5569f5`, a Movie AEL press
bypassed lock dispatch and left the previous exposure level in place.
With action 8 on logical `0x68` and Movie, three taps in the order
`0x68 → Movie → 0x68` predicted AEL(1), no request, AEL(0) after a
return to photo mode. Both hosts now predict AEL(1), AEL(0), AEL(1).
The [bounded stock study](afl_assignments/README.md#per-assignment-result)
found ordinary AEL for MF composites 0 and 1 and guarded AFL for 2.
The [stock assignment report](afl_assignments/evidence.json) retains
SHA-256 `088bb47afc30343aaa9e70914644a71f949b313eb3adbbcfdf11b2149b60c070`.

Both hosts send assigned Movie presses through the shared lock rules.
Only an unbound press gives the early movie indication. C4 passes
the binding to rejection, so a possible exposure effect invalidates
the level. The same uncertainty applies to possible AEL in setup or
outside photo mode on any key. C1–C5 and B4 are unchanged. The
[physical check](../penf_snap_focus/physical/TEST-PLAN.md#what-would-close-each-open-question)
remains open for AEL hold and toggle in P/A/S/M, movie entry and any
subsequent photo-mode notice.

| Comparison | Result |
| --- | --- |
| [Independent contract](CONTRACT-ORACLE.md#round-twenty-six) | The expanded comparison found 11,019 differing histories and 66,428 differing steps per adapter at `8fa76e6`. Both now match at all 310,508 steps, including AEL level, exposure slot and predicted requests. |
| [Movie matrix](test_lock_sequences.py) | 324 histories across three starts and three press lengths. Each tests unbound entry or one of seven assignments with five lookup and registration combinations. Separate controls cover missing lookups, C4, failure and video. |
| [Button and lock oracles](#host-oracle-coverage) | 112,048 anomalies and 129,760 releases after withdrawal on each host. |
| [Readiness](readiness/PLAN.md) | 4,797 histories, 45,662 events and 484,497 paired host inputs. GNU MN10300 checked 7,387 distinct calls. All 140 [transport records](test_records.py) also matched. |

### Round twenty-six fingerprints

The [integration report](integration-evidence.json) changes four
source hashes and one routing group. In both Python and GNU MN10300,
`inactive_locks` changes from `7f2a1fb4e556` to `74687e345f6e`.
The five Movie AEL cases no longer issue mode warnings. One predicts
a hold and release. Four rejected presses predict no service and leave
AEL unknown. The other routing groups, controller, display, stock probes
and 786 regression checks have unchanged digests.

The [space study](code_space/evidence.json) replay digest changes from
`2497d0d0444c` to `7d525d1d2d73` for the model and both compact copies.
Removing five mode warnings reduces each copy to 31,861 calls with
4,941 distinct inputs. All 554 scenarios, 2,692 routing cases and 132
display frames agree. Code sizes and memory estimates are unchanged.

| File | SHA-256 prefix at `8fa76e6` | Round twenty-six |
| --- | --- | --- |
| `../penf_snap_focus/snap_focus_locks.py` | `d7898df19408` | `e83ce05bc56c` |
| `code_space/evidence.json` | `663e0c627a4d` | `7224bcc0fbdd` |
| `code_space/probe.py` | `a60ec4e0bbd3` | `a8322459c36b` |
| `code_space/test_evidence.py` | `3fba50221fb7` | `3cdf55c476f8` |
| `contract_oracle.py` | `9ce84b709a37` | `bcf04e83a9e9` |
| `integration-evidence.json` | `4cbbbae36779` | `b2d44bae29a0` |
| `lock_checks.py` | `6181afab6607` | `dc9526ee8fb2` |
| `lock_oracle.py` | `cb6e1aed9d3a` | `2eca5521d36d` |
| `test_contract_oracle.py` | `ecac30b2bf7c` | `c218b6e9b711` |
| `test_lock_sequences.py` | `ab93b6d600a5` | `60d0f4d60977` |

Full SHA-256 for integration is
`b2d44bae29a0af12d47f3b9c932672ea6551174642ce184372e2e368671d1cf8`
and for the space study it is
`7224bcc0fbddf8c57163a6b4cc885b5309dd520d0c49fbcf8ba6e04056d9594c`.

The [offline workflow](../../docs/tooling/OFFLINE_CHECKS.md) runs all
16 contract tests once through integration discovery. The standalone
`contract_oracle` command remains available. Run from the repository root
with the [pinned inputs](readiness/PLAN.md#coverage-and-reproduction) for
the native comparisons. Use an unused report path.

```sh
lab=research/penf_snap_integration
python3 -B tools/ci_offline.py
python3 -B "$lab/test_readiness.py" --native Readiness.test_generated_gnu
python3 -B "$lab/test_records.py" --native
python3 -B -S "$lab/afl_assignments/probe.py" --compare
python3 -B -S "$lab/afl_assignments/two_keys.py" --compare
python3 -B -S "$lab/afl_assignments/sleep.py" --compare
python3 -B -S "$lab/code_space/probe.py" --compare
mkdir -p "$lab/generated"
python3 -B "$lab/verify.py" --native --report "$lab/generated/round-26.json"
cmp "$lab/generated/round-26.json" "$lab/integration-evidence.json"
```

## Round twenty-five digest changes

At `e46a840776cac8edc758f5bdf1fa8828a2959681`, both hosts treated a
registered movie shortcut as a mode change unless the caller supplied a
binding. This left a warning on key `0x50` after release when the assignment
interrupted Snap. From Off it missed a possible stock focus lock. The
[3101 stock evidence](afl_assignments/README.md#per-assignment-result)
supports retaining the assignment. Setting 48 can select AEL/AFL and
the modeled MF composite 2 requests AFL. Its [report](afl_assignments/evidence.json)
has SHA-256 `088bb47afc30343aaa9e70914644a71f949b313eb3adbbcfdf11b2149b60c070`.

Both adapters now check the [movie assignment](CONTROLLER.md#movie-button-assignments)
at down before issuing a mode indication. A matching stock photo release
can retire the warning. A separate focus witness and later fresh manual
clearance remain mandatory. C1–C5 and B4 are unchanged.

| Comparison | Result |
| --- | --- |
| [Independent contract](CONTRACT-ORACLE.md#round-twenty-five) | The additional 6,126 histories found 3,508 divergent histories and 17,824 divergent steps per adapter at `e46a840`. Both hosts now agree with the oracle on all 221,996 steps each. |
| [Movie matrix](test_lock_sequences.py) | 189 histories cross three starting states with short, repeat and long presses. Each combination covers unbound movie entry and four assignments (AFL, AEL, mixed and split) from five sources or timings. |
| [Stock recovery](test_lock_sequences.py) | Nine histories reject reconciliation and a new start during stock focus ownership. An MF clear before the witness is insufficient. A later clear permits a fresh selection. A contradictory up cannot remove the warning. |
| [Button and lock oracles](#host-oracle-coverage) | 112,048 anomalies and 129,760 releases after withdrawal. The independent oracles still agree with both hosts. |
| [Readiness](readiness/PLAN.md) | The 4,797 histories retain all 45,662 controller events and 484,497 paired host inputs. |

These are synthetic host decisions. The GNU controller receives their
effects. The [physical checks](../penf_snap_focus/physical/TEST-PLAN.md#what-would-close-each-open-question)
remain open for actual shortcuts, Play and sleep phases, and delivery
of lens, MF and mode dial codes as possible button edges.

### Round twenty-five fingerprints

The [integration report](integration-evidence.json) changes three source
hashes and two routing groups. In both Python and GNU, `routed_locks`
changes from `38ba3e4e6e5b` to `51ce403287e0`. The active movie fixture
uses a synthetic split to exercise AEL cleanup while Snap blocks AFL.
The `inactive_locks` digest changes from `74687e345f6e` to `7f2a1fb4e556`.
These movie cases use registered AFL or exposure-only assignments.
Controller scenarios, display, stock and HSL hashes are unchanged.

The [space study](code_space/evidence.json) replay digest changes from
`12166730da44` to `2497d0d0444c` for the model and both compact copies.
The five exposure-only movie downs deliver mode warnings. Two rejected
split downs now report possible stock focus. This adds seven calls per
copy, giving 31,866 calls and 4,944 distinct inputs across the same
2,692 routing cases, 554 controller scenarios and 132 display frames.
Code sizes and memory estimates remain unchanged.

| File | SHA-256 prefix at `e46a840` | Round twenty-five |
| --- | --- | --- |
| `../penf_snap_focus/snap_focus_locks.py` | `7e3737bc13b2` | `d7898df19408` |
| `code_space/evidence.json` | `44d6a0f880fc` | `663e0c627a4d` |
| `code_space/probe.py` | `b06a5152a192` | `a60ec4e0bbd3` |
| `code_space/test_evidence.py` | `36a4eb60651d` | `3fba50221fb7` |
| `contract_oracle.py` | `6b304e42fd6c` | `9ce84b709a37` |
| `integration-evidence.json` | `e5e183973087` | `4cbbbae36779` |
| `lock_checks.py` | `eee077a98aa8` | `6181afab6607` |
| `test_contract_oracle.py` | `2a32cb02a8c7` | `ecac30b2bf7c` |
| `test_lock_routing.py` | `b34d210bb3e0` | `83d93d091245` |
| `test_lock_sequences.py` | `d63eb8e22a35` | `ab93b6d600a5` |

Full SHA-256 for integration is
`4cbbbae36779e039719c62bc0605fc69b40e823fbddcfdd297f49c51a680291d`
and for the space study it is
`663e0c627a4d945f83f4bd3c5dfa936fd5bdbbfb6ab1ebea923bf13f2e3adb53`.

Run from the root with the [pinned inputs](readiness/PLAN.md#coverage-and-reproduction).
The offline workflow includes the focus, integration, button, lock and
contract checks. The native report command requires an unused output path.

```sh
lab=research/penf_snap_integration
python3 -B tools/ci_offline.py
python3 -B "$lab/test_readiness.py" --native Readiness.test_generated_gnu
python3 -B "$lab/test_records.py" --native
python3 -B -S "$lab/afl_assignments/probe.py" --compare
python3 -B -S "$lab/code_space/probe.py" --compare
mkdir -p "$lab/generated"
python3 -B "$lab/verify.py" --native --report "$lab/generated/round-25.json"
cmp "$lab/generated/round-25.json" "$lab/integration-evidence.json"
```

## Round twenty-four digest changes

On PEN-F E122 3.1 build 3101, both host adapters match the
[independent contract oracle](CONTRACT-ORACLE.md#round-twenty-four)
at all 184,802 steps. Against `85ad88c6a632d0a3890e67390f5f3cb7e2edb640`
the expanded corpus found 5,376 differences in 2,216 histories per
adapter. No change to C1–C5 or B4 was needed.

| Host check | Result |
| --- | --- |
| [Ordinary movie press](test_lock_sequences.py) | All 16 combinations of photo or video, implicit or explicit down, short or extended press and shutter held or idle keep stock ownership. Only down withdraws Snap. A second down during a shortcut still faults. |
| [First assignment or replacement](test_lock_sequences.py) | In 32 cases across Pending and Ready, key `0x8c` gets the same outcome with or without a prior unrelated assignment. Possible focus blocks Snap. Exposure-only, denied and unrelated routes introduce no conflict. |
| [Indication phases](test_button_ownership.py) | Thirty combinations of six lens, MF and mode dial notices with five phase tags preserve a shutter hold. The Play translator distinguishes two edges. The host accepts only the [early playback notice](CONTROLLER.md#shared-input-clock) without a phase. |
| [Manual takeover](test_button_ownership.py) | Four Pending and Ready histories reject old and tied clear levels, including a takeover delivered behind a newer clear. Only a fresh clear permits another selection. The two unused host snapshots were removed. The controller still checks its own selection boundary. |

The [readiness sweep](readiness/adapter_inputs.py) now pairs movie down
and up with a common generation. Each of 4,797 histories adds 101 inputs,
giving 484,497 paired steps. The digest of 45,662 controller events is
unchanged. The [routing replay](routing.py) also releases the movie
button after return to photo mode and a new selection. The release
leaves the new request pending. The [button and lock checks](#host-oracle-coverage)
retain their original counts.

These are synthetic host inputs. The [stock translation check](CONTROLLER.md#remount-and-mode-indications)
uses bounded GNU MN10300 execution and ends before application dispatch.
Physical button delivery, press identifiers and focus remain unverified.

### Round twenty-four fingerprints

The [integration report](integration-evidence.json) changes six source
hashes. The controller, routing, stock and display digests all match
the previous report. The [space study](code_space/evidence.json) changes
only the integration and probe hashes. Both compact copies still match
the model over 31,859 event calls each. SHA-256 prefixes follow, with
the first three paths relative to [the focus directory](../penf_snap_focus/).

| File | `85ad88c` | Round twenty-four |
| --- | --- | --- |
| `snap_focus_locks.py` | `6935b01a7daa` | `7e3737bc13b2` |
| `snap_focus_session.py` | `1573fe446083` | `ddcd19edf77d` |
| `test_snap_focus_session.py` | `245d2bbfd99d` | `62a9f507523e` |
| `body.py` | `fb3cd9d03471` | `1fe94a39eb1a` |
| `code_space/evidence.json` | `b06975bebb83` | `44d6a0f880fc` |
| `code_space/probe.py` | `8055848a122d` | `b06a5152a192` |
| `code_space/test_evidence.py` | `6036a56e46ce` | `36a4eb60651d` |
| `contract_oracle.py` | `ffb2a59066ed` | `6b304e42fd6c` |
| `integration-evidence.json` | `f7f4f7e67d42` | `e5e183973087` |
| `lock_checks.py` | `cbe19302b597` | `eee077a98aa8` |
| `readiness/adapter_inputs.py` | `8492f13fb546` | `f1f880b101d3` |
| `readiness/coverage.json` | `92770c524f11` | `1ac4452fa41b` |
| `routing.py` | `3a880acab3d9` | `9d3447766c59` |
| `test_body.py` | `d6840805665e` | `9e454dda72e3` |
| `test_button_ownership.py` | `5974c7fcb791` | `086654493e36` |
| `test_contract_oracle.py` | `76a649a1650a` | `2a32cb02a8c7` |
| `test_lock_routing.py` | `5addb4ee0ad2` | `b34d210bb3e0` |
| `test_lock_sequences.py` | `69428fdb7165` | `d63eb8e22a35` |

Full SHA-256 for integration is
`e5e183973087a1f6b9692f4ed918de484887dad114891f9da4fbf490044cef99`
and for the space study it is
`44d6a0f880fcc570e67b132b9b66a1df834c86f2514574c1bdcc79698449aacc`.
To repeat the checks from the root, use the commands below. The last
three require the [pinned GNU inputs](readiness/PLAN.md#coverage-and-reproduction).

```sh
lab=research/penf_snap_integration
python3 -B -m unittest "$lab/test_contract_oracle.py"
python3 -B tools/ci_offline.py
python3 -B "$lab/test_records.py" --native
python3 -B "$lab/verify.py" --native
python3 -B -S "$lab/code_space/probe.py" --compare
```

## Round twenty-three digest changes

For PEN-F E122 3.1 build 3101, the [C1–C5 input contract](CONTROLLER.md#shared-input-clock)
supersedes the delivery assumptions in rounds nineteen through twenty-two.
Both host adapters require a strictly increasing positive 32-bit input
sequence. A press carries its down sequence as generation on every edge.
Turns and level observations are atomic. Controller evidence uses its
own order. Each key has at most one live owner. The implementation
removes per-generation owners, remembered releases, per-key clocks and
synthetic fallback IDs.

### Regressions and recovery

All five [regressions](test_button_ownership.py) failed in 15 variants
on `a46960cf9f4befa2cfbe567cdda76bb78410e181`.

| Input | Observed outcome under C1–C5 |
| --- | --- |
| Untagged duplicate up 11 after down 12 | Withdraw, clear the press and pass both that edge and up 13 to stock. |
| Fn1 up with an invalid generation | Pass through, release all claims and require a fresh manual clear before activation. |
| AEL hold or shortcut down 14 with generation 101 | Reject both before routing. Neither advances the clock. |
| Down 5, up 6, down 7, duplicate 6, up 8 | The duplicate and the implicit repeated down variant each invoke C4. Up 8 is an orphan. |
| Draw with `session.display(now)` | Use the last UI tick. Both blocked-button labels survive until expiry. The catalogue and languages are unchanged. |

An additional test checks the movie shortcut in all four starting
states. A repeat or long edge carrying the original press ID keeps
the explicit down assignment even if the lookup is absent. An ordinary
movie indication still withdraws Snap.

An anomaly discards the entire draft, the selection and its clearance.
Both adapters show Unavailable until a fresh clear observation in settled
photo mode on the current mount. A possible stock focus lock still needs
independent reconciliation. Recovery leaves Snap off. The host uses the
existing unknown SWITCH withdrawal on the controller ABI. The isolated
GNU routine never receives a physical key. Its 1,940 bytes, 92-byte
state and 72-byte event are unchanged.

### Host oracle coverage

The [button](button_oracle.py) and [lock](lock_oracle.py) oracles
import no adapter or production ordering logic. Both generators branch
at each position in a conforming history. They inject absent, boolean,
float, string, zero, negative, oversized, older and tied sequences,
invalid or mismatched generations, unknown phases, duplicate downs
and orphan repeat, long and up deliveries where applicable. A rejected
edge and subsequent releases of the original live keys must all pass
through. Original valid histories continue on separate copies.

| Generator | Histories | Valid steps | Anomalies | Later releases |
| --- | ---: | ---: | ---: | ---: |
| [Buttons, turns and setup](test_button_ownership.py) | 192 | 792 | 18,048 | 18,480 |
| [Single lock](test_lock_sequences.py) | 240 | 960 | 22,320 | 16,560 |
| [Two locks, both release orders](test_lock_sequences.py) | 512 | 3,072 | 71,680 | 94,720 |
| Total per adapter | 944 | 4,824 | 112,048 | 129,760 |

The first two groups start Off, Pending and Ready with setup open or
closed and both shortcut assignment states. Stock Fn bindings require
unassigned shortcuts. A bound arrow in setup has a separate navigation
test. The two-key group crosses eight symbolic service routes in four
starting states including transfer failure. Both adapters match after
each step for input clock, live owners and generations, draft, assignment,
preset, active state and status. Lock comparisons add service calls,
exposure slot, latch and focus warnings. The [readiness sweep](readiness/PLAN.md)
adds 100 paired inputs after each of 4,797 controller histories. Its
45,662 controller events retain the same digest.

The [24-entry table](code_space/README.md#other-read-only-data-writable-state-and-stack)
now budgets 384 bytes, 96 more than the lock-only estimate. No RAM is
qualified. Stock tolerance of a release without a down, physical ordering,
generation availability and actual focus remain unverified.

### Changed fingerprints

SHA-256 prefixes compare the previous commit and this round. The first
five files live in [the focus directory](../penf_snap_focus/).
The two full report digests below pin the replay and its space study.

| File | Previous | Current |
| --- | --- | --- |
| `snap_focus_locks.py` | `4f965ca97fed` | `6935b01a7daa` |
| `snap_focus_session.py` | `144fdf53b4a6` | `1573fe446083` |
| `test_snap_focus_session.py` | `3cdb74f3bd65` | `245d2bbfd99d` |
| `test_focus_workflow.py` | `d51a46ade46d` | `e4efca65e6d1` |
| `test_wait_evidence.py` | `7359e7c7436d` | `330c97daa796` |
| `coexistence_stock/test_evidence.py` | `2a4fd79cec39` | `78a495953eb6` |
| `body.py` | `e923bcf7d167` | `fb3cd9d03471` |
| `button_oracle.py` | `8bf85fe626a5` | `e6d67dac2d17` |
| `code_space/budget.py` | `7061a887bdc1` | `25c3ad1e0ade` |
| `code_space/evidence.json` | `4b9b358ee5f4` | `9cc2c4175616` |
| `code_space/probe.py` | `7570551f4330` | `f66a82113bb0` |
| `code_space/test_evidence.py` | `72845102c10f` | `984f444d0429` |
| `integration-evidence.json` | `512b1d6c0824` | `86a53bf8055c` |
| `interruption_order.py` | `beea7158e97b` | `3cfb935549c9` |
| `lab.py` | `ee9c195c2775` | `e2f7cbd1fd33` |
| `lock_checks.py` | `bb639f2be82d` | `cbe19302b597` |
| `lock_oracle.py` | `8a8a06c817e9` | `cb6e1aed9d3a` |
| `readiness/adapter_inputs.py` | `be396e1e3f3e` | `8492f13fb546` |
| `readiness/coverage.json` | `f7961841fab9` | `92770c524f11` |
| `routing.py` | `e6eedd5c1875` | `3a880acab3d9` |
| `test_body.py` | `2db7ed6fcf7e` | `d6840805665e` |
| `test_button_ownership.py` | `88a290a9f3a3` | `5974c7fcb791` |
| `test_lock_routing.py` | `40842fbbd81e` | `5addb4ee0ad2` |
| `test_lock_sequences.py` | `fb151916428a` | `69428fdb7165` |
| `test_readiness.py` | `72747c9d518c` | `5e8532f190c1` |
| `workflow.py` | `5639e8771048` | `769ddbcb06b7` |

The [integration report](integration-evidence.json) now hashes to
`86a53bf8055c9e0fe089cc9e22a83f75310f74a9f1be42c40d9a0a9d50c807b3`.
Only source pins and six routing groups changed. The host and GNU
comparisons agree on `model_sessions`, `lock_matrix`, `synthetic_locks`,
`lock_recovery`, `routed_locks` and `inactive_locks`. Together with
the seven unchanged groups they still cover 2,692 routing cases.
The [space report](code_space/evidence.json) now hashes to
`9cc2c4175616570cc5e52af7d4f0c43132c42655d987b025f96d3b24dbaf84a5`.
Both compact replays match the Python summary
`12166730da4473684cc3d65995e57164845b66c98379f47caa05afc365323d52`
with 31,859 events and 4,939 distinct inputs per copy. The writable
estimate and input pins changed. Stock windows, code sizes, HSL hashes
and display frames are unchanged.

### Reproduce round twenty-three

Run from the repository root with the pinned local inputs. Offline CI
includes the focus runner in offline mode, interruption ordering, the
nine saved evidence suites and the integration tests. The focus comparison
also runs the deferred switch and Fn release probes.

```sh
set -e
focus=research/penf_snap_focus
lab=research/penf_snap_integration
python3 -B tools/ci_offline.py
sh "$focus/run_focus_checks.sh" --compare
python3 -B "$lab/verify.py" --native
python3 -B tools/run_checks.py --native
python3 -B "$focus/check_focus_rendering.py" --compare
python3 -B "$lab/afl_assignments/sleep.py" --compare
python3 -B "$lab/afl_assignments/two_keys.py" --compare
python3 -B "$lab/variants/audit.py" --compare
for script in "$focus"/*/probe.py "$lab"/*/probe.py; do
    case "$script" in */fn_release/*|*/deferred_switches/*) continue ;; esac
    python3 -B "$script" --compare
done
```

Offline CI passed 279 main focus tests and all nine saved evidence suites.
It checked the 739 interruption cases and 1,788 local links. Integration
discovery found 184 tests. The offline run skips one GNU comparison.
The native run passed all 184 tests, including 7,387 distinct readiness
calls. The 1,105 main focus cases and deferred switch data matched byte
for byte. The original controller and the stock replay remain separate
from the host oracle tests. No camera was used.

## Round twenty-two digest changes

The [button rules](CONTROLLER.md#button-ownership) cover the proposed
PEN-F E122 3.1 build 3101 controls. The following four
[regressions](test_button_ownership.py) failed in 13 cases on
`d5dbe567e4641f25b86f2772bef336ad99ee9eba`. Both adapters now use
[one press record per key](../penf_snap_focus/snap_focus_locks.py).

| Regression | Cases that failed | Current result |
| --- | ---: | --- |
| `test_controller_movement_41_leaves_input_13_for_fn1` | 1 | With input 12 and trace 40, movement 41 leaves Fn1 at 13 available to start Snap. The [interruption fixture](interruption_order.py) explicitly supplies both IDs when testing a shared stream. |
| `test_tied_or_older_up_rearms_down_and_fn1` | 6 | Up at 10, 9 or a boolean ends the press at 10. After OK, stock gets Down at 20. A fresh Fn1 can cancel the earlier start. A missing stamp also rearms both keys. |
| `test_stale_or_tied_ok_and_menu_after_dial_stay_local` | 4 | After dial 8, OK and Menu at 7 or 8 stay with Snap and leave the draft open and unchanged. |
| `test_pre_setup_stock_hold_cannot_swallow_unnumbered_menu` | 2 | After stock OK or Menu at 7, a new unnumbered press in setup cancels locally. Its up leaves input 8 available. |

The [oracle](button_oracle.py) imports no adapter, fixture or ordering
code. It records producer identities and a set of presses claimed by
Snap. The [generator](test_button_ownership.py) compares both adapters
after each step for live owners, delivered edge consumption, input
clock, draft fields, assignment, preset, active flag and controller
status. It checks tagged live generations directly. Every group starts
from Off, Pending and Ready with input clock 12. The two shutter stages
use a synthetic focus continuity witness here. Separate [shutter tests](test_lock_routing.py)
exercise withdrawal without that witness.

| Histories | Inputs and interleavings |
| ---: | --- |
| 3,600 | Twelve controls × two setup contexts × five down stamps × five later stamps × two release orders × three initial states. Replay a down, cross setup, deliver repeat and long edges around trace tick 40 and movement 41, then overtake a delayed or duplicate up with a new generation. Sleep clears the last hold before its up. |
| 360 | Lose an untagged up across a setup change. A repeat keeps its owner and the next press has no stamp. |
| 360 | Replace a lost up in the same context. Replay a tagged release across a setup change and deliver an earlier up during another press. |
| 300 | Replay an identical untagged up across a context change for each of the ten translated buttons. |
| 90 | Turn each dial on each of three rows with five stamps. Apply with OK and interleave an Fn1 press before releasing OK. |

The total is **4,710 histories and 67,830 steps per adapter**. Each
initial state has 1,570 distinct paths. The combined run includes
17,430 downs, 17,730 ups, 7,560 repeats and 7,200 long presses.
Initial down stamps are 14, missing, 11, 12 and zero. The first
group varies the later stamp across 16, missing,
11, 12 and 14. The twelve controls are four arrows, OK, Menu, two
shutter stages, Fn1, Fn2 and two dials. Explicit dial edges test the
host model only. The stock translation supplies atomic turns.
An additional regression overlaps a stock AEL arrow with a new setup
arrow. The older release leaves the menu press intact and the AEL
level unknown. R1–R4 still govern lock services. Physical generation
tags, the source of order, actual menu dispatch and focus through
exposure remain unverified.

Only the source fingerprints change in the [integration report](integration-evidence.json).
Its SHA-256 changes from
`15fb892dd9d5d2af0f43f379789b2b6ac60e7ec2b8f5908cdadbe30185039db7` to
`512b1d6c082406f1d5fb6dc18e5fd609ac7e2e5f7194f3f1840b3fea36ad875f`.
The [space report](code_space/evidence.json) records the new integration
hash and probe fingerprint. Its SHA-256 changes from
`4ea2e8f3cc2dcbd5d8b491add4682d70a3c920df36c8c2c77f06e324ec7349d6` to
`4b9b358ee5f40964ecb983319a9b6b02a29927fc5c3779687932da981233ed07`.
The controller bytes, ABI, notices, stock evidence, display frames and
compact replay digest `7ad41e8bf603` remain unchanged.

After the final fingerprint update, offline CI passed 281 focus tests,
nine saved evidence suites and 739 interruption cases. With GNU
MN10300, all 226 integration tests passed, including 7,387 distinct
readiness calls. The complete integration report matched byte for byte
across 554 scenarios, 7,303 controller events, 2,692 routing cases and
264 LCD/EVF views. The native focus comparison reproduced all 1,105
cases. The 87 upstream tests with native inputs and the 151 bounded
rendering cases also passed. The button oracle itself runs on the host.

| Source | SHA-256 prefix before → after |
| --- | --- |
| `snap_focus_locks.py`, `snap_focus_session.py` | `711615648471` → `4f965ca97fed`, `39e242c3c6d1` → `144fdf53b4a6` |
| `body.py`, `interruption_order.py` | `8eb7dbe9f488` → `e923bcf7d167`, `8ba89156f746` → `beea7158e97b` |
| `button_oracle.py`, `test_button_ownership.py` | new → `8bf85fe626a5`, new → `88a290a9f3a3` |
| `lock_oracle.py`, `test_lock_sequences.py` | `fce1939a44ab` → `8a8a06c817e9`, `56e06cb3ed89` → `fb151916428a` |
| `test_body.py`, `test_snap_focus_session.py` | `c7d33cb91cc9` → `2db7ed6fcf7e`, `252731668068` → `3cdb74f3bd65` |
| `code_space/probe.py`, `code_space/test_evidence.py` | `ecc5f542094d` → `7570551f4330`, `91d627a36564` → `72845102c10f` |

Run the host comparison from the repository root. The full comparison
requires [pinned local inputs](README.md#checks) and a fresh report path.
Offline CI includes the focus runner in offline mode, the interruption
test and all nine saved evidence suites. The focus comparison below
also runs the deferred switch and Fn release probes.

```sh
lab=research/penf_snap_integration
focus=research/penf_snap_focus
(cd "$lab" && python3 -B -m unittest -v test_button_ownership)
python3 -B tools/ci_offline.py
mkdir -p generated/r22
python3 -B "$lab/verify.py" --native --report generated/r22/verified.json
cmp "$lab/integration-evidence.json" generated/r22/verified.json
sh "$focus/run_focus_checks.sh" --compare
python3 -B tools/run_checks.py --native
python3 -B "$focus/check_focus_rendering.py" --compare
python3 -B "$lab/afl_assignments/sleep.py" --compare
python3 -B "$lab/afl_assignments/two_keys.py" --compare
python3 -B "$lab/variants/audit.py" --compare
for probe in "$focus"/calibration_loading/probe.py "$focus"/clutch_source/probe.py \
             "$focus"/storage/probe.py "$lab"/*/probe.py
do
    python3 -B "$probe" --compare || exit 1
done
```

## Round twenty-one digest changes

The [shared input clock](CONTROLLER.md#shared-input-clock) applies to both
virtual adapters for stock PEN-F E122 3.1 build 3101. Three named tests
failed in 96 cases against `02d59383022793cc9e5c5a1b25d5cd0aab1944d7`.

| Regression | Cases | Result |
| --- | ---: | --- |
| `test_setup_owns_fresh_dial_even_with_multiple_or_invalid_detents` | 48 | Setup keeps both dials on all three rows. Only integer ±1 edits the draft. Every fresh stamp advances order. |
| `test_dial_eight_blocks_reordered_fn1_seven_for_both_adapters` | 12 | After a turn at 8, neither adapter can use Fn1 at 7 to start or disable Snap. |
| `test_active_outside_photo_cannot_miss_a_possible_focus_press` | 36 | The oracle now covers the same conflict as the adapters if photo context disappears before withdrawal. Ordinary transitions withdraw first. |

The audit found that the logical session also missed focus and zoom
rings, shutter releases, neutral shutter presses and OK and Menu outside
setup. The two translated MF indications could leave the session ready.
Both now revoke uncertain clearance. Explicit movement stamps order both
adapters by default. A caller with independent streams can opt out.
The [lock fixture](lock_checks.py) now gives both adapters the same
Fn1 press at 3 and release at 4. Previously only the session saw those
edges. This accounts for the changed `routed_locks` digest.

With the initial clock at 6, a main dial turn at 8 and Fn1 at 7
left the old clocks at 8 and 7 respectively. The old session went
from Off to Pending and from either Pending or Ready to Off while
the body retained its original state. Both now retain the original
state with clock 8. To reproduce the three regressions in isolation,
run the following from the repository root.

```sh
cd research/penf_snap_integration
python3 -B -m unittest -v \
    test_body.Interactions.test_setup_owns_fresh_dial_even_with_multiple_or_invalid_detents \
    test_lock_sequences.LockSequences.test_dial_eight_blocks_reordered_fn1_seven_for_both_adapters \
    test_lock_sequences.LockSequences.test_active_outside_photo_cannot_miss_a_possible_focus_press
```

The [paired input generator](readiness/adapter_inputs.py) continues each
retained lock prefix, recovery and generated history on its own two
adapters. It checks clock, key and lock owners, draft, assignment,
mode, focus clearance and Snap state after each input. A separate
[matrix](test_lock_sequences.py) checks 33 raw/logical pairs in three
initial states, with setup open and closed, across seven stamps
(1,386 cases). The [readiness replay](readiness/PLAN.md#round-twenty-one-input-checks)
continues each of its 4,797 histories with the same 220 inputs.
UI routing runs on the host. The five-way comparison still covers
45,662 controller events per implementation.

The GNU MN10300 run observed ten matching callbacks with sequence zero
on unfinished queries. All ten returned Pending with `finished=1` and
`callback=0`. The readiness comparison used 7,387 distinct simulator
calls. This is modeled execution of the isolated controller. Physical
input order, menu dispatch and actual focus through exposure remain open.

The [integration report](integration-evidence.json) changes from
`417ece11c74d7af83533e36db6b41fce12f955d0d5aa85ccd037437fcedd46c1` to
`15fb892dd9d5d2af0f43f379789b2b6ac60e7ec2b8f5908cdadbe30185039db7`.
The [space report](code_space/evidence.json) changes from
`26306d28a4da117a91956482ecd227da08d10bb88fa1c33c3886e4797a390dd4` to
`4ea2e8f3cc2dcbd5d8b491add4682d70a3c920df36c8c2c77f06e324ec7349d6`.
The controller bytes, ABI, measurements, stock evidence, language and
notice code, display results and readiness event stream are unchanged.
After the last digest update, the complete `verify.py --native` run
passed all 220 tests and reproduced the integration report byte for
byte. Offline CI passed the 281 main focus tests, nine saved evidence
suites and 739 interruption ordering cases. All 1,105 bounded native
focus cases matched the saved report.

| Source or measurement | SHA-256 prefix before → after |
| --- | --- |
| `snap_focus_locks.py`, `snap_focus_session.py` | `38a162f9a01c` → `711615648471`, `7932278cc21f` → `39e242c3c6d1` |
| `body.py` | `6e2ab315dec3` → `8eb7dbe9f488` |
| `lock_checks.py`, `lock_oracle.py` | `0a9f1173baed` → `bb639f2be82d`, `16e033eef5ee` → `fce1939a44ab` |
| `routed_locks` on Python and GNU | `79496357cae5` → `a636581ec0d8` |
| `readiness/adapter_inputs.py` | new → `be396e1e3f3e` |
| `readiness/coverage.json` | `6b32524391e7` → `f7961841fab9` |
| `test_body.py`, `test_snap_focus_session.py` | `378c3758d299` → `c7d33cb91cc9`, `381a4fdf7dcf` → `252731668068` |
| `test_lock_sequences.py`, `test_readiness.py` | `5aa00a016ac0` → `56e06cb3ed89`, `ca7cb56efbf8` → `72747c9d518c` |
| `code_space/probe.py`, `code_space/test_evidence.py` | `bd4b5114e033` → `ecc5f542094d`, `5a4646cb950b` → `91d627a36564` |
| Model and both compact replays | `bfbf6d09075e` → `7ad41e8bf603` |

Use the [reproduction commands](readiness/PLAN.md#coverage-and-reproduction).
To compare the full native report, use a fresh output path.

```sh
lab=research/penf_snap_integration
mkdir -p generated/r21
python3 -B "$lab/verify.py" --native --report generated/r21/verified.json
cmp "$lab/integration-evidence.json" generated/r21/verified.json
```

## Round twenty digest changes

Six named regression tests reproduced four failures on
`8e21902cd85cde1e04e4b60b9a23315b0a2292fa` for the PEN-F E122 3.1
build 3101 models. The evidence below uses synthetic inputs and bounded
GNU MN10300 execution. No physical tests were performed.

- [Setup inputs](CONTROLLER.md#lock-inputs-in-the-proposed-setup-menu).
  Both dials used to pass missing and stale turns to stock. The body now
  consumes those turns without editing or advancing order. The logical
  session ignores dial events. The [generator](test_lock_sequences.py)
  checks 72 turns across two dials, two directions, six rejected IDs and
  three initial states. A fresh turn at 7 still works after clock 6.
- Possible stock focus work in setup now blocks a numbered OK even with
  Snap off. The matrix grows from 72 to 96 presses. Holding AFL on key
  `0x94` reproduces the first-selection failure. The [physical plan](../penf_snap_focus/physical/TEST-PLAN.md#what-would-close-each-open-question)
  keeps actual 3101 dispatch and cleanup open.
- [Readiness](readiness/PLAN.md#round-twenty-comparison). A callback with
  ID zero used to allow later confirmation on the same query in the
  direct Python controller and session. The reference now passes zero
  through. Missing and malformed IDs reject only the matching query
  without moving order. The five entry points cover 4,797 histories
  and 45,662 events each, including 78 new zero-ID histories.
- [Timed attempts](../penf_snap_focus/OPTICAL-ANALYSIS.md#timed-event-log).
  A retry of an inactive attempt used to reject the whole CSV. The
  [24 generated cases](../penf_snap_focus/test_focus_timing.py) cross
  AFL, invalidation, cancellation and submission during a pending
  conflict with later clearance and three exposure times. The reader
  retains both sessions. Replay keeps every retired branch unavailable
  and preserves a separate current selection.

The [lock searches](test_lock_sequences.py) check both adapters against
the [independent oracle](lock_oracle.py). Six additional service states
account for 240 more transitions. The recovery count is unchanged.

| Search through six inputs | States expanded | Inputs per state | Transitions | Recoveries without sleep |
| --- | ---: | ---: | ---: | ---: |
| Arrow | 1,074 | 101 | 108,474 | 840 |
| Arrow and movie shortcut | 1,828 | 36 | 65,808 | 2,052 |
| Movie shortcut with service outcomes | 1,843 | 40 | 73,720 | 1,368 |
| Total | 4,745 | | 248,002 | 4,260 |

Only eight source hashes change in the [integration report](integration-evidence.json).
Its SHA-256 changes from
`cb10eaa43f3b1e1ffc1d3132811b81d9e182739df73f3c8306d819c91394f447` to
`417ece11c74d7af83533e36db6b41fce12f955d0d5aa85ccd037437fcedd46c1`.
The [space report](code_space/evidence.json) updates its integration,
protocol and probe input hashes, changing from
`9c1125d316dd9c814b408de3a19829b827df0a605e7801e89df43bc53afe021f` to
`26306d28a4da117a91956482ecd227da08d10bb88fa1c33c3886e4797a390dd4`.
The isolated 1,940-byte function, compact variants, stock evidence,
display results and memory guard digests are unchanged.

| File or stream | SHA-256 prefix before → after |
| --- | --- |
| `body.py` | `0056b0ea4add` → `6e2ab315dec3` |
| `snap_focus_locks.py`, `lock_oracle.py` | `c40809adc12d` → `38a162f9a01c`, `038569b3dde2` → `16e033eef5ee` |
| `snap_focus_controller.py` | `c4ab104decbb` → `44d69bf035f0` |
| `protocol.py`, `reference.py` | `2d2bf278f3fb` → `d69c2242a46b`, `08b5d68c0450` → `717538ec227e` |
| `focus_trace.py`, `focus_replay.py` | `c7966be16ec1` → `866e0f0a2a4a`, `8226312dbe7d` → `354c8530e3b2` |
| `readiness/histories.py`, `readiness/oracle.py` | `467e05145ac0` → `01c0b751a779`, `4b199e6f0ea0` → `102288a797b3` |
| `readiness/replay_base.py` | `ec3e9d4bda35` → `6e858878a9d0` |
| `readiness/coverage.json`, event stream | `115e4c6e6c6e` → `6b32524391e7`, `83c3b65651fa` → `97b277095f18` |
| `test_body.py`, `test_lock_sequences.py` | `65d942782c7f` → `378c3758d299`, `408c0a6d877d` → `5aa00a016ac0` |
| `test_snap_focus_controller.py`, `test_controller.py` | `ecc26ec71ccc` → `de2cd8970ee6`, `54f86fa74fae` → `2e8a12c79036` |
| `test_readiness.py`, `test_focus_timing.py` | `d4e1cb5032fd` → `ca7cb56efbf8`, `95b25b19b15a` → `9345ac011f4f` |
| `code_space/probe.py`, `code_space/test_evidence.py` | `e47d43cfc597` → `bd4b5114e033`, `a57b0e9e46b0` → `5a4646cb950b` |

After the final input hash update, the complete `verify.py --native`
run passed all 214 tests, including 7,387 distinct GNU readiness calls.
The newly generated integration report matched byte for byte, including
all five `strict_memory` checks. Offline CI passed the 280 main focus
tests, all nine evidence suites and the 739 interruption ordering cases.
The native focus comparison reproduced all 1,105 bounded cases.

Use the [reproduction commands](readiness/PLAN.md#coverage-and-reproduction)
for the model, native and evidence checks. To compare the entire report
byte for byte, choose a new output path and run the native step as follows.

```sh
lab=research/penf_snap_integration
mkdir -p generated/r20
python3 -B "$lab/verify.py" --native --report generated/r20/verified.json
cmp "$lab/integration-evidence.json" generated/r20/verified.json
```

## Round nineteen digest changes

The [sequence audit](CONTROLLER.md#sequence-synthesis-audit) and
[menu rules](CONTROLLER.md#lock-inputs-in-the-proposed-setup-menu)
cover the controller, both adapters and the two independent oracles.
The [readiness comparison](readiness/PLAN.md#round-nineteen-comparison)
checks 4,719 histories and 44,684 events per implementation.

On PEN-F E122 stock 3.1 build 3101, relative to
`4b4e34239810d55f8cdde0d462a62cac23aa1a59`, the shared
[integration report](integration-evidence.json) changes from
`875a10bce3d6d459c6a7a6bc60756821ebe9f0cca2c07abdc0511382706a97b4` to
`cb10eaa43f3b1e1ffc1d3132811b81d9e182739df73f3c8306d819c91394f447`.
The [space report](code_space/evidence.json) changes from
`d1dabc17b122af2150a3a4ba30449b86dc38e4ecf974ccb0cd9f652cef9601fa` to
`9c1125d316dd9c814b408de3a19829b827df0a605e7801e89df43bc53afe021f`.
Only the measured controller size, hash and subtotals change in the
[calibration loading report](../penf_snap_focus/calibration_loading/evidence.json),
from `e0ee7afd9282f1d8378cbe228a2644fd13ad3536b48308443a0c5199b41ffdcc`
to `b38d872df2871994b9384c3c0ee26822ada7981c6cc7c9bfeb9f178fed603ed0`.
The following pairs are SHA-256 prefixes.

| Source or measurement | Previous → current | Change |
| --- | --- | --- |
| `snap_focus_controller.py` | `433af75d9854` → `c4ab104decbb` | Close an unnumbered callback only on the exact live handle. |
| `snap_focus_session.py` | `ad9ab7ce9cdf` → `7932278cc21f` | Share menu ownership without inventing a stamp. |
| `snap_focus_locks.py` | `6b7b81d7700a` → `c40809adc12d` | Keep navigation local and withdraw on possible stock focus during setup. |
| `body.py` | `9587079e1e6d` → `0056b0ea4add` | Separate raw notices from controller order. Unnumbered OK cancels the draft. |
| `lab.py`, `workflow.py` | `10dbf950e785` → `ee9c195c2775`, `e9a0ec872671` → `5639e8771048` | Supply actual fixture sequences for taps and dial edits. |
| `protocol.py`, `reference.py` | `f27810f800f1` → `2d2bf278f3fb`, `cce2c256746e` → `08b5d68c0450` | Represent missing callback order with zero and check identity before rejection. |
| `native_controller.py` | `0abc6839f587` → `cb40301c0a74` | Check the same identity and reject a zero-ID success on GNU. |
| Isolated function | `83d5777eb72a` → `ece8f2b8e758` | 1,918 → 1,940 bytes. The event and state remain 72 and 92 bytes. |
| `strict_memory` | `8daab12385e5` → `75d284b82518` | The state write fault moves from synthetic code offset 253 to 264. The five rejected accesses, addresses and sizes are unchanged. |
| `traces.py` | `e7a7d1d392e8` → `0862b11517d8` | Interleave a foreign callback before each matching rejection. |
| `callback_checks`, `early_indications` | `2af5af942d9b` → `969a0c684e80`, `bcd9d2967cb5` → `6ac3b14cf33e` | 19 callback histories with 190 events, six mode histories. Other trace and routing groups retain their digests. |
| `readiness/histories.py`, `readiness/oracle.py` | `43845e65b520` → `467e05145ac0`, `23acba43546a` → `4b199e6f0ea0` | Add 82 histories. A missing ID leaves the next number free. |
| `readiness/coverage.json`, event stream | `a99563556c3e` → `115e4c6e6c6e`, `502ad176232b` → `83c3b65651fa` | 396 histories end Ready. GNU executes 7,339 distinct calls. |
| `readiness/replay_base.py` | `958a23ee6bd7` → `ec3e9d4bda35` | Check eight original source hashes locally. Their concatenation in filename order hashes to `b1d823753b17` (prefix). |
| `lock_oracle.py` | `a1fcdc0ea06c` → `038569b3dde2` | Distinguish menu ownership from a possible stock focus press. |
| `test_snap_focus_controller.py`, `test_controller.py` | `b66b41f96486` → `ecc26ec71ccc`, `555af693ebcd` → `54f86fa74fae` | Check the next confirmation, activation and the unsigned limit. |
| `test_body.py`, `test_lock_sequences.py` | `1fb25b62d5e5` → `65d942782c7f`, `7e4c3577e231` → `408c0a6d877d` | Exercise both adapters, stock pass-through, setup and loss. |
| `test_readiness.py` | `992a2aefae3b` → `d4e1cb5032fd` | Compare order before and after each missing ID and run historical replay without Git. |
| `calibration_loading/probe.py`, `test_evidence.py` | `0e8848a81ee1` → `ed9795f68cf7`, `5a7f7630a1c3` → `b9e5b74034d0` | Measure 52 bytes over the largest studied interior. |
| `code_space/probe.py`, `test_evidence.py` | `0ef8886a66f5` → `e47d43cfc597`, `cecccce1269e` → `a57b0e9e46b0` | Refresh input hashes and measured budgets. |
| Compact inline and table code | `bd90efb682af` → `b9eb74da9dd5`, `dccdc4fcc795` → `11c68905959a` | 1,384 and 1,280 code bytes. Table data remains 60 bytes. |
| Both compact replays | `383b7fdea128` → `bfbf6d09075e` | 31,478 event calls with 4,948 distinct inputs per copy. |

The [lock searches](test_lock_sequences.py) compare both virtual adapters.
Only the service search reaches the new setup conflict states. A possible
stock focus down in setup ends Ready immediately. Its release cannot
certify photo cleanup. Recovery requires new stock evidence.

| Search through six inputs | States expanded | Inputs per state | Transitions | Recoveries without sleep |
| --- | ---: | ---: | ---: | ---: |
| Arrow | 1,074 | 101 | 108,474 | 840 |
| Arrow and movie shortcut | 1,828 | 36 | 65,808 | 2,052 |
| Movie shortcut with service outcomes | 1,837 | 40 | 73,480 | 1,368 |
| Total | 4,739 | | 247,762 | 4,260 |

Separate generated cases check 36 menu edge histories and 72 possible
focus presses during setup. Fifteen named regressions failed against
the previous sources. They include release 7 after unnumbered OK,
callback 6 after an unidentified delivery and AFL on key `0x94`.
The [reproduction commands](readiness/PLAN.md#coverage-and-reproduction)
cover the offline models, saved reports and bounded native replays.
The native run finished all groups and stopped at the old `strict_memory`
digest during report comparison. Replaying [the five fault cases](isolation.py)
on both revisions isolated the 11-byte shift. After updating the digest,
targeted checks covered the remaining report comparisons, including
[bank round trips](coexist.py), probe sources and stock evidence. The
compact report changed only in its two dependent input hashes. Its
nine evidence tests passed again. The full suite was not repeated.
Stock evidence, HSL, rendering, notice languages and calibration behavior
are unchanged. No firmware was built or physical test performed.

## Readiness fuzz digest changes

The [readiness comparison](readiness/PLAN.md#readiness-fuzz-digest-changes)
adds 4,637 histories and 43,660 event comparisons per implementation.
The [integration report](integration-evidence.json) has 554 scenarios
and 7,301 events. The isolated routine and ABI are unchanged.

Relative to `f3f5778`, six new callback histories add 59 events.
The integration SHA-256 changes from `76f796e92ef8` to `875a10bce3d6`
and the [space study](code_space/evidence.json) from `57a74b7e9a52` to
`d1dabc17b122` (prefixes). Both compact copies match the model over
31,476 calls each. All 2,692 routing cases, including 72 localized
notice histories, retain the previous results. The
[lock ownership checks](#lock-regression-evidence) still apply.

## Backlog digest changes

For PEN-F E122 stock 3.1 build 3101, compared with
`78a37de1743a19ec6ef5799be54c930bfbe3f653`, the [integration report](integration-evidence.json)
changes from `0b1f5e26d1e25b52f7a2e97583c131906146e5a2418a2af60ac2599128b9eddf`
to `76f796e92ef821d844566e51a2b2514c0d1c72fcbaa8ab7eb1d2d51196bec4e9`.
The [space study](code_space/evidence.json) changes from
`c5b803ba5f47362d93df3e076e299acd7288013531303c3fb6e8349d760d5a49`
to `57a74b7e9a5269524c08d9d928dd81acf77f1aaa8619931468be8a3243376394`.
Only source and input hashes change in these reports. The table gives
SHA-256 prefixes, including the separately run tests.

| Source | Previous → current | Reason |
| --- | --- | --- |
| `snap_focus_locks.py` | `42b0655a25ab` → `6b7b81d7700a` | Preserve newer owners, pair menu releases and require a matching photo record for warning removal. |
| `snap_focus_session.py` | `4d36a5aa08f6` → `f0aed67b4a6a` | Track setup lifetime, navigation ownership and eligibility. |
| `body.py` | `5536db901a02` → `3db139f72900` | Expose the draft state to the shared input check. |
| `routing.py` | `f2c9e4a27dd4` → `74b1d85b7ffa` | Check setup cancellation on all six early indications in both adapters. |
| `lock_oracle.py` | `0765191cb84c` → `a1fcdc0ea06c` | Track origin, switch clearance, menu row and the oldest possible release independently. |
| `test_lock_sequences.py` | `c6725667b00d` → `7e4c3577e231` | Generate mode changes, duplicate ups, menu navigation, assignment removal and recovery. |
| `test_lock_routing.py` | `f17379246e74` → `40842fbbd81e` | Require a real release after a stale up and a stock pair after an orphan. |
| `check_focus_native.py` | `4eb38de169a8` → `88f3ce8ad39f` | Give the runner command when the emulator module is absent from the import path. |
| `test_afl.py` | `04c57ccf622c` → `8a73260498a5` | Run five tests on direct invocation. |
| `tests/test_ci_offline.py` | `1c5adfc0c0b3` → `56737067dcb4` | Check all 18 test entry points and 14 native entry points without the runner environment. |
| `code_space/probe.py` | `32482dfc9965` → `65a5a6388701` | Pin the integration report. |
| `code_space/test_evidence.py` | `2ed476e9f657` → `4b62ea3e59e1` | Pin the dependent study. |

### Lock regression evidence

The [clearing-site audit](CONTROLLER.md#clearing-site-audit) and
[setup decision](CONTROLLER.md#lock-inputs-in-the-proposed-setup-menu)
explain the modeled boundary. The following [named tests](test_lock_sequences.py)
failed against the starting adapters.

| Test | Reproduction and required result |
| --- | --- |
| `test_duplicate_up_after_repress_preserves_snap_and_exposure_owners` | On `0x94`, down 10, up 11, down 12 and a second up 11 used to lose generation 12. Snap keeps the AFL release. A stock hold retains its slot and sends AEL0 once at 13. |
| `test_setup_arrow_rearms_with_a_residual_stock_warning` | After a stock Up arrow press at 10 and release at 11 delivered behind 12, two menu taps must move the row through 2 and 1. After Menu cancels, the next pair predicts AFL1 and AFL0. |
| `test_orphan_up_after_unbinding_cannot_clear_stock_warning` | Stock AFL, an unnumbered up, explicit assignment removal and an ordered orphan up on `0x94` must leave the warning intact. |
| `test_nonphoto_press_released_in_photo_cannot_clear_stock_warning` | The up of a press begun outside photo used to erase an earlier warning on the arrow, movie key and both Fn keys. Sixteen cases vary mode and lookup availability. |

The generated tests cover 18 re-press histories, four arrow histories
with cancellation before or after release and ten unbinding histories.
Four new setup cases bring the [Fn shortcut histories](#round-seventeen-digest-changes)
from 6,196 to 6,200. The 28,800 generation comparisons remain separate.
Reverting each decision independently in memory caused its corresponding
generated cases to fail. The [oracle](lock_oracle.py) tracks the mode,
menu row, outstanding work, press origins and manual clearance separately.
Returning to photo cannot supply a clear switch sample. All three searches
include photo, video and an unsettled mode. The service search also
opens and cancels setup. Recovery can require a new stock pair before
reconciliation and a later switch check. It never uses sleep.

| Search through six inputs | States expanded | Inputs per state | Transitions | Recoveries |
| --- | ---: | ---: | ---: | ---: |
| Arrow | 1,074 | 101 | 108,474 | 840 |
| Arrow and movie shortcut | 1,828 | 36 | 65,808 | 2,052 |
| Movie shortcut with service outcomes | 1,723 | 40 | 68,920 | 1,248 |
| Total | 4,625 | | 243,202 | 4,140 |

Run `python3 -B tools/ci_offline.py lock_sequences` at the repository
root. To repeat the eight added tests with the isolated GNU controller,
run the following from the integration directory.

```sh
python3 -B - <<'PY'
import unittest
from unittest.mock import patch
from evidence import verify_engine
from lock_checks import fixtures
import test_lock_sequences as buttons
verify_engine()
suite = unittest.TestSuite(buttons.LockSequences(name) for name in (
    "test_duplicate_up_after_repress_preserves_snap_and_exposure_owners",
    "test_setup_arrow_rearms_with_a_residual_stock_warning",
    "test_orphan_up_after_unbinding_cannot_clear_stock_warning",
    "test_generated_repress_and_late_release",
    "test_generated_unbound_orphan_requires_a_new_stock_pair",
    "test_generated_setup_arrow_release_before_and_after_cancel",
    "test_nonphoto_press_released_in_photo_cannot_clear_stock_warning",
    "test_setup_orphan_release_keeps_stock_warning_until_photo_recovery",
))
with patch.object(buttons, "fixtures", lambda _: fixtures(True)):
    assert unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()
PY
```

The adapters still run on the host. The [native comparison](#reproduce-the-current-report)
and [compact replay](code_space/README.md#reproduction) use the same
controller programs, stock inputs, 548 scenarios, 7,242 events, 2,692
routing cases, 132 display frames and 264 desktop views as the
[notice catalogue comparison](#notice-catalogue-digest-changes).
All 72 localized notice histories retain digest `bb598ed7b5bd`.
The 1,105 bounded focus cases retain SHA-256
`b68c78cf4021825215ef47a157290c65c8de58a44da69e02abc47f480b04c5ed`.
The source of event order, physical menu dispatch and actual focus
reconciliation remain unverified. No camera or firmware output was used.

## Notice catalogue digest changes

For PEN-F E122 stock 3.1 build 3101, compared with
`a39430ac03209be5408749d9ae2db4dad38b2b24`, the [integration report](integration-evidence.json)
changes from `418232f41ce8303ea597f3171bf0e8636f6d2e94ca29836d4ced5093fa032eb2`
to `0b1f5e26d1e25b52f7a2e97583c131906146e5a2418a2af60ac2599128b9eddf`.
The [space study](code_space/evidence.json) changes from
`6011e28903704fa8f98f223b9fe54ad93be302a85dcfa474365bc11dd507a871`
to `c5b803ba5f47362d93df3e076e299acd7288013531303c3fb6e8349d760d5a49`.

The original adapter returned `icon-focus` for 4/esp while the preview
showed **AFL bloqueado**. The manual preview hid both messages for
unknown ID 34. A UI clock step from `0xffffffff` to zero suppressed
the next notice on both adapters. The [shared catalogue](../penf_snap_focus/snap_focus_notices.py)
now supplies the asset at press time. The [clock rules](afl_assignments/NOTICE.md#ui-clock-in-the-model)
retire the previous label on a backward step and accept the current tick.
An omitted key time shares the last UI tick. An explicit invalid time
still cancels the notice.

The table uses SHA-256 prefixes.

| Source or result | Previous → current | Reason |
| --- | --- | --- |
| `snap_focus_notices.py` | new → `7d933825901d` | Share six strings, the 34 menu tags, strict resource matching and English fallback for new notices. |
| `snap_focus_locks.py` | `46a25a6bc41d` → `42b0655a25ab` | Select the asset in Notice, handle clock resets and reserve icons for width failure. |
| `snap_focus_session.py` | `dd2aa484311a` → `4d36a5aa08f6` | Distinguish an omitted UI time from an explicit zero on logical keys. |
| `body.py` | `34aab9ab1f55` → `5536db901a02` | Apply the same rule to raw keys. |
| `afl_assignments/languages.py` | `5f169f7e29ef` → `209db6a0afd5` | Use the shared catalogue while retaining strict stock font checks. |
| `afl_assignments/test_evidence.py` | `e35e597a1eda` → `99c5296a0f82` | Check English and icons for invalid pairs without accepting the pair as stock evidence. |
| `preview.py` | `6c90cfcc7ddd` → `3e1db399b3e5` | Embed the shared text and menu mapping. |
| `workflow.py` | `b662114dcf30` → `e9a0ec872671` | Record the actual display asset and remaining time. |
| `notice.js` | `50b875413bb4` → `04c4b6957d7f` | Show English for unknown or mismatched menu selections. |
| `dom_test.js` | `a7fffab19e84` → `4ca52153737f` | Check visible English feedback for both controls on ID 34 and 4/enu. |
| Python HTML | `6f7fde51de5f` → `3bf28bb197fb` | Include the corrected interactive selection. |
| GNU HTML | `3fdf3a6b27ea` → `59e6cd0de6a7` | Both GNU workflows embed the same corrected script. |
| `lock_checks.py` | `9a237f497a70` → `0a9f1173baed` | Compare the raw and logical displays across a simulated wrap. |
| `routing.py` | `3910a707f6a3` → `f2c9e4a27dd4` | Include the new cases in each differential replay. |
| `localized_notices` | new → `bb598ed7b5bd` | Check both blocked actions, releases and expiry in 72 histories. |
| `test_body.py` | `9b36315a176b` → `1fb25b62d5e5` | Require all 72 routing cases. |
| `test_lock_routing.py` | `ea46f94c4bf8` → `f17379246e74` | Check localized assets, icons, restart, omitted time and stale paints. |
| `verify.py` | `9ddf40a1ef5e` → `9c427740fcc0` | Pin the shared catalogue in the model sources. |
| `code_space/probe.py` | `db141a23207d` → `32482dfc9965` | Pin the catalogue and integration report in the space study. |
| Compact replay model and both copies | `f78dca423531` → `1282d20f5e5a` | Increase routing cases from 2,620 to 2,692 and calls per copy from 31,119 to 31,417. Each still has 4,932 distinct inputs. |
| `code_space/test_evidence.py` | `d1c116268e7f` → `2ed476e9f657` | Check the study hash, catalogue fingerprint and routing total. |

The added routing group covers Focusing and Ready for all 34 menu pairs,
34/jpn and 4/enu. The adapters and text selection run on the host. GNU
MN10300 executes the isolated controller. The 132 display frames retain
digest `bf0c5c432c90`. All previous routing groups, controller traces,
stock observations and HSL hashes are unchanged. The stock language
probe still rejects an invalid resource pair. English feedback gives no
evidence of a usable physical font after a failed reload.

The six strings and offsets still take 150 bytes. Both compact copies
retain their instruction maxima. The three-language estimate remains
5,632 of 7,232 candidate bytes with a margin of 1,600. No placement is
qualified.

Repeat the [full native comparison](#reproduce-the-current-report) and
the [space study](code_space/README.md#reproduction). Run
`python3 -B tools/ci_offline.py` for the offline suites and
`python3 -B -S research/penf_snap_integration/afl_assignments/probe.py --compare`
for the stock language evidence. Chrome Headless Shell checked 264 views
at each of 320, 420 and 820 pixels. Clock continuity across sleep, glyph
reuse and physical display delivery remain open.

### Suggested index entries for the notice catalogue

For `RESEARCH.md`

```md
- The [shared notice catalogue](research/penf_snap_integration/PLAN.md#notice-catalogue-digest-changes) passed 72 virtual histories across 34 menus, two invalid pairs and a simulated UI clock wrap.
```

For `ROADMAP.md`

```md
- [ ] Check the [notice clock](research/penf_snap_integration/afl_assignments/NOTICE.md#ui-clock-in-the-model) across sleep and wake on PEN-F 3101, including the first blocked press after wake.
```

For `research/penf_snap_focus/SNAP-FOCUS-STATUS.md`

```md
- Both virtual adapters show [localized lock notices](../penf_snap_integration/afl_assignments/NOTICE.md) with English fallback for unknown IDs and mismatched tags. Physical timing remains open.
```

For `research/penf_snap_focus/OFFLINE-PLAN.md`

```md
- Repeat the [notice catalogue comparison](../penf_snap_integration/PLAN.md#notice-catalogue-digest-changes) with `python3 -B research/penf_snap_integration/verify.py --native`.
```

For `research/penf_snap_focus/README.md`

```md
- [Shared notice catalogue](snap_focus_notices.py) and [UI clock checks](../penf_snap_integration/afl_assignments/NOTICE.md#ui-clock-in-the-model)
```

## Notice languages digest changes

For PEN-F E122 stock 3.1 build 3101, compared with
`4348623299127db972eb613f032947923a42d42f`, the [integration report](integration-evidence.json)
changes from `5cb6cb6f82a251d1c4fcb420eba3159b848be4293188066878fe7a041cee4cbc`
to `418232f41ce8303ea597f3171bf0e8636f6d2e94ca29836d4ced5093fa032eb2`.
The [space study](code_space/evidence.json) changes from
`e609fcdb19e7df2a381eb28b59a91e07992535ac323ad19f3988d79235eb9ef2`
to `6011e28903704fa8f98f223b9fe54ad93be302a85dcfa474365bc11dd507a871`.
The table uses SHA-256 prefixes.

| Source or result | Previous → current | Reason |
| --- | --- | --- |
| `afl_assignments/languages.py` | `ff53c443bef4` → `5f169f7e29ef` | Select three text pairs by validated setting 1509 and check the active stock font. |
| `afl_assignments/test_evidence.py` | `166f33681d52` → `e35e597a1eda` | Check all 34 ID and tag pairs, invalid selections, wording and the documented mapping. |
| `preview.py` | `79a2842ed60c` → `6c90cfcc7ddd` | Separate the menu choices from the three notice languages. |
| `notice.js` | `89152f5ea64a` → `50b875413bb4` | Resolve both manual controls through the selected menu's text pair. |
| `dom_test.js` | `20da2207b50e` → `a7fffab19e84` | Exercise both actions in every menu and reject an invalid ID. |
| `workflow.py` | `6740cc89e119` → `b662114dcf30` | Localize live lock decisions in the desktop replay. Keep the simulated width failure separate. |
| `test_lock_routing.py` | `b0ecbd1fdc7e` → `ea46f94c4bf8` | Check exact replay order, text, expiry and icon controls. |
| `verify.py` | `e3058a503bfe` → `9ddf40a1ef5e` | Include the presentation catalogue in the integration source hashes. |
| Display scenarios | `1610d245351c` → `bf0c5c432c90` | Nine extra frames cover Spanish, Japanese and a German menu with English text. |
| Python HTML | `10c9143177a0` → `6f7fde51de5f` | Embed the new frames, menu map, text pairs and help. |
| GNU HTML | `813ac07c2d60` → `3fdf3a6b27ea` | The isolated and stock workflows produce the same updated replay. |
| `code_space/catalogue.py` | `9f1e10eeee2b` → `e34cd62ff0a6` | Measure the shared strings and record their mapping, sizes and verified Japanese code points. |
| `code_space/probe.py` | `4fff3fd37f05` → `db141a23207d` | Pin the full integration report. |
| Compact replay model and both copies | `a4f07a15693d` → `f78dca423531` | Include 132 display frames. Each copy still receives 31,119 calls with 4,932 distinct inputs. |
| `code_space/test_evidence.py` | `86c0d24161c8` → `d1c116268e7f` | Pin the revised study and test each Japanese string against its verified characters. |

Only display data and source fingerprints changed in the integration
report. The 548 controller scenarios, 7,242 events, routing, stock and
HSL results match the previous digests. The [assignment report](afl_assignments/evidence.json)
retains the stock inventory and both menu orders. Its 105 modeled menu
cases are independent of the presentation choice.

**Static checks.** The active banks cover both notices for all 34 IDs.
The [Japanese check](code_space/test_evidence.py) verifies all nine
strings against the saved subset from bank 51. It rejects a missing
U+52B9 and a new U+221E. The three-language estimate remains 5,632 of
7,232 candidate bytes, with 1,600 left or 532 with the proposed SD reader.
No placement is qualified. If Japanese glyph reuse fails on camera,
drop only Japanese and keep Spanish. Physical display remains open.

Repeat the [full native comparison](#reproduce-the-current-report)
and the [space study](code_space/README.md#reproduction). Run
`python3 -B tools/ci_offline.py` for the input-free tests and
`python3 -B -S research/penf_snap_integration/afl_assignments/probe.py --compare`
to check the stock menu and OSD inputs. Chrome Headless Shell checked
all 264 desktop views at each of 320, 420 and 820 pixels.

## Round seventeen digest changes

For PEN-F E122 stock 3.1 build 3101, compared with
`3d39c513de49f6b1785235617da20d6152f8499b`, the [integration report](integration-evidence.json)
changes from `a2cde02c1d4cb43165bebd0d40f51465ba51eaed66ba4c7ef2269cee4eda6aea`
to `5cb6cb6f82a251d1c4fcb420eba3159b848be4293188066878fe7a041cee4cbc`.
The [space study](code_space/evidence.json) changes from
`5058ddf85a39b348d0edc22de4b5cba727173a12a958f50fd20f5ac7a898544d`
to `e609fcdb19e7df2a381eb28b59a91e07992535ac323ad19f3988d79235eb9ef2`.
The table uses SHA-256 prefixes.

| Source or result | Previous → current | Reason |
| --- | --- | --- |
| `snap_focus_locks.py` | `1a572263f313` → `46a25a6bc41d` | Require ordinary navigation for an orphan release, disqualify substitute non-photo releases and allow explicit removal of an idle stock binding. |
| `lock_oracle.py` | `8653c4f752bc` → `0765191cb84c` | Keep registered stock assignments across sleep and distinguish photo shortcuts from other contexts. |
| `snap_focus_controller.py` | `a905c68ccc12` → `b11b50888b46` | Ignore overtaken callbacks and validate producer evidence before closing a query. |
| `traces.py` | `422d42cf4993` → `ff6d909769fe` | Distinguish stale callbacks from terminal contradictions. |
| `callback_checks` | new → `8e531201f381` | Add 13 histories and 129 events to both Python and GNU comparisons. |
| `test_lock_sequences.py` | `69e3e52bc0ae` → `c6725667b00d` | Generate alternate releases, registration changes and non-photo Fn taps. Test setup OK. |
| `test_snap_focus_controller.py` | `c1e51cc465fa` → `83243dfe227a` | Check ten old or tied deliveries and reject attempts to repair a terminal failure. |
| `test_controller.py` | `3380d0d7173b` → `555af693ebcd` | Compare the raw body and logical session up to confirmation 13. |
| `afl_assignments/probe.py` | `b0a3d514cb21` → `2318c8b269cc` | Check the two Fn selectors, common stock choices and null action in existing pinned inputs. The saved assignment report is unchanged. |
| `code_space/probe.py` | `acb8f5f53e7e` → `4fff3fd37f05` | Pin the new integration report. |
| Compact replay model and both copies | `a7d0d0176e98` → `a4f07a15693d` | Each copy receives 31,119 calls with 4,932 distinct inputs, previously 30,990 and 4,908. The measured sizes and instruction maxima are unchanged. |
| `code_space/test_evidence.py` | `0ede0b75a92c` → `86c0d24161c8` | Check the new study hash and scenario totals. |

### Regression evidence

The named tests below failed with the starting adapters. For this
comparison only, load `snap_focus_locks.py` and `snap_focus_controller.py`
from `3d39c51` and keep the new tests and oracle. The [R1–R4 rules](CONTROLLER.md#per-key-state-machine)
and [clearing-site audit](CONTROLLER.md#clearing-site-audit)
keep key ownership, stock focus reconciliation and exposure evidence separate.

- `test_alternate_up_without_press_preserves_stock_afl_warning` reproduced
  an unordered AFL release on movie shortcut `0x50` followed by an
  alternate action 7 up at sequence 20. Both expanded searches found a
  shorter prefix from Off. An orphan focus up followed by an alternate
  hold up incorrectly removed the warning on `0x34` and `0x50`.
- `test_registered_fn_lock_can_be_reassigned_in_setup_after_release` and
  `test_generated_registered_shortcut_recovery` found no way to give a
  registered key back. The model now accepts explicit removal after
  release. [Static assignment evidence](afl_assignments/README.md#changing-an-fn-assignment)
  distinguishes a setting change from the held-key registry. The real
  menu write and an independent focus witness remain open.
- `test_generated_nonphoto_fn_tap_cannot_release_photo_warning` caught
  both assigned and unassigned taps in video and during mode transition.
  The conservative [recovery rule](USER-GUIDE.md#back-to-normal) requires
  a photo release or sleep. A new focus witness, switch check and explicit
  selection still follow.
- `test_out_of_order_callback_leaves_query_open_for_first_ordered_result`
  and `test_session_and_body_accept_ordered_callback_after_stale_delivery`
  caught the controller staying pending after a valid callback 13.
  The [reference](reference.py) and [native dispatcher](native_controller.py)
  already reject sequences at or below their global watermark. With
  activation 10, copy 11 and acceptance 12, the direct controller and
  logical session now agree with the body, reference and GNU controller
  on pending after 11 or 12 and Ready after 13. Three ordered failures
  remain terminal. The 1,918-byte program and ABI, all 535 earlier
  histories, routing groups, display, stock and HSL digests are unchanged.

| Search | States expanded | Inputs per state | Transitions | Recoveries without sleep |
| --- | ---: | ---: | ---: | ---: |
| Arrow | 481 | 96 | 46,176 | 344 |
| Arrow and movie shortcut | 538 | 31 | 16,678 | 477 |
| Movie shortcut with service outcomes | 523 | 34 | 17,782 | 358 |
| Total | 1,542 | | 80,636 | 1,179 |

The 28,800 generation cases and 6,176 earlier Fn histories still run.
Twelve registration histories and eight non-photo taps bring the Fn
total to 6,196. Run `python3 -B tools/ci_offline.py lock_sequences`
for all 25 sequence tests. To repeat the focused tests with the isolated
GNU controller, run this from `research/penf_snap_integration`. The host
models all inputs. There is no physical test.

```sh
python3 -B - <<'PY'
import unittest
from unittest.mock import patch
import test_controller as callbacks
import test_lock_sequences as buttons
from evidence import verify_engine
from lock_checks import fixtures
verify_engine()
suite = unittest.TestSuite(buttons.LockSequences(name) for name in (
    "test_alternate_up_without_press_preserves_stock_afl_warning",
    "test_registered_fn_lock_can_be_reassigned_in_setup_after_release",
    "test_generated_registered_shortcut_recovery",
    "test_generated_nonphoto_fn_tap_cannot_release_photo_warning",
))
suite.addTest(callbacks.Decisions("test_session_and_body_accept_ordered_callback_after_stale_delivery"))
with patch.object(buttons, "fixtures", lambda _: fixtures(True)), \
        patch.object(callbacks, "fixtures", lambda _: fixtures(True)):
    assert unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()
PY
```

The [full comparison](#reproduce-the-current-report) checks the original
program. Repeat the [compact comparison](code_space/README.md#reproduction)
with `python3 -B -S research/penf_snap_integration/code_space/probe.py --compare`.
A search with `git grep -n toolchains -- '*.py' '*.sh' '*.js' '*.yml'`
found only root-relative directory creation in `tools/build_mn103_emulator.py`
and `tools/prepare_mn103_sim.py`. The root ignore rule covers the worktree
symlink as well.

## Round sixteen digest changes

Starting at `c97539d6533bb1402c16ec85b64439fb4a55dd93`, PEN-F E122 stock 3.1
build 3101, the [integration report](integration-evidence.json) changed from
`d780b70a7ce1dc5fe16eee89b2ec14a4edf893d3ebd77cb4be9d83b2e2fb5344`
to `a2cde02c1d4cb43165bebd0d40f51465ba51eaed66ba4c7ef2269cee4eda6aea`.
Only the first four source fingerprints below changed in that report.
The [space study](code_space/README.md#reproduction) changed from
`dacb956eb1026a9ef098b2adf714560bc5aa856a161b5b6e9d5b266bcf02dc98`
to `5058ddf85a39b348d0edc22de4b5cba727173a12a958f50fd20f5ac7a898544d`.
Both compact replays and all measurements are unchanged. The table uses
SHA-256 prefixes.

| Source or result | Previous → current | Reason |
| --- | --- | --- |
| `snap_focus_locks.py` | `cf7c415d873c` → `1a572263f313` | Restrict per-key warning removal to an ordered, unconflicted stock release. |
| `snap_focus_session.py` | `c68125e87d03` → `dd2aa484311a` | Preserve warnings on logical Snap presses. |
| `body.py` | `7cbb0aae043f` → `34aab9ab1f55` | Preserve warnings on raw Snap presses. |
| `lock_oracle.py` | `e157ff54f75b` → `8653c4f752bc` | Distinguish an old warning from a new focus action and retain MF ownership after expiry. |
| `test_lock_sequences.py` | `2b8edc80b035` → `69e3e52bc0ae` | Exercise both recovery paths, rebind during a blocked press and deadlines on a monotonic clock. |
| `code_space/probe.py` | `288a2afcda1b` → `acb8f5f53e7e` | Pin the integration report. |
| `code_space/evidence.json` | `dacb956eb102` → `5058ddf85a39` | Only the integration and probe hashes changed. |
| `code_space/test_evidence.py` | `21a6a9c3334d` → `0ede0b75a92c` | Pin the space study. |

### Stock release and deadline coverage

With the starting adapters, `test_snap_press_cannot_authorize_focus_after_unordered_stock_afl_up`
reached Focusing after an unnumbered stock AFL release on Fn1, reassignment
and a Snap press. The [generator](test_lock_sequences.py) first diverged
on that press, before reconciliation. The original shortcut release test
also caught the missing warning. A separate rebind test caught a blocked
lock up clearing a warning raised during its hold. The [audit](CONTROLLER.md#clearing-site-audit)
lists every clearing site. The updated tests require Unavailable and no
target until the [recovery conditions](USER-GUIDE.md#back-to-normal) hold.

The three searches still expand one shortest path per symbolic state
through five inputs and compare every sixth input. The added 100-tick
advance expires any live selection within its synthetic budget. The
other operations in these short prefixes cannot exhaust a fresh budget.
The [boundary test](CONTROLLER.md#lock-handling-at-the-deadline) checks
the adjacent ticks separately. The [oracle](lock_oracle.py) rejects
backwards time. Delayed input IDs remain valid test cases.

| Search | States expanded | Inputs per state | Transitions | Recoveries without sleep |
| --- | ---: | ---: | ---: | ---: |
| Arrow | 481 | 95 | 45,695 | 344 |
| Arrow and movie shortcut | 538 | 31 | 16,678 | 477 |
| Movie shortcut with service outcomes | 523 | 33 | 17,259 | 358 |
| Total | 1,542 | | 79,632 | 1,179 |

The generation matrix still checks 28,800 cases. Adding expiry alongside
confirmation and disable yields 6,144 Fn histories. Another 32 inject a
warning during a Snap hold and exercise sleep, remount and reconciliation.
The model must still obtain a new switch level and confirm a fresh request.
The nine deadline cases check the display, ownership and lack of an AFL
call from Focusing, Ready and transfer failure at three delivery times.
No optical or physical button result follows from these checks.

Run `python3 -B tools/ci_offline.py lock_sequences` from the root for all
21 lock sequence tests. The [full verification](#reproduce-the-current-report)
uses the original controller and pinned GNU engine. To repeat the four
focused tests with the isolated GNU controller, run the following from
`research/penf_snap_integration`. Input routing still runs on the host.

```sh
python3 -B - <<'PY'
import unittest
from unittest.mock import patch
import test_lock_sequences as tests
from evidence import verify_engine
from lock_checks import fixtures
verify_engine()
suite = unittest.TestSuite(tests.LockSequences(name) for name in (
    "test_snap_press_cannot_authorize_focus_after_unordered_stock_afl_up",
    "test_snap_release_after_unordered_stock_afl_up",
    "test_consumed_lock_release_preserves_warning_from_rebind",
    "test_afl_at_deadline_keeps_mf_without_confirming_or_showing_a_notice",
))
with patch.object(tests, "fixtures", lambda _: fixtures(True)):
    assert unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()
PY
```

## Round fifteen digest changes

Starting at `a9e3a98ae87c6158264cebafe7afd346b39b2e73`, PEN-F E122 stock 3.1
build 3101, the [integration report](integration-evidence.json) changed from
`0d6909f7ec4930cae25a094d60b044a57ccea0f2d89809e08ce9ac959315adb8`
to `d780b70a7ce1dc5fe16eee89b2ec14a4edf893d3ebd77cb4be9d83b2e2fb5344`.
Only the first five source hashes below changed in that report. Controller
bytes, routing groups, trace, display, stock, HSL and capture results
remain identical. The table uses SHA-256 prefixes.

| Source or result | Previous → current | Reason |
| --- | --- | --- |
| `snap_focus_locks.py` | `90f5a4b8dd01` → `cf7c415d873c` | Preserve a Snap shortcut's release, share edge ordering and check live assignment conflicts. |
| `snap_focus_session.py` | `7d62a30e71e7` → `c68125e87d03` | Rearm an unnumbered release, retire the key warning on a new owned press and support a drained input stream. |
| `body.py` | `f2b1f9b5ffca` → `7cbb0aae043f` | Apply the same edge and reset rules and distinguish a simulated press from missing input. |
| `workflow.py` | `c55f4ccea604` → `6740cc89e119` | Supply two ordered IDs for a simulated tap. |
| `lock_oracle.py` | `3be90c5ea087` → `e157ff54f75b` | Model guard denial, context, service results, shortcut ownership, selection and distance. |
| `test_lock_sequences.py` | `c1d67df3eee0` → `2b8edc80b035` | Check both regressions, assignment, reset, failed services and generated Fn histories. |
| `test_snap_focus_session.py` | `c3ac77a3873f` → `60c3d11081b5` | Separate missing releases from stale numbered releases. |
| `tools/ci_offline.py` | `f4ed18bb8fcd` → `eefcdc6cc117` | Keep the standalone lock command available outside the default steps. |
| `offline-checks.yml` | `cf9e42b20aa7` → `dbe05fe1cd08` | Run lock sequences once through integration discovery. |
| `tests/test_ci_offline.py` | `a107e364662d` → `1c5adfc0c0b3` | Reject a second lock sequence step. |
| `code_space/probe.py` | `f58d9bee8cd3` → `288a2afcda1b` | Pin the new integration report. |
| `code_space/evidence.json` | `2abb552f52a1` → `dacb956eb102` | Update the integration and probe hashes only. |
| `code_space/test_evidence.py` | `4526a63d275c` → `21a6a9c3334d` | Pin the resulting space report. |

Both compact replays and all measurements in the [space study](code_space/README.md#reproduction)
are unchanged. Its report now hashes to
`dacb956eb1026a9ef098b2adf714560bc5aa856a161b5b6e9d5b266bcf02dc98`.

### Shortcut and lock coverage

The [two regression tests](test_lock_sequences.py)
`test_snap_release_after_unordered_stock_afl_up` and
`test_missing_snap_release_rearms_without_borrowing_next_sequence`
failed with the starting adapters. The first passed an owned release
to stock. The second left the logical key held and advanced the raw
adapter clock. Both generated shortcut tests also failed independently
on the starting adapters. See the [ownership rules](CONTROLLER.md#fn1-and-fn2-as-snap-shortcuts)
and [static counter checks](CONTROLLER.md#input-counter-and-sleep).

The [oracle](lock_oracle.py) supplies expected decisions without importing
the production resolver. The three searches start Off, Focusing and Ready.
Each checks every next input from the shortest path to each state through
five inputs, including the sixth edge. State identity includes the saved
assignment context and result. Recovery ends with a newly confirmed request.

| Search | States expanded | Inputs per state | Transitions | Recoveries without sleep |
| --- | ---: | ---: | ---: | ---: |
| Arrow including denied guards and unknown assignments | 412 | 94 | 38,728 | 305 |
| Arrow and movie shortcut sharing the AEL slot | 436 | 30 | 13,080 | 382 |
| Movie shortcut with ordinary, alternate and target-AF dispatch and independent service outcomes | 424 | 32 | 13,568 | 295 |
| Total | 1,272 | | 65,376 | 982 |

The generation matrix now uses 16 assignment and key pairs, giving
28,800 comparisons. The shortcut matrix crosses four initial states
(including transfer error), two keys, four prior stock histories, two
assignments on each edge, four sequence choices on each edge and a
confirmation or disable step. These 4,096 histories include missing,
old and tied IDs. Another 32 inject a stock focus warning during an
owned press. The tests compare ownership, held keys, input clocks,
distance, status, focus warnings, reconciliation, exposure level and
slot, calls, cleanup eligibility and notices. This is a bounded host
comparison. Physical delivery and signal ordering remain open.

Run `python3 -B tools/ci_offline.py lock_sequences` for the 18 lock
sequence tests alone. Integration discovery found each test once at
the starting revision. The extra invocation came from the separate CI
step, which has been removed. The [full report command](#reproduce-the-current-report)
also checks the isolated GNU controller and the bounded stock probes.

## Round fourteen digest changes

Starting at `49b8bdfb8df4f2540b3c06b5154caed8d27f8c6c`, PEN-F E122 stock 3.1
build 3101, the [integration report](integration-evidence.json) changed from
`27db176929b8127df32634db4ce3c0299e80c7774ba8222936097ca78a2822d9`
to `0d6909f7ec4930cae25a094d60b044a57ccea0f2d89809e08ce9ac959315adb8`.
The table uses SHA-256 prefixes. Both routing sections yield the same
five changed groups.

| Source or result | Previous → current | Reason |
| --- | --- | --- |
| `snap_focus_locks.py` | `ecd3b10d1e3b` → `90f5a4b8dd01` | Track one owner per key, possible focus work separately and a single AEL slot. |
| `lock_checks.py` | `1c6eb470d6a4` → `9a237f497a70` | Check stock pass-through, lost releases and uncertain exposure against the four rules. |
| `lock_oracle.py` | new → `3be90c5ea087` | Predict decisions and effects from a symbolic action table without importing the adapters or their lock code. |
| `inactive_locks` | `68f0ccfec052` → `f4627f32ae87` | Withhold predictions on late and unordered stock presses. |
| `lock_matrix` | `efdf316c3748` → `e3939060dc5a` | Pass changed-profile releases even after a blocked press. |
| `lock_recovery` | `245290cb1092` → `ea8e7fa37ec5` | Unobserved exposure holds invalidate AEL while preserving focus. |
| `routed_locks` | `e731798f88bd` → `79496357cae5` | Compare late, missing and replacement presses on the arrow and movie shortcut. |
| `synthetic_locks` | `3493c072ec61` → `49a499afd652` | Forward unknown actions and orphan releases without guessing a service call. |
| `test_lock_routing.py` | `640439790c8f` → `b0ecbd1fdc7e` | Cover the four failures on the starting revision and update ownership expectations. |
| `test_lock_sequences.py` | `8451acde20f5` → `c1d67df3eee0` | Exercise both adapters, the independent oracle and the fixed-key hold followed by the movie toggle. |
| `tools/ci_offline.py` | `bd070c48df1f` → `f4ed18bb8fcd` | Report the native two-key comparison among CI exclusions. |
| `code_space/probe.py` | `1f0697e59ba5` → `f58d9bee8cd3` | Pin this report in place of the integration record from `9196738`. |
| `code_space/test_evidence.py` | `e14e4de46535` → `4526a63d275c` | Require the pin and always compare controller measurements. |
| `code_space/evidence.json` | `0afdea757841` → `2abb552f52a1` | Update the integration and probe hashes and the dependent replay only. |
| Compact replay model and both copies | `5abe3fb823f5` → `a7d0d0176e98` | Each copy now sees 30,990 events and 4,908 distinct inputs, previously 30,920 and 4,911. |

The [space study](code_space/README.md#reproduction) reproduced at
`9196738`. Its old pin rejected even `49b8bdf`. The refreshed report
retains the original study base, controller bytes, budgets and supply
measurements. Its SHA-256 is
`2abb552f52a15140e038f33c00926c6e38aca7e9aa5b314bbb62e4623a2d3579`.

### Ownership and recovery checks

The [per-key rules](CONTROLLER.md#per-key-state-machine) distinguish a
confirmed owner from possible stock work. The four named tests in
`ReviewRegressions` failed with the original lock code. A contradictory
stock up retained a true latch, unresolved inactive presses retained a
false latch, a newer or invalid up let focus clear, and a lost up let Snap
consume the next AFL after disable. The [fixed-key case](test_lock_sequences.py)
also checks generation 4 after down 5 and a change to action 8. Both
invalidate the level before the toggle at 7. A stock up can already
have executed, so the model discards its prediction and never tries a
second unlock. These are host observations. See the [changed-profile
controls](afl_assignments/README.md#press-and-release) for the separate
bounded stock evidence.

The searches start Off, Focusing and Ready. Each expands the shortest
prefix to every distinct state through five inputs and checks every
next input, including step six. They retain status, pending focus, key
warnings, owners, assignments, the shared slot and the exposure level.
For these alphabets a down ID is absent, 1 or above 1. Old input 1
can only tie or precede an ordered down. The generation matrix separately
tests replay at the actual down ID. No random sampling is used.

| Search | States expanded | Inputs per state | Transitions | Recoveries without sleep |
| --- | ---: | ---: | ---: | ---: |
| Arrow with ordinary, unknown and override routes | 314 | 90 | 28,260 | 244 |
| Arrow hold or split and movie toggle or override | 436 | 30 | 13,080 | 382 |

Each recovery drains the affected keys, reconciles focus, checks the
switch, restores a missing exposure level with a hold if needed and
confirms a new attempt. The additional matrix crosses 12 assignments
and keys with four edge types, the same or a changed assignment and
five generation inputs (absent, current, older, newer and invalid).
Three idle prefixes each have five sequence choices. Three held and
two disabled or dismissed prefixes also use the original down ID.
This gives 12 × 4 × 2 × 5 × (3 × 5 + 5 × 6) = 21,600 comparisons.
It includes competing Fn2 ownership. Both adapters must match the
oracle on consumption, call list, notice, withdrawal, focus conflicts,
AEL level and slot. The oracle assumes successful setters. The
1,612-case stock matrix also tests failures. All lock routing runs
on the host. The isolated controller, 535 scenarios, 7,113 events,
739 interruption orders, display, stock and HSL digests are unchanged.
Physical focus and exposure retention remain open.

Run these commands from the root with the [pinned inputs](../../REPRODUCING.md).

```sh
python3 -B tools/ci_offline.py lock_sequences
(cd research/penf_snap_integration && python3 -B -m unittest -v test_lock_routing.ReviewRegressions)
python3 -B tools/ci_offline.py
sh research/penf_snap_focus/run_focus_checks.sh --offline
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B research/penf_snap_integration/verify.py --native
python3 -B tools/run_checks.py --native
python3 -B tools/ci_offline.py interruption_order
for probe in research/penf_snap_focus/*/probe.py research/penf_snap_focus/check_focus_rendering.py \
             research/penf_snap_integration/*/probe.py research/penf_snap_integration/variants/audit.py \
             research/penf_snap_integration/afl_assignments/sleep.py \
             research/penf_snap_integration/afl_assignments/two_keys.py
do
    python3 -B "$probe" --compare || exit 1
done
```

## Round thirteen digest changes

Baseline `9196738840bbd8df01761b0a784d0a3470e96af2`, PEN-F E122 3.1 build 3101.
The lock sources and reports at this base match `96d102d`. The
[integration report](integration-evidence.json) changed from SHA-256
`f9520245709fb344ce55717a6c8104a854816e1f98a8c1197f9140f194285d7e`
to `27db176929b8127df32634db4ce3c0299e80c7774ba8222936097ca78a2822d9`.
The table uses SHA-256 prefixes. Both routing sections cover the same
two changed groups.

| Source or result | Previous → current | Reason |
| --- | --- | --- |
| `snap_focus_locks.py` | `c93ce03adab9` → `ecd3b10d1e3b` | Separate exposure prediction from focus conflicts, pass stock releases and track the single AEL slot. |
| `lock_checks.py` | `8ccfabf8acf5` → `1c6eb470d6a4` | Check stock release ownership and focus reconciliation during a rejected exposure press. |
| `lock_matrix` | `9902a879d06a` → `efdf316c3748` | Stock receives a changed-profile release even when its effect cannot be predicted. |
| `lock_recovery` | `020d95a83634` → `245290cb1092` | Eight exposure-only rejection histories now allow an independent focus witness before key-up. |
| `afl_assignments/probe.py` | `f1e5e56d02ff` → `b0a3d514cb21` | Carry the captured held array across press frames. The original assignment report is unchanged. |
| `afl_assignments/two_keys.py` | new → `dfe0d57704d0` | Reuse the stock press, getter and release windows on two keys. |
| `afl_assignments/two_keys.json` | new → `3a63ee8c72ff` | Four toggle cases and controls for a direct release and two holds. |
| `afl_assignments/test_evidence.py` | `49bf342a01b5` → `166f33681d52` | Pin the two-key observations and the two underlying manifests. |
| `test_lock_routing.py` | `3fea6f2265b1` → `640439790c8f` | Check stock up delivery after a replacement and contradictory generations. |
| `test_lock_sequences.py` | `7dd12d4d5f03` → `8451acde20f5` | Explore unresolved bindings, repeated edges, overlapping keys and recovery without sleep. |

The [per-key rules](CONTROLLER.md#per-key-state-machine) preserve the
owner decision of 2026-12-22. Uncertain exposure never vetoes focus
clearance. Active Snap rejects a toggle without a known level. Possible
AFL still requires release and a separate focus witness. The
[two-key probe](afl_assignments/README.md#a-hold-and-a-toggle-on-different-keys)
establishes a shared held slot. The time at which a hold changes the
getter remains unknown. No physical button test has run.

Run `python3 -B tools/ci_offline.py lock_sequences` at the repository root.
Both breadth-first searches start Off, Focusing and Ready and examine
all prefixes through six inputs using the shortest path to each equivalent
state. Only the presence of an ordered press or release matters for the
next old ID of 1. The state retains selection, pending focus, each owner,
release history, AEL slot and level, and AFL work. Both adapters run on
the host. The independent stock model assumes successful setters.

| Input set | States expanded | Inputs per state | Transitions | Recovery paths |
| --- | ---: | ---: | ---: | ---: |
| Up arrow, including unknown assignments, override, mismatched generation, repeat and long | 847 | 82 | 69,454 | 731 |
| Up arrow hold or split and movie shortcut toggle or unverified override | 1,815 | 20 | 36,300 | 1,857 |

Recovery also covers states first reached on the sixth input. It drains
held keys, reconciles focus, checks the switch, resolves unknown AEL with
a complete hold when needed and confirms a new attempt without sleep.
Separate cases exercise the fixed key and Fn1, a shortcut conflict and
the unverified override on `0x68`. Repeat the [native comparison](#reproduce-the-current-report)
and the [assignment probes](afl_assignments/README.md#reproduction).
The isolated controller, all 535 scenarios and 7,113 events, the 739
interruption orders, display, stock and HSL digests are unchanged.

At `49b8bdf` the [space study](code_space/README.md#reproduction)
still pinned the earlier integration report. To reproduce its original
native comparison use the source tree at `9196738` with the same
read-only inputs. [Round fourteen](#round-fourteen-digest-changes)
updates the pin and makes a stale pin fail the input-free test.

A separate differential run at `49b8bdf` changed the model
digest from `5abe3fb823f5` to `1c093f026aa8`. Both compact variants
matched it over 30,928 events each, including 4,913 distinct native
inputs. Reproduce this comparison from the repository root at
`49b8bdf` without changing the historical study or its pinned inputs.

```sh
cd research/penf_snap_integration/code_space
python3 -B -S - <<'PY'
import json
import probe
from evidence import verify_engine
verify_engine()
raw = probe.checked(probe.verify.BASELINE, "27db176929b8127df32634db4ce3c0299e80c7774ba8222936097ca78a2822d9")
measurements = probe.measurements()
historical = json.loads((probe.HERE / "evidence.json").read_bytes())
probe.verify.compare(measurements, historical["controller"], "controller sizes and hashes")
print(probe.differential(json.loads(raw)["offline"], measurements))
PY
```

## Round twelve digest changes

Baseline `9d516e8f10d95f44da2f3a605536a2066846eadf`, PEN-F E122 3.1 build 3101.
The [integration report](integration-evidence.json) changed from SHA-256
`8aef75402630951297ce9ee6e5c03e76e5d3c92db6af7c76d376e7269d59a93d`
to `f9520245709fb344ce55717a6c8104a854816e1f98a8c1197f9140f194285d7e`.
The table gives SHA-256 prefixes. Both routing sections include the same
new group.

| Source or result | Previous → current | Reason |
| --- | --- | --- |
| `snap_focus_locks.py` | `aa969e9eb98f` → `c93ce03adab9` | Record unordered stock presses, withhold uncertain toggle calls and use the original assignment for a missing release lookup. |
| `snap_focus_session.py` | `795ba14932dc` → `7d62a30e71e7` | Distinguish Fn ownership from pass-through and share the lock lookup with the raw adapter. |
| `body.py` | `93fde64ee2b0` → `f2b1f9b5ffca` | Route movie, arrow and custom key edges through the same ownership checks without assigning synthetic time to stock keys. |
| `lock_checks.py` | `236b9e6333a6` → `8ccfabf8acf5` | Track stock hold calls, release ownership and attempted restart while AFL is held. |
| `routing.py` | `ed6a22b53e52` → `3910a707f6a3` | Include initially inactive lock cases in both controller runs. |
| `inactive_locks` | new → `68f0ccfec052` | Check two services on the up arrow, Fn1 and movie shortcut with missing, zero, late, tied and fresh press IDs. |

With Snap off, an unsequenced Fn1 assigned to action 9 previously allowed
START to enter Focusing. The model now records AFL1 and refuses START,
including an attempted reconciliation during the hold. A movie shortcut
press at 5 with action 7 and MF profile 0 followed by release 6 without
an assignment now passes both edges to stock and reports AEL1 then AEL0.
After an unordered stock toggle, the adapters keep the AEL level unknown
until sleep or a supplied observation. See the [release and recovery rules](CONTROLLER.md#mf-lock-inputs-and-reconciliation).

Run `python3 -B tools/ci_offline.py lock_sequences` from the repository root.
The [Python test](test_lock_sequences.py) explores up to six inputs from
Off, Focusing and Ready on one up-arrow key. Each press can select a
hold, toggle, focus, split hold, split toggle, mixed action or no binding.
Each release supplies or omits the assignment. Both edges can have a fresh
ID, an old ID of 1, no ID or zero. The other inputs are Fn1, successful
completion, reconciliation with a fresh MF check and sleep with remount.

Breadth-first search checks 40 transitions from each of 370 states
(14,800 comparisons). Equivalent prefixes share their shortest history.
Only the presence of an ordered press or release matters for comparisons
with ID 1. All fresh IDs exceed the input clock and no deadline expires.
The state also retains selection status, pending focus, conflict, ownership,
cleanup and the reference lock levels. A separate case delivers a release
after its press but behind the input clock. The reference assumes successful
setters and sleep delivery. The earlier assignment matrix still checks
service failures and explicit profile changes.

Repeat the [native comparison](#reproduce-the-current-report) and
[supplementary checks](../penf_snap_focus/OFFLINE-PLAN.md#reproduce-from-the-repository-root).
Only the isolated controller executes on GNU in the new routing group.
Its 1,918 bytes, ABI, 535 scenarios and 7,113 events are unchanged.
All earlier routing, stock, HSL and display digests match. Physical
delivery, lock state and focus through exposure remain unverified.

## Round eleven digest changes

Baseline `00672c6436673a674c39620ac9cbc0f00f9ccc4e`, PEN-F E122 3.1 build 3101.
The [integration report](integration-evidence.json) changed from SHA-256
`017ae23c0e9512bcdb23f19b5336987a8f642af98a34b91605bef3deabc2d188`
to `8aef75402630951297ce9ee6e5c03e76e5d3c92db6af7c76d376e7269d59a93d`.
The table gives SHA-256 prefixes. Both routing sections record the same
24 new histories.

| Source or result | Previous → current | Reason |
| --- | --- | --- |
| `snap_focus_locks.py` | `1244fdeef481` → `aa969e9eb98f` | Track ordered releases by key. Drain or replace a rejected press without releasing a genuine stock hold. |
| `snap_focus_session.py` | `37c3f1ad5cc0` → `795ba14932dc` | Order releases that arrive before assignment lookup and keep the input clock monotonic. |
| `body.py` | `cbcf47047913` → `93fde64ee2b0` | Preserve missing lock sequences, record unbound releases and route the movie shortcut release. |
| `controls.py` | `9ac70d370049` → `3055e111e2a2` | Name the movie release separately from ordinary mode indications. |
| `lock_checks.py` | `d363e60338af` → `236b9e6333a6` | Compare ownership, calls, clocks, conflicts, display and focus reconciliation through both adapters. |
| `routing.py` | `5cd1dce2237c` → `ed6a22b53e52` | Run the new comparisons with the reference and the isolated GNU controller. |
| `routed_locks` | new → `e731798f88bd` | Six edge sequences on the up arrow and movie key from Focusing and Ready. |

The [regression tests](test_lock_routing.py) reproduced a stuck key
`0x94` after release 6 arrived before press 5. Other failures included
an invented sequence authorizing AEL and a missing movie unlock. The
[adapter rules](CONTROLLER.md#mf-lock-inputs-and-reconciliation) preserve
withdrawal until independent reconciliation. A fresh press after a lost
release can request AEL once. The matched release closes only that hold.

The [bounded stock translation](CONTROLLER.md#remount-and-mode-indications)
maps `0x0201120a` to `0x51` with input SHA-256
`1971edd8b6ed3353f4817a0366fcbc6476a4747a66565640a206df09d05af118`.
The host supplies the shortcut context and models the service calls.
The isolated controller receives the existing withdrawal and reconciliation
events. Its 1,918 bytes, ABI, 535 scenarios and 7,113 events are unchanged.
All previous routing, display, stock and HSL digests match. Physical button
delivery, assignment and exposure retention remain open.

Run `python3 -B -m unittest discover -s research/penf_snap_integration -p 'test_lock_routing.py'`
from the repository root, then the [native report comparison](#reproduce-the-current-report)
and [supplementary checks](../penf_snap_focus/OFFLINE-PLAN.md#reproduce-from-the-repository-root).

## Round ten digest changes

Baseline `063034b0a1e5c18f838fc9e5809f44a8bcf3649f`, PEN-F E122 3.1 build 3101.
The [integration report](integration-evidence.json) changed from SHA-256
`7c48ab9a884e7344243d1b1d87d606a813e74fe4ce8aecd839d2d82cfec926ed`
to `017ae23c0e9512bcdb23f19b5336987a8f642af98a34b91605bef3deabc2d188`.
The table gives SHA-256 prefixes. Both routing sections include the same
new group. The sleep probe has its own report.

| Source or result | Previous → current | Reason |
| --- | --- | --- |
| `snap_focus_locks.py` | `ee291160f7f9` → `1244fdeef481` | Keep ownership of rejected presses through release. Clear the virtual AEL latch on sleep. |
| `lock_checks.py` | `14940de1626b` → `d363e60338af` | Check paired edges, blocked reconciliation and the first two toggles after wake in both adapters. |
| `routing.py` | `a70e5ad0815c` → `5cd1dce2237c` | Run the additional histories against the Python oracle and isolated GNU controller. |
| `lock_recovery` | new → `020d95a83634` | Eight rejected AEL holds and two sleep histories start from Focusing or Ready. |
| [`sleep.json`](afl_assignments/sleep.json) | new → `905b849a2670` | Compare the stock getter and sleep branch under four flag values with modeled queue delivery. |

The [lock adapter](CONTROLLER.md#mf-lock-inputs-and-reconciliation) owns
the keys. The controller still sees withdrawal and sleep through the
existing events. Its 1,918 bytes, ABI, 535 scenarios and 7,113 events
are unchanged. All prior routing, display, stock and HSL digests match.
The [sleep result](afl_assignments/README.md#sleep-and-the-ael-toggle)
leaves physical wake and failed message delivery open.

Run the [full native comparison](#reproduce-the-current-report) and
the [supplementary comparisons](../penf_snap_focus/OFFLINE-PLAN.md#reproduce-from-the-repository-root).
`python3 -B tools/ci_offline.py` also runs the new `physical` and
`calibration_loading` steps. The coverage test checks every tracked
`research/**/test_*.py` against the discovery roots and named steps.

## Closing digest changes

Baseline `6dd7072a3c37c0e6fb909c40ea8727b8e2702e66`, PEN-F E122 3.1 build 3101.
The [integration report](integration-evidence.json) changed from SHA-256
`ee7718bf4c4281a7aaeda2f5f812eb8e58d1db020f95efe395c7620a6f96c32c`
to `7c48ab9a884e7344243d1b1d87d606a813e74fe4ce8aecd839d2d82cfec926ed`.
Only the seven source fingerprints below changed. Direct invocation
now exits with a usage message and nonzero status before importing any
probe dependencies. The [tooling tests](../../tests/test_ci_offline.py)
check each message. The table uses SHA-256 prefixes.

| Source | Previous → current | Reason |
| --- | --- | --- |
| `native.sources` · `check_focus_a3.py` | `304b32db4d1e` → `629c5ebd53d2` | Direct A3 and retry checks to the focus runner with `--compare`. |
| `native.sources` · `check_focus_callbacks.py` | `78b49071bd1e` → `5bbf3cd1f4ce` | Direct callback and ring checks to the same comparison. |
| `native.sources` · `check_focus_display.py` | `4d510ea21d61` → `faeac5b7de9f` | Direct key and Live View checks to the same comparison. |
| `native.sources` · `check_focus_signals.py` | `9853dac671a2` → `db01b6cd9f83` | Direct switch and queue checks to the same comparison. |
| `native.sources` · `check_focus_status.py` | `b6dbd6b2e554` → `4bacccb52617` | Direct status and stop checks to the same comparison. |
| `native.sources` · `check_focus_transport.py` | `6a4c54c31914` → `da0b8494bb40` | Direct transport checks to the same comparison. |
| `offline.integration_sources` · `interruption_order.py` | `684da6fe84ce` → `8ba89156f746` | Point direct callers to `python3 -B tools/ci_offline.py interruption_order` for all 739 cases. |

The [dial test](coexistence_stock/README.md#shutter-ownership-and-the-mode-dial)
previously expected Ready after an unqualified shutter press. The
[stock observations](coexistence_stock/README.md#messages-and-shutter-precedence)
cannot exclude AF or a takeover through exposure. Under the
[lock contract](afl_assignments/SPEC.md#withdrawal-and-recovery) and
[user guide](USER-GUIDE.md#when-ready-disappears), stock receives either
shutter stage and Snap withdraws Ready unless focus continuity is known.
The corrected test supplies that evidence only to isolate the dial.
A separate test starts each unqualified press from Ready and requires
Unavailable through release and a late callback.

No controller, adapter, replay or reference behaviour changed. The
controller and routing results, including the ordering and lock groups,
display, HSL, stock and supplementary evidence remain unchanged. The
[checks below](#round-nine-digest-changes) include the seven saved evidence
suites via CI. Use the [native report comparison](#reproduce-the-current-report)
to verify every field and the [variant checks](variants/README.md#reproduction)
for the separate static audit and model replay.

## Round nine digest changes

Baseline `2167ceb37a21810ec7debdb7125cd06db605160c`, PEN-F E122 3.1 build 3101.
The [MF lock contract](CONTROLLER.md#mf-lock-inputs-and-reconciliation)
covers the virtual assignments, independent withdrawal and recovery.
The [guide](USER-GUIDE.md) and [notice](afl_assignments/NOTICE.md) describe
the desktop preview. The [stock study](afl_assignments/README.md#reproduction)
pins the image, resource and engine inputs. Its report remains
`088bb47afc30343aaa9e70914644a71f949b313eb3adbbcfdf11b2149b60c070`.
All camera behaviour, physical display delivery and translations outside
English remain open.

Round nine added lock routing and the notice preview.
There are 274 focus tests, 136 integration tests and 535 controller
scenarios with 7,113 events. The 1,612 lock matrix cases and 12 synthetic
button histories are separate from the controller counts. The desktop
checks cover 246 LCD/EVF views at each of 320, 420 and 820 pixels.

The [integration report](integration-evidence.json) changed from
`55718ed7f548c086508abded91ade7b1c46f584416241a086580f8675a43ff55`
to `ee7718bf4c4281a7aaeda2f5f812eb8e58d1db020f95efe395c7620a6f96c32c`.
The table lists every changed or new digest by its
first 12 hexadecimal digits. Matching changes in the Python, isolated GNU
and stock-assisted sections share a row. The original controller and
routing groups, console, 24 HSL sources, pinned HTML input, stock reports,
focus preimages and all supplementary probe reports are unchanged.

| Result or file | Previous → current | Reason |
| --- | --- | --- |
| Isolated controller | `1e39de254bfb` → `83d5777eb72a` | Check unconditional withdrawal and ordered stock reconciliation. Code grows from 1,819 to 1,918 bytes, state from 88 to 92. The 72-byte event and all prior offsets are unchanged. |
| `afl_checks` | new → `454130ac530c` | 58 histories and 886 events cover all gaps around retry through callback and tick, missing or late warnings, stale identities and independent recovery. |
| `lock_matrix` | new → `9902a879d06a` | Check the 403 observed ordinary, changed and alternate cases in four states. Include calls, consumption and status on each edge. |
| `synthetic_locks` | new → `3493c072ec61` | Twelve additional histories cover separate and inseparable components, uncertain inputs, unrelated actions and escaped requests. |
| Display scenarios | `07208a271735` → `1610d245351c` | Add eight frames for exposure, suppression, icon fallback, expiry and withdrawal. Totals are 12 scenarios, 123 frames and 246 LCD/EVF views. |
| Python HTML | `f76ae4c09eda` → `10c9143177a0` | Embed the new frames, controls, 34-language catalogue, pictograms and transient label in memory. |
| GNU HTML | `bb1098e26a26` → `813ac07c2d60` | Same replay and sandbox with the GNU mode label. Both native runs produce identical pages. |
| `strict_memory` | `b1b83d622f0f` → `8daab12385e5` | The additional branch moves the denied write to state +4 from PC `0x190000f2` to `0x190000fd`. |
| `guarded_preferences` | `e02e452004cb` → `16d066fca70d` | Each state hash now covers the extra focus block word. |
| `body.py` | `9dcfb0bfe87b` → `cbcf47047913` | Resolve lock edges and setup conflicts, enforce shutter and display continuity, and coordinate notices with the controller. |
| `browser.js` | `3971e28d25b7` → `fc8509dbca9d` | Check notice bounds, both shapes, the slash and the output switch in Chromium. |
| `dom_test.js` | `d60b1665fe16` → `20da2207b50e` | Verify notices, manual controls, stale timers and expiry on a deterministic UI clock. |
| `lock_checks.py` | new → `14940de1626b` | Derive the assignment oracle from the pinned observations and independent synthetic expectations. |
| `native_controller.py` | `7b8783b6bb91` → `d0cbcb083cae` | Give AFL precedence over callback order and retain the focus block across disable and remount. |
| `notice.js` | new → `89152f5ea64a` | Expire the label without input and keep remaining time across LCD and EVF. |
| `preview.py` | `fcff3a6916fb` → `79a2842ed60c` | Add the lock replay and catalogue controls to the pinned page without touching its source. |
| `protocol.py` | `994cadcf65a3` → `4a256fe903d4` | Add virtual operations 24 and 25, allow unordered withdrawal and append `focus_pending` at offset 88. |
| `reference.py` | `c0293ce0ba2d` → `85c277c39c30` | Predict the focus block, clock, query termination and enqueue state from delivered events. |
| `routing.py` | `cecc2a552b80` → `a70e5ad0815c` | Include both lock groups and make focus-neutral shutter evidence explicit. |
| `traces.py` | `60666b77b974` → `422d42cf4993` | Exercise takeover at each acquisition step and compare every state word. |
| `verify.py` | `65dcb7493394` → `e3058a503bfe` | Pin the lock and timed replay sources alongside the controller. |
| `workflow.py` | `200d5b69fa01` → `c55f4ccea604` | Produce the lock scenario using virtual button actions and a separate display clock. |
| `focus_replay.py` | new → `8226312dbe7d` | Track stock reconciliation and reject a shot tied with AFL. |
| `focus_trace.py` | new → `c7966be16ec1` | Accept the two timing witnesses and apply the cutoff to snapshots and attempt summaries. |
| `snap_focus_controller.py` | `9fd2e9895c36` → `a905c68ccc12` | Retire requests, prevent retries and require fresh clearance after stock cleanup. |
| `snap_focus_locks.py` | new → `ee291160f7f9` | Own each logical press, distinguish stock components and maintain the transient notice and language table. |
| `snap_focus_model.py` | `d7fb91df9e8c` → `1c2292fcea87` | Require live selection evidence before evaluating retained feedback. |
| `snap_focus_session.py` | `88f079e893ea` → `37c3f1ad5cc0` | Synchronize logical assignments, shutter, display and focus ownership with the independent session. |
| `snap_focus_ui.py` | `397a3b2c3b09` → `067e9ab6b1ef` | Add an optional message to the shared presentation with priority for errors. |

The 55 guarded state hashes reproduce the previous summary when only
the original 88-byte prefix is hashed. Each new trailing word is zero in
that workflow. The five strict memory faults reproduce the previous
summary with only the denied state write PC changed back. All addresses
in this comparison are synthetic. No firmware address was allocated.

To reproduce the new comparisons from the repository root, use the
[report commands](#reproduce-the-current-report) below after these checks.
The native focus comparison includes deferred switches and Fn releases.

```sh
sh research/penf_snap_focus/run_focus_checks.sh --offline
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B research/penf_snap_integration/verify.py
python3 -B research/penf_snap_integration/verify.py --native
python3 -B tools/run_checks.py --native
python3 -B tools/ci_offline.py interruption_order
python3 -B research/penf_snap_focus/storage/probe.py --compare
python3 -B research/penf_snap_focus/clutch_source/probe.py --compare
python3 -B research/penf_snap_integration/coexistence_stock/probe.py --compare
python3 -B research/penf_snap_integration/afl_assignments/probe.py --compare
python3 -B research/penf_snap_focus/check_focus_rendering.py --compare
python3 -B tools/ci_offline.py
```

### Suggested index entries

The closing update incorporated these entries into the shared indexes.
Each example uses paths relative to its destination.

`ROADMAP.md`

```md
- [ ] Check both [lock notices](research/penf_snap_integration/afl_assignments/NOTICE.md) in English, Spanish and Japanese and verify English fallback on both displays.
- [ ] Check the dedicated SNAP label on the physical LCD and EVF across panel changes, MF assist, INFO layouts and idle expiry.
- [ ] Verify physical button assignments, hold and toggle behaviour, profile changes during a press and exposure retention on PEN-F 3101.
```

`research/penf_snap_focus/SNAP-FOCUS-STATUS.md`

```md
| SF-017 | [MF lock handling](../penf_snap_integration/CONTROLLER.md#mf-lock-inputs-and-reconciliation) passed 1,612 assignment cases and 12 synthetic histories offline. Physical tests remain open. |
```

`research/penf_snap_focus/OFFLINE-PLAN.md`

```md
- Reproduce [round nine lock and notice checks](../penf_snap_integration/PLAN.md#round-nine-digest-changes) with Python and isolated GNU MN10300.
```

`research/penf_snap_focus/README.md`

```md
- [Snap controls and blocked-button notices](../penf_snap_integration/USER-GUIDE.md)
```

`research/penf_snap_integration/README.md`

```md
- [Guide to MF locks](USER-GUIDE.md) and [LCD/EVF preview](afl_assignments/NOTICE.md#try-the-virtual-label)
```

`RESEARCH.md`

```md
- [PEN-F 3101 virtual MF lock handling and recovery](research/penf_snap_integration/CONTROLLER.md#mf-lock-inputs-and-reconciliation)
```

## Round eight digest changes

Baseline `9d15b24a613ffa26a5b31e9b90dd3f304a3ecc94`, PEN-F E122 3101.
The [controller contract](CONTROLLER.md#remount-and-mode-indications)
distinguishes a simulated interruption from the stock evidence that
motivated it. These tests use Python and isolated GNU MN10300 execution.
No physical tests or firmware changes were made.

### MF source report

[clutch_source/evidence.json](../penf_snap_focus/clutch_source/evidence.json)
changed from `f081692320e458184fd09a2e73594ad866d0d9f40ff747f53dd9894d2941fef2`
to `d9a44b9f8e993ade8ebd3d2be7df2ad41df3e50f7c2f6adcc25dec0f8fa0bb1d`.
The input-free test pins the new file. The old comparison already failed
on the baseline. In round seven, [d1_handoff](../penf_snap_focus/check_focus_callbacks.py)
began precharging the AF halfword at `0xa1c3fe00` with
`1 - (reply[3] & 1)` to witness a write even when the result is zero.
All four affected D1 replies have bit zero clear, so the seed changes
from zero to one. The other four D1 replies retain a zero seed.
Only `updates[i].inputs` changes. Channel 0, identity 1, observed state
`0x180`, MF level zero, publication and all other outcomes are unchanged.

| Index | Offered flags, copied bytes, previous MF | Previous SHA-256 | Current SHA-256 |
| --- | --- | --- | --- |
| 8 | `0x80`, 4, 0 | `31de9624cb822ad994c17316d6dc654cd692760a29e59ba38534956eb3b36bfd` | `51a2bd345260ded8d414de790a1929ed23b9597c4a748631ebc01194313f7a02` |
| 9 | `0x80`, 4, 1 | `f95a455325e00d5743767fc640d809a1aad8a0284eee37759fa89c15778f008e` | `77e5e608b2ffff65f28a3c8a6e1241b02c1893a2db5f12eb32b02b3dbe626bef` |
| 14 | `0x81`, 0 (inhibited), 0 | `53a1e59fc6006da4a57d119b87f829df8d82c2eaa64eb0c3f8aaf881272162eb` | `909ef4994095a5c6e6895bb92c686541cd7cfb439a9ccc183ab22fb6dbf23afb` |
| 15 | `0x81`, 0 (inhibited), 1 | `eea223bff6c586aa570c421a454521162c1ff84c85703d3ca2ae224f90b0c709` | `2b1f5d6515d990de3ea4732cbd7edc37b634d356a1f2d593ffd07455e82d6e9e` |

With copying inhibited the parser receives the retained `0x80` flags.
Restoring only the zero seed reproduces all eight old D1 rows. Run this
control in a fresh process from the repository root.

```sh
(
cd research/penf_snap_focus/clutch_source
python3 -B - <<'PY'
import functools, json, subprocess
import probe
probe.verify_stock()
path = "research/penf_snap_focus/clutch_source/evidence.json"
old = json.loads(subprocess.check_output(["git", "show", "9d15b24:" + path]))
probe.d1_handoff = functools.partial(probe.d1_handoff, initial_af=0)
for row in old["updates"]:
    if row["source"] == "d1":
        assert row == probe.update("d1", row["offered"], 0, 1, row["previous"],
                                   inhibit=row["inhibited"])
PY
)
```

### Integration report

The [integration report](integration-evidence.json) changed from
`46391ad8d29277c52cbf506c03553b2f1da6e66e728f512c519b873e7d319b65`
to `55718ed7f548c086508abded91ade7b1c46f584416241a086580f8675a43ff55`.
It covers 477 controller scenarios and 6,227 events. The tables below
use 12 hexadecimal digits of SHA-256 and list identical replacements
across sections once.

| Record | Previous → current | Reason |
| --- | --- | --- |
| Isolated controller | `51bfbd8d3a87` → `1e39de254bfb` | Guard late and unordered attachment, withdraw on mode notices and wait for settled photo mode. Code grows from 1,659 to 1,819 bytes. State grows from 84 to 88 bytes. Events remain 72 bytes. |
| Boundary checks | `e2b307d1be4a` → `7b2dac58bf91` | ATTACH 7 delivered after confirmation 9 ends mount 1. Its status changes from Ready to Unavailable. |
| Remount checks | new → `c56c4d15de70` | Six histories, 137 events. Exercise loss, replacement, late, tied and unsequenced notices, reject prior evidence and reacquire. |
| Mode checks | new → `5de5f41ec019` | 36 histories, 834 events. Cross six indications with pending and confirmed requests and three delivery orders. |
| Early indications | new → `bcd9d2967cb5` | Six adapter comparisons check immediate withdrawal, stock ownership and fresh selection after MF publication. |
| Focus modes | `e030ed385113` → `c5170dd01c44` | The 20 bank changes now publish PHOTO in place of DISABLE. The five explicit toggles are unchanged. |
| Preference lifecycle | `235df270f4be` → `4ad42e8bf334` | Bank publication uses PHOTO and restart uses SLEEP followed by PHOTO for all seven presets. The stored records are unchanged. |
| Demo events | `00daa7c710dc` → `3c2053389d73` | The final bank and restart operations become PHOTO, SLEEP and PHOTO at 43–45. All 26 demo frames match. |
| Strict memory | `f7943a093244` → `b1b83d622f0f` | The denied write at synthetic `0x20000004` moves from PC `0x190000a9` to `0x190000f2`. Substituting only the previous PC reproduces the old digest. |
| Guarded preferences | `660a9385142d` → `e02e452004cb` | All 55 state hashes include the new word. The last three calls publish the bank, enter sleep and return to photo mode. The read-only bank snapshot stays identical throughout. |

| Source | Previous → current | Reason |
| --- | --- | --- |
| `snap_focus_controller.py` | `37f450e2cfe5` → `9fd2e9895c36` | Require current-session clearance after an interruption and block selection during mode changes. |
| `snap_focus_session.py` | `23b84837a868` → `88f079e893ea` | Handle logical warnings, same-ID remount and return to photo mode. Preserve the latest input boundary. |
| `body.py` | `d793931fbad4` → `9dcfb0bfe87b` | Withdraw before input filtering, discard drafts and prevent early reactivation. |
| `controls.py` | `2ebc1b12000a` → `9ac70d370049` | Identify ambiguous lens notifications, movie and play presses and the application sleep request. |
| `native_controller.py` | `235d059b978b` → `7b8783b6bb91` | Implement the additional dispatch and selection guards in the isolated function. |
| `protocol.py` | `c84025243beb` → `994cadcf65a3` | Add six interruption operations, PHOTO and the pending word. Reserve zero for withdrawals on malformed source sequences. |
| `reference.py` | `bc40f697003f` → `c0293ce0ba2d` | Handle delayed attachment, body-wide indications, sleep and settled photo mode in the oracle. |
| `routing.py` | `f0d8de89f778` → `cecc2a552b80` | Compare the six indications across both adapters and test reactivation. |
| `traces.py` | `efe40b05fbaf` → `60666b77b974` | Compare pending state, guard generated sequence exhaustion and exercise remount and mode transitions. |

The 739 interruption orderings (9,590 raw events), all 115 frames and
230 views, SF-013 stock evidence, HSL sources and the 1,105-case focus
report retain their previous hashes. The stock coexistence, storage,
Fn release, deferred switch and rendering reports also reproduce byte for
byte. Run from the repository root with the pinned inputs and GNU engine.

```sh
sh research/penf_snap_focus/run_focus_checks.sh --offline
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B research/penf_snap_integration/verify.py
python3 -B research/penf_snap_integration/verify.py --native
python3 -B tools/run_checks.py --native
python3 -B -S research/penf_snap_integration/coexistence_stock/test_evidence.py
python3 -B -S research/penf_snap_integration/coexistence_stock/probe.py --compare
python3 -B -S research/penf_snap_focus/clutch_source/test_evidence.py
python3 -B -S research/penf_snap_focus/clutch_source/probe.py --compare
python3 -B -S research/penf_snap_focus/storage/probe.py --compare
python3 -B research/penf_snap_focus/check_focus_rendering.py --compare
```

For the independent 739-case comparison and the 24 raw loss and setup
cases, run the following from the integration directory. The latter
crosses two notices, four input sequences and three initial states.

```sh
python3 -B - <<'PY'
from evidence import verify_engine
from interruption_order import interruption_order
from test_body import LensSafety
verify_engine()
rows = interruption_order(True)
assert rows == interruption_order() and len(rows) == 739
assert sum(row[-1]["events"] for row in rows) == 9590
LensSafety().test_ambiguous_raw_lens_notices_require_reidentification(native=True)
PY
```

## Round seven evidence

The [audit notes](../penf_snap_focus/ROUND-7.md) compare PEN-F E122 3101
with `a73dfc5966af823eb6aa8be45f38ceab51afef44`. All results are offline.
The two saved files changed for different reasons.

| Report | Previous SHA-256 | Current SHA-256 | Reason |
| --- | --- | --- | --- |
| [Integration](integration-evidence.json) | `63240cbf9d019c40dc313f486a853a2d59f136e8cf78bc391a3dbea878605584` | `46391ad8d29277c52cbf506c03553b2f1da6e66e728f512c519b873e7d319b65` | Reserve zero for a switch withdrawal, exercise 13 new orderings and pin the changed sources. |
| [Focus](../penf_snap_focus/focus-native-results.json) | `48fc5b511a87ae5f58ea8653120c9bd3f943b937a87b246bd019f001e6a17dd9` | `b68c78cf4021825215ef47a157290c65c8de58a44da69e02abc47f480b04c5ed` | Add 127 cases and distinguish observed writes, inputs, omitted services and branch destinations. Update both report checks in `test_focus_landmarks.py` and `test_records.py`. |

### Integration digest changes

The following tables use 12 hexadecimal digits of SHA-256. Identical
changes in the offline, isolated controller and stock sections appear once.
Replaying the old numbering for the hint alone reproduces the previous
demo, frame and page digests. Only the history labels change in four of
115 scenario frames and four of 26 demo frames. All 435 controller scenarios,
the SF-013 stock report, the HSL inputs and the UI source match the baseline.

| Record or source | Previous → current | Reason |
| --- | --- | --- |
| Display scenarios in all three modes | `83540816ba0d` → `07208a271735` | Four history fields in the remount scenario show session 11 instead of 12. One of them shows attempt 15 instead of 16. |
| GNU and stock LCD/EVF pages | `053763c3deaa` → `bb1098e26a26` | Render those updated history IDs in both views. The UI source and 230-view count are unchanged. |
| Python and GNU interruption order | `43335707d137` → `30f5dfdc8f0c` | Extend 726 cases to 739 with eleven unsequenced notices and the next press or clear. The original slice still hashes to `43335707d137`. |
| Python and native demo events | `045ae8e06d1e` → `00daa7c710dc` | Use the unsequenced withdrawal for the manual hint and keep the next real sequence free. |
| Python and native demo frames | `0bb0ddea0778` → `60b90471b953` | Four history labels now show attempt 38 or 41 in place of 39 or 42. |
| Strict memory faults | `658e805fa253` → `f7943a093244` | The denied state write at `0x20000004` moves from synthetic PC `0x1900009e` to `0x190000a9`. Restoring just this PC reproduces the old digest. |
| `check_focus_a3.py` | `25edbffe97f7` → `304b32db4d1e` | Check initialization, captured callback status and the number of attempted errors. |
| `check_focus_callbacks.py` | `ba1ff94552f4` → `78b49071bd1e` | Compare signed pulses, observe gate arguments, carry the selection and precharge AF. |
| `check_focus_display.py` | `37965ea457bf` → `4d510ea21d61` | Require the corresponding display stop and pin the ordered 24 diagnostics. |
| `check_focus_native.py` | `73046ca60b13` → `4eb38de169a8` | Add signed, diagnostic, selector and error controls with seeded fields and exact hardware stops. |
| `check_focus_signals.py` | `b4ebfbd0e10d` → `9853dac671a2` | Carry the AF capture into dispatch and vary delivery level independently of index. |
| `check_focus_status.py` | `ef797a0a67b8` → `b6dbd6b2e554` | Check masked codes, retained and forced slots, diagnostic fields, stop reason and engine identity. |
| `check_focus_transport.py` | `ad042e61218c` → `6a4c54c31914` | Check actual copy length independently of pulse value and carry distance through the signed ring histories. |
| Isolated MN10300 controller | `0e8748f89bbe` → `51bfbd8d3a87` | The withdrawal branch adds 11 bytes, from 1,648 to 1,659. State stays at 84 bytes and events at 72. |
| Python LCD/EVF page | `7733a54984ce` → `f76ae4c09eda` | Render the same four changed history records with the model header. |
| `body.py` | `9c46b1f30bce` → `d793931fbad4` | Preserve both counters, withdraw clearance and cancel any draft on an unordered hint. |
| `interruption_order.py` | `f9e03fa1619d` → `684da6fe84ce` | Verify the clocks, clearance, next two inputs and previous ordering paths across adapters. |
| `isolation.py` | `5dde27407e53` → `601e60c3e4e3` | Supply a real fixture clearance sequence for guarded preference checks. |
| `lab.py` | `35ebad06be11` → `10dbf950e785` | Order explicit synthetic switch commands while keeping hints unsequenced. |
| `native_controller.py` | `62989af87f40` → `235d059b978b` | Dispatch an unknown zero-sequence level only for the current mount. |
| `protocol.py` | `74f436bdf28d` → `c84025243beb` | Normalize invalid source IDs to the dedicated SWITCH withdrawal encoding. |
| `reference.py` | `4bfa24d9883f` → `bc40f697003f` | Apply normalized withdrawal independently of the ordering watermark. |
| `routing.py` | `ebdecc746398` → `f0d8de89f778` | Supply an ordered initial clearance for the virtual body. |
| `stock_inputs.py` | `b2cfd1a8febd` → `f7c358325eb1` | Select the original two slot fixtures explicitly while the probe exercises the full cross product. |
| `stock_lens.py` | `f5a75708ff84` → `380b836ac55a` | Use signed ring comparisons and verify AF precharge separately from the original SF-013 transfer. |
| `traces.py` | `a2fa454a4c83` → `efe40b05fbaf` | Distinguish generated fixture order from an explicit missing sequence. |
| `workflow.py` | `8efe1fe3adde` → `200d5b69fa01` | Supply ordered clearances on attachment and recovery. |
| `snap_focus_controller.py` | `2890549a30e1` → `37f450e2cfe5` | Share the nonzero unsigned word predicate for incoming switch sequences. |
| `snap_focus_session.py` | `94b86407dee6` → `23b84837a868` | Revoke uncertain clearance while preserving both input clocks. |

### Focus digest changes

The [group index](../penf_snap_focus/SF-010.md#saved-result-index) covers
all 1,105 records. Seven groups are new, 48 existing groups change
and the rest match the original JSON arrays. The group digest covers all
fields, including new records, added hashes and nested input manifests.
For each array `rows`, hash the UTF-8 bytes of
`json.dumps(rows, sort_keys=True, separators=(",", ":"), allow_nan=False)`.
These group digests describe the comparison and do not replace the input
hashes in the report.

| Group | Cases | Previous → current | Reason for the group and its nested changes |
| --- | ---: | --- | --- |
| `decoding` | 5 | `170ab32cac9f` → `32ea2dbc415a` | Seed the distance field before decoding zero and the four other values. |
| `ad_replies` | 4 | `6fbf2d03400d` → `d83308fe4e09` | Set selector `0x1002`, capture the setter and verify the opposite AF halfword changes. The single raw manifest becomes a two-stage digest. |
| `gates` | 5 → 10 | `e52b22dadf15` → `a625d89a4133` | Repeat every short gate with `d2` precharged to `0xa55a`. |
| `lens_status` | 6 | `2e3a6afafb52` → `7f428d17f07e` | Seed both status fields to distinguish the selected channel from the untouched one. |
| `feedback_dispatch` | 4 | `a15fd371b7ee` → `4e51beb2f908` | Seed the two result bytes and record the selected write or retained marker. |
| `d1_receive_copy` | 2 | `5a7bafafae81` → `55f6bf36d6bb` | Seed `a3` before measuring actual byte copies, including zero. |
| `d1_receive_gate` | 6 | `a9c7a2b0c2a9` → `6def1dc6432c` | Record the exact permitted exit for each status and register combination. |
| `irq_error_conversion` | 0 → 32 | new → `4e73b73506ba` | Separate setup from the converter across an omitted service and test all 16 bit patterns with and without unrelated bits. |
| `d1_completion_dispatch` | 5 → 7 | `e2624e9cf26f` → `a342b23b4d3c` | Record the supplied `d2` and add a counterexample for each of two status and register pairs. |
| `d1_reply_pointer_binding` | 3 | `7dab7aeed6bb` → `7f99fb0b5687` | Precharge all three active pointers before binding, including the null case. |
| `d1_reused_reply` | 3 | `891e47a83597` → `c343cd9b003a` | Carry the new `a3` seed in the nested extractor manifest. |
| `d1_reply_after_completion` | 2 | `613a10ab2bf0` → `618c64a62518` | Record the extractor seed, completion input and receive-gate PC. |
| `unmodeled_mmio` | 2 | `8125531ce414` → `1292aea5b79a` | Check both fault PCs and access widths. The read manifest includes the extractor seed. |
| `ring_delta` | 5 → 11 | `72eb2e2cda6f` → `7ba3f7aa84cd` | Add six signed boundary orders and check the exact destination. |
| `lens_focus_arguments` | 5 → 9 | `3d4972435b53` → `ae7baa35c778` | Exercise eight-digit truncation, non-hex termination, mixed case and a negative conversion. |
| `af_switch_updates` | 20 | `b8035506e277` → `cdfa83f2a94f` | Include the opposite AF precharge and captured halfword on D1 sources. |
| `mf_switch_updates` | 16 | `4d65f7f6e8fa` → `4836cd23dd05` | Carry the same D1 source evidence into the MF comparison. |
| `switch_deliveries` | 12 → 20 | `22161056e58e` → `81a6c1f23ffa` | Cross level changes with both indices independently and record paired producer and worker inputs. |
| `stop_callers` | 0 → 2 | new → `093664c36a0a` | Isolate each context source at the service boundary. |
| `stop_saved_marker` | 0 → 2 | new → `8727d6aec9b7` | Change only the saved stack byte during the eleventh wait. |
| `stop_updates` | 16 | `b5223caaa038` → `e3260bc3e4c8` | Refresh nested extractor and D1 callback inputs for `a3` and the opposite AF seed. |
| `stop_state_clear` | 4 | `625ec9f9ad69` → `6b04e1173981` | Use the same extractor and AF controls before each loop resumes. |
| `wait_notifications` | 24 → 48 | `4e7d5f703d74` → `751ef91ad1a0` | Cross the two signal selectors with each source and registration order. Mark each stack cell and carry D1 source evidence. |
| `wait_early_cancel` | 2 | `89196dbba04c` → `2ec30076f6c0` | Mark the waiting cell and count the cancellation signal before the registration store. |
| `wait_repeat` | 2 | `368685e59d8e` → `0bcd720a02c2` | Precharge both deliveries and record the D1 callback and signal evidence. |
| `wait_kernel_results` | 14 | `f0d232f5ff2b` → `56f83292433b` | Mark the status cell at delivery and carry the new D1 callback inputs. |
| `wait_reentries` | 32 | `b63cc07845d3` → `46e71b27dbae` | Precharge even repeated writes on the same stack. Count actual registration, return and signal boundaries. |
| `wait_staggered` | 16 | `b1ab88c7b191` → `3be56143be8a` | Mark the two caller stacks at their separate delivery points and carry D1 inputs. |
| `display_selection` | 2 | `e4882b00a36d` → `ae9b43835ab4` | Require the exact stop for selectors 6 and 5 in addition to the selected pointer. |
| `live_view_records` | 4 | `ba21eeef720e` → `224b62bce45c` | Require 24 distinct diagnostic pointers and names in order and capture the first address and sequence digest. |
| `irq_deliveries` | 27 | `56374d940c04` → `d0cc3a77116b` | Record the callback PC for A3 and observed AF levels for D1. |
| `d1_copy_controls` | 0 → 4 | new → `1f6144e9ed08` | Cross 100 and 102 pulses with full or omitted copies using identical old and offered bytes. |
| `d1_lv_order` | 48 | `36b470f47328` → `6f253cbb67ba` | Record the D1 parser digest with the opposite initial AF value. |
| `d1_lv_history` | 23 | `8e380a680dc8` → `c8a1897a9291` | Retain distance on every observation and update the D1 parser input. |
| `d1_recheck` | 12 | `b591c75cb723` → `35f0b545a9a4` | Check distance on all three observations and precharge both D1 parsers. |
| `queue_errors` | 2 | `ec62d224d918` → `21996ab20a5d` | Include the observed callback PC in both injected error responses. |
| `d1_queue_order` | 48 | `75f38ac0983c` → `8c771f6e7441` | Record distance and opposite AF initialization for both parser calls. |
| `d1_timer_boundary` | 16 | `c332c0d0b42d` → `7e8d4bb55408` | Mark the standalone table as unmapped. Only local dispatch checks both the slots and the counters. |
| `d1_timer_expiry` | 27 | `3461b6d1fa29` → `e5b71fbcac26` | Carry the local boundary coverage into expiry histories. |
| `d1_timer_cross_cpu` | 30 | `0073e33e91a0` → `d6a851aad3dd` | Distinguish local timer evidence from unmapped remote tables. |
| `d1_timer_cpu2` | 10 | `1a417bc96c62` → `4dcc067969bc` | Record the same remote mapping limit for CPU2. |
| `a3_initialization` | 0 → 1 | new → `f092c8f46b3d` | Observe the first request word changing from a marker to zero. |
| `a3_sync_results` | 20 | `a68fa081efa8` → `c6e0c5fe7199` | Split completion at callback entry to check status in the captured registers. |
| `a3_null_reply` | 2 | `ca4169eef3e0` → `55776c19161a` | Use the same callback boundary with a null response. |
| `a3_retries` | 12 | `39c974ea9572` → `53997f0dad14` | Check each observed callback and attempted error count, including subsequent success. |
| `d1_callbacks` | 2 | `0ee39e41ff8f` → `764d096c249c` | Record initial and final AF levels, including the null path. |
| `ring_null_reply` | 4 | `c8ed3f5a5794` → `3efc9f8898eb` | Record callback levels, exit PC and next selection even without a new sample. |
| `lv_ring_events` | 13 | `f7611f564b10` → `4dd86c393929` | Record the dispatch destination and next selection. |
| `ring_controls` | 9 | `b68914e7124e` → `e524f2291b33` | Split at the gate argument, retain the captured stack and carry the selected value. |
| `d1_ring_boundaries` | 0 → 6 | new → `3683348ce53b` | Exercise all six signed boundary orders after D1 parsing. |
| `d1_ring_events` | 4 | `2fee3aa88970` → `a772aa2871fd` | Record the seeded extractor, AF levels, destination and next selection. |
| `lv_then_d1` | 4 | `10f9c0aa0481` → `d72eb22212d2` | Precharge `a3` in the nested extraction before D1 parsing. |
| `lv_stop_decisions` | 11 → 41 | `1fe97a86e0b0` → `0e6dacd151bf` | Vary all remaining high nibbles of the two codes at state 2. |
| `forced_stop_slots` | 0 → 1 | new → `b8f4f15a41d4` | Contrast explicit writes of two `0x8000` slots with the retained Live View slots. |
| `lens_dump_fields` | 1 | `c8e8c0deadab` → `5a3d77ec1ae8` | Map only the claimed field and verify each diagnostic label pointer. |

<details>
<summary>All 178 distinct SHA-256 replacements in the matched rows (441 occurrences)</summary>

The groups below refer to the reasons above. Each pair shows the previous
and current hash prefix. A multiplier counts repeated uses of the same
pair across the named groups. Rows match by original order except for
switch deliveries (event, initial level, service result, slot and delivery
level), wait notifications (source, ordered callers and signal) and stop
decisions (skip the 30 additional codes after the first four cases).
These comparisons exclude newly added fields. In `ad_replies` the former
single-window manifest is superseded by two-stage input digests
`5c612f620a3f`, `fa3689a29c50`, `e3e586f6a7d0` and `50934bba8818` for
flags 0, 1, 128 and 129 respectively.

- `decoding`, `lens_status`
  `df3f619804a9 → 9cc333e041fa` ×17
- `feedback_dispatch`
  `96a296d224f2 → 857b915078ad` ×4
- `d1_reply_pointer_binding`
  `7955cb2de90d → 924ef5864cb2` ×3
- `af_switch_updates`
  `f442b05e9b2c → 38253a298ff3`,
  `11a0d0458128 → 963948977302`,
  `0d7fce396383 → c61ac3202175`,
  `2b484f7ac9fe → e3c798871880`
- `mf_switch_updates`
  `356dcadd3f83 → 940fea6f7540` ×4
- `stop_updates`
  `5b996dc26ea2 → 239fdd5a2553` ×6,
  `a49f81db1fd0 → bfe87ebc0988` ×4,
  `793d4fc1a65a → 9b2a10c3bb66` ×2,
  `c55b0944594a → e6c74c541eb6` ×2,
  `11a513babf0b → fb41980fdea1` ×2,
  `20a5b3edc624 → 521808458aa4` ×2
- `stop_updates`, `wait_notifications`, `wait_reentries`, `wait_staggered`
  `1726bb5699b7 → 5d298b90d522` ×18
- `stop_state_clear`, `wait_kernel_results`, `wait_notifications`, `wait_reentries`, `wait_repeat`, `wait_staggered`
  `a7d90643697c → 58264194ada3` ×40
- `stop_state_clear`
  `45421d82f631 → ffb01933dc89` ×4
- `wait_notifications`
  `b560c884b612 → fe3b35d553a3`,
  `60697bcfb890 → 02dba7232a89`,
  `3fc17fa7b97e → 7f6a13909157`,
  `407d60c14495 → 929567916ec1`,
  `44d376b15dba → 6afae8cea1b9`,
  `f98dce972271 → b66d3c9028b5`,
  `01749a07ee77 → 165bceee2c17`,
  `bcc95a66a011 → 85d9fd5a3a8d`,
  `4661f6ba3292 → 8849411ad505`,
  `1aa75220f6c2 → 4cbab5641bac`,
  `b14010b9eedf → 67582b081b90`,
  `e4115e66d87f → 672edf328756`,
  `715f12e9d3a0 → aa3692df507d`,
  `dea7b11b8336 → c35b8780d9c0`,
  `73caaf1a28a6 → d17970900dda`,
  `ac8d626c14d1 → 6eff8d2576c5`,
  `85900050d13e → 028199c671ac`,
  `89d7654304a0 → c5a09f152b2d`,
  `4b5c2a70a8a9 → 35b83d14a500`,
  `bb7ec2a0e65a → e1cdeb944e4e`,
  `8fb76f67dee6 → da12d3264da4`,
  `7d8ac89f46a5 → 73c4e7cfc513`,
  `a38ac2bf2f5f → d6984a8e699d`,
  `bb76c29959ac → 5d97453c0cad`
- `wait_early_cancel`
  `dc342fff3dd3 → 5bc0b7d2a477`,
  `5441c7716503 → a73f0bc39c22`
- `wait_repeat`
  `a16e94b8b3f7 → eda2f1cafd35`,
  `03452798db09 → 91c13db22ee0`
- `wait_kernel_results`
  `266b5c2f077a → c30a2c62e55d`,
  `08f5746b3c81 → e4ce5391310c`,
  `561194553dc9 → 06dfaf72170a`,
  `f6d92b1c2814 → c4be52afd36b`
- `wait_reentries`
  `d2ea7009defd → 45459445ffc0`,
  `3369b6d49b5a → 3162bb9c6115`,
  `795f217d74a4 → 0a309e42a03a`,
  `bd3ff59f269f → f2da44435cf5`,
  `4d138a4be17c → 5cb6fd473551`,
  `c3ce16ff284d → e9aeda0933d1`,
  `865a3759f7af → 515f3a8cf7dc`,
  `8a64f8d627bd → 43d6736aed5a`,
  `8944eab9f2b3 → e8c92e115001` ×2,
  `2971e2736507 → 75606ee0119c` ×2,
  `27f2f858926f → 56196bb23382` ×2,
  `ef9b880a0a89 → 24ba43e5ae58` ×2,
  `b8283678285e → ab2670203d3f`,
  `fa3a3e56b433 → 3ab07dcdccef`,
  `ae1b2abade03 → fe37dc565715`,
  `f5600f66c1ca → d7e4f62b1dcc`,
  `37f875defc02 → 41460ce3f16f`,
  `2e0885002323 → d4528e26fc0c`,
  `4b9dfa6747f9 → 2e52f10d5552`,
  `3b692f323813 → eebdba742f8e`,
  `129bd66e817e → 5caf4f8d12eb` ×2,
  `0ff0b1e24c7e → 4edd4d2dcf65` ×2,
  `5381070d2d90 → 3d1fd71fa025` ×2,
  `737d93e85429 → 84993c18dc9b` ×2
- `wait_staggered`
  `6d64df1ad624 → 92e663918f68`,
  `ce359ed635e0 → 86a9a37db659`,
  `0ee1007eca7c → 3ea6c137cab0`,
  `e72f1cb4d3ac → 83efcdfa3455`,
  `5444b765f9a9 → 88de985a5240`,
  `8325828c0145 → 010ee06d1e82`,
  `97ac46450c3a → 7617426ee55a`,
  `5321ddf32fef → 403a31511b35`,
  `ff6db5734bcc → ab7e962c604d`,
  `8dfa47f0bc9c → 5e0aaa098504`,
  `46fc71491617 → 2c432767d331`,
  `e7c25c4e730d → fd6fb6248cc5`,
  `351145f04899 → d38218494541`,
  `5b457e9ab976 → 9523795243e2`,
  `ddd0d3fbfccf → b3a4c4ba02b0`,
  `9adb0749df2d → d66f42a8e09d`
- `d1_lv_order`
  `ccb7d3c5c197 → 9bf854dca472` ×12,
  `1921efa823d3 → d5d9f3deb304` ×2,
  `255f9b240560 → 525c4dc238c1` ×12,
  `c14181ed8594 → 281e6ea53c16` ×2,
  `12733a65e4b2 → d473e9f0bf94`,
  `d08b8448b9eb → ca1d10fecc6d`,
  `3faaba32d51f → 1ff7f11105a2`,
  `405ef5a666d2 → c83225155551`,
  `2677ee340a55 → b4428f1b9c33`,
  `e98c571145f7 → 0e2391cca464`,
  `766e6384810f → 0aad19bea3c4`,
  `76febd2516ab → 065885071586`,
  `c3e7d32a3ec3 → b2d7b67d52a6` ×2,
  `292ad824064b → 5b292ba58592` ×2,
  `6b11bcf1f765 → 95f3dd57d888`,
  `42da483e0485 → 6c8bc79f02fe`,
  `b2fc52bb7a68 → 27de0577afeb`,
  `34da5fd70dcc → ab3fd5493308`,
  `7b89195b69fa → e21b9f977047`,
  `fb1f9cd48faf → 42da0ec36795`,
  `c4ced0393d00 → 76483b33a270`,
  `f19f686fda80 → c75aecb50fa2`
- `d1_lv_history`, `d1_queue_order`, `d1_recheck`
  `f5b78d311a3b → bc166d240672` ×44
- `d1_recheck`
  `165f3fb8f258 → ee5ad8058cad` ×2,
  `0bb6f401d65d → 2c3fcb89c7de`,
  `b106f8cb6cb9 → aa43f8490627`,
  `900f862dc969 → 074ef46c1cc4` ×2,
  `1d0fe5f2b4be → bc16b7fc4d2d`,
  `8302862f490f → c4210618a343`,
  `ef888c4a5b8c → 4f43a51c85b4` ×2,
  `c62397d6c01a → 665926604b0c`,
  `84e2dff5dfb7 → cb3e8e01d8bc`
- `d1_queue_order`
  `f3a8a5d10a55 → f3d03600e937` ×18,
  `520bc0707485 → 73be7d971524` ×18,
  `ddfbd41ea8a3 → 7be02629175c` ×12,
  `59c350aa43e2 → d801c7e537fc` ×6,
  `eb898d94526e → 5d86ea778fc3` ×9,
  `a206d82320c8 → 2fb9055069a2` ×3,
  `04e39d8cdba4 → 75379ef4075d` ×9,
  `dcd1718275f8 → 9dfb21df0b66` ×9,
  `95dfcbc4fce6 → e0e1c3793ddc` ×3
- `a3_sync_results`
  `bb9a26fde7ff → c58881e5cee5` ×2,
  `4f89479f8d37 → 42520c94ea4e` ×2,
  `23bd9b92c4b0 → b6a35d41c94d`,
  `2dae97627c49 → 902ca13b320b`,
  `78600cf0ac0f → 33c2fe1fd66e`,
  `b999c95bb49c → 636d892873f9`,
  `71e7cde732a7 → fb45a7131b7e`,
  `ab228c2b8d8b → c185b6dfbce8`,
  `aa7b3d7594cf → d577a7ca752b` ×2,
  `35a06713d308 → 389f455b0a08` ×2,
  `39366eddb1d1 → 0342c3c2f34a`,
  `2836ca0330d2 → 6027694536e4`,
  `61a1ea7c4f50 → d667e163c1b3`,
  `1f879a5fa46d → bcf7507c31ed`,
  `5593e175a4c4 → 096efd29f802`,
  `bf6ca1026d85 → 9ec02bc7c8d2`
- `a3_null_reply`
  `d723ffe8e448 → a97e90e20c97`,
  `3acf674ac5cb → 029df2591449`
- `a3_retries`
  `b3e46d0a4bbe → 53e8ed8a9e50`,
  `27249bc9e0b4 → f14fa14028d1` ×3,
  `bb6c44fd94c6 → 7ff69bdc52aa`,
  `befe587401d6 → a555f05cecb8` ×2,
  `88cf735ff8c8 → 4a4bc385c36e`,
  `708eefa32598 → f4f27ccdc9be`,
  `505d88fd9b58 → b0a12290862f`,
  `63e37a14e4d3 → 430ecee8a5e7`,
  `cf7951886a65 → 12d3616a00cc`,
  `425dd4cbe134 → 7602044730f4`,
  `12a524b270ee → f402eee27350` ×3,
  `3734e4217557 → a53e4fb3f83e`,
  `66a700dd097a → 82224aaea5f1` ×2,
  `d172a492051c → 4ddfde4f6103`,
  `a5014eda549a → 457f883b9e92`,
  `3ec3a22fef72 → efce59284895`,
  `906d3ecd5a07 → 328fa17e48ba`,
  `fa87bbd6d37d → 2fe0e99d37df`
- `ring_controls`
  `cc5947b7aab8 → 4bb19f176e6a`,
  `dc6255d2b3f8 → f081b2b409be`,
  `eb99fac874f9 → a6e4c6eaef59`
- `d1_ring_events`
  `eaa7f914a647 → 17068a664e6d`,
  `d7e0da23decc → 62168c966ac8`,
  `de997a49b756 → f98c02e3522f`,
  `0f5c540b61f8 → d8607a2f46ec`
- `lv_then_d1`
  `788c19a68013 → 3f82eb212cc7`,
  `545def4cbd52 → e1ba972b49f9`,
  `1890616e3951 → 03f90a49142e`,
  `650dd65945fa → 1fab3e8d2f0e`
- `lens_dump_fields`
  `2a9f35dc1234 → 0ce84fa0ab6e`

</details>

The 130 selected preimages, 15 supplementary windows and the 291-case
[switch report](../penf_snap_focus/deferred_switches/evidence.json) are
unchanged. The extra queue checks have separate `MARKED_TRIALS` pins in
[the probe](../penf_snap_focus/deferred_switches/probe.py). For occupancies
0, 30 and 31, with MF alone then AF followed by MF, the new digests are
`9fa6a6648c1e`, `e52decf450eb`, `2518c221c928`, `2f8ca58b97f2`,
`92be84eb628d` and `8be68ffdd616`. Each includes all 32 marked rotations.
The Live View diagnostic order has its own new digest `5fdd58836f2b`
over 24 ordered pointer and field-name pairs. The separate [range audit](../penf_snap_focus/ROUND-7.md#coverage-of-requested-ranges) measures requested mappings outside the selected windows. Its new JSON output digest is `58c69a2a05c218cfb58b74ccc9c4d0da77244650cae04167ba0cf17668aadc47`. It covers the two input report hashes, image and engine identities, interval counts in each manifest, unique requested byte counts and uncovered ranges.

## Evidence changes for late interruptions and idle clearance

The table compares SHA-256 prefixes from `e0c69cf` with the
[full GNU MN10300 run](integration-evidence.json). The Python and GNU
sections agree on each trace and routing group. Replaying all 426
earlier histories changed seven final results. Two went from Ready to
Focusing and five from Ready to Unavailable. The other 419 histories
matched byte for byte. Nine new histories add 123 events.

| Result or source | Previous → current | Reason |
| --- | --- | --- |
| `integration-evidence.json` | `a45335a48057` → `63240cbf9d01` | Record the new controller, sources, tests, counts and memory checks below. |
| Isolated controller | `a5d4a29c48cb` → `0e8748f89bbe` | Session, switch and stop checks add 80 bytes, from 1,568 to 1,648. State grows from 76 to 84 bytes. Events remain 72 bytes. |
| `strict_memory` | `042f8bdaf103` → `658e805fa253` | The denied state write at `0x20000004` moves from synthetic PC `0x19000078` to `0x1900009e`. Replaying both programs reproduced every other field in the five faults. |
| `guarded_preferences` | `950c57750263` → `660a9385142d` | The digest includes the two added state words. Hashing the original 76-byte prefixes with the decisions and bank hashes reproduced the old digest for all 55 checks. |
| `boundary_checks` | `540bcfd01ea7` → `e2b307d1be4a` | Movement, loss and manual takeover at sequence 7 between stop 5 and callback 9 now withdraw confirmation. |
| `interruption_checks` | `e66d0368ea85` → `0959767803f1` | Movement, loss, takeover and an uncertain switch tied with callback 9 now withdraw confirmation even after tick 11. |
| `clearance_checks` | new → `5f4148baf69f` | Cover idle loss and takeover, retries, repeated clears, disable, remount and unsigned sequence limits in nine histories. |
| `interruption_order` | new → `43335707d137` | Compare three critical inputs at 22 source positions and 11 delivery points. All 78 Ready outcomes follow movement strictly before the stop. |
| `snap_focus_controller.py` | `0a5738902f3b` → `2890549a30e1` | Remember the qualified stop, reject ACKs and retries overtaken by motion, and disarm on unorderable motion. Share the switch ordering rule. |
| `snap_focus_session.py` | `591ec35af8bd` → `94b86407dee6` | Require clearance after a timestamped mount, remember the level used at selection and order presses against observations on the same input clock. |
| `body.py` | `41cc4afe5880` → `9c46b1f30bce` | Reject clearance at or before a known mount, preserve the selection boundary across retries and order lens observations against presses. |
| `interruption_order.py` | new → `f9e03fa1619d` | Generate the bounded comparison of status, active state, mode, notice and display from a common timestamped mount. |
| `native_controller.py` | `d9d596213c8d` → `62989af87f40` | Dispatch loss by mount, switch levels by the two clearance sequences and motion by the qualifying stop or submission. |
| `protocol.py` | `89ab254d93de` → `74f436bdf28d` | Append `switch_seq` and `clear_at_selection` at offsets 76 and 80. Preserve all earlier offsets. |
| `reference.py` | `f31933042bd8` → `4bfa24d9883f` | Apply loss and switch events while idle, keep switch order across disable and retain selection clearance through retries. |
| `routing.py` | `04cfb290b63f` → `ebdecc746398` | Include the ordering comparison in the Python and isolated GNU runs. |
| `traces.py` | `a6d509bb0372` → `a2fa454a4c83` | Compare both added words after each event, update the seven unsafe expectations and add the nine clearance histories. |

All other integration digests match `e0c69cf`, including the stock
probes, HSL, console and 230 LCD/EVF views. The focus and deferred
switch reports, stock evidence and preimage inputs are unchanged.

## Evidence changes for clock failures, interruptions and tolerance

This earlier table compares SHA-256 prefixes from `8fc41a2` with the
full GNU MN10300 run at `e0c69cf`. Each new
group has the same digest in the Python and isolated GNU sections. The
29 new controller histories add 382 events. The five clock histories
belong to routing and are counted separately.

| Result or source | Previous → current | Reason |
| --- | --- | --- |
| `integration-evidence.json` | `108962f82151` → `a45335a48057` | Record the changed sources, controller, memory check and new groups below. |
| Isolated controller | `b0d4f8588a62` → `a5d4a29c48cb` | Delayed interruption checks add 79 bytes, from 1,489 to 1,568. Event and state records remain 72 and 76 bytes. |
| `strict_memory` | `23ed0418bf3e` → `042f8bdaf103` | Replaying both programs showed one changed field. The denied state write at `0x20000004` moves from synthetic PC `0x19000029` to `0x19000078`. All five denied accesses, sizes and destinations match. |
| `clock_failures` | new → `57fa5a677a2e` | Compare active state, restored mode and notice across seven steps in each of five initial modes. |
| `interruption_checks` | new → `e66d0368ea85` | Exercise 22 histories (270 events) for delayed movement, lens loss, manual takeover, identity, clock and recovery. |
| `tolerance_checks` | new → `7b4e72c37a32` | Replace a confirmed request with seven invalid tolerances and replay completion attempts (112 events). The ABI represents unencodable tolerances with the same rejected word. |
| `snap_focus_model.py` | `c32794ab5a20` → `d7fb91df9e8c` | Validate tolerance and position with the same unsigned 16-bit pulse check at target construction. |
| `snap_focus_controller.py` | `1fbc212e9196` → `0a5738902f3b` | Retire invalid requests, discard pre-movement stops and feedback, and withdraw confirmation on an invalid pulse after the callback. |
| `snap_focus_session.py` | `45684ea39ab9` → `591ec35af8bd` | Restore the previous mode on controller failure and honor delayed manual takeover. |
| `body.py` | `2f487de3f2d1` → `41cc4afe5880` | Use the input sequence at selection to detect a takeover hidden by a newer clear level. |
| `native_controller.py` | `16ba580d8a31` → `d9d596213c8d` | Check late interruptions against session, attempt and callback. Deliver invalid START tolerances through the existing rejection path. |
| `protocol.py` | `570fc9e89b2b` → `89ab254d93de` | Encode an unrepresentable START tolerance as 65,536 without weakening raw word validation. |
| `reference.py` | `82257196e213` → `f31933042bd8` | Use the Python controller's callback, withdrawal and tolerance decisions and retain the highest reviewed sequence. |
| `routing.py` | `d4093ddf66ce` → `04cfb290b63f` | Synchronize the display before comparing session state and add the backwards-clock histories. |
| `traces.py` | `d1084d7fa537` → `a6d509bb0372` | Compare confirmation sequences, hash the delivered words and add the two controller groups. |

Every earlier controller and routing group kept its digest. The UI page,
115 frame records, 230 views, console, stock evidence, HSL sources and
all other native regressions also match the previous manifest. Both
focus reports and their preimage checks remain unchanged.

## Earlier evidence changes for the strict stop and notice contracts

The [integration manifest](integration-evidence.json) was regenerated from
a full native run and checked against the prior manifest. The same keys
in multiple sections reflect separate comparisons of Python, isolated
GNU execution and the workflow with bounded stock probes. The table
uses SHA-256 prefixes. The manifest contains the full hashes.

| Result | Previous → current | Reason |
| --- | --- | --- |
| Isolated controller | `13b203a44eb4` → `b0d4f8588a62` | Checking A3 success before storing a stop adds 11 bytes, from 1,478 to 1,489. Both ABI record sizes stay fixed. |
| Order checks | `f1980c5c91e9` → `4ef299dfef26` | One of 120 histories changes from ready to pending. A stop before the ACK cannot confirm the later reading. |
| Retry checks | `fe7c4fbe153e` → `9781460800df` | The 32 fresh-stop controls now inject that stop after ACK. Three histories with only an early stop change from ready to pending. |
| Console events | `f360982d1555` → `045ae8e06d1e` | The demo sends a separate disable event to dismiss the notice, raising the count from 45 to 46. |
| Console frames | `adabf352659c` → `0bb0ddea0778` | The additional Fn1 press displays Off before reactivation, raising the count from 25 to 26. |
| Display scenarios | `246bc5831df7` → `83540816ba0d` | Only the switch, remount and bank workflow changes. Its dismissal adds one frame, giving 115 frames and 230 LCD/EVF views. |
| Python HTML | `1aa6bc7049ae` → `7733a54984ce` | The page embeds the revised frames and the manual sandbox's new action, label and help. |
| GNU HTML | `76516388a581` → `053763c3deaa` | The isolated and stock workflows render the same revised replay with the GNU mode label. |

The source entries also change for these reasons.

- `snap_focus_model.py` and `snap_focus_controller.py` bind stop evidence to
  the successful ACK. `native_controller.py` and `reference.py` enforce the
  same gate. `traces.py` checks the single valid order and revised retries.
- `snap_focus_session.py` and `body.py` use the first assigned Fn1 press
  to dismiss the inactive notice. `workflow.py` and `lab.py` exercise it.
- `preview.py` reads the pinned local page and adapts it in memory.
  `dom_test.js` and `browser.js` check the new action. `verify.py` requires
  a page for explicit browser checks.

That revision preserved the original UI hash, 397 scenarios, 4,751 controller
events, routing digests, probe fingerprints, stock evidence, HSL and capture
regression digests and both focus evidence reports.

## Reproduce the current report

Use an unused report path under the ignored `generated/` directory.
From the repository root, run the full comparison and check the bytes.

```sh
lab=research/penf_snap_integration
out="$lab/generated"
mkdir -p "$out"
baseline=$(cd "$lab" && python3 -B -c 'from verify import BASELINE; print(BASELINE)')
python3 -B "$lab/verify.py" --native --report "$out/local-verification.json" &&
  cmp "$out/local-verification.json" "$baseline"
```

Stock observations do not reserve a hook or declare an API safe. Readiness in
any successful simulation depends on injected calibration, lens identity and
an independent stop. Physical acceptance remains separate under SF-012.
