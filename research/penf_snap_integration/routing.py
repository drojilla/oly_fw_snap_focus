"""Cross-check virtual photo ownership against the separate SF-011 session model."""

from itertools import product

from body import BANKS, CONTEXTS, MODES, Body, DistanceStore, SUPPORTED, cycle
from controls import CHANGES, EVENTS, KEYS, MF_SWITCH, MOVIE_PRESS, MOVIE_RELEASE, PLAY_PRESS, SLEEP_REQUEST
from interruption_order import interruption_order
from lock_checks import (inactive_locks, localized_notices, lock_matrix, lock_recovery, routed_locks,
                         synthetic_locks)
from protocol import MODE_INDICATIONS, Op
from workflow import drained_off, PROFILES, PULSES, acknowledge, fixture, query, require, tap
from snap_focus_session import SnapFocusSession
from snap_focus_ui import display_snap


def model_sessions(native=False):
    """Match the common press/release, remount and takeover contract step by step."""
    results = []
    profiles = {c.preset_mm: c for c in PROFILES}
    for mode, assigned in product(MODES, (False, True)):
        body = Body(native=native, mode=mode, assigned=assigned)
        other = SnapFocusSession(mode, assigned=assigned)
        identity = body.attach(SUPPORTED, PROFILES)
        session = other.observe_lens(SUPPORTED, PROFILES)
        drained_off(body, other)
        body.manual(identity, False, sequence=1)
        other.manual_switch(session, 1, False)
        steps = []

        def check(sequence):
            display = display_snap(body.distance, body.status)
            session_display = other.display(sequence)
            a = (body.active, body.distance, body.mode, display)
            b = (other.active, other.distance, other.mode, session_display)
            require(a == b, (sequence, a, b))
            steps.append((sequence, body.mode, body.distance, body.status))

        def key(name, release, sequence, generation, phase=None):
            raw, logical = KEYS[name]
            body.route(raw + (release << 16), sequence=sequence, generation=generation, edge=phase)
            target = cycle(other.distance, 1) if name == "CUSTOM2_KEY" else other.distance
            other.key_event(logical + release, now=sequence, deadline=sequence + 100,
                            sequence=sequence, generation=generation, edge=phase, calibration=profiles[target], tolerance=1)

        for seq, fn, release, gen, phase in (
                (2, 1, 0, 2, None), (3, 1, 0, 2, "repeat"), (4, 2, 0, 4, None),
                (5, 1, 1, 2, None), (6, 2, 1, 4, None), (7, 1, 0, 7, None),
                (8, 1, 1, 7, None), (9, 1, 0, 9, None), (10, 1, 1, 9, None)):
            key("CUSTOM_KEY" if fn == 1 else "CUSTOM2_KEY", release, seq, gen, phase)
            check(seq)

        body.manual(identity, True, sequence=11)
        other.manual_switch(session, 11, True)
        check(11)
        body.attach(None)
        other.observe_lens(None)
        check(12)
        body.attach(SUPPORTED, PROFILES)
        other.observe_lens(SUPPORTED, PROFILES)
        body.manual(identity, False, sequence=13)
        other.manual_switch(session, 13, False)
        key("CUSTOM_KEY", 0, 14, 14)
        check(14)
        body.enter("video")
        other.set_photo(False)
        check(15)
        results.append((mode, assigned, steps))
    return results


def clock_failures(native=False):
    """Compare the two adapters at each step of a backwards-clock failure."""
    rows = []
    profile = next(c for c in PROFILES if c.preset_mm == 2000)
    raw, logical = KEYS["CUSTOM_KEY"]
    for mode in MODES:
        body = Body(native=native, mode=mode, assigned=True)
        other = SnapFocusSession(mode, assigned=True)
        steps = []

        def check(now, active, expected_mode, status):
            display = other.display(now)
            expected = (active, expected_mode, display_snap(2000, status))
            actual = (body.active, body.mode, display_snap(body.distance, body.status))
            session = (other.active, other.mode, display)
            require(actual == session == expected, (now, actual, session, expected))
            steps.append((now, active, expected_mode, status))

        identity = body.attach(SUPPORTED, PROFILES)
        session = other.observe_lens(SUPPORTED, PROFILES)
        check(1, False, mode, "off")
        drained_off(body, other)
        body.manual(identity, False, sequence=2)
        other.manual_switch(session, 2, False)
        check(2, False, mode, "off")
        body.observe(Op.TICK, now=9)
        check(9, False, mode, "off")
        require(body.route(raw, sequence=10, generation=10), "Fn1 press")
        other.key_event(logical, now=10, deadline=110, sequence=10, generation=10, calibration=profile, tolerance=1)
        check(10, True, "MF", "pending")
        body.observe(Op.TICK, now=5)
        other.observe_time(5)
        check(5, False, mode, "unavailable")
        require(body.route(raw + 0x10000, sequence=11, generation=10), "Fn1 release")
        other.key_event(logical + 1, now=11, deadline=111, sequence=11, generation=10)
        check(11, False, mode, "unavailable")
        require(body.route(raw, sequence=12, generation=12), "Dismiss notice")
        other.key_event(logical, now=12, deadline=112, sequence=12, generation=12, calibration=profile, tolerance=1)
        check(12, False, mode, "off")
        rows.append((mode, steps))
    return rows


def focus_modes(native=False):
    """A stock mode or bank change owns its mode even after late evidence."""
    rows = []
    for mode, bank in product(MODES, (None, *BANKS)):
        body = fixture(native, mode=mode)
        tap(body, "CUSTOM_KEY")
        acknowledge(body, 0, False)
        body.observe(Op.STOP, value=1)
        query(body)
        require(body.active and body.status == "ready" and body.mode == "MF", mode)
        old = dict(attempt=body.trace.oracle.attempt, query=body.trace.oracle.activation)
        previous = body.store.record
        for key in ("1ST_RELEASE", "2ND_RELEASE"):
            gen = body.key_clock + 1
            for release in (0, 1):
                require(not body.route(KEYS[key][0] + (release << 16), focus_neutral=True,
                                       sequence=gen + release, generation=gen), key)
        require(body.status == "ready", "Shutter affected the request")
        expected = mode if bank is None else MODES[(MODES.index(mode) + 1) % len(MODES)]
        if bank is None:
            tap(body, "CUSTOM_KEY")
        else:
            body.change_mode(expected, bank=bank)
        body.observe(Op.CALLBACK, **old)
        require((body.mode, body.active, body.status, body.bank) == (expected, False, "off", bank),
                (mode, bank, expected))
        require(body.store.record == previous, "Bank changed the Snap preference")
        rows.append((mode, bank, expected, body.trace.record()))
    return rows


def early_indications(native=False):
    """Compare the adapters before and after the stock destination is known."""
    rows = []
    profile = next(p for p in PROFILES if p.preset_mm == 2000)
    keys = {Op.MODE_DIAL: CHANGES["MODE_DIAL"], Op.MOVIE: (MOVIE_PRESS, 0x50),
            Op.PLAYBACK: (PLAY_PRESS, 0x4C)}
    for op in MODE_INDICATIONS:
        body = fixture(native, mode="C-AF")
        session = SnapFocusSession("C-AF", assigned=True)
        lens = session.observe_lens(SUPPORTED, PROFILES)
        drained_off(session)
        session.manual_switch(lens, 1, False)
        raw, logical = KEYS["CUSTOM_KEY"]

        def tap_both(seq):
            tap(body, "CUSTOM_KEY")
            result = session.key_event(logical, sequence=seq, generation=seq, now=seq, deadline=100,
                                       calibration=profile, tolerance=1)
            session.key_event(logical + 1, sequence=seq + 1, generation=seq, now=seq + 1, deadline=100)
            return result

        _, target = tap_both(2)
        acknowledge(body, 0, False)
        body.observe(Op.STOP, value=1)
        query(body)
        engine = session.controller
        engine.complete_a3(target, 0, 4, now=4)
        stop = engine.observe_stop(target, 5, now=5)
        activation = engine.activate_query(target, 6, now=6)
        copy = activation.response_copied(7, 4, 100)
        engine.complete_query(activation, 0, copy, now=8, stop=stop, sequence=8)
        require(body.status == engine.state(8) == "ready", op)
        body.open_setup()
        session.open_setup()
        require(body.setup_open and session.setup_open, op)
        if op in keys:
            event, key = keys[op]
            generation = 9 if op == Op.MOVIE else None
            require(not body.route(event, sequence=9, generation=generation), op)
            session.key_event(key, sequence=9, generation=generation, now=9, deadline=100)
        elif op == Op.SLEEP:
            require(not body.route(SLEEP_REQUEST, sequence=9), op)
            session.mode_indication("sleep", input_sequence=9)
        else:
            body.observe(op, input_sequence=9)
            session.mode_indication(op.name.lower(), input_sequence=9)
        require(body.trace.history[-1][0].op == op, op)
        require(body.status == engine.state(9) == "off" and body.mode == session.mode == "C-AF", op)
        require(not (body.active or session.active or body.setup_open or session.setup_open or body.bank), op)
        require(not body.route(raw, sequence=10, generation=10) and not body.route(raw + 0x10000, sequence=11, generation=10), op)
        body.change_mode("MF", bank="C1" if op in (Op.BANK, Op.MYSET) else None)
        session.external_mode("MF")
        if op == Op.SLEEP:
            body.attach(SUPPORTED, PROFILES)
            lens = session.observe_lens(SUPPORTED, PROFILES)
        require(session.manual is None and not body.trace.oracle.clear, op)
        drained_off(body, session)
        body.manual(body.trace.oracle.session, False, sequence=12)
        session.manual_switch(lens, 12, False)
        require(tap_both(13) and body.status == engine.state(14) == "pending", op)
        require(body.previous == "MF" and session.mode == "MF", op)
        if op == Op.MOVIE:
            require(not body.route(MOVIE_RELEASE, sequence=15, generation=9), op)
            session.key_event(0x51, sequence=15, generation=9, now=15, deadline=100)
            require(not session.last_consumed and not body.held and not session.held, op)
            require(body.status == engine.state(15) == "pending" and not session.notice, op)
        rows.append((op.name, body.bank, body.trace.record()))
    return rows


def pass_through(native=False):
    rows = []
    for context in CONTEXTS:
        body = fixture(native, mode="C-AF + TR")
        if context == "photo":
            body.assigned = False
        else:
            tap(body, "CUSTOM_KEY")
        body.enter(context)
        start = (body.mode, body.distance, body.status, body.store.record)
        require(start[:3] == ("C-AF + TR", 2000, "off"), start)
        for event in (*EVENTS, MF_SWITCH, 0, 0xFFFFFFFF):
            seq = body.key_clock + 1
            gen = None
            if event in EVENTS and EVENTS[event][0] < 0xAC:
                gen = seq - (EVENTS[event][0] & 1)
            require(not body.route(event, delta=1, sequence=seq, generation=gen), (context, event))
            require((body.mode, body.distance, body.status, body.store.record) == start,
                    (context, event))
            rows.append((context, event, body.status, body.mode))
    return rows


def preference_lifecycle(native=False):
    rows = []
    for mm in PULSES:
        store = DistanceStore()
        body = Body(native=native, store=store, assigned=True)
        lens = body.attach(SUPPORTED, PROFILES)
        drained_off(body)
        body.manual(lens, False, sequence=1)
        tap(body, "CUSTOM_KEY")
        body.select(mm)
        require(body.active and body.distance == mm, "Preference change")
        if mm == 2000:
            require(store.record == b"", "Unchanged default created a record")
        body.change_mode("C-AF", bank="C1")
        body.enter("hsl")
        body.restart()
        require(body.status == "off" and not body.assigned and body.distance == 2000, "Restart")
        body.attach(SUPPORTED, [p for p in PROFILES if p.preset_mm != mm])
        require(body.distance == 2000 and store.read() == mm, "Missing saved row")
        body.attach(SUPPORTED, PROFILES)
        require(body.distance == mm and not body.active, "Deferred restore")
        fresh = Body(native=native, store=store)
        require(fresh.distance == 2000 and fresh.lens is None and not fresh.active, "Fresh body")
        fresh.attach(SUPPORTED, PROFILES)
        require(fresh.distance == mm and not fresh.active, "Qualified restore")
        rows.append((mm, store.record.decode("ascii"), body.trace.record()))
    return rows


def routing(native=False):
    return {f.__name__: f(native) for f in (
        model_sessions, clock_failures, interruption_order, focus_modes, early_indications, pass_through,
        preference_lifecycle, lock_matrix, synthetic_locks, lock_recovery, routed_locks,
        inactive_locks, localized_notices)}
