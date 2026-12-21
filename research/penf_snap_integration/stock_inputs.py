"""SF-013. Execute the E122 3101 MF snapshot and logical input boundaries."""

from dataclasses import replace
from functools import lru_cache
from struct import unpack_from

from controls import EVENTS, KEYS, MF_SWITCH
from lab_paths import add_inputs

add_inputs()
from check_focus_a3 import WORKER, half
from check_focus_display import ui_translation
from check_focus_signals import MF, switch_delivery
from check_focus_status import capture, evidence, word
from check_focus_transport import saved, stack
from penf_emulator import BASE, Region, execute, firmware, image_region
from penf_input_recovery_probe import INITIALIZER_RAM, INITIALIZER_SOURCE

RING = 0xA1C57FE4
SAVED = 0xA1C583E8
PENDING = 0x61850594
UI = 0x6075DD64
GET_STATE = 0x600750DB
DELIVER = 0x600424DC
ENTER, LEAVE = 0x60086C0B, 0x60086C54
MASK = 1 << 12
GUARD = 0x85A5  # bit 12 clear, unrelated bits deliberately nonzero

# Half-open, CPU addresses. Only these stock code/data windows and the
# relocated copy and pointer initializers below are mapped for this path.
WINDOWS = (
    ("UI dispatch", UI, 0x6075DDC7, "rx"),
    ("UI event tables", 0x609B50AC, 0x609B5554, "r"),
    ("snapshot caller", 0x60197E26, 0x60197E2B, "rx"),
    ("read key", 0x60198E64, 0x60198F57, "rx"),
    ("input filter and consumption", 0x601996F5, 0x601999A3, "rx"),
    ("input comparison and formation", 0x60199DEE, 0x6019A301, "rx"),
    ("input predicate", 0x6019A386, 0x6019A3C8, "rx"),
    ("snapshot ring", 0x6019A477, 0x6019A572, "rx"),
    ("key lookup", 0x6019AC8E, 0x6019ADDB, "rx"),
    ("switch write", 0x6019BA34, 0x6019BAFA, "rx"),
    ("input helper", 0x6019BEA9, 0x6019BEAC, "rx"),
    ("second release filter", 0x601A51D3, 0x601A5227, "rx"),
    ("key definitions", 0x601C3674, 0x601C3EF0, "r"),
    ("diagnostics", 0x602E12A6, 0x602E1319, "rx"),
    ("user state filters", 0x602EDEDE, 0x602EE200, "rx"),
    ("user state", 0x60314FAF, 0x603150EF, "rx"),
    ("user state options", 0x60315619, 0x60315675, "rx"),
)
RELOCATIONS = (
    ("copy", 0x6115E68E, 0x6115E79A, 0x4700148E, "rx"),
    ("key pointers", INITIALIZER_SOURCE + 0x615FCB00 - INITIALIZER_RAM,
     INITIALIZER_SOURCE + 0x615FCC20 - INITIALIZER_RAM, 0x615FCB00, "r"),
)


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


@lru_cache(maxsize=1)
def stock_regions():
    regions = [image_region(*row) for row in WINDOWS]
    for name, start, end, destination, mode in RELOCATIONS:
        regions.append(Region(name, destination, image_region(name, start, end).data, mode))
    return regions


def check_tables():
    data = firmware()
    require(MF == MF_SWITCH, "MF switch event")
    switch = unpack_from("<I4B", data, 0x601C3DDC - BASE)
    group = unpack_from("<II4B", data, 0x601C3EC0 - BASE)
    pointers = unpack_from("<II", stock_regions()[-1].data, 0x110)
    require(group == (0x615FCC10, SAVED, 2, 8, 15, 0), group)
    require(pointers == (0x601C3D7C,) * 2 and switch == (MF & 0xFFFF, 1, 1, 0, 0),
            (pointers, switch))
    direct = [unpack_from("<II", data, address - BASE)
              for address in range(0x609B50AC, 0x609B54DC, 8)]
    rows = []
    for raw, (logical, name) in EVENTS.items():
        require(direct.count((raw, logical)) == 1, name)
        row = ui_translation(raw, logical, name)
        row["table"] = hex(0x609B50AC + 8 * direct.index((raw, logical)))
        rows.append(row)
    for level in (0, 1):
        rows.append(ui_translation(MF, 0xE7 + level,
                                   ("EV_LENS_MF_SW_ON", "EV_LENS_MF_SW_OFF")[level],
                                   level=level))
    return rows


class Snapshot:
    """One synthetic UI_IN queue, surviving across producer and consumer calls."""

    def __init__(self, variant, initial, gate, slot):
        start = RING + 6 * slot
        mask = GUARD | initial * MASK
        self.slot = slot
        self.runs = []
        self.regions = [
            *stock_regions(), stack(),
            Region("board variant", 0xA1C57FD8, word(variant)),
            Region("debug level", 0x615FCC30, bytes(1)),
            Region("log masks", 0x615FD910, bytes(12)),
            Region("filter enable", 0xA1C58BAC, half(0)),
            Region("filter count", 0xA1C58B14, word(0)),
            Region("mapping end", 0xA1C588BC, word(0)),
            Region("option", 0xA1C5A770, bytes(1)),
            Region("key state", 0xA1C583D9, bytes(1)),
            Region("shutter state", 0xA1C583D8, bytes(1), "rw", True),
            Region("worker ordinal", 0x618642C4, word(5)),
            Region("filter", 0xA1C583D4, bytes(4), "rw", True),
            Region("delivery gate", 0xA1C58028, word(gate)),
            Region("saved", SAVED, half(mask), "rw", True),
            Region("pending", PENDING, half(mask), "rw", True),
            Region("queue", RING, bytes(60) + word(start) * 2, "rw", True),
        ]

    def run(self, regs, stop, *other):
        result = execute(self.regions, regs, stop, limit=5000, breakpoints=other)
        out = result["registers"]
        require(not result["fault"] and out["pc"] in (stop, *other),
                (hex(out["pc"]), result["fault"], result["status"]))
        self.regions = saved(self.regions, result)
        self.runs.append(result)
        return out

    def start(self, pc, **arguments):
        self.regions = [stack() if r.name == "stack" else r for r in self.regions]
        return dict(pc=pc, sp=WORKER, **arguments)

    def lock_pair(self, regs, first, second):
        # Only the named synchronization calls are modeled. Check the caller
        # and frame size before giving each one a successful return.
        for service, resume in ((ENTER, first), (LEAVE, second)):
            out = self.run(regs, service)
            require(out["mdr"] == resume and firmware()[resume - BASE - 1] == 8,
                    (hex(service), hex(out["mdr"])))
            regs = dict(out, sp=out["sp"] + 8, pc=resume, d0=0)
        return regs

    def put(self, argument):
        frame = self.start(0x6019BA34, d0=MF, d1=argument)
        regs = self.lock_pair(frame, 0x6019BAA1, 0x6019BAF0)
        regs = self.lock_pair(regs, 0x6019A492, 0x6019A4E3)
        out = self.run(regs, 0x6019BAFA)
        latest = self.runs[-1]
        pending = half(GUARD | (1 - argument) * MASK)
        queue = bytearray(60)
        offset = 6 * self.slot
        queue[offset:offset + 6] = pending + bytes((0, 0, 2, 7))
        queue += word(RING + (offset + 6) % 60) + word(RING + offset)
        require(capture(latest, "pending") == pending and capture(latest, "queue") == queue
                and out["sp"] == WORKER and out["d0"] == 0, "snapshot producer")

    def consume(self, level, expect_delivery):
        regs = self.lock_pair(self.start(0x60197E26), 0x6019A512, 0x6019A54E)
        boundary = self.run(regs, DELIVER, ENTER)
        if expect_delivery:
            require((boundary["pc"], boundary["mdr"], boundary["d0"]) ==
                    (DELIVER, 0x6019A2F0, MF), "missing MF delivery")
        else:
            # Empty second poll. Do not execute the service.
            require((boundary["pc"], boundary["mdr"]) == (ENTER, 0x6019A512),
                    "unexpected event")
        result = self.runs[-1]
        queue = capture(result, "queue")
        cursor = word(RING + 6 * ((self.slot + 1) % 10))
        require(queue[-8:] == cursor * 2 and capture(result, "saved") == half(GUARD | level * MASK),
                "saved level or consumer pointer")
        return boundary["d0"] if expect_delivery else None

    def translate(self, raw):
        # Inject entry into the UI translator. Leave both filter lists empty.
        # Supply a null parameter pointer for the 0x9fd4 lookup.
        regs = self.run(self.start(UI, d0=raw), GET_STATE)
        require((regs["mdr"], regs["d0"]) == (0x60315628, 0x9FD4), "user state lookup")
        returned = self.run(dict(regs, pc=regs["mdr"], sp=regs["sp"] + 4, a0=0, d0=0),
                            0x6075DDB1)
        result = self.run(returned, 0x6075DDC7)
        require(result["d2"] == 0xE7 + returned["d0"], "UI polarity")
        return result["d2"]


def switch_case(variant, initial, worker_level, gate, slot, delivery):
    fixture = Snapshot(variant, initial, gate, slot)
    require(delivery["event_at_delivery"] == hex(MF) and
            delivery["level_at_delivery"] == worker_level, "worker event")
    fixture.put(delivery["argument"])
    # The first synthetic read occurs while the new snapshot is still queued.
    early = fixture.translate(MF)
    expected = bool(gate and initial != worker_level)
    raw = fixture.consume(worker_level, expected)
    # Force an independent poll if no event was delivered.
    late = fixture.translate(raw if raw is not None else MF)
    require((early, late) == (0xE8 - initial, 0xE8 - worker_level), (early, late))
    return dict(variant=variant, previous=initial, worker=worker_level, gate=gate,
                slot=slot, event=hex(raw) if raw is not None else None,
                before=hex(early), after=hex(late), worker_input=delivery["inputs_sha256"],
                **evidence(*fixture.runs))


def switch_matrix():
    # Preserve the two historical SF-013 queue placements. The signal probe
    # independently crosses each level change with both producer indices.
    deliveries = {(level, change): switch_delivery(MF, level ^ change, index=index,
                                                    change=bool(change))
                  for level in (0, 1) for change, index in ((0, 0), (1, 31))}
    return [switch_case(variant, initial, level, gate, slot, deliveries[level, int(slot == 9)])
            for variant in (0, 1) for initial in (0, 1) for level in (0, 1)
            for gate in (0, 1) for slot in (0, 9)]


def key_case(variant, group, index, key, release, *, repeated=False):
    """Supply one six-byte input record. Infer polarity only from the stock row."""
    table, address, width, _, count, _ = unpack_from(
        "<II4B", firmware(), 0x601C3E6C + 12 * group - BASE)
    require(width in (1, 2) and 0 <= index < count <= width * 8, key)
    pointers = stock_regions()[-1]
    pointer, = unpack_from("<I", pointers.data, table - pointers.address + variant * 4)
    row = pointer + 8 * index
    code, kind, active = unpack_from("<IBB", firmware(), row - BASE)
    require((code, kind) == (KEYS[key][0] & 0xFFFF, 2) and active in (0, 1), key)
    current = (active ^ release) << index
    previous = current if repeated else current ^ (1 << index)
    record = word(current) + bytes((width, group))
    queue = record + bytes(54) + word(RING + 6) + word(RING)
    probe = Snapshot(variant, 0, 1, 0)
    probe.regions = [
        replace(r, data=queue) if r.name == "queue" else
        replace(r, address=address, data=previous.to_bytes(width, "little"))
        if r.name == "saved" else
        replace(r, data=bytes((release if key == "1ST_RELEASE" else 1,)))
        if r.name == "shutter state" and key in ("1ST_RELEASE", "2ND_RELEASE")
        else r for r in probe.regions
    ]
    if key == "1ST_RELEASE":
        probe.regions.append(Region("second release up", 0xA1C583EC, half(1)))
    regs = probe.lock_pair(probe.start(0x60197E26), 0x6019A512, 0x6019A54E)
    out = probe.run(regs, DELIVER, ENTER)
    require(capture(probe.runs[-1], "saved") == record[:width], "snapshot mismatch")
    if repeated:
        require((out["pc"], out["mdr"]) == (ENTER, 0x6019A512), "repeat emitted an edge")
        raw, logical = None, None
    else:
        raw = out["d0"]
        require((out["pc"], raw) == (DELIVER, KEYS[key][0] + (release << 16)),
                (key, hex(out["pc"]), hex(raw)))
        result = probe.run(probe.start(UI, d0=raw), 0x6075DDC7)
        logical = result["d2"]
        require(logical == EVENTS[raw][0], key)
    return dict(variant=variant, group=group, index=index, key=key, release=release,
                repeated=repeated, descriptor=hex(row), active=active, raw=raw, logical=logical,
                **evidence(*probe.runs))


def key_matrix():
    rows = []
    for variant in (0, 1):
        bindings = [
            (0, 1, "1ST_RELEASE"), (1, 0, "2ND_RELEASE"),
            (1, 1, "CUSTOM2_KEY"), (1, 2, "CUSTOM_KEY"), (7, 14, "CUSTOM_KEY"),
            (1, 13, "OK_KEY") if variant else (0, 4, "OK_KEY"),
            (5, 0, "MENU_KEY"), (5, 1, "UP_KEY"), (5, 2, "DOWN_KEY"),
            (5, 3, "LEFT_KEY"), (5, 4, "RIGHT_KEY"),
        ]
        for group, index, key in bindings:
            for release in (0, 1):
                for repeated in (False, True):
                    rows.append(key_case(variant, group, index, key, release, repeated=repeated))
    return rows
