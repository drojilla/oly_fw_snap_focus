# Optical measurements for PEN-F E122 build 3101

Use the [CSV template](optical-observations.csv) and [analyzer](analyze_focus_measurements.py) for the [stock optical baseline](SF-012.md#1-optical-baseline-with-stock-equipment). A series of photographs alone can show differences between approach directions. A candidate pulse position also needs independently verified transport evidence. The tool reads local files and writes a JSON report to standard output. It has no camera interface.

## Prepare a series

From the repository root, copy the empty template to a new file under the ignored `photos/` directory. Keep images, observations and reports local.

```sh
mkdir -p photos
cp -n research/penf_snap_focus/optical-observations.csv photos/series.csv
```

Add one row per exposure. Keep the header and all columns, including trailing empty fields. Use UTF-8. The [synthetic tests](test_focus_measurements.py) include a complete example.

| Columns | Values |
| --- | --- |
| `source`, `body`, `build` | `observed` or `synthetic`, then `E122` and `3101`. The operator supplies these identifiers. The analyzer cannot authenticate the camera. |
| `lens_id`, `lens_firmware`, `session` | A stable alias for one lens, its firmware version and a new session ID after each reconnection. |
| `preset_mm`, `distance_mm` | Requested preset and independently measured distance from the sensor plane in millimetres. Finite presets are 300, 500, 1000, 2000, 3000 and 5000. Use `inf` in both columns for infinity and supply a separate reference. |
| `aperture`, `focus_mode` | Numeric f-number such as `1.8` and the focus mode used. |
| `shot`, `approach` | A unique exposure ID in the session and `near` or `far` for the starting side of the approach. |
| `image`, `reference` | Paths relative to the CSV file. Use the same independently focused reference throughout a comparison. |
| `optical` | Record the human review as `pass`, `fail` or `pending`. |
| `request_id` through `pulse` | Leave all 13 fields blank for a purely optical series or when supplying a [separate event log](#chronological-event-log). Inline values can also be cross-checked against the log. |

Use single-frame 8-bit RGB or grayscale JPEG, PNG, TIFF or PPM/PGM files. Match framing, illumination, exposure, processing and aperture. The analyzer checks dimensions and EXIF orientation against the reference. Check alignment visually. Repeated test pixels, test images reused as references and identical reference pixels attributed to different distances are rejected even if the file metadata differs.

## Compare the chart

The analysis requires Python with Pillow. The offline checks used Pillow 11.1.0. Choose one region covering the same fine detail in every image. `--roi` takes the left and top offsets, width and height in stored pixels before EXIF rotation. The origin is the upper left. Both dimensions must be at least two pixels. Replace the example coordinates for your framing.

```sh
python3 -B research/penf_snap_focus/analyze_focus_measurements.py photos/series.csv \
  --roi 400 300 240 180 --repeats 3 > photos/report.json
```

The report records SHA-256 hashes for the CSV and images. Each group shares the source, body, build, lens, lens firmware, session, preset, measured distance, aperture, focus mode and reference file hash. Infinity appears as JSON `null` in `preset_mm`.

- `relative_detail` divides the test gradient by the reference gradient. For each pixel with a right and lower neighbour, compute the two forward differences in 8-bit luma. The score is the square root of the mean sum of their squares. A flat reference region is rejected.
- `directions` lists the number of shots, median relative detail and any usable pulse statistics for each side. Check `mean_luma` and review each image. Noise, sharpening, alignment and exposure affect this metric. There is no automatic optical pass threshold.
- `far_minus_near_pulses` is the difference of the two pulse medians when both exist. Inspect `blockers` before using any result. An optical baseline normally includes `optical_only` and `no_deviation_limit` and leaves `candidate` empty.

## Optional transport evidence

Enter a trace only when the final attempt, stop, query, actual reply copy and exposure have been correlated independently. For inline traces without an event log, record unique `request_id` and `query_id` values for the session. Use nonnegative decimal integers for the other trace columns and a single ordered sequence for the session.

1. Require `submit_seq < a3_seq < stop_seq`. A successful A3 completion must precede the independently qualified stop. An idle observation at or before completion cannot confirm the new movement. The [AF stop switch](SF-007.md#af-stop-switch-and-motion-completion) cannot supply this qualification.
2. The stop strictly precedes `query_seq` (D1/AD activation), followed strictly by `copy_seq`, `callback_seq` and `shot_seq`. A competing request at or before exposure makes attribution ambiguous. Even a partial trace can reveal overlap across presets. Unrecorded events cannot be detected.
3. `a3_status` and `query_status` must both be zero. Enter the actual byte count in `copied_bytes`. Only a verified four-byte copy qualifies. Reported length alone can be misleading. Enter the observed unsigned 16-bit D1/AD value in `pulse`.

A candidate requires every shot to pass optical review and trace checks, matching preset and distance, and enough repeats from each side (default three, minimum two). Supply `--max-pulse-deviation` only with an independently justified limit in pulses. There is no default. The [calibration model](snap_focus_calibration.py) rounds the pooled median and checks the largest absolute deviation against this limit. A synthetic candidate is a test result. No result changes camera calibration or establishes a physical stop signal.

## Compare two sessions

Use one manifest for both sessions and assign a new session ID after each
reconnection or restart. Keep the same lens alias and firmware when testing
repeatability. Identify the reason for the new session in the observation
notes. The analyzer cannot verify a physical remount or restart.

The following command illustrates the option names with **synthetic**
session labels and limits. Select the ROI and justify the limits independently
before interpreting real measurements.

```sh
python3 -B research/penf_snap_focus/analyze_focus_measurements.py photos/series.csv \
  --events photos/events.csv --roi 400 300 240 180 --repeats 3 \
  --max-pulse-deviation 2 --compare-sessions first repeat \
  --pulse-tolerance 2000 3 --pulse-tolerance inf 1
```

The first ID supplies the baseline. Both IDs must occur in the manifest
and must differ. Omit `--events` for inline evidence. Without
`--compare-sessions` the report keeps its original structure.

`session_comparison.series` separates source, body, build, lens, lens
firmware, aperture and focus mode. A different lens, a firmware change or a
change from synthetic to observed data cannot supply a matching repeat.
Every series lists all seven presets, including infinity. The arrays
`baseline_groups` and `repeat_groups` contain zero-based indices into
`groups`. Each side needs exactly one qualified group for that preset.
Missing, ambiguous or unqualified groups block the comparison. Review the
original group blockers and references. No shots from other groups fill a gap.

The baseline nominal pulse stays fixed. The repeat candidate is useful for
measuring the shift but cannot recenter the comparison.

| Field | Interpretation |
| --- | --- |
| `nominal_shift` | Repeat nominal pulse minus baseline nominal pulse |
| `directions.near.median_shift` and `directions.far.median_shift` | Repeat median minus baseline median for that direction |
| `signed_error_range` | Minimum and maximum repeat pulse minus the fixed baseline nominal, by direction |
| `max_absolute_error` | Largest absolute difference across all repeat shots |
| `tolerance` | Requested pulse limit for this preset |
| `effective_tolerance` | Smaller of the requested limit and the qualified baseline deviation, with a [one-pulse minimum](SF-009.md#calibration) |
| `outside_tolerance` | Repeat exposure IDs beyond the effective limit, by direction |
| `within_tolerance` | True only if every repeat shot is within the inclusive effective limit |

Use `--pulse-tolerance` once per preset under review. Values are unsigned
16-bit pulse counts. A zero request or zero deviation allows one pulse. An omitted tolerance
leaves the effective limit, verdict and outlier lists null. The independent within-group
criterion `--max-pulse-deviation` never supplies a tolerance. A blocked
comparison has a null verdict and no error statistics. All results are
measurements for review and cannot enable a preset or establish optical safety.

## Check pulse separation and missing exposures

A repeat shot can fall inside the selected preset's tolerance and also
match another preset. Add `--audit-presets` to the [session comparison](#compare-two-sessions)
to check this separately. The following example uses synthetic limits.
Replace them with independently justified values for any real review.

```sh
python3 -B research/penf_snap_focus/analyze_focus_measurements.py photos/series.csv \
  --events photos/events.csv --roi 400 300 240 180 --repeats 3 \
  --max-pulse-deviation 2 --compare-sessions first repeat --audit-presets \
  --pulse-tolerance 300 1 --pulse-tolerance 500 1 --pulse-tolerance 1000 1 \
  --pulse-tolerance 2000 1 --pulse-tolerance 3000 1 --pulse-tolerance 5000 1 \
  --pulse-tolerance inf 1
```

Each `session_comparison.series` entry gains a `preset_audit`. The
[audit](focus_audit.py) uses the same effective tolerance as comparison
and timed replay. Each inclusive window extends that many pulses either
side of the qualified baseline nominal pulse, clipped to 0 through 65535.
Clipping describes the range of observable samples. For [SD and BIN
profiles](calibration_loading/README.md#prepare-an-sd-profile-offline),
the entire window with the one-pulse minimum must fit before clipping
or applying a tighter request. Leave an ineligible preset unavailable.
`baseline_outside` lists baseline shots outside this window.
Repeat observations never change it. Overlaps flag ambiguous positions for
review. Only the selected row determines `in_selected_window` and Ready.

- `pairs_checked` reaches 21 for seven windows. Every pair is checked,
  including infinity and nonadjacent distances. An intersection of even
  one integer pulse appears in `overlaps` with its inclusive limits.
- `all_windows_disjoint` is false for any overlap, true for seven disjoint
  windows and null when missing windows prevent a conclusion. Inspect
  `missing_windows_mm` and the original group blockers. In lists of
  millimetre values, JSON `null` denotes infinity.
- `repeat_checks` retains each repeat shot with its group index, direction
  and optical review. An ambiguous group, wrong measured distance or
  unusable trace has an `excluded` reason. A missing selected window leaves
  `in_selected_window` null. `other_matches_mm` lists matches among the
  available alternatives only.

| Review list | Question to investigate |
| --- | --- |
| `optical_fail_inside` | Which shots failed optical review despite falling inside the selected pulse window? |
| `optical_pass_outside` | Which optically accepted shots fell outside the selected window? |
| `optical_pass_in_other_windows` | Which optically accepted shots also matched at least one other distance? |

An individual shot with a usable trace can reveal a discrepancy even when
its group cannot qualify. Pending reviews stay out of all three lists.
This check makes no assumption about the direction of motor travel or
the relationship between pulse count and distance. A shared pulse alone
cannot identify a physical position. The audit never changes qualification,
the original comparison verdict or controller state.

### Reconcile the manifest and event log

With `--events`, inspect `session_comparison.exposure_coverage` for both
sessions. The log lacks aperture and focus mode, so coverage uses the
full session identity across all optical groups. Separate body, build,
source, lens or lens firmware values cannot fill gaps in each other.

1. Compare `manifest_only`, `log_only` and `preset_mismatch`. Equal counts
   can still hide a missing photograph and a different missing event.
2. Check `inactive_shots` for exposures attributed to a cancelled,
   superseded or invalidated request or to an old query.
3. Review `attempts_without_current_shot` for each logged session. A
   [timed log](#timed-event-log) also lists `selections_without_current_shot`
   by the first request ID of each retry chain. An exposure on the retry
   counts for the selection while the original attempt remains visible.

Here a current shot means only that its request and query were current
at exposure. A late shot still counts as logged. Check its timing, trace
and optical result separately. A gap can also be deliberate, such as a
cancelled selection. An event omitted from both files cannot be detected.

## Timed event log

The [timed template](focus-timed-events.csv) adds an independent clock to
the [chronological log](#chronological-event-log). Use it when the application
deadline and event times are available. The [synthetic example](synthetic-timed-events.csv)
can be reviewed with the standard library alone. From the repository root run

```sh
python3 -B -S research/penf_snap_focus/focus_trace.py research/penf_snap_focus/synthetic-timed-events.csv
```

In the example, `attempt-1` starts at tick 40. Its retry begins at tick 43
and keeps the original deadline of 50. A late success is attributed to the
first attempt. The retry's callback arrives at 49. The exposure at 50 is
already late. A third, separate request is cancelled without a photograph.
These numbers are synthetic ticks with no assumed physical duration.

| Additional column | How to record it |
| --- | --- |
| `tick` | On every event, supply a nonnegative decimal integer from one monotonic observer clock per session. Ties are allowed. Use `sequence` for strict ordering. Extend wrapping counters before import. |
| `deadline_tick` | On each new `submit`, supply its exclusive deadline on the same clock, strictly after `tick`. Leave blank on retries and other events. |
| `retry_of` | Only for a verified A3 resubmission. Use a fresh `request_id` and name the preceding attempt in this transfer, even if Snap has withdrawn. It must have the same preset, no terminal A3 result and no other direct retry. |

Use the initial deadline for the entire retry chain. A new D1 activation
does not reset it. A retry already past the deadline can be recorded for
review and cannot revive confirmation. Neither a sequence number nor a D1
timer handle determines the deadline. The older log formats remain usable
for ordering checks when timing evidence is missing.

The standalone command reports the input hash and `timed_sessions`. Each
attempt records the original request, submission times, first terminal A3
status if seen, query IDs and exposures during its active interval. The
cutoff is the next retry, replacement, cancellation, invalidation or last
recorded event. `deadline_elapsed` describes that cutoff. An end of log
cannot establish the outcome of an outstanding request. `late_shots`
contains only exposures at or beyond the deadline while the attempt was
active. Later events attributed to that request contribute to
`post_cutoff_events` and cannot repair it.

Stock may retry after `afl_on`, `invalidate`, `cancel`, replacement or an
initial submission while a focus conflict was pending. Record that retry
even after `focus_clear`. It counts as a post-cutoff event on the named
parent. The retry has its own row with `cutoff=post_cutoff_retry` at
submission. Its descendants inherit the first deadline and remain inactive.
An exposure on that branch is unavailable in replay. A separate current
selection retains its own deadline and observations. A directly observed
shared-slot write can still contradict its evidence.

The [measurement analyzer](analyze_focus_measurements.py) accepts the same
timed file with `--events`. Its `timed_sessions` summary includes attempts
without photographs. A shot's own `events.timing` freezes its clock at
exposure. A later cutoff cannot disqualify an earlier shot. Late exposures
keep their optical measurements and recorded pulses for review while their
pulses are excluded from calibration.

### Replay against a baseline

With a timed log, [two-session comparison](#compare-two-sessions) also
produces `controller_replay` for presets with an explicit tolerance, a
unique qualified baseline and one repeat group. The [replay](focus_replay.py)
uses the original calibration and processes repeat events in observer order.
Replay and repeatability statistics share the same effective tolerance.
For example, a baseline of 100 pulses with an observed deviation of 1
and a requested tolerance of 4 admits 99 through 101. A repeat at 103
appears in `outside_tolerance`, yields `out_of_tolerance` in replay and
sets `in_selected_window` to false. With a perfectly constant baseline
of 100, 99 and 101 still pass while the recorded deviation remains zero.
The controller can still explain individual failures when a repeat group
cannot qualify and the group verdict is null.
Missing or contradictory trace evidence cannot produce `ready`. Each
state describes the controller model at the shutter event. Review optical
results independently. The model cannot authenticate the input, prove a
motion stop or issue a command to a camera.

## Chronological event log

Use the optional [event template](focus-events.csv) when an independently correlated trace is available. The [reader](focus_trace.py) follows attempts even when they produce no photograph. For example, a 3 m submission between confirmation of a 2 m request and the shutter event invalidates attribution to the earlier request. A row per photograph alone can miss this replacement.

Copy the template into the ignored `photos/` directory and fill it with local observations. The command below uses the same example region as above.

```sh
cp -n research/penf_snap_focus/focus-events.csv photos/events.csv
python3 -B research/penf_snap_focus/analyze_focus_measurements.py photos/series.csv \
  --events photos/events.csv --roi 400 300 240 180 --repeats 3 > photos/report.json
```

Every event needs the same six identity fields as its series, an increasing nonnegative integer `sequence` within that session and an `event` name. Sessions may interleave. Use one observer-defined sequence across both the lens and shutter events. The following names belong to this offline CSV format. No stock event numbers are assigned to them.

| Event | Additional fields | Meaning |
| --- | --- | --- |
| `submit` | `request_id`, `preset_mm` | Begin a new attempt. Assign a unique ID to every retry even when the descriptor and preset repeat. |
| `a3` | `request_id`, `status` | Record the first terminal A3 result. |
| `stop` | `request_id` | Record the first independently qualified stop after successful A3 completion. The reader retains an early observation for diagnosis until a later eligible stop replaces it. A signal, zero return or empty counter alone cannot prove this event. |
| `activate` | `request_id`, `query_id`, optional `timer_handle` | Activate a D1/AD query with a new session-unique ID. This replaces any previous query for the attempt. Include the registration result only when independently observed. |
| `timer_cancel` | `request_id`, `query_id`, `timer_handle` | Record the argument of a D1 timer cancellation call. Leave the A3 attempt active. |
| `timer_expire` | `request_id`, `query_id`, `timer_handle` | Record a verified expiry of this query's active timer during the periodic scan. The event closes an unfinished query. |
| `timer_publish` | `request_id`, `query_id` | Record an independently attributed callback and argument written to the remote timer ring. |
| `timer_ack` | `request_id`, `query_id` | Record a remote interrupt acknowledgement only if the request can be independently attributed to this query. |
| `timer_dispatch` | `request_id`, `query_id` | Record entry to the timer callback under its original query ID. This is separate from the D1 reply callback. |
| `copy` | `request_id`, `query_id`, `copied_bytes`, optional `pulse`, `upper_count`, `reply_hex` | Record the actual copy once. Qualification requires four verified writes and an explicit or decoded pulse. |
| `enqueue` | `request_id`, `query_id`, `status` | Optional D1 queue producer result. Zero means accepted and one means full. Use a separate row for each independently observed attempt. |
| `callback` | `request_id`, `query_id`, `status` | Record the first terminal D1/AD result. |
| `descriptor` | `request_id`, `query_id`, `pulse` | Optional reading of the first pulse slot at lens descriptor offset `+0x26`. Use the IDs of the query under review. Multiple readings are allowed. |
| `slot_write` | `request_id`, `query_id`, `pulse` | Direct observation of a D1 write to that shared slot. Use the IDs of the writer, which may be an earlier query. |
| `cancel` | `request_id` | Cancel only that attempt. A delayed cancellation of an earlier request leaves the replacement active. |
| `invalidate` | None | Clear the active request on a verified interruption such as manual takeover. Use a new session ID after lens loss. |
| `shot` | `request_id`, `query_id`, `shot` | Identify the claimed attempt, query and exposure. Evidence is frozen at this event. |

Leave unused fields empty. Use decimal integers for statuses, copy lengths and pulses. The first terminal result stays in force even if later callbacks disagree. Duplicate submissions for one ID, reused query IDs, cross-request query references, duplicate copies, duplicate shot events and unordered sequences fail validation. An event log cannot authenticate its own identities, detect omitted events or establish the physical meaning of a stop.

Several distinct photographs can reference the same logged A3 attempt or
query. Each needs its own shot ID and image. Only the earliest matching
photograph in event order can contribute a pulse for that attempt. Later
photographs keep their optical measurements and event snapshots. They
cannot count as independent repetitions, even if the manifest lists them
first. A specific trace failure such as `superseded_query` takes precedence.

The [D1/AD controls](SF-007.md#d1-byte-reads-and-callback-length) distinguish the number of bytes written from two optional observations. The measurement reader accepts the headers ending in `shot`, `reply_hex`, `timer_handle` or `retry_of`. The two fields below apply only to `copy` events.

- `upper_count` is the 16-bit count at upper descriptor offset `+0x18`. Leave it blank if unknown. The value in the modeled length register at `0x9bb0003c` is a separate observation. Never substitute either for `copied_bytes`.
- `reply_hex` captures the four destination bytes at copy completion in memory order. Use exactly eight hexadecimal digits without spaces or a prefix. For instance, `7d024883` gives 637 pulses from `7d 02` in little-endian order. The analyzer can derive a missing pulse from this snapshot only with four confirmed writes. If a separate pulse is available, supply it as a cross-check. Record the bytes only when they belong to the same live query.

[Live View can overwrite the first pulse slot](SF-007.md#d1-and-live-view-callback-order). Use `copy` only for observations at the D1 destination. Use a separate `descriptor` row for each slot reading. The report lists these readings in `events.descriptor_reads` alongside the D1 value in `events.recorded_pulse` when available. That value is for review. Only the shot's top-level `pulse` contributes to the statistics.

The analyzer compares readings taken strictly after the D1 callback and before exposure with the verified D1 copy. Any discrepancy in this interval excludes the shot from pulse statistics, even if a later read matches. Earlier readings remain available for review. Readings after exposure cannot change the shot. A matching descriptor cannot supply missing copy evidence or prove that motion stopped.

When descriptor readings are present and the trace permits a comparison, `events.descriptor_comparison` reports the number of readings in the interval (`samples`), their greatest absolute difference from the D1 pulse (`max_abs_pulse_delta`) and the first conflicting sequence number (`first_mismatch_seq`). With no readings in the interval the maximum is `null`. A maximum of zero means only that every compared value agreed. The [sampling replay](SF-010.md#sampling-between-callback-and-exposure) shows how a change can disappear between two readings.

With `--events`, the report includes `events_sha256` and the correlated sequence numbers under each matched shot's `events` field. A missing shot never falls back to inline evidence. These issues block a candidate while preserving the optical measurements.

| Blocker | Interpretation |
| --- | --- |
| `missing_shot_event` | No matching session and shot in the event file. |
| `trace_conflict` or `trace_preset_mismatch` | An inline field disagrees with the event snapshot or the submitted preset differs from the photographed preset. |
| `unverified_order` | The trace violates the strict submission, ACK, stop, activation, copy, callback and exposure order, or the recorded queue insertions fall outside the copy-to-callback interval. |
| `repeated_exposure` | Another manifest photograph claimed this attempt earlier in the event log. Record a fresh A3 attempt for each independent repetition. |
| `superseded_request` or `superseded_query` | Another attempt or query had replaced the claimed one by exposure time. |
| `invalidated_request` | The request was cancelled or the session was interrupted before exposure. |
| `unconfirmed_copy` | The actual copy count differs from four, even if the buffer contains a matching pulse. |
| `queue_full` | All recorded insertions after the copy failed because the ring was full. No callback was recorded before exposure. |
| `queue_conflict` | The log includes a callback but only rejected insertions between its copy and callback. |
| `timer_expired` | The selected query's timer expired before the first reply callback or while no callback had been observed. The reply cannot qualify this shot. |
| `deadline_elapsed` | The timed exposure was at or after the original A3 deadline, even if an earlier callback was successful. |
| `upper_count_mismatch` | A supplied upper count disagrees with four verified writes. |
| `pulse_mismatch` | The recorded pulse differs from the first two bytes of the captured reply. |
| `descriptor_mismatch` | After the callback and before exposure, the first slot differed from the copied D1 pulse. The cause remains unknown. |
| `slot_write_mismatch` | A verified write to the same first slot after the selected callback and before exposure supplied a different pulse. |
| `incomplete_trace` | Evidence such as a pulse, stop or callback was missing at exposure. A later result cannot fill the gap. |

### Timer evidence

Use unsigned decimal values from 0 to 65535 for `timer_handle`. A blank activation field means the registration result was unavailable. Record an observed zero explicitly. In the [full table control](SF-007.md#timer-registration-and-exhaustion) the service returns zero and the caller bypasses cancellation.

The optional `events.timer.registration` and `events.timer.cancellations` retain the raw handles. The report splits the low byte into `slot` and the high byte into `generation`. The `slot_in_range` flag tests only whether the slot is 1 through 32. For each cancellation observed before exposure, the report includes its sequence and, if a registration was observed, `same_handle`. This compares the two raw values. Verifying release requires separate table evidence.

For example, registration 513 and cancellation 257 both select slot 1 with different generations. The [reuse controls](SF-007.md#timer-cancellation-and-reuse) show why the query ID remains necessary even when both handles match. A cancellation call supplies no copy, callback or independent stop evidence. A superseded query's `at_replacement` snapshot includes only timer observations available by that activation.

Use `timer_expire` only with independent evidence that the periodic scan expired this activation. The handle must select slot 1 through 32 and agree with any recorded registration. Only one expiry is allowed per query. Do not infer this event from elapsed wall time, a cancellation diagnostic, an empty slot or the later dispatch. The [expiry probe](SF-007.md#expiry-and-reply-order) shows that the same handle can reach cancellation after the scan has already released its entry.

The report stores the expiry under `events.timer.expiry` and the first observed timer callback under `dispatch_seq`. When an expiry is known, each cancellation also records `after_expiry`. The offline model excludes a reply when its query expired before the first terminal reply callback. The raw copy and callback remain available for review. A later expiry cannot change a completed result. Dispatch alone has no effect on qualification. A timer callback can belong to a superseded query even if another query is active at delivery.

The [cross-CPU controls](SF-007.md#cross-cpu-timer-delivery) distinguish publication
(`publish_seq`), acknowledgement (`ack_seq`) and callback entry (`dispatch_seq`).
Record only observed stages. Their first observations must follow this order
for one timer, with expiry first if recorded. Local delivery can omit both
remote stages. Neither a route mask nor a transport pointer uniquely identifies
an activation. The [paired-source controls](SF-007.md#two-pending-interrupt-sources)
can acknowledge two sources before reaching a single callback. Preserve
the processor indices and ring evidence alongside
the trace. Leave a stage blank if attribution is uncertain. An acknowledgement
can occur with an empty ring. None of these three stages supplies expiry,
an independent motion stop or a D1 reply.

### Queue evidence

Use `enqueue` only when the producer result is directly associated with this D1 query. The [software interrupt request](SF-007.md#interrupt-request-after-a-full-queue) also occurs when insertion fails. The callback has its own status. Leave this event out if the producer result is unknown.

When supplied, `events.enqueues` lists each sequence and status at exposure. At least one successful insertion must follow the copy and precede the terminal callback. An accepted entry without a callback still leaves an incomplete trace. An insertion outside that interval cannot qualify the sample. If none falls inside, the report indicates `unverified_order`. The query history keeps the earlier attempts and any queue issue with their original query IDs.

`events.queue_summary` counts `accepted` and `rejected` attempts strictly after the copy and before the first callback, or through exposure when the callback is missing. Without a recorded copy both counts are zero. `first_accepted_seq` is null if no eligible attempt succeeded. `rejected_before_first_acceptance` requires a rejection followed by the first acceptance. `duplicate_acceptances` counts additional successes for the same query. For example, statuses 1, 1, 0 indicate one acceptance after two rejections. Statuses 0, 1, 0 indicate two acceptances.

Record each observed callback separately. The first callback fixes the terminal status. Subsequent observations before exposure appear in `events.later_callbacks` with their sequences and statuses. The same fields appear in the relevant query history entry. Repeated insertions and callbacks provide no extra pulse samples. The [repeat insertion controls](SF-007.md#interrupt-exit-and-repeated-insertion) illustrate why an address alone is insufficient to identify a new transfer.

When a repeated callback also writes the first lens slot, record a separate `slot_write` if observed. The [reply lifetime controls](SF-007.md#reply-lifetime-across-repeated-delivery) show that the parser can update its timestamp without another receive interrupt. Keep the original `copy` record. A conflicting write before exposure excludes the sample even when both callback statuses are zero.

### Repeated queries

When one A3 attempt has multiple D1 activations before exposure, the report adds `events.query_history` in activation order. Each entry contains the query ID, activation sequence, available copy and callback evidence and any separately recorded first-slot readings. The next activation sets `superseded_seq` on its predecessor. Assign a new query ID on each activation, even when both the destination and pulse repeat. A new A3 submission needs a new request ID.

Each superseded entry includes `at_replacement`, a snapshot immediately before the next activation. `callback_observed` records whether a terminal callback had arrived by then, regardless of status. `copied_bytes` appears only if a copy observation was already available, including a recorded zero. `queue_summary` appears only if the log already contained a producer observation. Its counts use the same copy and callback limits as the [queue evidence](#queue-evidence), with the next activation as an additional cutoff.

For example, an accepted insertion with `callback_observed` false and a later `callback_seq` in the same history entry means that delivery followed replacement. The later observation stays with its original query. The [submission checks](SF-007.md#submission-while-a-transfer-is-pending) also show why an attempted submission alone cannot supply an `activate` event.

For a complete successful query, the history compares readings strictly between its callback and the next activation or exposure, whichever comes first. A late callback or reading for an older query stays with its original ID. Evidence after exposure is absent from the snapshot. The history is diagnostic. Only the latest query can supply a shot's pulse, and the shot must identify that query. Its copy must qualify independently.

For example, the [D1 recheck probe](SF-007.md#repeating-d1-after-live-view) starts with 102 pulses. Live View can then supply 101 before another D1 callback reports 102 with zero bytes copied. The report retains the earlier discrepancy and marks the second sample `unconfirmed_copy`. No pulse from the first activation fills the gap. A claim against the earlier query instead yields `superseded_query`.

### Shared slot writes

Use `slot_write` only when the source query and the write to the same lens descriptor are independently established. The [parser write](SF-007.md#first-slot-write-boundary) is separate from the four-byte transport copy. A callback notification alone cannot establish either observation. For a read without evidence of the writer use `descriptor`.

The report includes `events.slot_writes` from the selected activation through exposure, with each writer's request and query IDs. These writes can cross request boundaries within the same session. Use a distinct session for a different lens connection. When the trace permits a comparison, `slot_write_comparison` counts only writes strictly after the selected callback and before the shot. It reports the largest absolute difference and first mismatch sequence. A later matching write cannot undo an earlier discrepancy.

For example, the replacement query copies 102 and succeeds. The old query then writes 101 before the shot. The earlier callback alone leaves the replacement evidence intact. Logging the verified 101 write excludes the pulse from calibration and preserves both the writer and the replacement copy for review.

## Reproduce the offline tests

```sh
(cd research/penf_snap_focus && python3 -B -m unittest -v \
  test_focus_trace test_focus_timing test_focus_measurements test_focus_workflow)
```

The [event tests](test_focus_trace.py) and [timing tests](test_focus_timing.py) use the Python standard library. The [image tests](test_focus_measurements.py) and optical [workflow](test_focus_workflow.py) generate temporary charts with known contrast and synthetic event sequences. Only tests that read images require Pillow. No camera photographs are included.
