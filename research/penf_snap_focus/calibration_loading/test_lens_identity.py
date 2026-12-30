import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from calibration_loading import calibration_file as wire
from calibration_loading import lens_identity as li


class SdIdentity(unittest.TestCase):
    def test_width_and_layout(self):
        key = li.sd_identity(24100, bytes((2, 0, 10, 10, 0, 12)))
        self.assertEqual(len(key), wire.RECORD.size - 14 * 2)
        self.assertEqual(key.hex(), "00005e2402000a0a000c000000000000")

    def test_reference_is_big_endian_prefix(self):
        self.assertEqual(li.sd_identity(1, bytes(6))[:4], b"\x00\x00\x00\x01")

    def test_lumix_key_matches_the_character_read(self):
        self.assertEqual(li.lumix_14mm_key(),
                         li.sd_identity(24100, bytes((2, 0, 10, 10, 0, 12))))

    def test_olympus_17mm_key_matches_the_character_read(self):
        self.assertEqual(li.olympus_17mm_key(), li.sd_identity(34100, bytes((0, 0, 16, 10, 0, 0))))
        self.assertEqual(li.olympus_17mm_key().hex(), "000085340000100a0000000000000000")

    def test_olympus_25mm_key_matches_the_character_read(self):
        self.assertEqual(li.olympus_25mm_key(), li.sd_identity(6034100, bytes((0, 0, 22, 10, 0, 0))))
        self.assertEqual(li.olympus_25mm_key().hex(), "005c12b40000160a0000000000000000")

    def test_olympus_45mm_key_matches_the_character_read(self):
        self.assertEqual(li.olympus_45mm_key(), li.sd_identity(34100, bytes((0, 0, 11, 10, 0, 0))))
        self.assertEqual(li.olympus_45mm_key().hex(), "0000853400000b0a0000000000000000")

    def test_the_two_lenses_have_distinct_keys(self):
        self.assertNotEqual(li.lumix_14mm_key(), li.olympus_17mm_key())
        self.assertTrue(wire._valid_id(li.olympus_17mm_key()))

    def test_all_four_lenses_have_distinct_valid_keys(self):
        keys = [li.lumix_14mm_key(), li.olympus_17mm_key(),
                li.olympus_25mm_key(), li.olympus_45mm_key()]
        self.assertEqual(len(set(keys)), 4)
        for key in keys:
            self.assertTrue(wire._valid_id(key))

    def test_shared_reference_is_disambiguated_by_id(self):
        self.assertEqual(li.OLYMPUS_17MM_F1_8["reference"],
                         li.OLYMPUS_45MM_F1_8["reference"])
        self.assertNotEqual(li.olympus_17mm_key(), li.olympus_45mm_key())

    def test_key_is_a_valid_non_reserved_identity(self):
        self.assertTrue(wire._valid_id(li.lumix_14mm_key()))

    def test_distinct_models_get_distinct_keys(self):
        self.assertNotEqual(li.sd_identity(24100, bytes((2, 0, 10, 10, 0, 12))),
                            li.sd_identity(24100, bytes((2, 0, 10, 10, 0, 13))))

    def test_rejects_wrong_id_length(self):
        for bad in (b"", bytes(5), bytes(7)):
            with self.assertRaises(ValueError):
                li.sd_identity(24100, bad)

    def test_rejects_out_of_range_reference(self):
        for bad in (-1, 0x1_0000_0000):
            with self.assertRaises(ValueError):
                li.sd_identity(bad, bytes((2, 0, 10, 10, 0, 12)))

    def test_serial_number_is_not_stored(self):
        for fields in (li.LUMIX_14MM_F2_5_II, li.OLYMPUS_17MM_F1_8,
                       li.OLYMPUS_25MM_F1_8, li.OLYMPUS_45MM_F1_8):
            self.assertNotIn("serial", {key.lower() for key in fields})


if __name__ == "__main__":
    unittest.main()
