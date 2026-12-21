"""Bounded stock file service windows for E122 3101, with synthetic FAT metadata."""

from struct import pack, unpack_from

from penf_color_controls_probe import returned, until
from penf_probe import BUFFER, RESULT, ProbeState
from storage.probe import RETURN, call

WINDOWS = {
    "file client": (0x60AB6162, 0x60AB6207),
    "8.3 conversion": (0x60AB6350, 0x60AB6520),
    "file worker": (0x60598A2C, 0x60598E86),
    "file request and callback": (0x605926DC, 0x60592BAF),
    "file gate": (0x6059A278, 0x6059A2F1),
    "task classification": (0x6059C8DB, 0x6059C903),
    "drive checks": (0x6059F903, 0x6059F94A),
    "input gate": (0x605A3A38, 0x605A3A54),
    "FAT dispatch": (0x6058A1D4, 0x6058A5C5),
    "volume state": (0x6058B7DF, 0x6058B8B4),
    "directory fields": (0x60589DC6, 0x60589F08),
}

CLIENT, GATE, SEND, RECEIVE = 0x60AB6162, 0x6059A278, 0x6006D323, 0x60598AC0
ALLOC, FREE = 0x600233BD, 0x600233FC
LOW_ALLOC, LOW_FREE = 0x60023459, 0x60023498
LOOKUP, FAT = 0x60590D07, 0x6058A1D4
VOLUME, FLAG = 0x6058A5C5, 0xA1C87AD4
PATH, BODY, DATA = 0x20010000, 0x20011000, 0x20012000
DISK, TEMP, ENTRY = 0x20020000, 0x20021000, 0x20022000
SECTOR = 512


def at(s, pc):
    assert until(s, {pc, RETURN}, limit=3000) == pc
    if pc == RETURN:
        returned(s)


def u32(s, addr):
    return unpack_from("<I", s.read(addr, 4))[0]


def pointer(s, address):
    s.regs["a0"] = address
    s.return_from_model(0)


def context(cpu, task, level):
    s = ProbeState(GATE, 0xA0, 12, bytes(128), dict(d0=0))
    s.register(0x8050, "r", cpu)
    if cpu == 0:
        at(s, 0x60031BE2)
        s.write(s.regs["a0"], pack("<I", task))
        s.return_from_model(0)
        at(s, 0x6059F903)
        assert s.regs["d0"] == 0
        at(s, 0x60198E64)
        assert s.regs["d0"] == 0x1506
        s.return_from_model(level)
        at(s, RETURN if level else 0x60589FDF)
        assert s.regs["d0"] == level
    else:
        at(s, LOW_ALLOC)
        assert s.regs["d0"] == 128
        pointer(s, BUFFER)
        at(s, SEND)
        assert (s.regs["d0"], s.regs["d1"]) == (34, 0x2000F)
    return dict(cpu=cpu, task=task, input_level=level, steps=s.steps,
                stop=hex(s.regs["pc"]) if s.regs["pc"] != RETURN else "return 1")


def request(name, count, gate):
    s = call(CLIENT, 0xF0, 32, a0=BUFFER, a1=DATA, d0=0, d1=RESULT)
    s.write(BUFFER, name + b"\0")
    s.write(RESULT, pack("<I", count))
    s.ram("sentinel", DATA, b"\xa5" * SECTOR)
    at(s, GATE)
    assert s.regs["d0"] == 0
    s.return_from_model(gate)
    if gate & 1:
        at(s, RETURN)
        assert s.regs["d0"] == 0x1301 and u32(s, RESULT) == count
        return s
    for ptr, length in ((PATH, 128), (BODY, 72)):
        at(s, ALLOC)
        assert s.regs["d0"] == length
        s.ram(f"allocation {length}", ptr, bytes(length))
        pointer(s, ptr)
    at(s, SEND)
    assert (s.regs["d0"], s.regs["d1"], s.regs["a0"]) == (34, 0x72, BODY)
    assert unpack_from("<5I", s.read(BODY + 12, 20)) == (PATH + 12, PATH, DATA, 0, count)
    return s


def metadata(body, size):
    # Independent callback, synthetic FAT short entry. Skip only the indirect
    # cluster lookup, resume with cluster 7. No disk or directory walk.
    s = call(0x60592AD2, 0, 0, a0=BUFFER, a1=TEMP)
    s.ram("request", BODY, body)
    s.ram("metadata", TEMP, pack("<I", ENTRY) + bytes(28))
    s.ram("short entry", ENTRY, bytes(11) + b"\x20" + bytes(16) + pack("<I", size))
    s.write(BUFFER, pack("<I", BODY))
    at(s, 0x60592AEC)
    assert s.regs["a0"] == TEMP
    s.regs.update(pc=0x60592AEE, mdr=0x60592AEE, d0=7)
    at(s, RETURN)
    assert s.regs["d0"] == 0xE0A
    assert (u32(s, BODY + 28), u32(s, BODY + 40)) == (size, 7)
    return s.read(BODY, 72), s.steps


def route(client, size, error):
    # Transport follows the separate-router pattern in penf_sd_path_probe.
    t = call(RECEIVE, 0xB0, 16, a0=RESULT)
    t.write(RESULT, pack("<4I", 36, 64, client.regs["d1"], client.regs["a0"]))
    for label, addr, count in (("body", BODY, 72), ("name", PATH, 128), ("buffer", DATA, SECTOR)):
        t.ram(label, addr, client.read(addr, count))
    t.ram("volume", DISK, bytes(128))
    t.ram("temporary", TEMP, bytes(128))
    at(t, 0x605926DC)
    assert t.regs["a0"] == BODY and u32(t, BODY + 4) == 0x2001
    at(t, 0x6059C2DD)
    t.return_from_model(0)
    for _ in range(2):
        at(t, VOLUME)
        assert t.regs["d0"] == 0
        pointer(t, DISK)
    at(t, LOW_ALLOC)
    assert t.regs["d0"] == 128
    pointer(t, TEMP)
    at(t, LOOKUP)
    assert t.regs["a0"] == TEMP and u32(t, TEMP + 4) == 0x1001
    assert u32(t, TEMP) == BODY and u32(t, TEMP + 48) == 0x60592AD2
    assert (u32(t, TEMP + 12), u32(t, TEMP + 16)) == (PATH + 12, PATH)
    assert u32(t, BODY + 40) == 0xFFFFFFFF
    callback_steps = 0
    if size is not None:
        body, callback_steps = metadata(t.read(BODY, 72), size)
        t.write(BODY, body)
    # The outer search result is supplied independently of the callback status.
    t.return_from_model(0)
    at(t, LOW_FREE)
    assert t.regs["a0"] == TEMP
    t.return_from_model(0)
    sectors = None
    if size is not None:
        at(t, LOW_ALLOC)
        assert t.regs["d0"] == 128
        t.write(TEMP, bytes(128))
        pointer(t, TEMP)
        at(t, FAT)
        assert t.regs["a0"] == TEMP
        op, cluster, offset, sectors, target = unpack_from("<5I", t.read(TEMP + 4, 20))
        assert (op, cluster, offset, target) == (0x1003, 7, 0, DATA)
        assert sectors == min(1, (size + SECTOR - 1) // SECTOR)
        t.return_from_model(error)
        at(t, LOW_FREE)
        assert t.regs["a0"] == TEMP
        t.return_from_model(0)
    status = 0xE0C if size is None else error
    at(t, 0x6059C591)
    assert t.regs["d1"] == status
    t.return_from_model(0)
    at(t, 0x60598E61)
    assert t.regs["d0"] == status and t.read(DATA, SECTOR) == b"\xa5" * SECTOR
    return t, status, sectors, callback_steps


def transaction(size, count=SECTOR, error=0):
    s = request(b"SNAP\\FOCUS.DAT", count, 0)
    assert s.read(PATH, 24) == b"FOCUS   DAT\0SNAP       \0"
    t, status, sectors, steps = route(s, size, error)
    s.write(BODY, t.read(BODY, 72))
    s.return_from_model(status)
    for address in (BODY, PATH):
        at(s, FREE)
        assert s.regs["a0"] == address
        s.return_from_model(0)
    at(s, RETURN)
    assert s.regs["d0"] == status and u32(s, RESULT) == (count if status else size)
    return dict(directory_size=size, requested=count, sectors=sectors, returned_count=u32(s, RESULT),
                status=hex(status), client_steps=s.steps, worker_steps=t.steps, callback_steps=steps)


def volume_state(result):
    # Post-mount fragment. Model the last helper's result, never enter media code.
    s = call(0x6058B7DF, 0xF0, 20, a2=BUFFER, d0=result)
    s.regs["pc"] = 0x6058B834
    s.ram("volume pointers", 0xA1C87AC4, bytes(8))
    s.ram("volume flag", FLAG, pack("<I", int(result != 0)))
    at(s, 0x6058FFF3 if result else 0x6058B88A)
    flag = u32(s, FLAG)
    assert flag == int(result == 0)

    t = call(FAT, 0xF0, 56, a0=BUFFER)
    t.write(BUFFER, pack("<8I", 0, 0x1003, 7, 0, 1, DATA, 0, 0))
    t.ram("flag", FLAG, pack("<I", flag))
    t.ram("scratch", 0xA1C87AC0, bytes(4))
    boundary = 0x605A0B34 if flag else 0x6059C646
    at(t, boundary)
    if not flag:
        assert t.regs["d0"] == 0xD0E
    return dict(injected=result, flag=flag, read_boundary=hex(boundary),
                read_steps=t.steps, mount_suffix_steps=s.steps)


def report():
    alternate = request(b"LAB/TEST.DAT", SECTOR, 0)
    assert alternate.read(PATH, 24) == b"TEST    DAT\0LAB        \0"
    refused = request(b"SNAP\\FOCUS.DAT", SECTOR, 1)
    return dict(secondary_path_steps=alternate.steps, gate_rejected=hex(refused.regs["d0"]),
                contexts=[context(0, task, level) for task in (17, 64) for level in (0, 1)]
                + [context(1, None, None)],
                volume=[volume_state(i) for i in (0, 1)], queue=34, command=0x72,
                transactions=[transaction(n) for n in (None, 0, 255, 256, 257, 513)]
                + [transaction(256, error=1), transaction(193, count=193)],
                media_bytes_read=0)
