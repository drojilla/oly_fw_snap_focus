"""Replay timed observer events through the offline controller without device I/O."""

from focus_trace import IDENTITY
from snap_focus_calibration import Calibration, preset_mask
from snap_focus_controller import SnapFocusController


def replay_session(session, lens_id, session_id, presets):
    """Return controller states at shutter events, using only events already seen."""
    controller = SnapFocusController()
    controller.observe_lens(lens_id, session_id, available=preset_mask(presets))
    # Transport-only comparison assumes drained Off and a clear switch at entry.
    controller.safety(0)
    controller.manual_clearance(session_id)
    active = target = stop = query_id = query = sample = None
    states = {}
    for event in session.timeline:
        kind, seq, now = event["event"], event["sequence"], event["tick"]
        request, source = event.get("request_id"), event.get("query_id")
        # Every row is a delivery, even a shot or an ignored completion.
        controller.observe_time(now)
        if kind == "shot":
            state = controller.state(now)
            matches = request == active and source == query_id and now not in session.afl_ticks
            states[event["shot"]] = state if matches and state != "off" else "unavailable"
        elif kind == "afl_on":
            controller.focus_takeover()
            active = target = stop = query_id = query = sample = None
        elif kind == "focus_clear":
            # A combined witness for stock cleanup and a fresh switch level.
            controller.focus_reconciled()
            controller.manual_clearance(session_id)
        elif kind == "invalidate" or (kind == "cancel" and request == active):
            controller.disable()
            active = target = stop = query_id = query = sample = None
        elif kind == "submit":
            attempt = session.requests[request]
            if attempt["timing"].get("post_cutoff_retry"):
                continue
            preset = attempt["preset_mm"]
            active = request
            stop = query_id = query = sample = None
            if preset not in presets or controller.focus_pending:
                controller.disable()
                target = None
            elif "retry_of" in event:
                target = controller.observe_a3_retry(target, seq, now=now)
            else:
                calibration, tolerance = presets[preset]
                _, target = controller.begin(preset, calibration, tolerance=tolerance, now=now,
                                             deadline=attempt["timing"]["deadline_tick"], sequence=seq)
        elif kind == "slot_write":
            # A superseded writer can still overwrite the current shared slot.
            controller.observe_slot_write(query, seq, int(event["pulse"]), now=now)
        elif request != active:
            continue
        elif kind == "a3":
            controller.complete_a3(target, int(event["status"]), seq, now=now)
        elif kind == "stop" and target is not None and stop is None:
            stop = controller.observe_stop(target, seq, now=now)
        elif kind == "activate":
            query_id, sample = source, None
            query = controller.activate_query(target, seq, now=now)
        elif query is not None and source == query_id:
            if kind == "copy":
                sample = query.response_copied(
                    seq, int(event["copied_bytes"]), int(event["pulse"]) if "pulse" in event else None,
                    upper_count=int(event["upper_count"]) if "upper_count" in event else None,
                    reply=bytes.fromhex(event["reply_hex"]) if "reply_hex" in event else None,
                )
            elif kind == "enqueue":
                controller.observe_enqueue(query, seq, int(event["status"]), now=now)
            elif kind == "timer_expire":
                controller.observe_timer_expiry(query, seq, now=now)
            elif kind == "callback":
                controller.complete_query(query, int(event["status"]), sample,
                                          now=now, stop=stop, sequence=seq)
    return states


def replay_comparison(comparison, groups, sessions):
    """Calibrate once per condition from the baseline, never from repeat shots."""
    for series in comparison["series"]:
        identity = tuple(series[key] for key in IDENTITY[:-1])
        repeat = comparison["repeat_session"]
        session = sessions.get((*identity, repeat))
        if session is None or not session.timeline:
            continue
        presets = {}
        for row in series["presets"]:
            if (len(row["baseline_groups"]) != 1 or len(row["repeat_groups"]) != 1
                    or row["effective_tolerance"] is None):
                continue
            candidate = groups[row["baseline_groups"][0]]["candidate"]
            if candidate is not None:
                preset = row["preset_mm"]
                presets[preset] = (Calibration(series["lens_id"], preset, **candidate), row["effective_tolerance"])
        if not presets:
            continue
        states = replay_session(session, series["lens_id"], repeat, presets)
        for row in series["presets"]:
            if row["preset_mm"] not in presets:
                continue
            group = groups[row["repeat_groups"][0]]
            results = []
            for shot in group["shots"]:
                state = states.get(shot["shot"], "unavailable")
                # Inline contradictions and descriptor reads can disqualify an
                # otherwise complete event stream at the exposure boundary.
                if state == "ready" and shot["trace_issue"] is not None:
                    state = "unavailable"
                results.append(dict(shot=shot["shot"], state=state, trace_issue=shot["trace_issue"]))
            row["controller_replay"] = results
