# Snap Focus for PEN-F 3101

**The offline phase is complete.** Static analysis and bounded GNU MN10300
probes mapped stock input, positioning and reply paths. The Python model
and isolated controller agree on acquisition, interruptions and recovery.
The [integration lab](../penf_snap_integration/PLAN.md) also checks virtual
buttons and a desktop LCD/EVF preview. No Snap firmware has been built or
installed. No camera was tested and **no preset is optically qualified**.

**[snap-flow.html](../../docs/focus/pen-f/prototype/snap-flow.html) is the agreed design.**
[Round 59](../penf_snap_integration/ROUND-59.md) checked 78 agreed mockup views
and 296 historical LCD/EVF views at each of 320, 420 and 820 px in Chromium.
The pinned [historical prototype](../../docs/focus/pen-f/prototype/index.html)
remains the source of the controller replay.

**Two BIN profiles with SD option A fit the partial budget.**
The [compact inline controller](../penf_snap_integration/code_space/test_evidence.py)
measures 1,825 bytes. In both [GNU MN10300 captures](../penf_snap_integration/code_space/linked.json)
it occupies 1,828 bytes after alignment, leaving 60 bytes in [section 8](../penf_snap_integration/code_space/README.md#first-version-and-later-sd-step).
The [original controller](../penf_snap_integration/code_space/README.md#what-was-measured)
measures 2,526 bytes and exceeds the 1,888-byte interior by 638 bytes.
The [GNU binutils ELF check](../penf_snap_integration/code_space/README.md#gnu-binutils-elf-check)
passed for both layouts and the separate table variant.

[Round 60](../penf_snap_integration/ROUND-60.md) first accounted for the two
synthetic BIN profiles; with [round 64](../penf_snap_integration/ROUND-64.md) the
tally is 5,272 measured bytes and 1,568 estimated bytes. The measured
objects leave 600 bytes free in section 1 and 48 bytes after estimates.
Section 5 has 16 bytes left after estimates. **No placement is qualified.**
The card transfer, stock adapters, residency, RAM, stack and restoration
still need review.

[Round 63](../penf_snap_integration/ROUND-63.md) binds only the stock file client at `0x60ab6162`. Thirteen names have candidate entries and nine have none. The byte figures are unchanged and the margin is not proven.

[Round 64](../penf_snap_integration/ROUND-64.md) makes the notice paint read-only and gives the reader a staging buffer: 5,272 measured bytes, 1,568 estimated, +392 overall. The margin is still not proven and narrowed 16 bytes.

[Round 65](../penf_snap_integration/ROUND-65.md) triages the nine not-found names: 2 are Snap-side (need_withdraw_and_forget, need_observation) and 7 are blocked. No bytes measured; the margin stays +392 (2 lenses) / +436 (1 lens) and is still not proven.

[Round 66](../penf_snap_integration/ROUND-66.md) writes the closed state contract for both Snap-side names. `need_withdraw_and_forget` has a measurable core (`Locks.reject`, pure lock state); `need_observation` has none and stays blocked on the controller-event sink. No bytes measured; +392 (2 lenses) / +436 (1 lens), still not proven.

[Round 67](../penf_snap_integration/ROUND-67.md) attempts the `need_withdraw_and_forget` core (`Locks.reject`) and stops: the held/focus_keys lock-state layout is not implied by the model or any measured region, so measuring would invent one. No bytes measured; +392 (2 lenses) / +436 (1 lens), still not proven.

[Round 68](../penf_snap_integration/ROUND-68.md) encodes the first real measured BIN tables: the 17 mm across all seven Snap distances and the 14 mm near distances, with the 14 mm far distances collapsed to one hyperfocal step (142, ±22). The two-lens table is 104 bytes, unchanged from the synthetic layout; +392 (2 lenses) holds, still not proven. The stock qualify() two-per-direction floor rejects the one-per-direction field protocol and is left unmodified.

[Round 69](../penf_snap_integration/ROUND-69.md) encodes the measured Olympus 25 mm f/1.8 table as a single-lens SD profile (SNAP TEST): 60 bytes across all seven Snap distances, independently calibrated with no far collapse. The 25 mm ships on the SD/SNAP-TEST path; BIN promotion is deferred to the user (a third BIN record would still fit at +348). +392 (2 lenses) is unchanged and still not proven; the pinned qualify() floor is left unmodified.

**[Round 70](../penf_snap_integration/ROUND-70.md) adds an offline BIN/SD lens-roster tool (`lens_roster.py`: list the lenses in a roster, size it, and swap a built-in slot) and a non-technical lens-profile guide. It only reads and rewrites host-side JSON, moving no byte; +392 (2 lenses) is unchanged and still not proven.

The first proposed check is [phase 2](physical/PHASE2-SHELL-OPEN-CLOSE.md).**
Review an isolated, command-free opening and verified closure with the
Lumix 14 mm II before phases 0 and 1. The [queries](physical/PHASE3-AT-REST-QUERIES.md)
and [proposed movements](physical/PHASE4-LUMIX-FIRST-MOVES.md) need
separate review and approval for each action. No result transfers to
the 17 mm.

[Phase 0](physical/TEST-PLAN.md#phase-0--make-a-manual-reference-series)
uses ordinary stock photography on PEN-F E122 3.1 build 3101 with the
first-generation M.Zuiko Digital 17 mm f/1.8. Start at 1 m with a magnified
manual reference and three independent approaches from each side. Use the
[printable A4 charts](physical/focus_chart.py) and [review the photos](physical/READING-RESULTS.md).
Stop after the manual series. It requires no connection, diagnostic commands
or firmware changes. [Every later phase](physical/TEST-PLAN.md#approval-for-later-phases)
needs separate approval. Motion, stopping, fresh feedback, focus through
exposure, button assignments and both displays still need physical evidence.

## Phase status

See the [offline checklist](OFFLINE-PLAN.md) for reproduction commands and
the boundary between model coverage and physical acceptance. The
[offline CI guide](../../docs/tooling/OFFLINE_CHECKS.md) lists the checks
that run without private inputs.

| Phase | Outcome |
| --- | --- |
| SF-004 | Complete. The default `python3 -B tools/run_checks.py` passed 63 tests without proprietary inputs, including 50 camera client tests. The [native run](SF-010.md#upstream-checks) passed 87 with `--native`. The official container and main payload match the pinned hashes. HSL and stock restoration were reproduced byte for byte. |
| SF-005 | [Manual switch delivery](SF-005.md#manual-focus-switch-and-deferred-delivery) can read a changed level after a delay. A stale pulse can trigger the ring event. Physical rotation, clutch operation and movement remain unverified. |
| SF-005 follow-up | [MF sources and lens loss](clutch_source/README.md) cover 68 bounded cases. A delayed worker can miss loss and remount even when the final MF level agrees. |
| SF-006 | [Synchronous A3 path](SF-006.md#a3-response-on-the-synchronous-path) traced through response conversion. One fresh byte can mimic a distance match. The 17 mm lens capabilities and physical behavior remain unverified. |
| SF-007 | Offline identification complete. D1/AD with `0x1003` supplies pulse counts and exposes the actual copy. [Live View status](SF-007.md#live-view-status-and-pulse-counts) supplies distance and pulse counts with per-position validity. SF-008 covers A3 correlation in the adapter and stop semantics. SF-012 covers compatibility and physical validation. |
| SF-008 | [Offline contract](SF-008.md) implemented and tested. The model tracks A3 retries separately without extending the deadline. [Both stop loops](SF-008.md#returns-without-a-state-transition) can return zero with state bit 1 still set and no valid pulse. The [shared notification](SF-008.md#what-wakes-the-stop-loops) can reach two registered callers without a new position sample. The [AF stop switch](SF-007.md#af-stop-switch-and-motion-completion) cannot confirm A3 completion. A qualified motion signal and 17 mm lens limits remain open. |
| SF-009 | [Offline work complete](SF-009.md). The model covers calibration, manual takeover and [5,016 request interleavings](SF-009.md#manual-takeover-and-overlapping-requests). Lens measurements are pending in SF-012. |
| SF-009 and SF-011 | [Round seventeen](../penf_snap_integration/PLAN.md#round-seventeen-digest-changes) checks out-of-order D1 callbacks and recovery after a missed Fn release. Physical focus reconciliation remains open. |
| SF-009 and SF-014 | The [five offline readiness paths](../penf_snap_integration/readiness/PLAN.md#round-forty-seven) agreed on [63,286 events per path](../penf_snap_integration/readiness/coverage.json). Physical focus remains unverified. |
| SF-009 and SF-017 | [Round nineteen](../penf_snap_integration/PLAN.md#round-nineteen-digest-changes) preserves the next input after an unnumbered callback or menu edge and withdraws Ready on possible stock AFL during setup. |
| SF-008, SF-009 and SF-017 | [Round twenty](../penf_snap_integration/PLAN.md#round-twenty-digest-changes) retains stock retries after withdrawal, closes the matching query on ID zero and checks setup dial direction. Possible stock AFL blocks even the first selection. [Physical menu dispatch](physical/TEST-PLAN.md#what-would-close-each-open-question) remains open. |
| SF-009, SF-011 and SF-017 | The [readiness sweep](../penf_snap_integration/readiness/coverage.json) adds [101 paired inputs](../penf_snap_integration/readiness/adapter_inputs.py) after each of 5,995 histories, for 605,495 additional steps per host adapter. |
| SF-011 and SF-016 | [Round twenty-three](../penf_snap_integration/PLAN.md#round-twenty-three-digest-changes) checks 112,048 input anomalies. Each discards setup changes, returns all keys to stock and requires fresh MF clearance. Physical generation and orphan-release handling remain open. |
| SF-010 | The [offline suite](../../docs/tooling/OFFLINE_CHECKS.md#current-coverage) passed 314 main tests and [56 additional evidence checks](README.md#reproduce-the-published-checks) (11 deferred switch tests and 45 others). The [native comparison](SF-010.md#reproduction) matched [1,105 main cases](test_focus_landmarks.py), [four phase 4 parser cases](phase4-arguments.json) and [291 deferred switch cases](deferred_switches/test_evidence.py) byte for byte. The runner also checked [192 marked queue rotations, 130 main and 15 deferred switch window hashes](README.md#reproduce-the-native-results). A future patch must pin the instructions it changes. |
| SF-011 | [Offline design complete](SF-011.md). [Logical keys](SF-011.md#logical-key-and-switch-events) and Live View fields were checked in emulation. Assignment, rendering and firmware storage remain open. |
| SF-011 follow-up | [Live View overlays](RENDERING.md) were traced in 151 bounded cases. Physical LCD/EVF rendering remains open. [Fn releases](fn_release/README.md) reached a modeled callback boundary. The active still-photo handler remains unknown. |
| SF-011 follow-up | [Snap shortcuts retain stock focus warnings](../penf_snap_integration/CONTROLLER.md#clearing-site-audit). Both virtual adapters require separate stock focus reconciliation. Physical release order and AFL cleanup remain unverified. |
| SF-013 | [Lens-drive gap map](SF-013.md). The command input is the A3 distance (5 mm units), not a step; the measured EXIF step is only the D1/AD confirmation target, and no stock routine accepts a step as a move target. The move adapter need_position_request (0x6017bb6f) is a candidate and the stop is not found. Motion, the pulse-to-distance calibration and the EXIF-step identity remain NEEDS-PHYSICAL for phase 4. |
| SF-013–016 | The [stock boundaries](../penf_snap_integration/BOUNDARIES.md) passed offline checks. The [round 62 report](../penf_snap_integration/integration-r62.json) records 685 scenarios and 9,262 events for the [isolated controller](../penf_snap_integration/CONTROLLER.md#differential-evidence). The [historical replay](../penf_snap_integration/README.md#lcd-and-evf) covers 148 frames and 296 LCD/EVF views. Snap notices use English for every menu language. |
| SF-017 | [AEL and AFL](../penf_snap_integration/afl_assignments/README.md) are separate requests. MF composite profile 2 selects AFL alone in the tested action. [Round fourteen](../penf_snap_integration/PLAN.md#round-fourteen-digest-changes) introduced an independent oracle for both virtual adapters. Under [rules R1–R4](../penf_snap_integration/CONTROLLER.md#per-key-state-machine), exposure uncertainty alone leaves focus clearance unchanged. Possible stock AFL blocks Ready. Physical tests remain open. |
| SF-017 | The [lock oracle](../penf_snap_integration/test_lock_sequences.py) covers 240 single-key and 512 two-key histories in [five mode sequences each](../penf_snap_integration/ROUND-49.md#lock-comparisons). A [separate regression](../penf_snap_integration/ROUND-49.md#additional-host-checks) checks both release orders in 12,288 histories with presses in different modes. The [live press table](../penf_snap_integration/code_space/README.md#other-read-only-data-writable-state-and-stack) budgets 384 bytes for 24 keys. |

## Provisional contract

A request may reach `ready` only in this strict sequence before its deadline. Submit A3, receive a successful ACK, independently observe motion stop, activate a fresh D1/AD query, copy its full reply and receive a successful callback. The pulse must be within tolerance. An idle observation at or before the ACK cannot qualify. The adapter must identify the lens session, A3 attempt and D1/AD activation separately. The [queue and interrupt probes](SF-007.md#interrupts-and-software-queue) show why a zero return and a matching distance cannot establish readiness. Integration with a running camera remains open.

The [delayed interruption checks](SF-008.md#delayed-interruptions) cover
the whole acquisition. Movement at or after the stop requires a later
stop and fresh query. Lens loss or manual takeover invalidates clearance
even while idle. During Snap either restores the previous mode and shows
`Unavailable`. A backwards clock does the same when the session next
checks its controller. The [739 ordering cases](../penf_snap_integration/CONTROLLER.md#interruption-ordering)
compare the models with isolated GNU execution. A switch notice without a
sequence revokes clearance without consuming the next real input ID.
The [round eight model](../penf_snap_integration/CONTROLLER.md#remount-and-mode-indications)
withdraws confirmation on ambiguous lens notices and early mode indications.

[Stock coexistence probes](../penf_snap_integration/coexistence_stock/README.md)
reached an AFL request in MF. The [round nine model](../penf_snap_integration/USER-GUIDE.md#when-ready-disappears)
passes both shutter stages to stock. Either press withdraws Ready unless
focus continuity is independently established. A release cannot restore it.

Calibrate each offered preset from both directions against an optical reference. Determine range and tolerance per lens and preset, including a separate infinity reference. The controller rejects tolerance values outside the integer range 0–65,535 pulses and withdraws any prior confirmation. The [offline rule](SF-009.md#calibration) applies a one-pulse minimum after limiting the request to the row deviation. The [SD and BIN checks](../penf_snap_integration/ROUND-58.md) require the full window to fit before narrowing. Overlapping windows are valid. Only the selected distance can confirm this attempt. All calibration examples to date use synthetic data.

## Proposed interface and persistence

- Snap Focus starts off. Show distance and status while active. A failed activation or an interrupted session can also show [`Unavailable`](SF-011.md#interaction-and-states).
- Each host adapter matches the [C1–C5 oracle](../penf_snap_integration/CONTRACT-ORACLE.md) across [77,336 synthetic histories and 332,600 steps](../penf_snap_integration/test_contract_oracle.py).
- The [storage survey](STORAGE.md) found no qualified persistent preference outside HSL storage. Keep Snap off at restart.
- [Lens calibration loading](calibration_loading/README.md) keeps the first 17 mm table in firmware. SD staging remains experimental.
- For comparison, the original single-profile [small layouts](../penf_snap_integration/code_space/README.md#totals-for-english-notices) leave 1,380 bytes for BIN and 376 bytes for SD option A across all candidate sections. The [tightest sections](../penf_snap_integration/code_space/test_evidence.py) have 32 bytes left in BIN section 4 and 16 bytes left in SD section 5. Both large estimates exceed total capacity.
- Power-off, lens removal, a new selection or loss of session identity invalidates confirmation. Reactivation requires a fresh request. Disabling Snap returns control to normal focusing.
- [The first release targets Snap on stock 3101 without HSL](../penf_snap_integration/variants/README.md#why-the-first-release-ships-without-hsl). No combined variant is planned.

## Evidence and reproduction

[SF-005](SF-005.md), [SF-006](SF-006.md) and [SF-007](SF-007.md) identify the static windows. From this directory run the following checks.

```sh
sh run_focus_checks.sh --offline
python3 -B check_focus_landmarks.py ../../analysis/penf_3.1/00_0100_403a0020.decoded.bin
sh run_focus_checks.sh
```

[SF-010](SF-010.md) describes the engine, inputs and byte comparison. All work here is offline. No Snap Focus patch has been prepared or installed.

## Verified native execution

The GNU tar.gz archive did not match the SHA-256 pinned by the original builder. We retrieved the exact commit from the official Git repository, verified the tree with `git fsck` and checked the hashes of both MN103 files used by the setup tool. We built a temporary copy on macOS, regenerating the empty module registration table from symbols defined in the compiled files. The [engine provenance record](penf-build-verified.json) identifies the tree, sources and final hash.

The [results](focus-native-results.json) record the outcomes and input hashes for bounded execution. From the repository root run `sh research/penf_snap_focus/run_focus_checks.sh --compare` to reproduce and verify the report. The probes supply synthetic register values.

The conversion truncates in steps of five and keeps 16 bits. Inputs 327675 and 327680 produce `0xffff` and zero respectively. Negative values other than −1 can collide with infinity. The model rejects unrepresentable distances. Mechanical limits require separate measurements.

## Feedback contract and criteria for proceeding

With synthetic A1 responses the parser writes `pulse[0]`, `valid_pls_num` and distance. It also writes `state_time` at descriptor offset `+0x228`. Bit 5 of the received status byte can set mask `0x100`. A previous `0x100` can also survive a zero input because only mask `0x8` is cleared before combining. Ten status cases exercise the callback. Neither the bit nor a zero return determines position.

The suite covers all three AD prefixes. With a reply buffer and selector `0x1003`, the [D1 callback](SF-007.md#status-callbacks-and-d1ad-query) copies all four bytes to the parent, updates the pulse count and passes the low bit of byte 3 to the flag setter. The optical meaning remains unknown. See the [physical validation plan](SF-012.md) for the M.Zuiko 17 mm f/1.8 on stock PEN-F 3101. Motion commands and firmware installation require separate authorization.

## Prefix selection and transport gate

Five cases show B1 selection if the state predicate is true or the channel byte is nonzero. Special value `0x0b0a` makes the predicate false. Five more cases enter the gate at `0x60175f6b`. With a present lens, request type zero and lens flags zero, both prefixes leave `d2` at zero and the callback receives `0x650a`. Lens flag `0x8000` or request type 1 selects another branch. Real channel state and lens acceptance are unknown.

## Origin of the 0x8000 flag and presence detection

The references at `0x60171d08`, `0x601744ad` and `0x60174e1f` lead to the status parser. After the initial checks, the parser at `0x60161172` combines the first response word with `0x8000` using OR. Channel argument zero writes to the main descriptor at `+4`. Argument one writes to `0x6184dd94` and leaves the main descriptor untouched. Both destinations were checked with three inputs. The firmware itself can set this flag, so the bit alone cannot demonstrate A3 support.

The getter uses presence table `0xa1c3fdec`. Five cases cover presence and absence on both channels and an invalid index. Reproduction windows include `0x60161172..0x601611c4`, `0x60171cd8..0x60171d20`, `0x60174483..0x601744c8`, `0x60174e15..0x60174e28`, `0x60160fb1..0x60160fdf` and `0x60158fe1..0x60158fee`.

## Presence and session generation

The code at `0x60160ed0` uses fixed storage for both descriptors. A pointer may recur after remounting. The writer at `0x60156c94` sets main presence after two state checks. The routine at `0x60159005` clears one channel, including on errors from `0x6015ce44` and `0x6015ce9c`. Two native cases confirm that the other channel survives.

The model starts a new session after invalidation even when the lens and pointer match. A firmware adapter must capture loss between polls. The software clear paths are candidates. Physical coverage remains unknown.

## Cleanup after loss of presence

The error path calls `0x60159005` and `0x60157062`, prepares a message and enters `0x601566d8`. At `0x60156716` it calls `0x601612a4` before the message callback. Reset copies template `0xa1c3fe04` into the main descriptor starting at `+4`. A 568-byte synthetic template verifies the full copy and preservation of the first word and trailing sentinel. The pointer remains unchanged.

Candidate application events are `EV_LENS_DOWN` (0x16), `EV_SETUP_LENS` (0x17) and `EV_TROUBLE_LENS` (0x18). Their relation to cleanup and fast remounts remains unverified.

## Return after transfer cancellation

At `0x6017d43c` completion saves the last command and clears busy marker `0x6184e360` before invoking the callback with the descriptor and status. Three tests cover success, failure and `0x6cf0`. The branch at `0x60181174..0x601811a5` uses `0x6cf0` on transport shutdown. Clearing the marker leaves a callback pending.

The model rejects stale success, stale failure and success from another session even if the position matches. The firmware adapter still needs loss detection and a reliable request identity.

## Descriptor lifetime and callback correlation

At `0x60170c9b` the dispatcher invokes the descriptor callback. The handler at `0x6015c583` recovers the upper request. At `0x6015c5e4..0x6015c5f0` it passes the upper descriptor in `a0`, its callback from `+4` in `a1` and a 16-bit status in `d0`. Three cases cover success, cancellation and failure. The dispatcher releases its descriptor after the callback. The response handler at `0x60172799` also releases its own descriptor.

Copy required evidence before release and retain the original immutable request identity through completion. In the model a delayed callback cannot confirm a replacement request even with identical lens parameters.

## Reused fields versus received samples

The table at `0x601ae380` maps value 2 to `0x601607a4`. This branch reads two halfwords at `+0x24` and `+0x26` from the descriptor referenced by `0x6184d9b8` and copies them into another request’s parameter buffer at `+0x0c` and `+0x0e` relative to `a2`. The producer at `0x6016065c` stores a pointer to a `0x60` request there. Two native cases confirm that this window copies existing values without acquiring a new sample. The offsets match `valid_pls_num` and `pulse[0]` in the lens status descriptor but belong to a different object.

The path at `0x6016556d..0x60165584` copies `pulse[0]` from the main descriptor into a secondary structure without acquiring a sample in that window. The only identified direct call to A1 parser `0x60162875` occurs at `0x60172939` in a transport callback. This is a candidate observation point for newly processed data. Whether a passive query after A3 populates the same field remains unknown.

## Two D1 paths update pulse counts without replacing distance

The common D1 callback calls `0x60162810` from `0x601728ec` for selector `0x1003` (`ASK_LD_PLS_RE`, D1/AD). The type 6 entry in table `0x601bd2a4` leads to a separate builder at `0x601751ef`. It prepares D1/00 with zero arguments and callback `0x60175274`, which calls `0x60162968` at `0x60175400`.

Four native cases show both parsers reading bytes 0–1 as pulses, setting `valid_pls_num=1`, storing byte 2 at `+8`, replacing the low status byte with byte 3 and recording the clock at `+0x228`. Both preserve distance and upper status bits including `0x100`. See `0x601728d7..0x60172925`, `0x60162810..0x60162875`, `0x60162968..0x601629cd`, `0x601751ef..0x60175274` and `0x601753f7..0x6017540b`.

## AD response dispatch and acquisition order

Four cases at `0x601728d7` distinguish D1 selector `0x1003` (pulse parser) from `0x1002` (bit handler `0x6015e5e2`). B0 and B1 bypass this branch. The model requires a verified acquisition sequence later than submission. A missing, earlier or equal sequence leaves the request pending. Callback order, memory read time and `status_private` alone cannot establish acquisition order.

## Normal B0/B1 + AD response

Two tests run `0x601727ce..0x60172b0d` for type 3, selector 11 and nonzero reply bytes. Both prefixes copy the first two bytes and clear distance and pulse fields before buffer release. The lens descriptor stays unchanged. The selector comes from the first result halfword at `0x6017285d`. D1/AD with selector `0x1003` remains the pulse feedback candidate.

## D1/AD transport parameter

Five cases show D1/AD copying a timing parameter. D1/AC, B0/AD and B1/AD write zero. Three cases trace its use as a minimum delay against a synthetic clock. Four cases check edges and repeated values of the bit shared with `CAMON_AF_STOP` and `CAMOFF_AF_STOP`. [SF-007](SF-007.md#d1ad-transport-parameter) records the windows.

## Copy confirmation in the offline model

The receive gate uses accumulated status and the modeled controller register at `0x9bb00014`. The D1/AD parser requires status zero and a reply pointer. Four reported bytes can accompany zero writes, and the parser can mark the previous position valid. Identical bytes can also come from a fresh copy. The adapter must record actual writes while the active descriptor is live. At the extractor exit, register `a3` holds the number of bytes copied. The upper descriptor and destination are still accessible there.

The model defaults `response_copy_confirmed` to false. It requires a D1/AD activation [after A3 success followed by an independent stop](SF-008.md#query-timing), then a confirmed copy for that exact query. A delayed result cannot confirm a repeated query. The [interrupt and queue probes](SF-007.md#interrupts-and-software-queue) carry stale and fresh replies through the stock notification path. Successful delivery alone leaves the model pending.

## Additional offline work after SF-012

The [cross-CPU timer probe](SF-007.md#cross-cpu-timer-delivery) covers all six
remote routes through modeled interrupt delivery, including the two
[CPU2 paths](SF-007.md#irq120-registration-and-cpu2-delivery). Two pending
sources can yield two acknowledgements before the first callback. The
[event log](OPTICAL-ANALYSIS.md#timer-evidence) records these stages
separately. Physical delivery and timing remain open.

The [preset workflow](SF-010.md#preset-workflow) checks all seven selections
through synthetic calibration, A3 packet comparison, D1 replay and the modeled
display. The [two-session comparison](OPTICAL-ANALYSIS.md#compare-two-sessions)
checks repeat exposures against a fixed baseline for each preset. An
isolated run without firmware or a native engine also passed.

The [pulse separation audit](SF-010.md#pulse-separation) detects shared
pulse windows, optical disagreements and gaps in exposure records.
All 21 pairs overlap in the deliberately ambiguous synthetic fixture.
The actual separation of the seven positions on the 17 mm remains unknown.

The [timed observer log](OPTICAL-ANALYSIS.md#timed-event-log) tracks the
original deadline across retries and preserves attempts without photographs.
The [controller and exposure tests](SF-010.md#timed-exposure-replay)
agree on all 4,320 timed orderings and 432 combinations of failures and
exposure times. Actual lens timing and a justified application deadline
still require independent evidence.

The [periodic service](SF-007.md#periodic-timer-dispatch) expires the tested D1 timer on invocation 751. The scan releases the slot before dispatch. In [injected orderings](SF-007.md#expiry-and-reply-order) a late reply can still reach the D1 callback, and the original timer callback can clear a replacement's pending handle. The [controller](SF-008.md#observed-d1-timer-expiry) now closes an unfinished query on verified expiry. Physical timing and preemption remain unknown.

The [timer service](SF-007.md#timer-registration-and-exhaustion) searches 32 slots. With all occupied, the D1 caller still processes a supplied reply. [Matching cancellation](SF-007.md#timer-cancellation-and-reuse) releases a slot. Reusing the same slot repeats a handle after 128 releases. Keep a separate query ID and deadline. Physical timeout behavior remains open.

With an occupied [pending pointer](SF-007.md#submission-while-a-transfer-is-pending), a second submission reaches a diagnostic before allocation. After the pointer clears, the model can activate a replacement while the earlier callback is still queued. The [exposure report](OPTICAL-ANALYSIS.md#repeated-queries) now captures the earlier query's evidence at replacement as well as at exposure. The [sequential replay](SF-010.md#sequential-submission-replay) qualifies 12 of 36 synthetic histories with identical final reply bytes.

The [interrupt exit](SF-007.md#interrupt-exit-and-repeated-insertion) stores the same timestamp for a successful or rejected insertion at a fixed counter. Injecting an extra insertion after an earlier success can deliver the same address twice if the descriptor remains mapped. The analyzer now records repeated admissions and callbacks separately. The [timer controls](SF-007.md#transport-timer-boundary) stop before controller writes. Actual retry, cancellation and descriptor lifetime remain unknown.

In the [reply lifetime controls](SF-007.md#reply-lifetime-across-repeated-delivery) the second parser invocation reads the buffer again. Retained bytes refresh the timestamp. Substituted bytes also change the pulse. A conflicting slot write observed before exposure revokes confirmation in the model.

In the [capacity probe](SF-007.md#queue-capacity-during-callback-delivery), 30 pending entries leave space for the earlier D1 completion only. Both producers request an interrupt. The [controller](SF-008.md#observed-queue-insertion) and [exposure report](OPTICAL-ANALYSIS.md#queue-evidence) now cross-check optional insertion evidence before accepting a callback.

The [software queue](SF-007.md#two-queued-d1-completions) preserves insertion order within one ring. A second entry added during a callback remains pending at the first exit. With two independently serviced rings, an earlier parser can run last in the model. A [verified conflicting slot write](SF-008.md#observed-writes-after-completion) clears confirmation. Physical queue assignment and scheduling remain unknown.

[Repeating D1 after Live View](SF-007.md#repeating-d1-after-live-view) can advance the timestamp and report the same position after zero or four writes. The [exposure report](OPTICAL-ANALYSIS.md#repeated-queries) keeps all queries for the attempt and checks the actual copy on the selected activation.

In [18 nonconstant pulse histories](SF-005.md#consecutive-changes-of-one-pulse), the first slot returns to its starting value without a ring dispatch. The final descriptor and ring cache match the constant control. The [sampling replay](SF-010.md#sampling-between-callback-and-exposure) checks what the exposure log can detect when intermediate readings are missing.

In eight of 24 [callback order comparisons](SF-007.md#d1-and-live-view-callback-order), Live View leaves identical lens descriptors after a full or omitted D1 copy. The [exposure log](OPTICAL-ANALYSIS.md#chronological-event-log) records later slot readings separately. A conflicting reading between callback and exposure excludes that pulse from calibration.

The [D1 byte probes](SF-007.md#d1-byte-reads-and-callback-length) observe a count of four before the first read completes. Independent callback controls show how mixing one byte with a previous buffer can produce a third pulse value. A completed partial D1 transfer remains unverified. The [controller and exposure log](SF-010.md#replaying-d1-copy-evidence) can cross-check a destination snapshot and the upper count when supplied.

The [wait probes](SF-008.md#kernel-returns-and-callback-status) distinguish the kernel return from the callback status. In the modeled runs, a zero status can survive without any delivery. [Registration failures](SF-008.md#registration-failures) can also reach the second loop with a zero service result. The controller requires a copy tied to the active query.

[One lens update](SF-008.md#repeated-registration-by-one-caller) can reach eight registrations for the same caller in the model. A [registration during delivery](SF-008.md#registration-during-delivery) can remain linked when the counter reads zero. In the [display replay](SF-010.md#replaying-wait-evidence), only a full copy paired with a separate synthetic stop produces `Ready`.

[Live View and D1/AD callbacks](SF-007.md#status-callbacks-and-d1ad-query) compare the first pulse with a saved reference. An old pulse can trigger a [ring event](SF-005.md#what-can-trigger-a-ring-event) even with no reply buffer. Manual takeover needs independent evidence. [Both stop checks](SF-008.md#pointer-stored-in-the-context) follow the saved descriptor, so session loss must invalidate it.

[A3 retries](SF-006.md#a3-retries) can resubmit the same descriptor twice. [The controller](SF-008.md#a3-retry-identity) assigns a new attempt identity and preserves the deadline. The stock synchronous copy executes under emulation and can deliver a matching distance from stale data. Physical stop, lens limits, event ordering and optical validation remain open.
