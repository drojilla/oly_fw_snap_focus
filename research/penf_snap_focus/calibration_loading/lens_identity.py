"""Real PEN-F E122 3101 lens identity and the 16-byte Snap key derived from it.

Static analysis in ../LUMIX-STOCK-PATHS.md#identity-and-the-panasonic-branch shows
the stock firmware parses a mounted lens into three identity fields: a two- or
four-byte reference, six ID bytes (the first four index the maker table at
0x601b1b78 and byte 0 selects the Panasonic branch at 0x60163a11) and a 32-byte
name. The diagnostic ``lens data lens 001`` (LENS_INFO_CHARACTER) returns exactly
these fields; they were read on the owner's Lumix 14 mm II (2026-12-28), Olympus
17 mm f/1.8 (2026-12-29) and Olympus 25 mm / 45 mm f/1.8 (2026-12-30).

Snap v1 keys calibration rows by an exact 16-byte identity (calibration_file.RECORD
is ``<16s14H>``). That width is this file format's own container, not a stock
constant, so it is filled from the real firmware fields by a fixed convention:

    reference (4 bytes, big-endian) + six ID bytes + six zero bytes

Every non-pad byte is model-level identity read at mount; the unit-specific serial
number is never stored. The reference is included, not only the ID bytes, because
LUMIX-STOCK-PATHS.md reports no unique H-H014A ID and no prefix split between
products was found, so the six ID bytes may not distinguish two Panasonic models
on their own; the reference (0x5e24 here) disambiguates them. The converse also
holds: the Olympus 17 mm and 45 mm both report reference 34100 and are told apart
only by ID byte 2 (0x10 vs 0x0b), so neither field is unique across models on its
own. The key carries both, so every read lens so far maps to a distinct key.

Two parts of this layout are this file format's convention, correct only if the
Snap mount path derives its 16 bytes the same way: the big-endian reference order
(the MN10300 is little-endian) and the zero padding. The mount code is not written
yet; it must match this derivation.
"""

from struct import pack

ID_BYTES = 6
KEY_BYTES = 16
_PAD = KEY_BYTES - 4 - ID_BYTES


def sd_identity(reference, id_bytes):
    """The 16-byte Snap SD/BIN key for a lens with this reference and ID.

    ``reference`` is the ``ref`` field and ``id_bytes`` the six ``id`` bytes of
    ``lens data lens 001``. The result is the exact key a record is stored under
    and the mount path compares, so it never changes for a given lens model.
    """
    if type(reference) is not int or not 0 <= reference <= 0xFFFFFFFF:
        raise ValueError("Lens reference must be an unsigned 32-bit integer")
    if type(id_bytes) is not bytes or len(id_bytes) != ID_BYTES:
        raise ValueError("Lens ID must be exactly six bytes")
    key = pack(">I", reference) + id_bytes + bytes(_PAD)
    if key in (bytes(KEY_BYTES), b"\xff" * KEY_BYTES):
        raise ValueError("Degenerate all-zero or all-ones identity")
    return key


# Both lenses were read by `lens data lens 001` on the owner's PEN-F 3101. The
# serial numbers are unit-specific and deliberately omitted. Byte 0 of the ID is
# the maker prefix: 0x02 is the Panasonic branch, 0x00 the Olympus branch.
LUMIX_14MM_F2_5_II = {
    "name": "LUMIX G 14/F2.5 II",
    "reference": 24100,
    "id_bytes": bytes((2, 0, 10, 10, 0, 12)),
    "firmware_version": 1120,
}

OLYMPUS_17MM_F1_8 = {
    "name": "OLYMPUS M.17mm F1.8",
    "reference": 34100,
    "id_bytes": bytes((0, 0, 16, 10, 0, 0)),
    "firmware_version": 1100,
}

OLYMPUS_25MM_F1_8 = {
    "name": "OLYMPUS M.25mm F1.8",
    "reference": 6034100,
    "id_bytes": bytes((0, 0, 22, 10, 0, 0)),
    "firmware_version": 1101,
}

OLYMPUS_45MM_F1_8 = {
    "name": "OLYMPUS M.45mm F1.8",
    "reference": 34100,
    "id_bytes": bytes((0, 0, 11, 10, 0, 0)),
    "firmware_version": 1201,
}


def _key(fields):
    return sd_identity(fields["reference"], fields["id_bytes"])


def lumix_14mm_key():
    """The reconciled 16-byte identity of the Lumix 14 mm II, from real fields."""
    return _key(LUMIX_14MM_F2_5_II)


def olympus_17mm_key():
    """The reconciled 16-byte identity of the Olympus 17 mm f/1.8, from real fields."""
    return _key(OLYMPUS_17MM_F1_8)


def olympus_25mm_key():
    """The reconciled 16-byte identity of the Olympus 25 mm f/1.8, from real fields."""
    return _key(OLYMPUS_25MM_F1_8)


def olympus_45mm_key():
    """The reconciled 16-byte identity of the Olympus 45 mm f/1.8, from real fields."""
    return _key(OLYMPUS_45MM_F1_8)
