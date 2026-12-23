"""Host-only proposal for PEN-F 3101. No filesystem, camera or firmware binding."""

from struct import Struct
from zlib import crc32

from snap_focus_calibration import Calibration, LensProfile, valid_pulse_window

HEADER = Struct("<4sBBHHH")
RECORD = Struct("<16s14H")
CHECK = Struct("<I")
MAX_LENSES = 4
MAX_BYTES = HEADER.size + RECORD.size * MAX_LENSES + CHECK.size
VERSION = 4  # Snap v1. Earlier experimental layouts used wire versions 1 to 3.
ABSENT = (0, 0)
PRESETS_MM = (300, 500, 1000, 2000, 3000, 5000, None)
REJECTED = object()


def _valid_id(key):
    return type(key) is bytes and len(key) == 16 and key not in (bytes(16), b"\xff" * 16)


def select(data, identity, *, firmware_ids):
    """Return seven slots, None to ignore the file, or REJECTED to veto BIN.

    Validate the mount and BIN inventory even without a card file. A bad
    file or an absent identity leaves BIN eligible. Only a malformed row
    in the matching record of a well-framed file can veto that fallback.
    The CRC detects accidental corruption only. Lens identity and session
    continuity require independent evidence.
    """
    if (not _valid_id(identity) or type(firmware_ids) is not frozenset
            or len(firmware_ids) > MAX_LENSES or not all(map(_valid_id, firmware_ids))):
        return REJECTED
    if type(data) is not bytes or not HEADER.size <= len(data) <= MAX_BYTES:
        return None
    magic, version, count, model, build, size = HEADER.unpack_from(data)
    if (magic, version, model, build) != (b"SNAP", VERSION, 122, 3101):
        return None
    if not 1 <= count <= MAX_LENSES:
        return None
    end = HEADER.size + count * RECORD.size
    if len(data) != size or size != end + CHECK.size:
        return None
    if CHECK.unpack_from(data, end)[0] != crc32(data[:end]):
        return None

    # Finish checking the entire identity directory before judging any row.
    # A duplicate or unsorted suffix can invalidate even an earlier match.
    selected = None
    previous = bytes(16)
    for lens, *values in RECORD.iter_unpack(data[HEADER.size:end]):
        if not _valid_id(lens) or lens <= previous:
            return None
        previous = lens
        if lens == identity:
            selected = values
    if selected is None:
        return None

    pairs = []
    # Distances are unique by slot. Overlap between different presets
    # is valid because only the selected preset constrains a fresh reply.
    for pulse, tolerance in zip(selected[::2], selected[1::2], strict=True):
        if (pulse, tolerance) == ABSENT:
            pairs.append(None)
            continue
        if not valid_pulse_window(pulse, tolerance):
            return REJECTED
        pairs.append((pulse, tolerance))
    return tuple(pairs)


def sd_profile(data, identity, *, firmware_ids, minimum_mm=None):
    """Build a host profile keyed by the exact verified 16-byte identity.

    Use the same hex key for the host BIN fixture. The explicit minimum
    comes from the independent lens qualification, never from the file.
    Include every non-None result in the mount, even when it has no rows.
    """
    if type(identity) is not bytes:
        raise ValueError("A binary lens identity is required for the host key")
    slots = select(data, identity, firmware_ids=firmware_ids)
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
