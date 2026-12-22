"""Run bounded PEN-F 3101 stock focus probes with synthetic hardware state."""
from importlib.util import find_spec
import json
import struct

if __name__ == "__main__" and find_spec("penf_emulator") is None:
    raise SystemExit("Usage: sh research/penf_snap_focus/run_focus_checks.sh --compare")

from check_focus_a3 import run_a3_checks
from check_focus_display import run_display_checks
from check_focus_expiry import run_expiry_checks
from check_focus_pending import run_pending_checks
from check_focus_queue import run_queue_checks
from check_focus_signals import run_signal_checks
from check_focus_stop import run_stop_checks
from check_focus_timers import run_timer_checks
from check_focus_transport import run_transport_checks
from check_focus_wait import run_wait_checks
from check_focus_callbacks import RING_BOUNDARIES, ring_event, run_callback_checks
from check_focus_status import capture, checked, evidence, run_status_checks
from penf_emulator import Region, call_function, execute, image_region
from snap_focus_calibration import Calibration, PRESETS_MM
from snap_focus_model import encode_a3_distance
from snap_focus_controller import SnapFocusController

ENTRY = 0x6017BCC1
STOP = 0x6017BCE0
MODE = 0x18002000
INPUT = 0x18003000
OUTPUT = 0x18004000
WORD_MARKER = 0x12345AA5


def run_case(mode, value, expected):
    regions = [
        image_region("distance conversion", ENTRY, STOP),
        Region("mode", MODE, struct.pack("<H", mode)),
        Region("request", INPUT + 12, struct.pack("<i", value)),
        Region("destination", OUTPUT + 2, b"\xa5\xa5", "rw", True),
    ]
    result = execute(regions, dict(pc=ENTRY, a1=MODE, a2=INPUT, a3=OUTPUT),
                     STOP, limit=30)
    if result["fault"] or result["registers"]["pc"] != STOP:
        raise AssertionError(result)
    capture = next(row for row in result["memory"] if row["name"] == "destination")
    actual = int.from_bytes(bytes.fromhex(capture["hex"]), "little")
    if actual != expected:
        raise AssertionError((mode, value, actual, expected))
    return dict(mode=mode, value=value, encoded=actual,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_distance_response(raw, expected):
    entry = 0x6017296D
    stop = 0x60172994
    response_pointer = INPUT + 0x100
    stack = 0x18005000
    regions = [
        image_region("distance response decode", entry, stop),
        Region("stack argument", stack + 8, struct.pack("<I", response_pointer)),
        Region("response pointer", response_pointer, struct.pack("<I", INPUT)),
        Region("response distance", INPUT + 4, struct.pack("<H", raw)),
        Region("output pointer", MODE, struct.pack("<I", OUTPUT)),
        Region("decoded distance", OUTPUT + 84, struct.pack("<I", WORD_MARKER), "rw", True),
    ]
    result = execute(regions, dict(pc=entry, sp=stack, a3=MODE), stop, limit=30)
    if result["fault"] or result["registers"]["pc"] != stop:
        raise AssertionError(result)
    capture = next(row for row in result["memory"] if row["name"] == "decoded distance")
    actual = int.from_bytes(bytes.fromhex(capture["hex"]), "little", signed=True)
    if actual != expected:
        raise AssertionError((raw, actual, expected))
    return dict(raw=raw, seed=WORD_MARKER, millimeters=actual,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def check_unmodeled_access(result, pc, address, access, size):
    fault = result["fault"]
    if (result["status"] != "memory_fault" or not fault or result["registers"]["pc"] != pc
            or fault["pc"] != pc or fault["size"] != size
            or fault["address"] != address or fault["access"] != access):
        raise AssertionError(result)
    return dict(pc=hex(pc), address=hex(address), access=access, size=size,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_transport(prefix, encoded, *, operation=0xA3, model_mmio=True):
    entry, stop = 0x6017D6B6, 0x6017D6E5
    packed = struct.pack("<BBH", prefix, operation, encoded)
    stack = 0x18005000
    regions = [
        image_region("transport packing", entry, stop),
        Region("active descriptor pointer", 0x6184E33C, struct.pack("<I", INPUT)),
        Region("request bytes", INPUT + 10, packed),
        Region("stack spill", stack + 20, bytes(4), "rw"),
    ]
    if model_mmio:
        regions.append(Region("modeled MMIO register", 0x9BB00044, bytes(4), "rw", True))
    result = execute(regions, dict(pc=entry, sp=stack), stop, limit=30)
    if not model_mmio:
        return check_unmodeled_access(result, 0x6017D6DF, 0x9BB00044, "write", 4)
    if result["fault"] or result["registers"]["pc"] != stop:
        raise AssertionError(result)
    capture = next(row for row in result["memory"] if row["name"] == "modeled MMIO register")
    if bytes.fromhex(capture["hex"]) != packed:
        raise AssertionError((prefix, encoded, capture))
    return dict(prefix=prefix, encoded=encoded, register_bytes=capture["hex"],
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_transport_status(raw, expected):
    entry, stop = 0x601810EC, 0x60181141
    stack = 0x18005000
    regions = [
        image_region("transport status conversion", entry, stop),
        Region("status slot", stack + 28, struct.pack("<H", raw), "rw", True),
    ]
    result = execute(regions, dict(pc=entry, sp=stack), stop, limit=50)
    if result["fault"] or result["registers"]["pc"] != stop:
        raise AssertionError(result)
    capture = result["memory"][0]
    actual = int.from_bytes(bytes.fromhex(capture["hex"]), "little")
    if actual != expected:
        raise AssertionError((raw, actual, expected))
    return dict(raw_status=raw, callback_status=actual,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_a1_sample(pulse, flags, raw_distance, prior_state, clock_register):
    entry, stop = 0x60162875, 0x60162929
    stack, clock = 0x18005000, 0x98900074
    descriptor = bytearray(0x22c)
    struct.pack_into("<I", descriptor, 4, prior_state)
    reply = struct.pack("<HBBHB", pulse, flags, 0x12, raw_distance, 0x34)
    regions = [
        image_region("A1 parser prefix", entry, stop),
        image_region("little-endian reader", 0x60188CC7, 0x60188CD4),
        image_region("clock reader", 0x60022EE7, 0x60022F00),
        Region("stack", stack, bytes(0x100), "rw"),
        Region("response", INPUT, reply),
        Region("lens descriptor pointer", 0xA1C40090, struct.pack("<I", OUTPUT)),
        Region("lens descriptor", OUTPUT, bytes(descriptor), "rw", True),
        Region("modeled clock register", clock, struct.pack("<I", clock_register)),
    ]
    result = execute(regions, dict(pc=entry, d0=INPUT, sp=stack + 0x80),
                     stop, limit=150)
    if result["fault"] or result["registers"]["pc"] != stop:
        raise AssertionError(result)
    data = bytes.fromhex(result["memory"][0]["hex"])
    actual = dict(
        pulse=struct.unpack_from("<H", data, 0x26)[0],
        valid_pulses=data[0x24],
        distance=struct.unpack_from("<i", data, 0x0c)[0],
        state=struct.unpack_from("<I", data, 4)[0],
        state_time=struct.unpack_from("<I", data, 0x228)[0],
    )
    expected = dict(pulse=pulse, valid_pulses=1,
                    distance=-1 if raw_distance == 0xffff else raw_distance * 5,
                    state=(prior_state & ~8) | (flags << 3),
                    state_time=0x3fffffff - clock_register)
    if actual != expected:
        raise AssertionError((actual, expected))
    return dict(reply=reply.hex(), fields=actual,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_focus_descriptor(entry, prefix, *, distance=None):
    stop, stack = 0x60172741, 0x18005000
    frame = bytearray(28)
    struct.pack_into("<I", frame, 8, OUTPUT)
    struct.pack_into("<I", frame, 20, OUTPUT + 20)
    struct.pack_into("<I", frame, 24, OUTPUT + 21)
    descriptor = bytes([0xa5]) * 22
    if distance is None:
        code = [image_region("AD constructor branches", 0x60172290, 0x60172327)]
        expected = bytes([prefix, 0xad, 0, 0])
    else:
        code = [image_region("A3 prefix", 0x60172268, 0x60172273),
                image_region("A3 operation", 0x601724A9, 0x601724B1)]
        descriptor = descriptor[:20] + struct.pack("<H", distance)
        expected = struct.pack("<BBH", prefix, 0xA3, distance)
    regions = [
        *code,
        Region("stack arguments", stack, bytes(frame)),
        Region("descriptor", OUTPUT, descriptor, "rw", True),
    ]
    result = execute(regions, dict(pc=entry, sp=stack, d2=prefix),
                     stop, limit=30)
    if result["fault"] or result["registers"]["pc"] != stop:
        raise AssertionError(result)
    data = bytes.fromhex(result["memory"][0]["hex"])
    expected = descriptor[:18] + expected
    if data != expected:
        raise AssertionError((entry, data.hex(), expected.hex()))
    return dict(entry=hex(entry), descriptor_bytes=data[18:].hex(),
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_d1_ad_reply(flag):
    entry, stop = 0x601728D7, 0x6015E5E2
    stack = 0x18005000
    frame = bytearray(20)
    struct.pack_into("<I", frame, 8, MODE)
    struct.pack_into("<I", frame, 16, MODE + 4)
    regions = [
        image_region("D1 reply handler", entry, 0x60172925),
        Region("stack", stack, bytes(frame), "rw"),
        Region("request and reply pointer", MODE, struct.pack("<I", INPUT) + b"\xd1"),
        Region("reply", INPUT, bytes([0, 0, 0x47, flag])),
        Region("result pointer", MODE + 8, struct.pack("<I", OUTPUT)),
        Region("result bytes", OUTPUT + 82, bytes(2), "rw", True),
    ]
    selector = 0x1002
    result = checked(regions, dict(pc=entry, sp=stack, d2=selector, a3=MODE + 8), stop, limit=50)
    copied = capture(result, "result bytes")
    regs = result["registers"]
    if (copied != bytes([0x47, flag]) or regs["d0"] != flag & 1
            or regs["mdr"] != 0x60172925):
        raise AssertionError((flag, copied, regs))
    before = 1 - (flag & 1)
    setter = checked([
        image_region("D1 flag setter", stop, 0x6015E5EB),
        Region("AF level", 0xA1C3FE00, struct.pack("<H", before), "rw", True),
    ], regs, regs["mdr"], limit=16)
    level, = struct.unpack("<H", capture(setter, "AF level"))
    if level != regs["d0"]:
        raise AssertionError((flag, level))
    return dict(raw_flag=flag, selector=selector, forwarded_bit=regs["d0"],
                copied=copied.hex(), af_before=before, af_level=level,
                destination=hex(setter["registers"]["pc"]), **evidence(result, setter))


def run_prefix_selection(channel_word, channel_flag, expected):
    entry, stop = 0x60172092, 0x601720B4
    stack = 0x18005000
    regions = [
        image_region("prefix decision", entry, stop),
        image_region("channel state predicate", 0x601636DB, 0x601636FA),
        image_region("channel flag getter", 0x60161313, 0x60161325),
        Region("stack", stack, bytes(0x100), "rw"),
        Region("descriptor channel", INPUT, bytes(2)),
        Region("channel state", 0xA1C492D0, struct.pack("<H", channel_word)),
        Region("channel flag", 0x6184E01C, bytes([channel_flag])),
    ]
    result = execute(regions, dict(pc=entry, sp=stack + 0x80, a3=INPUT),
                     stop, limit=50)
    if result["fault"] or result["registers"]["pc"] != stop:
        raise AssertionError(result)
    actual = result["registers"]["d2"]
    if actual != expected:
        raise AssertionError((channel_word, channel_flag, actual, expected))
    return dict(channel_word=channel_word, channel_flag=channel_flag, prefix=actual,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_transport_gate(prefix, operation, request_type, lens_flags, expected, *, initial=0):
    entry, stop = 0x60175F6B, 0x60175FD7
    request = struct.pack("<H2xBB", request_type, prefix, operation)
    regions = [
        image_region("transport gate", entry, stop),
        Region("request fields", INPUT + 14, request),
        Region("lens flags", MODE + 4, struct.pack("<I", lens_flags)),
    ]
    result = execute(regions, dict(pc=entry, a3=INPUT, a2=MODE, d2=initial),
                     stop, limit=65)
    if result["fault"] or result["registers"]["pc"] != stop:
        raise AssertionError(result)
    actual = result["registers"]["d2"]
    if actual != expected:
        raise AssertionError((prefix, operation, request_type, lens_flags, actual, expected))
    return dict(prefix=prefix, operation=operation, request_type=request_type,
                lens_flags=lens_flags, decision=actual,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_lens_status_flag(raw, channel_argument):
    entry, stop = 0x60161188, 0x601611C4
    stack = 0x18005000
    alternate = 0x6184DD94
    regions = [
        image_region("lens status prefix", entry, stop),
        image_region("little-endian reader", 0x60188CC7, 0x60188CD4),
        Region("stack", stack, bytes(0x100), "rw"),
        Region("lens pointer", 0xA1C40090, struct.pack("<I", OUTPUT)),
        Region("main status", OUTPUT + 4, struct.pack("<I", WORD_MARKER), "rw", True),
        Region("alternate status", alternate, struct.pack("<I", WORD_MARKER), "rw", True),
        Region("modeled response", INPUT, struct.pack("<H", raw)),
    ]
    result = execute(regions, dict(pc=entry, sp=stack + 0x80, a2=INPUT,
                                   d3=channel_argument), stop, limit=70)
    if result["fault"] or result["registers"]["pc"] != stop:
        raise AssertionError(result)
    fields = {r["name"]: int.from_bytes(bytes.fromhex(r["hex"]), "little")
              for r in result["memory"]}
    expected = raw | 0x8000
    if fields != ({"main status": WORD_MARKER, "alternate status": expected}
                  if channel_argument else
                  {"main status": expected, "alternate status": WORD_MARKER}):
        raise AssertionError((raw, channel_argument, fields))
    return dict(raw=raw, channel_argument=channel_argument, fields=fields,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_lens_getter(channel, presence, expected):
    regions = [
        image_region("presence getter", 0x60158FE1, 0x60158FEE),
        Region("presence states", 0xA1C3FDEC, struct.pack("<HH", *presence)),
        Region("primary pointer", 0xA1C40090, struct.pack("<I", INPUT)),
        Region("secondary pointer", 0xA1C492D4, struct.pack("<I", OUTPUT)),
    ]
    result = call_function(0x60160FB1, 0x60160FDF, 0x80, 8,
                           regions, {"d0": channel}, limit=70)
    actual = result["registers"]["a0"]
    if result["fault"] or result["status"] != "returned" or actual != expected:
        raise AssertionError((channel, presence, actual, expected, result["fault"]))
    return dict(channel=channel, presence=presence, descriptor=actual,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_clear_presence(channel, expected):
    presence_address = 0xA1C3FDEC
    inputs = [Region("presence states", presence_address,
                     struct.pack("<HH", 1, 1), "rw", True)]
    result = call_function(0x60159005, 0x60159013, 0, 0, inputs,
                           {"d0": channel}, limit=30)
    if result["fault"] or result["status"] != "returned":
        raise AssertionError(result)
    actual = struct.unpack("<HH", bytes.fromhex(result["memory"][0]["hex"]))
    if actual != expected:
        raise AssertionError((channel, actual, expected))
    return dict(channel=channel, presence=actual,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_lens_descriptor_reset():
    template = bytes(range(256)) * 2 + bytes(range(56))
    original = bytes([0xa5]) * (len(template) + 8)
    regions = [
        Region("main lens pointer", 0xA1C40090, struct.pack("<I", OUTPUT)),
        Region("descriptor template", 0xA1C3FE04, template),
        Region("lens descriptor", OUTPUT, original, "rw", True),
    ]
    result = call_function(0x601612A4, 0x601612BE, 0, 0, regions, {}, limit=1000)
    if result["fault"] or result["status"] != "returned":
        raise AssertionError(result)
    updated = bytes.fromhex(result["memory"][0]["hex"])
    expected = original[:4] + template + original[-4:]
    if updated != expected:
        raise AssertionError("Descriptor copy extent or boundary bytes changed")
    return dict(copied_bytes=len(template), start_offset=4,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_completion_boundary(status):
    entry, stop = 0x6017D43C, 0x6017D460
    request = struct.pack("<IIHBB", 0, MODE, 0, 0xb1, 0xa3)
    regions = [
        image_region("completion before callback", entry, stop),
        Region("descriptor pointer", 0x6184E33C, struct.pack("<I", INPUT)),
        Region("active marker", 0x6184E360, struct.pack("<I", INPUT), "rw", True),
        Region("last command", 0x6184E36C, bytes(2), "rw", True),
        Region("request", INPUT, request),
    ]
    result = execute(regions, dict(pc=entry, d2=status), stop, limit=40)
    if result["fault"] or result["registers"]["pc"] != stop:
        raise AssertionError(result)
    captures = {row["name"]: row["hex"] for row in result["memory"]}
    regs = result["registers"]
    if captures != {"active marker": "00000000", "last command": "b1a3"}:
        raise AssertionError(captures)
    if (regs["a0"], regs["a1"], regs["d0"]) != (INPUT, MODE, status):
        raise AssertionError(regs)
    return dict(status=status, captures=captures, callback=regs["a1"],
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_request_callback_boundary(status):
    entry, stop = 0x6015C5E4, 0x6015C5F0
    regions = [
        image_region("request callback lookup", entry, stop),
        Region("parent callback field", INPUT + 4, struct.pack("<I", MODE)),
    ]
    result = execute(regions, dict(pc=entry, a2=INPUT, d2=status),
                     stop, limit=20)
    if result["fault"] or result["registers"]["pc"] != stop:
        raise AssertionError(result)
    regs = result["registers"]
    if (regs["a0"], regs["a1"], regs["d0"]) != (INPUT, MODE, status & 0xffff):
        raise AssertionError(regs)
    return dict(status=status, callback_status=regs["d0"],
                parent=regs["a0"], callback=regs["a1"],
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_reused_request_payload(first_halfword, second_halfword):
    entry, stop = 0x601607A4, 0x6016084E
    regions = [
        image_region("copy queued focus parameters", entry, 0x601607BF),
        Region("pending request pointer", 0x6184D9B8, struct.pack("<I", INPUT)),
        Region("pending request fields", INPUT + 36,
               struct.pack("<HH", first_halfword, second_halfword)),
        Region("new request parameters", OUTPUT + 12, b"\xa5" * 4, "rw", True),
    ]
    result = execute(regions, dict(pc=entry, a2=OUTPUT), stop, limit=30)
    if result["fault"] or result["registers"]["pc"] != stop:
        raise AssertionError(result)
    data = bytes.fromhex(result["memory"][0]["hex"])
    if struct.unpack("<HH", data) != (first_halfword, second_halfword):
        raise AssertionError(data.hex())
    return dict(copied=data.hex(), engine_sha256=result["engine_sha256"],
                inputs=result["inputs"])


def run_d1_pulse_update(entry, end, reply, prior_state):
    descriptor = bytearray(0x22c)
    struct.pack_into("<I", descriptor, 4, prior_state)
    struct.pack_into("<i", descriptor, 12, 123456)
    regions = [
        image_region("little-endian reader", 0x60188CC7, 0x60188CD4),
        image_region("clock reader", 0x60022EE7, 0x60022F00),
        Region("response", INPUT, reply),
        Region("lens pointer", 0xA1C40090, struct.pack("<I", OUTPUT)),
        Region("lens descriptor", OUTPUT, bytes(descriptor), "rw", True),
        Region("modeled clock", 0x98900074, struct.pack("<I", 12)),
    ]
    result = call_function(entry, end, 0x80, 8, regions, {"d0": INPUT}, limit=150)
    if result["fault"] or result["status"] != "returned":
        raise AssertionError(result)
    data = bytes.fromhex(result["memory"][0]["hex"])
    actual = (struct.unpack_from("<I", data, 4)[0], data[8],
              struct.unpack_from("<i", data, 12)[0], data[36],
              struct.unpack_from("<H", data, 38)[0],
              struct.unpack_from("<I", data, 0x228)[0])
    pulse, encoder, flags = struct.unpack("<HBB", reply)
    expected = ((prior_state & ~0xff) | flags, encoder, 123456, 1,
                pulse, 0x3fffffff - 12)
    if actual != expected:
        raise AssertionError((hex(entry), actual, expected))
    return dict(entry=hex(entry), reply=reply.hex(), state=actual[0],
                distance=actual[2], pulse=actual[4],
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_d1_feedback_dispatch(prefix, selector, expected):
    entry, exit_pc = 0x601728D7, 0x60172925
    stack = 0x18005000
    frame = bytearray(20)
    struct.pack_into("<I", frame, 8, MODE)
    struct.pack_into("<I", frame, 16, MODE + 4)
    regions = [
        image_region("feedback dispatch", entry, exit_pc),
        Region("stack", stack - 16, bytes(16) + bytes(frame), "rw"),
        Region("request and reply pointer", MODE,
               struct.pack("<I", INPUT) + bytes([prefix])),
        Region("reply bytes", INPUT, bytes.fromhex("7d004701")),
        Region("result pointer", MODE + 8, struct.pack("<I", OUTPUT)),
        Region("reply result bytes", OUTPUT + 82, bytes.fromhex("a55a"), "rw", True),
    ]
    result = execute(regions, dict(pc=entry, sp=stack, d2=selector, a3=MODE + 8),
                     exit_pc, limit=50, breakpoints=(0x60162875, 0x60162810,
                                                    0x6015E5E2))
    actual = result["registers"]["pc"]
    if result["fault"] or actual != expected:
        raise AssertionError((prefix, selector, actual, result["fault"]))
    pair = capture(result, "reply result bytes").hex()
    if pair != ("4701" if (prefix, selector) == (0xD1, 0x1002) else "a55a"):
        raise AssertionError((prefix, selector, pair))
    return dict(prefix=prefix, selector=selector, destination=hex(actual), result_bytes=pair,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_b0_b1_callback(prefix, operation, selector):
    entry, stop = 0x601727CE, 0x60172B0D
    stack, wire, parent, response = 0x18005000, MODE, INPUT, 0x18006000
    frame = bytearray(32)
    struct.pack_into("<I", frame, 12, wire)
    transfer = bytearray(44)
    struct.pack_into("<I", transfer, 0, parent)
    transfer[18:22] = bytes([prefix, operation, 0, 0])
    struct.pack_into("<I", transfer, 28, response)
    owner = bytearray(24)
    struct.pack_into("<I", owner, 16, OUTPUT)
    regions = [
        image_region("response callback", entry, stop),
        Region("stack", stack, bytes(frame), "rw"),
        Region("transfer descriptor", wire, bytes(transfer)),
        Region("parent descriptor", parent, bytes(owner), "rw"),
        Region("response buffer", response, bytes.fromhex("7d004781aabbccdd")),
        Region("retry counter", 0x6184E068, b"\xa5\xa5", "rw", True),
        Region("result", OUTPUT, struct.pack("<H", selector) + b"\xa5" * 118, "rw", True),
    ]
    result = execute(regions, dict(pc=entry, sp=stack, d3=0), stop, limit=300)
    if result["fault"] or result["registers"]["pc"] != stop:
        raise AssertionError(result)
    captures = {row["name"]: bytes.fromhex(row["hex"]) for row in result["memory"]}
    data = captures["result"]
    if (data[80:84] != bytes.fromhex("7d000000")
            or data[84:88] != bytes(4) or data[88:104] != bytes(16)
            or captures["retry counter"] != bytes(2)
            or result["registers"]["d2"] != selector):
        raise AssertionError(data.hex())
    return dict(prefix=prefix, copied_response=data[80:104].hex(),
                value_compared_in_d1_branch=result["registers"]["d2"],
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_ad_transport_parameter(prefix, operation, parameter, expected):
    entry, stop = 0x60181334, 0x601813A7
    getter = 0x601864F7
    stack = 0x18005000
    regions = [
        image_region("transport parameter dispatch", entry, stop),
        image_region("transport parameter getter", getter, 0x60186500),
        Region("transport prefix", MODE, bytes([prefix])),
        Region("operation", INPUT, bytes([operation])),
        Region("stack", stack - 32, bytes(44) + struct.pack("<I", INPUT), "rw"),
        Region("stored parameter", 0x6184EF88, struct.pack("<H", parameter)),
        Region("transfer parameter", MODE + 18, b"\xa5\xa5", "rw", True),
    ]
    result = execute(regions, dict(pc=entry, sp=stack, d3=MODE, a3=MODE),
                     stop, limit=70)
    if result["fault"] or result["registers"]["pc"] != stop:
        raise AssertionError(result)
    capture = next(row for row in result["memory"] if row["name"] == "transfer parameter")
    actual = int.from_bytes(bytes.fromhex(capture["hex"]), "little")
    if actual != expected:
        raise AssertionError((prefix, operation, actual, expected))
    return dict(prefix=prefix, operation=operation, parameter=parameter, actual=actual,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_transport_parameter_mmio(parameter, delay):
    entry, boundary = 0x6017D913, 0x6017DB17
    stack = 0x18005000
    stack_base = stack - 64
    result = execute([
        image_region("transport call", entry, 0x6017D92B),
        image_region("callee prologue", 0x6017DB0D, boundary),
        Region("transport parameter", INPUT + 18, struct.pack("<H", parameter)),
        Region("stack", stack_base, bytes(88), "rw", True),
    ], dict(pc=entry, sp=stack, a0=INPUT), boundary, limit=40)
    if result["fault"] or result["registers"]["pc"] != boundary:
        raise AssertionError(result)
    callee_sp = result["registers"]["sp"]
    stack_capture = next(row for row in result["memory"] if row["name"] == "stack")
    stack_bytes = bytes.fromhex(stack_capture["hex"])
    actual_parameter = struct.unpack_from("<H", stack_bytes, callee_sp + 32 - stack_base)[0]
    if actual_parameter != parameter:
        raise AssertionError((parameter, actual_parameter))

    # Resume with synthetic elapsed ticks and a baseline delay of one.
    pack, stop = 0x6017DB3C, 0x6017DB6D
    packed = execute([
        image_region("delay calculation and register packing", pack, stop),
        Region("callee stack after prologue", stack_base, stack_bytes),
        Region("active descriptor pointer", 0x6184E33C, struct.pack("<I", INPUT)),
        Region("descriptor delay", INPUT + 50, bytes(2), "rw", True),
        Region("isolated register", 0x9BB0015C, bytes(4), "rw", True),
    ], dict(pc=pack, sp=callee_sp, d0=100, d2=delay + 100, a2=1),
        stop, limit=50)
    if packed["fault"] or packed["registers"]["pc"] != stop:
        raise AssertionError(packed)
    captures = {row["name"]: bytes.fromhex(row["hex"]) for row in packed["memory"]}
    value = int.from_bytes(captures["isolated register"], "little")
    expected = max(parameter, delay, 1)
    if value != expected or captures["descriptor delay"] != struct.pack("<H", expected):
        raise AssertionError((parameter, delay, value))
    return dict(parameter=parameter, remaining_delay=delay, register=value,
                engine_sha256=packed["engine_sha256"],
                inputs=[result["inputs"], packed["inputs"]])


def run_af_stop_transition(previous, active, expected_event):
    entry, stop, publish = 0x6015D690, 0x6015D6CE, 0x6015E0E5
    stack = 0x18005000
    result = execute([
        image_region("AF stop transition", entry, stop),
        Region("stack", stack - 32, bytes(48), "rw"),
        Region("cached switch state", 0xA1C3FE00,
               struct.pack("<H", previous), "rw", True),
    ], dict(pc=entry, sp=stack, d0=0x20000000 if active else 0),
        stop, limit=40, breakpoints=(publish,))
    registers = result["registers"]
    expected_pc = publish if expected_event is not None else stop
    if result["fault"] or registers["pc"] != expected_pc:
        raise AssertionError(result)
    capture = next(row for row in result["memory"] if row["name"] == "cached switch state")
    state = int.from_bytes(bytes.fromhex(capture["hex"]), "little")
    event = registers["d0"] if registers["pc"] == publish else None
    if state != int(active) or event != expected_event:
        raise AssertionError((previous, active, state, event))
    return dict(previous=previous, active=active, state=state, event=event,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_d1_callback_gate(status, has_reply, expected_pc, *, reply=bytes.fromhex("7d004781")):
    entry = 0x601727C5
    parser, no_reply, transport_error = 0x60162810, 0x60172B14, 0x60172B7B
    stack, wire, parent, response = 0x18005000, MODE, INPUT, 0x18006000
    frame = bytearray(32)
    struct.pack_into("<I", frame, 12, wire)
    transfer = bytearray(44)
    struct.pack_into("<I", transfer, 0, parent)
    transfer[18:22] = bytes.fromhex("d1ad0000")
    struct.pack_into("<I", transfer, 28, response if has_reply else 0)
    owner = bytearray(24)
    struct.pack_into("<I", owner, 16, OUTPUT)
    initial = struct.pack("<H", 0x1003) + b"\xa5" * 118
    result = execute([
        image_region("callback and D1 parser dispatch", entry, 0x601728F3),
        Region("stack", stack - 32, bytes(32) + bytes(frame), "rw"),
        Region("transfer descriptor", wire, bytes(transfer)),
        Region("parent descriptor", parent, bytes(owner), "rw"),
        Region("response", response, reply),
        Region("retry counter", 0x6184E068, b"\xa5\xa5", "rw"),
        Region("result", OUTPUT, initial, "rw", True),
    ], dict(pc=entry, sp=stack, d3=status), 0x601728F3,
        limit=220, breakpoints=(parser, no_reply, transport_error))
    actual = result["registers"]["pc"]
    if result["fault"] or actual != expected_pc:
        raise AssertionError(result)
    capture = next(row for row in result["memory"] if row["name"] == "result")
    data = bytes.fromhex(capture["hex"])
    if actual == parser:
        if data[80:84] != reply[:2] + bytes(2) or result["registers"]["d0"] != response:
            raise AssertionError(data.hex())
    elif data != initial:
        raise AssertionError(data.hex())
    return dict(status=status, has_reply=has_reply, destination=hex(actual),
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_d1_receive_copy(copy_inhibited, expected, *,
                        initial=b"\xa5" * 6, wire=bytes.fromhex("7d004781fefe")):
    entry, stop = 0x6017DD81, 0x6017DE8A
    stack = 0x18005000
    descriptor = bytearray(44)
    struct.pack_into("<I", descriptor, 0, MODE)
    descriptor[10:12] = bytes.fromhex("d1ad")
    struct.pack_into("<I", descriptor, 40, OUTPUT)
    regions = [
        image_region("receive extraction", entry, stop),
        Region("stack", stack, bytes(16), "rw"),
        Region("active descriptor pointer", 0x6184E33C, struct.pack("<I", INPUT)),
        Region("trace flags", 0x6184E044, bytes(4)),
        Region("active descriptor", INPUT, bytes(descriptor), "rw", True),
        Region("reply destination", OUTPUT, initial, "rw", True),
    ]
    if wire is not None:
        regions.append(Region("simulated receive registers", 0x9BB000D8, wire))
    result = execute(regions, dict(pc=entry, sp=stack, d0=int(copy_inhibited), a3=0x5AA5),
                     stop, limit=150)
    if wire is None:
        return check_unmodeled_access(result, 0x6017DE71, 0x9BB000D8, "read", 1)
    if result["fault"] or result["registers"]["pc"] != stop:
        raise AssertionError(result)
    captures = {row["name"]: bytes.fromhex(row["hex"]) for row in result["memory"]}
    count = struct.unpack_from("<H", captures["active descriptor"], 36)[0]
    reply = captures["reply destination"].hex()
    copied_count = result["registers"]["a3"]
    active_parent = struct.unpack_from("<I", captures["active descriptor"], 0)[0]
    active_reply = struct.unpack_from("<I", captures["active descriptor"], 40)[0]
    expected_copied_count = 0 if copy_inhibited else 4
    if (count != 4 or copied_count != expected_copied_count
            or active_parent != MODE or active_reply != OUTPUT or reply != expected):
        raise AssertionError((count, copied_count, active_reply, reply))
    return dict(copy_inhibited=copy_inhibited, count=count, copied_count=copied_count,
                active_parent=active_parent, active_reply=active_reply, reply=reply,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_d1_receive_gate(status, controller_state, expected):
    entry, extract = 0x6017D0E3, 0x6017DD81
    stop, stack = 0x6017D165, 0x18005000
    result = execute([
        image_region("D1 receive dispatch", entry, stop),
        Region("stack", stack - 32, bytes(48), "rw"),
        Region("active descriptor pointer", 0x6184E33C, struct.pack("<I", INPUT)),
        Region("active command", INPUT + 10, bytes.fromhex("d1ad")),
        Region("simulated controller state", 0x9BB00014, struct.pack("<I", controller_state)),
    ], dict(pc=entry, sp=stack, d0=status), stop, limit=80,
        breakpoints=(extract, 0x6017D0FC, 0x6017D111))
    registers = result["registers"]
    actual = registers["d0"] if registers["pc"] == extract else None
    expected_pc = extract if expected is not None else (
        0x6017D111 if status & 0x00100000 else 0x6017D0FC)
    if (result["fault"] or result["status"] != "breakpoint"
            or registers["pc"] != expected_pc or actual != expected):
        raise AssertionError((status, controller_state, expected, result))
    return dict(status=status, controller_state=controller_state, extraction_argument=actual,
                destination=hex(registers["pc"]), engine_sha256=result["engine_sha256"],
                inputs=result["inputs"])


def run_error_conversion(status):
    """Stop before the hardware service. Test the arithmetic in a fresh register file."""
    entry, stop = 0x6017D0BA, 0x6017D0E0
    stack = 0x18005000
    prefix = checked([
        image_region("error setup", 0x6017D0A9, entry),
        Region("stack", stack - 64, bytes(96), "rw"),
        Region("channel flags", 0x6184E36F, bytes(2), "rw"),
    ], dict(pc=0x6017D0A9, d0=status, d2=0xA55A, sp=stack), 0x6017D472, limit=16)
    regs = prefix["registers"]
    if (regs["mdr"], regs["d2"], regs["d3"]) != (entry, 0, status):
        raise AssertionError(regs)
    # Assume d2 and d3 survive the omitted service. No IRQ, stack or MMIO
    # state crosses this gap. The arithmetic ends before the return.
    converted = checked([image_region("isolated error conversion", entry, stop)],
                        dict(pc=entry, d0=0xA55A, d2=regs["d2"], d3=regs["d3"]), stop, limit=40)
    actual = converted["registers"]["d0"]
    expected = (status & 3) | ((status & 0x100) >> 6) | ((status & 0x1000) >> 9)
    if actual != expected:
        raise AssertionError((status, actual, expected))
    return dict(status=status, d2=regs["d2"], d3=regs["d3"], entry=hex(entry), stop=hex(stop),
                result=actual, **evidence(prefix, converted))


def run_completion_dispatch(status, controller_state, code, completes, *, packet=b"\xd1\xad"):
    entry, complete, early_return = 0x6017CFDF, 0x6017D34E, 0x6017D003
    stack = 0x18005000
    result = execute([
        image_region("D1 completion dispatch", entry, 0x6017D071),
        Region("stack", stack - 32, bytes(48), "rw"),
        Region("active descriptor pointer", 0x6184E33C, struct.pack("<I", INPUT)),
        Region("accumulated status", 0x6184E364, struct.pack("<I", status), "rw"),
        Region("active command", INPUT, bytes(10) + packet.ljust(39, b"\0")),
        Region("simulated controller registers", 0x9BB00008,
               bytes(12) + struct.pack("<I", controller_state), "rw"),
    ], dict(pc=entry, sp=stack, d2=code, d3=0x1103, a2=0x9BB00008),
        early_return, limit=120, breakpoints=(complete,))
    registers = result["registers"]
    expected_pc = complete if completes else early_return
    if result["fault"] or registers["pc"] != expected_pc:
        raise AssertionError(result)
    actual = registers["d0"] if completes else None
    if completes and actual != code:
        raise AssertionError((status, controller_state, code, actual))
    return dict(status=status, controller_state=controller_state, preloaded=code, completion_code=actual,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_d1_upper_completion(raw, count, expected):
    entry, callback = 0x60180F61, 0x60172799
    stack = 0x18005000
    descriptor = bytearray(44)
    struct.pack_into("<I", descriptor, 8, callback)
    descriptor[18:20] = bytes.fromhex("d1ad")
    struct.pack_into("<H", descriptor, 24, count)
    result = execute([
        image_region("upper completion", entry, 0x6018114B),
        Region("stack", stack - 96, bytes(128), "rw"),
        Region("request descriptor", INPUT, bytes(descriptor)),
        Region("debug flags", 0x6184E044, bytes(4)),
        Region("completion options", 0x6184E604, struct.pack("<H", 1) + bytes(18)),
    ], dict(pc=entry, sp=stack, a0=INPUT, d0=raw), callback, limit=120)
    registers = result["registers"]
    if (result["fault"] or registers["pc"] != callback
            or registers["d0"] != expected or registers["a0"] != INPUT):
        raise AssertionError(result)
    return dict(raw_status=raw, count=count, callback_status=registers["d0"],
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_d1_reply_pointer_binding(reply_address):
    entry, stop = 0x601813B0, 0x6018140F
    stack = 0x18005000
    parent = bytearray(44)
    struct.pack_into("<I", parent, 28, reply_address)
    # Keep the parent's other pointer distinct to detect offset confusion.
    struct.pack_into("<I", parent, 36, MODE + 0x100)
    seeded = bytearray(52)
    for offset in (24, 32, 40):
        struct.pack_into("<I", seeded, offset, WORD_MARKER)
    result = execute([
        image_region("transport buffer binding", entry, stop),
        Region("stack argument", stack + 16, struct.pack("<I", INPUT)),
        Region("parent descriptor", INPUT, bytes(parent)),
        Region("active descriptor", OUTPUT, bytes(seeded), "rw", True),
        Region("command prefix", MODE, b"\xd1"),
    ], dict(pc=entry, sp=stack, a3=OUTPUT, d3=MODE), stop, limit=70)
    if result["fault"] or result["registers"]["pc"] != stop:
        raise AssertionError(result)
    capture = next(row for row in result["memory"] if row["name"] == "active descriptor")
    active = bytes.fromhex(capture["hex"])
    pointers = tuple(struct.unpack_from("<I", active, offset)[0] for offset in (24, 32, 40))
    if pointers != (reply_address, MODE + 0x100, reply_address):
        raise AssertionError((reply_address, pointers))
    return dict(reply_address=reply_address, seed=WORD_MARKER, active_pointers=pointers,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_d1_reused_reply(copy_inhibited, wire_hex, expected_pulse):
    previous_reply = bytes.fromhex("64004781")
    wire = bytes.fromhex(wire_hex)
    expected_reply = previous_reply if copy_inhibited else wire
    extraction = run_d1_receive_copy(
        copy_inhibited, expected_reply.hex(), initial=previous_reply, wire=wire,
    )
    parsed = run_d1_pulse_update(
        0x60162810, 0x60162875, bytes.fromhex(extraction["reply"]), 0x100,
    )
    if parsed["pulse"] != expected_pulse:
        raise AssertionError((extraction, parsed))
    return dict(extraction=extraction, parsed=parsed)


def run_d1_reply_after_completion(controller_status, expected_copy_argument, expected_pulse):
    controller_state = 0
    gate = run_d1_receive_gate(controller_status, controller_state, expected_copy_argument)
    previous_reply = bytes.fromhex("64004781")
    wire_reply = bytes.fromhex("7d004781")
    expected_reply = previous_reply if expected_copy_argument else wire_reply
    extraction = run_d1_receive_copy(
        gate["extraction_argument"], expected_reply.hex(),
        initial=previous_reply, wire=wire_reply,
    )
    completion = run_completion_dispatch(controller_status, controller_state, 0, True)
    upper = run_d1_upper_completion(completion["completion_code"], extraction["count"], 0)
    reply = bytes.fromhex(extraction["reply"])
    dispatch = run_d1_callback_gate(upper["callback_status"], True, 0x60162810, reply=reply)
    parsed = run_d1_pulse_update(0x60162810, 0x60162875, reply, 0x100)
    if parsed["pulse"] != expected_pulse:
        raise AssertionError((controller_status, parsed["pulse"], expected_pulse))
    # Both variants match their synthetic target pulse. Copy evidence is what
    # decides whether the controller may accept the parser's result.
    controller = SnapFocusController()
    controller.observe_lens("fixture", "session-1", available=1 << 3)
    controller.safety(0)
    controller.manual_clearance("session-1")
    _, target = controller.begin(
        2000, Calibration("fixture", 2000, expected_pulse, 0),
        tolerance=0, now=0, deadline=100, sequence=1,
    )
    controller.complete_a3(target, 0, 2, now=1)
    query = controller.activate_query(target, 4, now=1)
    copied = query.response_copied(5, extraction["copied_count"], parsed["pulse"])
    controller.complete_query(query, dispatch["status"], copied, now=2, stop=target.motion_stopped(3), sequence=6)
    readiness_state = controller.state(2)
    expected_state = "pending" if expected_copy_argument else "ready"
    if readiness_state != expected_state:
        raise AssertionError((controller_status, readiness_state, expected_state))
    return dict(gate=gate, extraction=extraction, completion=completion,
                upper=upper, dispatch=dispatch, parsed=parsed, readiness=readiness_state)


def run_transport_activation(prefix, operation, busy):
    entry, accepted, occupied = 0x6017CDD8, 0x6017CE7A, 0x6017CE0D
    previous = MODE
    state = struct.pack("<II", previous if busy else 0, 0x01100000)
    result = execute([
        image_region("transport activation", entry, accepted),
        Region("active descriptor pointer", 0x6184E33C, struct.pack("<I", previous), "rw", True),
        Region("busy pointer and accumulated status", 0x6184E360, state, "rw", True),
        Region("transfer bookkeeping", 0x6184E371, b"\xa5" * 9, "rw", True),
        Region("debug flags", 0x6184E044, bytes(4)),
        Region("incoming command", INPUT + 10, bytes([prefix, operation])),
    ], dict(pc=entry, a2=INPUT), accepted, limit=60, breakpoints=(occupied,))
    registers = result["registers"]
    if result["fault"] or registers["pc"] != (occupied if busy else accepted):
        raise AssertionError(result)
    captures = {row["name"]: bytes.fromhex(row["hex"]) for row in result["memory"]}
    active, = struct.unpack("<I", captures["active descriptor pointer"])
    owner, status = struct.unpack("<II", captures["busy pointer and accumulated status"])
    expected = (previous, previous, 0x01100000) if busy else (INPUT, INPUT, 0)
    if (active, owner, status) != expected:
        raise AssertionError((active, owner, status))
    bookkeeping = captures["transfer bookkeeping"]
    if bookkeeping != (b"\xa5" * 9 if busy else bytes(9)):
        raise AssertionError(bookkeeping.hex())
    return dict(prefix=prefix, operation=operation, busy=busy,
                active=active, owner=owner, status=status,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_transport_callback_handoff(prefix, operation, status):
    entry, callback = 0x6017D43C, 0x60181499
    descriptor = bytearray(12)
    struct.pack_into("<II", descriptor, 0, MODE, callback)
    descriptor[10:12] = bytes([prefix, operation])
    stack = 0x18005000
    result = execute([
        image_region("controller callback handoff", entry, 0x6017D462),
        Region("stack", stack - 16, bytes(32), "rw"),
        Region("active descriptor pointer", 0x6184E33C, struct.pack("<I", INPUT), "rw", True),
        Region("controller busy pointer", 0x6184E360, struct.pack("<I", INPUT), "rw", True),
        Region("last command", 0x6184E36C, b"\xa5\xa5", "rw", True),
        Region("active descriptor", INPUT, bytes(descriptor)),
    ], dict(pc=entry, sp=stack, d2=status), callback, limit=30)
    registers = result["registers"]
    if (result["fault"] or registers["pc"] != callback
            or registers["a0"] != INPUT or registers["d0"] != status):
        raise AssertionError(result)
    captures = {row["name"]: bytes.fromhex(row["hex"]) for row in result["memory"]}
    if (captures["active descriptor pointer"] != struct.pack("<I", INPUT)
            or captures["controller busy pointer"] != bytes(4)
            or captures["last command"] != bytes([prefix, operation])):
        raise AssertionError(captures)
    return dict(prefix=prefix, operation=operation, status=status,
                callback_descriptor=registers["a0"], busy_pointer_cleared=True,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_stock_d1_request(enabled):
    entry, disabled, getter = 0x60180505, 0x6018050F, 0x60160FB1
    start, stack = 0x6184E3B8, 0x18005000
    result = execute([
        image_region("stock D1 query builder", entry, 0x60180563),
        Region("stack", stack - 32, bytes(48), "rw"),
        Region("stock query enable", 0x6184E47C, struct.pack("<H", enabled)),
        Region("stock query descriptor", start, b"\xa5" * 72, "rw", True),
    ], dict(pc=entry, sp=stack), disabled, limit=60, breakpoints=(getter,))
    if result["fault"] or result["registers"]["pc"] != (getter if enabled else disabled):
        raise AssertionError(result)
    capture = next(row for row in result["memory"] if row["name"] == "stock query descriptor")
    data = bytes.fromhex(capture["hex"])
    if enabled:
        fields = (struct.unpack_from("<I", data, 4)[0],
                  struct.unpack_from("<H", data, 10)[0], data[12],
                  struct.unpack_from("<I", data, 16)[0],
                  struct.unpack_from("<HH", data, 68))
        if fields != (0x60180591, 3, 0, start + 68, (0x1003, 0)):
            raise AssertionError(fields)
    elif data != b"\xa5" * 72:
        raise AssertionError(data.hex())
    return dict(enabled=enabled, descriptor=data.hex(),
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_focus_stop_decision(iterations, old_marker, current_marker, elapsed, expected):
    entry, timer, changed = 0x6046D9B5, 0x6046DA16, 0x6046D9F5
    repeat, timeout = 0x6046D5A1, 0x6046DA33
    stack = 0x18005000
    decision = execute([
        image_region("stop marker decision", entry, timer),
        Region("stop object pointer", MODE, struct.pack("<I", INPUT)),
        Region("initial marker", stack + 52, bytes([old_marker])),
        Region("current marker", INPUT + 8, bytes([current_marker])),
        Region("diagnostic flags", 0x618A36A0, bytes(4)),
    ], dict(pc=entry, sp=stack, a2=MODE, d3=iterations), timer, limit=30,
        breakpoints=(changed,))
    if decision["fault"] or decision["registers"]["pc"] != (changed if expected == "changed" else timer):
        raise AssertionError(decision)
    if expected == "changed":
        return dict(iterations=iterations, old_marker=old_marker, current_marker=current_marker,
                    decision=expected, inputs=[decision["inputs"]],
                    engine_sha256=decision["engine_sha256"])
    time_check = execute([
        image_region("stop deadline decision", 0x6046DA27, timeout),
    ], dict(pc=0x6046DA27, d0=elapsed, d3=iterations), timeout, limit=20,
        breakpoints=(repeat,))
    if time_check["fault"] or time_check["registers"]["pc"] != (timeout if expected == "timeout" else repeat):
        raise AssertionError(time_check)
    return dict(iterations=iterations, old_marker=old_marker, current_marker=current_marker,
                elapsed=elapsed, decision=expected, inputs=[decision["inputs"], time_check["inputs"]],
                engine_sha256=time_check["engine_sha256"])


def run_focus_stop_cached_status(status, expected_branch):
    entry = 0x6046D74A
    status_branch, other_branch = 0x6046D793, 0x6046D755
    result = execute([
        image_region("stop routine's cached state test", entry, other_branch),
        Region("stop object pointer", MODE, struct.pack("<I", INPUT)),
        Region("cached state word", INPUT + 4, struct.pack("<I", status)),
    ], dict(pc=entry, a2=MODE), other_branch, limit=15, breakpoints=(status_branch,))
    actual = result["registers"]["pc"]
    if result["fault"] or actual != expected_branch:
        raise AssertionError(result)
    return dict(status=status, destination=hex(actual),
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_ring_delta(previous, current, inhibited, expected_event=...):
    entry, stop, dispatch = 0x6015D488, 0x6015D4C9, 0x6015E0E5
    stack = 0x18005000
    result = execute([
        image_region("ring state comparison", entry, stop),
        Region("ring event inhibit", 0x6184D738, struct.pack("<H", inhibited)),
        Region("stack", stack - 32, bytes(48), "rw"),
    ], dict(pc=entry, sp=stack, a2=previous, d2=current),
        stop, limit=40, breakpoints=(dispatch, 0x601636DB))
    registers = result["registers"]
    change = ring_event(previous, current)
    expected_pc = 0x601636DB if change is None else (stop if inhibited else dispatch)
    if (result["fault"] or registers["pc"] != expected_pc
            or result["status"] != ("returned" if expected_pc == stop else "breakpoint")):
        raise AssertionError(result)
    event = registers["d0"] if registers["pc"] == dispatch else None
    predicted = None if inhibited else change
    if event != predicted or (expected_event is not ... and event != expected_event):
        raise AssertionError((previous, current, inhibited, predicted, expected_event, event))
    return dict(previous=previous, current=current, inhibited=inhibited, event=event,
                destination=hex(registers["pc"]),
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_ring_dispatch(event, expected_handler):
    entry, stop = 0x6015E38C, 0x6015E3C2
    result = execute([
        image_region("ring event lookup", entry, stop),
        image_region("event look-up table", 0x601AE1BC, 0x601AE23C, "r"),
    ], dict(pc=entry, d2=event), expected_handler, limit=80)
    if result["fault"] or result["registers"]["pc"] != expected_handler:
        raise AssertionError(result)
    return dict(event=event, handler=hex(expected_handler),
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_mf_queue_boundary(length):
    entry, stop, send = 0x602EE9BF, 0x602EE9D0, 0x60069429
    table_slot, stack = 0x603F961C, 0x18005000
    result = execute([
        image_region("MF queue message", entry, stop),
        image_region("selector 40 queue slot", table_slot, table_slot + 4, "r"),
        Region("stack", stack - 48, bytes(96), "rw", True),
    ], dict(pc=entry, sp=stack, a2=table_slot, a3=INPUT, d2=length),
        send, limit=20)
    registers = result["registers"]
    if (result["fault"] or registers["pc"] != send or registers["d0"] != 0x34
            or registers["a0"] != stack + 24 or registers["d1"] != 0xFFFFFFFF):
        raise AssertionError(result)
    capture = next(row for row in result["memory"] if row["name"] == "stack")
    message = struct.unpack_from("<II", bytes.fromhex(capture["hex"]), 48 + 24)
    if message != (INPUT, length):
        raise AssertionError(message)
    return dict(selector=40, queue=registers["d0"], message=message,
                engine_sha256=result["engine_sha256"], inputs=result["inputs"])


def run_mf_queue_consumer(message_type, request_pointer, expected_handoff):
    entry, handoff, reject = 0x6015B706, 0x60185680, 0x6015B730
    stack = 0x18005000
    message = struct.pack("<II", message_type, request_pointer)
    result = execute([
        image_region("MF queue consumer", entry, reject),
        Region("modeled received message", stack + 36, message),
        Region("stack spill", stack - 48, bytes(84), "rw"),
        Region("active MF request", 0x6184D724, bytes(5), "rw", True),
    ], dict(pc=entry, sp=stack, a3=stack + 40),
        reject, limit=24, breakpoints=(handoff,))
    registers = result["registers"]
    if result["fault"] or registers["pc"] != (handoff if expected_handoff else reject):
        raise AssertionError(result)
    capture = next(row for row in result["memory"] if row["name"] == "active MF request")
    expected = struct.pack("<IB", request_pointer, 1) if expected_handoff else bytes(5)
    if (bytes.fromhex(capture["hex"]) != expected
            or (expected_handoff and (registers["a0"], registers["a1"]) != (0x6015B7F3, 0))):
        raise AssertionError(result)
    return dict(message_type=message_type, request_pointer=request_pointer,
                scheduled=expected_handoff, engine_sha256=result["engine_sha256"],
                inputs=result["inputs"])


def parse_lens_focus_arguments(command, value, expected_command, expected_value):
    entry, allocator = 0x60166AB1, 0x6017E4DC
    command_pointer, value_pointer, stack = INPUT, INPUT + 32, 0x18005000
    argv = struct.pack("<IIII", 0, 0, command_pointer, value_pointer)
    result = execute([
        image_region("lens focus argument handling", entry, 0x60166AE2),
        image_region("stock hexadecimal parser", 0x60188BFA, 0x60188C4F),
        Region("command arguments", MODE, argv),
        Region("command token", command_pointer, command.encode("ascii") + bytes(1)),
        Region("value token", value_pointer, value.encode("ascii") + bytes(1)),
        Region("stack", stack - 64, bytes(96), "rw"),
    ], dict(pc=entry, sp=stack, a0=MODE, d0=4), allocator, limit=500)
    registers = result["registers"]
    if (result["fault"] or registers["pc"] != allocator
            or registers["a2"] != expected_command or registers["d2"] != expected_value):
        raise AssertionError(result)
    return result


def run_lens_focus_arguments(command, value, expected_command, expected_value, encoded):
    result = parse_lens_focus_arguments(command, value, expected_command, expected_value)
    registers = result["registers"]
    signed_value = struct.unpack("<i", struct.pack("<I", registers["d2"]))[0]
    conversion = run_case(registers["a2"], signed_value, encoded)
    return dict(command=command, value=value, decoded_command=registers["a2"],
                decoded_value=registers["d2"], encoded=conversion["encoded"],
                engine_sha256=result["engine_sha256"], inputs=[result["inputs"], conversion["inputs"]])


def lookup_focus_command(arguments, expected_entry):
    selector = arguments["registers"]["a2"]
    start = 0x601720B4
    dispatch = execute([
        image_region("lens command lookup", start, 0x601720F7),
        image_region("lens command table", 0x601BD3D0, 0x601BD5D0, "r"),
        Region("parsed command selector", MODE, struct.pack("<H", selector)),
    ], dict(pc=start, a2=MODE), expected_entry, limit=130,
        breakpoints=(0x6017273B,))
    if dispatch["fault"] or dispatch["registers"]["pc"] != expected_entry:
        raise AssertionError(dispatch)
    return dispatch


def run_lens_focus_query(command, expected_selector, expected_entry, prefix):
    arguments = parse_lens_focus_arguments(command, "0", expected_selector, 0)
    selector = arguments["registers"]["a2"]
    dispatch = lookup_focus_command(arguments, expected_entry)
    descriptor = run_focus_descriptor(dispatch["registers"]["pc"], prefix)
    actual_prefix, operation, argument = struct.unpack(
        "<BBH", bytes.fromhex(descriptor["descriptor_bytes"]),
    )
    transfer = run_transport(actual_prefix, argument, operation=operation)
    expected_packet = bytes([prefix, 0xAD, 0, 0]).hex()
    if transfer["register_bytes"] != expected_packet:
        raise AssertionError(transfer)
    return dict(command=command, value="0", selector=selector,
                entry=hex(expected_entry), register_bytes=transfer["register_bytes"],
                engine_sha256=arguments["engine_sha256"],
                inputs=[arguments["inputs"], dispatch["inputs"],
                        descriptor["inputs"], transfer["inputs"]])


def run_a3_preset(mm, flag):
    raw = 0xFFFFFFFF if mm is None else mm
    arguments = parse_lens_focus_arguments("0003", f"{raw:08X}", 3, raw)
    registers = arguments["registers"]
    signed = struct.unpack("<i", struct.pack("<I", registers["d2"]))[0]
    expected = encode_a3_distance(mm)
    conversion = run_case(registers["a2"], signed, expected)
    channel = run_prefix_selection(0, flag, 0xB0 + flag)
    dispatch = lookup_focus_command(arguments, 0x60172268)
    descriptor = run_focus_descriptor(dispatch["registers"]["pc"], channel["prefix"],
                                      distance=conversion["encoded"])
    prefix, operation, field = struct.unpack("<BBH", bytes.fromhex(descriptor["descriptor_bytes"]))
    transfer = run_transport(prefix, field, operation=operation)
    if transfer["register_bytes"] != struct.pack("<BBH", 0xB0 + flag, 0xA3, expected).hex():
        raise AssertionError(transfer)
    return dict(mm=mm, register_bytes=transfer["register_bytes"],
                engine_sha256=arguments["engine_sha256"],
                inputs=[stage["inputs"] for stage in
                        (arguments, conversion, channel, dispatch, descriptor, transfer)])


def run_ring_callback(previous, current, callback):
    delta = run_ring_delta(previous, current, 0, 0x04060053)
    dispatch = run_ring_dispatch(delta["event"], 0x6015E3CA)
    entry = int(dispatch["handler"], 16)
    selection = execute([
        image_region("ring handler selection", entry, 0x6015E409),
    ], dict(pc=entry, d2=delta["event"]), 0x6015E417, limit=15)
    regs = selection["registers"]
    if selection["fault"] or regs["pc"] != 0x6015E417 or regs["a0"] != 0x6015DD0B:
        raise AssertionError(selection)
    # Resume after the first service call, with an explicit synthetic callback slot.
    result = execute([
        image_region("ring callback test", 0x6015DD1C, 0x6015DD32),
        Region("callback slot", 0x6184D86C, struct.pack("<I", callback)),
        Region("stack", 0x18004FE0, bytes(48), "rw"),
    ], dict(pc=0x6015DD1C, sp=0x18005000, d0=99), OUTPUT,
        limit=20, breakpoints=(0x60166587,))
    regs = result["registers"]
    if result["fault"] or (regs["pc"], regs["d0"]) != (
            (OUTPUT, 0) if callback else (0x60166587, 1)):
        raise AssertionError(result)
    return dict(previous=previous, current=current, callback=callback,
                destination=hex(regs["pc"]), argument=regs["d0"],
                engine_sha256=result["engine_sha256"],
                inputs=[stage["inputs"] for stage in (delta, dispatch, selection, result)])


def run_d1_stop_history(prior, pulse):
    reply = struct.pack("<HBB", pulse, 0x47, 0x81)
    parsed = run_d1_pulse_update(0x60162810, 0x60162875, reply, prior)
    decision = run_focus_stop_cached_status(parsed["state"],
                                            0x6046D793 if prior & 0x100 else 0x6046D755)
    return dict(prior=prior, parsed=parsed, decision=decision)


if __name__ == "__main__":
    cases = [(3, mm, mm // 5) for mm in PRESETS_MM if mm is not None]
    cases += [(3, -1, 65535), (3, 1004, 200), (3, -6, 65535),
              (3, 327674, 65534), (3, 327675, 65535),
              (3, 327680, 0), (2, 1000, 1000)]
    responses = [(0, 0), (200, 1000), (1000, 5000), (65534, 327670), (65535, -1)]
    statuses = [(0, 0), (0x6CF0, 0x6CF0), (1, 0x6C21), (2, 0x6C22),
                (4, 0x6C23), (8, 0x6C24), (16, 0x6C25), (32, 0x6C26),
                (64, 0x6C20), (33, 0x6C21)]
    print(json.dumps(dict(encoding=[run_case(*case) for case in cases],
                          decoding=[run_distance_response(*case)
                                    for case in responses],
                          transport=[run_transport(prefix, value)
                                     for prefix in (0xB0, 0xB1)
                                     for value in (200, 1000, 65535)],
                          status=[run_transport_status(*case)
                                  for case in statuses],
                          samples=[run_a1_sample(*case) for case in (
                              (125, 0x20, 200, 8, 123),
                              (127, 0, 201, 0x100, 122),
                              (0xffff, 0, 0xffff, 0, 0),
                          )],
                          ad=[run_focus_descriptor(entry, prefix) for entry, prefix in (
                              (0x60172290, 0xb0), (0x60172290, 0xb1),
                              (0x6017230b, 0xd1),
                          )],
                          ad_replies=[run_d1_ad_reply(flag)
                                      for flag in (0, 1, 0x80, 0x81)],
                          prefixes=[run_prefix_selection(*case) for case in (
                              (0, 0, 0xb0), (0, 1, 0xb1), (2, 0, 0xb1),
                              (8, 0, 0xb1), (0x0b0a, 0, 0xb0),
                          )],
                          gates=[run_transport_gate(prefix, command, kind, flags, expected,
                                                    initial=initial)
                                 for initial in (0, 0xA55A)
                                 for prefix, command, kind, flags, expected in (
                                     (0xb0, 0xa3, 0, 0, initial),
                                     (0xb1, 0xa3, 0, 0, initial),
                                     (0xb1, 0x89, 0, 0, 1),
                                     (0xb0, 0xa3, 1, 0, 1),
                                     (0xb0, 0xa3, 0, 0x8000, 1),
                                 )],
                          lens_status=[run_lens_status_flag(raw, channel)
                                       for raw in (0, 0x10, 0x8000)
                                       for channel in (0, 1)],
                          presence=[run_lens_getter(*case) for case in (
                              (0, (0, 1), 0), (0, (1, 0), INPUT),
                              (1, (1, 0), 0), (1, (0, 1), OUTPUT),
                              (2, (1, 1), 0),
                          )],
                          detach=[run_clear_presence(*case) for case in
                                  ((0, (0, 1)), (1, (1, 0)))],
                          descriptor_reset=[run_lens_descriptor_reset()],
                          completion=[run_completion_boundary(status)
                                      for status in (0, 1, 0x6cf0)],
                          parent_callbacks=[run_request_callback_boundary(status)
                                            for status in (0, 0x6cf0, 0xffff650a)],
                          reused_parameters=[run_reused_request_payload(*pair)
                                             for pair in ((1, 125), (0, 0xffff))],
                          d1_pulse=[run_d1_pulse_update(entry, end, bytes.fromhex(raw), prior)
                                    for entry, end in ((0x60162810, 0x60162875),
                                                       (0x60162968, 0x601629CD))
                                    for raw, prior in (("7d004785", 0x1234),
                                                       ("ffff0000", 0x100))],
                          feedback_dispatch=[run_d1_feedback_dispatch(*case)
                                             for case in ((0xd1, 0x1003, 0x60162810),
                                                          (0xd1, 0x1002, 0x6015e5e2),
                                                          (0xb0, 0x1003, 0x60172925),
                                                          (0xb1, 0x1003, 0x60172925))],
                          b0_b1_ad=[run_b0_b1_callback(prefix, 0xAD, 11)
                                    for prefix in (0xb0, 0xb1)],
                          ad_transport_parameter=[
                              run_ad_transport_parameter(*case) for case in (
                                  (0xd1, 0xad, 0x345, 0x345),
                                  (0xd1, 0xad, 0, 0),
                                  (0xd1, 0xac, 0x345, 0),
                                  (0xb0, 0xad, 0x345, 0),
                                  (0xb1, 0xad, 0x345, 0),
                              )],
                          transport_parameter_mmio=[
                              run_transport_parameter_mmio(*case) for case in
                              ((0, 0), (0x345, 750), (0x345, 1000))],
                          af_stop_transitions=[
                              run_af_stop_transition(*case) for case in (
                                  (0, False, None), (0, True, 0x02001516),
                                  (1, False, 0x02011516), (1, True, None),
                              )],
                          d1_callback_gate=[
                              run_d1_callback_gate(*case) for case in (
                                  (0, True, 0x60162810), (0, False, 0x60172B14),
                                  (0x650A, True, 0x60172B7B),
                                  (0x6CF0, False, 0x60172B7B),
                              )],
                          d1_receive_copy=[
                              run_d1_receive_copy(*case) for case in (
                                  (False, "7d004781a5a5"),
                                  (True, "a5a5a5a5a5a5"),
                              )],
                          d1_receive_gate=[
                              run_d1_receive_gate(*case) for case in (
                                  (0, 0, None), (0x01000000, 0, None),
                                  (0x00100000, 0, 0), (0x00100000, 1, None),
                                  (0x01100000, 0, 1), (0x01100000, 1, 1),
                              )],
                          irq_error_conversion=[
                              run_error_conversion(extra | bits | low)
                              for extra in (0, 0x100004)
                              for bits in (0, 0x100, 0x1000, 0x1100)
                              for low in range(4)],
                          d1_completion_dispatch=[
                              run_completion_dispatch(*case) for case in (
                                  (0x00100000, 0, 0, True),
                                  (0x00100000, 1, 0, False),
                                  (0x01100000, 0, 0, True),
                                  (0x01100000, 1, 0, True),
                                  (0x00100001, 1, 1, True),
                                  (0x00100001, 1, 0, True),
                                  (0x00100000, 0, 1, True),
                              )],
                          d1_upper_completion=[
                              run_d1_upper_completion(*case) for case in (
                                  (0, 0, 0), (0, 4, 0), (1, 4, 0x6C21),
                                  (0x6CF0, 4, 0x6CF0),
                              )],
                          d1_reply_pointer_binding=[
                              run_d1_reply_pointer_binding(address)
                              for address in (0, 0x18006000, 0x18006200)],
                          d1_reused_reply=[
                              run_d1_reused_reply(*case) for case in (
                                  (True, "7d004781", 100),
                                  (False, "7d004781", 125),
                                  (False, "64004781", 100),
                              )],
                          d1_reply_after_completion=[
                              run_d1_reply_after_completion(*case) for case in (
                                  (0x00100000, 0, 125), (0x01100000, 1, 100),
                              )],
                          transport_activation=[
                              run_transport_activation(*case) for case in (
                                  (0xB0, 0xA3, False), (0xD1, 0xAD, False),
                                  (0xD1, 0xAD, True),
                              )],
                          transport_callback_handoff=[
                              run_transport_callback_handoff(*case) for case in (
                                  (0xB0, 0xA3, 0), (0xD1, 0xAD, 0),
                                  (0xD1, 0xAD, 1),
                              )],
                          a3_callback=[run_b0_b1_callback(prefix, 0xA3, 3)
                                       for prefix in (0xB0, 0xB1)],
                          stock_d1_request=[run_stock_d1_request(n) for n in (0, 1)],
                          focus_stop_decision=[
                              run_focus_stop_decision(*case) for case in (
                                  (9, 1, 2, 3999999, "repeat"),
                                  (10, 1, 2, 3999999, "changed"),
                                  (10, 1, 1, 3999999, "repeat"),
                                  (10, 1, 1, 4000000, "timeout"),
                              )],
                          focus_stop_cached_status=[
                              run_focus_stop_cached_status(*case) for case in (
                                  (0, 0x6046D755), (0x100, 0x6046D793),
                                  (0x8000, 0x6046D755),
                              )],
                          unmodeled_mmio=[
                              run_transport(0xB0, 400, model_mmio=False),
                              run_d1_receive_copy(False, None, wire=None),
                          ],
                          ring_delta=[run_ring_delta(*case) for case in (
                              (100, 100, 0, None), (100, 101, 0, None),
                              (100, 102, 0, 0x04060053), (102, 100, 0, 0x04060053),
                              (100, 102, 1, None),
                              *((a, b, 0) for a, b in RING_BOUNDARIES),
                          )],
                          ring_dispatch=[run_ring_dispatch(*case) for case in (
                              (0x04060053, 0x6015E3CA), (0x04060054, 0x6015E409),
                          )],
                          mf_queue=[run_mf_queue_boundary(16)],
                          mf_queue_consumer=[
                              run_mf_queue_consumer(*case) for case in (
                                  (1, INPUT, True), (0, INPUT, False), (1, 0, False),
                              )],
                          lens_focus_arguments=[
                              run_lens_focus_arguments(*case) for case in (
                                  ("0003", "000007D0", 3, 2000, 400),
                                  ("3", "2000", 3, 8192, 1638),
                                  ("3", "FFFFFFFF", 3, 0xFFFFFFFF, 0xFFFF),
                                  ("3", "ffffffff", 3, 0xFFFFFFFF, 0xFFFF),
                                  ("0x0003", "0x07d0", 0, 0, 0),
                                  ("3", "000007D01", 3, 2000, 400),
                                  ("3", "7xD0", 3, 7, 1),
                                  ("3", "fFfFfFfF0", 3, 0xFFFFFFFF, 0xFFFF),
                                  ("3", "FFFFFFF6", 3, 0xFFFFFFF6, 0xFFFE),
                              )],
                          ring_callback=[run_ring_callback(a, b, cb)
                                         for a, b in ((100, 102), (102, 100))
                                         for cb in (0, OUTPUT)],
                          d1_stop_history=[run_d1_stop_history(prior, pulse)
                                           for prior in (0, 0x100) for pulse in (100, 125)],
                          a3_presets=[run_a3_preset(mm, flag)
                                      for mm in PRESETS_MM for flag in (0, 1)],
                          lens_focus_queries=[
                              run_lens_focus_query(*case) for case in (
                                  ("b", 0x000B, 0x60172290, 0xB0),
                                  ("b", 0x000B, 0x60172290, 0xB1),
                                  ("1003", 0x1003, 0x6017230B, 0xD1),
                              )],
                          **run_signal_checks(run_stock_d1_request),
                          **run_stop_checks(run_stock_d1_request, run_d1_receive_copy),
                          **run_wait_checks(run_stock_d1_request, run_d1_receive_copy),
                          **run_display_checks(),
                          **run_transport_checks(run_stock_d1_request, check_unmodeled_access),
                          **run_queue_checks(run_stock_d1_request),
                          **run_pending_checks(run_stock_d1_request),
                          **run_timer_checks(run_stock_d1_request),
                          **run_expiry_checks(run_stock_d1_request),
                          **run_a3_checks(run_completion_dispatch),
                          **run_callback_checks(run_stock_d1_request, run_d1_receive_copy),
                          **run_status_checks(run_d1_receive_copy, run_completion_dispatch)),
                     indent=2))
