"""Paired raw and logical UI inputs appended to generated host histories."""

from dataclasses import replace
from itertools import product

from calibration_loading.calibration_file import sd_profile
from calibration_loading.file_cases import FILES, SD_ONLY_FILES
from controls import (CHANGES, EVENTS, KEYS, LENS_NOTICES, MF_SWITCH, MOVIE_PRESS,
                      PLAY_PRESS, SLEEP_REQUEST)
from readiness.oracle import navigation


def file_tables(builtin):
    """Offer a BIN candidate except in the explicit SD-only controls."""
    tables = {}
    for name, inputs in FILES.items():
        key = inputs["identity"].hex()
        profile = replace(builtin, lens_id=key,
                          rows=tuple(replace(row, lens_id=key) for row in builtin.rows))
        sd = sd_profile(**inputs, minimum_mm=1000)
        table = () if name in SD_ONLY_FILES else (profile,)
        tables[name] = table if sd is None else (*table, sd)
    return tables


def sd_tables(table):
    """Mount candidates for one exact identity, before host filtering."""
    builtin, partial = table[:2]
    sd = replace(partial, source="SD", lens_id=builtin.lens_id,
                 rows=tuple(replace(row, lens_id=builtin.lens_id) for row in partial.rows))
    empty = replace(sd, rows=())
    filtered = replace(sd, rows=tuple(row for row in sd.rows if row.preset_mm in (300, 500)))
    single = replace(sd, rows=(*filtered.rows, next(row for row in sd.rows if row.preset_mm == 2000)))
    near, _, usable = single.rows
    wrong = replace(sd, rows=(replace(usable, lens_id=partial.lens_id),))
    bad_pulse = replace(sd, rows=(usable, replace(near, nominal_pulse=65536)))
    duplicate = replace(sd, rows=(near, near, usable))
    return {"sd": (*table, sd), "empty-sd": (builtin, empty), "filtered-sd": (filtered, builtin),
            "empty-only": (empty,), "filtered-only": (filtered,), "single-sd": (builtin, single),
            "wrong-id-sd": (builtin, wrong), "bad-pulse-sd": (bad_pulse, builtin),
            "duplicate-sd": (builtin, duplicate), **file_tables(builtin)}


def check_adapters(body, session):
    """Compare input ownership and Snap state without advancing delivery time."""
    raw, logical = body.locks, session.locks
    ref, engine = body.trace.oracle, session.controller
    left = (body.source, ref.engine.levels, body.availability, body.picker, body.key_clock, body.held, raw.fault, raw.held, raw.focus_keys,
            raw.bindings, raw.slot, raw.latched, body.draft, body.assigned, body.distance,
            body.switch_clock if body.lens else None,
            body.active, body.mode, body.previous, body.photo_available, body.lens is not None,
            ref.clear, ref.focus_pending, ref.engine.mode_pending, body.status)
    right = (session.source, engine.levels, session.availability, session.picker, session.key_clock, session.held, logical.fault, logical.held, logical.focus_keys,
             logical.bindings, logical.slot, logical.latched, session.draft, session.assigned, session.distance,
             session._manual_sequence if session.session else None,
             session.active, session.mode, session._previous, session.photo_available, session.session is not None,
             session.manual is False, engine.focus_pending, engine.mode_pending,
             session.notice or engine.state(engine._last_time))
    if left != right:
        raise AssertionError("Raw and logical input state differ", left, right)


# Include both directions, fast turns and wrong types that compare equal to 1.
DELTAS = (-2, -1, 0, 1, 2, None, False, True, 1.0, "1")
DIALS = (CHANGES["MAIN_DIAL"], CHANGES["SUB_DIAL"])
RINGS = (CHANGES["FOCUS_RING"], CHANGES["ZOOM_RING"])
DIAL_CASES = tuple(product(DIALS, DELTAS))
NOTICES = ((MF_SWITCH, 0xE7), (MF_SWITCH, 0xE8),
           (LENS_NOTICES[0], 0x16), (LENS_NOTICES[0], 0x17), (LENS_NOTICES[1], 0x18),
           CHANGES["MODE_DIAL"], (PLAY_PRESS, 0x4C))


def exercise_inputs(body, session):
    """Continue a completed history on both host adapters, leaving the ABI replay intact."""
    check_adapters(body, session)
    seen = set()
    steps = 0

    def send(pair, timing="fresh", delta=None, *, neutral=None, generation=None):
        nonlocal steps
        raw, logical = pair
        clock = body.key_clock
        seq = {"fresh": clock + 2, "old": clock - 1, "tied": clock, None: None}[timing]
        seen.add(raw)
        now = max(body.trace.now, session.controller._last_time or 0) + 1
        args = dict(sequence=seq, generation=generation, now=now, delta=delta, focus_neutral=neutral)
        mm = session.distance
        if session.draft is not None:
            mm = session.draft.distance
        elif logical == KEYS["CUSTOM2_KEY"][1]:
            mm = navigation(mm, body.trace.oracle.available, "cycle")
        owned = body.route(raw, **args)
        session.key_event(logical, deadline=now + 100, calibration=body.profiles.get(mm),
                          tolerance=1, **args)
        if owned != session.last_consumed:
            raise AssertionError(pair, seq, owned, session.last_consumed)
        expected = seq if timing == "fresh" else clock
        if body.key_clock != expected:
            raise AssertionError(pair, seq, expected, body.key_clock)
        try:
            check_adapters(body, session)
        except AssertionError as error:
            error.add_note(f"Input {pair} at {seq}, delta {delta!r}")
            raise
        steps += 1
        return owned

    def tap(pair, **options):
        raw, key = pair
        generation = body.key_clock + 2
        send((raw, key), generation=generation, **options)
        send((raw + 0x10000, key + 1), generation=generation)

    # Settle photo mode if necessary. Neither adapter may clear a held key
    # or a focus warning at this boundary.
    body.enter("photo")
    session.set_photo(True)
    check_adapters(body, session)
    for setup in (False, True):
        if setup:
            body.open_setup()
            session.open_setup()
            check_adapters(body, session)
        for dial, delta in DIAL_CASES:
            if send(dial, delta=delta) != setup:
                raise AssertionError("Unexpected dial ownership", setup, dial, delta)
        for ring in RINGS:
            if send(ring):
                raise AssertionError("Ring claimed by Snap", ring)
        for name in ("DOWN_KEY", "RIGHT_KEY", "LEFT_KEY", "UP_KEY",
                     "CUSTOM_KEY", "CUSTOM2_KEY", "1ST_RELEASE", "2ND_RELEASE"):
            tap(KEYS[name], neutral=True)
        tap(KEYS["OK_KEY"])
        tap(KEYS["MENU_KEY"])
    for name in ("1ST_RELEASE", "2ND_RELEASE"):
        tap(KEYS[name])
    for pair in NOTICES:
        send(pair)
    tap((MOVIE_PRESS, 0x50))
    for timing in ("old", "tied", None):
        if send(DIALS[0], timing) or body.status != "unavailable":
            raise AssertionError("Invalid dial did not withdraw Snap", timing)
    stamp = body.key_clock + 1
    if body.route(SLEEP_REQUEST, sequence=stamp):
        raise AssertionError("Sleep claimed by Snap")
    session.mode_indication("sleep", input_sequence=stamp)
    check_adapters(body, session)
    if body.key_clock != stamp:
        raise AssertionError("Lost sleep stamp")
    if not EVENTS.keys() <= seen:
        raise AssertionError("Missing raw events", EVENTS.keys() - seen)
    return steps + 1
