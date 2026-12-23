"""Audit fixed pulse windows, held-out exposures and event coverage offline."""

from itertools import combinations

from focus_trace import IDENTITY
from snap_focus_calibration import PRESETS_MM


def baseline_windows(rows, groups):
    """Use the same effective limits as comparison and replay, even without a repeat."""
    windows = {}
    for row in rows:
        indices = row["baseline_groups"]
        tolerance = row["effective_tolerance"]
        if len(indices) != 1 or tolerance is None:
            continue
        group = groups[indices[0]]
        if group["candidate"] is None:
            continue
        nominal = group["candidate"]["nominal_pulse"]
        low, high = max(0, nominal - tolerance), min(65535, nominal + tolerance)
        preset = row["preset_mm"]
        outside = [s["shot"] for s in group["shots"] if not low <= s["pulse"] <= high]
        windows[preset] = dict(preset_mm=preset, baseline_group=indices[0],
                               low=low, high=high, baseline_outside=outside)
    return windows


def check_windows(windows):
    """Test every pair. No pulse ordering or sense of rotation is assumed."""
    overlaps = []
    checked = 0
    for left, right in combinations(windows.values(), 2):
        checked += 1
        low = max(left["low"], right["low"])
        high = min(left["high"], right["high"])
        if low <= high:
            overlaps.append(dict(presets_mm=[left["preset_mm"], right["preset_mm"]],
                                 low=low, high=high))
    missing = [preset for preset in PRESETS_MM if preset not in windows]
    disjoint = None if missing and not overlaps else not overlaps
    return dict(windows=list(windows.values()), missing_windows_mm=missing,
                pairs_checked=checked, overlaps=overlaps, all_windows_disjoint=disjoint)


def repeat_checks(rows, groups, windows):
    """Keep ambiguous groups visible without selecting a preferred one."""
    for row in rows:
        preset = row["preset_mm"]
        for index in row["repeat_groups"]:
            group = groups[index]
            issue = None
            if len(row["repeat_groups"]) != 1:
                issue = "ambiguous_repeat"
            elif "distance_mismatch" in group["blockers"]:
                issue = "distance_mismatch"
            for shot in group["shots"]:
                result = dict(repeat_group=index, preset_mm=preset, shot=shot["shot"],
                              approach=shot["approach"], optical=shot["optical"],
                              in_selected_window=None, other_matches_mm=None)
                if issue or shot["trace_issue"]:
                    result["excluded"] = issue or shot["trace_issue"]
                else:
                    pulse = shot["pulse"]
                    matches = [p for p, w in windows.items() if w["low"] <= pulse <= w["high"]]
                    result["other_matches_mm"] = [p for p in matches if p != preset]
                    if preset in windows:
                        result["in_selected_window"] = preset in matches
                yield result


def audit_presets(rows, groups):
    """Inspect held-out pulses even when an optical failure blocks the group's candidate."""
    windows = baseline_windows(rows, groups)
    checks = list(repeat_checks(rows, groups, windows))
    passed = [s for s in checks if s["optical"] == "pass"]
    return dict(
        **check_windows(windows), repeat_checks=checks,
        optical_fail_inside=[s["shot"] for s in checks if s["optical"] == "fail" and s["in_selected_window"]],
        optical_pass_outside=[s["shot"] for s in passed if s["in_selected_window"] is False],
        optical_pass_in_other_windows=[s["shot"] for s in passed if s["other_matches_mm"]],
    )


def exposure_coverage(groups, sessions, pair):
    """Reconcile both sides before filtering by optical outcome or calibration quality."""
    frames = {}
    for group in groups:
        key = tuple(group[k] for k in IDENTITY)
        if group["session"] in pair:
            index = frames.setdefault(key, {})
            for shot in group["shots"]:
                index[shot["shot"]] = group["preset_mm"]

    reports = []
    for key in sorted(frames.keys() | sessions.keys()):
        if key[-1] not in pair:
            continue
        images = frames.get(key, {})
        session = sessions.get(key)
        shots = session.shots if session else {}
        record = dict(zip(IDENTITY, key), manifest_shots=len(images), logged_shots=len(shots),
                      manifest_only=sorted(images.keys() - shots.keys()),
                      log_only=sorted(shots.keys() - images.keys()),
                      preset_mismatch=sorted(name for name in images.keys() & shots.keys()
                                             if images[name] != shots[name][0]["preset_mm"]))
        reports.append(record)
        if session is None:
            continue
        # A stale query or request does not establish a shot for the active selection.
        recorded = set()
        record["inactive_shots"] = []
        for name, (trace, issue) in shots.items():
            if issue is None:
                recorded.add(trace["request_id"])
            else:
                record["inactive_shots"].append(dict(shot=name, reason=issue))
        record["attempts_without_current_shot"] = [
            request for request in session.requests if request not in recorded]
        if session.timeline:
            roots = {request: attempt["timing"]["first_request_id"]
                     for request, attempt in session.requests.items()}
            represented = {roots[request] for request in recorded}
            record["selections_without_current_shot"] = [
                request for request, root in roots.items() if request == root and root not in represented]
    return reports
