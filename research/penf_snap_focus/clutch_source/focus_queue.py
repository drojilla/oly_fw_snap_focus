"""PEN-F 3101 diagnostic queue decisions and print arguments with synthetic lens state."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1] / "penf_snap_integration"),
                str(HERE.parents[2] / "tools")]

from check_focus_a3 import (ALLOC, CALLBACK, DISPATCH, GATE, OWNER, RETRY, SEND, SOURCE,
                            WORKER, after_allocation, diagnostics_off, half, u16)
from check_focus_display import label
from check_focus_landmarks import verify_preimages
from check_focus_status import LENS, REPLY, STACK, TRANSPORT, clock, evidence, lens_getter, word
from clutch_source.probe import CHANNEL, ram, skip
from deferred_switches.probe import SwitchPath, require
from evidence import STOCK, verify_stock
from penf_emulator import Region, firmware, image_region
from stock_inputs import ENTER, LEAVE


PRINT = 0x6002331E
PRINTS = (
    ("STATUS", 0x601B6F13, 0x60166B59), ("RESULT", 0x601B6F21, 0x60166B69),
    ("ZM_ENC", 0x601B6F2F, 0x60166B79), ("FC_ENC", 0x601B6F3D, 0x60166B89),
    ("OBJ_DST", 0x601B6F4B, 0x60166B99),
)
WINDOWS = {
    "Live View selection": (0x601802CD, 0x60180323),
    "PANA branch": (0x6016372C, 0x6016374F),
    "PANA prefix": (0x60163A11, 0x60163A2D),
    "private count": (0x601638A7, 0x601638BD),
    "setup": (0x6015D261, 0x6015D271),
    "clutch configuration": (0x6015D04D, 0x6015D0B5),
    "setting": (0x6015D195, 0x6015D1D9),
    "AF and MF flags": (0x6015E5E2, 0x6015E632),
    "descriptor": (0x60161037, 0x60161059),
    "channel and ID": (0x601636DB, 0x6016372C),
    "ID predicate": (0x601639E1, 0x601639F9),
    "diagnostic": (0x60166AB1, 0x60166B99),
    "hex parser": (0x60188BFA, 0x60188C4F),
    "request and diagnostic callback": (0x6017BC8B, 0x6017BD75),
    "dispatch builder": (0x6015C32B, 0x6015C60F),
    "queue and completion": (0x60170610, 0x60170CD3),
    "classification": (0x6017615F, 0x601761C1),
    "enabled": (0x6015C90F, 0x6015C91C),
    "override": (0x601805AF, 0x601805B8),
    "option": (0x6015ED8B, 0x6015ED94),
    "variant": (0x601637F2, 0x60163801),
    "busy": (0x60159013, 0x6015901C),
    "type 3": (0x60170D7A, 0x60170D82),
    "worker and callback": (0x6017202E, 0x60172C6D),
    "channel flag": (0x60161313, 0x60161325),
    "reply slot": (0x601610B0, 0x601610E9),
    "submission": (GATE, 0x60175FF2),
    "D1 parser": (0x60162810, 0x60162875),
    "word reader": (0x60188CC7, 0x60188CD4),
    "type table": (0x601BD2A4, 0x601BD2D0),
    "selector table": (0x601BD3D0, 0x601BD5D0),
}


def allocate(path, size, address, resume):
    path.step(ALLOC)
    path.regs = after_allocation(path.runs[-1], size, address, resume)


def diagnostic(selector, *, id_prefix=1, pana_flag=1, channel=0x110A, state=0x8000, current=0,
               capability=1, present=True, first=0, second=0, option=0, zero_reply=False):
    """Compare LV selection and diagnostic delivery for the same synthetic ID prefix."""
    tokens = {3: b"0003", 11: b"b", 0x1003: b"1003"}
    # The high marker distinguishes a four-byte D1 reply from both B replies.
    reply = bytes(4) if zero_reply else half(400 if selector == 3 else 125) + bytes((0x47, 1))
    path = SwitchPath([
        *(image_region(name, *bounds, "r" if name.endswith("table") else "rx")
          for name, bounds in WINDOWS.items()),
        *lens_getter(present), *clock(), diagnostics_off(),
        ram("stack", WORKER - 768, bytes(800)),
        Region("ID", LENS + 0x240, half(id_prefix)),
        Region("PANA flag", LENS + 0x2114, bytes([pana_flag])),
        Region("count", LENS + 0x856C, bytes(1)),
        ram("LV gate", 0x6184E47C, half(0)), ram("LV selector", 0x6184E3E8, half(0)),
        Region("channel", CHANNEL, half(channel)),
        Region("capability", LENS + 0x8574, word(capability << 29)),
        Region("current", LENS + 0x85BC, word(current << 29)),
        Region("variant byte", LENS + 0x855E, bytes(1)),
        ram("state", LENS + 4, word(state)), ram("MF", 0xA1C3FE02, half(0)),
        ram("settings", 0x6184D740, bytes(2)), Region("parameter pointer", 0x6184D73C, word(0)),
        Region("argv", STACK, bytes(8) + word(STACK + 16) + word(STACK + 32)),
        Region("selector", STACK + 16, tokens[selector] + b"\0"),
        Region("argument", STACK + 32, b"000007D0\0" if selector == 3 else b"0\0"),
        ram("request", SOURCE, bytes(96)), ram("owner", OWNER, b"\xa5" * 148),
        ram("dispatch", DISPATCH, bytes(24)), ram("transport", TRANSPORT, bytes(44)),
        ram("channel fields", 0x6184D730, word(1) + half(0)),
        Region("override flag", 0x6184E482, bytes(1)),
        Region("option byte", 0x6184D81C, bytes([option])),
        Region("busy byte", 0x6184D6B1, bytes(1)),
        ram("queue", 0x6184E05C, half(0) + half(first) + half(second)),
        ram("active", 0x6184E0B8, word(0)), ram("retry", RETRY, half(0)),
        Region("prefix flag", 0x6184E01C, bytes(1)), ram("slot", 0x6184DFCC, b"\x01"),
        Region("reply", REPLY, reply), ram("AF stop", 0xA1C3FE00, half(0)),
        ram("encoder", LENS + 8, bytes(1)), ram("pulse", LENS + 0x24, bytes(4)),
        ram("time", LENS + 0x228, word(0)),
    ], dict(pc=0x6015D261, sp=WORKER, a2=LENS + 4), [])
    if path.step(0x6015D271, 0x600750EE) == 0x600750EE:
        path.require_args(d0=0xF8C1, mdr=0x6015D1B3)
        path.skip(1 - current)  # Keep the existing setting. No change command.
        path.step(0x6015D271)
    # Independent LV selection window. Stop before any submission, then remove its inputs.
    path.regs = dict(pc=0x601802CD, sp=WORKER, d0=1)
    path.step(0x60180323)
    lv = u16(path.data("LV selector"), 0)
    path.regions = [r for r in path.regions if r.name not in
                    ("ID", "PANA flag", "count", "LV gate", "LV selector")]
    path.replace_data("stack", bytes(800))
    path.regs = dict(pc=0x60166AB1, sp=WORKER, a0=STACK, d0=4)
    allocate(path, 96, SOURCE, 0x60166AE2)
    allocate(path, 148, OWNER, 0x6017BC94)
    allocate(path, 24, DISPATCH, 0x6015C529)
    skip(path, ENTER, 0x6017061A, 0x55, d0=3)
    require(path.data("owner")[16:20] == half(selector) + half(400 if selector == 3 else 0),
            "unexpected diagnostic parameters")
    path.step(LEAVE)
    path.require_args(d0=0x55)
    link = path.regs["mdr"]
    path.skip(0)
    packet = None
    reached_send = False
    if link == 0x60170A2B:
        allocate(path, 44, TRANSPORT, 0x60172040)
        allocate(path, 8192, REPLY, 0x601610CC)
        path.step(GATE)
        path.require_args(a0=TRANSPORT)
        packet = path.data("transport")[18:22].hex()
        reached_send = path.step(SEND, CALLBACK) == SEND
        path.require_args(a0=TRANSPORT)
        if reached_send:
            # Inject a buffered completion on a fresh stack. No controller execution.
            require(path.data("transport")[8:12] == word(CALLBACK), "callback")
            path.replace_data("stack", bytes(800))
            path.regs = dict(pc=CALLBACK, sp=WORKER, a0=TRANSPORT, d0=0)
        else:
            path.require_args(d0=0x650A)
        skip(path, 0x601610E9, 0x60172B14 if reached_send else 0x60172C48, a0=REPLY)
    else:
        require(link in (0x601708F5, 0x60170B9F), "unexpected queue exit")
        require(path.data("active") == word(0) and path.data("slot") == b"\x01", "queued")
    values = []
    for _, address, resume in PRINTS:
        path.step(PRINT)
        path.require_args(a0=address, mdr=resume)
        values.append(path.regs["d0"])
        path.skip(0)
    # Class conflicts only set status. The result area can retain its allocation pattern.
    untouched = link == 0x60170B9F
    require(values[2:] == ([0xA5A5, 0xA5A5, 0xA5A5A5A5] if untouched else [0, 0, 0]),
            ("unexpected encoder or distance", hex(link), values))
    return dict(selector=hex(selector), id_prefix=id_prefix, lv=hex(lv), settings=list(path.data("settings")),
                mf=u16(path.data("MF"), 0), queue_return=hex(link), packet=packet,
                reached_send=reached_send, status=values[0], result=values[1], obj_dst=values[4],
                pulse=u16(path.data("pulse"), 2), inputs=evidence(*path.runs)["inputs_sha256"])


def report():
    verified = verify_stock()
    for name, address, _ in PRINTS:
        require(label(address).split()[0] == name, "diagnostic label")
    cases = {
        "idle": {}, "first": dict(first=1), "second": dict(second=1),
        "absent": dict(present=False), "option": dict(option=1), "state_clear": dict(state=0),
        "first_state_clear": dict(first=1, state=0), "zero_reply": dict(zero_reply=True),
        "mf": dict(state=0x10008000), "first_mf": dict(first=1, state=0x10008000),
        "default_channel": dict(state=0x10008000, channel=0x0B0A),
        "default_current": dict(state=0x10008000, channel=0x0B0A, current=1),
        "current": dict(state=0x10008000, current=1),
        "zero_prefix": dict(state=0x10008000, current=1, id_prefix=0),
        "no_capability": dict(state=0x10008000, current=1, id_prefix=0, capability=0),
        "no_capability_idle": dict(current=1, id_prefix=0, capability=0),
        "pana_2": dict(id_prefix=2), "pana_3": dict(id_prefix=3),
        "pana_flag_clear": dict(id_prefix=2, pana_flag=0),
        "pana_first": dict(id_prefix=2, first=1),
        "pana_mf": dict(id_prefix=2, state=0x10008000, current=1),
        "pana_no_capability": dict(id_prefix=2, capability=0),
    }
    return dict(container_sha256=STOCK, verified=verified,
                windows=[dict(name=name, start=hex(a), end=hex(b),
                              sha256=sha256(image_region(name, a, b).data).hexdigest())
                         for name, (a, b) in WINDOWS.items()],
                cases={name: [diagnostic(s, **args) for s in (3, 11, 0x1003)]
                       for name, args in cases.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    if args.compare:
        baseline = (HERE / "focus-queue.json").read_bytes()
        verify_preimages(firmware(), json.loads(baseline)["windows"])
    output = json.dumps(report(), indent=2, sort_keys=True) + "\n"
    if args.compare:
        require(output.encode() == baseline, "Diagnostic queue evidence mismatch")
        print("Diagnostic queue evidence matches the saved report byte for byte.")
    else:
        sys.stdout.write(output)


if __name__ == "__main__":
    main()
