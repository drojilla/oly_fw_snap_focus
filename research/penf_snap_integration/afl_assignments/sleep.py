"""Bound the PEN-F 3101 sleep unlock and replay its message on a fresh receiver."""

import argparse
import json
from pathlib import Path
from struct import pack, pack_into, unpack_from
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from coexistence_stock import probe as stock
from penf_emulator import Region, image_region
from stock_inputs import require

FLAGS = 0x618658C0
AEL = 0x4000
GET = 0x607375FC
SEND = 0x6006D323
REPORT = HERE / "sleep.json"
# Half-open CPU windows. The queue listener is a static anchor only.
COMMON = [(0x606C2432, 0x606C2438), (0x606C251E, 0x606C2529),
          (0x60305172, 0x603051A7), (0x6023966B, 0x602397B8)]
QUERY = [(GET, 0x60737643), (0x606D45E1, 0x606D4675)]
SLEEP = [(stock.SLEEP, 0x606F637C), (0x606BDEA1, 0x606BDEAB),
         (0x606F0556, 0x606F055F), (0x606F084E, 0x606F0878),
         (0x606C2FDF, 0x606C300F), (0x6030B342, 0x6030B51E),
         (0x602EEF66, 0x602EEFC7)]
MESSAGE = [(0x6006D370, 0x6006D38D)]
RECEIVE = [(0x601C94FB, 0x601C954F), (0x60238343, 0x60238427)]
TABLES = [(0x60332660, 0x603326B0), (0x6004116A, 0x6004116C), (0x601CA774, 0x601CA884)]
STATIC = [(0x601C9495, 0x601C94FB), (SEND, 0x6006D370), (0x609A4910, 0x609A4914)]
# Omit diagnostics at the common state query. Execute the actual bit test.
LOG = [(0x6030517A, 0x602E12A6, 4, 0), (0x6030519B, 0x602E12E5, 6, 0)]


def regions(windows, access="rx"):
    return [image_region(hex(a), a, b, access) for a, b in windows]


def common(flags):
    return [*regions(COMMON), *regions(TABLES[:1], "r"),
            Region("flags", FLAGS, stock.word(flags)), stock.ram("receiver", stock.OBJ, bytes(16))]


def query(flags):
    memory = [*common(flags), *regions(QUERY), Region("debug", 0x618D4CB0, bytes(4))]
    calls = [(0x60737608, 0x606BC2C2, None, 0), (0x60737613, 0x606B49EC, None, 0),
             (0x6073761A, 0x606B951B, None, 0), (0x6073762F, 0x606B977B, None, 0),
             (0x60737637, 0x60736D9F, None, 0), (0x606D45EA, stock.FRAME_LOG, None, 0),
             (0x606D45F2, 0x60306F8D, None, 1), *LOG, (0x606D462A, stock.FRAME_LOG, None, 0)]
    row, regs, _ = stock.path(GET, (0x60737643,), memory, calls, limit=96)
    require(regs["d0"] == int(bool(flags & AEL)), "AEL state query")
    return dict(value=regs["d0"], **row)


def deliver(queue, selector, params, flags):
    # Rebuild the sender's saved arguments with a separate parameter buffer.
    # Supply a fresh envelope in a3 after the omitted allocation.
    frame = bytearray(1152)
    pack_into("<3I", frame, 1024 + 12, selector, queue, stock.CELLS)
    memory = [*regions(MESSAGE), stock.ram("stack", stock.SP - 1024, frame),
              stock.ram("message", stock.MESSAGE, bytes(16))]
    run = stock.execute(memory, dict(pc=0x6006D370, a3=stock.MESSAGE, sp=stock.SP),
                        0x60069429, limit=24, breakpoints=stock.WIRE)
    regs = run["registers"]
    require(not run["fault"] and (regs["pc"], regs["d0"]) == (0x60069429, queue), "Queue send")
    envelope = stock.capture(run, "message")
    require(unpack_from("<2I", envelope, 8) == (selector, stock.CELLS), "Message fields")

    # Model successful delivery. Stop immediately after the state write.
    memory = [*regions(RECEIVE), *regions(TABLES[2:], "r"), Region("message", stock.MESSAGE, envelope),
              Region("params", stock.CELLS, params), Region("debug", 0x618658B8, bytes(4)),
              stock.ram("state", FLAGS, stock.word(flags) + bytes(236))]
    receive, _, result = stock.path(0x601C94FB, (0x60238427,), memory,
                                    [(0x601C9531, 0x601C9F8C, 60, 0)],
                                    a0=stock.MESSAGE, a1=FLAGS, limit=96)
    updated, = unpack_from("<I", stock.capture(result, "state"))
    require(updated == flags & ~AEL, "Sleep must clear only the AEL bit in the flags word")
    return updated, dict(envelope=stock.observed([run]), receiver=receive)


def sleep(flags):
    memory = [*common(flags), *regions(SLEEP), *regions(TABLES[1:2], "r"),
              stock.ram("counter", 0x61896E60, bytes(4)), stock.ram("slot", 0x61895690, bytes(24))]
    calls = [(0x606F6344, 0x606BC2C2, None, 0), (0x606F634F, stock.FRAME_LOG, None, 0),
             (0x606F6356, 0x606B951B, None, 0), (0x606F636B, 0x606B970E, None, 0), *LOG]
    if flags & AEL:
        calls += [*LOG, (0x606C2FF2, 0x606B770E, 1, 0), (0x6030B34E, 0x602E13EA, None, 0),
                  (0x6030B35F, 0x602E12A6, 1, 0),
                  *((pc, 0x602E12E5, 2, 0) for pc in (0x6030B371, 0x6030B382, 0x6030B393)),
                  *((pc, 0x602E143C, None, 0) for pc in (0x6030B3D1, 0x6030B4A0, 0x6030B4D0, 0x6030B4DC)),
                  (0x602EEF70, 0x602EF09C, 2, 0), (0x602EEF94, 0x602EF061, 2, 0)]
    row, regs, run = stock.path(stock.SLEEP, (SEND, 0x606F0878), memory, calls, limit=96)
    require((regs["pc"] == SEND) == bool(flags & AEL), "Unexpected sleep branch")
    updated = flags
    if regs["pc"] == SEND:
        queue, selector = regs["d0"], regs["d1"]
        start = regs["a0"] - stock.SP + 1024
        params = stock.capture(run, "stack")[start:start + 8]
        require((queue, selector, unpack_from("<2I", params)) == (0x68, 0x2B, (2, 8)), "Sleep request")
        updated, delivery = deliver(queue, selector, params, flags)
        row.update(queue=queue, selector=selector, option=8, **delivery)
    return dict(initial=flags, final=updated, before=query(flags), sleep=row, after=query(updated))


def report():
    stock.verify_engine()
    require(stock.read(0x609A4910) == (GET,), "Shooting getter slot")
    windows = [dict(name=r.name, start=hex(r.address), end=hex(r.address + len(r.data)),
                    sha256=stock.digest(r.data))
               for r in regions(COMMON + QUERY + SLEEP + MESSAGE + RECEIVE + TABLES + STATIC, "r")]
    return dict(firmware_sha256=stock.MAIN_SHA256, engine_sha256=stock.ENGINE_SHA256,
                windows=windows, cases=[sleep(flags) for flags in (0, AEL, 0x8000, 0xC000)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    if args.compare:
        baseline = REPORT.read_bytes()
        stock.verify_preimages(stock.firmware(), json.loads(baseline)["windows"])
    output = json.dumps(report(), indent=2, sort_keys=True) + "\n"
    if args.compare:
        require(output.encode() == baseline, "Sleep lock evidence changed")
        print("Sleep lock evidence matches byte for byte.")
    else:
        sys.stdout.write(output)
