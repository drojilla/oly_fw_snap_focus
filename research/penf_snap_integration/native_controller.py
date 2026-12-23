"""Assemble and execute the isolated Snap controller on GNU MN10300.

The Python builder emits one fixed function independently of event values.
The simulator performs all event decisions. No vendor code is mapped here.
"""

from dataclasses import fields
from functools import lru_cache
from struct import pack

from mn103 import Program
from protocol import INFINITY, Op, STATE_WORDS, State, Status
from lab_paths import add_inputs

add_inputs()
from penf_emulator import INITIAL_SP, WRAPPER, Region, execute

# Synthetic addresses, not proposed camera RAM.
CODE, CONTEXT, INPUT = 0x19000000, 0x20000000, 0x21000000
SAVED_REGS = dict(d2=0x22334455, d3=0x66778899, a2=0xAABBCCDD, a3=0x11223344)
SESSION_FIELDS = {"status", "last_seq", "session", "clear", "switch_seq", "mode_pending",
                  "focus_pending", "available", "sd", "levels", "monitored"}
ATTEMPT_FIELDS = tuple("s." + item.name for item in fields(State) if item.name not in SESSION_FIELDS)
QUERY_FIELDS = ("s.copy_ok", "s.pulse", "s.queued", "s.finished", "s.callback")


def check_clock(p):
    p.branch("s.attempt", "==", 0, "done")
    p.branch("s.status", "==", Status.TRANSFER_ERROR, "done")
    p.branch("s.status", "==", Status.TIMEOUT, "done")
    p.branch("e.now", "<", "s.now", "unavailable")
    p.set("s.now", "e.now")
    p.branch("e.now", ">=", "s.deadline", "timeout")


def safety(p):
    """Atomic stock observations. No key owner or setting writes."""
    p.label("safety")
    p.set("s.monitored", 1)
    p.branch("e.session", "!=", "s.session", "hazard")
    p.branch("s.session", "==", 0, "hazard")
    p.branch("s.mode_pending", "!=", 0, "hazard")
    p.branch("e.levels", ">=", 12, "hazard")
    p.branch("e.value", "==", 69, "refresh")
    # 57, 58, 59, escaped work or any unknown notice require drain + reconciliation.
    p.branch("e.value", ">", 1, "hazard")
    p.branch("e.value", "==", 1, "change")
    p.branch("e.levels", "==", "s.levels", "clock_only")
    p.label("change")
    p.set("s.levels", "e.levels")
    p.set("s.clear", 0)
    p.branch("s.attempt", "!=", 0, "reason")
    # Idle settings notices follow a coherent sample. Preserve all other
    # refusals. Neither Off nor a new reason grants switch clearance.
    p.branch("s.status", "<", Status.TOUCH_SHUTTER, "done")
    p.branch("s.available", "==", 0, "unsupported")
    p.branch("s.levels", "==", 0, "off")
    p.branch("s.levels", "==", 3, "off")
    p.jump("reason")
    p.label("hazard")
    p.set("s.monitored", 1)
    # An idle observation can lose coverage without reporting focus work.
    # Refresh leaves any earlier, unreconciled conflict intact.
    p.branch("s.attempt", "!=", 0, "conflict")
    p.branch("e.value", "<=", 1, "refresh")
    p.branch("e.value", "==", 69, "refresh")
    p.label("conflict")
    p.set("s.focus_pending", 1)
    p.label("refresh")
    p.set("s.levels", 12)
    p.set("s.clear", 0)
    p.branch("s.status", "==", Status.OFF, "done")
    p.jump("unavailable")


def dispatch(p):
    # Sequence values double as unique session, attempt and activation IDs.
    # Late evidence can revoke a confirmation without advancing last_seq.
    p.branch("e.seq", ">", "s.last_seq", "ordered")
    # MODE_DIAL through SLEEP are body-wide withdrawals, even when late.
    p.branch("e.op", "<", Op.MODE_DIAL, "late")
    p.branch("e.op", "<=", Op.SLEEP, "mode_indication")
    p.branch("e.op", "==", Op.AFL_ON, "takeover")
    p.branch("e.op", "==", Op.SAFETY, "hazard")
    p.jump("clock_only")
    p.label("late")
    # A late attachment at or after this mount can only invalidate it.
    p.branch("e.op", "!=", Op.ATTACH, "late_session")
    p.branch("s.session", "==", 0, "clock_only")
    p.branch("e.seq", "==", 0, "lost")
    p.branch("e.seq", ">=", "s.session", "lost")
    p.jump("clock_only")
    p.label("late_session")
    p.branch("e.session", "!=", "s.session", "clock_only")
    p.branch("e.op", "==", Op.SLOT, "clock")
    # Loss invalidates the entire mount, even before START or after DISABLE.
    p.branch("s.session", "==", 0, "clock_only")
    p.branch("e.op", "==", Op.LOST, "lost")
    p.branch("e.op", "!=", Op.SWITCH, "late_movement")
    p.branch("e.value", "==", 0, "clock_only")
    p.branch("e.seq", "==", 0, "switch")  # Unsequenced notice, current mount only.
    p.branch("e.seq", ">=", "s.switch_seq", "switch")
    # A newer clear cannot cover up an engagement during this selection.
    p.branch("s.clear_at_selection", "==", 0, "clock_only")
    p.branch("e.seq", "<", "s.clear_at_selection", "clock_only")
    p.jump("switch")

    p.label("late_movement")
    # Of the zero-ID records, only CALLBACK can reach this point.
    # Check time and exact attempt/query identity before closing it.
    p.branch("e.seq", "==", 0, "clock")
    p.branch("e.op", "!=", Op.MOVEMENT, "clock_only")
    p.branch("e.seq", "<", "s.attempt", "clock_only")
    p.branch("e.seq", "<", "s.stop", "clock_only")
    p.jump("clock")  # Check the current time and attempt ID before withdrawing.

    p.label("ordered")
    p.set("s.last_seq", "e.seq")
    p.branch("e.op", "<", Op.MODE_DIAL, "ordinary")
    p.branch("e.op", "==", Op.SAFETY, "safety")
    p.branch("e.op", "==", Op.PHOTO, "photo")
    p.branch("e.op", "==", Op.FOCUS_CLEAR, "reconcile")
    p.branch("e.op", "!=", Op.AFL_ON, "mode_indication")
    p.label("takeover")
    p.set("s.focus_pending", 1)
    p.set("s.clear", 0)
    p.branch("s.status", ">=", Status.UNSUPPORTED, "unavailable")
    p.branch("s.attempt", "!=", 0, "unavailable")
    p.jump("done")
    safety(p)
    p.label("reconcile")
    p.branch("s.levels", ">=", 12, "clock_only")
    p.branch("e.session", "!=", "s.session", "clock_only")
    p.set("s.focus_pending", 0)
    p.jump("clock_only")
    p.label("mode_indication")
    p.set("s.levels", 12)
    p.set("s.mode_pending", 1)
    p.set("s.clear", 0)
    p.branch("e.op", "!=", Op.SLEEP, "off")
    p.clear("s.session", "s.switch_seq", "s.available", "s.sd")
    p.jump("off")
    p.label("photo")
    p.clear("s.mode_pending", "s.clear")
    p.jump("off")
    p.label("ordinary")
    p.branch("e.op", "==", Op.DISABLE, "off")
    p.branch("e.op", "!=", Op.ATTACH, "check_session")
    p.set("s.session", "e.seq")
    p.set("s.switch_seq", "e.seq")
    p.set("s.levels", 12)
    p.clear("s.clear", "s.available", "s.sd")
    p.branch("e.sd", ">", 1, "attached")
    p.branch("e.value", "==", 0, "attached")
    p.branch("e.value", ">", 127, "attached")
    p.set("s.available", "e.value")
    p.set("s.sd", "e.sd")
    p.label("attached")
    p.branch("s.attempt", "!=", 0, "unavailable")
    p.jump("off")

    p.label("check_session")
    p.branch("e.session", "!=", "s.session", "clock_only")
    p.branch("e.op", "!=", Op.LOST, "switch")
    p.label("lost")
    p.set("s.levels", 12)
    p.clear("s.session", "s.clear", "s.switch_seq", "s.available", "s.sd")
    p.branch("s.attempt", "!=", 0, "unavailable")
    p.jump("off")

    p.label("switch")
    p.branch("e.op", "!=", Op.SWITCH, "active")
    p.set("s.clear", 0)
    p.branch("s.session", "==", 0, "done")
    p.branch("e.seq", "<=", "s.switch_seq", "switch_level")
    p.set("s.switch_seq", "e.seq")
    p.label("switch_level")
    p.branch("e.value", "==", 0, "clear")
    p.branch("s.attempt", "!=", 0, "unavailable")
    p.jump("done")
    p.label("clear")
    p.branch("s.levels", ">=", 12, "done")
    p.branch("s.mode_pending", "!=", 0, "done")
    p.branch("s.focus_pending", "!=", 0, "done")
    p.set("s.clear", 1)
    p.jump("clock")

    p.label("active")
    p.branch("e.op", "==", Op.START, "start")
    p.label("clock")
    check_clock(p)
    p.branch("e.attempt", "!=", "s.attempt", "done")
    for op in (Op.RETRY, Op.ACK, Op.STOP, Op.MOVEMENT, Op.QUERY):
        p.branch("e.op", "==", op, op.name.lower())
    p.branch("s.query", "==", 0, "done")
    p.branch("e.query", "!=", "s.query", "done")
    p.branch("e.op", "==", Op.SLOT, "slot")
    p.branch("s.finished", "!=", 0, "done")
    for op in (Op.COPY, Op.ENQUEUE, Op.EXPIRE, Op.CALLBACK):
        p.branch("e.op", "==", op, op.name.lower())
    p.jump("done")

    p.label("clock_only")
    # A rejected payload cannot preserve an expired confirmation. The event
    # contains the current adapter clock even when its source sequence is old.
    check_clock(p)
    p.jump("done")


def request(p):
    p.label("start")
    p.clear(*ATTEMPT_FIELDS)
    p.branch("s.mode_pending", "!=", 0, "unavailable")
    p.branch("s.focus_pending", "!=", 0, "unavailable")
    p.branch("s.session", "==", 0, "unavailable")
    p.branch("s.levels", ">=", 12, "unavailable")
    p.branch("e.value", ">", 1, "unavailable")
    p.branch("e.value", "!=", 1, "reason")
    p.branch("s.available", "==", 0, "unsupported")
    p.label("reason")
    # levels = 427 + 3 * 605 + 6 * 864. Touch wins when both are On.
    # Both entry paths have already excluded unknown levels (>= 12).
    for level in (0, 3):
        p.branch("s.levels", "==", level, "eligible")
    for level in (6, 9):
        p.branch("s.levels", "==", level, "focus_bracketing")
    p.jump("touch_shutter")
    p.label("eligible")
    p.branch("s.clear", "!=", 1, "unavailable")
    p.branch("e.calibration_session", "!=", "s.session", "unavailable")
    p.branch("e.calibration_mm", "!=", "e.mm", "unavailable")
    p.branch("e.target", ">", 65535, "unavailable")
    p.branch("e.tolerance", ">", 65535, "unavailable")
    p.branch("e.deadline", "<=", "e.now", "unavailable")
    # Only the SPEC presets. No truncation or arbitrary diagnostic values.
    for index, mm in enumerate((300, 500, 1000, 2000, 3000, 5000, INFINITY)):
        skip = f"skip_{mm}"
        p.branch("e.mm", "!=", mm, skip)
        p.set("s.field", 0xFFFF if mm == INFINITY else mm // 5)
        p.load(1 << index, 1)
        p.jump("submit")
        p.label(skip)
    p.jump("unavailable")

    p.label("submit")
    p.require_available()
    p.set("s.clear_at_selection", "s.switch_seq")
    for name in ("target", "tolerance", "deadline", "now"):
        p.set("s." + name, "e." + name)
    # START carries the row-capped limit. Apply the SF-005 one-pulse
    # floor only after validation. A retry retains this same window.
    p.branch("s.tolerance", "!=", 0, "attempt")
    p.set("s.tolerance", 1)
    p.jump("attempt")

    p.label("retry")
    p.branch("s.clear", "!=", 1, "unavailable")
    p.branch("s.success", "!=", 0, "done")
    p.branch("s.retries", ">=", 2, "error")
    p.add("s.retries", "s.retries", 1)
    p.label("attempt")
    p.set("s.attempt", "e.seq")
    p.set("s.stop", 0)
    p.jump("pending")

    p.label("ack")
    p.branch("s.success", "!=", 0, "done")
    p.branch("e.value", "!=", 0, "error")
    p.branch("e.copied", "!=", 2, "error")
    p.branch("e.echo", "!=", "s.field", "error")
    p.set("s.success", 1)
    p.jump("done")

    p.label("stop")
    # Ignore idle reports before success, leaving room for the first post-ACK stop.
    p.branch("s.success", "!=", 1, "done")
    p.branch("e.value", "!=", 1, "done")
    p.branch("s.stop", "!=", 0, "done")
    p.set("s.stop", "e.seq")
    p.jump("done")

    p.label("movement")
    p.clear("s.stop", "s.query", *QUERY_FIELDS)
    p.jump("pending")


def feedback(p):
    p.label("query")
    p.branch("s.success", "!=", 1, "done")
    p.set("s.query", "e.seq")
    p.clear(*QUERY_FIELDS)
    p.jump("pending")

    p.label("copy")
    # Require one full live copy and a matching independent pulse decode.
    p.branch("s.copy_ok", "!=", 0, "expire")
    p.branch("e.copied", "!=", 4, "expire")
    p.branch("e.upper_count", "!=", 4, "expire")
    p.branch("e.pulse", ">", 65535, "expire")
    p.branch("e.pulse", "!=", "e.reply_pulse", "expire")
    p.set("s.pulse", "e.pulse")
    p.set("s.copy_ok", 1)
    p.jump("done")

    p.label("enqueue")
    # 0 = no evidence, 1 = attempts only, 2 = accepted after the copy.
    p.branch("s.queued", "==", 2, "done")
    p.set("s.queued", 1)
    p.branch("e.value", "!=", 0, "done")
    p.branch("s.copy_ok", "!=", 1, "done")
    p.set("s.queued", 2)
    p.jump("done")

    p.label("expire")
    p.set("s.finished", 1)
    p.jump("pending")

    p.label("callback")
    p.set("s.finished", 1)
    p.branch("e.seq", "==", 0, "pending")
    p.branch("e.value", "!=", 0, "pending")
    p.branch("s.copy_ok", "!=", 1, "pending")
    p.branch("s.queued", "==", 1, "pending")
    p.branch("s.stop", "==", 0, "pending")
    p.branch("s.stop", ">=", "s.query", "pending")
    p.set("s.callback", "e.seq")
    # Both sums fit in 17 bits. Avoid unsigned subtraction at pulse zero.
    p.sum_below("s.pulse", "s.tolerance", "s.target", "outside")
    p.sum_below("s.target", "s.tolerance", "s.pulse", "outside")
    p.branch("s.clear", "!=", 1, "unavailable")
    p.set("s.status", Status.READY)
    p.jump("done")

    for status in (Status.UNSUPPORTED, Status.TOUCH_SHUTTER, Status.FOCUS_BRACKETING):
        p.label(status.name.lower())
        p.set("s.status", status)
        p.jump("retire")
    p.label("retire")
    p.clear(*ATTEMPT_FIELDS)
    p.jump("done")

    p.label("outside")
    p.set("s.status", Status.OUT_OF_TOLERANCE)
    p.jump("done")

    p.label("slot")
    p.branch("s.callback", "==", 0, "done")
    p.branch("s.status", "==", Status.TIMEOUT, "done")
    p.branch("e.seq", "<=", "s.callback", "done")
    p.branch("e.pulse", "==", "s.pulse", "done")
    p.set("s.callback", 0)
    p.jump("pending")


@lru_cache(maxsize=1)
def controller():
    p = Program()
    dispatch(p)
    request(p)
    feedback(p)
    for label, status in (("pending", Status.PENDING), ("timeout", Status.TIMEOUT),
                          ("error", Status.TRANSFER_ERROR), ("off", Status.OFF),
                          ("unavailable", Status.UNAVAILABLE)):
        p.label(label)
        if label in ("off", "unavailable"):
            p.clear(*ATTEMPT_FIELDS)
        p.set("s.status", status)
        p.jump("done")
    p.label("done")
    return p.finish()


def inputs_for(state, event):
    """Map only the controller, caller, exact records and minimal stack."""
    code = controller()
    wrapper = b"\xdd" + pack("<i", CODE - WRAPPER) + b"\0\4"
    inputs = event.pack_for_controller()
    regs = dict(SAVED_REGS, pc=WRAPPER, sp=INITIAL_SP, a0=CONTEXT, a1=INPUT)
    regions = [
        Region("caller", WRAPPER, wrapper, "rx"),
        Region("controller", CODE, code, "rx"),
        Region("state", CONTEXT, state.pack(), "rw", True),
        Region("event", INPUT, inputs),
        Region("stack", INITIAL_SP - 4, bytes(8), "rw"),
    ]
    return regions, regs, WRAPPER + len(wrapper)


def run_event(state, event):
    """Call the function with an exact state region and a read-only event."""
    return check_return(execute(*inputs_for(state, event), limit=500))


def check_return(result):
    out = result["registers"]
    if (result["fault"] or result["status"] != "returned" or out["sp"] != INITIAL_SP
            or any(out[k] != v for k, v in SAVED_REGS.items())):
        raise AssertionError((result["status"], result["fault"], hex(out["pc"])))
    data = bytes.fromhex(next(m["hex"] for m in result["memory"] if m["name"] == "state"))
    updated = State(*STATE_WORDS.unpack(data))
    if updated.status != out["d0"]:
        raise AssertionError("Controller status register and context disagree")
    return updated
