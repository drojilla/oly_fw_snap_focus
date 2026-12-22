"""Reconstruct per-exposure evidence from a local, externally correlated event log."""

import argparse
from bisect import bisect_right
import csv
from dataclasses import dataclass, field
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

from snap_focus_calibration import PRESETS_MM
from snap_focus_model import check_d1_copy


IDENTITY = ("source", "body", "build", "lens_id", "lens_firmware", "session")
SEQUENCES = ("submit_seq", "a3_seq", "stop_seq", "query_seq", "copy_seq", "callback_seq", "shot_seq")
TRACE = ("request_id", "query_id", *SEQUENCES, "a3_status", "query_status", "copied_bytes", "pulse")
PAYLOAD = ("request_id", "query_id", "preset_mm", "status", "copied_bytes", "pulse", "shot")
COPY_DETAILS = ("upper_count", "reply_hex")
LEGACY_COLUMNS = IDENTITY + ("sequence", "event") + PAYLOAD
COPY_COLUMNS = LEGACY_COLUMNS + COPY_DETAILS
EVENT_COLUMNS = COPY_COLUMNS + ("timer_handle",)
TIMED_COLUMNS = EVENT_COLUMNS + ("tick", "deadline_tick", "retry_of")
TIMER_DELIVERY = ("timer_publish", "timer_ack", "timer_dispatch")
TIMER_SEQUENCES = tuple(f"{stage}_seq" for stage in TIMER_DELIVERY)
EVENT_FIELDS = {
    "submit": {"request_id", "preset_mm"},
    "a3": {"request_id", "status"},
    "stop": {"request_id"},
    "activate": {"request_id", "query_id"},
    "timer_cancel": {"request_id", "query_id", "timer_handle"},
    "timer_expire": {"request_id", "query_id", "timer_handle"},
    **{stage: {"request_id", "query_id"} for stage in TIMER_DELIVERY},
    "copy": {"request_id", "query_id", "copied_bytes"},
    "enqueue": {"request_id", "query_id", "status"},
    "callback": {"request_id", "query_id", "status"},
    "descriptor": {"request_id", "query_id", "pulse"},
    "slot_write": {"request_id", "query_id", "pulse"},
    "cancel": {"request_id"},
    "invalidate": set(),
    "afl_on": set(),
    "focus_clear": set(),
    "shot": {"request_id", "query_id", "shot"},
}


def number(value, name):
    if not value.isascii() or not value.isdecimal():
        raise ValueError(f"{name} must be a nonnegative decimal integer")
    return int(value)


def identity(row):
    if not all(row[k] for k in IDENTITY):
        raise ValueError("Missing session identity")
    if (row["body"], row["build"]) != ("E122", "3101"):
        raise ValueError("Requires stock PEN-F E122 build 3101")
    if row["source"] not in ("observed", "synthetic"):
        raise ValueError("Use observed or synthetic as the source")
    return tuple(row[k] for k in IDENTITY)


def preset_mm(value):
    preset = None if value == "inf" else number(value, "preset_mm")
    if preset not in PRESETS_MM:
        raise ValueError("Unknown preset")
    return preset


def pulse_value(value):
    pulse = number(value, "pulse")
    if pulse > 65535:
        raise ValueError("Pulse exceeds the unsigned 16-bit field")
    return pulse


def timer_value(value):
    handle = number(value, "timer_handle")
    if handle > 65535:
        raise ValueError("Timer handle exceeds the unsigned 16-bit field")
    return handle


def record_copy(sample, row, sequence):
    """Keep the actual byte count distinct from the upper descriptor's count."""
    if "copy_seq" in sample:
        raise ValueError("Duplicate copy for one query")
    count = number(row["copied_bytes"], "copied_bytes")
    sample.update(copy_seq=sequence, copied_bytes=count)
    if row["pulse"]:
        sample["pulse"] = pulse_value(row["pulse"])
    if not any(row.get(k) for k in COPY_DETAILS):
        return
    if row.get("upper_count"):
        sample["upper_count"] = number(row["upper_count"], "upper_count")
        if sample["upper_count"] > 65535:
            raise ValueError("Upper count exceeds the unsigned 16-bit field")
    reply = None
    if row.get("reply_hex"):
        raw = row["reply_hex"]
        if len(raw) != 8 or any(c not in "0123456789abcdefABCDEF" for c in raw):
            raise ValueError("reply_hex must contain exactly four hexadecimal bytes")
        reply = bytes.fromhex(raw)
        sample["reply_hex"] = reply.hex()
    pulse, issue = check_d1_copy(count, sample.get("pulse"),
                                 upper_count=sample.get("upper_count"), reply=reply)
    if issue:
        sample["copy_issue"] = issue
    else:
        sample["pulse"] = pulse


def snapshot_query(sample):
    """Freeze the evidence available for one query at this exposure."""
    snapshot = sample.copy()
    for key in ("descriptor_reads", "enqueues", "later_callbacks", "timer_cancellations"):
        if key in sample:
            snapshot[key] = tuple(sample[key])
    return snapshot


@dataclass
class SessionEvents:
    last: int = -1
    active: str | None = None
    focus_pending: bool = False
    afl_ticks: set = field(default_factory=set)
    requests: dict = field(default_factory=dict)
    queries: dict = field(default_factory=dict)
    queries_by_request: dict = field(default_factory=dict)
    slot_writes: list = field(default_factory=list)
    shots: dict = field(default_factory=dict)
    timeline: list = field(default_factory=list)

    def _time_event(self, row, sequence):
        """Validate one observer clock per session, independent of event ordering."""
        tick = number(row["tick"], "tick")
        if self.timeline and tick < self.timeline[-1]["tick"]:
            raise ValueError("Clock ticks must not decrease within a session")
        if row["event"] != "submit" and (row.get("deadline_tick") or row.get("retry_of")):
            raise ValueError("Only a submission can carry a deadline or retry identity")
        entry = {key: value for key, value in row.items() if value and key not in IDENTITY}
        entry.update(sequence=sequence, tick=tick)
        self.timeline.append(entry)
        return tick

    def _submission_clock(self, row, tick, preset):
        previous = row.get("retry_of")
        if not previous:
            deadline = number(row.get("deadline_tick", ""), "deadline_tick")
            if deadline <= tick:
                raise ValueError("A new request needs an open deadline")
            return dict(first_request_id=row["request_id"], start_tick=tick, submit_tick=tick,
                        deadline_tick=deadline, retries=0)
        parent = self.requests.get(previous)
        if parent is None or row.get("deadline_tick"):
            raise ValueError("A retry must inherit a recorded predecessor's deadline")
        if "a3_seq" in parent or "retry_id" in parent or parent["preset_mm"] != preset:
            raise ValueError("A retry requires the same preset and the last unfinished A3 attempt")
        parent["retry_id"] = row["request_id"]
        clock = parent["timing"]
        return dict(clock, submit_tick=tick, retry_of=previous, retries=clock["retries"] + 1)

    def record(self, row):
        sequence = number(row["sequence"], "sequence")
        if self.last >= 0 and ("tick" in row) != bool(self.timeline):
            raise ValueError("Use one clock format throughout a session")
        if sequence <= self.last:
            raise ValueError("Event sequence must increase within each session")
        self.last = sequence
        kind = row["event"]
        supplied = {k for k in PAYLOAD + COPY_DETAILS + ("timer_handle",) if row.get(k)}
        if kind == "copy":
            supplied.difference_update(("pulse", *COPY_DETAILS))
        if kind == "activate":
            supplied.discard("timer_handle")
        if kind not in EVENT_FIELDS or supplied != EVENT_FIELDS[kind]:
            raise ValueError(f"Unknown event or incorrect fields for {kind!r}")
        request, query = row["request_id"], row["query_id"]
        tick = self._time_event(row, sequence) if "tick" in row else None
        if kind == "focus_clear":
            self.focus_pending = False
            return
        if kind in ("invalidate", "afl_on"):
            if kind == "afl_on":
                self.focus_pending = True
                if tick is not None:
                    self.afl_ticks.add(tick)
                # Timestamp ties have no safe exposure order, even if logged later.
                for prior in reversed(self.timeline):
                    if prior["tick"] != tick:
                        break
                    if prior["event"] == "shot":
                        shot = prior["shot"]
                        self.shots[shot] = (self.shots[shot][0], "invalidated_request")
            self.active = None
            return
        if kind == "submit":
            if request in self.requests:
                raise ValueError("Each A3 attempt needs a unique request_id")
            preset = preset_mm(row["preset_mm"])
            attempt = dict(preset_mm=preset, submit_seq=sequence)
            if tick is not None:
                attempt["timing"] = self._submission_clock(row, tick, preset)
            # Stock can continue a transfer after Snap has withdrawn. Keep
            # its lineage without reopening or replacing a live selection.
            if row.get("retry_of") and row["retry_of"] != self.active:
                attempt["timing"]["post_cutoff_retry"] = True
            else:
                self.active = None if self.focus_pending else request
            self.requests[request] = attempt
            return
        if request not in self.requests:
            raise ValueError("Missing A3 submission in this session")
        attempt = self.requests[request]
        if kind == "cancel":
            if request == self.active:
                self.active = None
        elif kind == "a3":
            status = number(row["status"], "status")
            if "a3_seq" not in attempt:
                attempt.update(a3_seq=sequence, a3_status=status)
        elif kind == "stop":
            # Keep the first early observation for diagnosis until a stop
            # after the successful ACK can replace it. Snapshots stay frozen.
            if ("stop_seq" not in attempt or
                    (attempt.get("a3_status") == 0 and attempt["stop_seq"] < attempt["a3_seq"])):
                attempt["stop_seq"] = sequence
        elif kind == "activate":
            if query in self.queries:
                raise ValueError("Each activation needs a unique query_id")
            self.queries_by_request.setdefault(request, []).append(query)
            self.queries[query] = dict(request_id=request, query_id=query, query_seq=sequence)
            if row.get("timer_handle"):
                self.queries[query]["timer_handle"] = timer_value(row["timer_handle"])
        else:
            if query not in self.queries or self.queries[query]["request_id"] != request:
                raise ValueError("Query does not belong to this request")
            sample = self.queries[query]
            if kind == "copy":
                record_copy(sample, row, sequence)
            elif kind == "timer_cancel":
                handle = timer_value(row["timer_handle"])
                sample.setdefault("timer_cancellations", []).append(dict(sequence=sequence, handle=handle))
            elif kind == "timer_expire":
                handle = timer_value(row["timer_handle"])
                if not 1 <= (handle & 255) <= 32 or sample.get("timer_handle", handle) != handle:
                    raise ValueError("Timer expiry requires a consistent D1 slot and handle")
                if "timer_expiry" in sample:
                    raise ValueError("Duplicate timer expiry for one query")
                if any(key in sample for key in TIMER_SEQUENCES):
                    raise ValueError("Timer expiry must precede delivery for the same query")
                sample["timer_expiry"] = dict(sequence=sequence, handle=handle)
            elif kind in TIMER_DELIVERY:
                # Only externally correlated observations belong to this query.
                # A ring acknowledgement alone does not establish a callback.
                index = TIMER_DELIVERY.index(kind)
                key = TIMER_SEQUENCES[index]
                if key not in sample and any(k in sample for k in TIMER_SEQUENCES[index + 1:]):
                    raise ValueError("Timer delivery stages are out of order")
                sample.setdefault(key, sequence)
            elif kind == "enqueue":
                status = number(row["status"], "status")
                if status not in (0, 1):
                    raise ValueError("D1 enqueue status must be 0 or 1")
                sample.setdefault("enqueues", []).append(dict(sequence=sequence, status=status))
            elif kind == "descriptor":
                # Live View can overwrite this slot independently of the D1 reply.
                read = dict(sequence=sequence, pulse=pulse_value(row["pulse"]))
                sample.setdefault("descriptor_reads", []).append(read)
            elif kind == "slot_write":
                # Only a directly observed write to the shared slot belongs here.
                # An older callback can be its source even after replacement.
                self.slot_writes.append(dict(sequence=sequence, request_id=request,
                                             query_id=query, pulse=pulse_value(row["pulse"])))
            elif kind == "callback":
                status = number(row["status"], "status")
                if "callback_seq" not in sample:
                    sample.update(callback_seq=sequence, query_status=status)
                else:
                    sample.setdefault("later_callbacks", []).append(dict(sequence=sequence, status=status))
            elif kind == "shot":
                shot = row["shot"]
                if shot in self.shots:
                    raise ValueError("Duplicate shot event")
                queries = self.queries_by_request[request]
                issue = None
                if self.active is None or tick in self.afl_ticks:
                    issue = "invalidated_request"
                elif request != self.active:
                    issue = "superseded_request"
                elif query != queries[-1]:
                    issue = "superseded_query"
                snapshot = dict(attempt, **snapshot_query(sample), shot_seq=sequence)
                if tick is not None:
                    clock = attempt["timing"]
                    snapshot["timing"] = dict(clock, shot_tick=tick, elapsed_ticks=tick - clock["start_tick"],
                                              deadline_elapsed=tick >= clock["deadline_tick"])
                start = bisect_right(self.slot_writes, sample["query_seq"], key=lambda w: w["sequence"])
                if start < len(self.slot_writes):
                    snapshot["slot_writes"] = tuple(self.slot_writes[start:])
                if len(queries) > 1:
                    # Preserve every activation for review, including late data
                    # for a superseded query. Only the claimed query feeds TRACE.
                    snapshot["query_history"] = tuple(snapshot_query(self.queries[q]) for q in queries)
                self.shots[shot] = (snapshot, issue)


def read_events(raw):
    reader = csv.DictReader(StringIO(raw.decode("utf-8-sig"), newline=""))
    if tuple(reader.fieldnames or ()) not in (LEGACY_COLUMNS, COPY_COLUMNS, EVENT_COLUMNS, TIMED_COLUMNS):
        raise ValueError("Use the header in focus-events.csv or focus-timed-events.csv")
    sessions = {}
    for line, row in enumerate(reader, 2):
        try:
            if None in row or None in row.values():
                raise ValueError("Wrong number of CSV fields")
            row = {k: v.strip() for k, v in row.items()}
            key = identity(row)
            if key not in sessions:
                sessions[key] = SessionEvents()
            sessions[key].record(row)
        except ValueError as exc:
            raise ValueError(f"Event row {line} — {exc}") from exc
    if not sessions:
        raise ValueError("No events supplied")
    return sessions


def match_exposure(session, row, preset):
    """Cross-check any inline values and fill trace fields only from the event log."""
    if session is None or row["shot"] not in session.shots:
        return "missing_shot_event"
    snapshot, issue = session.shots[row["shot"]]
    row.update({key: snapshot[key] for key in COPY_DETAILS if key in snapshot})
    for key in ("descriptor_reads", "query_history", "slot_writes", "enqueues", "later_callbacks",
                "timer_handle", "timer_cancellations", "timer_expiry", "timing", *TIMER_SEQUENCES):
        if key in snapshot:
            row[key] = snapshot[key]
    if snapshot["preset_mm"] != preset:
        issue = "trace_preset_mismatch"
    for key in TRACE:
        if row[key]:
            inline = row[key] if key in TRACE[:2] else number(row[key], key)
            if snapshot.get(key) != inline:
                issue = "trace_conflict"
        row[key] = str(snapshot.get(key, ""))
    return issue or snapshot.get("copy_issue")


def timed_attempts(session):
    """Keep attempts without exposures and separate events after replacement."""
    attempts = {}
    active = None
    focus_pending = False

    def close(request, reason, event):
        if request is not None:
            row = attempts[request]
            row.update(cutoff=reason, cutoff_seq=event["sequence"], cutoff_tick=event["tick"],
                       deadline_elapsed=event["tick"] >= row["deadline_tick"])

    for event in session.timeline:
        kind, request = event["event"], event.get("request_id")
        if kind == "submit":
            attempt = session.requests[request]
            attempts[request] = dict(request_id=request, preset_mm=attempt["preset_mm"],
                                     submit_seq=event["sequence"], **attempt["timing"],
                                     query_ids=[], shots=[], late_shots=[], post_cutoff_events=0)
            if attempt["timing"].get("post_cutoff_retry"):
                attempts[event["retry_of"]]["post_cutoff_events"] += 1
                close(request, "post_cutoff_retry", event)
                continue
            close(active, "retry" if "retry_of" in event else "replacement", event)
            active = request
            if focus_pending:
                close(active, "afl_on", event)
                active = None
        elif kind in ("invalidate", "afl_on"):
            if kind == "afl_on":
                focus_pending = True
            close(active, kind, event)
            active = None
        elif kind == "focus_clear":
            focus_pending = False
        elif request != active or (kind == "shot" and event["tick"] in session.afl_ticks):
            attempts[request]["post_cutoff_events"] += 1
        elif kind == "cancel":
            close(active, "cancel", event)
            active = None
        elif kind == "activate":
            attempts[request]["query_ids"].append(event["query_id"])
        elif kind == "a3":
            attempts[request].setdefault("a3_status", int(event["status"]))
        elif kind == "shot":
            attempt = attempts[request]
            attempt["shots"].append(event["shot"])
            if event["tick"] >= attempt["deadline_tick"]:
                attempt["late_shots"].append(event["shot"])
    if session.timeline:
        close(active, "end_of_log", session.timeline[-1])
    return list(attempts.values())


def timed_sessions(sessions):
    return [dict(zip(IDENTITY, key), attempts=timed_attempts(session))
            for key, session in sessions.items() if session.timeline]


def main():
    parser = argparse.ArgumentParser(description="Review timed attempts, including those without a photograph.")
    parser.add_argument("events", type=Path, help="Local CSV using the focus-timed-events.csv header")
    args = parser.parse_args()
    try:
        raw = args.events.read_bytes()
        report = timed_sessions(read_events(raw))
        if not report:
            raise ValueError("This review needs the focus-timed-events.csv header")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(dict(events_sha256=sha256(raw).hexdigest(), timed_sessions=report), indent=2))


if __name__ == "__main__":
    main()
