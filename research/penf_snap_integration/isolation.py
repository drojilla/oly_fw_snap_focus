"""Exercise fail-closed simulator mappings and observe guarded preference changes."""

from dataclasses import replace

from body import Body, DistanceStore, SUPPORTED
from evidence import digest
from native_controller import (CODE, CONTEXT, INITIAL_SP, INPUT, WRAPPER,
                               Region, check_return, execute, inputs_for)
from protocol import Event, Op, State
from workflow import drained_off, PROFILES, PULSES, acknowledge, query, require, tap
from penf_color_controls_probe import BANKS


def faults():
    checks = [
        ("event", "read", INPUT + 4), ("state", "write", CONTEXT + 4),
        ("stack", "write", INITIAL_SP), ("controller", "execute", CODE),
        ("caller", "execute", WRAPPER),
    ]
    rows = []
    for name, access, address in checks:
        regions, regs, end = inputs_for(State(), Event(Op.ATTACH, 1, 1))
        index = next(i for i, r in enumerate(regions) if r.name == name)
        if name == "event":
            regions.pop(index)
        else:
            regions[index] = replace(regions[index], permissions="r")
        result = execute(regions, regs, end, limit=500)
        fault = result["fault"]
        require(result["status"] == "memory_fault" and fault["access"] == access
                and fault["address"] == address, (name, fault))
        rows.append((name, fault))
    return rows


def protected_preferences(banks):
    """Replay changes between real bulk store/recall helpers over a read-only bank snapshot."""
    store = DistanceStore()
    body = Body(store=store, mode="C-AF", assigned=True)
    lens = body.attach(SUPPORTED, PROFILES)
    drained_off(body)
    body.manual(lens, False, sequence=1)
    tap(body, "CUSTOM_KEY")
    for mm in PULSES:
        body.select(mm)
        acknowledge(body, 0, False)
        body.observe(Op.STOP, value=1)
        query(body)
        require(body.status == "ready" and store.read() == mm, "Preference before recall")
    body.change_mode("MF", bank="C4")
    body.restart()
    require(store.read() is None and not body.active and body.distance == 2000, "Restart")
    body.attach(SUPPORTED, PROFILES)
    require(body.distance is None and not body.active, "Deferred infinity preference")
    before = digest(banks)
    state = State()
    records = []
    for event, expected in body.trace.history:
        regions, regs, end = inputs_for(state, event)
        regions.append(Region("saved banks", BANKS, banks, "r", True))
        result = execute(regions, regs, end, limit=500)
        state = check_return(result)
        require(state.name == expected, "Guarded state mismatch")
        captured = next(row for row in result["memory"] if row["name"] == "saved banks")
        banks = bytes.fromhex(captured["hex"])
        require(digest(banks) == before, "Bank guard mismatch")
        records.append((event.seq, state.name, digest(state.pack()), before))
    return banks, records
