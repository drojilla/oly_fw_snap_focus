"""Host-only proposal for PEN-F 3101. No filesystem, camera or firmware binding."""

from struct import Struct
from zlib import crc32

HEADER = Struct("<4sBBHHH")
RECORD = Struct("<16s14H")
CHECK = Struct("<I")
MAX_LENSES = 4
SIGNATURE_BYTES = 64
MAX_BYTES = HEADER.size + RECORD.size * MAX_LENSES + CHECK.size + SIGNATURE_BYTES
VERSION = 3
ABSENT = (0, 0)  # Reserved in v3. Never expose a zero pulse as a measured row.
PRESETS_MM = (300, 500, 1000, 2000, 3000, 5000, None)
REJECTED = object()


def _valid_id(key):
    return type(key) is bytes and len(key) == 16 and key not in (bytes(16), b"\xff" * 16)


def select(data, identity, *, firmware_ids, verify=None):
    """Return seven slots, None for absence, or REJECTED to veto BIN.

    Only a missing file or a verified inventory without this lens proves absence.
    Each slot holds a (pulse, tolerance) pair or None for an absent preset.
    A qualified SD record replaces the entire BIN record for this identity.
    BIN and SD may share a key. Each inventory must be valid on its own.
    The caller must independently verify lens identity and session continuity.
    The verifier must authenticate the entire signed prefix under a trusted
    calibration policy. There is deliberately no built-in acceptance path.
    """
    if not _valid_id(identity):
        return REJECTED
    if data is None:
        return None
    if (type(data) is not bytes or not HEADER.size <= len(data) <= MAX_BYTES
            or not callable(verify)
            or type(firmware_ids) is not frozenset or len(firmware_ids) > MAX_LENSES
            or not all(map(_valid_id, firmware_ids))):
        return REJECTED
    magic, version, count, model, build, size = HEADER.unpack_from(data)
    if (magic, version, model, build) != (b"SNAP", VERSION, 122, 3101):
        return REJECTED
    if not 1 <= count <= MAX_LENSES:
        return REJECTED
    end = HEADER.size + count * RECORD.size
    if len(data) != size or size != end + CHECK.size + SIGNATURE_BYTES:
        return REJECTED
    if CHECK.unpack_from(data, end)[0] != crc32(data[:end]):
        return REJECTED
    signed = end + CHECK.size
    try:
        if verify(data[:signed], data[signed:]) is not True:
            return REJECTED
    except Exception:
        # A failed trust service must never leave the old table eligible.
        return REJECTED

    # Check membership before the first record can fail. A damaged sibling
    # must neither hide a later match nor veto BIN for an absent identity.
    records = tuple(RECORD.unpack_from(data, offset)
                    for offset in range(HEADER.size, end, RECORD.size))
    if not any(row[0] == identity for row in records):
        return None
    selected = REJECTED
    previous = bytes(16)
    for lens, *values in records:
        if lens <= previous or lens == b"\xff" * 16:
            return REJECTED
        previous = lens
        pairs = []
        intervals = []
        for pulse, tolerance in zip(values[::2], values[1::2], strict=True):
            if (pulse, tolerance) == ABSENT:
                pairs.append(None)
                continue
            low, high = pulse - tolerance, pulse + tolerance
            if low < 0 or high > 65535 or any(low <= b and a <= high for a, b in intervals):
                return REJECTED
            intervals.append((low, high))
            pairs.append((pulse, tolerance))
        if lens == identity:
            selected = tuple(pairs)
    return selected


def sd_profile(data, identity, *, firmware_ids, verify=None, minimum_mm=None):
    """Build a host profile keyed by the exact verified 16-byte identity.

    Use the same hex key for the host BIN fixture. The explicit minimum
    comes from the independent lens qualification, never from the file.
    Include every non-None result in the mount, even when it has no rows.
    """
    from snap_focus_calibration import Calibration, LensProfile

    if type(identity) is not bytes:
        raise ValueError("A binary lens identity is required for the host key")
    slots = select(data, identity, firmware_ids=firmware_ids, verify=verify)
    if slots is None:
        return None
    key = identity.hex()
    if slots is REJECTED:
        # mount_profile rejects any non-selectable source for this key
        # before it considers either BIN or a valid empty SD profile.
        return LensProfile(key, (), source="REJECTED_SD")
    rows = tuple(Calibration(key, mm, *pair)
                 for mm, pair in zip(PRESETS_MM, slots, strict=True) if pair is not None)
    return LensProfile(key, rows, minimum_mm, source="SD")
