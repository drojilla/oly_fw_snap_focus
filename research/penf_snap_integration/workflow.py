"""Join observed stock boundaries to the virtual body. No continuous firmware run."""

from dataclasses import replace
from functools import lru_cache
import json
from pathlib import Path

from body import Body, SUPPORTED, cycle, unique_pairs
from controls import CHANGES, KEYS, MF_SWITCH
from snap_focus_calibration import Calibration, LensProfile, PRESETS_MM, rows_for
from preview import frame
from protocol import Op
from snap_focus_model import encode_a3_distance


def read_profiles(data):
    """Read the repository's synthetic model fixture. No camera or SD format."""
    spec = json.loads(data, object_pairs_hook=unique_pairs)
    if spec["scope"] != "PEN-F E122 3101 synthetic test rows":
        raise ValueError("Wrong lens fixture scope")
    return tuple(LensProfile(lens["identity"], tuple(
        Calibration(lens["identity"], row["preset_mm"], row["pulse"], row.get("tolerance", 0))
        for row in lens["rows"]), lens["minimum_mm"], lens.get("source", "BIN")) for lens in spec["lenses"])


LENSES = read_profiles(Path(__file__).with_name("nominal-presets.json").read_bytes())
PROFILES = tuple(rows_for(SUPPORTED, LENSES).values())
PULSES = {row.preset_mm: row.nominal_pulse for row in PROFILES}


def synthetic_lenses():
    """Test fixtures only. Exercise a minimum, gaps and a single usable preset."""
    identity = "synthetic-partial"
    rows = tuple(Calibration(identity, mm, pulse + 200, 0)
                 for mm, pulse in PULSES.items() if mm != 3000)
    def sparse(name, distances):
        return LensProfile(name, tuple(Calibration(name, mm, PULSES[mm], 0) for mm in distances))

    return (*LENSES, LensProfile(identity, rows, minimum_mm=1000),
            sparse("synthetic-gap", (300, 1000)), sparse("synthetic-single", (2000,)))


BINDINGS = {
    "CUSTOM_KEY": (1, 2), "CUSTOM2_KEY": (1, 1),
    "OK_KEY": (0, 4), "MENU_KEY": (5, 0),
    "UP_KEY": (5, 1), "DOWN_KEY": (5, 2), "LEFT_KEY": (5, 3), "RIGHT_KEY": (5, 4),
}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


@lru_cache(maxsize=32)
def edge(key, release, stock):
    if stock:
        from stock_inputs import key_case
        return key_case(0, *BINDINGS[key], key, release)["raw"]
    return KEYS[key][0] + (release << 16)


def tap(body, key, stock=False):
    generation = body.key_clock + 1
    for release in (0, 1):
        require(body.route(edge(key, release, stock), sequence=generation + release, generation=generation),
                f"Unexpected routing of {key}")


def drained_off(*adapters):
    """Supply a synthetic controller sample before the numbered button history."""
    for adapter in adapters:
        if isinstance(adapter, Body):
            adapter.trace.send(Op.SAFETY, levels=0, now=adapter.trace.now)
        else:
            adapter.controller.safety(0)


def fixture(native, mode="S-AF", profiles=LENSES):
    body = Body(native=native, mode=mode, assigned=True)
    identity = body.attach(SUPPORTED, profiles)
    drained_off(body)
    body.manual(identity, False, sequence=1)
    return body


def record(body, description):
    row = frame(body.trace, body.distance, body.mode, description, body.bank)
    row["available"] = body.availability
    if body.picker:
        row.update(picker=body.picker.kind, cursor=body.picker.distance)
    elif body.draft and body.draft.row == 1:
        row.update(picker="menu", cursor=body.draft.distance)
    return row


def query(body, *, stock=False, inhibited=False, flags=0, offset=0):
    """Observe activation, actual writes, enqueue and callback in that order."""
    body.observe(Op.QUERY)
    pulse = body.profiles[body.distance].nominal_pulse + offset
    if stock:
        from stock_lens import d1_case
        result = d1_case(pulse, flags, inhibited)
        delivery = result["delivery"]
        copied = delivery["copied"]
        count = delivery["upper_count"]
        decoded = int.from_bytes(bytes.fromhex(delivery["buffer"])[:2], "little")
        position = result["pulse"]
        status = delivery["status"]
    else:
        copied, count = (0 if inhibited else 4), 4
        decoded = position = pulse
        status = 0
    body.observe(Op.COPY, copied=copied, upper_count=count, pulse=position, reply_pulse=decoded)
    # callback_input reached the successful queue consumer. We model the
    # adapter's insertion observation and ordering separately.
    body.observe(Op.ENQUEUE, value=0)
    body.observe(Op.CALLBACK, value=status)


def acknowledge(body, prefix, stock, *, inhibited=False):
    expected = encode_a3_distance(body.distance)
    field = body.trace.state.field if body.trace.native else body.trace.oracle.field
    require(body.active and field == expected, "No valid A3 selection")
    if stock:
        from stock_lens import a3_case
        row = a3_case(body.distance, prefix, inhibited)
        require(field == row["field"], "A3 packet mismatch")
        echo = encode_a3_distance(None if row["result"] == -1 else row["result"])
        status, copied = row["status"], row["copied"]
    else:
        echo, status, copied = expected, 0, 0 if inhibited else 2
    body.observe(Op.ACK, value=status, copied=copied, echo=echo)


def sweep(native=False, stock=False):
    """Exercise all preset changes with and without independently supplied evidence."""
    body = fixture(native)
    frames = [record(body, "Photo mode with a synthetic lens profile. Snap is off.")]
    seen = []
    for index in range(len(PRESETS_MM)):
        if index:
            old_attempt = body.trace.oracle.attempt
            old_query = body.trace.oracle.activation
            expected = cycle(body.distance, 1)
            tap(body, "CUSTOM2_KEY", stock)
            require(body.distance == expected, "Distance selection")
            body.observe(Op.CALLBACK, attempt=old_attempt, query=old_query)
        else:
            tap(body, "CUSTOM_KEY", stock)
        require(body.mode == "MF" and body.status == "pending", "New request")
        seen.append(body.distance)
        frames.append(record(body, "Fn2 advances the distance. The previous callback is ignored."
                             if index else "Fn1 enables Snap and saves S-AF."))
        acknowledge(body, index % 2, stock)
        query(body, stock=stock)
        require(body.status == "pending", "Unqualified stop")
        frames.append(record(body, "Fresh position. The independent stop is missing."))
        body.observe(Op.STOP, value=1)
        query(body, stock=stock, inhibited=True)
        require(body.status == "pending", "Stale response")
        frames.append(record(body, "Synthetic stop. Matching old buffer with zero new bytes."))
        query(body, stock=stock)
        require(body.status == "ready", "Fresh response after stop")
        frames.append(record(body, "A new query copied all four bytes and completed successfully."))
    require(set(seen) == set(PRESETS_MM), "Preset coverage")
    tap(body, "CUSTOM_KEY", stock)
    require(body.mode == "S-AF" and body.status == "off", "S-AF restoration")
    frames.append(record(body, "Fn1 disables Snap and returns control to S-AF."))
    return frames


def interruptions(native=False, stock=False):
    body = fixture(native, mode="C-AF")
    tap(body, "CUSTOM_KEY", stock)
    acknowledge(body, 1, stock)
    body.observe(Op.STOP, value=1)
    query(body, stock=stock)
    require(body.status == "ready", "Initial confirmation")
    frames = [record(body, "The synthetic 2 m request is confirmed.")]
    attempt = body.trace.oracle.attempt
    session = body.trace.oracle.session
    raw = CHANGES["FOCUS_RING"][0]
    require(not body.route(raw, sequence=body.key_clock + 1) and body.status == "ready", "Ambiguous ring observation")
    frames.append(record(body, "A ring notification alone does not establish manual takeover."))
    if stock:
        from stock_inputs import switch_case, switch_delivery, MF
        switch = switch_case(0, 0, 1, 1, 0, switch_delivery(MF, 1))
        require(switch["after"] == "0xe7", "Simulated switch event")
    require(not body.route(MF_SWITCH, sequence=body.key_clock + 1), "Switch event must reach stock handling")
    require(body.status == "unavailable" and body.mode == "C-AF", "Switch uncertainty")
    frames.append(record(body, "The switch is now uncertain. Snap restores C-AF."))
    body.attach(None)
    new = body.attach(SUPPORTED, LENSES)
    drained_off(body)
    body.manual(session, False, sequence=body.key_clock + 1)
    tap(body, "CUSTOM_KEY", stock)
    require(body.status == "unavailable", "Old level after remount")
    frames.append(record(body, "Same lens label, new session. Old clearance is invalid."))
    body.manual(new, False, sequence=body.key_clock + 1)
    tap(body, "CUSTOM_KEY", stock)
    require(body.status == "off" and not body.active, "Dismissal must not reactivate Snap")
    frames.append(record(body, "Fn1 dismisses Unavailable. Snap stays off in C-AF."))
    tap(body, "CUSTOM_KEY", stock)
    body.observe(Op.ACK, session=session, attempt=attempt, value=1)
    require(body.status == "pending", "Old attempt after remount")
    frames.append(record(body, "With fresh clearance, the next Fn1 press starts a new request."))
    body.change_mode("S-AF + MF", bank="C3")
    require(body.status == "off" and body.mode == "S-AF + MF", "Bank override")
    frames.append(record(body, "Bank C3 takes ownership before another callback can arrive."))
    return frames


def setup_scenario(native=False, stock=False):
    body = fixture(native)
    body.assigned = False
    frames = [record(body, "Open the proposed Snap submenu. Buttons are unassigned.")]
    body.open_setup()
    tap(body, "RIGHT_KEY", stock)
    tap(body, "DOWN_KEY", stock)
    for dial in ("MAIN_DIAL", "SUB_DIAL"):
        raw, logical = CHANGES[dial]
        if stock:
            from check_focus_display import ui_translation
            row = ui_translation(raw, logical, "EV_CHANGE_" + dial)
            raw = int(row["event"], 16)
        require(body.route(raw, delta=1, sequence=body.key_clock + 1), "Dial editing")
    tap(body, "DOWN_KEY", stock)
    tap(body, "RIGHT_KEY", stock)
    require(body.distance == 2000 and not body.assigned and body.status == "off", "Draft leaked")
    tap(body, "OK_KEY", stock)
    require(body.assigned and body.distance == 5000 and body.active, "Setup commit")
    frames.append(record(body, "OK applies 5 m, enables Fn1 and Fn2 and starts Snap."))
    body.open_setup()
    tap(body, "RIGHT_KEY", stock)
    tap(body, "MENU_KEY", stock)
    require(body.active, "Cancel affected the request")
    frames.append(record(body, "Menu cancels a draft change without replacing the request."))
    body.restart()
    require(not body.assigned and not body.active and body.distance == 2000 and body.store.read() == 5000, "Restart contract")
    frames.append(record(body, "Restart at 2 m. The saved 5 m preference awaits a matching row."))
    body.attach("synthetic-single", synthetic_lenses())
    require(body.distance == 2000 and body.store.read() == 5000, "Deferred restore")
    frames.append(record(body, "This profile only supports 2 m. The saved 5 m preference stays pending."))
    body.attach(SUPPORTED, LENSES)
    require(body.distance == 5000 and not body.active, "Delayed restore")
    frames.append(record(body, "The 17 mm profile admits 5 m. Snap stays off."))
    return frames


def stale_ack(native=False, stock=False):
    body = fixture(native, mode="S-AF + MF")
    tap(body, "CUSTOM_KEY", stock)
    frames = [record(body, "The 2 m request is waiting for its A3 reply.")]
    acknowledge(body, 0, stock, inhibited=True)
    require(body.status == "transfer_error", "A3 copy was inhibited")
    frames.append(record(body, "A3 returned success and 2 m from an old buffer. Zero bytes arrived."))
    body.observe(Op.STOP, value=1)
    query(body, stock=stock)
    require(body.status == "transfer_error", "D1 must not rescue a failed A3")
    frames.append(record(body, "Later evidence cannot rescue this failed attempt."))
    tap(body, "CUSTOM_KEY", stock)
    require(body.mode == "S-AF + MF" and body.status == "off", "Previous focus mode")
    frames.append(record(body, "Fn1 clears the error and restores the previous focus mode."))
    return frames


def workflows(native=False, stock=False):
    return {
        "Seven distances · Stop and reply": sweep(native, stock),
        "Switch, remount and bank": interruptions(native, stock),
        "Menu, dials and restart": setup_scenario(native, stock),
        "Stale A3 reply": stale_ack(native, stock),
    }


def lens_preview(native=False, stock=False):
    """The partial profile exists only in this test and the differential fixtures."""
    table = synthetic_lenses()
    body = fixture(native)
    body.live_strip = True
    tap(body, "CUSTOM_KEY", stock)
    acknowledge(body, 0, stock)
    body.observe(Op.STOP, value=1)
    query(body, stock=stock)
    tap(body, "CUSTOM2_KEY", stock)
    require(body.status == "ready" and all(body.availability), "Nominal mount")
    frames = [record(body, "Fn2 opens the strip. All seven nominal 17 mm rows are present.")]
    mount = body.attach("synthetic-partial", table)
    require(body.status == "unavailable" and not body.picker, "Swap during Ready")
    frames.append(record(body, "Lens swap during Ready. The strip closes and S-AF returns."))
    drained_off(body)
    body.manual(mount, False, sequence=body.key_clock + 1)
    tap(body, "CUSTOM_KEY", stock)
    body.open_distance_menu()
    tap(body, "RIGHT_KEY", stock)
    require(not body.active and body.distance == 2000, "Highlight changed focus")
    frames.append(record(body, "Synthetic test lens. The AF/MF row highlights 3 m without applying it."))
    tap(body, "OK_KEY", stock)
    require(body.status == "unavailable" and not body.trace.oracle.attempt, "Missing menu row")
    frames.append(record(body, "OK rejects the missing 3 m row. The last accepted value remains 2 m."))
    tap(body, "CUSTOM_KEY", stock)
    tap(body, "CUSTOM_KEY", stock)
    tap(body, "CUSTOM2_KEY", stock)
    require(body.status == "pending" and body.trace.oracle.target.position == 300, "Wrong lens pulse")
    frames.append(record(body, "Fn1 starts a fresh request after dismissal. Fn2 shows the same grey entries."))
    tap(body, "RIGHT_KEY", stock)
    require(body.distance == body.picker.distance == 5000 and body.status == "pending", "Missing row")
    frames.append(record(body, "One step from 2 m skips the missing 3 m row and requests 5 m."))
    tap(body, "LEFT_KEY", stock)
    tap(body, "LEFT_KEY", stock)
    require(body.distance == 1000 and body.status == "pending", "Minimum boundary")
    attempt = body.trace.oracle.attempt
    tap(body, "LEFT_KEY", stock)
    require(body.distance == body.picker.distance == 1000 and body.trace.oracle.attempt == attempt,
            "Below minimum")
    frames.append(record(body, "Back through 2 m to 1 m. Another left step keeps the same request at the minimum."))
    tap(body, "MENU_KEY", stock)
    tap(body, "CUSTOM_KEY", stock)
    mount = body.attach("unidentified", table)
    drained_off(body)
    body.manual(mount, False, sequence=body.key_clock + 1)
    tap(body, "CUSTOM_KEY", stock)
    body.open_distance_menu()
    require(body.status == "unsupported" and not any(body.availability), "Unknown lens")
    frames.append(record(body, "Unknown lens. Even a fresh clear switch leaves every preset unavailable."))
    body.attach(SUPPORTED, table)
    require(body.status == "off" and not body.picker, "Stale lens notice")
    frames.append(record(body, "The 17 mm is back. The previous lens notice clears and Snap stays off."))
    body.attach(None)
    saved = body.store.record
    body.open_setup()
    for key in ("UP_KEY", "RIGHT_KEY", "OK_KEY"):
        tap(body, key, stock)
    require(not body.assigned and body.store.record == saved and body.status == "off", "Stock shortcuts")
    frames.append(record(body, "With no lens, OK returns both shortcuts to stock and keeps the saved distance."))
    return frames


def safety_preview(native=False, stock=False):
    """The stock replay still supplies only key and transport boundaries."""
    from snap_focus_controller import SafetySnapshot

    override = replace(LENSES[0], source="SD",
                       rows=tuple(row for row in PROFILES if row.preset_mm != 3000))
    body = fixture(native, profiles=(*LENSES, override))
    body.live_strip = True
    frames = []

    def sample(touch=0, bracket=0, *, message=0, drained=True, covered=True):
        levels = (touch, 0, bracket)
        snapshot = SafetySnapshot(body.trace.oracle.session, levels, levels, 0, covered, drained, True)
        require(not body.observe_safety(snapshot, sequence=body.key_clock + 1, message=message),
                "Stock observation claimed")

    def capture(status, text):
        require(body.status == status and body.source == "SD", (body.status, status))
        frames.append(record(body, text))

    body.open_distance_menu()
    capture("off", "The matching SD table replaces BIN. The missing 3 m slot stays grey.")
    tap(body, "MENU_KEY", stock)
    sample(covered=False)
    capture("off", "Coverage lapses while idle. The earlier sample and clearance expire.")
    sample()
    body.manual(body.trace.oracle.session, False, sequence=body.key_clock + 1)
    tap(body, "CUSTOM_KEY", stock)
    capture("pending", "A fresh drained sample and manual clearance let Fn1 start focusing.")
    tap(body, "CUSTOM_KEY", stock)
    sample(1, 1)
    tap(body, "CUSTOM_KEY", stock)
    capture("touch_shutter", "Both settings are On. Touch shutter takes priority.")
    sample(0, 1)
    capture("focus_bracketing", "Touch shutter is Off. Focus bracketing still blocks Snap.")
    sample()
    capture("off", "Both settings are Off. The notice clears without a press.")
    body.manual(body.trace.oracle.session, False, sequence=body.key_clock + 1)
    tap(body, "CUSTOM_KEY", stock)
    capture("pending", "With fresh manual clearance, one Fn1 press starts a new request.")
    sample(2)
    capture("touch_shutter", "Touch AF is enabled. Release cannot be excluded for 427 = 2.")
    sample()
    sample(drained=False, message=2)
    capture("off", "Pending work invalidates clearance silently while Snap is off.")
    tap(body, "CUSTOM_KEY", stock)
    capture("unavailable", "The bracket count is zero but a lens request is still pending.")
    sample()
    body.reconcile_focus()
    body.manual(body.trace.oracle.session, False, sequence=body.key_clock + 1)
    tap(body, "CUSTOM_KEY", stock)
    tap(body, "CUSTOM_KEY", stock)
    tap(body, "CUSTOM2_KEY", stock)
    capture("pending", "After drain, reconciliation and fresh clearance, Fn1 starts a new SD request.")
    acknowledge(body, 0, stock)
    body.observe(Op.STOP, value=1)
    query(body, stock=stock)
    capture("ready", "The strip and the status identify the same TEST profile.")
    sample(message=59)
    capture("unavailable", "An isolated touch release withdraws Ready and closes the strip.")
    return frames


def lock_preview(native=False, stock=False):
    """Controller replay with a UI clock independent of transport ticks."""
    from snap_focus_locks import Binding

    body = fixture(native)
    tap(body, "CUSTOM_KEY", stock)
    acknowledge(body, 0, stock)
    body.observe(Op.STOP, value=1)
    query(body, stock=stock)
    exposure = Binding(7, profile=1)
    generation = body.key_clock + 1
    for edge, call in (("down", "AEL1"), ("up", "AEL0")):
        result = body.lock_edge(0x94, exposure, sequence=body.key_clock+1, generation=generation, edge=edge)
        require(not result.consumed and result.calls == (call,), result)
    frames = [record(body, "A stock exposure hold still works. The distance stays confirmed.")]
    notice = body.locks.notice

    def capture(ms, description, *, blocked=False):
        display = body.display(ui_ms=ms)
        row = record(body, description)
        require(bool(display.notice) == blocked, "Unexpected notice lifetime")
        if blocked:
            row.update(notice=display.notice, remaining=notice.until-ms)
        frames.append(row)

    menus = ((1, "enu", "English", True), (1, "enu", "No room for text", False))
    for index, (mode, tag, label, fits) in enumerate(menus):
        notice.language(mode, tag)
        notice.fits = fits
        base = 2000 * index
        focus = Binding(7, profile=2)
        mixed = Binding("mixed")
        for offset, binding, edge in ((0, focus, "down"), (300, focus, "repeat"),
                                      (400, focus, "up"), (500, mixed, "down"), (600, mixed, "up")):
            if edge == "down":
                generation = body.key_clock + 1
            result = body.lock_edge(0x94, binding, generation=generation, sequence=body.key_clock+1,
                                    edge=edge, ui_ms=base+offset)
            require(result.consumed and not result.calls and body.status == "ready", result)
            if edge == "down":
                description = ("Focus lock alone was blocked. Exposure is unchanged."
                               if binding == focus else "The simulated actions cannot be separated. Both were blocked.")
                capture(base+offset, f"{label} · {description}", blocked=True)
        capture(base+1500, "One second has passed. Only the distance and status remain.")
    end = 2000 * len(menus)
    body.lock_edge(0x94, focus, sequence=body.key_clock+1, generation=body.key_clock+1, ui_ms=end)
    body.observe(Op.AFL_ON, seq=None)
    capture(end+100, "A separate focus lock request got through. The old confirmation is gone.")
    return frames
