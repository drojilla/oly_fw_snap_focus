from dataclasses import replace
import unittest

from snap_focus_calibration import Observation, qualify


class CalibrationTests(unittest.TestCase):
    def setUp(self):
        self.samples = [
            Observation("fixture", 1500, direction, pulse, True)
            for direction, pulse in (("near", 98), ("near", 100),
                                     ("far", 100), ("far", 102))
        ]

    def qualify(self, samples, preset=1500, limit=2):
        return qualify(samples, "fixture", preset, repeats_per_direction=2,
                       max_pulse_deviation=limit)

    def test_accepts_bidirectional_samples(self):
        result = self.qualify(self.samples)
        self.assertEqual((100, 2), (result.nominal_pulse, result.observed_deviation))

    def test_missing_lens_and_numeric_aliases_cannot_qualify(self):
        for identity in ("", "  ", None, True, 17):
            samples = [replace(s, lens_id=identity) for s in self.samples]
            with self.subTest(identity=identity), self.assertRaisesRegex(ValueError, "identity"):
                qualify(samples, identity, 1500, repeats_per_direction=2, max_pulse_deviation=2)
        with self.assertRaisesRegex(ValueError, "preset"):
            self.qualify(self.samples, preset=1500.0)
        with self.assertRaisesRegex(ValueError, "preset"):
            self.qualify(self.samples[:3] + [replace(self.samples[3], preset_mm=1500.0)])

    def test_does_not_borrow_samples_from_another_lens(self):
        with self.assertRaisesRegex(ValueError, "Insufficient"):
            self.qualify(self.samples[:3] + [replace(self.samples[3], lens_id="other")])

    def test_rejects_excess_deviation(self):
        with self.assertRaisesRegex(ValueError, "deviation"):
            self.qualify(self.samples, limit=1)

    def test_invalid_criteria_cannot_bypass_repeats_or_deviation(self):
        for invalid in (float("nan"), float("inf"), True, 2.0, "2", None, -1):
            with self.subTest(repeats=invalid), self.assertRaisesRegex(ValueError, "criteria"):
                qualify(self.samples[:2], "fixture", 1500, repeats_per_direction=invalid,
                        max_pulse_deviation=2)
            with self.subTest(limit=invalid), self.assertRaisesRegex(ValueError, "criteria"):
                self.qualify(self.samples, limit=invalid)

    def test_rejects_optical_failure(self):
        with self.assertRaisesRegex(ValueError, "optical"):
            self.qualify(self.samples[:3] + [
                replace(self.samples[3], optically_verified=False)])

    def test_infinity_requires_distinct_samples(self):
        with self.assertRaisesRegex(ValueError, "Insufficient"):
            self.qualify(self.samples, preset=None)
        result = self.qualify([replace(sample, preset_mm=None) for sample in self.samples],
                              preset=None)
        self.assertIsNone(result.preset_mm)

    def test_rejects_pulses_outside_the_firmware_field(self):
        for pulse in (-1, 65536, 100.0, True):
            with self.subTest(pulse=pulse), self.assertRaisesRegex(ValueError, "16-bit"):
                self.qualify(self.samples[:3] + [replace(self.samples[3], pulse=pulse)])


if __name__ == "__main__":
    unittest.main()
