# PEN-F 3101 physical checklists and lock regression

Olympus PEN-F E122 stock 3.1 build 3101, starting at `70d7056`.
This round used local documentation, synthetic host tests and saved
evidence. No camera access, native execution, firmware output or change
to HSL, boot, update or calibration storage. The [stock hashes](../penf_snap_focus/physical/TEST-PLAN.md#evidence-boundary)
identify the offline inputs to earlier studies.

## Physical review

The owner's four checklists are indexed in the [physical plan](../penf_snap_focus/physical/TEST-PLAN.md)
and [physical index](../penf_snap_focus/physical/README.md). The 2026-12-23 decision
puts phase 2 before phases 0 and 1. Review the Lumix 14 mm II first
for diagnostics. Keep the 17 mm first for BIN acceptance. Each lens
requires independent approvals, measurements and optical review.

- [Phase 2](../penf_snap_focus/physical/PHASE2-SHELL-OPEN-CLOSE.md) ends without sending a command. [Stock analysis](../../docs/protocols/pen-f/WIFI_DEBUG.md) found no challenge in the inspected path. PEN-F network security, opening and clean exit are unverified. A brief battery removal while off was reported on a different body. No addresses, network names, credentials or private media belong in the [log](../penf_snap_focus/physical/SESSION-LOG-TEMPLATE.md).
- [Phase 3](../penf_snap_focus/physical/PHASE3-AT-REST-QUERIES.md) needs a new session after verified closure. The proposed reads may move the lens. [SF-007](../penf_snap_focus/SF-007.md#pulse-counts-in-a-reused-buffer) shows why even a repeatable pulse and reported length four cannot verify a fresh sample or arrival.
- [Phase 4](../penf_snap_focus/physical/PHASE4-LUMIX-FIRST-MOVES.md) stays blocked despite willingness to risk the Lumix. The minimum quoted in the owner's notes has no verified local source. Neither the [encoding](../penf_snap_focus/SF-006.md#lens-focus-diagnostic-arguments) nor a request for the current distance establishes safe travel. The proposed live battery removal after 30 seconds lacks a [verified recovery procedure](../../docs/boot/pen-f/RECOVERY.md). Stop and seek help if shutdown fails.

## Backlog at the starting revision

| Item | Disposition |
| --- | --- |
| 45 | The [LCD/EVF preview](../../docs/focus/pen-f/prototype/index.html) and [standalone page](../../docs/focus/pen-f/prototype/snap-flow.html) already clear the last settings warning to Off for a supported lens. [DOM tests](dom_test.js) cover the grey row and both non-released clutch states. [Standalone tests](test_lab.py) cover the grey row. A new press checks eligibility. Clarified the standalone tip only. |
| 47 | [Round 48](ROUND-48.md#overlapping-windows) already aligned all three documents. Overlap is informational. [BIN rows](../penf_snap_focus/snap_focus_calibration.py) can arrive unordered. Duplicates remove only the affected distance. The [existing seven cases](../penf_snap_focus/calibration_loading/test_evidence.py) also pin strict SD rejection. No change to this policy or its tests. |
| 48 | [PLAN](PLAN.md) already directs current checks to the manifest selected by `verify.BASELINE`. Preserve historical round 45 and 48 links. |
| 49 | Automated the [two-key script](ROUND-49.md#additional-host-checks) in [one new test](test_lock_sequences.py). The five mode walks, the 488,048 anomaly label, the historical round 23 count and the current-report reference were already distinct. The reproduction command comparing round 49 output remains historical. |
| 50 | [Round 51](ROUND-51.md) already addressed the budget test, coexistence and source links and both `metres(2)` messages. |
| 51–54 | The lab already linked rounds 51 and 52. Completed the indexes through round 55. The [lens rows](../penf_snap_focus/PHASE0-PLAN.md#l--other-lenses) were already L1 and L2. |
| 54 | The host already accepts stored tolerance zero. The [reader requirement](../penf_snap_focus/calibration_loading/README.md#prepare-an-sd-profile-offline) and [open native check](CONTROLLER.md#native-sd-reader) require the same one-pulse floor after validation. |

## Lock regression

The matrix crosses four starting states, two mode transitions, eight
assignments for each of two keys, both release orders, three handlers
and two values each for down and up. That gives **12,288 histories**. The first key goes down in photo, the second
in video or while a dial change is pending. Both repeat and stay held
on return to photo. Both adapters agree with the independent oracle on
press context, services, ownership, clearance and cleanup. The test
checks both release orders. It adds no mutations to the five existing
walks or the [4,608 service pairs](ROUND-50.md#photo-presses). Physical
routing remains unverified.

## Offline verification

Run from the root with the [local prerequisites](../../docs/tooling/OFFLINE_CHECKS.md).
The following comparison reads documentation and saved results only.

```sh
python3 -B -S - <<'PY'
import json
from pathlib import Path
import re

root = Path("research/penf_snap_focus")
saved = json.loads((root / "focus-native-results.json").read_text())
queries = (root / "physical/PHASE3-AT-REST-QUERIES.md").read_text()
moves = (root / "physical/PHASE4-LUMIX-FIRST-MOVES.md").read_text()
parsed = {(r["command"], r["value"]): (r["decoded_command"], r["decoded_value"])
          for r in saved["lens_focus_arguments"]}
for pair, result in [(("3", "2000"), (3, 8192)), (("0x0003", "0x07d0"), (0, 0))]:
    assert " ".join(pair) in moves and parsed[pair] == result
for row in saved["lens_focus_queries"]:
    assert f"`lens focus {row['command']} {row['value']}`" in queries
    assert bytes.fromhex(row["register_bytes"]).hex(" ") in queries
rows = re.findall(r"`lens focus 0003 ([0-9A-F]{8})` \| `([0-9A-Fa-f]{4})`", moves)
targets = [2000, 1000, 2000, 3000, 2000, 500, 5000, None]
assert len(rows) == len(targets)
for (token, field), mm in zip(rows, targets):
    assert token == ("FFFFFFFF" if mm is None else f"{mm:08X}")
    value = int(field, 16)
    assert value == (65535 if mm is None else mm // 5)
    packets = {r["register_bytes"] for r in saved["a3_presets"] if r["mm"] == mm}
    assert packets == {p + value.to_bytes(2, "little").hex() for p in ("b0a3", "b1a3")}
PY
python3 -B docs/focus/pen-f/prototype/replay.py research/penf_snap_focus
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B research/penf_snap_integration/verify.py
python3 -B -S tools/check_snap_counts.py
python3 -B tools/ci_offline.py
# Separate layout check with a local Chrome Headless Shell on PATH
python3 -B research/penf_snap_integration/verify.py --browser "$(command -v chrome-headless-shell)"
```

| File | SHA-256 |
| --- | --- |
| Saved focus results | `f74917ec3fc8f46f9e80382ef20e7250a84fda04882b5994169cf22ef48ae79c` |
| Lock tests | `28ae76115db4784fcdca53af39f608779895ca5844aadc7315cc0e34ae9191b3` |
| Standalone page | `cd1da296265c1c9b97b77a99a0a8234c9309556dea49362ce53bf730708478e9` |
| Unchanged [integration manifest](integration-r50.json) | `224351628dc117040072749f717d0c18e6fc184062d1d712aef147a255ccfee9` |

All 22 offline workflow steps passed. Counting repeated suites, the
runners reported 843 passes and one skip. Published counts matched
discovery. The local link check covered 3,012 links, including 1,225
fragments, across 117 Markdown files.

| Check | Result |
| --- | --- |
| Focus | 312 main tests and 56 supplementary checks passed |
| Integration | 261 discovered, 260 passed, GNU readiness skipped offline |
| Model | 685 scenarios, 9,262 events, 148 frames and 296 LCD/EVF views |
| Host adapters | 77,336 histories and 332,600 steps each, no differences |
| Profiles and layouts | 17 loading, 18 profile and table, 12 code space and three layout tests passed |
| Standalone replay | 64 synthetic frames and both label sets matched |
| Separate Chromium run | 296 views each at 320, 420 and 820 px |
| Checklist comparison | Both queries, two parser traps and eight A3 rows matched the saved evidence |

No native probes changed. This round did not repeat the GNU or stock
comparisons. All physical compatibility and optical checks remain open.
