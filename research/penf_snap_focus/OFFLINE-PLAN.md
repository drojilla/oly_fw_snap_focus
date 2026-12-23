# Offline implementation and verification

Start with the [published checks](README.md#reproduce-the-published-checks)
to verify the models and saved evidence in a clean checkout. The
[offline CI guide](../../docs/tooling/OFFLINE_CHECKS.md) covers the workflow
and the local browser check.

Scope is the [Snap Focus MVP](../../SPEC.md) on stock PEN-F E122 3.1 build 3101.
The [roadmap](../../ROADMAP.md) includes physical acceptance. This checklist tracks
the work that can be verified without a camera. The checks below, timed replay,
preset audit and [SF-013–017 integration](../penf_snap_integration/PLAN.md)
passed offline, including the desktop LCD/EVF preview. Firmware integration
and physical acceptance remain open.

## Deferred switch delivery

The runner compares 291 deferred switch cases separately from the 1,105 main
cases and checks 192 additional marked queue rotations.

| Scope | Check | Progress |
| --- | --- | --- |
| SF-005 | Carry switch storage across repeated events and follow the drain to the consumer | [16 three-update histories](deferred_switches/README.md) exposed three missed high levels from a low baseline |
| SF-008 | Check queue capacity, delayed level changes, timer registration and delivery | 192 queue rotations, 51 periodic calls to expiry, full timer table and rejected software insertion checked |
| SF-010 | Pin supplemental observations, replay without firmware and compare native output | 11 tests passed, 15 windows verified and all 291 supplemental cases reproduced byte for byte |

## Cross-preset evidence review

This review stays in the focus measurement tools. The LCD/EVF prototype,
controller interface and SF-013 through SF-017 integration work are separate.

| Scope | Check | Progress |
| --- | --- | --- |
| SF-009 | Compare all seven fixed baseline windows and inspect held-out shots for ambiguous positions and optical failures | [458,752 pulse decisions](SF-010.md#pulse-separation), 84 wrong-preset controls and 375 interval checks passed |
| SF-012 | Account for missing exposures and attempts without frames by session, including retries and interrupted requests | [Coverage checks](OPTICAL-ANALYSIS.md#reconcile-the-manifest-and-event-log) identified both missing IDs despite equal shot counts |
| SF-010 | Exercise clean, ambiguous and incomplete evidence and verify legacy output | The isolated suite passed. The CLI reproduced all 30 earlier outputs across inline traces and four CSV formats |

## Timed exposure replay

| Scope | Progress |
| --- | --- |
| SF-008 | The [timed log](OPTICAL-ANALYSIS.md#timed-event-log) preserves the A3 deadline across retries and separates it from D1 expiry and event order. |
| SF-009 and SF-012 | The [controller replay](focus_replay.py) checks repeat exposures against qualified baseline groups. Standalone review includes attempts without frames. |
| SF-010 | The analyzer and controller agreed on [4,320 orderings and 432 failure and timing combinations](SF-010.md#timed-exposure-replay). The isolated suite passed, including legacy CSV compatibility. |

## Follow-up verification

| Scope | Progress |
| --- | --- |
| SF-005 | [MF sources](clutch_source/README.md) include lens replies, a body input and a communication error. A delayed worker can miss an interruption. |
| SF-008 and SF-009 | The [controller comparison](../penf_snap_integration/CONTROLLER.md#differential-evidence) covers [671 scenarios and 9,122 events](../penf_snap_integration/integration-r45.json), including [remount and early mode indications](../penf_snap_integration/CONTROLLER.md#remount-and-mode-indications). The [ordering matrix](../penf_snap_integration/CONTROLLER.md#interruption-ordering) checks 739 cases including the next real clear and press after a missing switch sequence. |
| SF-009 and SF-011 | [Round seventeen](../penf_snap_integration/PLAN.md#round-seventeen-digest-changes) checks out-of-order D1 callbacks and recovery after a missed Fn release. Physical focus reconciliation remains open. |
| SF-009 and SF-014 | The [five offline readiness paths](../penf_snap_integration/readiness/PLAN.md#round-forty-five) agreed on [62,462 events per path](../penf_snap_integration/readiness/coverage.json). Physical focus remains unverified. |
| SF-009 and SF-017 | [Missing IDs](../penf_snap_integration/CONTROLLER.md#sequence-synthesis-audit) leave the next source number available. The paired tests check stock AFL during setup and menu releases after cancellation. |
| SF-008, SF-009 and SF-017 | [Round twenty](../penf_snap_integration/PLAN.md#round-twenty-digest-changes) adds 78 raw zero-ID histories, 72 rejected dial turns, 24 setup focus presses with Snap off and 24 retry histories after withdrawal. |
| SF-009, SF-011 and SF-017 | The [readiness sweep](../penf_snap_integration/readiness/coverage.json) adds [101 paired inputs](../penf_snap_integration/readiness/adapter_inputs.py) after each of 5,898 histories, for 595,698 additional steps per host adapter. |
| SF-011 and SF-016 | [Round twenty-three](../penf_snap_integration/PLAN.md#round-twenty-three-digest-changes) checks 112,048 input anomalies. Each discards setup changes, returns all keys to stock and requires fresh MF clearance. Physical generation and orphan-release handling remain open. |
| SF-011 | [Clock regression](SF-011.md#logical-key-and-switch-events) restores the saved mode and displays Unavailable. The session and virtual body agree at every step in five starting modes. |
| SF-011 | [Storage probes](STORAGE.md) checked two RAM reloads, nine bank copies and two reset paths. Ownership and physical persistence remain open. |
| SF-009 and SF-011 | [Calibration loading](calibration_loading/README.md) checked Mode collisions and FAT request sizes. Verify actual copies and media changes before use. |
| SF-011 | [Fn delivery](fn_release/README.md) reached a callback boundary in the A01 fixture. The effect of a release after wake or restart in photo mode remains unknown. |
| SF-011 | [Stock-only design](../penf_snap_integration/variants/README.md) checks model independence from HSL and section sizes. Residency and panel ownership remain open. |
| SF-010 and SF-011 | The small BIN and SD option A layouts fit the [candidate sections](../penf_snap_integration/code_space/linked.json) and passed the [GNU binutils ELF check](../penf_snap_integration/code_space/README.md#gnu-binutils-elf-check). Actual adapter sizes and section residency remain open. No placement is qualified. |
| SF-017 | [Stock coexistence](../penf_snap_integration/coexistence_stock/README.md) covers 195 bounded cases. Selecting MF still permits an AFL request in the tested lock profiles. |
| SF-017 | Both virtual adapters follow [lock rules R1–R4](../penf_snap_integration/CONTROLLER.md#per-key-state-machine). The [independent oracle](../penf_snap_integration/lock_oracle.py) checks recovery without sleep. [Both shutter stages](../penf_snap_integration/USER-GUIDE.md#when-ready-disappears) withdraw Ready unless focus continuity is established. |
| SF-017 | The [lock oracle](../penf_snap_integration/test_lock_sequences.py) covers 240 single-key and 512 two-key histories. The [live press table](../penf_snap_integration/code_space/README.md#other-read-only-data-writable-state-and-stack) budgets 384 bytes for 24 keys. |
| SF-007 and SF-008 | IRQ120 registration, ten CPU2 deliveries and 18 paired-source controls passed. All 949 prior results were preserved. |
| SF-009 and SF-012 | The [session comparison](OPTICAL-ANALYSIS.md#compare-two-sessions) detected an injected shift at infinity and preserved missing or ambiguous observations. |
| SF-010 | The isolated and upstream suites passed. All 1,105 main native cases reproduced byte for byte. |

## Offline coverage

| Phase | Offline acceptance | Progress |
| --- | --- | --- |
| SF-004 | Verify stock and HSL reproduction records and rerun upstream regressions | 24 HSL files matched. [Upstream checks](SF-010.md#upstream-checks) passed 63 tests by default and 87 with `--native`. |
| SF-005 | Replay manual takeover and delayed switch delivery | [Switch controls](SF-005.md#switch-delivery) and 5,016 session schedules |
| SF-006 | Check A3 for all seven presets and both prefixes, including retries and stale results | [14 A3 packets](SF-006.md#a3-preset-coverage) and [12 retry cases](SF-006.md#a3-retries) |
| SF-007 | Follow interprocessor timer dispatch and record the first unsupported boundary | [All six remote routes](SF-007.md#cross-cpu-timer-delivery) and [paired interrupt sources](SF-007.md#two-pending-interrupt-sources) |
| SF-008 | Check correlation, expiry, independent stop and rejection of stale evidence | [67 expiry histories](SF-010.md#timer-expiry-replay) and [2,400 event combinations](SF-010.md#event-ordering) |
| SF-009 | Exercise calibration through session state for every preset and failure path | [Seven presets](SF-010.md#preset-workflow), each with seven negative controls |
| SF-010 | Compare saved evidence and pinned windows | [309 main tests](../../docs/tooling/OFFLINE_CHECKS.md#current-coverage) and [56 supplementary tests](README.md#reproduce-the-published-checks) (11 deferred switch tests and 45 others) passed with [130 main](test_focus_landmarks.py) and [15 deferred switch window hashes](deferred_switches/test_evidence.py). |
| SF-011 | Reuse the interface contract and verify isolation of the UI files | [Display states](SF-011.md#interaction-and-states) replayed. Four interface file hashes unchanged |
| SF-012 | Rehearse exposure and event analysis with synthetic inputs and document evidence still needed | 84 synthetic frames in two sessions, seven references, [physical test plan](physical/TEST-PLAN.md), [printable charts](physical/focus_chart.py) and [review guide](physical/READING-RESULTS.md) |

The [saved report](focus-native-results.json) contains [125 groups](SF-010.md#saved-result-index).
The [round seven review](ROUND-7.md) describes the changed controls and
the limits of the selected windows. The native probes use GNU MN10300 and
stop on unmodeled hardware access. No firmware output, device access or change
to HSL, boot, update or calibration storage is part of these checks.

## Reproduce from the repository root

```sh
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B research/penf_snap_integration/verify.py
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B research/penf_snap_integration/verify.py --native
python3 -B tools/run_checks.py --native
```

The first command includes six evidence suites and needs only the
repository and Python. Pillow enables all 37 image tests. The second
checks the integration model and uses Node.js for the pinned UI. The
last three commands need the [local stock inputs and GNU engine](../../REPRODUCING.md).
`--compare` checks the main, deferred switch and Fn release reports.
The [validation report](SF-010.md#reproduction)
records how to compare the native output without overwriting the baseline.
HSL verification here checks the saved reproduction record and source hashes.

- Reproduce [round nine lock and notice checks](../penf_snap_integration/PLAN.md#round-nine-digest-changes) with Python and isolated GNU MN10300 using the two integration commands above.
- Run `python3 -B tools/ci_offline.py lock_sequences` for the [bounded lock comparisons](../penf_snap_integration/PLAN.md#round-twenty-digest-changes), [Fn shortcuts](../penf_snap_integration/PLAN.md#shortcut-and-lock-coverage) and [stock release and deadline checks](../penf_snap_integration/PLAN.md#stock-release-and-deadline-coverage) on the host.
- Each host adapter matches the [C1–C5 oracle](../penf_snap_integration/CONTRACT-ORACLE.md) across [77,328 synthetic histories and 332,504 steps](../penf_snap_integration/test_contract_oracle.py).
- Check [English notices and glyph coverage](../penf_snap_integration/code_space/README.md#owner-language-policy-of-2026-12-22) with `python3 -B tools/ci_offline.py afl_assignments` and `python3 -B tools/ci_offline.py code_space`.
- Check [interruption ordering](../penf_snap_integration/CONTROLLER.md#interruption-ordering) with `python3 -B tools/ci_offline.py interruption_order`.
- Run `python3 -B tools/ci_offline.py` for all nine evidence suites including [variants](../penf_snap_integration/variants/README.md#reproduction) and [code space](../penf_snap_integration/code_space/README.md#reproduction), plus the printable charts. Run `python3 -B -S research/penf_snap_integration/variants/check_model.py` separately to test the model with HSL reads blocked.
- Check the printable sheets with `python3 -B -S research/penf_snap_focus/physical/test_focus_chart.py -v`.

Run the other native comparisons separately. Storage and stock coexistence
also require the decoded 0106 resource. The lock and language probe needs
both 0101 and 0106 in addition to the main image.

- Reproduce [Live View rendering](RENDERING.md) with `python3 -B research/penf_snap_focus/check_focus_rendering.py --compare`.
- Reproduce [storage](STORAGE.md) with `python3 -B -S research/penf_snap_focus/storage/probe.py --compare`.
- Reproduce [calibration loading](calibration_loading/README.md#reproduction-and-limits) with all four decoded components and Pillow using `python3 -B research/penf_snap_focus/calibration_loading/probe.py --compare`.
- Reproduce [MF sources](clutch_source/README.md) with `python3 -B -S research/penf_snap_focus/clutch_source/probe.py --compare`.
- Reproduce [stock coexistence](../penf_snap_integration/coexistence_stock/README.md) with `python3 -B -S research/penf_snap_integration/coexistence_stock/probe.py --compare`.
- Reproduce [lock and language evidence](../penf_snap_integration/afl_assignments/README.md#reproduction) with `python3 -B -S research/penf_snap_integration/afl_assignments/probe.py --compare`.
- Reproduce [AEL clearing on sleep](../penf_snap_integration/afl_assignments/README.md#sleep-and-the-ael-toggle) with `python3 -B -S research/penf_snap_integration/afl_assignments/sleep.py --compare`.
- Reproduce [AEL hold and toggle on different keys](../penf_snap_integration/afl_assignments/README.md#a-hold-and-a-toggle-on-different-keys) with `python3 -B -S research/penf_snap_integration/afl_assignments/two_keys.py --compare`.
- Compare the [static section audit](../penf_snap_integration/variants/README.md#can-the-controller-fit-on-stock) against decoded main and OSD with `python3 -B -S research/penf_snap_integration/variants/audit.py --compare`.

### Verify the published counts

Run this optional check from the repository root with assertions enabled.
It counts the [generated histories](../penf_snap_integration/test_contract_oracle.py)
and discovered tests, then checks the three summaries against the saved
reports. The [integration runner](../penf_snap_integration/verify.py)
selects the current baseline. Only the host adapters receive the extra
inputs after each readiness history.

```sh
python3 -B - <<'PY'
import json, re, sys, unittest
sys.path.insert(0, "research/penf_snap_integration")
from lab_paths import FOCUS, HERE
from test_contract_oracle import histories
from verify import BASELINE

def tests(directory):
    loader = unittest.TestLoader()
    count = loader.discover(str(directory)).countTestCases()
    assert not loader.errors, loader.errors
    return count

def check(page, *phrases):
    text = " ".join((FOCUS / page).read_text().split())
    for phrase in phrases:
        assert re.search(r"(?<![\d,])" + re.escape(phrase), text), (page, phrase)

lengths = [len(events) for _, _, events in histories()]
common = (f"{tests(FOCUS)} main tests",
          f"{len(lengths):,} synthetic histories and {sum(lengths):,} steps")
check("README.md", *common, f"{tests(HERE)} unit tests")

ready = json.loads((HERE / "readiness/coverage.json").read_text())
steps = ready["adapter_inputs"]["steps"]
per_history, remainder = divmod(steps, ready["histories"])
assert remainder == 0
report = json.loads(BASELINE.read_text())["controller"]
trace, display = report["traces"], report["display"]
replay = (f"{ready['events']:,} events per path", f"{per_history} paired inputs",
          f"{ready['histories']:,} histories", f"{steps:,} additional steps",
          f"{trace['scenarios']:,} scenarios and {trace['events']:,} events")
check("OFFLINE-PLAN.md", *common, *replay)

space = HERE / "code_space"
controller = json.loads((space / "evidence.json").read_text())["controller"]
original = controller["baseline"]["size"]
inline = controller["variants"]["inline"]["size"]
layouts = json.loads((space / "linked.json").read_text())["layouts"]
check("SNAP-FOCUS-STATUS.md", *common, *replay,
      f"{display['frames']} frames and {display['views']} LCD/EVF views",
      f"measures {inline:,} bytes", f"measures {original:,} bytes")
for name, label in (("first", "BIN"), ("hybrid", "SD option A")):
    sections = layouts[name]["sections"]
    margins = [row["slack"] for row in sections.values()]
    used, left = sections["8"]["bytes"], sections["8"]["slack"]
    capacity = used + left
    check("SNAP-FOCUS-STATUS.md", f"{sum(margins):,} bytes for {label}",
          f"{min(margins)} bytes left", f"{used:,} bytes after alignment",
          f"leaving {left} bytes", f"{capacity:,}-byte interior by {original - capacity} bytes")
PY
```

## Evidence still required

- The [physical clutch and ring](SF-005.md) need independent observations,
  including loss and remount between polls.
- The [positioning contract](SF-008.md) needs qualified motion-stop evidence,
  reliable query identity, lens limits and timing on the 17 mm f/1.8.
  All six routes use synthetic latching and stop at or before the first
  unmodeled controller write. Real interrupt delivery remains unverified.
- [Phase 0](physical/TEST-PLAN.md) is a manual reference series on stock
  firmware. Stop after photo review. Later phases require separate approval.
  Optical qualification requires bidirectional observations, a separate
  infinity reference, independently observed timing and justified tolerances.
- Firmware input binding, rendering, storage, AF/MF, stock COLOR and
  restoration require separate review. No combined HSL variant is planned.
