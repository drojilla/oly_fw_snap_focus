"""Check the saved 3101 observations and early virtual revocation offline."""

from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from lab_paths import add_inputs

add_inputs()
from controls import CHANGES, KEYS
from protocol import Op
from workflow import acknowledge, fixture, query, tap

RAW = (HERE / "evidence.json").read_bytes()
DATA = json.loads(RAW)
AFL, AEL, CTRL = "0x60737115", "0x60737728", "0x607383c7"


def records(item):
    if isinstance(item, list):
        for value in item:
            yield from records(value)
    if isinstance(item, dict):
        if "instructions" in item:
            yield item
        for value in item.values():
            yield from records(value)


class CoexistenceTests(unittest.TestCase):
    def test_scope_and_integrity(self):
        self.assertEqual(sha256(RAW).hexdigest(),
                         "2d1930b59e32294d9a2897b00d352ae906846172870e26e8634eca44e41a6d24")
        self.assertEqual(DATA["firmware_sha256"],
                         "a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4")
        self.assertEqual(DATA["engine_sha256"],
                         "12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267")
        self.assertEqual(len({w["name"] for w in DATA["windows"]}), 118)
        self.assertEqual(len(list(records(DATA))), 218)
        for w in DATA["windows"]:
            self.assertLess(int(w["start"], 16), int(w["end"], 16))
            self.assertRegex(w["sha256"], "^[a-f0-9]{64}$")
        for r in records(DATA):
            self.assertRegex(r["inputs_sha256"], "^[a-f0-9]{64}$")
            self.assertGreater(r["instructions"], 0)
            self.assertLess(r["instructions"], 10_000_000)

    def test_application_records_and_forwarding(self):
        rows = {r["logical"]: r for r in DATA["application"]}
        self.assertEqual(len(rows), 15)
        self.assertEqual({r["boundary"] for r in rows.values()}, {"0x60bb8e2d"})
        for key, event in (("1ST_RELEASE", "0x1000002"), ("2ND_RELEASE", "0x1000004")):
            self.assertEqual(rows[hex(KEYS[key][1])]["event"], event)
        for logical, key in ((0x5C, 0x2E), (0x60, 0x32), (0x50, 0x22), (0x80, 0x4E), (0x94, 0x5A)):
            r = rows[hex(logical)]
            self.assertEqual((r["event"], r["payload"]), ("0x100006f", hex(0x1000000 + key)))
            self.assertEqual((r["forward"]["event"], r["forward"]["payload"]),
                             ("0x100002e", r["payload"]))
        self.assertEqual(rows["0x68"]["event"], "0x1000036")
        self.assertNotIn("forward", rows["0x68"])
        dial = rows[hex(CHANGES["MODE_DIAL"][1])]
        self.assertEqual((dial["event"], dial["forward"]["event"]), ("0x1010000", "0x900001e"))
        self.assertEqual((dial["forward"]["pending"], dial["forward"]["changed"]), (1, 1))
        for index, key in enumerate(("MAIN_DIAL", "SUB_DIAL")):
            r = rows[hex(CHANGES[key][1])]
            self.assertEqual((r["jog"]["boundary"], r["jog"]["argument"]), ("0x606f64c2", index))

    def test_selected_shutter_paths(self):
        half, full = DATA["shutter"][:4], DATA["shutter"][4:]
        self.assertEqual([r["state"] for r in half if r["boundary"] == "0x60bab501"],
                         [0x5A05, 0x5A07])
        self.assertEqual({(r["handler"], r["key_check"]) for r in full},
                         set(product(("0x60ba4d2a", "0x60ba4d3b"), range(2))))
        for r in full:
            self.assertEqual((r["event"], r["boundary"], r["take_picture"]),
                             ("0x1000004", CTRL, 1 - r["key_check"]))
        prep = [r for r in DATA["precedence"] if "take_ready" in r]
        self.assertEqual([(r["full"], r["state"], r["requested_state"]) for r in prep],
                         [(False, 2, 6), (True, 6, 1)])
        for r in prep:
            self.assertEqual(r["take_ready"]["boundary"], "0x6079d78c")

    def test_shooting_request_types(self):
        expected = {AEL: ("0x4028", "0x60808aa8"), AFL: ("0x4029", "0x60808e17"),
                    CTRL: ("0x4039", "0x607e99f6")}
        rows = DATA["messages"]
        self.assertEqual({(r["service"], r["argument"]) for r in rows}, set(product(expected, (0, 1))))
        for row in rows:
            self.assertEqual((row["kind"], row["match"]["boundary"]), expected[row["service"]])

    def test_assignment_including_manual_focus(self):
        keys = DATA["schema"]["ael_afl"]
        self.assertEqual(keys, [47, 48, 49, 56, 571, 573])
        rows = DATA["assignments"]
        self.assertEqual({(r["setting"], r["mode"], r["lock"]) for r in rows},
                         {(k, m, l) for k in keys for m in range(3) for l in range(3 + (m == 2))})
        for row in rows:
            self.assertEqual(row["boundary"], AFL if row["lock"] in (2, 3) else AEL)
        self.assertEqual({r["setting"] for r in DATA["hypothetical"]}, {50, 51, 52, 53})
        self.assertEqual({r["boundary"] for r in DATA["hypothetical"]}, {AFL})
        self.assertEqual([r["action"] for r in DATA["override"]], [33] * 4)

    def test_start_focus_and_record_gates(self):
        for movie in (False, True):
            rows = [r for r in DATA["notify"] if r["movie"] == movie]
            self.assertEqual(len(rows), 12)
            self.assertEqual({(r["mode"], r["saf_mf"], r["lock"]) for r in rows if r["allocation"]},
                             {(m, extra, l) for m, extra in ((0, 0), (0, 1), (2, 0)) for l in (0, 1)})
            for r in rows:
                skip = "0x6082db2a" if movie else "0x6081553a"
                self.assertEqual(r["boundary"], "0x60950a6e" if r["allocation"] else skip)
        self.assertEqual(len(DATA["movie_gate"]), 12)
        for r in DATA["movie_gate"]:
            passed = r["bracket"] == 0 and (r["mode"] == 1 or r["priority"] == 1)
            self.assertEqual(r["boundary"], "0x6082db2d" if passed else "0x6082d832")

    def test_myset_and_play_order(self):
        self.assertEqual(len(DATA["takeover"]), 20)
        for r in DATA["takeover"]:
            if r["release"] or r["flag"]:
                expected = (CTRL, 1, 0) if r["release"] else (AFL, 0, 1)
                self.assertEqual((r["boundary"], r["argument"], r["d1"]), expected)
            else:
                expected = ("0x607356c0", r["myset"] + 12) if r["myset"] else ("0x60ba0bb8", 24)
                self.assertEqual((r["boundary"], r["argument"]), expected)

    def test_bank_markers_and_commit(self):
        keys = [r["key"] for r in DATA["filters"]]
        self.assertEqual(keys, DATA["publication"]["changed"])
        self.assertEqual(keys, sorted(set(keys)))
        excluded = {81, 599, 1244}
        for r in DATA["filters"]:
            self.assertEqual(r["part0"] + r["part1"], 0 if r["key"] in excluded else 54)
        self.assertEqual({(r["route"], r["number"]) for r in DATA["banks"]},
                         set(product(("dial", "shortcut", "temporary"), range(1, 5))))
        for r in DATA["banks"]:
            temporary = r["route"] == "temporary"
            bank = r["number"] + (0 if temporary else 4)
            self.assertEqual(r["bank"], bank)
            self.assertEqual(r["boundary"], "0x602be6f4" if temporary else "0x602f0a2c")
            self.assertEqual(r["active"], [(bank + 1) * 65536 + k for k in keys])
            self.assertEqual(r["live"], [0xA5A5A5A5 if temporary or k in excluded else v
                                         for k, v in zip(keys, r["active"], strict=True)])
        self.assertEqual([(r["bank"], r["mode"]) for r in DATA["ordinary"]],
                         [(0, 3), (0, 4), (0, 5), (0, 6)])
        for r in DATA["selection"]:
            index = (0, 2, 1)[r["mode"]]
            self.assertEqual([(w["source"], w["destination"]) for w in r["writes"]],
                             [(66 + index, 65), (1153 + index, 1152)])

    def test_video_display_play_and_power(self):
        rows = DATA["transitions"]
        self.assertEqual([r["boundary"] for r in rows[:3]], ["0x606f6338", "0x606f63f4", AFL])
        self.assertEqual(rows[2]["argument"], 0)
        self.assertEqual([r["composite"] for r in rows if r["boundary"] == "0x60bab586"], [5])
        self.assertEqual([(r["old"], r["requested"]) for r in rows if "old" in r],
                         [(1, 4), (4, 1), (1, 8), (8, 1)])
        self.assertEqual((rows[-1]["boundary"], rows[-1]["requested"]), ("0x60ba0bb8", 19))
        for r in DATA["lens_power"]:
            self.assertEqual(r["option"], 0xFFFFFFFF if r["reset"] else 0)
            self.assertEqual(r["boundary"], "0x60182592" if r["command"] == 3 else "0x6015c224")

    def ready_body(self):
        body = fixture(False, mode="S-AF")
        tap(body, "CUSTOM_KEY")
        acknowledge(body, 0, False)
        body.observe(Op.STOP, value=1)
        query(body)
        self.assertEqual((body.status, body.mode), ("ready", "MF"))
        return body

    def test_unqualified_shutter_withdraws_ready(self):
        for key in ("1ST_RELEASE", "2ND_RELEASE"):
            with self.subTest(key=key):
                body = self.ready_body()
                old = dict(attempt=body.trace.oracle.attempt, query=body.trace.oracle.activation)
                down = body.key_clock + 1
                for up in (0, 1):
                    self.assertFalse(body.route(KEYS[key][0] + (up << 16),
                                                sequence=down + up, generation=down))
                    self.assertEqual(body.status, "unavailable")
                    self.assertFalse(body.active)
                body.observe(Op.CALLBACK, **old)
                self.assertEqual(body.status, "unavailable")

    def test_virtual_dial_gap(self):
        # Only a synthetic focus-neutral shutter leaves the dial as the first interruption.
        body = self.ready_body()
        for key in ("1ST_RELEASE", "2ND_RELEASE"):
            down = body.key_clock + 1
            for up in (0, 1):
                self.assertFalse(body.route(KEYS[key][0] + (up << 16), focus_neutral=True,
                                            sequence=down + up, generation=down))
                self.assertEqual(body.status, "ready")
        old = dict(attempt=body.trace.oracle.attempt, query=body.trace.oracle.activation)
        self.assertFalse(body.route(CHANGES["MODE_DIAL"][0], sequence=body.key_clock + 1))
        self.assertEqual((body.status, body.mode, body.bank), ("off", "S-AF", None))
        self.assertFalse(body.active or body.trace.oracle.clear)
        body.observe(Op.CALLBACK, **old)
        self.assertEqual(body.status, "off")
        body.change_mode("C-AF", bank="C1")
        self.assertEqual((body.status, body.mode, body.bank), ("off", "C-AF", "C1"))
        body.observe(Op.CALLBACK, **old)
        self.assertEqual((body.status, body.mode, body.bank), ("off", "C-AF", "C1"))


if __name__ == "__main__":
    unittest.main()
