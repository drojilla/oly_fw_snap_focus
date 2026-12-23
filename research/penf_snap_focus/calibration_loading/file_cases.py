"""Synthetic Snap v1 files and literal mount expectations, independent of the parser."""

from struct import pack
from zlib import crc32

IDS = tuple(i.to_bytes(16, "big") for i in range(1, 6))
PAIRS = ((300, 1), (100, 0), (200, 2), (400, 3), (500, 4), (600, 5), (700, 6))


def record(identity, pairs=PAIRS):
    return identity + b"".join(pack("<HH", *pair) for pair in pairs)


def fixture(*rows, magic=b"SNAP", version=4, model=122, build=3101, count=None, size=None):
    raw = b"".join(rows)
    header = pack("<4sBBHHH", magic, version, len(rows) if count is None else count,
                  model, build, 16 + len(raw) if size is None else size)
    body = header + raw
    return body + pack("<I", crc32(body))


def case(data, identity=IDS[1], *, firmware_ids=frozenset(IDS[:3])):
    return dict(data=data, identity=identity, firmware_ids=firmware_ids)


# The matching record has a usable 2 m slot. Damage in the first two
# slots must still veto it before the synthetic 1 m minimum is applied.
before, match, after = map(record, IDS[:3])
valid = fixture(match)
absent = ((0, 0),) * 7
damaged = ((0, 1), *PAIRS[1:])
REJECTED_FILES = {
    "file-zero-pulse": case(fixture(record(IDS[1], ((0, 1), *PAIRS[1:])))),
    "file-underflow": case(fixture(record(IDS[1], ((1, 2), *PAIRS[1:])))),
    "file-overflow": case(fixture(record(IDS[1], ((65535, 1), *PAIRS[1:])))),
    "file-below-minimum": case(fixture(record(IDS[1], ((101, 1), (0, 1), *absent[2:])))),
    "file-last-slot": case(fixture(record(IDS[1], (*PAIRS[:-1], (65535, 1))))),
    "file-hidden-match": case(fixture(record(IDS[0], damaged), record(IDS[1], damaged))),
    "file-inventory-type": case(valid, firmware_ids=None),
    "file-inventory-count": case(valid, firmware_ids=frozenset(IDS)),
    "file-inventory-type-id": case(valid, firmware_ids=frozenset([None])),
    "file-inventory-length": case(valid, firmware_ids=frozenset([IDS[1][1:]])),
    "file-inventory-zero": case(valid, firmware_ids=frozenset([bytes(16)])),
    "file-inventory-ones": case(valid, firmware_ids=frozenset([b"\xff" * 16])),
    "file-mount-length": case(valid, IDS[1][1:]),
    "file-mount-zero": case(fixture(record(bytes(16))), bytes(16)),
    "file-mount-ones": case(fixture(record(b"\xff" * 16)), b"\xff" * 16),
}
# A bad BIN inventory must fail with or without a file.
REJECTED_FILES.update({name + "-no-card": {**inputs, "data": None}
                       for name, inputs in REJECTED_FILES.items() if name.startswith("file-inventory-")})

# File-level faults discard the entire file, even when it contains a bad match.
IGNORED_FILES = {
    "file-duplicate-id": case(fixture(match, match)),
    "file-duplicate-empty": case(fixture(record(IDS[1], absent), match)),
    "file-duplicate-prefix": case(fixture(before, before, match)),
    "file-descending-id": case(fixture(after, match)),
    "file-zero-id": case(fixture(record(bytes(16)), match)),
    "file-ones-id": case(fixture(match, record(b"\xff" * 16))),
    "file-mutable": case(bytearray(valid)),
    "file-short-header": case(valid[:11]),
    "file-too-long": case(fixture(*map(record, IDS))),
    "file-magic": case(fixture(match, magic=b"snap")),
    "file-version": case(fixture(match, version=2)),
    "file-model": case(fixture(match, model=121)),
    "file-build": case(fixture(match, build=3100)),
    "file-no-records": case(fixture(match, count=0)),
    "file-too-many-records": case(fixture(match, count=5)),
    "file-count-mismatch": case(fixture(match, count=2)),
    "file-size-mismatch": case(fixture(match, size=len(valid) + 1)),
    "file-truncated": case(valid[:-1]),
    "file-trailing": case(valid + b"x"),
    "file-crc": case(valid[:-1] + bytes([valid[-1] ^ 1])),
    "file-old-layout": case(fixture(match, version=3, size=124) + bytes(64)),
    "file-bad-match-invalid-suffix": case(fixture(record(IDS[1], damaged), before)),
}
BIN_FILES = {
    **IGNORED_FILES,
    "file-absent": case(None),
    "file-missing-id": case(fixture(before, after)),
    "file-foreign-damage": case(fixture(record(IDS[0], damaged))),
    "file-empty-record": case(fixture(record(IDS[1], absent))),
    "file-filtered-record": case(fixture(record(IDS[1], PAIRS[:2] + absent[2:]))),
}
# The independent readiness oracle expects its 2 m SD fixture at pulse 300.
single = record(IDS[1], (*absent[:3], (300, 0), *absent[4:]))
SD_FILES = {
    "file-single": case(fixture(single)),
    "file-touching": case(fixture(record(IDS[1], ((298, 2), *absent[1:3], (300, 0), *absent[4:])))),
    "file-bad-after-match": case(fixture(single, record(IDS[2], damaged))),
    "file-bad-before-match": case(fixture(record(IDS[0], damaged), single)),
}
# Synthetic 17 mm example. Both far distances are present on the same lens.
FAR_FILES = {"file-overlap": case(fixture(record(IDS[1], (*absent[:5], (410, 6), (414, 5)))))}
# With no built-in record, ignoring the same file leaves no supported rows.
SD_ONLY_FILES = {name + "-sd-only": {**inputs, "firmware_ids": frozenset()}
                 for name, inputs in IGNORED_FILES.items()}
FILES = {**REJECTED_FILES, **BIN_FILES, **SD_FILES, **FAR_FILES, **SD_ONLY_FILES}
