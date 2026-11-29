from hashlib import sha256
import unittest

from check_focus_landmarks import BASE, check, verify_preimages


class StockPreimageTests(unittest.TestCase):
    def setUp(self):
        self.image = b"prefix-window-suffix"
        self.window = dict(
            name="synthetic window", start=hex(BASE + 7), end=hex(BASE + 13),
            sha256=sha256(b"window").hexdigest(),
        )

    def test_rejects_changed_window_bytes(self):
        verify_preimages(self.image, [self.window])
        with self.assertRaisesRegex(ValueError, "Unexpected preimage"):
            verify_preimages(b"prefix-wind0w-suffix", [self.window])

    def test_rejects_invalid_ranges_and_wrong_main_image(self):
        for start, end in ((BASE - 1, BASE + 13), (BASE, BASE), (BASE, BASE + 100)):
            with self.subTest(start=start, end=end), self.assertRaisesRegex(ValueError, "range"):
                verify_preimages(self.image, [dict(self.window, start=hex(start), end=hex(end))])
        with self.assertRaisesRegex(ValueError, "exact PEN-F 3101"):
            check(self.image)
