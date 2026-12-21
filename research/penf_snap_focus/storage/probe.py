"""PEN-F E122 3101 Mode records and alternate cells. Synthetic RAM only."""

import argparse
import json
from pathlib import Path
from struct import calcsize, iter_unpack, pack, pack_into, unpack_from
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "penf_snap_integration"))
from evidence import BASE, ENGINE_SHA256, ROOT, digest, firmware, summary, verify_engine
from coexist import COLOR, STRIDE, bank_fixture
from penf_color_controls_probe import ACTIVE, BANKS, LIVE, WORDS, returned, save_pair, until
from penf_disasm import refs
from penf_probe import BUFFER, CALLER, ProbeState

MODE, SIZE, BACKING = 0x61B7BAC0, 0x20000, 0x61EF2C00
DIRECTORY, DEFAULTS = 0x61C281E4, 0x6010C444
BACKEND, RETURN = 0x600720E1, CALLER + 7
RESOURCE_SHA = "be3c04d34297eeeb1ad84d8e186d8549e131080a65889e9ebbade77b6fcc078d"
KEY, ALT = 0x83B4, 19
ALT_ADDRESS = ACTIVE + 4 * (WORDS + ALT)
# (first ID, number of IDs, address, layout) in the 0x602f037b lookup.
MAPS = (
    (0, 1274, 0x603FA158, "HH"), (1500, 19, 0x603FB540, "HH"),
    (3000, 23, 0x603FB5B8, "H"), (4000, 22, 0x603FB58C, "H"),
    (10000, 121, 0x603FB5E6, "HH"), (15000, 263, 0x603FB7CA, "HH"),
)
LISTS = ((0x603CA598, 25), (0x603CA5CA, 1315), (0x603CB010, 478),
         (0x603CB3CC, 2), (0x603CB3D0, 6), (0x603CB3DC, 856), (0x603CBA8C, 855))
WINDOWS = {
    "Mode defaults": (DEFAULTS, 0x601286BC),
    "directory": (0x60074640, 0x600746D8),
    "scalar get and set": (0x600750EE, 0x60075238),
    "ID maps": (0x603FA158, 0x603FB7CA + 263 * 4),
    "lookup and bank access": (0x602F037B, 0x602F0786),
    "filters and defaults": (0x603B445C, 0x603C8BB0 + WORDS * 4),
    "selection lists": (0x603CA598, 0x603CBA8C + 855 * 2),
    "filter and reset": (0x602C5A86, 0x602C615C),
    "reset callers": (0x602BDD92, 0x602BDE98),
    "generic bank branch": (0x61109240, 0x6110926A),
    "Mode store": (0x60073172, 0x60073625),
    "scalar key caller": (0x6107F075, 0x6107F081),
}


def image(addr, size):
    assert BASE <= addr < addr + size <= BASE + len(firmware())
    return firmware()[addr - BASE:addr - BASE + size]


def table(addr, count, layout):
    fmt = "<" + layout
    return list(iter_unpack(fmt, image(addr, count * calcsize(fmt))))


def replace(data, addr, value):
    offset = addr - MODE
    assert 0 <= offset < offset + len(value) <= len(data)
    return data[:offset] + value + data[offset + len(value):]


def call(target, mask, frame, **regs):
    state = ProbeState(target, mask, frame, bytes(32), regs)
    state.register(0x8050, "r", 0)
    return state


def run(state, stop=RETURN, limit=500_000):
    reached = until(state, {stop, BACKEND}, limit=limit)
    assert reached == stop
    if stop == RETURN:
        returned(state)
    result = state.events[-1]["result"]
    return dict(instructions=state.steps, inputs_sha256=summary([result["inputs"]])["sha256"])


def directory():
    # Predict the packed data layout independently of the native directory.
    expected = bytearray(4096 * 8)
    records = {}
    src, dest = DEFAULTS + 8, MODE + 8
    while src < 0x601286B8:
        key, count = table(src, 1, "HH")[0]
        width = {1: 1, 2: 2, 4: 4, 5: 1}[key & 7]
        dest += -dest % width
        assert count and key not in records and dest + width * count <= MODE + SIZE
        pack_into("<HHI", expected, (key >> 4) * 8, key, count, dest)
        records[key] = (src, count, dest)
        dest += width * count
        src += 4 + ((width * count + 3) & ~3)
    assert src == 0x601286B8 and image(src, 4) == bytes(4)
    state = call(0x60074640, 0xF0, 44, d0=DIRECTORY + 0x40000000,
                 a0=DEFAULTS + 8, a1=MODE + 8)
    state.ram("Mode directory", DIRECTORY, bytes(len(expected)))
    result = run(state, limit=65000)
    actual = state.read(DIRECTORY, len(expected))
    assert actual == expected
    assert [records[k][1:] for k in (0x85D4, 0x8B54, 0x8B64)] == [
        (22950, BANKS), (1275, LIVE), (2550, ACTIVE)]
    result.update(records=len(records), directory_sha256=digest(actual), packed_end=hex(dest))
    return actual, records, result


def survey(records):
    mapped = {first + i: row for first, count, addr, fmt in MAPS
              for i, row in enumerate(table(addr, count, fmt))}
    ids = set(range(WORDS))
    assert len({mapped[k] for k in ids if mapped[k][0]}) == WORDS
    unmatched = records.keys() - {row[0] for row in mapped.values()}
    scalars = {}
    for key in sorted(unmatched):
        addr, count, ptr = records[key]
        if count == 1 and key & 7 == 4:
            desc = DIRECTORY + (key >> 4) * 8
            scalars[hex(key)] = dict(header=hex(addr), working=hex(ptr),
                                     zero_default=image(addr + 4, 4) == bytes(4),
                                     key16_hits=firmware().count(pack("<H", key)),
                                     key32_hits=firmware().count(pack("<I", key)),
                                     pointer_hits=sum(firmware().count(pack("<I", p + delta))
                                                      for p in (ptr, desc) for delta in (0, 0x40000000)))
    assert KEY in unmatched and scalars[hex(KEY)]["zero_default"]
    resource = (ROOT / "analysis/penf_3.1/02_0106_42e00020.decoded.bin").read_bytes()
    assert digest(resource) == RESOURCE_SHA
    # Only the name directory from tools/penf_settings_backup_probe.py is needed.
    backup = resource[20710368:20710368 + 272896]
    count, start = unpack_from("<II", backup)
    named = {unpack_from("<H", backup, start + i * 72)[0] for i in range(count)}
    assert len(named) == count == 1116
    assert ALT in named and 39 not in named
    filters = {}
    pointers = set()
    for mode, sub, ptr, count, _ in table(0x603C891C, 54, "HHIHH"):
        rows = table(ptr, count, "HBB")
        parts = {k: v for k, v, pad in rows if v in (0, 1) and not pad}
        assert len(parts) == count == 866 and parts.keys() <= ids
        filters[mode, sub] = parts
        pointers.add(ptr)
    assert len(filters) == 54 and table(0x603C8BA4, 1, "H")[0][0] == 0
    common = set.intersection(*(set(f) for f in filters.values()))
    assert len(common) == 866
    alternate = {k for f in filters.values() for k, v in f.items() if v}
    assert set(COLOR) <= common - alternate
    first_only = common - alternate - set(COLOR)
    lists = [set(v for v, in table(a, n, "H")) for a, n in LISTS]
    assert all(len(s) == n for s, (_, n) in zip(lists, LISTS))

    def membership(k):
        return [k in s for s in lists]

    assert all(membership(k) == membership(931) for k in COLOR)
    similar = {k for k in first_only if membership(k) == membership(931)}
    assert ALT == min(similar) and 39 == min(similar - named)
    references = {}
    for target in (0x602F06E7, 0x602F0710, 0x600733D8, 0x6007333E):
        literals, calls = refs(firmware(), target)
        references[hex(target)] = dict(literals=len(literals), calls=list(map(hex, calls)))
    result = dict(mapped_ids=len(mapped), distinct_mode_slots=WORDS, unmatched_keys=len(unmatched),
                  single_u32=scalars, filters=len(filters), distinct_tables=len(pointers),
                  part1_seen=len(alternate), outside_filters=len(ids - common),
                  non_hsl_first_only=len(first_only), same_lists=len(similar),
                  unnamed_same_lists=len(similar - named), membership=membership(ALT),
                  named_ids=len(ids & named), schema_sha256=digest(backup),
                  raw_reference_candidates=references)
    return result, filters, lists


def fixture(work, target, mask, frame, **regs):
    state = call(target, mask, frame, **regs)
    state.ram("pointers", 0x61896ED4, pack("<3I", BANKS, ACTIVE, LIVE))
    state.ram("Mode", MODE, work)
    return state


def sealed(work, counter):
    buf = bytearray(work)
    pack_into("<HHI", buf, 0, 0x54, 0, counter)
    total = sum(v for v, in iter_unpack("<H", buf))
    pack_into("<H", buf, 2, -total & 65535)
    return bytes(buf)


def initial():
    work = bytes([0xA5]) * SIZE
    work = replace(work, BANKS, b"".join(bank_fixture(i) for i in range(9)))
    work = replace(work, LIVE, pack(f"<{WORDS}I", *(0x33000000 + i for i in range(WORDS))))
    return sealed(replace(work, ACTIVE, bank_fixture(9)), 7)


def envelope(before, changed, offset):
    descriptor = pack("<7I", 0x54, BACKING + 0x40000000, 0, DEFAULTS, MODE, SIZE, 1)

    def store(work, backing, load=False):
        args = (0x6007333E, 0xB0, 20) if load else (0x600733D8, 0xF0, 24)
        state = fixture(work, *args, a0=BUFFER)
        state.write(BUFFER, descriptor)
        state.ram("backing RAM", BACKING, backing)
        state.ram("suppress diagnostics", 0x6181E3C0, pack("<H", 2))
        return state

    state = store(before, before)
    unchanged = run(state, limit=2_500_000)
    assert state.read(MODE, SIZE) == state.read(BACKING, SIZE) == before
    state = store(changed, before)
    # Never execute or model the programming backend.
    prepared = run(state, BACKEND, 2_500_000)
    assert tuple(state.regs[k] for k in ("d0", "d1", "a0", "a1")) == (
        SIZE, 0, MODE, BACKING + 0x40000000)
    saved = state.read(MODE, SIZE)
    counter = unpack_from("<I", before, 4)[0]
    assert saved == sealed(changed, counter + 1) and state.read(BACKING, SIZE) == before
    state = store(bytes([0x5A]) * SIZE, saved, load=True)
    loaded = run(state, limit=1_000_000)
    assert not state.regs["d0"] and state.read(MODE, SIZE) == saved
    # Invalid backing selector paths are outside scope. Test the validator directly.
    corrupt = bytearray(saved)
    corrupt[offset] ^= 1
    state = call(0x600734E3, 0xF0, 20, a0=BACKING, d0=SIZE, d1=0x54)
    state.ram("corrupt RAM", BACKING, corrupt)
    state.ram("suppress diagnostics", 0x6181E3C0, pack("<H", 2))
    rejected = run(state, limit=1_000_000)
    assert state.regs["d0"] == 1
    return saved, dict(unchanged=unchanged, prepare=prepared, reload=loaded, corruption=rejected,
                       envelope_sha256=digest(saved), flip_rejected=True, stop=hex(BACKEND))


def roundtrip(work, directory_data, key, address):
    # Compare one standalone Mode word and one banked alternate, in separate stores.
    def access(data, write):
        if key == KEY:
            args = (0x600751C5, 0x80, 28) if write else (0x600750EE, 0xC0, 12)
            state = fixture(data, *args, d0=key, d1=0, a0=0, a1=witness if write else 0)
            state.ram("override off and directory", DIRECTORY - 4, bytes(4) + directory_data)
        else:
            state = fixture(data, 0x602F0710 if write else 0x602F06E7,
                            0x80, 8, d0=key, d1=1, a0=witness if write else 0)
        trace = run(state, limit=200)
        return state, trace

    witness = 0x5CA1C001
    state, written = access(work, True)
    changed = state.read(MODE, SIZE)
    assert changed != work and changed == replace(work, address, pack("<I", witness))
    loaded, storage = envelope(work, changed, address - MODE)
    state, read = access(loaded, False)
    assert state.regs["d0"] == witness and state.read(MODE, SIZE) == loaded
    return loaded, dict(address=hex(address), write=written, read=read, **storage)


def bank_checks(work):
    pairs = [save_pair(firmware(), mode)["stores"] for mode in range(53, 57)]
    cases = []
    for bank in range(9):
        source = bank_fixture(bank + 10)
        marker = 0xBC000000 + bank
        work = replace(work, ACTIVE, source)
        state = fixture(work, 0x602F0710, 0x80, 8, d0=ALT, d1=1,
                        a0=marker)
        write = run(state, limit=200)
        work = replace(work, ALT_ADDRESS, pack("<I", marker))
        assert state.read(MODE, SIZE) == work
        state = fixture(work, 0x602F067A, 0xC0, 12, d0=bank)
        save = run(state)
        active = work[ACTIVE - MODE:ACTIVE - MODE + STRIDE]
        work = replace(work, BANKS + bank * STRIDE, active)
        assert state.read(MODE, SIZE) == work
        cases.append(dict(bank=bank, write=write, save=save, active_sha256=digest(active)))
    for bank in reversed(range(9)):
        state = fixture(replace(work, ACTIVE, bytes(STRIDE)), 0x602F063E, 0xC0, 12, d0=bank)
        cases[bank]["recall"] = run(state)
        start = BANKS - MODE + bank * STRIDE
        active = work[start:start + STRIDE]
        assert digest(active) == cases[bank]["active_sha256"]
        assert state.read(MODE, SIZE) == replace(work, ACTIVE, active)
    return dict(pairs=pairs, banks=cases)


def filter_checks(work, filters, lists):
    cases = []
    for bank, sub, selected in ((1, 0, lists[-2]), (5, 2, lists[-1])):
        for save in (True, False):
            state = fixture(work, 0x602C5F5D if save else 0x602C5E7B, 0xF0, 44,
                            d0=bank, d1=3, a0=sub)
            trace = run(state, limit=5_200_000)
            expected = bytearray(work)
            second = 0
            for key in selected:
                part = filters[3, sub].get(key, 0)
                second += part
                src = LIVE - MODE + 4 * key
                dst = ACTIVE - MODE + 4 * (key + part * WORDS)
                if not save:
                    src, dst = dst, src
                expected[dst:dst+4] = work[src:src+4]
            assert state.read(MODE, SIZE) == expected
            assert expected[ALT_ADDRESS - MODE:ALT_ADDRESS - MODE + 4] == work[
                ALT_ADDRESS - MODE:ALT_ADDRESS - MODE + 4]
            cases.append(dict(bank=bank, submode=sub, save=save, selected=len(selected),
                              second_part=second, **trace))
    return cases


def resets(work, selected):
    defaults = image(0x603C8BB0, WORDS * 4)
    expected = bytearray(work)
    for k in selected:
        for part in range(2):
            pos = ACTIVE - MODE + 4 * (k + part * WORDS)
            expected[pos:pos+4] = defaults[4*k:4*k+4]
    state = fixture(work, 0x602BDD92, 0x80, 8, d0=0)
    current = run(state)
    active = expected[ACTIVE - MODE:ACTIVE - MODE + STRIDE]
    assert state.read(MODE, SIZE) == replace(expected, BANKS, active)
    state = fixture(work, 0x602BDE5B, 0xE0, 20, d0=0)
    for addr in (0x61896EE0, 0x618989C8):
        state.ram(f"staging {addr:x}", addr, bytes([0xA5]) * len(defaults))
    full = run(state, 0x602BDE98)
    assert state.read(MODE, SIZE) == replace(work, ACTIVE, defaults * 2)
    assert all(state.read(addr, len(defaults)) == defaults for addr in (0x61896EE0, 0x618989C8))
    return dict(current=current, current_ids=len(selected), prefix=full, prefix_ids=WORDS,
                prefix_stop="0x602bde98", global_preserved=True, alternate_defaulted=True)


def controls(work):
    # An out-of-range setting cannot select the extra words in the record.
    state = fixture(work, 0x602F0710, 0x80, 8, d0=WORDS, d1=1, a0=0xDEADC0DE)
    end = run(state, limit=100)
    assert state.read(MODE, SIZE) == work
    # Enter immediately after a diagnostic comparison. No shell, parser or output.
    cases = []
    for compare in (0, 1):
        state = fixture(work, 0x602F0710, 0x80, 8, d0=compare)
        state.regs["pc"] = 0x61109240
        value = 0x5CA1A301
        state.write(state.regs["sp"] + 20, pack("<3I", ALT, 1, value))
        trace = run(state, 0x6110926A if compare else 0x61109268, 200)
        expected = work if compare else replace(work, ALT_ADDRESS, pack("<I", value))
        assert state.read(MODE, SIZE) == expected
        if not compare:
            assert state.regs["d0"] == value
        cases.append(dict(comparison=compare, changed=not compare, **trace))
    # The unlisted key 0x8844 is still passed by stock code. Stop at callee entry.
    state = call(0x6108312F, 0xF0, 24)
    state.regs["pc"] = 0x6107F075
    caller = run(state, 0x6108312F, 10)
    assert (state.regs["d0"], state.regs["d1"]) == (0x8844, 0)
    return dict(rejected_id=WORDS, out_of_range=end, diagnostic=cases, key_8844=caller)


def report():
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    verify_engine()
    windows = [dict(name=name, start=hex(a), end=hex(b), sha256=digest(image(a, b - a)))
               for name, (a, b) in WINDOWS.items()]
    data, records, built = directory()
    static, filters, lists = survey(records)
    work = initial()
    loaded, scalar = roundtrip(work, data, KEY, records[KEY][2])
    banked, alternate = roundtrip(loaded, data, ALT, ALT_ADDRESS)
    return dict(main_sha256=digest(firmware()), resource_sha256=RESOURCE_SHA, engine_sha256=ENGINE_SHA256,
                windows=windows, directory=built, survey=static, scalar=scalar, alternate=alternate,
                copies=bank_checks(loaded), filters=filter_checks(banked, filters, lists),
                resets=resets(banked, lists[-1]), controls=controls(banked),
                physical_tests=0, persistence_qualified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="Compare with the saved evidence")
    args = parser.parse_args()
    output = json.dumps(report(), indent=2, sort_keys=True) + "\n"
    if args.compare:
        if output.encode() != (HERE / "evidence.json").read_bytes():
            raise ValueError("Storage evidence mismatch")
        print("Storage evidence matches byte for byte.")
    else:
        sys.stdout.write(output)


if __name__ == "__main__":
    main()
