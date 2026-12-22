"""PEN-F E122 3101 touch setting, viewer and Mode controls. Offline only."""

import argparse
import json
from pathlib import Path
import re
from struct import pack, pack_into
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from menu_trace import probe as gui
from storage import probe as mode
from evidence import BASE, ENGINE_SHA256, ROOT, digest, firmware, summary, verify_engine
from penf_probe import BUFFER
from penf_settings_backup_probe import schema

ID, KEY, CURRENT = 427, 0x6DE1, 0x61B7BC7F
LIVE = mode.LIVE + 4 * ID
READ, CYCLE = 0x60D43678, 0x60D437F7
EMPTY = 0xF00DCAFE
CAP = 15000

# Enter at the ID load and stop on return from the helper. Earlier guards
# and later gesture dispatch are outside these fragments.
READS = (
    (0x60D1E73F, 0x60D1E74C), (0x60D21765, 0x60D21770),
    (0x60D2191A, 0x60D21924), (0x60D21BB1, 0x60D21BBB),
    (0x60D2B68E, 0x60D2B698), (0x60D2B7A7, 0x60D2B7B1),
    (0x60D2C8EC, 0x60D2C8F7), (0x60D2C963, 0x60D2C96D),
    (0x60D2C9D9, 0x60D2C9E4), (0x60D2CA4E, 0x60D2CA59),
)
WRITES = ((0x60D2140D, 0x60D2141C), (0x60D2B4DB, 0x60D2B4EA))
CODE = READS + WRITES + (
    (READ, 0x60D436C7), (CYCLE, 0x60D43848), (0x602B9D91, 0x602B9DA3),
    (0x602BAB99, 0x602BAD1C), (0x602C683E, 0x602C6BC5), (0x602C6385, 0x602C646F),
    (0x6075FC62, 0x6075FCE9), (0x602BA92F, 0x602BA93E), (0x60CBA8A2, 0x60CBAA78),
    (0x60C89710, 0x60C8972A), (0x60D2F9AD, 0x60D2F9DB), (0x60D2FC4B, 0x60D2FC51),
    (0x60CBF744, 0x60CBF757), (0x60D2E7C7, 0x60D2E862), (0x60D2FC91, 0x60D2FCC9),
    (0x600745E2, 0x60074640), (0x602BAEA3, 0x602BAFF2), (0x602BB736, 0x602BB792),
    (0x60760F10, 0x60760FAE), (0x60760FEC, 0x6076100F),
)
DATA = (
    (0x6037D920, 0x6037D9F8), (0x603DE75A, 0x603DE862), (0x603DECD1, 0x603DED54),
    (0x603FBB12, 0x603FBB16), (0x603DF299, 0x603DF29B), (0x603DF486, 0x603DF489),
    (0x60FDC128, 0x60FDC178), (0x60F72930, 0x60F72974), (0x603DF218, 0x603DF21A),
    (0x603DF265, 0x603DF267), (0x603DFAC0, 0x603DFAC2),
    (0x609B79A8, 0x609B93C4), (0x609B7908, 0x609B7909), (0x609B6758, 0x609B6760),
)


def inventory():
    data = firmware()
    resource = (ROOT / "analysis/penf_3.1/02_0106_42e00020.decoded.bin").read_bytes()
    assert digest(resource) == mode.RESOURCE_SHA
    names = schema(resource[20710368:20710368 + 272896])
    named = {row["id"]: row for row in names["parameters"]}
    assert named[ID]["name"] == "MODE_TOUCH_ENABLE" and named[ID]["backup_flag"] == 1
    assert named[864]["name"] == "MODE_BRACKET_MF_ONOFF"
    mapped = [first + i for first, n, start, fmt in mode.MAPS
              for i, row in enumerate(mode.table(start, n, fmt)) if row[0] == KEY]
    assert mapped == [ID] and gui.read(0x603FA158 + 4*ID, "HH") == (KEY, 0)
    assert gui.mode_objects()[KEY] == (CURRENT, 1, 1)
    assert gui.read(0x6010C90C, "HHB") == (KEY, 1, 0) and gui.reset([ID])[ID] == 1
    assert gui.read(0x609A4660, "I4xI24xI") == (gui.SET, gui.GET, gui.CHECK)
    assert gui.read(0x603DF486, "3B") == (0, 2, 1)
    assert gui.read(0x609B79A8 + 516*12, "3I") == (ID, 0x609B7908, 1)
    assert gui.read(0x609B7908, "B") == (1,) and gui.w(0x609B675C) == 0x60760FEC
    filters = mode.table(0x603C891C, 54, "HHIHH")
    for _, _, address, count, _ in filters:
        assert [v for k, v, _ in mode.table(address, count, "HBB") if k == ID] == [0]
    lists = [hex(a + 2*i) for a, n in mode.LISTS
             for i, (k,) in enumerate(mode.table(a, n, "H")) if k == ID]
    dependencies = [k for k, a, n in mode.table(0x603A2190, 252, "3I")
                    if (ID,) in mode.table(a, n, "H")]
    assert dependencies == [24, 44, 15210, 4]
    assert all(k != ID for k, in mode.table(0x60372A6C, 460, "H58x"))
    assert gui.read(0x60DB52C4, "3I") == (0x5100, 0x60DB3804, 83)
    assert gui.read(0x60DB3A64, "I8xI") == (0x0200001C, 0)
    assert gui.read(0x60DB45B4, "I8xI") == (0x0200001C, 0x60BAFAE2)
    sites = {BASE + x.start() for x in re.finditer(rb"[\x24-\x27\x2c-\x2f]" + pack("<H", ID), data)}
    confirmed = {a for a, _ in READS + WRITES} | {0x60CBAA5D, 0x60CBF74D}
    assert confirmed <= sites and len(sites) == 21
    return dict(schema_sha256=names["resource_sha256"], key_hits=data.count(pack("<H", KEY)),
                id_hits=data.count(pack("<H", ID)), filters=len(filters), lists=lists,
                dependencies=dependencies, other_load_candidates=sorted(map(hex, sites-confirmed)),
                windows={hex(a): [hex(b), digest(mode.image(a, b-a))] for a, b in CODE + DATA})


def fixture(value, changes=None, *, busy=False, live=None):
    settings = gui.reset((23, 24, 44, 305, 478))
    regions = gui.fixture(settings | {ID: value, 4: 0} | (changes or {}))
    if live is not None:
        saved = {r.address: r.data for r in regions if r.capture}
        buf = bytearray(saved[mode.LIVE])
        pack_into("<I", buf, ID*4, live)
        saved[mode.LIVE] = bytes(buf)
        regions = gui.updated(regions, saved)
    if busy:
        regions = [gui.model(r.address, 0x80, 20, 2) if r.address == 0x606B6BA1 else r
                   for r in regions]
    addr = gui.mode_objects()[0xEA51][0]
    return regions + [
        *(gui.image_region(hex(a), a, b) for a, b in CODE),
        *(gui.image_region(hex(a), a, b, "r") for a, b in DATA),
        gui.Region("15210 pointer", 0xA1C5A5C8, gui.word(addr)), gui.ram(addr, bytes(1)),
        gui.ram(BUFFER, gui.word(EMPTY)),
    ]


def invoke(regions, target, mask=0, frame=0, *, stop=None, **regs):
    result, saved = gui.run(regions, target, mask, frame, CAP, trace=CAP,
                            stops=(stop,) if stop else (), **regs)
    assert result["completed"] == len(result["trace"])
    return result, saved


def cells(saved):
    return saved[CURRENT][0], gui.field(saved, mode.LIVE, 4*ID)


def reads():
    cases = []
    for value in (0, 1, 2):
        regions = fixture(value)
        for start, end in READS:
            res, saved = invoke(regions, start, stop=end, a0=BUFFER)
            gui.ordered(res, READ, gui.GET, 0x602BAD44, 0x602F024A, 0x600750EE)
            assert gui.hits(res, gui.GET) == [305, ID] and gui.hits(res, 0x600750EE)[-1] == KEY
            ptr = gui.hits(res, READ, "a0")[0]
            address = BUFFER if ptr == BUFFER else gui.SP - 4096
            assert address <= ptr and gui.field(saved, address, ptr-address) == value
            assert cells(saved) == (value, value) and not gui.hits(res, 0x600751C5)
            cases.append((start, value, gui.record(res)))
    return dict(sites=[hex(a) for a, _ in READS], **summary(cases))


def cycles():
    rows = []
    for start, end in WRITES:
        for value in (0, 1, 2):
            for busy in (False, True):
                res, saved = invoke(fixture(value, busy=busy), start, stop=end, a3=BUFFER)
                gui.ordered(res, CYCLE, gui.SET)
                assert gui.hits(res, gui.SET, "d1") == [1]
                code, = gui.hits(res, end-3)
                assert code == (0xF0000058 if busy else 0)
                assert gui.field(saved, BUFFER, 0) == 69
                assert gui.hits(res, 0x6075FEDB) == ([] if busy else [ID])
                assert gui.hits(res, 0x600751C5) == ([] if busy else [0x8B54, KEY])
                if not busy:
                    gui.ordered(res, 0x6075FCBC, 0x602B9D91, 0x602BAB99, 0x602C63C0,
                                0x602BB63A, 0x602BAD1C, 0x602F0762, 0x602F029D,
                                0x602BBA66, 0x6075FEDB, 0x607607A1)
                after = value if busy else (2, 0, 1)[value]
                assert cells(saved) == (after, after)
                rows.append(dict(start=hex(start), before=value, busy=busy, after=after,
                                 result=hex(code), status=69, run=gui.record(res)))
    return rows


def viewer():
    rows = []
    for value in (0, 1, 2):
        regions = fixture(value, {426: 1, 267: 0, 64: 0})
        for state in (3, 25):
            obj = bytearray(0x800)
            pack_into("<I", obj, 0x7D4, 1)
            pack_into("<I", obj, 0x7A4, 3)
            res, saved = invoke(regions + [
                gui.ram(gui.CHILD, bytes(obj)), gui.Region("touch", 0x6161CD80, gui.word(gui.PARENT)),
                gui.Region("state", gui.PARENT, bytes(44) + pack("<H", state)),
            ], 0x60CBA8A2, a0=gui.CHILD)
            assert gui.hits(res, gui.GET) == [426, 267, 4, 24, ID]
            assert gui.hits(res, 0x60C89710, "a1") == [0x60F72944 if state == 25 else 0x60F7295C]
            index = saved[gui.CHILD][0x73]
            assert index == 2 + 2*value + (state == 25)
            rows.append(dict(value=value, state=state, index=index, run=gui.record(res)))
    return rows


def eligibility():
    rows = []
    for changes in ({}, {24: 36}, {44: 1}):
        regions = fixture(0, changes)
        res, _ = invoke(regions, 0x60CBF744, stop=0x60CBF757)
        assert gui.hits(res, gui.CHECK) == [ID] and gui.hits(res, gui.CHECK, "d1") == [1]
        assert res["registers"]["d0"] == int(not changes)
        # A separate table-driven test uses mode 2 and token 2000.
        lookup, _ = invoke(regions + [gui.ram(0x618DAB64, bytes(4))], 0x60760F36, 0xF0, 48, d0=ID)
        gui.ordered(lookup, 0x60760F10, 0x60760FEC, 0x602B9EF3, 0x602BD488)
        assert gui.hits(lookup, 0x602B9EF3) == [ID]
        assert lookup["registers"]["d0"] == int(24 in changes)
        rows.append(dict(context=changes, eligible=res["registers"]["d0"], run=gui.record(res),
                         table_result=lookup["registers"]["d0"], table_run=gui.record(lookup)))
    return rows


def consistency():
    rows = []
    for changes, mapping in (({}, (0, 1, 2)), ({24: 36}, (0, 0, 0)), ({44: 1}, (0, 2, 2))):
        cases = []
        corrections = 0
        for current in range(3):
            for live, expected in enumerate(mapping):
                res, saved = invoke(fixture(current, changes, live=live), 0x602BD488, 0xE0, 20,
                                    d0=ID, d1=1, a0=2000)
                gui.ordered(res, 0x602BB81A, 0x602F073C, 0x602BAD44)
                assert cells(saved) == (expected, live)
                changed = current != expected
                assert gui.hits(res, 0x600751C5) == ([KEY] if changed else [])
                assert gui.hits(res, 0x6075FEDB) == ([ID] if changed else [])
                if changed:
                    gui.ordered(res, 0x602BD3DA, 0x602BAEA3, 0x602BB736, 0x602F029D, 0x6075FEDB)
                    corrections += 1
                cases.append((current, live, cells(saved), gui.record(res)))
        rows.append(dict(context=changes, current_by_live=mapping, corrections=corrections,
                         runs=summary(cases)))
    return rows


def alternate():
    rows = []
    for bracket in (0, 1):
        for level in (0, 12):
            state = bytearray(68)
            pack_into("<H", state, 0x22, level)
            regions = fixture(0, {864: bracket}) + [
                gui.Region("touch", 0x6161CD80, gui.word(gui.PARENT)), gui.ram(gui.PARENT, bytes(state))]
            for start, expected in ((0x60D2E7C7, 57 if level == 12 else None), (0x60D2E81C, 59)):
                res, saved = invoke(regions, start, a1=BUFFER)
                assert gui.hits(res, gui.GET) == [305, 864] and cells(saved) == (0, 0)
                status = gui.field(saved, BUFFER, 0)
                assert status == (expected if bracket and expected else EMPTY)
                assert res["registers"]["d0"] == int(status != EMPTY)
                rows.append(dict(start=hex(start), bracket=bracket, level=level,
                                 status=None if status == EMPTY else status, run=gui.record(res)))
    return rows


def snapshots():
    # Each getter starts with the same cells. No cross-call synchronization
    # or live sampling is assumed.
    cases = []
    inputs = [(v, l, False) for v in range(3) for l in range(3)]
    for current, live, shadow in inputs + [(3, 3, False), (255, 255, False), (1, 1, True)]:
        regions = fixture(current, live=live)
        runs = []
        if shadow:
            # Supply an already populated one-key lookup and a warm pointer
            # cache. No parameter file, import or debug service is involved.
            regions.extend([
                gui.Region("override enabled", 0xA1C281E0, gui.word(1)),
                gui.Region("override entry", 0xA1C301E4 + (KEY >> 4)*8,
                           pack("<HHI", KEY, 1, gui.CHILD)),
                gui.ram(gui.CHILD, bytes(1)),
            ])
            result, state = invoke(regions, 0x600750EE, 0xC0, 12, d0=KEY, d1=0, a0=0)
            assert result["registers"]["d0"] == 0 and cells(state) == (1, 1)
            runs.append(gui.record(result))
        observed = []
        for pc, mask, frame in ((READ, 0xB0, 20), (0x602F024A, 0, 4), (0x602F073C, 0, 4)):
            result, state = invoke(regions, pc, mask, frame, d0=ID, a0=BUFFER if pc == READ else 0)
            assert cells(state) == (current, live) and not gui.hits(result, 0x600751C5)
            assert gui.hits(result, 0x600750EE, "a0")[-1] == (mode.LIVE if pc == 0x602F073C else CURRENT)
            runs.append(gui.record(result))
            code = result["registers"]["d0"]
            if pc == READ:
                assert code == 0
                code = gui.field(state, BUFFER, 0)
            observed.append(code)
        assert observed == [current, current, live]
        cases.append(dict(current=current, live=live, shadow=0 if shadow else None,
                          gui_current_live=observed, runs=summary(runs)))
    return cases


def explicit():
    rows = []
    for before, target in ((1, 0), (0, 1)):
        for busy in (False, True):
            res, saved = invoke(fixture(before, busy=busy), gui.SET,
                                d0=ID, d1=0, a0=gui.PROP, a1=target)
            assert res["registers"]["d0"] == (0xF0000058 if busy else 0)
            writes = [(t["d0"], t["d1"], t["a1"]) for t in res["trace"] if t["pc"] == 0x600751C5]
            assert writes == ([] if busy else [(0x8B54, ID, target), (KEY, 0, target)])
            if not busy:
                gui.ordered(res, 0x6075FBED, 0x602B9DAC, 0x602BADC5, 0x602BB63A,
                            0x602BAD1C, 0x602F0762, 0x602F029D, 0x6075FEDB)
            assert cells(saved) == (before if busy else target,)*2
            rows.append(dict(before=before, requested=target, busy=busy,
                             after=cells(saved), run=gui.record(res)))
    return rows


def saves(edits):
    # Transfer only the measured 427 cells into the synthetic Mode fixture.
    # envelope() never crosses BACKEND. Reload is from separately supplied RAM.
    def apply(work, pair):
        work = mode.replace(work, CURRENT, bytes([pair[0]]))
        return mode.replace(work, LIVE, gui.word(pair[1]))

    original = mode.sealed(apply(mode.initial(), (1, 1)), 7)
    after_edit, after_restore = [e["after"] for e in edits if not e["busy"]]
    changed = apply(original, after_edit)
    assert apply(changed, after_restore) == original
    cases = {}
    for name, pair in (("current_only", (0, 1)), ("live_only", (1, 0))):
        offset = (LIVE if name == "live_only" else CURRENT) - mode.MODE
        saved, result = mode.envelope(original, apply(original, pair), offset)
        assert saved == mode.sealed(apply(original, pair), 8)
        cases[name] = dict(reloaded=pair, counter=8, **result)
    saved, result = mode.envelope(original, changed, CURRENT-mode.MODE)
    assert saved == mode.sealed(changed, 8)
    cases["both"] = dict(reloaded=after_edit, counter=8, **result)
    # Put the original values back after an intervening save. Keep the new
    # header so the comparison and counter start at the reloaded generation.
    repaired, result = mode.envelope(saved, apply(saved, after_restore), CURRENT-mode.MODE)
    assert repaired == mode.sealed(original, 9)
    cases["restore_after_save"] = dict(reloaded=after_restore, counter=9, **result)
    return cases


def report():
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    verify_engine()
    static = inventory()
    edits = explicit()
    return dict(main_sha256=digest(firmware()), resource_sha256=mode.RESOURCE_SHA,
                engine_sha256=ENGINE_SHA256, inventory=static, gui_cap=CAP,
                reads=reads(), cycles=cycles(), viewer=viewer(), eligibility=eligibility(),
                consistency=consistency(),
                alternate=alternate(), snapshots=snapshots(), explicit=edits, saves=saves(edits),
                backend_executed=False, suppression_qualified=False, physical_tests=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="Check the saved evidence")
    args = parser.parse_args()
    output = json.dumps(report(), indent=2, sort_keys=True) + "\n"
    if args.compare:
        if output.encode() != (HERE / "evidence.json").read_bytes():
            raise ValueError("Touch evidence mismatch")
        print("Touch evidence matches byte for byte.")
    else:
        sys.stdout.write(output)


if __name__ == "__main__":
    main()
