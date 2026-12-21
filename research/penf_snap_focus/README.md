# Snap Focus for PEN-F 3.1 build 3101

[Status of phases](SNAP-FOCUS-STATUS.md) · [Manual focus input](SF-005.md) · [A3 movement command](SF-006.md) · [D1/AD position and Live View status](SF-007.md) · [Positioning contract](SF-008.md) · [Controller and calibration](SF-009.md) · [Offline validation](SF-010.md) · [Interface and persistence](SF-011.md) · [Physical validation plan](SF-012.md)

## Reproduce the published checks

From the repository root, run `sh research/penf_snap_focus/run_focus_checks.sh --offline`
for 65 tests without firmware or an emulator. The [published results](focus-native-results.json)
cover 266 bounded cases with [26 stock window hashes](focus-preimages.json).
Use `--compare` with the local stock image and GNU engine to check those
results byte for byte. The [console and LCD/EVF preview](../penf_snap_integration/README.md#try-it)
also work in a clean checkout.

## Full local research workspace

The [offline checklist](OFFLINE-PLAN.md) and the larger totals below describe
a workspace with [additional sources, tests and evidence](../penf_snap_integration/ENGINE-SOURCES.md).
These inputs are outside the published subset. Pillow enables the optical
tests in that workspace. Without it, the runner lists the skipped tests.

The runner detects the [deferred switch supplement](deferred_switches/README.md).
It announces a core-only run if all three files are absent and rejects a partial set.
With the full set installed, every mode runs its nine input-free checks.
The `--compare` mode also verifies
291 bounded cases covering pending switch events, queue capacity and timer
delivery against a separate report.

Omit `--offline` to run the stock instructions as well. This requires the decoded main image and the MN10300 engine at the paths expected by `tools/penf_emulator.py`. See [REPRODUCING.md](../../REPRODUCING.md) and the [emulator guide](../../docs/tooling/EMULATOR.md) for local setup instructions.

The local report covers 978 bounded emulation cases. The full suite also runs 211 main model and verification tests and checks 130 stock window hashes. Add `--compare` to verify the report byte for byte with the [same engine](penf-build-verified.json). See [reproduction instructions](SF-010.md#reproduction).

For the limits of readiness checks, see [the two stock stop loops](SF-008.md#returns-without-a-state-transition), [what wakes them](SF-008.md#what-wakes-the-stop-loops) and [the AF stop switch](SF-007.md#af-stop-switch-and-motion-completion). The [session model](SF-009.md#manual-takeover-and-overlapping-requests) exercises manual takeover, preset changes and lens loss.

The [optical analysis guide](OPTICAL-ANALYSIS.md) covers the [exposure template](optical-observations.csv) and optional [event log](focus-events.csv). Use `--events` to account for interrupted attempts that produced no photograph. Image analysis requires Pillow. The event ordering tests run with the Python standard library.

Use [`--compare-sessions`](OPTICAL-ANALYSIS.md#compare-two-sessions) to
check repeat exposures against the original baseline after a restart
or remount. Specify an independent `--pulse-tolerance` for each preset
that has a justified acceptance limit.
Add [`--audit-presets`](OPTICAL-ANALYSIS.md#check-pulse-separation-and-missing-exposures)
to find shared pulse ranges, disagreements with optical review and gaps
between the manifest and the event log.

To review a [timed log](OPTICAL-ANALYSIS.md#timed-event-log) without
photographs, firmware or additional packages, run the synthetic example
from the repository root.

```sh
python3 -B -S research/penf_snap_focus/focus_trace.py research/penf_snap_focus/synthetic-timed-events.csv
```
