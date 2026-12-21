"""Bounded stock A3 and D1 observations. No claim about physical motion."""

from functools import lru_cache
from hashlib import sha256
from struct import pack, unpack_from

from stock_inputs import require
from check_focus_a3 import build_request, build_transport, deliver_result, half, process_response
from check_focus_callbacks import d1_handoff, ring_update
from check_focus_native import run_stock_d1_request
from check_focus_status import evidence, parse_status, response_bytes, status_request, stop_decisions
from check_focus_transport import INHIBIT, RECEIVE, activate, callback_input, deliver_packet
from snap_focus_calibration import PRESETS_MM
from snap_focus_model import encode_a3_distance


def a3_case(mm, prefix, inhibited=False):
    """Offer the wrong distance over an old, matching field in the negative control."""
    request = build_request(mm, prefix)
    desc = request.transport
    active, pending, submission = activate(desc)
    field = encode_a3_distance(mm)
    packet = bytes((0xB0 + prefix, 0xA3)) + half(field)
    require(desc[18:22] == active[10:14] == packet, "activation packet")
    old, offered = (field, 13) if inhibited else (13, field)
    bits = RECEIVE | INHIBIT if inhibited else RECEIVE
    updated, buffer, terminal, delivery = deliver_packet(
        desc, active, pending, half(old), half(offered), [(bits, 0)], not inhibited)
    require(buffer == half(field) and delivery["irq"]["copied"] == (0 if inhibited else 2),
            "A3 reply provenance")
    response, step = process_response(request, updated, buffer, 0, 0, delivery=terminal)
    returned = deliver_result(request, response)
    require(returned["status"] == 0 and returned["outer_value"] == (-1 if mm is None else mm),
            "synchronous result")
    return dict(mm=mm, field=field, packet=packet.hex(), copied=delivery["irq"]["copied"],
                status=returned["status"], result=returned["outer_value"],
                stages=[r["inputs_sha256"] for r in (
                    request.record, submission, delivery["irq"], delivery["notification"],
                    delivery["queue"], step, returned)])


@lru_cache(maxsize=1)
def d1_fixture():
    builder = run_stock_d1_request(1)
    desc, *runs = build_transport(0x6184E3B8, bytes.fromhex(builder["descriptor"]), 0)
    require(desc[18:22] == bytes.fromhex("d1ad0000"), "D1 packet")
    live, request = status_request(1)
    baseline, parser = parse_status(live, response_bytes(0x102, (100,)))
    return builder, desc, baseline, [evidence(builder, *runs)["inputs_sha256"],
                                     request["inputs_sha256"], parser["inputs_sha256"]]


def d1_case(pulse, flags, inhibited=False, *, previous=100):
    """Compare equal parser-visible data after a full or inhibited delivery."""
    builder, desc, baseline, setup = d1_fixture()
    sample = pack("<HBB", pulse, 0x47, flags)
    opposite = pack("<HBB", pulse ^ 4, 0x47, flags ^ 2)
    old, offered = (sample, opposite) if inhibited else (opposite, sample)
    updated, buffer, delivery = callback_input(desc, old, offered, inhibit=inhibited)
    require(buffer == sample and delivery["upper_count"] == 4 and
            delivery["copied"] == (0 if inhibited else 4), "D1 copy")
    data, handoff, parser = d1_handoff(builder, baseline, buffer, transport=updated)
    if parser["af_before"]:
        # Reproduce the original SF-013 transfer fixture separately. Its fixed
        # zero level is unsuitable as evidence of a write of zero by the setter.
        original, original_handoff, original_parser = d1_handoff(
            builder, baseline, buffer, transport=updated, initial_af=0)
        require((original, original_handoff, original_parser["af_level"]) ==
                (data, handoff, parser["af_level"]), "AF precharge changed transfer observations")
        parser = original_parser
    stop = stop_decisions(data)
    ring = ring_update(handoff, data, previous)
    require(stop["return_values"] == ([None, None] if flags & 2 else [0, 0]) and
            stop["slots"][0] == pulse == ring["current"], "unexpected D1 decision")
    return dict(pulse=pulse, flags=flags, previous=previous, returns=stop["return_values"],
                ring=ring["event"], timestamp=unpack_from("<I", data, 0x228)[0],
                descriptor_sha256=sha256(data).hexdigest(), delivery=delivery,
                stages=setup + [r["inputs_sha256"] for r in (parser, stop, ring)])


def lens_matrix():
    a3 = [a3_case(mm, prefix, inhibited)
          for mm in PRESETS_MM for prefix in (0, 1) for inhibited in (False, True)]
    d1 = []
    for pulse in (98, 99, 100, 101, 102):
        for flags in range(4):
            full, stale = (d1_case(pulse, flags, inhibited) for inhibited in (False, True))
            for field in ("descriptor_sha256", "returns", "timestamp", "ring", "stages"):
                require(full[field] == stale[field], field)
            d1.extend((full, stale))
    return dict(a3=a3, d1=d1)
