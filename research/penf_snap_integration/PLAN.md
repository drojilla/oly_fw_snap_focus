# PEN-F E122 3101 offline integration plan

All five offline phases passed their checks in the full local workspace. The
integration uses the companion [engine sources](ENGINE-SOURCES.md) and
the [pinned UI page](README.md#ui-source-and-provenance). No camera,
firmware output or change to upstream files, HSL, boot, update or
calibration storage is in scope.

| Order | Phase | Acceptance | Progress |
| --- | --- | --- | --- |
| 1 | SF-013 | Pin stock observations at input, lens and completion boundaries. Exercise controls for stale status, switch delivery and ambiguous ring changes. | Verified in 215 stock cases. |
| 2 | SF-014 | Execute an isolated MN10300 controller on GNU libsim. Compare against the Python model, including failures and session invalidation. | Verified in 397 scenarios (4,751 events), including 120 orderings and late slot writes. |
| 3 | SF-015 | Reuse the interactive LCD/EVF work and exercise the shared indication contract from controller output. | 230 model and native views matched. Chrome Headless Shell checked the model views at 320, 420 and 820 px. |
| 4 | SF-016 | Connect translated controls, simulated focus, display and isolated preference lifecycle. Test each preset, takeover and bank transitions. | 45 workflow frames matched, including notice dismissal and stale A3 and D1 replies. The console demo produced 26 frames. |
| 5 | SF-017 | Verify AF pass-through, HSL isolation, regression suites and reproducible evidence. | 128 MF cases and nine two-part bank copies passed. All 211 focus tests and 978 native comparisons passed. The switch supplement passed 9 tests and 291 native comparisons. [Upstream checks](../penf_snap_focus/SF-010.md#upstream-checks) passed 63 tests by default and 87 with `--native`. Five memory guards and 55 read-only bank checks passed. All 36 release-service continuations stopped before shooting operations. The complete integration report reproduced byte for byte. |

The [runner](verify.py) passes 69 local tests. The additional saved-input
comparison covers 136 transport records on both Python and GNU MN10300.
A separate controller-only run reproduced the same decisions with the
stock image path unavailable. The [full report](integration-evidence.json)
and [stock report](stock-evidence.json) contain hashes and counts.

The full view counts require the pinned UI. If the vendored file is
missing, the runner still verifies the 115 frame records from 11 scenarios.
It marks LCD/EVF rendering as skipped and gives the reason in the console
and JSON report. An exact local page supplied with `--source` restores
the rendering check. An explicit `--browser` requires a page.

## Evidence changes for the strict stop and notice contracts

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

The original UI hash, 397 scenarios, 4,751 controller events, routing
digests, probe fingerprints, stock evidence and all HSL and capture
regression digests are unchanged. The two focus evidence reports retain
their original bytes. To compare a new run without overwriting a baseline,
use an unused report path.

```sh
python3 -B research/penf_snap_integration/verify.py --native --report local-verification.json
cmp local-verification.json research/penf_snap_integration/integration-evidence.json
```

Stock observations do not reserve a hook or declare an API safe. Readiness in
any successful simulation depends on injected calibration, lens identity and
an independent stop. Physical acceptance remains separate under SF-012.
