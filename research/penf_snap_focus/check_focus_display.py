"""Read-only PEN-F 3101 probes for logical key translation and Live View records."""

if __name__ == "__main__":
    raise SystemExit("Usage: sh research/penf_snap_focus/run_focus_checks.sh --compare")

from hashlib import sha256
import json
from struct import pack_into, unpack_from

from check_focus_a3 import WORKER, half
from check_focus_signals import MF
from check_focus_status import CONTEXT, LENS, REPLY, capture, checked, evidence, word
from check_focus_transport import saved, stack
from penf_emulator import BASE, Region, firmware, image_region
from snap_focus_session import FN1_PRESS, FN1_RELEASE, FN2_PRESS, FN2_RELEASE


def label(address):
    raw = firmware()[address - BASE:address - BASE + 128]
    if b"\0" not in raw:
        raise AssertionError(hex(address))
    return raw.split(b"\0", 1)[0].decode("ascii")


def ui_translation(event, expected, name, *, level=None):
    """Stop before application state handling. Model the level getter for MF only."""
    registers = dict(pc=0x6075DD64, sp=WORKER, d0=event)
    end, getter = 0x6075DDC7, 0x6075DDAA
    regions = [
        image_region("UI translation", 0x6075DD64, end),
        image_region("event tables", 0x609B50AC, 0x609B5554, "r"), stack(),
    ]
    first = checked(regions, registers, end, breakpoints=(getter,), limit=1600)
    regs = first["registers"]
    runs = [first]
    if level is not None:
        if (regs["pc"], regs["d0"], regs["a2"]) != (getter, MF, 0x609B5530):
            raise AssertionError(regs)
        runs.append(checked(saved(regions, first), dict(regs, pc=0x6075DDB1, d0=level), end))
    elif regs["pc"] != end:
        raise AssertionError(regs)
    logical = runs[-1]["registers"]["d2"]
    entry = 0x6095AF80 + 8 * (expected - 0xAF)
    key, pointer = unpack_from("<II", firmware(), entry - BASE)
    if logical != expected or key != logical or label(pointer) != name:
        raise AssertionError((logical, key, name))
    return dict(event=hex(event), ui=hex(logical), name=name, modeled_level=level,
                **evidence(*runs))


def key_selection(fn1, fn2, expected):
    """Use the movie-key diagnostic to identify the two input slots only."""
    frame = bytearray(72)
    pack_into("<I", frame, 0x38, fn1)
    regions = [
        image_region("movie key selection", 0x60814368, 0x60814420),
        Region("frame", WORKER, bytes(frame), "rw", True),
    ]
    log = checked(regions, dict(pc=0x60814368, sp=WORKER, d3=fn2), 0x6081438F)
    fmt, first, second = unpack_from("<III", capture(log, "frame"), 4)
    if (fmt, first, second) != (0x609F9A89, fn1, fn2) or "Fn1:%d Fn2:%d" not in label(fmt):
        raise AssertionError((fmt, first, second))
    # Skip printing. Preserve the argument sources and stop before key handling.
    result = checked(saved(regions, log), dict(log["registers"], pc=0x60814396),
                     0x60814420, breakpoints=(0x6081440E,))
    regs = result["registers"]
    if regs["pc"] != (0x60814420 if expected else 0x6081440E) or (
            expected and regs["d2"] != expected):
        raise AssertionError(regs)
    return dict(fn1=fn1, fn2=fn2, selected=hex(expected) if expected else None,
                **evidence(log, result))


def display_branch(selector, expected_pointer, expected_label):
    """Enter after the display selector call. Stop at diagnostic string preparation."""
    result = checked([
        image_region("display choice", 0x60B96EDD, 0x60B96F12), stack(),
    ], dict(pc=0x60B96EDD, sp=WORKER, d0=selector), 0x60B96F12,
        breakpoints=(0x60B96EEB,))
    pointer = result["registers"]["a1"]
    destination = result["registers"]["pc"]
    if (destination != {6: 0x60B96EEB, 5: 0x60B96F12}[selector]
            or pointer != expected_pointer or label(pointer).strip() != expected_label):
        raise AssertionError(result["registers"])
    return dict(selector=selector, label=expected_label, destination=hex(destination), **evidence(result))


def live_view_record(assist, tft):
    """Follow labeled source fields into the stock record, with a guarded destination."""
    frame = bytearray(0x140)
    pack_into("<III", frame, 0x94, CONTEXT, LENS, LENS + 0x100)
    pack_into("<I", frame, 0xBC, LENS + 0x104)
    values = [0xA000 + i for i in range(32)]
    values[17] = assist
    owner = bytearray(0x108)
    pack_into("<I", owner, 0x14, REPLY)
    pack_into("<II", owner, 0x100, 0xA0FE, tft)
    guard = b"\xa5" * 64
    regions = [
        image_region("rec info update", 0x60CD0A7B, 0x60CD0D23),
        Region("frame", WORKER - 32, bytes(32) + bytes(frame), "rw", True),
        Region("source", CONTEXT, b"".join(map(word, values))),
        Region("owner", LENS, bytes(owner)),
        Region("record", REPLY, guard, "rw", True),
    ]
    runs = []
    regs = dict(pc=0x60CD0A7B, sp=WORKER)
    fields, order = {}, []
    for _ in range(24):
        # The 24 diagnostics share a callee. Model its return from the saved frame.
        call = checked(regions, regs, 0x60D1075C)
        runs.append(call)
        out = call["registers"]
        if out["sp"] != WORKER - 8 or out["a3"] != REPLY or capture(call, "record") != guard:
            raise AssertionError(out)
        fmt, value = unpack_from("<II", capture(call, "frame"), 36)
        name = label(fmt)
        if not name.startswith("[GUI App lv]:"):
            raise AssertionError(hex(fmt))
        key = name.split(":", 1)[1].split("=")[0]
        if key in fields:
            raise AssertionError("Duplicate Live View diagnostic field")
        order.append((fmt, key))
        fields[key] = value
        regions = saved(regions, call)
        regs = dict(out, sp=WORKER, pc=out["mdr"])
    result = checked(regions, regs, 0x60CD0D23)
    # Verify the complete 64-byte region, including all untouched holes.
    expected = bytearray(guard)
    for slot, source in enumerate((0, 1, 2, 3, 4, 5, 11, 12, 13, 15)):
        pack_into("<H", expected, 2 * slot, values[source])
    pack_into("<HHHH", expected, 0x16, assist, 0, 0xA0FE, tft)
    expected[0x30:0x32] = half(values[19])
    selected = dict(disable_update=values[0], record_movie=values[3], disp_shooting=values[11],
                    target_af=values[19], mf_assist=assist, tft_display=tft)
    # Pin all 24 pointer and field-name pairs without storing the diagnostic text.
    sequence = sha256(json.dumps(order, separators=(",", ":")).encode()).hexdigest()
    if (order[0] != (0x60F80052, "rec_info_update") or len({p for p, _ in order}) != 24
            or sequence != "5fdd58836f2be29a15be1fee1d00b0611ce13f7c993cd9be28b8f9d48512b12b"
            or capture(result, "record") != expected
            or any(fields.get(k) != v for k, v in selected.items())):
        raise AssertionError((fields, capture(result, "record").hex()))
    diagnostics = dict(count=len(order), first=hex(order[0][0]), order_sha256=sequence)
    return dict(fields=selected, diagnostics=diagnostics, **evidence(*runs, result))


def run_display_checks():
    selections = [key_selection(*case) for case in (
        (44, 0, 0x0200000B), (0, 44, 0x02001209), (44, 44, 0x0200000B), (0, 0, None))]
    translations = [ui_translation(*case) for case in (
        (0x0200000B, FN1_PRESS, "EV_PRESS_CUSTOM_KEY"),
        (0x0201000B, FN1_RELEASE, "EV_RELEASE_CUSTOM_KEY"),
        (0x02001209, FN2_PRESS, "EV_PRESS_CUSTOM2_KEY"),
        (0x02011209, FN2_RELEASE, "EV_RELEASE_CUSTOM2_KEY"),
        (0x02000004, 0x44, "EV_PRESS_OK_KEY"),
        (0x04060053, 0xAF, "EV_CHANGE_FOCUS_RING"),
    )]
    translations.extend(ui_translation(MF, 0xE7 + level, name, level=level)
                        for level, name in enumerate(("EV_LENS_MF_SW_ON", "EV_LENS_MF_SW_OFF")))
    branches = [display_branch(6, 0x60DA13E5, "evf display on"),
                display_branch(5, 0x60DA13F4, "evf display off/ tft display on")]
    records = [live_view_record(assist, tft) for assist in (0, 1) for tft in (0, 1)]
    return dict(fn_key_selection=selections, focus_ui_translation=translations,
                display_selection=branches, live_view_records=records)
