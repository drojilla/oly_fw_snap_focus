# PEN-F E122 3101 offline integration plan

All five offline phases passed their checks. The integration uses the
included [engine sources](ENGINE-SOURCES.md) and
the [pinned UI page](README.md#ui-source-and-provenance). No camera,
firmware output or change to upstream files, HSL, boot, update or
calibration storage is in scope.

| Order | Phase | Acceptance | Progress |
| --- | --- | --- | --- |
| 1 | SF-013 | Pin stock observations at input, lens and completion boundaries. Exercise controls for stale status, switch delivery and ambiguous ring changes. | Verified in 215 stock cases. |
| 2 | SF-014 | Execute an isolated MN10300 controller on GNU libsim. Compare against the Python model, including failures and session invalidation. | Verified in 426 scenarios (5,133 events), including 120 orderings, delayed interruptions, invalid tolerances and late slot writes. |
| 3 | SF-015 | Reuse the interactive LCD/EVF work and exercise the shared indication contract from controller output. | 230 model and native views matched. Chrome Headless Shell checked the model views at 320, 420 and 820 px. |
| 4 | SF-016 | Connect translated controls, simulated focus, display and isolated preference lifecycle. Test each preset, takeover and bank transitions. | 45 workflow frames matched, including notice dismissal and stale A3 and D1 replies. The console demo produced 26 frames. |
| 5 | SF-017 | Verify AF pass-through, HSL isolation, regression suites and reproducible evidence. | 128 MF cases and nine two-part bank copies passed. All 219 focus tests and 978 native comparisons passed. The switch supplement passed 9 tests and 291 native comparisons. [Upstream checks](../penf_snap_focus/SF-010.md#upstream-checks) passed 63 tests by default and 87 with `--native`. Five memory guards and 55 read-only bank checks passed. All 36 release-service continuations stopped before shooting operations. The complete integration report reproduced byte for byte. |

The [runner](verify.py) passes 75 local tests. The additional saved-input
comparison covers 136 transport records on both Python and GNU MN10300.
A separate controller-only run reproduced the same decisions with the
stock image path unavailable. The [full report](integration-evidence.json)
and [stock report](stock-evidence.json) contain hashes and counts.

The full view counts require the pinned UI. If the vendored file is
missing, the runner still verifies the 115 frame records from 11 scenarios.
It marks LCD/EVF rendering as skipped and gives the reason in the console
and JSON report. An exact local page supplied with `--source` restores
the rendering check. An explicit `--browser` requires a page.

## Evidence changes for clock failures, interruptions and tolerance

The [manifest](integration-evidence.json) comes from a full GNU MN10300
run. The table compares SHA-256 prefixes with commit `8fc41a2`. Each new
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

To compare a new run without overwriting a baseline, use an unused report path.

```sh
python3 -B research/penf_snap_integration/verify.py --native --report local-verification.json
cmp local-verification.json research/penf_snap_integration/integration-evidence.json
```

Stock observations do not reserve a hook or declare an API safe. Readiness in
any successful simulation depends on injected calibration, lens identity and
an independent stop. Physical acceptance remains separate under SF-012.
