"""SF-017. MF switch, typed mode read and stock mode-setting boundary.

No setter body, update, calibration or storage write is executed.
"""

from functools import lru_cache
from struct import pack, unpack_from

from stock_inputs import GET_STATE, Snapshot, require
from check_focus_a3 import WORKER
from check_focus_display import label
from check_focus_status import capture, checked, evidence, word
from check_focus_transport import saved
from penf_emulator import BASE, Region, call_function, firmware, image_region

SWITCH_OBJECT, MODE_OBJECT, VALUE = 0x18002100, 0x18002110, 0x18002150
SET_MODE, NO_CHANGE = 0x6073634A, 0x60B9FC94

# Table extents and ABI from docs/color/pen-f/STRUCTURES.md and the
# registration fixtures in tools/penf_profile_context_probe.py.
REGISTRIES = (
    (0x602C6C37, 0x602C6C8E, 0x603DFFCC, 968, 20, 0x618872C0, 128),
    (0x602BB8F1, 0x602BB946, 0x60372A6C, 460, 60, 0x61884DEC, 64),
    (0x602BD565, 0x602BD5BA, 0x603A0508, 275, 20, 0x61885D50, 32),
)
CODE = (
    (0x60073625, 0x6007363B), (0x600750EE, 0x60075110), (0x60075543, 0x6007558B),
    (0x602B9DA3, 0x602B9DAC), (0x602BAD44, 0x602BADC0), (0x602BB946, 0x602BB970),
    (0x602C67C5, 0x602C67DF), (0x602C682C, 0x602C6835), (0x602C6C8E, 0x602C6CB8),
    (0x602F024A, 0x602F0298), (0x602F037B, 0x602F03D4), (0x602F05B6, 0x602F063E),
    (0x602F0FA1, 0x602F0FAD), (0x606BC2C2, 0x606BC2F7), (0x606BD3BA, 0x606BD3D2),
    (0x606F5D80, 0x606F5DE0), (0x606F75AC, 0x606F760A), (0x607355E9, 0x60735649),
    (0x60735982, 0x607359E5), (0x6075F53B, 0x6075F551), (0x60B9FC11, NO_CHANGE),
    (0x60B9FCE6, 0x60B9FD24), (0x60BB8FA0, 0x60BB8FBC), (0x60BB90D4, 0x60BB90F0),
)
DATA = (
    (0x6009638C, 0x60096390),
    (0x603FAAB4, 0x603FAAB8), (0x60982284, 0x60982288), (0x609A46E4, 0x609A46EC),
)
# The value is the exact expected return PC and frame size for one omitted
# service. The release predicate is varied independently of the two getters.
BOUNDARIES = {
    0x60BB8205: {0x60B9FC43: 12, 0x60BB8FAC: 12, 0x60BB90E0: 12, 0x60B9FCF9: 12},
    0x60BB85F6: {0x60BB8FB2: 4, 0x60BB90E6: 4},
    0x606B49EC: {0x606F75CA: 12, 0x607359A0: 12},
    0x606B951B: {0x606F75D1: 4, 0x606F75F8: 4, 0x607359A7: 4, 0x607359CE: 4},
    0x606B977B: {0x606F75E6: 8, 0x607359BC: 8},
    0x606B97C7: {0x606F7606: 8},
    0x606B97B8: {0x607359E1: 8},
    GET_STATE: {0x60315628: 4},
    0x60B9E2FC: {0x60B9FC82: 40},
    0x60B9BADE: {0x60B9FC8E: 64},
}


@lru_cache(maxsize=2)
def setup(color_schema=()):
    regions, runs = [], []
    for start, end, table, count, stride, base, buckets in REGISTRIES:
        descriptors = image_region(f"schema {start:x}", table, table + count * stride, "r")
        if table == REGISTRIES[0][2] and color_schema:
            # Isolated read-only descriptor data. Never modify the main image.
            data = bytearray(descriptors.data)
            for address, replacement in color_schema:
                offset = address - table
                require(0 <= offset < len(data) and offset + len(replacement) <= len(data),
                        "Descriptor outside conversion registry")
                data[offset:offset+len(replacement)] = replacement
            descriptors = Region("COLOR conversion fixture", table, bytes(data))
        ram = Region(f"heads {base:x}", base, bytes(4 * buckets + 8 * count), "rw", True)
        result = call_function(start, end, 0xB0, 12, [descriptors, ram], {}, limit=60000)
        require(result["status"] == "returned", (hex(start), result["fault"]))
        regions.extend((descriptors, Region(ram.name, base, capture(result, ram.name))))
        runs.append(result)

    # Reuse only the constructor prefix. Stop before any service or child initialization.
    for address, call, entry, end, table, singleton in (
        (SWITCH_OBJECT, 0x606F5DBC, 0x606F61C4, 0x606F61D0, 0x609821A0, 0x61602694),
        (MODE_OBJECT, 0x60735625, 0x60735649, 0x60735655, 0x609A4660, 0x61602868),
    ):
        result = checked([
            image_region("call", call, call + 5), image_region("constructor", entry, end),
            Region("object", address, b"\xa5" * 8, "rw", True),
            Region("stack", WORKER - 16, bytes(32), "rw"),
        ], dict(pc=call, sp=WORKER, a0=address), end)
        data = capture(result, "object")
        require(data == word(table) + word(0), "constructor prefix")
        regions.extend((Region(f"object {address:x}", address, data),
                        Region(f"singleton {singleton:x}", singleton, word(address))))
        runs.append(result)

    # Same initialized-pointer mapping as the key probe.
    names = Region("name pointers", 0x61600C34, image_region(
        "name pointer source", 0x601EEEF4, 0x601F04B0).data)
    for identifier, expected in ((0x10148, "CameraCommon::getLensMfSwitchState"),
                                 (0x10227, "SettingController::getLensMfMode"),
                                 (0x10226, "SettingController::setLensMfMode")):
        result = call_function(0x606BC2C2, 0x606BC2F7, 0x80, 4, [names],
                               dict(d0=identifier), limit=50)
        require(result["status"] == "returned" and label(result["registers"]["a0"]) == expected,
                expected)
        runs.append(result)
    require(unpack_from("<HH", firmware(), 0x603FAAB4 - BASE) == (0xE8E1, 0), "setting 599")
    require(unpack_from("<I", firmware(), SET_MODE - BASE + 17)[0] == 0x10226, "setter ID")
    regions.append(names)
    regions.extend(image_region(f"code {a:x}", a, b) for a, b in CODE)
    regions.extend(image_region(f"data {a:x}", a, b, "r") for a, b in DATA)
    return regions, evidence(*runs)


def mode_case(level, raw, release, *, variant=0, pending=False, color_schema=(),
              before_release=False):
    """Stop before setLensMfMode or the subsequent FTS lens check."""
    shared, initial = setup(color_schema)
    fixture = Snapshot(variant, level, 1, 0)
    if pending:
        # Queue the opposite level without allowing UI_IN to consume it.
        fixture.put(level)
    regions = [r for r in fixture.regions if r.name != "stack"] + [
        *shared,
        Region("frame", WORKER - 1024, bytes(1120), "rw", True),
        Region("CPU selector", 0x8050, word(0)),
        Region("mapping option", 0xA1C5A69C, bytes(1)),
        Region("property 599 pointer", 0xA1C58BB4 + 4 * 599, word(VALUE)),
        Region("property 599 value", VALUE, bytes((raw,))),
    ]
    regs = dict(pc=0x60B9FC11, sp=WORKER, d0=9, d2=0xA5, d3=0x87)
    calls, getters, messages = [], [], []
    for _ in range(26):
        result = execute_checked(regions, regs)
        fixture.runs.append(result)
        regions = saved(regions, result)
        out = result["registers"]
        pc, ret = out["pc"], out["mdr"]
        if pc in (SET_MODE, NO_CHANGE):
            break
        size = BOUNDARIES[pc].get(ret)
        require(size is not None and firmware()[ret - BASE - 1] == size, (hex(pc), hex(ret)))
        if before_release and pc == 0x60B9E2FC:
            require(getters == [(0x10148, level), (0x10227, int(raw == 1))], getters)
            require(level != int(raw == 1), "Expected a mismatch")
            return regions, out, fixture.runs
        calls.append(pc)
        if pc == 0x60BB8205:
            messages.append(label(out["a1"]))
        elif pc == GET_STATE:
            require(out["d0"] == 0x9FD4, "unexpected parameter")
        elif pc in (0x606B97C7, 0x606B97B8):
            getters.append((out["d0"], out["d1"]))
        elif pc == 0x60B9BADE:
            require(out["d0"] == 0x5D, "unexpected shooting function")
        regs = dict(out, sp=out["sp"] + size, pc=ret, d0=release if pc == 0x60B9E2FC else 0)
        if pc in (GET_STATE, 0x606B951B):
            regs["a0"] = 0
    else:
        raise AssertionError("Unexpected service loop")
    require(not before_release, "Release path not reached")
    mode = int(raw == 1)
    change = level != mode
    want_set = change and release == 1
    require(getters == [(0x10148, level), (0x10227, mode)], getters)
    labels = ["checkChangeFocusModeSubAppModuleFocusChange", "getLensMfSwitchState",
              "getLensMfMode"]
    if want_set:
        labels += ["setLensFocusModeSubAppModuleFocusChange", "setLensMfMode"]
        require((pc, out["a0"], out["a1"], out["d0"], ret) ==
                (SET_MODE, MODE_OBJECT, SET_MODE, level, 0x60B9FD24), "setter arguments")
    else:
        require(pc == NO_CHANGE, "unexpected setter")
    require(messages == labels and calls.count(0x60B9E2FC) == int(change)
            and calls.count(0x60B9BADE) == int(want_set), (messages, calls))
    require(int.from_bytes(capture(result, "saved"), "little") >> 12 & 1 == level, "snapshot")
    return dict(level=level, raw=raw, release=release, variant=variant, pending=pending,
                mode=mode, setter=level if want_set else None, boundary=hex(pc),
                setup=initial["inputs_sha256"], **evidence(*fixture.runs))


def execute_checked(regions, regs):
    from penf_emulator import execute
    result = execute(regions, regs, NO_CHANGE, limit=4000, breakpoints=(*BOUNDARIES, SET_MODE))
    out = result["registers"]
    require(not result["fault"] and out["pc"] in (*BOUNDARIES, SET_MODE, NO_CHANGE),
            (hex(out["pc"]), result["fault"], result["status"]))
    return result


def mode_matrix(color_schema=()):
    return [mode_case(level, raw, release, variant=variant, pending=pending, color_schema=color_schema)
            for variant in (0, 1) for pending in (False, True) for level in (0, 1)
            for raw in (0, 1, 2, 255) for release in (0, 1)]
