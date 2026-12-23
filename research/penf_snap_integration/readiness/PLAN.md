# PEN-F 3101 readiness comparison

Target Olympus PEN-F E122 stock 3.1 build 3101. The [oracle](oracle.py)
imports only the event vocabulary. It keeps its own submission, ACK,
stop, query, copy and optional producer evidence and checks the entire
strict inequality at the first ordered callback. A matching unnumbered
callback closes that query without advancing order. It checks expiry on
delivery, including for a foreign or stale result. The calibrated fixture
uses 2 m, A3 field 400, target 100, inclusive tolerance 1 and a 100-tick
budget. These are synthetic inputs. Stock scheduling, callback identity,
lens travel, stopping, position freshness and optical accuracy remain
unverified. There were no physical tests.

## Round forty-seven

The [current replay](coverage.json) covers 5,995 histories and 63,286 events
per path. All five paths agree. Each host receives [101 paired inputs](adapter_inputs.py)
per history for 605,495 additional steps. GNU used 9,564 distinct calls.
The GNU body matched 613 histories and 8,032 host inputs.

The [134 row checks](histories.py) include the 54 earlier cases, 36 more
around the nearer boundaries and 44 at 5 m and infinity. Both direct
host APIs receive a seven-pulse caller limit. The raw body, reference
and GNU START receive the selected row limit. All paths apply the
[one-pulse minimum](../../penf_snap_focus/SF-009.md#calibration) after validation.
There are 46 Ready and 88 Out of tolerance results.

| Distance | Nominal | Stored deviation | Inclusive Ready window |
| --- | ---: | ---: | --- |
| 1 m | 100 | 0 | 99–101 |
| 2 m | 104 | 0 | 103–105 |
| 3 m | 110 | 2 | 108–112 |
| 5 m | 410 | 6 | 404–416 |
| Infinity | 414 | 5 | 409–419 |

The [file cases](../../penf_snap_focus/calibration_loading/file_cases.py)
now accept touching and overlapping windows. Across 75 files and seven
distances they yield 195 Ready, 301 Unsupported and 29 Unavailable.
Remounting with the two far rows withdraws a prior 2 m selection.
A separate overflow still vetoes BIN. The host parses synthetic files.
The isolated GNU routine receives the resulting mask and START fields.

## Round forty-six

The [notice controls](../ROUND-46.md) added 16 histories and 80 events,
bringing the comparison to 5,914 histories and 62,542 events per path
at that revision.

## Round forty-five

The previous replay checked 5,898 histories, 62,462
events per path and 595,698 additional inputs per host. The five
implementations match at every step. GNU used 9,309 distinct calls.
The GNU body also matched 605 histories and 7,936 host inputs.

The 176 new histories start with a refused Fn1, a pending request
or Ready. In 36 the final setting clears by a sample, a master-only
level or a configuration change. Another 48 change or retain the
blocking setting before clearing both. Twelve omit fresh MF clearance
and cannot start. In 72, pending work, missing coverage or a shooting
message takes priority. Eight preserve lens or grey distance refusals.
The [owner's decision](../PLAN.md#round-forty-five-digest-changes)
affects the notice only. All starts still require fresh position evidence
before Ready.

## Round forty-four

The [replay](coverage.json) covers 5,722 histories and 60,382 events per
path. Each virtual adapter also receives 577,922 follow-up inputs.
All five paths agree. GNU executed 9,068 distinct calls, rejecting all
ten live zero-ID callbacks. The GNU body also matched 320 recovery,
editor and SD histories covering 5,181 host inputs. All sources and
pulses are synthetic.

**Selected tolerance.** The [driver](../test_readiness.py) gives both
host APIs a five-pulse limit. The raw body looks up the selected row.
The [generator](histories.py) independently supplies the expected
effective window to the oracle, reference and GNU START. Compare both
pulse and tolerance on every pending start, then compare status and
confirmation on every delivery. The earlier one-pulse transport fixture
now carries that tolerance explicitly. A parsed SD file can supply zero.

The 54 new histories use the following rows in both BIN and a parsed
SD file. They offer 100, 101, 104, 107, 108, 110, 112 and 113 pulses
after an ordered ACK, stop and query. Each distance also receives 104
after a retry. Twelve finish Ready and 42 finish Out of tolerance.

| Distance | Nominal | Tolerance | Accepted samples |
| --- | ---: | ---: | --- |
| 1 m | 100 | 0 | 100 |
| 2 m | 104 | 0 | 104, including after retry |
| 3 m | 110 | 2 | 108, 110, 112 |

**File decisions.** The [75 cases](../../penf_snap_focus/calibration_loading/file_cases.py)
exercise all seven distances, yielding 192 Ready, 315 Unsupported and
18 Unavailable results. Two further histories remount a confirmed SD
lens with a bad CRC, with and without BIN. The old callback cannot
confirm a fresh request. The [input comparison](../CONTRACT-ORACLE.md#round-forty-four)
also checks how Fn1 affects AFL ownership after the mount.

**Historical control.** The earlier reference used an artificial
zero-deviation row for its one-pulse ABI test. With the new ceiling the
old reference changed at nine steps. The [pinned replay](replay_base.py)
now includes the original [model](base_2271631/snap_focus_model.py)
from `2271631`. Its original reference agrees on every compatible step
and its original Body again differs only twice. The current paths run
in a separate interpreter from that historical comparison.

## Round forty-three

The previous replay covered 5,484 histories and 58,212
events per path. Each host receives 553,884 follow-up inputs. All five
paths agree. GNU executed 8,894 distinct state and event pairs.

The [file fixtures](../../penf_snap_focus/calibration_loading/file_cases.py)
add 343 attempts across seven distances. All 301 attempts on rejected
inputs end in Unsupported despite seven BIN rows. Each of five BIN
controls yields seven Ready results. The single-row SD control reaches
Ready only at 2 m. Two further histories begin with that confirmed SD
request. At that revision, overlapping windows left the lens unsupported on remount.
Removing the file permits a new BIN request. A stale callback cannot
confirm either attempt.

Only the host parses file bytes. The [generator](histories.py) supplies
independent expected masks and SD flags to the reference and GNU
controller. A separate [input replay](../CONTRACT-ORACLE.md#round-forty-three)
checks 242 histories and 3,959 inputs on the GNU body and logical session.

## Round forty-one

The previous replay covered 5,139 histories and 55,085
events per path. All five paths agree. Each host receives 519,039
follow-up inputs. GNU executed 8,892 distinct state and event pairs.

The [generator](histories.py) adds 21 cases for three damaged SD
records across all seven distances. A wrong identity, a pulse of 65,536
or a duplicate distance makes the entire record ineligible. All three
have a complete BIN table. The expected ATTACH mask and SD flag are
both zero. Every Fn1 attempt stays unsupported. The extra remount
after SD reaches Ready also stays unsupported after a stale callback.
Three more histories remount during a transfer error, timeout or
out-of-tolerance result. Each ends in Unavailable.

The [host comparison](../CONTRACT-ORACLE.md#round-forty-one) checks 95
histories and 1,656 inputs on the GNU body and logical session, including
idle remounts with and without a valid sample ID. The host resolves the
input fault and the profile. The controller receives the resulting
observations and mask through its unchanged ABI.

## Round thirty-nine

The previous replay covered 5,114 histories and 54,854
events per path. All five paths agree. Each host also receives 516,514
follow-up inputs. GNU executed 8,878 distinct state and event pairs.

The [generator](histories.py) specifies BIN and SD masks independently
of the [host fixtures](adapter_inputs.py). The direct controller and
both hosts receive the result of the mount lookup. The reference and
isolated GNU controller receive the expected mask and source in ATTACH.
The [driver](../test_readiness.py) compares the selected source and mask
on attachment and the requested pulse on every successful start.

The 35 new selection histories try all seven distances. Empty SD and
SD with only two rows below the 1 m minimum each yield seven Ready
results through BIN. Without BIN those 14 attempts stay unsupported.
One remaining SD row at 2 m yields one Ready and six Unavailable
results. Two further histories remount the same lens after SD reaches
Ready. A stale callback cannot confirm the subsequent BIN request.
The raw GNU body and logical session also match the input oracle
across 82 [recovery, editor and SD histories](../CONTRACT-ORACLE.md#round-thirty-nine)
and 1,465 steps. See the [integration record](../PLAN.md#round-thirty-nine-digest-changes).

## Round thirty-eight

The previous replay covered 5,077 histories and 54,499
events per path. The four Python paths and isolated GNU controller
agree throughout. The hosts also receive 512,777 follow-up inputs each.
GNU executed 8,838 distinct state and event pairs in the readiness run.

Four histories start with a saved 3 m and a partial BIN or SD table.
The host can enable 2 m through setup or confirm it in AF/MF. An
unchanged picker OK adds no controller event. An independent tick
checks the state. Both hosts keep the original bytes or deferred value,
restore 3 m on the full table and require a new selection and fresh
position evidence. The controller sees only the resulting requests.

Twelve histories combine two touch modes, bracketing and both settings
with three mounts. A grey 2 m on a sparse or empty table sends a
rejected confirmation (START value 2). The direct controller receives
the corresponding withdrawal. All eight rejections stay Unavailable
through a full sequence of simulated replies. The four usable controls
retain the specific shooting warning. The GNU body also replayed
67 [recovery and editor histories](../CONTRACT-ORACLE.md#round-thirty-eight)
covering 1,230 inputs. See the [integration record](../PLAN.md#round-thirty-eight-digest-changes).

## Round thirty-seven

The previous replay covered 5,061 histories and 54,339
events per path. Four idle cases recover after a pre-mount, incomplete
or mode-transition sample. Six controls check interrupted attempts and
competing jobs. A valid sample and clear switch alone still leave those
jobs blocked. All ten reach Ready after the required recovery and new
position evidence. The driver now compares the outstanding focus flag
at every step alongside status and confirmation. All five paths agree.
The two hosts receive 511,161 follow-up inputs each. GNU libsim exercised
8,730 distinct inputs. See the [integration record](../PLAN.md#round-thirty-seven-digest-changes).

## Round thirty-six

The previous replay covered 5,051 histories and 54,190
events on each of five paths. The 27 additional histories include six
cold starts, twelve idle observations with or without a visible refusal
and nine undrained samples. Older transport paths now supply an explicit
drained sample. Both nonzero touch modes refuse activation. Each host
receives 510,151 follow-up inputs. All five agree with the oracle.
GNU libsim exercised 8,678 distinct inputs, including ten zero-ID
closures without confirmation. The archived replay of `2271631` uses
the historical generator and expectations to preserve the original
comparison. See the [integration record](../PLAN.md#round-thirty-six-digest-changes).

## Round thirty-five

The previous replay covered 5,024 histories and 48,659
steps per entry point. The 122 new histories insert a change at each
of seven delivery points, attempt activation and retry, check drain and
recovery, or switch between BIN and SD with the same lens identity.
The oracle treats a missing SD slot as missing even if BIN supplies it.
It distinguishes unsupported lenses, touch shutter and focus bracketing.
The paired adapters also receive 507,424 later inputs each. No camera
inputs are used. See the [integration record](../PLAN.md#round-thirty-five-digest-changes)
for the isolated GNU comparison.

## What differed on 2271631

These figures describe the original 4,637 histories before round nineteen.
A history counts once per affected implementation, even if a wrong
indication persisted. The rows overlap. The [driver](../test_readiness.py)
compares the full status after each event and the confirmation flag on both
virtual displays. Both the session and the reference use the Python
controller. The virtual body uses the reference, so these are five entry
points with shared components.

| Entry point | Different steps | Histories affected | Histories with false Ready |
| --- | ---: | ---: | ---: |
| Python controller | 446 | 110 | 63 |
| SnapFocusSession | 177 | 81 | 57 |
| Body | 2 | 2 | 1 |
| Reference | 0 | 0 | 0 |
| GNU MN10300 | 0 | 0 | 0 |

All 12 named regressions failed on the original interfaces. After the
changes, all five entry points matched at every step. The cases below
describe the differences, including conservative outcomes.

- **Overtaken evidence.** An early stop 5 followed by ACK 4, stop 6 and
  a fresh query could confirm. So could stop 5 delivered after activation
  6. A tick could tie the ACK, stop, copy or callback. A shared sequence
  boundary now rejects positive evidence already overtaken at delivery.
  A stale activation tied with another event used to hide a valid Ready.
  It now leaves the current query alone. Late movement can still revoke it.
- **Interleaved switch.** After QUERY 10, COPY 11 and clear SWITCH 13,
  CALLBACK 12 or 13 could confirm in Python. A stale error instead consumed
  the terminal slot and blocked success 14. Ticks, repeated stops, repeated
  ACKs and callbacks for another mount, attempt or query could have the
  same effect. Body generated switch ID 12 and therefore mishandled the
  tie at 13. When the source stream is shared, supply the independently
  known `controller_sequence` to both switch adapters. Keep button IDs
  separate. Direct adapters pass the stamp to `manual_clearance` and use
  `observe_sequence` for otherwise unhandled events on that stream.
- **Missing callback ID.** Without producer evidence a direct call could
  confirm without a sequence. With producer evidence it already closed
  the query without confirmation. Keep that terminal rejection in both
  cases. A second callback cannot repair it. A new activation may still
  qualify. An explicit `None` on delivery is distinct from omitting the
  argument to the synthetic trace builder, which requests an ordered
  fixture event. The earlier comparison substituted an ordered error for
  missing IDs on the old record interfaces. That substitution could
  consume the next real sequence. The current ABI reserves zero to reject
  a matching callback without numbering it.
- **More than one copy.** An invalid or out-of-tolerance observation
  followed by a matching copy could confirm. An adapter retaining the first
  good copy could also confirm after a bad second copy. A second outside
  sample sometimes produced Out of tolerance instead of Pending. A live
  activation now records its single delivery, including length and decode
  failures. Duplicates disqualify it. Pure model value constructors remain
  separate from controller-bound observations.
- **Retry limit.** The third resubmission could stay pending and later
  confirm. The direct controller and session now latch transfer failure
  after the two permitted retries, preserving the initial deadline.
- **Takeover and remount.** The direct adapter previously used disable on
  takeover. Another selection without fresh clearance could progress to
  Ready. `manual_takeover()` retains the block through disable. An immediate
  remount during a selection safely returned Off in the standalone model.
  It now reports Unavailable, as on the other paths. Neither mount inherits
  a verified position.

## Round nineteen comparison

The [historical replay](replay_base.py) verifies SHA-256 for eight original
project modules in [base_2271631](base_2271631/) before importing them in
a fresh interpreter. The modules come from
`2271631f7c3714857fb0714033719161251fb3e3`. The current driver, oracle,
event generator and shared support code supply the comparison. No Git
object or checkout of that revision is needed.

On the round nineteen corpus the original controller disagrees at 452 steps
in 113 histories, including 66 with false Ready. The original session
disagrees at 183 steps in 84 histories, including 60 with false Ready.
Both direct interfaces receive every missing ID. The old record ABI
cannot represent 152 histories. The script reports and excludes those
whole histories from the old Body, reference and optional GNU comparison.
Across the other 4,567 histories the old Body disagrees twice, once
with false Ready, and the old Python reference agrees throughout.
This historical limitation does not affect the current five-way checks.

## Round twenty comparison

The generator now supplies literal zero as well as a missing ID. On
`8e21902`, after a valid copy, the direct controller and session could
accept a second, numbered callback following zero. The reference
converted zero to `None`, masking the difference. It now passes the ABI
value through. The oracle closes only the matching live query and checks
that a fresh activation can still confirm with the next available ID.

With the expanded corpus, the original `2271631` controller disagrees at
462 steps in 123 histories, including 76 with false Ready. Its session
disagrees at 193 steps in 94 histories, including 70 with false Ready.
The old ABI excludes 230 histories with missing IDs or zero. The same
4,567 compatible histories remain, with two differences on the old Body
and none on the old reference. The current five paths accept the full corpus.

## Round twenty-one input checks

The [driver](../test_readiness.py) compares both adapters after each
controller step and separately after the Fn1 release. For the ten raw
zero-ID callbacks delivered to an unfinished matching query, the GNU
comparison requires `finished=1`, `callback=0` and Pending immediately.
All four Python paths must close the query without a confirmation ID.
Foreign, retired and already completed queries retain their own evidence.

## Round twenty-three input checks

Each delivered record has two reserved input positions. The Fn1 down
uses the first as its generation and the up uses the second as sequence.
Controller IDs can still arrive late or go missing. C1–C5 apply to the
separate input stream. The frozen historical adapters retain their
original interface.

In round twenty-three, [100 paired inputs](adapter_inputs.py) continued from
the final state. The sweep settles photo mode, then tests both dials
with ten deltas inside and outside setup. It also covers both rings,
translated press and release pairs, both shutter stages with and without
verified focus continuity, lens and MF indications, mode changes, three
invalid dial deliveries and sleep. These add 479,700 paired host steps.
The [new generators](../PLAN.md#round-twenty-three-digest-changes) inject
anomalies at each position of conforming button and lock histories.
The 45,662 controller events retain their original digest.

## Coverage and reproduction

The earlier 4,797 histories and 45,662 event checks per implementation
include 474 histories ending Ready. The digest covers the event fields in
ABI order, including distinct null and zero inputs, followed by the oracle status,
as consecutive compact JSON arrays. [Generation](histories.py) uses these
bounds. Counts include deliberate overlap between groups.

| Histories | Scope |
| ---: | --- |
| 82 | Interleave callbacks without IDs across every gap, including foreign sessions, wrong attempts, retired activations, success and error. The next actual event reuses the next number. Check a fresh query immediately after a rejection, with and without a producer. |
| 78 | Insert a raw zero-ID callback at each of 13 gaps over paths with and without a producer. Check four identity mismatches, error and success at each gap. |
| 3,906 | All words of lengths 0 through 5 over ACK, stop, query, copy and callback after mount, clear and start. Includes missing ACK, no stop and duplicate callbacks. |
| 120 | All permutations of five source IDs in a fixed delivery order. |
| 224 | Insert each of 32 observations into every gap in the six-step path with enqueue. |
| 28 | Deliver a tick before, at or after expiry or with a clock regression at each gap. Recheck after expiry and rollback. |
| 72 | Nine interruptions at eight boundaries from before start through after confirmation. Mode dial, bank, Myset, movie, playback, sleep, loss, same-label remount and manual takeover each have a fresh restart. |
| 24 | Restart after loss, takeover, sleep or remount at six stages. Inject the prior attempt's callback before the new callback. |
| 38 + 4 + 7 | Ties and overtaken events, switches with gaps, and reordered deliveries. |
| 11 + 7 + 3 + 1 | Copy and tolerance boundaries, recovery on a fresh query, retry depth and a blocked manual restart. |
| 192 | Seed 3101. Four mixed segments per history with repeated valid suffixes, movement, replacements or stale responses, then expiry. |

Run from the repository root with Python 3.12. Public test discovery runs
the Python corpus and explicitly skips the GNU comparison. The native
option runs both when the pinned simulator and main image exist. A bad
hash or simulator fault fails the run. A separate regression runs the
historical script with an empty executable search path.

```sh
lab=research/penf_snap_integration
python3 -B "$lab/test_readiness.py" -v
python3 -B "$lab/test_readiness.py" --native -v
python3 -B "$lab/readiness/replay_base.py"
python3 -B "$lab/readiness/replay_base.py" --native
python3 -B "$lab/verify.py" --native
python3 -B "$lab/code_space/probe.py" --compare
python3 -B tools/ci_offline.py interruption_order
python3 -B tools/ci_offline.py
sh research/penf_snap_focus/run_focus_checks.sh --offline
sh research/penf_snap_focus/run_focus_checks.sh --compare
python3 -B tools/run_checks.py --native
python3 -B research/penf_snap_focus/check_focus_rendering.py --compare
python3 -B "$lab/afl_assignments/sleep.py" --compare
python3 -B "$lab/afl_assignments/two_keys.py" --compare
for script in research/penf_snap_focus/*/probe.py "$lab"/*/probe.py; do
    python3 -B "$script" --compare || exit 1
done
for script in research/penf_snap_focus/*/test_evidence.py "$lab"/*/test_evidence.py; do
    python3 -B -S "$script" -v || exit 1
done
```

The [input check](../evidence.py) pins main SHA-256
`a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4`
and GNU engine SHA-256
`12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267`.
The [isolated controller](../native_controller.py) runs only the project
routine in synthetic memory, bounded to 500 instructions. It maps no stock
code or hardware. One run caches identical state and event pairs only
within that run. The [current corpus](#round-forty-seven) takes 9,564 distinct GNU calls. This
comparison adds no static firmware findings.

## Readiness fuzz digest changes

Relative to `f3f5778c7fed39bd84c95cefc16475da024ea69e`, the shared
[integration report](../integration-evidence.json) moves from
`76f796e92ef821d844566e51a2b2514c0d1c72fcbaa8ab7eb1d2d51196bec4e9` to
`875a10bce3d6d459c6a7a6bc60756821ebe9f0cca2c07abdc0511382706a97b4`.
The [space report](../code_space/evidence.json) moves from
`57a74b7e9a5269524c08d9d928dd81acf77f1aaa8619931468be8a3243376394` to
`d1dabc17b122af2150a3a4ba30449b86dc38e4ecf974ccb0cd9f652cef9601fa`.
The table uses SHA-256 prefixes. The historical comparison above uses
the earlier `2271631` interfaces, including their lock adapter.

| Source or result | Previous → current | Reason |
| --- | --- | --- |
| snap_focus_controller.py | b11b50888b46 → 433af75d9854 | Order, single copy, retries and clearance. |
| snap_focus_session.py | f0aed67b4a6a → ad9ab7ce9cdf | Keep switch input and controller stamps distinct. |
| body.py | 3db139f72900 → 9587079e1e6d | Forward a known switch stamp across gaps. |
| protocol.py | 4a256fe903d4 → f27810f800f1 | Number the rejection of a missing callback ID. |
| reference.py | 85c277c39c30 → cce2c256746e | Normalize the host rejection before processing. |
| native_controller.py | d0cbcb083cae → 0abc6839f587 | Apply the same rule before packing. |
| routing.py | 74b1d85b7ffa → e6eedd5c1875 | Supply an explicit callback ID. |
| check_focus_native.py | 88f3ce8ad39f → e669637f42a4 | Number the modeled callback after the copy. |
| check_focus_transport.py | da0b8494bb40 → 292c6475974f | Same change for queue evidence. |
| traces.py | ff6d909769fe → e7a7d1d392e8 | Add four switch and two missing-ID controls. |
| callback_checks | 8e531201f381 → 2af5af942d9b | 19 cases, 188 events. Both trace sections now have 554 scenarios and 7,301 events. |
| code_space/probe.py | 65a5a6388701 → 0ef8886a66f5 | Pin the shared integration report. |
| code_space/test_evidence.py | 4b62ea3e59e1 → cecccce1269e | Check the study and replay totals, including 2,692 routing cases. |
| Both compact replays | 1282d20f5e5a → 383b7fdea128 | 31,476 events and 4,940 distinct inputs each. |
| Readiness event stream | new → 502ad176232b | [Full corpus digest](coverage.json). |

The 1,918-byte isolated routine remains at
`83d5777eb72ae1a6bd5dce322ddc0c1332c78cea9d14f50ffb43e74f99b76448`.
The ABI, stock windows, [focus results](../../penf_snap_focus/focus-native-results.json),
HSL inputs, rendering and space measurements are unchanged. Both compact
copies retain the [notice catalogue](../afl_assignments/NOTICE.md) and
the 72 localized cases. The full integration replay checks 19 callback
histories against both Python and GNU, separate from the generated corpus.

## Shared index entries

Five entries were applied and one was replaced. No earlier index entry
covered the same five-way comparison. The round seventeen checks and
the lock backlog remain separate.

| Destination | Decision |
| --- | --- |
| [Integration plan](../PLAN.md#readiness-fuzz-digest-changes) | Replaced the proposed separate report link with the shared integration report and its regenerated hashes. |
| [Phase status](../../penf_snap_focus/SNAP-FOCUS-STATUS.md) | Applied the SF-009 and SF-014 row. |
| [Offline plan](../../penf_snap_focus/OFFLINE-PLAN.md) | Applied the same row to the offline evidence table. |
| [Focus overview](../../penf_snap_focus/README.md) | Applied the reproduction link. |
| [Research log](../../../RESEARCH.md) | Applied the independent comparison count. |
| [Roadmap](../../../ROADMAP.md) | Applied the completed offline comparison. Physical acceptance remains open. |
