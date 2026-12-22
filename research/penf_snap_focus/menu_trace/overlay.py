"""E122 3101 direct controls. Run locally, with no GUI, scheduler or hardware."""

import argparse
from collections import defaultdict
from contextlib import redirect_stdout
from io import StringIO
import re
from struct import pack, pack_into, unpack

if __package__:
    from . import probe as p
else:
    import probe as p

# Complete static scan and 76 bounded runs recorded in MENU-STUDY.md.
GNU_SHA256 = "1f2c7c93578c612d8526ca5d4c27c4a89da8827a2f642962b6b255dfda671bbb"

SUB, MAIN, HALF = 0x9031, 0x9032, 0x9000
START, END, REFRESH = 0xF805, 0x972B, 0x971D
CALLBACK = 0x602BFC6B
INFO, REQUEST, SELECTED = 0x1900F000, 0x61A92878, 0x6161B81C
SCP_KEY = 0x6161B7E0
MODES = (0, 1, 2, 3, 5)
STILL = (290, 1247, 1252)
CURRENT = (25, 78, 1251)
CHOICES = ((0, 0, 0), (2, 0, 0), (1, 0, 0), (0, 1, 0), (2, 0, 1))
GROUPS = (CURRENT, STILL, (291, 1248, 1253), (537, 538, 539), (540, 541, 542))


def reader_candidates():
    """Literal loads followed by a nearby getter. No control flow assumed."""
    data = p.firmware()
    targets = {0x602F024A, 0x602F0253, 0x602B9F84, 0x602B9F9F, 0x602BAD44, 0x602BB81A,
               0x602F073C, 0x602BBBEE, 0x602F033D, 0x60B9C9E1, 0x60B9C98E, 0x60D43678,
               0x607359EF, 0x60735A93, 0x606C2AC8, 0x600750EE, 0x600750C4}
    for key in [k for group in GROUPS for k in group] + [0xC021, 0x8DE1, 0x6761]:
        if key < 128:
            load = bytes([0x80, key])
        elif key < 32768:
            load = b'\x2c' + pack('<H', key)
        else:
            load = b'\xfc\xcc' + p.word(key)
        found = defaultdict(list)
        for match in re.finditer(re.escape(load), data):
            start = match.end()
            site = hex(p.BASE + match.start())
            # Common property pattern via a2, with a value output pointer in a1.
            if data[start:start+2] == b'\xf0\xf2' and b'\xf8\x2a\x08' in data[start-18:start]:
                found['slot +8'].append(site)
            for offset in range(start, min(start+8, len(data))):
                if data[offset] in (0xCD, 0xDD):
                    size = 2 if data[offset] == 0xCD else 4
                    relative = int.from_bytes(data[offset+1:offset+1+size], 'little', signed=True)
                    target = p.BASE + offset + relative
                    if target in targets:
                        found[hex(target)].append(site)
                    break
        for target, sites in found.items():
            print('Load', key if key < 2000 else hex(key), target, *sites)
    # Staged accessor takes the ID in a0.
    for match in re.finditer(b'\x90\x19[\xcd\xdd]', data):
        offset = match.end()-1
        size = 2 if data[offset] == 0xCD else 4
        delta = int.from_bytes(data[offset+1:offset+1+size], 'little', signed=True)
        if p.BASE + offset + delta == 0x602BC3CA:
            print('Load 25 staged', hex(p.BASE + offset-2))


def static():
    """Check links in data independently of the synthetic event deliveries."""
    for action, code, selector, order in [(40, 2346, 29, (6, 9)), (41, 2347, 30, (9, 6))]:
        i = action - 40
        p.check(p.read(0x60DA0F54 + 12*i, '3I') == (code, action, 2000), 'Assignment')
        p.check(p.read(0x60DA0A6C + 12*i, '2I') == (action, 1), 'Action class')
        p.check(p.read(0x60F89618 + 12*i, '3I') == (selector, code, 0), 'Selector')
        p.check(p.read(0x60F89780 + 16*i, '4HII') == (code, *order, 0, 0, 0), 'Pair')
    for address, expected in {
        0x60F7E984: (16, 27, 16, 62, 2, 0), 0x60F7EB1C: (2075, 27, 2075, 62, 17, 0),
        0x60F7E9E4: (6, 27, 6, 62, 7, 0), 0x60F7E9FC: (9, 27, 9, 62, 8, 0),
        0x60F7FF74: (18, 0x60F7E714, 166), 0x60F7FF8C: (21, 0x60F7F6BC, 1),
        0x60F3B820: (27, 0x60CAFECC), 0x60F3B830: (29, 0x60CFA737),
        0x60DA0FA8: (16, 59, 2000, 2075, 60, 2000),
        0x60DADBC0: (40, 0x5800, 41, 0x5800),
        0x60F7F6BC: (0, 29, 0, 67, 0, 0), 0x60F7EA44: (290, 27, 290, 62, 11, 0),
        0x60F7BB4C: (13, 8, 15), 0x60F4E708: (67, 0x60CFAE5C),
        0x60F4E6E0: (62, 0x60C8DE0A), 0x60F4DB50: (0, 290, 1, 537),
        0x60F8BEEC: (6, 7, 0x60F8BD9C, 9, 11, 0x60F8BDCC),
        0x60DE174C: (1, 0x60BEEF48), 0x60DE1874: (33, 0x60BEF56A),
    }.items():
        p.check(p.read(address, f'{len(expected)}I') == expected, hex(address))
    for address in (0x603DEB28, 0x603DEB38):
        p.check(p.read(address, '8H') == (2255, 16, 2075, 2346, 2347, 426, 2352, 88), 'Arrows')
    p.check(tuple(p.w(0x60F61844 + i*16) for i in range(5)) == MODES, 'AF display')
    for i, ids in enumerate(GROUPS):
        for setting, key in zip(ids, (0xC021, 0x8DE1, 0x6761)):
            p.check(p.read(0x603FA158 + setting*4, 'HH') == (key, (0, 1, 3, 2, 4)[i]), 'Mode')
        group = (0x60371F64, 0x60371F86, 0x60371FA8, 0x6037264C, 0x6037266E)[i]
        record = (0x603E0148, 0x603E015C, 0x603E0170, 0x603E05A8, 0x603E05BC)[i]
        p.check(p.read(group, '5H') == (ids[0], *ids, 2000), 'Composite group')
        key, _, inputs, outputs, size, stride = p.read(record, 'HHIIHH')
        p.check((key, size, stride) == (ids[0], 320, 64), 'Tuple layout')
        p.check(tuple(p.read(inputs + j*stride, '3I') for j in range(5)) == CHOICES, 'Inputs')
        p.check(p.read(outputs, '5I') == MODES, 'Outputs')

    # List every rule that tests a focus-family field, including flag-only users.
    keys = {k for group in GROUPS for k in group}
    readers = {}
    for desc in range(0x603A0508, 0x603A0508 + 275*20, 20):
        setting, _, first, count = p.read(desc, 'HHII')
        for rule in range(first, first + count*16, 16):
            terms, n, pairs, m = p.read(rule, '4I')
            fields = [p.read(terms + i*8, '4H') for i in range(n)]
            if any(field[0] in keys for field in fields):
                readers.setdefault(setting, []).append(hex(rule))
            if setting in (25, 290, 291):
                changes = [p.read(pairs + i*4, 'HH') for i in range(m)]
                p.check(tuple(k for k, _ in changes) == MODES, 'Unexpected focus rule input')
                print(setting, hex(rule), [term[:2] for term in fields], '->', [v for _, v in changes])
    p.check(set(readers) == {25, 241} and len(readers[25]) == 20 and
            readers[241] == ['0x60392f98', '0x60392fa8', '0x60392fb8'], 'Focus conditions')
    print('Focus rule readers', readers)
    reader_candidates()


def windows(code=(), data=()):
    return [p.image_region(hex(a), a, b, access)
            for ranges, access in ((code, 'rx'), (data, 'r')) for a, b in ranges]


def base(settings):
    # The caller supplies the context. The +44 method leaves it untouched.
    return p.fixture(settings) + [
        p.Region('context', 0x6160ABA4, p.word(INFO)),
        p.Region('context method', INFO, p.word(INFO+4) + bytes(44) + p.word(INFO+64)),
        p.model(INFO+64, 0, 0),
        *windows([(0x60BB5033, 0x60BB5062), (0x60CAFECC, 0x60CB1AC2)],
                 [(0x60F6CCD4, 0x60F6EDF0)]),
    ]


def invoke(name, regions, target, *, cap=10000, frame=(0, 0), **kw):
    result, saved = p.run(regions, target, *frame, cap, trace=cap, **kw)
    p.check(result['completed'] == len(result['trace']), 'Truncated trace')
    print(name, result['completed'], result['inputs_hash'], hex(result['registers']['pc']))
    return result, saved


def timer(number, expected):
    regions = p.fixture({}) + [
        *windows([(0x60BEED67, 0x60BEFA05)], [(0x60DDFE44, 0x60DDFE70), (0x60DE1744, 0x60DE1944)]),
        p.model(0x60BE8D1A, 0, 0), p.model(0x60BCB817, 0xF0, 24),
    ]
    result, _ = invoke(f'timer {number}', regions, 0x60BEED67, d0=number, a0=INFO, stops=(0x60BCA663,))
    regs = result['registers']
    p.check((regs['d0'], regs['d1']) == expected, 'Timer event')
    return regs['d0']


def select(action, selector, key):
    regions = base({}) + [
        *windows([(0x60BB5A83, 0x60BB5B33), (0x60BAC7F6, 0x60BAC7FF),
                  (0x60CF02E9, 0x60CF0323), (0x60CEFA1D, 0x60CEFC3F),
                  (0x60CD0342, 0x60CD03CC), (0x60CD00C5, 0x60CD0163),
                  (0x60CFA737, 0x60CFAE5C)],
                 [(0x60DC357C, 0x60DC3668), (0x60F89534, 0x60F897E0),
                  (0x60F7F6BC, 0x60F7F6D4), (0x60F8BCB0, 0x60F8BD6C)]),
        p.Region('action', 0x619A8DA8, p.word(action)), p.ram(REQUEST, bytes(144)),
        p.ram(SELECTED, bytes(2)), p.ram(0x6161B810, bytes(4)),
    ]
    # Isolate two internal basic blocks, then supply their results to state entry.
    _, saved = invoke(f'action {action}', regions, 0x60BB5A83, a2=REQUEST, stops=(0x60BB5B33,))
    p.check(p.field(saved, REQUEST, 112) == selector, 'Direct selector')
    regions = p.updated(regions, saved)
    _, saved = invoke('selector', regions, 0x60CF02E9, stops=(0x60CF0323,))
    p.check(p.field(saved, SELECTED, 0, 'H') == key, 'Direct key')
    return p.updated(regions, saved)


def direct():
    for action, selector, key in ((38, 4, 6), (39, 3, 9), (59, 2, 16), (60, 5, 2075)):
        regions = select(action, selector, key) + windows(data=[(0x60F7E714, 0x60F7F6A4)])
        result, _ = invoke(f'direct {key}', regions, 0x60CEFA1D, allocations=((p.CONTROLLER, 180),),
                           stops=(0x60CAFECC,))
        p.ordered(result, 0x60CEFC0F, 0x60CD0242, 0x60CCFEF5, p.OPEN)


def pair(action, expected):
    regions = select(action, action-11, action+2306)
    result, saved = invoke('pair constructor', regions, 0x60CEFA1D, cap=20000,
                           allocations=((p.CONTROLLER, 180), (p.WRAPPER, 120), (p.KEYS, 4)),
                           stops=(0x60CFA8A1,))
    p.ordered(result, 0x60CEFBD9, 0x60CD0342, 0x60CD00C5, p.OPEN, 0x60CFA737, 0x60CFA7FD)
    p.check(unpack('<HH', saved[p.KEYS]) == expected, 'Direct order')

    # Before child creation. Supply just the first three converted choices,
    # no skipped entries, primary level and index zero. No WB secondary level.
    parent = bytearray(saved[p.WRAPPER])
    pack_into('<I', parent, 12, 1)  # ISO refresh enabled by 60cfa948
    pack_into('<II', parent, 64, p.PARENT, p.CURSOR)
    regions = [r for r in p.updated(regions, saved) if r.address != p.GET]
    regions.extend([p.ram(p.WRAPPER, bytes(parent)), p.ram(p.KEYS, saved[p.KEYS]),
                    # Synthetic property get returns zero and writes zero to *a1.
                    p.Region('get zero', p.GET, bytes.fromhex('800061df0000'), 'rx')])
    for j, setting in enumerate(expected):
        control, scalar = bytearray(188), bytearray(140)
        offset = j*256
        pack_into('<I', control, 0, 0x60F6EDA0)
        pack_into('<I', control, 12, int(setting == 6))
        pack_into('<11I', control, 48, *p.read(0x60208FC8, '11I'))
        if setting == 6:
            pack_into('<II', control, 56, *p.read(0x60F6DD74+20, 'II'))
        pack_into('<H', control, 100, setting)
        pack_into('<I', control, 108, 8000)
        pack_into('<HHI', control, 120, 1, 1, p.CHILD+offset)
        pack_into('<I', scalar, 0, 0x60F49C00)
        pack_into('<7I', scalar, 52, *p.read(p.SOURCE, '7I'))
        pack_into('<HHHH', scalar, 84, setting, 0, 3, 0)
        pack_into('<II', scalar, 96, p.FLAGS+offset, p.VALUES+offset)
        values = p.read(0x603CD8D8 if setting == 6 else 0x603CC914, '3I')
        regions.extend([p.ram((p.PARENT, p.CURSOR)[j], bytes(control)),
                        p.ram(p.CHILD+offset, bytes(scalar)), p.ram(p.FLAGS+offset, bytes(6)),
                        p.ram(p.VALUES+offset, pack('<3I', *values))])
    return regions


def dual(end):
    for action, order in ((40, (6, 9)), (41, (9, 6))):
        regions = pair(action, order)
        for event, setting in zip((SUB, MAIN), order):
            for delta in (1, -1):
                result, _ = invoke(f'{action} {event:#x} {delta}', regions, p.DISPATCH,
                                   a0=p.WRAPPER, d0=event, d1=delta & 0xFFFFFFFF, stops=(p.SET,))
                regs = result['registers']
                index = 1 if (event == SUB) == (delta == 1) else 2
                value = (0, 2, 200)[index] if setting == 6 else (0, 6, 8)[index]
                p.check((regs['d0'], regs['d1'], regs['a1']) == (setting, 0, value), 'Dial setter')
                p.ordered(result, 0x60CFABE0 if event == SUB else 0x60CFAB94,
                          0x60CB1524 if event == SUB else 0x60CB12CF, 0x60C80911, 0x60C80B07)
                p.check(p.hits(result, p.DISPATCH)[-1] == p.OK, 'Internal confirmation')
        # Vary just the setter return. Neither model changes the property.
        for reply in (0, 1):
            supplied = [p.model(p.SET, 0, 0, reply) if r.address == p.SET else r for r in regions]
            supplied.append(p.model(0x60CB2060, 0xF0, 36))  # Sibling list refresh
            result, saved = invoke(f'{action} setter reply {reply}', supplied, p.DISPATCH,
                                   a0=p.WRAPPER, d0=SUB, d1=1)
            p.ordered(result, p.SET, 0x60CFABF6, 0x60CB2060, 0x60D13BBB)
            p.check(result['registers']['d0'] == 1 and p.hits(result, p.DISPATCH)[-1] == REFRESH
                    and p.hits(result, 0x60D13BBB) == [500]
                    and p.hits(result, 0x60D13BBB, 'd1') == [8000], 'Rearm')
            result, _ = invoke('Menu after dial', p.updated(supplied, saved), p.DISPATCH,
                               a0=p.WRAPPER, d0=p.MENU, d1=0)
            p.check(result['registers']['d0'] == 3 and not p.hits(result, p.SET), 'Menu after dial')
        for event, status in ((START, 0), (p.OK, 2), (p.MENU, 3), (end, 2), (0x9ACF, 2), (HALF, 0)):
            result, _ = invoke(f'{action} {event:#x}', regions, p.DISPATCH, a0=p.WRAPPER, d0=event, d1=0)
            p.check(result['registers']['d0'] == status and not p.hits(result, p.SET), 'Pair exit')
            if event == START:
                p.check(p.hits(result, 0x60D13BBB) == [532, 500] and
                        p.hits(result, 0x60D13BBB, 'd1') == [100, 8000], 'Timer requests')


def scp_key():
    # Supply a detail controller on the unchanged AF cell. Stub refresh, leave
    # the viewer opaque and stop at the return to the outer state machine.
    obj = bytearray(180)
    pack_into('<I', obj, 0, 0x60F4E26C)
    pack_into('<HH', obj, 52, 510, 9)
    pack_into('<36H', obj, 84, *(p.read(0x60F4D3AC+14*i, 'H')[0] for i in range(36)))
    pack_into('<II', obj, 160, 0xFFFFFFFF, 0x60C88D8F)
    regions = p.fixture({}) + [
        *windows([(0x60CD03CC, 0x60CD04F1), (0x60CD8502, 0x60CD8682),
                  (0x60C87DCA, 0x60C87E07), (0x60C8878B, 0x60C88838)],
                 [(0x60F4E26C, 0x60F4E2B4)]),
        p.ram(p.CONTROLLER, p.word(p.PARENT)+p.word(p.WRAPPER)+bytes(172)),
        p.ram(p.PARENT, bytes(obj)), p.Region('controller', 0x6161B7A8, p.word(p.CONTROLLER)),
        p.ram(SCP_KEY, bytes(2)), p.model(0x60C88D8F, 0, 0), p.model(0x60BBA9FD, 0xA0, 16),
    ]
    result, saved = invoke('SCP OK', regions, 0x60CD8502, a1=0, d0=p.OK, d1=0)
    p.ordered(result, 0x60CD03CC, p.DISPATCH, 0x60C8878B, 0x60C88807, 0x60CD04DE,
              0x60C87DCA, 0x606F9283)
    key = p.field(saved, SCP_KEY, 0, 'H')
    p.check(result['registers']['d0'] == 0x407 and key == 290 and not p.hits(result, p.SET), 'SCP')
    return key


def focus_regions(key, changes):
    settings = p.reset([*p.CONDITIONS, 684, 906, 1044, *STILL, 599, 619, 478, 605, 864, 762,
                        *CURRENT, 536, 291, 1248, 1253])
    regions = base(settings | changes) + [
        *windows([(0x602BB896, 0x602BB8F1), (0x60023D15, 0x60023D37), (0x602BB736, 0x602BB792),
                  (0x602BAEA3, 0x602BAFF2), (0x602BB7EE, 0x602BB81A), (0x60CDA26F, 0x60CDA33A)],
                 [(0x603FBB02, 0x603FBB16), (0x60371D88, 0x60372A6C), (0x603CCAD0, 0x603CCB0C),
                  (0x603D0638, 0x603D09F8), (0x6037D69A, 0x6037DD94), (0x603DF850, 0x603DF852),
                  (0x60F7E714, 0x60F7F6A4)]),
        p.ram(0x618848E8, bytes(1281)),
        p.Region('clear', 0x4700159A, p.image_region('source', 0x6115E79A, 0x6115E811).data, 'rx'),
        p.Region('callbacks', 0x6161AD08, p.image_region('source', 0x60208FC8, 0x60208FF4).data),
        p.ram(SCP_KEY, pack('<H', key)),
    ]
    for ptr, obj in ((0xA1C5A5B8, 0xE331), (0xA1C5A5C8, 0xEA51)):
        address, _, size = p.mode_objects()[obj]
        regions.extend([p.Region(hex(ptr), ptr, p.word(address)), p.ram(address, bytes(size))])
    return regions


def picker(key, changes, flags):
    regions = focus_regions(key, changes)
    allocations = ((p.CONTROLLER, 180), (p.PARENT, 188), (p.CHILD, 140), (p.FLAGS, 10), (p.VALUES, 20))
    result, saved = invoke(f'AF {changes}', regions, 0x60CDA26F, cap=100000, d0=p.OK,
                           allocations=allocations, stops=(0x60CCFF92,))
    p.ordered(result, 0x60CD0242, 0x60CCFEF5, p.OPEN, 0x60CAFECC, 0x60CAFFC9, 0x60CB00CD,
              0x60C72FA3, p.FACTORY, 0x60C7F19B)
    p.check(unpack('<5I', saved[p.VALUES]) == MODES, 'AF values')
    p.check(unpack('<5H', saved[p.FLAGS]) == flags and p.field(saved, p.CHILD, 90, 'H') == 0,
            'AF flags and opening index')
    return p.updated(regions, saved) + [p.ram(dest, saved[dest]) for dest, size in allocations]


def single(key):
    regions = picker(key, {}, (0, 0, 0, 0, 0))
    for event, status in ((p.OK, 2), (p.MENU, 3), (END, 2), (HALF, 0)):
        result, _ = invoke(f'AF {event:#x}', regions, p.DISPATCH, a0=p.PARENT, d0=event, d1=0)
        p.check(result['registers']['d0'] == status and not p.hits(result, p.SET), 'AF exit')
    result, _ = invoke('AF sub +1', regions, p.DISPATCH, a0=p.PARENT, d0=SUB, d1=1,
                       cap=30000, stops=(CALLBACK,))
    p.ordered(result, 0x60CB0E8D, 0x60C80911, 0x60C80B07, p.SET, 0x602BD2AE)
    p.check((p.hits(result, p.SET), p.hits(result, p.SET, 'a1')) == ([290], [1]), 'AF setter')
    writes = [(t['d0'], t['d1'], t['a1']) for t in result['trace'] if t['pc'] == 0x600751C5]
    p.check(writes == [(0x8B54, 290, 2), (0xC021, 1, 2), (0x8B54, 1247, 0), (0x8DE1, 1, 0),
                       (0x8B54, 1252, 0), (0x6761, 1, 0), (0xC021, 0, 2), (0x8DE1, 0, 0),
                       (0x6761, 0, 0)] and not p.hits(result, 0x6075FEDB), 'AF writes')
    picker(key, {599: 1}, (1, 1, 0, 1, 1))
    picker(key, {605: 1, 864: 1}, (0, 1, 0, 0, 1))


def unknown_modes():
    # Keep raw tuple faults separate from an unknown converted picker value.
    for raw, converted, focus_class, priority in ((1, 2, 5, 1), (4, 5, 0, 0), (6, 5, 0, 0)):
        regions = focus_regions(290, {290: raw, 25: raw}) + [p.ram(p.KEYS, bytes(4))]
        result, saved = invoke(f'raw {raw}', regions, p.GET, a0=p.PROP, d0=290, a1=p.KEYS)
        p.check(result['registers']['d0'] == 0 and p.field(saved, p.KEYS, 0) == converted, 'Tuple')
        for pc, stop, reg, expected in ((0x6082BB64, 0x6082BBC3, 'd2', focus_class),
                                        (0x6082CD39, 0x6082CD71, 'd0', priority)):
            result, _ = invoke(f'classify {raw}', regions + windows([(pc, stop)]), pc, stops=(stop,))
            p.check(result['registers'][reg] == expected, 'Unexpected focus branch')
    for ctx, expected in (({}, 1), ({599: 1}, 0)):
        for mode in (4, 6):
            result, _ = invoke(f'eligibility {mode} {ctx}', focus_regions(290, ctx), p.CHECK,
                               a0=p.PROP, d0=290, d1=mode)
            p.check(result['registers']['d0'] == expected, 'Eligibility')


def presentation():
    # Viewer 62 value mapping only. Supply the selected value and the table
    # pointer normally found by the constructor. No OSD or device calls.
    for setting, selector, value, expected in ((290, 5, 2, 3), (290, 5, 4, 255), (290, 5, 6, 255),
                                                (6, 7, 2, 24), (9, 11, 8, 4), (16, 2, 6, 12)):
        index, table = p.read(0x60F62784+8*selector, 'II')
        count, data = p.read(table, 'II')
        p.check(index == selector and value < 128, 'Display mapping')
        regions = p.fixture({}) + [
            *windows([(0x60C8E578, 0x60C8E5F5)], [(table, table+8), (data, data+16*count)]),
            p.Region('value method and map', INFO+0x1E70, pack('<III', INFO+64, 0, table)),
            p.model(INFO+64, 0, 0, value), p.ram(p.KEYS, bytes([255])),
        ]
        _, saved = invoke(f'display {setting} {value}', regions, 0x60C8E578, a1=INFO,
                          d0=p.KEYS, d1=p.KEYS, frame=(0xF0, 36))
        p.check(saved[p.KEYS] == bytes([expected]), 'Display index')


def run(gnu):
    if gnu:
        p.verify_engine()
    static()
    if gnu:
        direct()
        timer(532, (REFRESH, 532))
        dual(timer(500, (END, 0)))
        single(scp_key())
        unknown_modes()
        presentation()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gnu', action='store_true', help='also run the serial bounded GNU cases')
    parser.add_argument('--compare', action='store_true', help='run and check the full --gnu output')
    args = parser.parse_args(argv)
    if not args.compare:
        run(args.gnu)
        return
    with redirect_stdout(StringIO()) as output:
        run(True)
    actual = p.digest(output.getvalue().encode("utf-8"))
    p.check(actual == GNU_SHA256, f"Overlay evidence mismatch: {actual}")
    print("Overlay static scan and GNU traces matched the saved digest.")


if __name__ == '__main__':
    main()
