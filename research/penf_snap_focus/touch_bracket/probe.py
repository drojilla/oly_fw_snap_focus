"""Offline PEN-F E122 3101 touch dispatch and focus bracket boundaries."""

import argparse
import json
from pathlib import Path
from struct import pack, pack_into
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from touch_mechanism import probe as touch
from menu_trace import probe as g
from evidence import ENGINE_SHA256, digest, firmware, verify_engine

CAP = 15000
TOUCH, PANEL, VIEW, LAYER = g.PARENT, g.CONTROLLER, g.CHILD, g.CURSOR
POINT, OBJECT = g.FLAGS, g.VALUES
START, END = 0x60D2E7C7, 0x60D2E81C
DISPATCH = 0x60D22899
SLOT = 0x6161CCF0
SEND = 0x606F11E8
SUBMIT = 0x60175F48

# Half-open additions to the existing touch fixture. The original handler
# and getter windows, registry builders and strict memory model are reused.
PANEL_CODE = (
    (0x60D121DB, 0x60D12226), (0x60D12349, 0x60D1234F), (0x60D1242A, 0x60D12672), (0x60D1EF18, 0x60D1EF49),
    (0x60D1F5C8, 0x60D1F63F), (0x60D1F93A, 0x60D1F9C0),
    (0x60D1FB2C, 0x60D1FB31), (0x60D1FC64, 0x60D1FC76), (0x60D24572, 0x60D247ED),
    (0x60D13A6F, 0x60D13B31), (0x60D178B3, 0x60D17A4B),
    (0x60D1E663, 0x60D1E6F4), (0x60D22424, 0x60D229D2), (0x60D2482A, 0x60D24967),
    (0x60D249BB, 0x60D24C60), (0x60D2E78C, START), (0x60D2F9DB, 0x60D2FA84),
    (0x60D2FB13, 0x60D2FB23), (0x60D2FB81, 0x60D2FC4B), (0x60D2FC51, 0x60D2FC91),
    (0x60D2FCC9, 0x60D2FD01), (0x60BCB4E5, 0x60BCB515),
)
PANEL_DATA = (
    (0x60FAFE00, 0x60FAFE04), (0x60FB0340, 0x60FB0540), (0x60FB5368, 0x60FB53D0),
    (0x60FB1F60, 0x60FB2164), (0x60FBCE8C, 0x60FBCEAC),
    (0x60FC37EC, 0x60FC3898), (0x60FCAA04, 0x60FCAB90), (0x60FD0A00, 0x60FD0A0C),
)


def windows(code, data=()):
    return [g.image_region(hex(a), a, b, access)
            for ranges, access in ((code, "rx"), (data, "r")) for a, b in ranges]


def run(regions, target, mask=0, frame=0, *, stop=None, allocations=(), **regs):
    result, saved = g.run(regions, target, mask, frame, CAP, trace=CAP,
                          stops=(stop,) if stop else (), allocations=allocations, **regs)
    assert 0 < result["completed"] == len(result["trace"]) <= CAP
    for setter in (g.SET, 0x600751C5, 0x602BC3E3):
        assert not g.hits(result, setter)
    if touch.CURRENT in saved:
        assert touch.cells(saved) == (0, 0)
    return result, saved


def fixture(master=1, bracket=1, drive=0, exposure=3, movie=0, panel_on=1, supported=1, count=None, live=None):
    if count is None:
        count = 5 if master and bracket else 0
    regions = touch.fixture(0, {0: drive, 24: exposure, 25: 1, 44: movie, 140: 0, 762: 0, 426: panel_on,
                                605: master, 863: supported, 864: bracket, 866: 5, 1195: count})
    if live is not None:
        saved = {r.address: r.data for r in regions if r.capture}
        buf = bytearray(saved[touch.mode.LIVE])
        pack_into("<I", buf, 864*4, live)
        regions = g.updated(regions, saved | {touch.mode.LIVE: bytes(buf)})
    return regions


def panel():
    # Build the action pairs once. Reuse the resulting RAM as read-only data.
    base = 0x6161CCC0
    code = windows(PANEL_CODE, PANEL_DATA)
    init, saved = run(code + [g.ram(base, bytes(152))], 0x60D24572)
    assert [g.field(saved, base, SLOT-base+i*8+4) for i in range(3)] == [0x60D1E6ED, START, END]
    for i in range(3):
        assert g.field(saved, base, SLOT-base+i*8) == 0xFFFFFFFF
    common = code + [
        g.Region("actions", base, saved[base]), g.Region("touch pointer", 0x6161CD80, g.word(TOUCH)),
        g.Region("panel pointer", 0x6161BFBC, g.word(PANEL)), g.ram(PANEL, bytes(52)),
        g.ram(0x6161BFB8, bytes(4)), g.ram(0x6161C608, bytes(4)),
        g.ram(0x6161CD7C, bytes(4)), g.ram(0x6161CD84, bytes(32)), g.ram(0x61A99204, bytes(24)),
        g.Region("fill", 0x4700159A, g.image_region("source", 0x6115E79A, 0x6115E811).data, "rx"),
        g.model(0x606F5EA7, 0, 0),  # common +20 returns 0, select the 39-row list
    ]
    switches, states = [], {}
    for previous in (0, 12):
        state = bytearray(68)
        pack_into("<HH", state, 32, 14, previous)
        regions = common + [g.ram(TOUCH, bytes(state))]
        # Enter the panel-change tail with destination 0. Stop at the panel
        # service lookup after the stock copy of its gesture flags.
        res, saved = run(fixture() + regions, 0x60D13A6F, 0xF0, 80, stop=0x60D2FB13,
                         d2=1, d3=0, a3=0, allocations=((g.WRAPPER, 1), (VIEW, 4), (LAYER, 4)))
        g.ordered(res, 0x60D2FCA5, 0x60D178D3, 0x60D22448, 0x60D24A11, 0x60D2486C,
                  0x60D2E7A9, 0x60D2E78C, 0x60D2F9DB)
        assert g.hits(res, g.GET) == [305, 426]
        assert g.field(saved, 0x6161BFB8, 0) == VIEW and g.field(saved, VIEW, 0) == 0x60FBCE8C
        assert g.field(saved, PANEL, 12, "H") == 31 and g.field(saved, PANEL, 16) == 0x60FC3894
        assert g.field(saved, 0x6161C608, 0) == SLOT
        assert saved[0x6161CD84] == pack("<8I", *([1]*7), 0)
        assert g.field(saved, TOUCH, 32, "H") == 255 and g.field(saved, TOUCH, 34, "H") == previous
        switches.append(dict(previous=previous, run=g.record(res)))
        states[previous] = g.updated(regions, saved) + [g.Region("view", VIEW, saved[VIEW])]
    return states, dict(initializer=g.record(init), switches=switches)


def response(pc, mask, frame, value, *, pointer=False):
    # Synthetic immediate result followed by a return with the caller's frame.
    load = b"\xfc\xdc" if pointer else b"\xfc\xcc"
    return g.Region(f"response {pc:x}", pc, load + pack("<IBBB", value, 0xDF, mask, frame), "rx")


def dispatch(states, gesture, previous, *, point=(360, 240), settings=None, active=255, match=True):
    settings = settings or {}
    regions = fixture(**settings) + states[previous]
    if active != 255:
        state = {r.address: r.data for r in regions if r.capture}
        obj = bytearray(state[TOUCH])
        pack_into("<H", obj, 32, active)
        regions = g.updated(regions, state | {TOUCH: bytes(obj)})
    # A null payload and an unrecognized gesture are separate negative controls.
    request = pack("<7I", 0x9100, 0, 0, POINT if gesture is not None else 0, 0, 0, 0)
    regions += [g.ram(OBJECT, request), g.Region("point", POINT, pack("<Bxhh", gesture or 0, *point)),
                response(0x60D153B0, 0x80, 8, 0x6000 if match else 0x6001),
                g.model(0x60BD2D43, 0, 4), g.model(0x60BD45D2, 0x20, 8),
                g.model(0x60D11213, 0xE0, 16), g.model(0x60D10620, 0x30, 8)]
    enabled = settings.get("bracket", 1) == 1
    delivered = gesture is not None and settings.get("panel_on", 1) == 1
    invoked = delivered and match and gesture in (1, 2, 3, 4, 5, 7)
    alloc = [(LAYER, 4), (g.WRAPPER, 4)] if invoked else []
    if delivered and not match and gesture in (3, 4, 5, 7):
        alloc = [(LAYER, 4)]
    res, saved = run(regions, 0x60D121DB, stop=0x60D12672, d2=0, a3=OBJECT, allocations=alloc)
    g.ordered(res, 0x60D1234A, 0x60D1242A)
    assert saved[0x61B960B2][0] == settings.get("bracket", 1)
    assert g.field(saved, touch.mode.LIVE, 864*4) == settings.get("live", settings.get("bracket", 1))
    action = g.hits(res, 0x60D1E69B)
    inside = 0 <= point[0] <= 719 and 0 <= point[1] <= 479
    slot = None
    if invoked:
        g.ordered(res, 0x60D12553, DISPATCH, 0x60D249BB, 0x60D2486C, 0x60D2E78C, 0x60D24A24)
        assert g.hits(res, DISPATCH) == [3 if gesture == 7 else gesture]
        if active in (244, 255):
            assert g.hits(res, 0x60BCB4E5)
            if inside:
                slot = {1: 1, 2: 1, 3: 0, 4: 2, 5: 2, 7: 0}[gesture]
    else:
        assert not g.hits(res, DISPATCH)
    assert action == ([] if slot is None else [slot])
    reads = [] if gesture is None else [305, 426]
    assert g.hits(res, g.GET) == reads + ([305, 864] if slot else [])
    if slot:
        g.ordered(res, 0x60D1E6E8, START if slot == 1 else END, touch.READ, g.GET)
    direct = enabled and (slot == 2 or (slot == 1 and previous == 12))
    fallback = delivered and gesture in (3, 4, 5, 7) and previous == 12 and not direct
    assert bool(g.hits(res, 0x60D1F93D)) == fallback
    status = g.field(saved, g.SP-4096, 4096-120+40)
    expected = (57 if slot == 1 else 59) if direct else 59 if fallback else 44
    assert status == expected, (status, expected, gesture, previous)
    after = [g.field(saved, TOUCH, off, "H") for off in (32, 34)]
    assert after == ([244, 0] if direct else [255, 0] if fallback else [active, previous])
    return dict(gesture=gesture, prior=previous, point=point, active=active, settings=settings,
                match=match, action=slot, fallback=fallback, status=status, after=after, run=g.record(res))


APP_CODE = (
    (0x60BAF84D, 0x60BAF8A3), (0x60BAF908, 0x60BAF925), (0x60BB0075, 0x60BB0099),
    (0x60BA8C0C, 0x60BA8C37), (0x60BA8C87, 0x60BA8D13), (0x60BB90F0, 0x60BB910C),
    (0x60B9C9E1, 0x60B9CA2A), (0x60735A93, 0x60735ADE), (0x606C2432, 0x606C2438),
    (0x606C2AC8, 0x606C2AD5), (0x607369EA, 0x60736A4A), (0x607382E8, 0x6073833A),
    (0x606DA040, 0x606DA12E), (0x606DD447, 0x606DD556), (0x606B6C7D, 0x606B6C86),
    (0x606B6B20, 0x606B6B5C), (0x606B74B2, 0x606B74FB), (0x606F1117, 0x606F113E),
    (0x606BFE64, 0x606BFE81), (0x606B8B1C, 0x606B8B3A), (0x6094EF8E, 0x6094EFAD),
)
APP_DATA = ((0x609A4B04, 0x609A4B08), (0x6097F538, 0x6097F53C))
# Grant initial eligibility, end-release and recview. Keep the actual raw MF
# branch, gesture guard, repeated-start check and message builder executable.
APP_MODELS = {
    0x60B9CB37: (0xC0, 24), 0x60BA03C5: (0x80, 8), 0x60B9E2FC: (0xE0, 40, 1),
    0x60B9DA6D: (0xE0, 36), 0x606B49EC: (0xA0, 12), 0x606B970E: (0xF0, 24),
    0x60736D9F: (0, 4), 0x606BAA50: (0x80, 4), 0x60314FAF: (0xC0, 20, 1),
    0x606B4D9E: (0xA0, 12), 0x606B4D81: (0, 4), 0x606B4D91: (0, 4),
}


def rows(state):
    key, address, count = g.read(0x60DB52C4 + 12*(state-0x5100), "3I")
    assert key == state
    return {msg: handler for msg, _, _, handler in touch.mode.table(address, count, "4I")}


def application(state, status, *, started=0, settings=None):
    settings = settings or {}
    events = dict(touch.mode.table(0x601F942C, 54, "2I"))
    assert [events[i] for i in (57, 58, 59)] == [0x0200000E, 0x0200000F, 0x02000010]
    handler = rows(state)[events[status]]
    assert handler in (0x60BAF84D, 0x60BB0075, 0x60BAF908)
    regions = fixture(**settings) + windows(APP_CODE, APP_DATA) + [
        *(g.model(pc, *args) for pc, args in APP_MODELS.items()),
        g.Region("shoot pointer", 0x6160286C, g.word(OBJECT)),
        g.Region("shoot", OBJECT, g.word(0x609A48B8)), g.ram(0x61600AAC, g.word(started)),
        g.Region("normal", 0x61600B64, bytes(4)), g.ram(POINT, bytes(40)),
        response(0x60950A6E, 0, 4, POINT, pointer=True),
        response(0x606F11D6, 0, 0, 0, pointer=True),  # no sender token
    ]
    ignore = handler == 0x60BB0075
    blocked = settings.get("movie") or settings.get("exposure") == 115
    repeat = status == 57 and started and not (settings.get("master", 1) and settings.get("bracket", 1))
    stop = None if ignore else 0x606DA117 if blocked else 0x606DA0A4 if repeat else SEND
    result, saved = run(regions, handler, stop=stop)
    if ignore:
        assert result["completed"] == 2
    else:
        if status == 57:
            g.ordered(result, 0x60BA8C0C, 0x60735A93, 0x606C2AC8, 0x602F024A, 0x60BA8C87)
            assert not g.hits(result, 0x60BA9209)
        else:
            g.ordered(result, 0x60BA8CD1)
        g.ordered(result, 0x607382E8, 0x606DA040, 0x606DD447)
        assert g.hits(result, 0x606DA040) == [int(status == 59)]
    message = None
    if stop == SEND:
        g.ordered(result, 0x606DD551, 0x606F1117, 0x606BFE64)
        assert result["registers"]["a1"] == POINT
        message = [g.field(saved, POINT, 4, "H"), g.field(saved, POINT, 32), g.field(saved, POINT, 36)]
        assert message == [0x4044, int(status == 59), 0]
    else:
        assert not g.hits(result, 0x606BFE64)
    assert 427 not in g.hits(result, 0x602F024A)
    assert g.field(saved, 0x61600AAC, 0) == (1 if status == 57 and message else started)
    return dict(state=hex(state), status=status, started=started, settings=settings,
                handler=hex(handler), current_reads=g.hits(result, 0x602F024A),
                stop=hex(stop) if stop else "return", message=message, run=g.record(result))


SEQUENCE_CODE = (
    (0x607EBFC0, 0x607EBFCF), (0x608232C4, 0x608232D4), (0x60818A7D, 0x60818D08),
    (0x6083416F, 0x6083417E), (0x6083425B, 0x60834318), (0x608311DA, 0x60831201),
    (0x606B77ED, 0x606B77F6), (0x6084069F, 0x608406B0), (0x608422CA, 0x608424A3),
    (0x608144DE, 0x60814570), (0x6082D75F, 0x6082D779), (0x60828C09, 0x60828C57),
    (0x6081837B, 0x608183AC), (0x606B4CD9, 0x606B4CE0), (0x606C1074, 0x606C1083),
    (0x6094EFDE, 0x6094EFEF), (0x6094F074, 0x6094F080),
)
TAKE_CODE = (
    (0x60815498, 0x608154A7), (0x6082FBA0, 0x6082FC8D), (0x6079D78C, 0x6079D806),
    (0x60840FF8, 0x6084103E), (0x60829E06, 0x60829F70), (0x6082BEF8, 0x6082BF06),
    (0x6079D26A, 0x6079D27E), (0x6030952C, 0x60309585), (0x6025B77F, 0x6025B78A),
    (0x60498438, 0x6049846A), (0x6049855C, 0x60498566), (0x6049858F, 0x604985A4),
    (0x6082CD09, 0x6082CD74), (0x6082D6F9, 0x6082D715), (0x6082FE9C, 0x6082FEF8),
    (0x6079D877, 0x6079D894), (0x603045CF, 0x603045F1), (0x606B7608, 0x606B7611),
)
SEQUENCE_DATA = ((0x609F7350, 0x609F8490), (0x60966F70, 0x60966F80))
# Model the start predicate at +4412 and external notification bookkeeping.
SEQUENCE_MODELS = {
    0x6082CE78: (0, 0, 1), 0x6082BC2B: (0, 4), 0x60931E5F: (0xB0, 16),
    0x60839C58: (0xF0, 32),
}
TAKE_MODELS = {
    0x6079FD9F: (0xA0, 24, 1), 0x608148B7: (0, 12), 0x602F2CBB: (0xC0, 12),
    0x602E13EA: (0xA0, 16), 0x602E12A6: (0xA0, 12), 0x602E143C: (0xE0, 16),
    0x602E12E5: (0xE0, 16), 0x602E14B9: (0xF0, 20), 0x60499458: (0xA0, 12),
    0x604994D4: (0xE0, 16), 0x606B6C6B: (0, 0), 0x6082BCF3: (0, 4),
    0x6082BD19: (0x20, 8), 0x607F56C1: (0, 4),
}


def sequence_fixture(flags, substate):
    obj = bytearray(756)
    for offset, value in ((0, 0x609F7350), (564, PANEL), (680, TOUCH), (748, substate)):
        pack_into("<I", obj, offset, value)
    return fixture() + windows(SEQUENCE_CODE, SEQUENCE_DATA) + [
        g.ram(OBJECT, bytes(obj)), g.ram(0x61604838, pack("<II", flags, 0)),
        g.ram(0x61604880, bytes(4)), g.ram(0x61600B8C, bytes(4))]


def sequence(message, *, flags=0, substate=16, eligible=True):
    # Re-enter the receiver with the two observed fields. Queue delivery,
    # virtual object identity and substate are independent assumptions.
    kind, gesture, delay = message
    assert kind == 0x4044 and delay == 0 and gesture in (0, 1)
    regions = sequence_fixture(flags, substate)
    if eligible:
        regions = [g.model(r.address, 0x80, 20, 1) if r.address == 0x606B6BA1 else r for r in regions]
    regions += [*windows(((0x606BFE64, 0x606BFE81), (0x606B8B1C, 0x606B8B3A),
                          (0x6094EF8E, 0x6094EFAD))),
                *(g.model(pc, *args) for pc, args in SEQUENCE_MODELS.items()),
                g.Region("receiver", VIEW, bytes(2836) + g.word(OBJECT)),
                g.Region("gesture", LAYER, g.word(gesture)), g.ram(POINT, bytes(40)),
                response(0x60950A6E, 0, 4, POINT, pointer=True)]
    stop = None
    if gesture == 0:
        stop = 0x608350DF if eligible else 0x60818B81
    elif flags and substate == 19:
        stop = 0x60839BCE
    result, saved = run(regions, 0x607EBFC0, 0x20, 8, stop=stop, a0=VIEW, a1=LAYER, d0=delay)
    g.ordered(result, 0x608232C4, 0x60818A7D)
    if gesture == 0:
        g.ordered(result, 0x6083425B)
        if eligible:
            g.ordered(result, 0x6082CE78, 0x608311DA, 0x608144DE, 0x608311F7, 0x608422FB)
    else:
        g.ordered(result, 0x60818C14, 0x6082D75F)
        assert not g.hits(result, 0x608311DA) and not g.hits(result, 0x608422FB)
        if flags:
            g.ordered(result, 0x608311F7, 0x608423D1, 0x6081837B)
    after = g.field(saved, 0x61604838, 0)
    assert after == (0x50008000 if gesture == 0 and eligible else flags)
    return dict(gesture=gesture, eligible=eligible, flags=hex(flags), substate=substate,
                after=hex(after), stop=hex(stop) if stop else "return", run=g.record(result))


def take(flags, *, prepare=False, buffer_ready=True):
    regions = sequence_fixture(flags, 16) + windows(TAKE_CODE) + [
        *(g.model(pc, *args) for pc, args in TAKE_MODELS.items()),
        g.model(0x60765C60, 0xA0, 12, int(buffer_ready)), g.ram(0x61600AE8, bytes(4)),
        g.Region("cached MF", LAYER, bytes(6) + b"\x01"),
        g.Region("AF cache", 0xA1C5CBC4, g.word(LAYER)),
        g.Region("pixel shift", 0xA1C5CDEC, g.word(g.mode_objects()[0xF0C1][0])),
        g.Region("idle handle", TOUCH+1968, bytes(4))]
    stop = 0x6030E332 if buffer_ready else 0x60829E96
    if prepare:
        result, _ = run(regions, 0x60815498, frame=16, stop=stop, a2=OBJECT)
        g.ordered(result, 0x6082FBA0, 0x6082D75F, 0x6082FBCF, 0x6079D78C)
    else:
        result, _ = run(regions, 0x60840FF8, 0x20, 4, stop=stop, a0=OBJECT)
        assert g.hits(result, 0x60829E06) == [375]
        g.ordered(result, 0x6082BEF8, 0x60498438, 0x60498460, 0x6082CD09, 0x6082D6F9)
        assert g.hits(result, 0x602F024A) == [140, 25]
        if buffer_ready:
            g.ordered(result, 0x60841037, 0x6082FE9C, 0x6079D877)
    args = None
    if buffer_ready:
        g.ordered(result, 0x6079FD9F, 0x603045CF)
        args = [result["registers"][r] for r in ("d0", "d1")]
        assert args == ([4095, 5] if prepare else [3327, 1])
    else:
        assert not g.hits(result, 0x603045CF)
    return dict(prepare=prepare, buffer_ready=buffer_ready, args=args, stop=hex(stop), run=g.record(result))


LENS_CODE = (
    (0x604352F4, 0x60435477), (0x6049915A, 0x604992C4),
    (0x60486B49, 0x60486B61), (0x604958AF, 0x60495920), (0x60435014, 0x604350E3),
    (0x6015C8FD, 0x6015C906), (0x60160FB1, 0x60160FDF), (0x6015EAC8, 0x6015EB2A),
    (0x60170CB1, 0x60170D7A), (0x6015EB77, 0x6015EBDE), (0x60173387, 0x60173410),
    (0x6017343C, 0x601736C7), (0x6015AD5E, 0x6015AD77),
)
LENS_DATA = ((0x605F03EC, 0x605F04EC), (0x601BD2A4, 0x601BD2D0))
LENS_MODELS = {
    0x60499458: (0xA0, 12), 0x6049955B: (0, 4), 0x6049953A: (0x80, 24),
    0x60158FE1: (0, 0, 1), 0x60022EE7: (0, 4), 0x601761C1: (0xA0, 12, 1),
    0x6015F013: (0xC0, 12), 0x6015F001: (0, 32),
}
STEP, QUEUE = 0x6189F5F8, 0x6184D7E1


def lens(*, count=5, current=1000, step=30, phase=5, event=50, inhibit=False, force=False):
    # Synthetic lens coordinates and a later frame (index 1). The probe
    # supplies continuation, worker wakeup and completion independently.
    lens_info, packet, worker_input, identifier = g.PARENT, g.CONTROLLER, g.CHILD, g.CURSOR
    lens_data = bytearray(60)
    pack_into("<h", lens_data, 38, current)
    pack_into("<h", lens_data, 20, 100)
    stage = bytearray(31)
    pack_into("<H", stage, 2, 1)
    pack_into("<H", stage, 28, step)
    stage[30] = int(inhibit)
    regions = fixture(bracket=int(not force), count=count) + windows(LENS_CODE, LENS_DATA) + [
        *(g.model(pc, *args) for pc, args in LENS_MODELS.items()),
        g.Region("count cache", 0xA1C5CDE4, g.word(0x61B961A2)), g.ram(POINT, bytes(4)),
        g.Region("lens pointer", 0xA1C40090, g.word(lens_info)), g.Region("lens", lens_info, bytes(lens_data)),
        g.Region("task", OBJECT, bytes(6) + bytes([1, 0, 0, 0, 0, phase])),
        g.ram(STEP, bytes(stage)), g.ram(QUEUE, bytes(23)),
        g.ram(0x618A36A4, bytes(4)), g.ram(0x6184E044, bytes(4)), g.ram(0x6184E06C, bytes(4)),
        g.Region("worker", worker_input, pack("<I6xH4xI", lens_info, 2, identifier)),
        g.Region("worker event", identifier, pack("<H", event)), g.ram(packet, bytes(44)),
        response(0x6017E4DC, 0xE0, 28, packet, pointer=True),
    ]
    first, saved = run(regions, 0x604352F4, 0xF0, 48, a0=POINT, a1=POINT+2)
    assert g.hits(first, 0x600750EE) == [0x96E2]
    result = first["registers"]["d0"]
    index = g.field(saved, STEP, 2, "H")
    assert (result, index, g.field(saved, POINT, 0, "H")) == ((2, 2, step) if count else (0, 1, 0))
    case = dict(count=count, current=current, step=step, phase=phase, event=event,
                result=result, index=index, inhibit=inhibit, force=force, runs=[g.record(first)])
    if not count and not force:
        return case
    regions = g.updated(regions, saved)
    cont, saved = run(regions, 0x60486B49, a2=OBJECT, stop=0x60486B61)
    case["runs"].append(g.record(cont))
    for getter in (g.GET, 0x602F024A, 0x600750EE):
        assert not g.hits(cont, getter)
    if phase not in (5, 21):
        assert not g.hits(cont, 0x60435014) and not any(saved[QUEUE])
        return case
    if inhibit:
        assert g.hits(cont, 0x60435014) and not g.hits(cont, 0x6015EAC8) and not any(saved[QUEUE])
        return case
    g.ordered(cont, 0x604958AF, 0x60435014, 0x6015C8FD, 0x6015EAC8)
    target = max(current-step, 100)
    assert saved[STEP][1] == int(current-step <= 100)
    assert saved[QUEUE][0] & 1 and saved[QUEUE][3:7] == pack("<BBH", 1, 1, target)
    case.update(target=target, clipped=saved[STEP][1])
    regions = g.updated(regions, saved)
    accepted = event in (50, 52)
    worker, saved = run(regions, 0x60170CB1, 0xF0, 28, a0=worker_input, stop=SUBMIT if accepted else 0x60170D0C)
    case["runs"].append(g.record(worker))
    if not accepted:
        assert not g.hits(worker, 0x60173387)
        return case
    g.ordered(worker, 0x60170CF7, 0x6015EB77, 0x60173387, 0x60173409)
    assert worker["registers"]["a0"] == packet and saved[packet][18:20] == bytes([0xA0, 0xA0])
    assert g.field(saved, packet, 4) == QUEUE+3 and g.field(saved, packet, 8) == 0x6017343C
    callback, saved = run(g.updated(regions, saved), 0x6017343C, a0=packet, d0=0, stop=SUBMIT)
    case["runs"].append(g.record(callback))
    g.ordered(callback, 0x601735CC, 0x601735F6, 0x6017361D, 0x60173645, 0x601736C2)
    assert callback["registers"]["a0"] == packet and saved[packet][18:20] == bytes([0xA0, 0xB9])
    case["request_target"] = g.field(saved, packet, 20, "H")
    assert case["request_target"] == target
    return case


def settings_checks():
    checks = []
    code = ((0x602F0247, 0x602F024A), (0x602BC3CA, 0x602BC3FF),
            (0x602BCA69, 0x602BCAC1), (0x60818677, 0x60818697))
    data = ((0x6037D500, 0x6037D530), (0x603DF6A3, 0x603DF6A5))
    for master, bracket, count in ((0, 0, 0), (0, 1, 0), (1, 0, 0), (1, 1, 0), (1, 1, 5)):
        rs = fixture(master, bracket, count=count) + windows(code, data)
        enabled = master and bracket
        sync = enabled and count != 5
        result, _ = run(rs, 0x602BCA69, 0xC0, 12, d0=0, stop=0x602BCAB8 if sync else 0x602BCABD)
        reads = [605] + ([864] if master else [])
        assert g.hits(result, 0x602F024A) == reads + ([866, 1195] if enabled else []) + ([866] if sync else [])
        pending = [result["registers"][k] for k in ("a0", "a1")] if sync else None
        assert pending == ([1195, 5] if sync else None)
        flags, _ = run(rs, 0x60818677, stop=0x60818697, d2=0)
        assert g.hits(flags, 0x602F024A) == reads
        flag = flags["registers"]["d2"]
        assert flag == (0x8000 if enabled else 0)
        checks.append(dict(master=master, bracket=bracket, count=count, pending=pending, flag=flag,
                           runs=[g.record(result), g.record(flags)]))
    limits = []
    for supported in (0, 1):
        rs = fixture(supported=supported) + windows((), ((0x603992A0, 0x603992B8), (0x6037D908, 0x6037D910)))
        result, _ = run(rs, 0x602B9EF3, 0x80, 8, d0=864, d1=2, a0=2000)
        value = result["registers"]["d0"]
        assert value == (0 if supported else 256)
        limits.append(dict(supported=supported, rule=value, run=g.record(result)))
    return dict(linkage=checks, limits=limits)


def inventory():
    resource = (touch.ROOT / "analysis/penf_3.1/02_0106_42e00020.decoded.bin").read_bytes()
    assert digest(resource) == touch.mode.RESOURCE_SHA
    schema = touch.schema(resource[20710368:20710368+272896])
    parameters = {row["id"]: row for row in schema["parameters"]}
    names = {k: row["name"] for k, row in parameters.items()}
    for k in (605, 864):
        assert [v["value"] for v in parameters[k]["values"]] == [0, 1]
    assert [v["value"] for v in parameters[869]["values"]] == list(range(1, 11))
    for k, pc, name in ((863, 0x6110775E, "MODE_BRACKET_MF_ENABLED_LENS"),
                        (1195, 0x611077CA, "MODE_BRACKET_MF")):
        assert g.read(pc+9, "H") == (k,)
        assert touch.mode.image(g.w(pc+2), 40).split()[0].decode("ascii") == name
        names[k] = name
    items = {}
    for k, key in ((605, 0x93F1), (863, 0x8D81), (864, 0x8D91),
                   (866, 0x8DB2), (869, 0x9731), (1195, 0x96E2)):
        assert g.read(0x603FA158 + 4*k, "HH") == (key, 0)
        address, n, width = g.mode_objects()[key]
        assert n == 1
        items[k] = dict(name=names[k], key=hex(key), current=hex(address), width=width,
                        live=hex(touch.mode.LIVE + 4*k), reset=g.reset([k])[k])
    assert names[864] == "MODE_BRACKET_MF_ONOFF" and items[864]["current"] == "0x61b960b2"
    assert g.read(0x60127200, "HHB") == (0x8D91, 1, 0)
    assert g.read(0x603E3CD0, "H2xI") == (864, 0x603DFAC0) and g.read(0x603DFAC0, "BB") == (0, 1)
    assert g.read(0x603A16C4, "HHII") == (864, 2000, 0x603992A8, 1)
    assert g.read(0x603992A0, "6I") == (863, 0, 0x603992A0, 1, 0x6037D908, 2)
    assert g.read(0x6037D908, "4H") == (0, 0, 1, 0)
    assert g.read(0x603788A4, "I20xI20xI") == (864, 0x602C014E, 0x602C2C5E)
    assert g.read(0x60FB211C, "HHII") == (0, 0x6000, 31, 0x60D22448)
    assert g.read(0x60FB0520, "II") == (0xFC, 0x60D12349)
    assert g.w(0x60FCAB0C+31*4) == 0x60D2E7A9 and g.read(0x60FC3894, "2H") == (31, 255)
    assert g.read(0x60FC3884, "4I") == (0x60FC380C, 0x60FC3848, 243, 0x60FC3864)
    assert g.w(0x60FC380C) == 0x60FC37EC and g.read(0x60FC37EC, "4h") == (0, 0, 719, 479)
    actions = [g.read(a, "HH") for a in g.read(0x60FC3848, "7I")]
    assert actions == [(244, i) for i in (1, 1, 0, 2, 2, 0, 0)]
    assert g.w(0x60FB5368+10*4) == 0x60D1F93A
    assert g.read(0x605F017C, "II") == (0x604, 0x60486B49)
    assert g.w(0x601BD2A4+8) == 0x60170CF7
    # Confirm the task, sequence and subapplication diagnostics, including NUL.
    labels = (
        (0x605EF78F, 22, "971770dd2a84fa333759b459d44db91b7b9ee2990c7cafae2126e34da6e63c5a"),
        (0x609FD617, 14, "264f8475683f68d9090ab2dbe1ecc6f97ace57fff3e5a81e539f6c7cee73f6fa"),
        (0x60DAF1E8, 36, "ed1b8c99d87205ffa5ff7e92f3d417418ccc71758a2aa50a5512ec4e68b02894"),
    )
    for pc, size, expected in labels:
        assert digest(touch.mode.image(pc, size)) == expected
    assert all(rows(s)[0x0B00000A] == 0x60BB0078 for s in (0x5101, 0x5104, 0x5106))
    states = {hex(s): [hex(rows(s).get(k, 0)) for k in (0x0200000E, 0x02000010)]
              for s in range(0x5100, 0x510D)}
    return dict(settings=items, states=states, schema_sha256=schema["resource_sha256"])


def report():
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    verify_engine()
    static = inventory()
    states, setup = panel()
    matrix = [dispatch(states, gesture, prev, settings=dict(bracket=b))
              for b in (0, 1) for prev in (0, 12) for gesture in (1, 2, 3, 4, 5, 7)]
    controls = [dispatch(states, gesture, 12, **params)
                for params in (dict(match=False), dict(settings=dict(panel_on=0)),
                               dict(active=14), dict(active=244),
                               *(dict(point=p) for p in ((0, 0), (719, 479), (-1, 0), (720, 479), (0, 480))))
                for gesture in (1, 4)]
    controls += [dispatch(states, gesture, 12) for gesture in (None, 0)]
    controls += [dispatch(states, gesture, prior, settings=dict(bracket=b, live=1-b))
                 for b in (0, 1) for gesture, prior in ((1, 12), (4, 0))]
    subapp, saved = run(windows(APP_CODE) + [g.ram(OBJECT, bytes(100)), g.model(0x60BB8205, 0x30, 12)],
                        0x60BB0078, a1=OBJECT)
    assert g.field(saved, OBJECT, 96) == 0x510C
    setup["subapp"] = g.record(subapp)
    # Independent deliveries, even where we reuse a measured output below.
    variations = [{}, dict(master=0), dict(count=0), dict(supported=0), dict(drive=1), dict(drive=3),
                  dict(exposure=4), dict(exposure=5), dict(exposure=6), dict(exposure=115), dict(movie=1)]
    varied = [dispatch(states, gesture, prior, settings=changes)
              for changes in variations for gesture, prior in ((1, 12), (4, 0))]
    apps = [application(0x5100, row["status"], settings=row["settings"]) for row in varied]
    apps += [application(0x5100, 57, started=1, settings=changes)
             for changes in ({}, dict(master=0), dict(bracket=0))]
    apps += [application(0x510C, msg, started=prior) for prior in (0, 1) for msg in (57, 59)]
    start, end = apps[0]["message"], apps[1]["message"]
    assert end == apps[-1]["message"]
    seq = [sequence(start), sequence(start, eligible=False), sequence(end)]
    flags = int(seq[0]["after"], 16)
    seq.append(sequence(end, flags=flags, substate=19))
    shots = [take(flags, prepare=True), take(flags), take(flags, buffer_ready=False)]
    optics = [lens(), lens(current=118, phase=21, event=52), lens(step=0), lens(count=0),
              lens(phase=4), lens(inhibit=True), lens(event=49), lens(count=0, force=True)]
    return dict(main_sha256=digest(firmware()), resource_sha256=touch.mode.RESOURCE_SHA,
                engine_sha256=ENGINE_SHA256, cap=CAP, inventory=static, setup=setup,
                settings=settings_checks(), matrix=matrix, controls=controls, variations=varied,
                application=apps, sequence=seq, take=shots, lens=optics, physical_tests=0,
                continuous_execution=False, admission_qualified=False, backend_executed=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="Check the saved evidence")
    args = parser.parse_args()
    output = json.dumps(report(), indent=2, sort_keys=True) + "\n"
    if args.compare:
        if output.encode() != (HERE / "evidence.json").read_bytes():
            raise ValueError("Touch bracket evidence mismatch")
        print("Touch bracket evidence matches byte for byte.")
    else:
        sys.stdout.write(output)


if __name__ == "__main__":
    main()
