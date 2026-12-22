"""Predict button effects from the pinned 3101 observations, independently of routing."""

from copy import deepcopy
from dataclasses import replace
import json

from body import Body, SUPPORTED
from controls import KEYS, MOVIE_PRESS
from evidence import digest
from lab_paths import HERE
from protocol import Op
from traces import ready_path
from workflow import drained_off, PROFILES, require
from snap_focus_locks import MOVIE, Binding, Decision
from snap_focus_notices import NOTICES, TAGS
from snap_focus_session import SnapFocusSession
from snap_focus_ui import display_snap


def fixtures(native, *, bindings=()):
    body = Body(native=native, mode="MF")
    session = SnapFocusSession("MF")
    for key, binding in bindings:
        body.bind_lock(key, binding)
        session.bind_lock(key, binding)
    identity = body.attach(SUPPORTED, PROFILES)
    lens = session.observe_lens(SUPPORTED, PROFILES)
    drained_off(body, session)
    body.manual(identity, False, sequence=2)
    session.manual_switch(lens, 2, False)
    yield "off", deepcopy((body, session))
    body.assigned = session.assigned = True
    raw, key = KEYS["CUSTOM_KEY"]
    calibration = next(c for c in PROFILES if c.preset_mm == 2000)
    require(body.route(raw, sequence=3, generation=3), "Expected a claimed Fn1 down")
    _, target = session.key_event(key, now=3, sequence=3, controller_sequence=4, generation=3, deadline=103,
                                  calibration=calibration, tolerance=1)
    require(body.route(raw + 0x10000, sequence=4, generation=3), "Expected a claimed Fn1 up")
    session.key_event(key + 1, now=3, sequence=4, generation=3, deadline=103)
    body.assigned = session.assigned = False
    yield "pending", deepcopy((body, session))
    failed, other = deepcopy((body, session))
    failed.observe(Op.ACK, value=1)
    other.controller.complete_a3(other.controller._target, 1, 5, now=4)
    yield "transfer_error", (failed, other)
    ready_path(body.trace, 100)
    engine = session.controller
    engine.complete_a3(target, 0, 5, now=4)
    stop = engine.observe_stop(target, 6, now=5)
    query = engine.activate_query(target, 7, now=6)
    copy = query.response_copied(8, 4, 100)
    engine.observe_enqueue(query, 9, 0, now=8)
    engine.complete_query(query, 0, copy, now=9, stop=stop, sequence=10)
    yield "ready", (body, session)


def check_step(body, session, status, now, ms, notice, pending):
    active = status not in ("off", "unavailable")
    display = display_snap(2000, status, notice=notice)
    expected = (status, active, "MF", display, 103 if active else 0, 4 if active else 0, pending)
    model = body.trace.oracle
    actual = (body.status, body.active, body.mode, body.display(ui_ms=ms),
              model.target.deadline if model.target else 0, model.attempt, model.focus_pending)
    shown = session.display(now, ui_ms=ms)
    engine = session.controller
    target = engine._target
    other = (session.notice or engine.state(now), session.active, session.mode, shown,
             target.deadline if target else 0, target.submitted_sequence if target else 0,
             engine.focus_pending)
    require(expected == actual == other, (expected, actual, other))
    require(model.session == 1 and session.session == "lens-session-1", "Unexpected remount")
    return (status, active, body.mode, shown.notice if shown else None, actual[4], model.session,
            model.attempt, bool(shown and shown.confirmed), pending)


def cases(data):
    for entry in data["assignments"]:
        key = int(entry["callback"]["logical"], 16)
        for row in entry["ordinary"]:
            down = Binding(row["action"], profile=row.get("profile"), toggle=bool(row.get("toggle")),
                           guard=bool(row.get("guard", 1)), result=row["result"] or 0)
            yield key, row, down, down
            if "changed_release" in row:
                yield key, row, down, replace(down, profile=row["changed_release"]["profile"])
        for row in entry["alternate"]:
            binding = Binding(7 if row["value"] in (2247, None) else "other",
                              profile=row.get("profile"), value=row["value"] or 2247,
                              context="target" if row["remap_flag"] else "alternate")
            yield key, row, binding, binding


def lock_matrix(native=False):
    data = (HERE / "afl_assignments/evidence.json").read_bytes()
    require(digest(data) == "088bb47afc30343aaa9e70914644a71f949b313eb3adbbcfdf11b2149b60c070",
            "Unexpected assignment evidence")
    rows = []
    controls = list(cases(json.loads(data)))
    require(len(controls) == 403, "Incomplete assignment matrix")
    for initial, pair in fixtures(native):
        for key, row, down, up in controls:
            body, session = deepcopy(pair)
            for adapter in (body, session):
                adapter.locks.latched = bool(row.get("latched"))
            active = initial != "off"
            focus = row["request"] == "AFL1"
            blocked = active and (focus or row.get("guard") == 0)
            notice = "focus" if focus and initial in ("pending", "ready") else None
            stock = () if blocked or not row["request"] else (row["request"],)
            cleanup = row.get("release", {}).get("request")
            mismatch = down != up
            unlock = (cleanup,) if cleanup and not mismatch and not blocked else ()
            expected = (Decision(blocked, stock, notice, focus and not active),
                        Decision(blocked), Decision(blocked, unlock, None, mismatch))
            steps = []
            for index, edge in enumerate(("down", "repeat", "up")):
                args = dict(sequence=10 + index, generation=10, edge=edge, now=10 + index, ui_ms=100 * index)
                observed = tuple(a.lock_edge(key, up if index == 2 else down, **args)
                                 for a in (body, session))
                require(observed == (expected[index],) * 2, (key, initial, row, observed, expected))
                conflict = index == 2 and mismatch
                status = "unavailable" if conflict and active else initial
                view = check_step(body, session, status, args["now"], args["ui_ms"],
                                  "AFL blocked" if notice and not conflict else None,
                                  conflict or (focus and not active))
                steps.append((observed[0], view))
            rows.append((key, initial, row["handler"], down.profile, up.profile, down.value,
                         steps, body.trace.record()))
    return rows


def localized_notices(native=False):
    """Compare raw and logical displays across both presses and a UI clock wrap."""
    raw, key = KEYS["UP_KEY"]
    menus = [(mode, tag, "enu") for mode, tag in enumerate(TAGS)]
    menus.extend(((34, "jpn", "enu"), (4, "enu", "enu")))
    rows = []
    for initial, pair in fixtures(native):
        if initial not in ("pending", "ready"):
            continue
        for mode, tag, expected in menus:
            body, session = deepcopy(pair)
            for adapter in (body, session):
                adapter.locks.notice.language(mode, tag)
            steps = []
            for seq, ms, action, kind in ((10, 0xFFFFFFFF, 9, "focus"), (12, 0, "mixed", "button")):
                for up in (False, True):
                    now = seq + up
                    args = dict(sequence=now, generation=seq, now=now, binding=Binding(action), ui_ms=ms)
                    require(body.route(raw + (up << 16), **args), (mode, tag, action, up))
                    session.key_event(key + up, deadline=103, **args)
                    decision = Decision(True, notice=None if up else kind)
                    require(body.locks.last_decision == session.locks.last_decision == decision,
                            (mode, tag, decision))
                    steps.append(check_step(body, session, initial, now, ms,
                                            NOTICES[expected][kind], False))
            steps.append(check_step(body, session, initial, now, 1000, None, False))
            rows.append((initial, mode, tag, steps, body.trace.record()))
    return rows


def synthetic_locks(native=False):
    """No known combined stock path. Exercise both hypotheses and uncertain inputs."""
    rows = []
    for initial, pair in fixtures(native):
        if initial not in ("ready", "pending"):
            continue
        for binding, down, up in (
            (Binding("split"), Decision(True, ("AEL1",), "focus"), Decision(True, ("AEL0",))),
            (Binding("mixed"), Decision(True, (), "button"), Decision(True)),
            (Binding("other"), Decision(), Decision()),
            (Binding(7, profile=255), Decision(withdraw=True), Decision()),
            (Binding(8, current=False), Decision(withdraw=True), Decision()),
            (Binding(9, exclusive=False), Decision(withdraw=True), Decision()),
        ):
            body, session = deepcopy(pair)
            steps = []
            text = {"focus": "AFL blocked", "button": "Button blocked"}.get(down.notice)
            repeated = Decision(down.consumed, withdraw=down.withdraw)
            if down.withdraw:
                up = repeated
            for i, (edge, expected) in enumerate((("down", down), ("long", repeated),
                                                 ("repeat", repeated), ("up", up))):
                args = dict(sequence=10+i, generation=10, edge=edge, now=10+i, ui_ms=100*i)
                actual = [a.lock_edge(0x94, binding, **args) for a in (body, session)]
                require(actual == [expected, expected], actual)
                pending = down.withdraw or expected.withdraw
                status = "unavailable" if pending else initial
                view = check_step(body, session, status, 10+i, 100*i, None if pending else text, pending)
                steps.append((actual[0], view))
            # Deferred work can still escape after a successful filter.
            body.observe(Op.AFL_ON, seq=None, now=14)
            session.focus_takeover()
            steps.append(check_step(body, session, "unavailable", 14, 400, None, True))
            rows.append((initial, binding.action, steps, body.trace.record()))
    return rows


def lock_recovery(native=False):
    """Check ambiguous stock holds and the first stock toggle after sleep."""
    rows = []
    for initial, pair in fixtures(native):
        if initial not in ("pending", "ready"):
            continue
        hold = Binding(7, profile=1)
        for sequence in (1, 2, None, 0):
            body, session = deepcopy(pair)
            steps = []
            for adapter in (body, session):
                bad = adapter.lock_edge(0x94, hold, sequence=sequence, generation=sequence)
                require(bad == Decision(withdraw=True) and adapter.key_clock == 4, sequence)
                require(not adapter.held and adapter.locks.latched is None, sequence)
            steps.append((bad, check_step(body, session, "unavailable", 10, 0, None, False)))
            body.manual(body.trace.oracle.session, False, sequence=5)
            session.manual_switch(session.session, 5, False)
            for edge, seq, call in (("down", 6, "AEL1"), ("up", 7, "AEL0")):
                for adapter in (body, session):
                    result = adapter.lock_edge(0x94, hold, sequence=seq, generation=6, edge=edge)
                    require(result == Decision(False, (call,)), (seq, result))
                steps.append((result, check_step(body, session, "off", 11, 0, None, False)))

            rows.append((initial, sequence, steps, body.trace.record()))

        body, session = pair
        toggle = Binding(7, profile=0, toggle=True)
        steps = []
        for seq, request in ((10, "AEL1"), (12, "AEL1"), (14, "AEL0")):
            if seq == 12:
                body.enter("sleep")
                session.mode_indication("sleep")
                body.enter("photo")
                session.set_photo(True)
                require(body.status == session.controller.state(seq) == "off", "Wake restored Snap")
                require(not (body.active or session.active or body.lens or session.session), "Stale mount")
            for adapter in (body, session):
                down = adapter.lock_edge(0x94, toggle, generation=seq, sequence=seq)
                up = adapter.lock_edge(0x94, toggle, generation=seq, sequence=seq + 1, edge="up")
                require((down, up) == (Decision(False, (request,)), Decision()), (seq, down, up))
            steps.append((down, up))
        rows.append((initial, "sleep", steps, body.trace.record()))
    return rows


def routed_cases():
    """Raw and logical edge pairs with independent ownership and call expectations."""
    bad = Decision(withdraw=True)
    for source in (KEYS["UP_KEY"], (MOVIE_PRESS, MOVIE)):
        # A hypothetical split on Movie preserves AEL while Snap blocks AFL.
        split = source[1] == MOVIE
        down = ("down", 5, 5, Decision(split, ("AEL1",), "focus" if split else None))
        up = ("up", 6, 5, Decision(split, ("AEL0",)))
        yield source, (down, up)
        yield source, (down, ("up", 5, 5, bad))
        yield source, (down, ("up", 6, None, bad))
        yield source, (("down", -1, -1, bad),)
        yield source, (("up", 6, 5, bad),)
        yield source, (down, up, ("up", 6, 5, bad))


def check_routed_case(initial, pair, source, edges):
    body, session = deepcopy(pair)
    raw, key = source
    hold = Binding("split") if key == MOVIE else Binding(7, profile=1)
    steps = []
    clock = 4
    for index, (edge, sequence, generation, expected) in enumerate(edges):
        up = edge == "up"
        now = 10 + index
        args = dict(sequence=sequence, generation=generation, binding=hold, now=now)
        consumed = body.route(raw + (up << 16), **args)
        session.key_event(key + up, deadline=103, **args)
        if not expected.withdraw:
            clock = sequence
        require(body.key_clock == session.key_clock == clock, (source, edge, sequence, clock))
        require(consumed == session.last_consumed == expected.consumed, (source, edge, sequence))
        conflict = key == MOVIE and not up and expected.withdraw
        for adapter in (body, session):
            require(adapter.locks.last_decision == expected, (source, edge, expected))
            require(adapter.locks.conflicting == conflict, (source, edge, sequence))
        status = "unavailable" if expected.withdraw else initial
        notice = "AFL blocked" if expected.consumed else None
        view = check_step(body, session, status, now, 0, notice, conflict)
        steps.append((edge, sequence, generation, expected, clock, view))
    require(not body.held and not session.held, (source, edges))
    return initial, source, steps, body.trace.record()

def routed_locks(native=False):
    return [check_routed_case(initial, pair, source, edges)
            for initial, pair in fixtures(native) if initial in ("pending", "ready")
            for source, edges in routed_cases()]


def inactive_locks(native=False):
    """Compare stock work and attempted selection with the controller initially off."""
    _, pair = next(fixtures(native))
    rows = []
    for raw, key in (KEYS["UP_KEY"], KEYS["CUSTOM_KEY"], (MOVIE_PRESS, MOVIE)):
        for sequence in (None, 0, 1, 2, 5):
            for binding, service in ((Binding(7, profile=0), "AEL"), (Binding(9), "AFL")):
                body, session = deepcopy(pair)
                focus = service == "AFL"
                registered = key in (0x5C, MOVIE)
                if registered:
                    for adapter in (body, session):
                        adapter.bind_lock(key, binding)
                # Only the arrow needs a lookup at down. Its release can
                # fall back to the observed press.
                decisions = []
                for up, stamp in ((False, sequence), (True, 6)):
                    supplied = None if registered or (up and sequence == 5) else binding
                    args = dict(sequence=stamp, generation=sequence, binding=supplied, now=10 + up)
                    require(not body.route(raw + (up << 16), **args), (key, stamp))
                    session.key_event(key + up, deadline=103, **args)
                    require(not session.last_consumed, (key, stamp))
                    calls = (service + ("0" if up else "1"),) if sequence == 5 else ()
                    expected = Decision(False, calls, withdraw=sequence != 5 or (focus and not up))
                    decisions.append(expected)
                    for adapter in (body, session):
                        require(adapter.locks.last_decision == expected, (key, stamp, expected))
                        require(adapter.photo_available, (key, stamp))
                        if not focus:
                            level = not up if sequence == 5 else None
                            slot = key if level else None
                            require((adapter.locks.latched, adapter.locks.slot) == (level, slot),
                                    (key, stamp, level, slot))
                        require(adapter.locks.fault == (sequence != 5), (key, stamp))
                        require((key in adapter.locks.held) == (not up and sequence == 5), (key, stamp))
                    if not up and focus:
                        body.reconcile_focus()
                        session.reconcile_focus()
                        body.start()
                        require(body.status == "unavailable", body.status)
                    require(body.trace.oracle.focus_pending == session.controller.focus_pending
                            == focus, (key, sequence, up))
                rows.append((key, sequence, service, decisions, body.trace.record()))
    return rows
