# PEN-F E122 3101 offline integration plan

All five offline phases passed their checks. All work lives in this directory on the research branch. The engine and UI
worktrees are read-only inputs. No camera, firmware output or change to
upstream files, HSL, boot, update or calibration storage is in scope.

| Order | Phase | Acceptance | Progress |
| --- | --- | --- | --- |
| 1 | SF-013 | Pin stock observations at input, lens and completion boundaries. Exercise controls for stale status, switch delivery and ambiguous ring changes. | Verified in 215 stock cases. |
| 2 | SF-014 | Execute an isolated MN10300 controller on GNU libsim. Compare against the Python model, including failures and session invalidation. | Verified in 397 scenarios (4,751 events), including 120 orderings and late slot writes. |
| 3 | SF-015 | Reuse the interactive LCD/EVF work and exercise the shared indication contract from controller output. | 228 model and native views matched. Chromium checked the 228 native views at 320, 420 and 820 px. |
| 4 | SF-016 | Connect translated controls, simulated focus, display and isolated preference lifecycle. Test each preset, takeover and bank transitions. | 44 workflow frames matched, including stale A3 and D1 replies. The console demo produced 25 frames. |
| 5 | SF-017 | Verify AF pass-through, HSL isolation, regression suites and reproducible evidence. | 128 MF cases and nine two-part bank copies passed. The 197 focus tests, 978 native comparisons and 87 upstream tests passed. Five memory guards and 55 read-only bank checks passed. All 36 release-service continuations stopped before shooting operations. The complete integration report reproduced byte for byte. |

The [runner](verify.py) passes 59 local tests. The additional saved-input
comparison covers 136 transport records on both Python and GNU MN10300.
A separate controller-only run reproduced the same decisions with the
stock image path unavailable. The [full report](integration-evidence.json)
and [stock report](stock-evidence.json) contain hashes and counts.

Stock observations do not reserve a hook or declare an API safe. Readiness in
any successful simulation depends on injected calibration, lens identity and
an independent stop. Physical acceptance remains separate under SF-012.
