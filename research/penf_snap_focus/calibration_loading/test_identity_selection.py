"""Close the identity reconciliation loop end to end (MODELLED, offline).

Each lens reports its identity through the diagnostic ``lens data lens 001``
(LENS_INFO_CHARACTER): a numeric ``reference`` and six ``id`` bytes. This test
starts from exactly those CHARACTER fields, derives the 16-byte Snap key with
``lens_identity.sd_identity`` and proves the derived key selects that lens's own
calibration rows out of the BIN that ``measured_bin_calibration.build_profiles``
encodes, and nothing else.

Nothing here is a physical or native check: it exercises the host-only Python
derivation and the host wire format. The CHARACTER field values below are the
real reads recorded in ``lens_identity`` (Lumix 14 mm II, 2026-12-28; Olympus
17 mm f/1.8, 2026-12-29); the serial numbers are unit-specific and omitted.
"""

from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from calibration_loading import lens_identity, make_sd_profile as sd
import measured_bin_calibration as measured

# Fields exactly as `lens data lens 001` returns them: (reference, six id bytes).
# These are the inputs to the reconciliation, kept separate from lens_identity's
# own stored dicts so the test derives the key rather than importing the answer.
LUMIX_CHARACTER = (24100, bytes((2, 0, 10, 10, 0, 12)))
OLYMPUS_CHARACTER = (34100, bytes((0, 0, 16, 10, 0, 0)))


def slots_of(profile):
    """The seven preset slots a record of ``profile`` encodes, as ``select`` returns them.

    One entry per ``calibration_file.PRESETS_MM`` slot: ``(pulse, tolerance)`` for a
    calibrated preset, ``None`` for an absent one.
    """
    by_mm = {row.preset_mm: (row.nominal_pulse, row.observed_deviation)
             for row in profile.rows}
    return tuple(by_mm.get(mm) for mm in sd.wire.PRESETS_MM)


class IdentitySelection(unittest.TestCase):
    """Derive each key from CHARACTER fields and select the matching BIN rows."""

    @classmethod
    def setUpClass(cls):
        # Both measured profiles in one BIN envelope, keyed by the real identities.
        cls.profiles = measured.build_profiles()
        cls.by_id = {profile.lens_id: profile for profile in cls.profiles}
        cls.data, _ = sd.encode(cls.profiles, synthetic=True)
        # The mount validates the BIN inventory with the firmware's known keys.
        cls.lumix = lens_identity.lumix_14mm_key()
        cls.olympus = lens_identity.olympus_17mm_key()
        cls.firmware_ids = frozenset({cls.lumix, cls.olympus})

    def test_character_fields_derive_the_reconciled_keys(self):
        # Starting point of the loop: the raw CHARACTER fields reproduce exactly
        # the 16-byte keys lens_identity publishes, with no other input.
        self.assertEqual(lens_identity.sd_identity(*LUMIX_CHARACTER), self.lumix)
        self.assertEqual(lens_identity.sd_identity(*OLYMPUS_CHARACTER), self.olympus)
        # Distinct keys, both present as record keys in the encoded BIN.
        self.assertNotEqual(self.lumix, self.olympus)
        self.assertEqual(set(self.by_id), {self.lumix.hex(), self.olympus.hex()})

    def test_each_derived_key_selects_its_own_rows_not_the_others(self):
        for character, key_fn in ((LUMIX_CHARACTER, lens_identity.lumix_14mm_key),
                                  (OLYMPUS_CHARACTER, lens_identity.olympus_17mm_key)):
            with self.subTest(reference=character[0]):
                key = lens_identity.sd_identity(*character)
                self.assertEqual(key, key_fn())
                own = self.by_id[key.hex()]
                other = next(p for p in self.profiles if p.lens_id != key.hex())

                # select() returns this lens's seven slots, not the other lens's.
                slots = sd.wire.select(self.data, key, firmware_ids=self.firmware_ids)
                self.assertEqual(slots, slots_of(own))
                self.assertNotEqual(slots, slots_of(other))

                # Closing the loop: the rows rebuilt from the selection are exactly
                # this lens's measured calibration rows, and only those.
                profile = sd.wire.sd_profile(self.data, key, firmware_ids=self.firmware_ids)
                self.assertEqual(profile.rows, own.rows)
                self.assertNotEqual(profile.rows, other.rows)

    def test_foreign_identity_selects_nothing_and_leaves_bin_eligible(self):
        # A valid 16-byte identity that is neither real key and not a reserved
        # (all-zero / all-ones) value. sd_identity rejects reserved values, so a
        # key it returns is guaranteed non-reserved.
        foreign = lens_identity.sd_identity(9999, bytes((1, 2, 3, 4, 5, 6)))
        self.assertNotIn(foreign, (self.lumix, self.olympus))

        # select()'s documented semantics: seven slots on a match, None to ignore
        # the file (an absent identity leaves BIN eligible), REJECTED to veto BIN.
        # A foreign identity is absent from the record directory, so select()
        # returns None: the SD file is ignored and BIN fallback stays eligible
        # (it is NOT REJECTED -- only a malformed matching row vetoes BIN).
        self.assertIsNone(sd.wire.select(self.data, foreign, firmware_ids=self.firmware_ids))

        # The None is specific to the absent identity: a real key still matches
        # on the very same well-framed file.
        self.assertIsNotNone(sd.wire.select(self.data, self.lumix, firmware_ids=self.firmware_ids))


if __name__ == "__main__":
    unittest.main()
