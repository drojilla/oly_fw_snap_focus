"""Verify the saved Fn boundaries without vendor inputs or native execution."""

from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
DIGEST = "4be0daf0fcf6df5f8a696269f593510c90ed16fcf01ca7fb284d4c980a4e4a72"
EVENTS = {
    0x0200000B: (0x5C, "EV_PRESS_CUSTOM_KEY"),
    0x0201000B: (0x5D, "EV_RELEASE_CUSTOM_KEY"),
    0x02001209: (0x60, "EV_PRESS_CUSTOM2_KEY"),
    0x02011209: (0x61, "EV_RELEASE_CUSTOM2_KEY"),
}


class FnEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = (HERE / "evidence.json").read_bytes()
        if sha256(data).hexdigest() != DIGEST:
            raise ValueError("Unexpected Fn report")
        cls.report = json.loads(data)

    def test_identity_and_boundaries(self):
        manifest = json.loads((HERE.parent / "firmware-decode-manifest.json").read_bytes())
        engine = json.loads((HERE.parent / "penf-build-verified.json").read_bytes())
        self.assertTrue((HERE / "probe.py").is_file())
        self.assertEqual(self.report["firmware_sha256"], manifest["blocks"][0]["decoded_sha256"])
        self.assertEqual(self.report["engine_sha256"], engine["sha256"]["toolchains/mn103-gnu-build/penf-mn103"])
        self.assertEqual(self.report["cpu_base"], "0x60021020")
        self.assertIs(self.report["photo_consumer_verified"], False)
        windows = self.report["windows"]
        self.assertEqual(len(windows), 70)
        for row in windows:
            self.assertLess(int(row["start"], 16), int(row["end"], 16))
            self.assertRegex(row["sha256"], r"^[0-9a-f]{64}$")
        for group in ("snapshots", "delivery", "forwarding"):
            for row in self.report[group]:
                self.assertRegex(row["inputs_sha256"], r"^[0-9a-f]{64}$")

    def test_both_polarities_and_repeated_samples(self):
        sources = {
            (1, 2): ("CUSTOM_KEY", 0, 0x0200000B, (0x601C3710, 0x601C3780)),
            (7, 14): ("CUSTOM_KEY", 1, 0x0200000B, (0x601C3DEC, 0x601C3DEC)),
            (1, 1): ("CUSTOM2_KEY", 0, 0x02001209, (0x601C3708, 0x601C3778)),
        }
        remaining = set(product((0, 1), sources, (0, 1), (False, True)))
        for row in self.report["snapshots"]:
            source = row["group"], row["index"]
            variant, up, repeated = row["variant"], row["release"], row["repeated"]
            remaining.remove((variant, source, up, repeated))
            name, active, press, descriptors = sources[source]
            self.assertEqual((row["key"], row["active"], row["descriptor"]),
                             (name, active, hex(descriptors[variant])))
            raw = press + 0x10000 * up
            self.assertEqual((row["raw"], row["logical"]),
                             (None, None) if repeated else (raw, EVENTS[raw][0]))
        self.assertFalse(remaining)

    def test_delivery_stops(self):
        stops = {(0, 0): "0x6019a2f0", (119, 1): "0x602edee8", (119, 0): "0x6003921e"}
        remaining = set(product(EVENTS, stops))
        for row in self.report["delivery"]:
            guards = row["gate"], row["filter_enabled"]
            remaining.remove((int(row["raw"], 16), guards))
            self.assertEqual(row["stop"], stops[guards])
            if guards == (119, 0):
                self.assertEqual((row["queue"], row["size"], row["payload_event"]), (6, 12, row["raw"]))
            else:
                self.assertNotIn("queue", row)
        self.assertFalse(remaining)

    def test_callback_arguments_and_null_control(self):
        api = self.report["registration"]
        self.assertRegex(api["inputs_sha256"], r"^[0-9a-f]{64}$")
        self.assertEqual((api["entry_stop"], api["setter_stop"]), ("0x606f6102", "0x606bd5d9"))
        self.assertEqual((api["command"], api["context"], api["callback"]), (35, 0, "0x606fb36d"))
        remaining = set(product(EVENTS, (False, True)))
        for row in self.report["forwarding"]:
            raw = int(row["raw"], 16)
            remaining.remove((raw, row["registered"]))
            self.assertEqual((int(row["logical"], 16), row["name"]), EVENTS[raw])
            if row["registered"]:
                self.assertEqual((row["queued"], row["producer_stop"], row["stop"]),
                                 (1, "0x606b4fdc", "0x606b9403"))
                self.assertEqual((row["command"], row["status"], row["target"]),
                                 (35, row["logical"], api["callback"]))
            else:
                self.assertEqual((row["queued"], row["stop"]), (0, "0x606bb639"))
                self.assertNotIn("target", row)
        self.assertFalse(remaining)


if __name__ == "__main__":
    unittest.main()
