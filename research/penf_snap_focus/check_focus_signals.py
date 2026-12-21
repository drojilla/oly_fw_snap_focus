"""Bounded stock PEN-F E122 3101 switch, queue and UI observations."""

if __name__ == "__main__":
    raise SystemExit("Usage: sh research/penf_snap_focus/run_focus_checks.sh --compare")

from itertools import product
import struct

from check_focus_a3 import WORKER, half, u16
from check_focus_callbacks import PUBLISH, d1_handoff, lv_handoff, ring_prefix, update_regions
from check_focus_status import (
    capture, checked, evidence, response_bytes, status_request, stop_decisions, word,
)
from check_focus_transport import saved, stack
from penf_emulator import BASE, Region, firmware, image_region


AF_ON, AF_OFF, MF = 0x02001516, 0x02011516, 0x02021519
AF_LEVEL, MF_LEVEL = 0xA1C3FE00, 0x6184D758
QUEUE = 0x6184E234


def status_update(request, state, builder, low):
    """Use the stock Live View parser, optionally followed by a D1 reply."""
    data, handoff, lv = lv_handoff(request, response_bytes(state, (100,)))
    source = dict(lv=lv["inputs_sha256"])
    if low is not None:
        data, handoff, reply = d1_handoff(builder, data, bytes((100, 0, 0x47, low)))
        source.update(d1=reply["inputs_sha256"], af_before=reply["af_before"],
                      af_level=reply["af_level"])
    return data, handoff, source


def af_transition(request, builder, state, low, previous):
    data, handoff, source = status_update(request, state, builder, low)
    if low is not None:
        previous = source["af_level"]
    flags, = struct.unpack_from("<I", data, 4)
    if flags != (state if low is None else (state & ~0xFF) | low):
        raise AssertionError(flags)
    regions, first, load, decision = ring_prefix(handoff, data, 100)
    if decision["registers"]["pc"] != 0x6015D523 or capture(decision, "switch") != half(0):
        raise AssertionError("Unexpected event before AF switch check")
    run = checked([
        *saved(regions, decision),
        image_region("AF switch update", 0x6015D523, 0x6015D6CE),
        Region("AF level", AF_LEVEL, half(previous), "rw", True),
    ], decision["registers"], 0x6015D6CE, breakpoints=(PUBLISH,))
    regs = run["registers"]
    current = int(bool(flags & 0x20000001))
    event = None if previous == current else (AF_ON if current else AF_OFF)
    if (capture(run, "AF level") != half(current)
            or regs["pc"] != (PUBLISH if event else 0x6015D6CE)
            or event and (regs["d0"], regs["mdr"]) != (event, 0x6015D6CE)):
        raise AssertionError((flags, previous, current, regs))
    checks = stop_decisions(data)
    if checks["return_values"] != ([None, None] if flags & 2 else [0, 0]):
        raise AssertionError(checks)
    return dict(lv_state=hex(state), d1_byte=low, state=hex(flags), previous=previous,
                current=current, event=hex(event) if event else None, stop=checks,
                source=source, **evidence(first, load, decision, run))


def mf_transition(request, builder, state, low, mode, previous):
    data, handoff, source = status_update(request, state, builder, low)
    # Fixed channel 0. The four bytes at lens +0x240 are synthetic.
    regions = update_regions(handoff, data, 100, mode=mode, mf=previous)
    run = checked(regions, handoff["registers"], 0x6015D425, breakpoints=(PUBLISH,), limit=250)
    regs = run["registers"]
    current = int(mode == 1 and bool(data[4] & 1))
    event = MF if current != previous else None
    if (u16(capture(run, "cache"), 0x22) != current
            or regs["pc"] != (PUBLISH if event else 0x6015D425)
            or event and (regs["d0"], regs["mdr"]) != (MF, 0x6015D3B1)):
        raise AssertionError((state, low, mode, previous, regs))
    return dict(lv_state=hex(state), d1_byte=low, variant=mode, previous=previous,
                current=current, event=hex(event) if event else None, source=source,
                **evidence(run))


def switch_delivery(event, level, *, index=0, change=False, store=False):
    """Test the two dispatch paths, including a level change while work is pending."""
    mf = event == MF
    address = MF_LEVEL if mf else AF_LEVEL
    handler = 0x6015DF08 if mf else 0x6015DE71
    if not 0 <= index < 32:
        raise ValueError("Invalid switch queue index")
    queue = half(index) * 2 + bytes(32 * 8)
    regions = [
        image_region("event dispatcher", PUBLISH, 0x6015E42E),
        image_region("event tables", 0x601AE1BC, 0x601AE2BC, "r"),
        image_region("switch producer", 0x6017C7B0, 0x6017C7F9),
        Region("level", address, half(level), "rw", True),
        Region("pending events", 0x6184D7B4, bytes(44), "rw", True),
        Region("queue", QUEUE, queue, "rw", True), stack(),
    ]
    enter = checked(regions, dict(pc=PUBLISH, sp=WORKER, d0=event), 0x6015E0E6)
    # Model 0x60185629 returning 0 or 1. Its physical inputs are unknown.
    destination = (0x6015E359 if mf else 0x6015E29F) if store else 0x6017C7B0
    route = checked(saved(regions, enter),
                    dict(enter["registers"], pc=0x6015E0ED, d0=int(store)), destination)
    row = dict(event=hex(event), initial=level, service_result=int(store))
    if store:
        expected = bytearray(44)
        offset = 0x20 if mf else 0x14
        struct.pack_into("<I", expected, offset, event)
        struct.pack_into("<I", expected, 0x24, 1)
        if capture(route, "pending events") != expected or capture(route, "queue") != queue:
            raise AssertionError("Unexpected switch storage")
        return dict(row, pending_address=hex(0x6184D7B4 + offset), **evidence(enter, route))

    regs = route["registers"]
    if (regs["a0"], regs["a1"], regs["mdr"]) != (handler, address, 0x6015E42E):
        raise AssertionError(regs)
    setup = checked(saved(regions, route), regs, 0x6017C7B4)
    # Omit the service at 0x6017c7b4. Stop before the wake-up path.
    put = checked(saved(regions, setup), dict(setup["registers"], pc=0x6017C7BB), 0x6017C7F9)
    expected = bytearray(queue)
    struct.pack_into("<H", expected, 0, (index + 1) & 31)
    struct.pack_into("<II", expected, 4 + 8 * index, handler, address)
    if capture(put, "queue") != expected or capture(put, "level") != half(level):
        raise AssertionError("Unexpected switch queue contents")

    # The worker runs on its own stack. Only the pointed-to level can change.
    current = level ^ int(change)
    boundary = 0x6019BA34 if mf else 0x600424CF
    take = checked([
        image_region("switch consumer", 0x6017C779, 0x6017C7B0),
        image_region("switch callbacks", 0x6015DE71, 0x6015DF8A),
        Region("queue", QUEUE, capture(put, "queue")),
        Region("level", address, half(current)),
        Region("diagnostics", 0x6184E044, word(0)), stack(),
    ], dict(pc=0x6017C779, sp=WORKER), boundary)
    regs = take["registers"]
    expected_event = MF if mf else (AF_ON if current else AF_OFF)
    if (regs["a0"] != address or regs["d0"] != expected_event
            or mf and regs["d1"] != 1 - current):
        raise AssertionError(regs)
    # For a fixed producer and slot the only varying worker input must be
    # the contents of the pointed-to halfword. Keep its address and size.
    manifest = take["inputs"]
    fixed = [dict(region, sha256=None) if region["name"] == "level" else region
             for region in manifest["regions"]]
    worker = dict(take, inputs=dict(manifest, regions=fixed))
    return dict(row, slot=index, level_at_delivery=current, event_at_delivery=hex(regs["d0"]),
                producer_sha256=evidence(enter, route, setup, put)["inputs_sha256"],
                worker_fixed_sha256=evidence(worker)["inputs_sha256"],
                argument=regs["d1"] if mf else None, boundary=hex(boundary),
                **evidence(enter, route, setup, put, take))


def run_signal_checks(build_d1):
    stock = firmware()
    switch_label, = struct.unpack_from("<I", stock, 0x606D93E9 - BASE)
    if (switch_label != 0x60974F8A or
            not stock.startswith(b"AFStopSwitch ON!", switch_label - BASE)):
        raise AssertionError("Unexpected AF switch diagnostic")
    request, _ = status_request(1)
    builder = build_d1(1)
    af = [af_transition(request, builder, state, None, previous)
          for state, previous in product((0x100, 0x101, 0x102, 0x103, 0x20000100, 0x20000102),
                                         (0, 1))]
    af.extend(af_transition(request, builder, state, low, None)
              for state, low in product((0x100, 0x20000100), (0x80, 0x81, 0x82, 0x83)))
    mf = [mf_transition(request, builder, state, low, mode, previous)
          for (state, low), mode, previous in product(
              ((0x100, None), (0x101, None), (0x101, 0x80), (0x100, 0x81)), (0, 1), (0, 1))]
    deliveries = []
    for event, level in ((AF_ON, 1), (AF_OFF, 0), (MF, 0), (MF, 1)):
        for index in (0, 31):
            stable, changed = (switch_delivery(event, level, index=index, change=change)
                               for change in (False, True))
            for key in ("producer_sha256", "worker_fixed_sha256"):
                if stable[key] != changed[key]:
                    raise AssertionError((event, index, key))
            deliveries.extend((stable, changed))
        deliveries.append(switch_delivery(event, level, store=True))
    return dict(af_switch_updates=af, mf_switch_updates=mf, switch_deliveries=deliveries)
