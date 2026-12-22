"""Replay each source position and delivery gap against independent adapters."""

if __name__ == "__main__":
    raise SystemExit("Usage: python3 -B tools/ci_offline.py interruption_order")

from itertools import product

from body import Body, SUPPORTED
from controls import KEYS
from protocol import Op
from traces import mounted
from workflow import drained_off, PROFILES, require
from snap_focus_session import SnapFocusSession
from snap_focus_ui import display_snap


# The lens is mounted at 1, sampled at 2 and cleared at 3. Odd numbers identify the
# uninterrupted path. Even numbers allow insertion between any two steps.
PATH = (Op.TICK, Op.START, Op.ACK, Op.STOP, Op.QUERY, Op.COPY, Op.CALLBACK,
        Op.TICK, Op.SWITCH, Op.TICK)
STEPS = tuple(zip(range(5, 5 + 2 * len(PATH), 2), PATH))
CRITICAL = (Op.MOVEMENT, Op.LOST, Op.SWITCH)
PROFILE = next(c for c in PROFILES if c.preset_mm == 2000)
MODE = "C-AF"


def expected_status(op, source, gap):
    # A START already overtaken at delivery cannot select a target. If
    # movement overtakes the ACK, no successful transfer can be established.
    if source is None:
        return "unavailable"
    if source >= 7 and gap <= 1:
        return "off"
    if op != Op.MOVEMENT:
        return "unavailable"
    if source >= 11 or (source >= 9 and gap <= 2):
        return "pending"
    return "ready"


def view(status, active):
    """Project a controller without physical mode or display registers."""
    return (status, active, "MF" if active else MODE,
            "unavailable" if status == "unavailable" else None, display_snap(2000, status))


def initial_models(native):
    # Exercise raw controller delivery independently of Body's input clock.
    tr = mounted(native)
    body = Body(native=native, mode=MODE, assigned=True)
    ident = body.attach(SUPPORTED, PROFILES, input_sequence=1)
    drained_off(body)
    body.manual(ident, False, sequence=3)
    session = SnapFocusSession(MODE, assigned=True)
    lens = session.observe_lens(SUPPORTED, PROFILES, input_sequence=1)
    drained_off(session)
    session.manual_switch(lens, 3, False)
    return tr, body, ident, session, lens


def withdraw(tr, body, ident, session, lens):
    def clocks():
        return (tr.oracle.last_seq, tr.oracle.switch_seq, body.key_clock, body.switch_clock,
                body.trace.oracle.last_seq, body.trace.oracle.switch_seq,
                session._key_clock, session._manual_sequence)

    before = clocks()
    tr.send(Op.SWITCH, seq=None, value=0)
    body.manual(ident, False, sequence=None)
    session.manual_switch(lens, None, False)
    require(before == clocks(), ("Unsequenced switch consumed an ID", before, clocks()))
    require(not tr.oracle.clear and not body.trace.oracle.clear and session.manual is None,
            "Unsequenced switch retained clearance")


def replay(op, source, gap, native):
    tr, body, ident, session, lens = initial_models(native)
    engine = session.controller
    target = stop = query = copy = None
    events = list(STEPS)
    events.insert(gap, (source, op))
    body_attempt = 0
    clock, fault, recovered = 3, False, False
    for index, (seq, event) in enumerate(events):
        now = index + 3
        if index == gap or event in (Op.START, Op.SWITCH):
            if seq is None or seq <= clock:
                fault = True
            else:
                clock = seq
                if event == Op.SWITCH and index != gap and fault and op != Op.LOST:
                    fault, recovered = False, True
        if index == gap:
            if event == Op.MOVEMENT:
                # A movement predating submission has no current attempt ID.
                tr.send(event, seq=seq, attempt=7 if seq >= 6 else 0)
                body.observe(event, seq=seq, input_sequence=seq, attempt=body_attempt if seq >= 6 else 0)
                session.observe_movement(target if seq >= 6 else None, seq, now=now, input_sequence=seq)
            elif event == Op.LOST:
                tr.send(event, seq=seq, session=1)
                body.attach(None, input_sequence=seq)
                session.observe_lens(None, input_sequence=seq)
            elif seq is None:
                withdraw(tr, body, ident, session, lens)
            else:
                tr.send(event, seq=seq, value=1)
                body.manual(ident, True, sequence=seq)
                session.manual_switch(lens, seq, True)
        elif event == Op.START:
            tr.begin(seq=seq)
            raw, logical = KEYS["CUSTOM_KEY"]
            body.route(raw, sequence=seq, generation=seq)
            body_attempt = body.trace.oracle.attempt
            request = session.key_event(logical, sequence=seq, generation=seq, now=now, deadline=100,
                                        calibration=PROFILE, tolerance=1)
            target = request[1] if request else None
        elif event == Op.SWITCH:
            tr.send(event, seq=seq)
            body.manual(ident, False, sequence=seq)
            session.manual_switch(lens, seq, False)
        else:
            data = {}
            if event == Op.ACK:
                data = dict(copied=2, echo=400)
                engine.complete_a3(target, 0, seq, now=now)
            elif event == Op.STOP:
                data = dict(value=1)
                stop = engine.observe_stop(target, seq, now=now)
            elif event == Op.QUERY:
                query = engine.activate_query(target, seq, now=now)
            elif event == Op.COPY:
                data = dict(copied=4, upper_count=4, pulse=100, reply_pulse=100)
                copy = query.response_copied(seq, 4, 100) if query else None
            elif event == Op.CALLBACK:
                engine.complete_query(query, 0, copy, now=now, stop=stop, sequence=seq)
            if event == Op.TICK:
                tr.send(event, seq=seq)
                body.observe(event, seq=seq)
            else:
                # Preserve the originating IDs even if the request has been retired.
                query_id = 13 if event in (Op.COPY, Op.CALLBACK) else 0
                tr.send(event, session=1, attempt=7, query=query_id, seq=seq, **data)
                body.observe(event, session=ident, attempt=body_attempt, query=query_id, seq=seq, **data)

    if op == Op.LOST:
        require(not (tr.oracle.session or body.lens or session.session), "Session survived loss")
    expected = expected_status(op, source, gap)
    host = "unavailable" if fault else "off" if recovered else expected
    require(body.key_clock == session.key_clock == clock, (op, source, gap, clock))
    require(body.locks.fault == session.locks.fault == fault, (op, source, gap, fault))
    return compare((op.name, source, gap), expected, tr, body, session, now, host)


def next_input(clear_first, native):
    tr, body, ident, session, lens = initial_models(native)
    withdraw(tr, body, ident, session, lens)
    if clear_first:
        tr.send(Op.SWITCH, seq=4)
        body.manual(ident, False, sequence=4)
        session.manual_switch(lens, 4, False)
    seq = 6 if clear_first else 4
    tr.begin(seq=seq)
    raw, logical = KEYS["CUSTOM_KEY"]
    require(body.route(raw, sequence=seq, generation=seq) == clear_first, "First press ownership")
    session.key_event(logical, sequence=seq, generation=seq, now=tr.now, deadline=100,
                      calibration=PROFILE, tolerance=1)
    case = ("NEXT_CLEAR" if clear_first else "NEXT_PRESS", None, 0)
    return compare(case, "pending" if clear_first else "unavailable", tr, body, session, tr.now)


def compare(case, expected, tr, body, session, now, host=None):
    host = host or expected
    ui = view(host, host in ("ready", "pending"))
    engine = session.controller
    wanted = view(expected, expected in ("ready", "pending"))
    display = session.display(now)
    state = engine.state(now)
    outcomes = {
        "session": (session.notice or state, session.active, session.mode, session.notice, display),
        "body": (body.status, body.active, body.mode,
                 "unavailable" if body.status == "unavailable" else None,
                 display_snap(body.distance, body.status)),
        "controller": view(tr.oracle.engine.state(tr.now), tr.oracle.target is not None),
        "reference": view(tr.oracle.status, bool(tr.oracle.attempt)),
    }
    if tr.native:
        outcomes["GNU"] = view(tr.state.name, bool(tr.state.attempt))
    require(state == (host if ui[1] else "off"), (case, "session controller", state, wanted))
    for name, result in outcomes.items():
        target = ui if name in ("body", "session") else wanted
        require(result == target, (case, name, result, target))
    return (*case, *wanted[:4], tr.record())


def interruption_order(native=False):
    """Include ties with the initial clear and every subsequent path event."""
    gaps = range(len(STEPS) + 1)
    rows = [replay(op, source, gap, native)
            for op, source, gap in product(CRITICAL, range(3, STEPS[-1][0] + 2), gaps)]
    rows.extend(replay(Op.SWITCH, None, gap, native) for gap in gaps)
    rows.extend(next_input(clear_first, native) for clear_first in (False, True))
    return rows
