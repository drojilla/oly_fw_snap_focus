"""Cross-check virtual photo ownership against the separate SF-011 session model."""

from itertools import product

from body import BANKS, CONTEXTS, MODES, Body, DistanceStore, SUPPORTED, cycle
from controls import EVENTS, KEYS, MF_SWITCH
from protocol import Op
from workflow import PROFILES, PULSES, acknowledge, fixture, query, require, tap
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
        session = other.observe_lens(SUPPORTED)
        body.manual(identity, False, sequence=1)
        other.manual_switch(session, 1, False)
        steps = []

        def check(sequence):
            display = display_snap(body.distance, body.status)
            a = (body.active, body.distance, body.mode, display)
            b = (other.active, other.distance, other.mode, other.display(sequence))
            require(a == b, (sequence, a, b))
            steps.append((sequence, body.mode, body.distance, body.status))

        def key(name, release, sequence):
            raw, logical = KEYS[name]
            body.route(raw + (release << 16), sequence=sequence)
            target = cycle(other.distance, 1) if name == "CUSTOM2_KEY" else other.distance
            other.key_event(logical + release, now=sequence, deadline=sequence + 100,
                            sequence=sequence, calibration=profiles[target], tolerance=1)

        for seq, fn, release in ((2, 1, 0), (3, 1, 0), (5, 2, 0), (4, 1, 1), (6, 2, 1),
                                 (5, 2, 0), (7, 1, 0), (8, 1, 1), (9, 1, 0), (10, 1, 1)):
            key("CUSTOM_KEY" if fn == 1 else "CUSTOM2_KEY", release, seq)
            check(max(steps[-1][0], seq) if steps else seq)
        body.manual(identity, True, sequence=11)
        other.manual_switch(session, 11, True)
        check(11)
        body.attach(None)
        other.observe_lens(None)
        check(12)
        body.attach(SUPPORTED, PROFILES)
        other.observe_lens(SUPPORTED)
        body.manual(identity, False, sequence=13)
        other.manual_switch(session, 13, False)
        key("CUSTOM_KEY", 0, 14)
        check(14)
        body.enter("video")
        other.set_photo(False)
        check(15)
        results.append((mode, assigned, steps))
    return results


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
            for release in (0, 1):
                require(not body.route(KEYS[key][0] + (release << 16)), key)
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
            require(not body.route(event, delta=1), (context, event))
            require((body.mode, body.distance, body.status, body.store.record) == start,
                    (context, event))
            rows.append((context, event, body.status, body.mode))
    return rows


def preference_lifecycle(native=False):
    rows = []
    for mm in PULSES:
        store = DistanceStore()
        body = Body(native=native, store=store, assigned=True)
        body.manual(body.attach(SUPPORTED, PROFILES), False)
        tap(body, "CUSTOM_KEY")
        body.select(mm)
        require(body.active and body.distance == mm, "Preference change")
        body.change_mode("C-AF", bank="C1")
        body.enter("hsl")
        body.restart()
        require(body.status == "off" and not body.assigned and body.distance == mm, "Restart")
        fresh = Body(native=native, store=store)
        require(fresh.distance == mm and fresh.lens is None and not fresh.active, "Fresh body")
        rows.append((mm, store.record.decode("ascii"), body.trace.record()))
    return rows


def routing(native=False):
    return {f.__name__: f(native) for f in (model_sessions, focus_modes, pass_through, preference_lifecycle)}
