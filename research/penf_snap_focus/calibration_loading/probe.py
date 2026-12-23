"""Bounded PEN-F E122 3101 calibration storage research. Never runs a device backend."""

import argparse
import json
from pathlib import Path
import re
from struct import pack, unpack_from
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from storage import probe as mode
from evidence import BASE, ENGINE_SHA256, ROOT, STOCK, digest, firmware, verify_engine
from native_controller import controller
from variants.audit import manifest as hsl_manifest, sections
from penf_color_controls_probe import BANKS, WORDS, returned, until
from penf_diagnostic_lifetime_probe import parser_state
from penf_disasm import refs
from penf_emulator import Region
from penf_probe import BUFFER, RESULT
import penf_sd_debug_probe as csv
import penf_settings_backup_probe as workspace
from storage.probe import (BACKEND, BACKING, DEFAULTS, DIRECTORY, KEY, MODE, RETURN,
                           SIZE, call, directory, image, initial, replace, sealed, table)
from calibration_loading.calibration_file import MAX_BYTES, RECORD
import sd_reader

WORD = 0x61B7BD10
OFFSET = WORD - MODE
ALIAS = 0x40000000
SLOT = DIRECTORY + 8 * (KEY >> 4)
DESCRIPTOR = 0x61B9DB10
GET, SET = 0x600750EE, 0x600751C5
MARK = 0x5170CA11
WINDOWS = {
    "Mode descriptor": (0x60074826, 0x6007488F),
    "directory and defaults": (0x6007443B, 0x600746D9),
    "descriptor selection": (0x60161B38, 0x60161B70),
    "indexed arrays": (0x601AE400, 0x601B1CA8),
    "diagnostic parameter branches": (0x60073C44, 0x60073D6A),
    "parameter import": (0x6007363B, 0x60073A00),
    "lookup and scalar access": (0x6007500C, 0x6007558B),
    "Mode default unpack": (0x600749C2, 0x60074DB3),
    "Mode envelope": (0x60073153, 0x60073625),
    "settings requests": (0x6007561F, 0x60075938),
    "shutdown request": (0x602F0D18, 0x602F0D54),
    "backing copy": (0x61107C71, 0x61107CA8),
    "relocated copy source": (0x6115E68E, 0x6115E79A),
    "USB initiation": (0x60AC39BC, 0x60AC3A75),
    "other defaults": (0x6009679C, 0x60096820),
    "Workspace bank export": (0x602C1950, 0x602C1AAB),
    "Workspace restore trailer": (0x602C27DA, 0x602C2865),
    **sd_reader.WINDOWS,
}


def stop(s, pc, budget=4000):
    assert until(s, {pc, BACKEND}, limit=budget) == pc
    if pc == RETURN:
        returned(s)


def fragment(pc, **registers):
    s = call(GET, 0xC0, 12, **registers)
    s.regs["pc"] = pc
    return s


def static_inputs():
    manifest = json.loads((HERE.parent / "firmware-decode-manifest.json").read_text())
    assert manifest["source_sha256"] == STOCK
    observations = {}
    locations = (WORD, SLOT, BACKING + OFFSET)
    literals = [p + delta for p in locations for delta in (0, ALIAS)]
    literals += [0x6010CB84, 0x400E0000 + OFFSET, 0x40100000 + OFFSET]
    for block in manifest["blocks"]:
        raw = (ROOT / "analysis/penf_3.1" / block["decoded_file"]).read_bytes()
        sha = digest(raw)
        assert sha == block["decoded_sha256"]
        start = int(block["header_address"], 16)
        assert start >= 0x403A0000
        observations[block["kind"]] = dict(
            sha256=sha, header=hex(start), key16=raw.count(pack("<H", KEY)),
            key32=raw.count(pack("<I", KEY)),
            exact_pointers={hex(p): raw.count(pack("<I", p)) for p in literals})
        if block["kind"] == "0x106":
            assert sha == mode.RESOURCE_SHA
            schema = raw[20710368:20710368 + 272896]
    return observations, schema


def indexed_matches(hits):
    rows = table(0x601B1B78, 19, "4I")
    assert all(end - start == count * 32 for _, count, start, end in rows)
    result = []
    for pos in sorted(hits):
        (i,) = [i for i, (_, _, start, end) in enumerate(rows) if start <= pos < end]
        selector, count, start, _ = rows[i]
        s = fragment(0x60161B38, d1=selector)
        s.write(s.regs["sp"] + 16, pack("<I", 1))
        stop(s, 0x60161B70, 180)
        assert s.regs["a2"] == 0x601B1B78 + i * 16 + 8
        record, offset = divmod(pos - start, 32)
        assert count == 31 and offset == 19
        result.append(dict(hit=hex(pos), descriptor=i, record=record, offset=offset, steps=s.steps))
    return result


def survey(records, schema):
    data = firmware()
    hits = {BASE + m.start() for m in re.finditer(re.escape(pack("<H", KEY)), data)}
    middle = {a for a in hits if a % 4 == 1 and
              BASE <= table(a - 1, 1, "I")[0][0] < BASE + len(data)}
    # Prefer aligned words when a second, overlapping interpretation is possible.
    low = {a for a in hits - middle if BASE <= table(a, 1, "I")[0][0] < BASE + len(data)}
    assert len(middle) == 52 and len(low) == 3 and not middle & low
    for pos in low:
        s = fragment(pos - 2)
        stop(s, pos + 4, 2)
        assert table(pos, 1, "I")[0][0] in (s.regs["d0"], s.regs["a3"])
    # In two prologues the match straddles the stack adjustment and a register move.
    for pc in (0x605645EE, 0x60579072):
        s = fragment(pc, d0=MARK)
        stop(s, pc + 6, 4)
        assert s.regs["d3"] == MARK and s.regs["sp"] == 0x18018000 - 92
    # The third boundary spans the end of a return and the following routine.
    s = call(0x602526F6, 0xF0, 180)
    stop(s, RETURN, 4)
    split = {0x605645F2, 0x60579076, 0x602526F8}
    other = hits - middle - low - split - {records[KEY][0]}
    assert other == {0x601B0323, 0x601B0B43} and len(hits) == 61
    mapped = {first + i: row[0] for first, count, addr, fmt in mode.MAPS
              for i, row in enumerate(table(addr, count, fmt))}
    assert KEY not in mapped.values()
    candidates = {hex(k): records[k][1] * (1 if k & 7 == 5 else k & 7)
                  for k in sorted(records.keys() - set(mapped.values()) - {0x85D4, 0x8B54, 0x8B64})}
    count, start, _, _, flags, offset = unpack_from("<6I", schema)
    named = {unpack_from("<H", schema, start + 72 * i)[0] for i in range(count)}
    flagged = {unpack_from("<H", schema, offset + 4 * i)[0] for i in range(flags)}
    assert KEY not in named | flagged and len(named) == 1116
    sections = {"Workspace": (0x602C1600, 0x602C2865), "USB": WINDOWS["USB initiation"],
                "SD client and shared updater sample": (0x60B1CBB5, 0x60B1E000)}
    services = {}
    for address in (GET, SET, 0x600750C4, 0x600749C2, 0x6007561F, BACKEND):
        _, calls = refs(data, address)
        services[hex(address)] = dict(total=len(calls), **{
            name: [hex(x) for x in calls if a <= x < b] for name, (a, b) in sections.items()})
    return dict(middle_of_address=len(middle), low_of_address=sorted(map(hex, low)),
                split=sorted(map(hex, split)), indexed=indexed_matches(other),
                unmapped_record_bytes=candidates, named=len(named), flag_rows=flags,
                named_outside_maps=len(named - mapped.keys()), schema_sha256=digest(schema),
                raw_calls=services, container_sha256=STOCK,
                base_literals={hex(p): list(map(hex, refs(data, p)[0])) for p in
                               (MODE, DESCRIPTOR, BACKING, BACKING + ALIAS)})


def diagnostic(work, index, write):
    # Enter the argument branch after name recognition. No command transport.
    s = fragment(0x60073D30 if write else 0x60073C5B, a2=BUFFER)
    parser_state(s)
    s.ram("Mode", MODE, work)
    s.ram("directory", DIRECTORY - 4, bytes(4) + index)
    s.write(BUFFER, pack("<4I", 0, 0, BUFFER + 16, BUFFER + 22) + b"83b4\0\x001234\0")
    sp = s.regs["sp"]
    s.write(sp + 24, pack("<I", sp + 256))
    if write:
        stop(s, SET, 10000)
        assert tuple(s.regs[k] for k in ("d0", "d1", "a0", "a1")) == (KEY, 0, 0, 0x1234)
        stop(s, 0x60073D6A)
        work = replace(work, WORD, pack("<I", 0x1234))
    else:
        stop(s, 0x60144D95, 10000)
        assert unpack_from("<II", s.read(sp + 8, 8)) == (1, WORD)
        s.return_from_model(0)
        stop(s, 0x600230A7)
        s.return_from_model(0)
        stop(s, 0x60073CBD)
        assert s.regs["d0"] == 0x1234
    assert s.read(MODE, SIZE) == work
    return work, s.steps


def access(index):
    work, write = diagnostic(initial(), index, True)
    work, read = diagnostic(work, index, False)
    s = csv.fixture()
    s.write(csv.INDEX + 4, index)
    s.ram("Mode", MODE, work)
    sequence = [csv.get(s, KEY)]
    csv.parse_line(s, b"Lab,0x83B4,1,12345")
    csv.invoke(s, 0x600745A1, 0x20, 8)
    sequence.append(csv.get(s, KEY))
    csv.invoke(s, SET, 0x80, 28, dict(d0=KEY, d1=0, a0=0, a1=300))
    sequence.append(csv.get(s, KEY))
    csv.invoke(s, 0x600745D2, 0, 0)
    sequence.append(csv.get(s, KEY))
    assert sequence == [0x1234, 12345, 300, 0x1234] and s.read(MODE, SIZE) == work
    return dict(write_steps=write, read_steps=read, overlay_steps=s.steps,
                getter_sequence=sequence, base_unchanged_under_overlay=True)


def descriptor():
    s = fragment(0x60074826, a0=BUFFER)
    s.ram("Mode descriptor pointer", DESCRIPTOR, bytes(4))
    stop(s, 0x6007488F)
    result = s.read(BUFFER, 28)
    assert result == pack("<7I", 0x54, BACKING + ALIAS, 0, DEFAULTS, MODE, SIZE, 0)
    return result


def lifecycle(records):
    desc = descriptor()
    base = sealed(replace(initial(), WORD, pack("<I", MARK)), 7)
    s = fragment(0x602F0D2B)
    s.ram("settings pointers", DESCRIPTOR - 4, pack("<II", RESULT, BUFFER))
    s.write(BUFFER, desc)
    s.ram("Mode", MODE, base)
    s.ram("previous", BACKING, sealed(replace(base, WORD, bytes(4)), 7))
    s.ram("diagnostics", 0x6181E3C0, pack("<H", 2))
    stop(s, 0x602E143C)
    s.return_from_model(0)
    stop(s, 0x600733D8)
    assert s.regs["a0"] == RESULT and s.regs["mdr"] == 0x600756CD
    s.return_from_model(0)  # Previous store succeeded.
    stop(s, 0x600230A7)
    s.return_from_model(0)
    stop(s, 0x600733D8)
    assert s.regs["a0"] == BUFFER and s.regs["mdr"] == 0x60075708
    stop(s, BACKEND, 2500000)
    assert tuple(s.regs[k] for k in ("d0", "d1", "a0", "a1")) == (SIZE, 0, MODE, BACKING + ALIAS)
    assert s.read(MODE, SIZE) == sealed(base, 8) and s.read(BACKING + OFFSET, 4) == bytes(4)
    save_steps = s.steps

    # Start at the Mode leg of the load dispatcher. Model a failed reload.
    s = fragment(0x600758EB)
    s.ram("pointer", DESCRIPTOR, pack("<I", BUFFER))
    s.write(BUFFER, desc)
    s.ram("Mode", MODE, base)
    s.ram("status", 0xA1C383E4, bytes(2))
    s.ram("end", 0xA1C381EC, bytes(4))
    stop(s, 0x6007333E)
    s.return_from_model(1)
    stop(s, 0x600230A7)
    s.return_from_model(0)
    stop(s, 0x600749C2)
    assert s.regs["d0"] == 7
    stop(s, 0x60074A95, 800000)
    expected = bytearray(base)
    for key, (src, count, dest) in records.items():
        n = count * (1 if key & 7 == 5 else key & 7)
        expected[dest - MODE:dest - MODE + n] = image(src + 4, n)
    assert s.read(MODE, SIZE) == expected and s.read(WORD, 4) == bytes(4)
    reset_steps = s.steps

    s = fragment(0x61107C71, a0=BUFFER + 0x10000)
    s.ram("destination", BUFFER + 0x10000, bytes(0x4000))
    s.ram("backing prefix", BACKING, base[:0x4000])
    s.regions.append(Region("copy", 0x4700148E, image(0x6115E68E, 0x10C), "rx"))
    stop(s, 0x61107CA8, 25000)
    assert s.read(BUFFER + 0x10000, 0x4000) == base[:0x4000]
    return dict(save_steps=save_steps, backend_stop=hex(BACKEND), length=SIZE, counter=8,
                backing=hex(BACKING + ALIAS), second_pointer=0, offset=OFFSET,
                defaulted=len(records), reset_steps=reset_steps, after_reset=0,
                diagnostic_copy_steps=s.steps, prefix_bytes=0x4000)


def usb_request(index):
    # Add the small type-9 defaults to the Mode index. Isolate request construction
    # after the conditional setter, stopping before any service or event submission.
    s = call(0x60074640, 0xF0, 44, d0=DIRECTORY + ALIAS, a0=0x600967A4, a1=0x61B9BAC8)
    s.ram("directory", DIRECTORY - 4, bytes(4) + index)
    stop(s, RETURN)
    assert unpack_from("<HHI", s.read(DIRECTORY + 8 * (0xA011 >> 4), 8)) == (0xA011, 1, 0x61B9BACE)
    s.regs["pc"] = 0x60AC3A0A
    stop(s, 0x6007561F)
    request = unpack_from("<6H", s.read(s.regs["a0"], 12))
    assert request == (1, 1, 0, 0, 0, 0) and s.regs["d0"] == 3
    return dict(steps=s.steps, device=3, request=request, mode_selected=False)


def workspace_cases(schema):
    # Both export and the restore trailer run with the standalone word mapped.
    exports = []
    for value in (0, MARK):
        s = workspace.fixture(schema, 0x602C1950, 0xF0, 80, dict(d0=1, d1=2, a0=BUFFER, a1=RESULT))
        s.ram("global", WORD, pack("<I", value))
        s.write(BUFFER, pack("<II", workspace.OUTPUT, 65536))
        s.write(0x18018004, bytes(4))
        stop(s, RETURN, 35000000)
        n = unpack_from("<I", s.read(RESULT, 4))[0]
        assert s.regs["d0"] == 0 and 0 < n <= 65536 and s.read(WORD, 4) == pack("<I", value)
        exports.append(dict(sha256=digest(s.read(workspace.OUTPUT, n)), steps=s.steps, size=n))
    assert exports[0] == exports[1]
    s = workspace.fixture(schema, 0x602C27DA, 0xC0, 12, dict(d0=1))
    s.ram("global", WORD, pack("<I", MARK))
    s.write(workspace.LIVE + 931 * 4, pack("<i", -5))
    active = s.read(workspace.ACTIVE, WORDS * 8)
    for _ in range(10):
        pc = until(s, {RETURN, 0x602F024A, 0x602F0832, BACKEND}, limit=10000000)
        if pc == RETURN:
            break
        if pc == 0x602F024A:
            s.return_from_model({26: 4, 109: 0}[s.regs["d0"]])
        else:
            assert pc == 0x602F0832 and (s.regs["d0"], s.regs["d1"]) == (1500, 1)
            s.return_from_model(0)
    returned(s)
    saved = s.read(BANKS + WORDS * 8, WORDS * 8)
    assert unpack_from("<i", saved, 4 * 931) == (-5,)
    start, end = 4 * (WORDS + 931), 4 * (WORDS + 967)
    assert saved[start:end] == active[start:end] and s.read(WORD, 4) == pack("<I", MARK)
    return dict(bank=1, exports=exports, trailer_steps=s.steps, global_preserved=True,
                alternate_words_preserved=(end - start) // 4)


def budget():
    _, ranges = hsl_manifest()
    audited = sections(firmware(), ranges)
    largest = max(row["budget"]["largest"] for row in audited if row["budget"])
    program = controller()
    assert len(program) == 2510 and audited[7]["budget"]["largest"] == largest == 1888
    # Planning scenarios, not measured code. Use the local emitter's field
    # comparison and assignment sizes, near/far calls and an explicit allowance.
    def estimate(checks, stores, calls, other):
        return [sum(n * size for n, size in zip(parts, costs))
                for parts, costs in zip(zip(checks, stores, calls, other),
                                        ((11, 5, 5, 1), (15, 9, 7, 1)))]
    reader = estimate((12, 24), (10, 20), (6, 12), (60, 120))
    parser = estimate((22, 36), (12, 24), (4, 8), (130, 270))
    return dict(controller=len(program), controller_sha256=digest(program),
                largest_interior=largest, record=RECORD.size, max_file=MAX_BYTES,
                reader_estimate=reader, parser_estimate=parser,
                subtotal=[len(program) + r + p for r, p in zip(reader, parser)])


def report():
    if not __debug__:
        raise RuntimeError("Run without Python optimization")
    verify_engine()
    inputs, schema = static_inputs()
    index, records, built = directory()
    assert records[KEY] == (0x6010CB80, 1, WORD)
    return dict(main_sha256=digest(firmware()), engine_sha256=ENGINE_SHA256,
                components=inputs, static=survey(records, schema), budget=budget(),
                windows=[dict(name=k, start=hex(a), end=hex(b), sha256=digest(image(a, b - a)))
                         for k, (a, b) in WINDOWS.items()],
                directory=built, access=access(index), lifecycle=lifecycle(records),
                usb=usb_request(index), workspace=workspace_cases(schema), sd=sd_reader.report(),
                physical_tests=0, free_bytes_proven=0, loader_qualified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="Require a byte-for-byte match")
    args = parser.parse_args()
    output = json.dumps(report(), sort_keys=True, indent=2) + "\n"
    if args.compare:
        if output.encode() != (HERE / "evidence.json").read_bytes():
            raise ValueError("Calibration loading evidence mismatch")
        print("Calibration loading evidence matches byte for byte.")
    else:
        sys.stdout.write(output)


if __name__ == "__main__":
    main()
