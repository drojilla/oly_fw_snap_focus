# PEN-F E122 3101 offline integration plan

All five offline phases passed their checks. The integration uses the
included [engine sources](ENGINE-SOURCES.md) and
the [pinned UI page](README.md#ui-source-and-provenance). No camera,
firmware output or change to upstream files, HSL, boot, update or
calibration storage is in scope.

| Order | Phase | Acceptance | Progress |
| --- | --- | --- | --- |
| 1 | SF-013 | Pin stock observations at input, lens and completion boundaries. Exercise controls for stale status, switch delivery and ambiguous ring changes. | Verified in 215 stock cases. |
| 2 | SF-014 | Execute an isolated MN10300 controller on GNU libsim. Compare against the Python model, including failures and session invalidation. | Verified in 435 scenarios (5,256 events), including 120 orderings, delayed interruptions, idle clearance, invalid tolerances and late slot writes. A separate [ordering test](CONTROLLER.md#interruption-ordering) covers 726 cases (9,438 raw events). |
| 3 | SF-015 | Reuse the interactive LCD/EVF work and exercise the shared indication contract from controller output. | 230 model and native views matched. Chrome Headless Shell checked the model views at 320, 420 and 820 px. |
| 4 | SF-016 | Connect translated controls, simulated focus, display and isolated preference lifecycle. Test each preset, takeover and bank transitions. | 45 workflow frames matched, including notice dismissal and stale A3 and D1 replies. The console demo produced 26 frames. |
| 5 | SF-017 | Check virtual AF pass-through, MF decisions, stock RAM copies and test harness isolation. | 128 MF cases passed. All 36 release-service continuations stopped before shooting operations. Two [regression groups](COEXISTENCE.md#bank-witnesses) each wrote all nine simulated banks using the stock RAM helper. Five memory guards passed. |

In `guarded_preferences`, the harness replays 55 events on the synthetic
Snap controller with a read-only bank snapshot. The controller never
addresses the banks. The unchanged snapshot verifies isolation in the
harness. HSL behavior with Snap running in firmware remains unverified.

All 226 focus tests and 978 native comparisons passed. The switch supplement
passed 9 tests and 291 native comparisons. [Upstream checks](../penf_snap_focus/SF-010.md#upstream-checks)
passed 63 tests by default and 87 with `--native`. The complete integration
report reproduced byte for byte.

The [runner](verify.py) passes 83 local tests. The additional saved-input
comparison covers 136 transport records on both Python and GNU MN10300.
A separate controller-only run reproduced the same decisions with the
stock image path unavailable. The [full report](integration-evidence.json)
and [stock report](stock-evidence.json) contain hashes and counts.

The full view counts require the pinned UI. If the vendored file is
missing, the runner still verifies the 115 frame records from 11 scenarios.
It marks LCD/EVF rendering as skipped and gives the reason in the console
and JSON report. An exact local page supplied with `--source` restores
the rendering check. An explicit `--browser` requires a page.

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
out=research/penf_snap_integration/generated
mkdir -p "$out"
python3 -B research/penf_snap_integration/verify.py --native --report "$out/local-verification.json"
cmp "$out/local-verification.json" research/penf_snap_integration/integration-evidence.json
```

Stock observations do not reserve a hook or declare an API safe. Readiness in
any successful simulation depends on injected calibration, lens identity and
an independent stop. Physical acceptance remains separate under SF-012.
