"""Offline chart comparison and evidence review for PEN-F E122 stock 3101."""

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
from math import hypot, isfinite
from pathlib import Path
from statistics import median

from focus_audit import audit_presets, exposure_coverage
from focus_replay import replay_comparison
from focus_trace import (
    COPY_DETAILS, IDENTITY, SEQUENCES, TIMER_SEQUENCES, TRACE, identity, match_exposure, number,
    preset_mm, read_events, timed_sessions,
)
from snap_focus_calibration import PRESETS_MM, Observation, effective_tolerance, qualify, valid_identity, valid_preset
from snap_focus_model import check_d1_queue, eligible_enqueues


CONDITIONS = ("preset_mm", "distance_mm", "aperture", "focus_mode")
SHOT = ("shot", "approach", "image", "reference", "optical")
COLUMNS = IDENTITY + CONDITIONS + SHOT + TRACE


def measure(path, roi):
    """Measure stored pixels without resampling or writing images."""
    from PIL import Image, ImageChops, ImageStat

    x, y, width, height = roi
    raw = path.read_bytes()
    with Image.open(BytesIO(raw), formats=("JPEG", "PNG", "TIFF", "PPM")) as image:
        if image.mode not in ("L", "RGB") or getattr(image, "n_frames", 1) != 1:
            raise ValueError("Use a single 8-bit grayscale or RGB image")
        if (min(x, y) < 0 or min(width, height) < 2
                or x + width > image.width or y + height > image.height):
            raise ValueError("ROI must be at least 2 by 2 and inside each image")
        crop = image.crop((x, y, x + width, y + height)).convert("L")
        base = crop.crop((0, 0, width - 1, height - 1))
        dx = ImageChops.difference(base, crop.crop((1, 0, width, height - 1)))
        dy = ImageChops.difference(base, crop.crop((0, 1, width - 1, height)))
        score = hypot(ImageStat.Stat(dx).rms[0], ImageStat.Stat(dy).rms[0])
        return dict(sha256=sha256(raw).hexdigest(), pixels_sha256=sha256(image.tobytes()).hexdigest(),
                    size=image.size,
                    orientation=image.getexif().get(274, 1),
                    mean_luma=ImageStat.Stat(crop).mean[0], gradient_rms=score)


def descriptor_deltas(reads, fields, end):
    """Compare readings after D1 completion up to replacement or exposure."""
    for read in reads:
        if fields["callback_seq"] < read["sequence"] < end:
            yield read["sequence"], abs(read["pulse"] - fields["pulse"])


def descriptor_comparison(reads, fields, end):
    deltas = list(descriptor_deltas(reads, fields, end))
    return dict(samples=len(deltas),
                max_abs_pulse_delta=max((delta for _, delta in deltas), default=None),
                first_mismatch_seq=next((seq for seq, delta in deltas if delta), None))


def expired_before_completion(sample, fields):
    expiry = sample.get("timer_expiry")
    callback = fields.get("callback_seq")
    return expiry is not None and (callback is None or expiry["sequence"] < callback)


def trace_issue(row, fields):
    """Check one externally correlated attempt. A blank stop means unqualified."""
    if not any(row[k] for k in TRACE):
        return "optical_only"
    if fields.get("pulse", 0) > 65535:
        raise ValueError("Pulse exceeds the unsigned 16-bit field")
    if row.get("timing", {}).get("deadline_elapsed"):
        return "deadline_elapsed"
    if expired_before_completion(row, fields):
        return "timer_expired"
    queue_issue = check_d1_queue(row.get("enqueues"), fields.get("copy_seq"), fields.get("callback_seq"))
    if queue_issue:
        return queue_issue
    if not all(row[k] for k in TRACE):
        return "incomplete_trace"
    if fields["a3_status"] or fields["query_status"]:
        return "transfer_failed"
    if fields["copied_bytes"] != 4:
        return "unconfirmed_copy"
    if not (fields["submit_seq"] < fields["a3_seq"] < fields["stop_seq"] < fields["query_seq"]
            < fields["copy_seq"] < fields["callback_seq"] < fields["shot_seq"]):
        return "unverified_order"
    reads = row.get("descriptor_reads", ())
    if any(delta for _, delta in descriptor_deltas(reads, fields, fields["shot_seq"])):
        return "descriptor_mismatch"
    writes = row.get("slot_writes", ())
    if any(delta for _, delta in descriptor_deltas(writes, fields, fields["shot_seq"])):
        return "slot_write_mismatch"
    return None


def queue_summary(enqueues, fields):
    """Count eligible attempts in one chronological snapshot."""
    attempts = eligible_enqueues(enqueues, fields.get("copy_seq"), fields.get("callback_seq"))
    accepted = [a["sequence"] for a in attempts if a["status"] == 0]
    return dict(
        accepted=len(accepted), rejected=len(attempts) - len(accepted),
        first_accepted_seq=accepted[0] if accepted else None,
        rejected_before_first_acceptance=bool(accepted and attempts[0]["status"] == 1),
        duplicate_acceptances=max(0, len(accepted) - 1),
    )


def timer_report(sample, end=None):
    """Keep observed handles separate from query identity and cancellation effects."""
    def decode(handle):
        slot = handle & 255
        return dict(handle=handle, slot=slot, generation=handle >> 8, slot_in_range=1 <= slot <= 32)

    timer = {}
    if "timer_handle" in sample:
        timer["registration"] = decode(sample["timer_handle"])
    expiry = sample.get("timer_expiry")
    if expiry is not None and (end is None or expiry["sequence"] < end):
        timer["expiry"] = dict(decode(expiry["handle"]), sequence=expiry["sequence"])
    for key in TIMER_SEQUENCES:
        sequence = sample.get(key)
        if sequence is not None and (end is None or sequence < end):
            timer[key.removeprefix("timer_")] = sequence
    for attempt in sample.get("timer_cancellations", ()):
        if end is not None and attempt["sequence"] >= end:
            continue
        entry = dict(decode(attempt["handle"]), sequence=attempt["sequence"])
        if "timer_handle" in sample:
            entry["same_handle"] = attempt["handle"] == sample["timer_handle"]
        if "expiry" in timer:
            entry["after_expiry"] = attempt["sequence"] > expiry["sequence"]
        timer.setdefault("cancellations", []).append(entry)
    return {"timer": timer} if timer else {}


def delivery_report(sample, fields):
    """Distinguish repeated admissions from later callbacks for a single query."""
    report = timer_report(sample)
    if "later_callbacks" in sample:
        report["later_callbacks"] = list(sample["later_callbacks"])
    if "enqueues" in sample:
        report["enqueues"] = list(sample["enqueues"])
        report["queue_summary"] = queue_summary(sample["enqueues"], fields)
    return report


def at_replacement(sample, end):
    """Show the preceding query's evidence just before the next activation."""
    state = dict(callback_observed=sample.get("callback_seq", end) < end)
    state.update(timer_report(sample, end))
    if sample.get("copy_seq", end) < end:
        state["copied_bytes"] = sample["copied_bytes"]
    attempts = [a for a in sample.get("enqueues", ()) if a["sequence"] < end]
    if attempts:
        state["queue_summary"] = queue_summary(attempts, sample)
    return state


def query_history_report(history, shot_seq):
    """Explain replacements without allowing old observations to qualify a shot."""
    entries = []
    for index, sample in enumerate(history):
        entry = {k: sample[k] for k in ("query_id", "query_seq", "copy_seq", "copied_bytes",
                                         "copy_issue", "callback_seq", "query_status", *COPY_DETAILS)
                 if k in sample}
        end = shot_seq
        if index + 1 < len(history):
            end = history[index + 1]["query_seq"]
            entry["superseded_seq"] = end
            entry["at_replacement"] = at_replacement(sample, end)
        entry["recorded_pulse"] = sample.get("pulse")
        entry.update(delivery_report(sample, sample))
        if "enqueues" in sample:
            issue = check_d1_queue(sample["enqueues"], sample.get("copy_seq"), sample.get("callback_seq"))
            if issue:
                entry["queue_issue"] = issue
        if "descriptor_reads" in sample:
            entry["descriptor_reads"] = list(sample["descriptor_reads"])
            if (sample.get("query_status") == 0 and sample.get("copied_bytes") == 4
                    and "pulse" in sample and "copy_issue" not in sample and "queue_issue" not in entry
                    and not expired_before_completion(sample, sample)
                    and sample["copy_seq"] < sample["callback_seq"] < end):
                entry["descriptor_comparison"] = descriptor_comparison(entry["descriptor_reads"], sample, end)
        entries.append(entry)
    return entries


def event_report(row, fields, issue):
    """Keep raw observations available even when a shot cannot contribute a pulse."""
    events = dict(request_id=row["request_id"], query_id=row["query_id"],
                  **{k: fields[k] for k in SEQUENCES if k in fields})
    if "timing" in row:
        events["timing"] = row["timing"]
    observed = any(k in row for k in ("timing", "enqueues", "later_callbacks", "descriptor_reads", "slot_writes",
                                      "timer_expiry", *TIMER_SEQUENCES))
    if observed or any(k in row for k in COPY_DETAILS):
        events.update(copied_bytes=fields.get("copied_bytes"),
                      **{k: row[k] for k in COPY_DETAILS if k in row})
    if observed:
        events["recorded_pulse"] = fields.get("pulse")
    events.update(delivery_report(row, fields))
    for key, summary in (("descriptor_reads", "descriptor_comparison"),
                         ("slot_writes", "slot_write_comparison")):
        if key in row:
            events[key] = list(row[key])
            if issue in (None, "descriptor_mismatch", "slot_write_mismatch"):
                events[summary] = descriptor_comparison(row[key], fields, fields["shot_seq"])
    if "query_history" in row:
        events["query_history"] = query_history_report(row["query_history"], fields["shot_seq"])
    return events


def summarize(group, shots, repeats, limit):
    directions = {}
    for direction in ("near", "far"):
        subset = [s for s in shots if s["approach"] == direction]
        ratios = [s["relative_detail"] for s in subset]
        pulses = [s["pulse"] for s in subset if s["trace_issue"] is None]
        directions[direction] = dict(
            shots=len(subset), median_relative_detail=median(ratios) if ratios else None,
            trace_samples=len(pulses), median_pulse=median(pulses) if pulses else None,
            pulse_range=[min(pulses), max(pulses)] if pulses else None,
        )
    near, far = (directions[k]["median_pulse"] for k in ("near", "far"))
    shift = far - near if near is not None and far is not None else None
    issues = {s["trace_issue"] for s in shots if s["trace_issue"]}
    if group["preset_mm"] is not None and group["preset_mm"] != int(group["distance_mm"]):
        issues.add("distance_mismatch")
    if any(v["shots"] < repeats for v in directions.values()):
        issues.add("insufficient_repeats")
    if any(s["optical"] != "pass" for s in shots):
        issues.add("optical_review_failed_or_pending")
    if limit is None:
        issues.add("no_deviation_limit")
    candidate = None
    if not issues:
        lens, preset = group["lens_id"], group["preset_mm"]
        samples = [Observation(lens, preset, s["approach"], s["pulse"], True) for s in shots]
        try:
            result = qualify(samples, lens, preset, repeats_per_direction=repeats,
                             max_pulse_deviation=limit)
        except ValueError as exc:
            issues.add(str(exc))
        else:
            candidate = dict(nominal_pulse=result.nominal_pulse,
                             observed_deviation=result.observed_deviation)
    return dict(**group, directions=directions, far_minus_near_pulses=shift,
                blockers=sorted(issues), candidate=candidate, shots=shots)


def flag_overlaps(intervals):
    """A second request before the exposure makes attribution ambiguous."""
    for session in intervals.values():
        latest_end, latest_shot = -1, None
        claimed = set()
        # A logged attempt shares its submission sequence across photographs.
        # Order by exposure too, independently of the manifest's row order.
        for start, end, shot in sorted(session, key=lambda item: item[:2]):
            if "events" in shot:
                request = shot["events"]["request_id"]
                if request in claimed:
                    if not shot["trace_issue"]:
                        shot["trace_issue"] = "repeated_exposure"
                        shot["pulse"] = None
                    continue
                claimed.add(request)
            if start <= latest_end:
                for item in (shot, latest_shot):
                    if not item["trace_issue"]:
                        item["trace_issue"] = "overlapping_request"
                        item["pulse"] = None
            if end > latest_end:
                latest_end, latest_shot = end, shot


def compare_preset(preset, groups, baseline, repeat, tolerance):
    """Keep the original calibration fixed when reviewing independent repeat shots."""
    blockers = []
    # Individual timed shots can still be replayed if the repeat group fails
    # qualification. Only a unique baseline may supply the row ceiling.
    candidate = groups[baseline[0]]["candidate"] if len(baseline) == 1 else None
    effective = (effective_tolerance(tolerance, candidate["observed_deviation"])
                 if tolerance is not None and candidate is not None else None)
    result = dict(preset_mm=preset, baseline_groups=baseline, repeat_groups=repeat,
                  tolerance=tolerance, effective_tolerance=effective, within_tolerance=None, blockers=blockers)
    for role, indices in (("baseline", baseline), ("repeat", repeat)):
        if not indices:
            blockers.append(f"missing_{role}")
        elif len(indices) != 1:
            blockers.append(f"ambiguous_{role}")
        elif groups[indices[0]]["candidate"] is None:
            blockers.append(f"unqualified_{role}")
    if blockers:
        return result

    original, later = groups[baseline[0]], groups[repeat[0]]
    nominal = candidate["nominal_pulse"]
    directions = {}
    for direction in ("near", "far"):
        shots = [s for s in later["shots"] if s["approach"] == direction]
        errors = [s["pulse"] - nominal for s in shots]
        directions[direction] = dict(
            median_shift=(later["directions"][direction]["median_pulse"]
                          - original["directions"][direction]["median_pulse"]),
            signed_error_range=[min(errors), max(errors)],
            outside_tolerance=None if effective is None else [
                s["shot"] for s, error in zip(shots, errors) if abs(error) > effective],
        )
    worst = max(abs(s["pulse"] - nominal) for s in later["shots"])
    result.update(baseline_pulse=nominal, nominal_shift=later["candidate"]["nominal_pulse"] - nominal,
                  directions=directions, max_absolute_error=worst,
                  within_tolerance=None if effective is None else worst <= effective)
    return result


def compare_sessions(groups, pair, tolerances):
    """Compare like conditions only, retaining the group indices for review."""
    if (not isinstance(pair, (tuple, list)) or len(pair) != 2
            or not all(valid_identity(value) for value in pair) or pair[0] == pair[1]):
        raise ValueError("Supply two distinct session IDs for comparison")
    if any(not valid_preset(preset) or type(value) is not int or not 0 <= value <= 65535
           for preset, value in tolerances.items()):
        raise ValueError("Use supported presets and unsigned 16-bit pulse tolerances")
    sessions = {group["session"] for group in groups}
    if not all(name in sessions for name in pair):
        raise ValueError("Both comparison sessions must occur in the observation file")
    keys = IDENTITY[:-1] + ("aperture", "focus_mode")
    series = defaultdict(lambda: defaultdict(list))
    for index, group in enumerate(groups):
        if group["session"] in pair:
            conditions = tuple(group[key] for key in keys)
            series[conditions][group["session"], group["preset_mm"]].append(index)
    rows = []
    for conditions, indices in series.items():
        presets = [compare_preset(preset, groups, indices[pair[0], preset], indices[pair[1], preset],
                                  tolerances.get(preset)) for preset in PRESETS_MM]
        rows.append(dict(zip(keys, conditions), presets=presets))
    return dict(baseline_session=pair[0], repeat_session=pair[1], series=rows)


def analyze(manifest, roi, *, repeats=3, limit=None, events=None, session_pair=None, tolerances=None,
            preset_audit=False):
    if preset_audit and session_pair is None:
        raise ValueError("A preset audit requires a session comparison")
    if tolerances and session_pair is None:
        raise ValueError("Pulse tolerances require a session comparison")
    if type(repeats) is not int or repeats < 2 or (
            limit is not None and (type(limit) is not int or limit < 0)):
        raise ValueError("Use at least two repeats per direction and a nonnegative pulse limit")
    raw = manifest.read_bytes()
    reader = csv.DictReader(StringIO(raw.decode("utf-8-sig"), newline=""))
    if tuple(reader.fieldnames or ()) != COLUMNS:
        raise ValueError("Use the header in optical-observations.csv")
    provenance = {}
    sessions = None
    if events is not None:
        event_bytes = events.read_bytes()
        sessions = read_events(event_bytes)
        provenance["events_sha256"] = sha256(event_bytes).hexdigest()
        attempts = timed_sessions(sessions)
        if attempts:
            provenance["timed_sessions"] = attempts
    # The event reader enforces unique submissions and query activations.
    unique_keys = ("shot",) if sessions is not None else ("shot", "request_id", "query_id")
    seen, photos, references, groups = set(), set(), {}, defaultdict(list)
    reference_distances = {}
    intervals = defaultdict(list)
    for line, row in enumerate(reader, 2):
        try:
            if None in row or None in row.values():
                raise ValueError("Wrong number of CSV fields")
            row = {k: v.strip() for k, v in row.items()}
            if not all(row[k] for k in IDENTITY + CONDITIONS + SHOT):
                raise ValueError("Missing identity, conditions or shot field")
            session = identity(row)
            if row["approach"] not in ("near", "far") or row["optical"] not in (
                    "pass", "fail", "pending"):
                raise ValueError("Invalid approach or optical review")
            preset = preset_mm(row["preset_mm"])
            if row["distance_mm"] != "inf":
                distance = number(row["distance_mm"], "distance_mm")
                if not distance:
                    raise ValueError("Distance must be positive")
                row["distance_mm"] = str(distance)
            if (preset is None) != (row["distance_mm"] == "inf"):
                raise ValueError("Infinity needs its own reference")
            aperture = float(row["aperture"])
            if not isfinite(aperture) or aperture <= 0:
                raise ValueError("Invalid aperture")
            mismatch = None
            if sessions is not None:
                mismatch = match_exposure(sessions.get(session), row, preset)
            for key in unique_keys:
                if not row[key]:
                    continue
                tag = (session, key, row[key])
                if tag in seen:
                    raise ValueError(f"Duplicate {key} in session")
                seen.add(tag)
            fields = {k: number(row[k], k) for k in TRACE[2:] if row[k]}
            issue = mismatch or trace_issue(row, fields)
            path = manifest.parent / row["reference"]
            if path not in references:
                references[path] = measure(path, roi)
            ref = references[path]
            distance = reference_distances.setdefault(ref["pixels_sha256"], row["distance_mm"])
            if distance != row["distance_mm"]:
                raise ValueError("Each measured distance needs a separate reference image")
            frame = measure(manifest.parent / row["image"], roi)
            if frame["pixels_sha256"] in photos:
                raise ValueError("A test image cannot count as two observations")
            photos.add(frame["pixels_sha256"])
            if any(frame[k] != ref[k] for k in ("size", "orientation")):
                raise ValueError("Reference and test framing metadata differ")
            if ref["gradient_rms"] == 0:
                raise ValueError("Reference ROI has no measurable detail")
            group = session + (preset, row["distance_mm"], aperture, row["focus_mode"], ref["sha256"])
            shot = dict(
                shot=row["shot"], approach=row["approach"], optical=row["optical"],
                frame=frame, relative_detail=frame["gradient_rms"] / ref["gradient_rms"],
                trace_issue=issue, pulse=None if issue else fields["pulse"],
            )
            if sessions is not None and mismatch != "missing_shot_event":
                shot["events"] = event_report(row, fields, issue)
            groups[group].append(shot)
            # Even an incomplete trace can place a competing request before exposure.
            observed = [fields[k] for k in SEQUENCES if k in fields]
            if observed:
                intervals[session].append((min(observed), max(observed), shot))
        except (ValueError, OSError) as exc:
            raise ValueError(f"Row {line} — {exc}") from exc
    if not groups:
        raise ValueError("No observations supplied")
    if photos.intersection(ref["pixels_sha256"] for ref in references.values()):
        raise ValueError("A reference image cannot also be a test shot")
    flag_overlaps(intervals)
    keys = IDENTITY + CONDITIONS + ("reference_sha256",)
    result = dict(csv_sha256=sha256(raw).hexdigest(), **provenance, roi=roi, repeats_per_direction=repeats,
                  max_pulse_deviation=limit, references=list(references.values()),
                  groups=[summarize(dict(zip(keys, key)), shots, repeats, limit)
                          for key, shots in groups.items()])
    if session_pair is not None:
        result["session_comparison"] = compare_sessions(result["groups"], session_pair, tolerances or {})
        if preset_audit:
            for series in result["session_comparison"]["series"]:
                series["preset_audit"] = audit_presets(series["presets"], result["groups"])
            if sessions is not None:
                result["session_comparison"]["exposure_coverage"] = exposure_coverage(
                    result["groups"], sessions, session_pair)
        if sessions is not None:
            replay_comparison(result["session_comparison"], result["groups"], sessions)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--events", type=Path, help="Cross-check exposures against a focus-events.csv log")
    parser.add_argument("--roi", nargs=4, type=int, required=True, metavar=("X", "Y", "W", "H"))
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--max-pulse-deviation", type=int)
    parser.add_argument("--compare-sessions", nargs=2, metavar=("BASELINE", "REPEAT"),
                        help="Measure the repeat shots against the baseline session's candidates")
    parser.add_argument("--pulse-tolerance", nargs=2, action="append", metavar=("PRESET_MM", "PULSES"),
                        help="Cap by baseline deviation, then allow at least one pulse. Use inf for infinity.")
    parser.add_argument("--audit-presets", action="store_true",
                        help="Check pulse windows, optical disagreements and log coverage across presets")
    args = parser.parse_args()
    try:
        tolerances = {}
        for token, value in args.pulse_tolerance or ():
            preset = preset_mm(token)
            if preset in tolerances:
                raise ValueError("Only one pulse tolerance is allowed per preset")
            tolerances[preset] = number(value, "Pulse tolerance")
        result = analyze(args.manifest, args.roi, repeats=args.repeats, preset_audit=args.audit_presets,
                         limit=args.max_pulse_deviation, events=args.events,
                         session_pair=args.compare_sessions, tolerances=tolerances)
    except (ValueError, OSError, ImportError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
