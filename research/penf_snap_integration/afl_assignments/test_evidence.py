"""Input-free checks on saved PEN-F 3101 lock and menu observations."""

from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from afl_assignments import languages

RAW = (HERE / "evidence.json").read_bytes()
DATA = json.loads(RAW)
KEYS = {int(row["callback"]["logical"], 16): row for row in DATA["assignments"]}
LANGS = DATA["languages"]["rows"]


def observations(value):
    if isinstance(value, dict):
        if "instructions" in value:
            yield value
        for item in value.values():
            yield from observations(item)
    elif isinstance(value, list):
        for item in value:
            yield from observations(item)


class EvidenceTests(unittest.TestCase):
    def test_second_key_shares_the_hold_slot_but_reads_the_getter(self):
        raw = (HERE / "two_keys.json").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(),
                         "3a63ee8c72ff01a3fc68c2a5d90daabc7ccca8100cf32bfe51a612911a8ab14c")
        report = json.loads(raw)
        for key in ("firmware_sha256", "engine_sha256"):
            self.assertEqual(report[key], DATA[key])
        self.assertEqual(report["manifests_sha256"], {
            name: sha256((HERE / name).read_bytes()).hexdigest()
            for name in ("evidence.json", "sleep.json")})
        self.assertEqual(report["keys"], [KEYS[k]["callback"] for k in (0xFC, 0x5C)])
        self.assertEqual((report["hold"]["request"], report["hold"]["slot"]), ("AEL1", 1))
        self.assertEqual(report["control_release"]["request"], "AEL0")
        self.assertEqual([(case["toggle"]["action"], case["flags"]) for case in report["cases"]],
                         [(7, 0), (7, 0x4000), (8, 0), (8, 0x4000)])
        for case in report["cases"]:
            level = int(bool(case["flags"] & 0x4000))
            self.assertEqual(case["getter"]["value"], level)
            self.assertEqual(case["toggle"]["latched"], level)
            self.assertEqual(case["toggle"]["request"], ("AEL1", "AEL0")[level])
            self.assertIsNone(case["toggle"]["slot"])
            for name in ("hold_release", "toggle_release"):
                self.assertEqual(case[name]["boundary"], "0x60ba51fe")
                self.assertIsNone(case[name]["request"])
        other = report["second_hold"]
        self.assertEqual(other["press"]["slot"], 1)
        self.assertEqual(other["first_release"]["boundary"], "0x60ba51fe")
        self.assertEqual(other["second_release"]["request"], "AEL0")
        for row in observations(report):
            self.assertGreater(row["instructions"], 0)
            self.assertRegex(row["inputs_sha256"], "^[0-9a-f]{64}$")

    def test_sleep_clears_the_queried_ael_bit_on_delivery(self):
        raw = (HERE / "sleep.json").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(),
                         "905b849a26704601325c0ceacbeafa45037fdd63eeef59f8228f3f441d73afeb")
        report = json.loads(raw)
        for key in ("firmware_sha256", "engine_sha256"):
            self.assertEqual(report[key], DATA[key])
        self.assertEqual(len(report["windows"]), 22)
        self.assertEqual([r["initial"] for r in report["cases"]], [0, 0x4000, 0x8000, 0xc000])
        for case in report["cases"]:
            enabled = bool(case["initial"] & 0x4000)
            self.assertEqual(case["before"]["value"], int(enabled))
            self.assertEqual(case["after"]["value"], 0)
            self.assertEqual(case["final"], case["initial"] & ~0x4000)
            sleep = case["sleep"]
            if enabled:
                self.assertEqual((sleep["queue"], sleep["selector"], sleep["option"]), (0x68, 0x2b, 8))
                self.assertEqual(sleep["receiver"]["boundary"], "0x60238427")
            else:
                self.assertEqual(sleep["boundary"], "0x606f0878")
                self.assertNotIn("receiver", sleep)

    def test_scope_and_integrity(self):
        self.assertEqual(sha256(RAW).hexdigest(),
                         "088bb47afc30343aaa9e70914644a71f949b313eb3adbbcfdf11b2149b60c070")
        self.assertEqual(DATA["firmware_sha256"],
                         "a2eb1d1f1afe47cce148e9aae0a04dfb82547d9de9437d342e012341140913f4")
        self.assertEqual(DATA["engine_sha256"],
                         "12ee0657e433c47f403cf0ecf4b35a36d46edba906a1014ca5cbecba3b52a267")
        self.assertEqual(DATA["resource_image_sha256"],
                         "be3c04d34297eeeb1ad84d8e186d8549e131080a65889e9ebbade77b6fcc078d")
        self.assertEqual(DATA["languages"]["osd_sha256"],
                         "e06330df45867f192e708254c996f93f622793583dd52a938ac7414e8cbc076e")
        self.assertEqual(len(DATA["windows"]), 77)
        for window in DATA["windows"]:
            self.assertLess(int(window["start"], 16), int(window["end"], 16))
            self.assertRegex(window["sha256"], "^[0-9a-f]{64}$")
        for run in observations(DATA):
            self.assertGreater(run["instructions"], 0)
            self.assertRegex(run["inputs_sha256"], "^[0-9a-f]{64}$")

    def test_assignable_alias_fixed_and_forced(self):
        self.assertEqual(len(KEYS), len(DATA["assignments"]))
        self.assertEqual({key: row["setting"] for key, row in KEYS.items()}, {
            0x5C: 47, 0x60: 571, 0x50: 48, 0x68: 49, 0x80: 573, 0x94: 56,
            0x6C: 49, 0x70: 571, 0x74: 571, 0xFC: None,
            0x34: 50, 0x38: 51, 0x3C: 52, 0x40: 53,
            0x78: 572, 0x7C: 572, 0x8C: 54, 0x90: 55})
        self.assertEqual(DATA["schema"]["ael_afl"], [47, 48, 49, 56, 571, 573])
        self.assertEqual({k for k, v in KEYS.items() if v["forced"]},
                         {0x34, 0x38, 0x3C, 0x40, 0x78, 0x7C, 0x8C, 0x90})
        self.assertEqual({k for k, v in KEYS.items() if not v["raw"]}, {0x70})
        self.assertEqual(KEYS[0xFC]["key"], "0x1050006")
        self.assertEqual({k for k, v in KEYS.items() if "forward" not in v["callback"]},
                         {0x34, 0x38, 0x3C, 0x40, 0x68, 0x70, 0x7C})

    def test_mutually_exclusive_requests_and_matched_release(self):
        self.assertEqual(sum(len(v["ordinary"]) for v in KEYS.values()), 209)
        for key, info in KEYS.items():
            rows = info["ordinary"]
            for handler in ("0x60ba4ea3", "0x60ba5298"):
                cases = [r for r in rows if r["handler"] == handler and r["action"] == 7
                         and r["result"] == 0 and not r.get("toggle")]
                self.assertEqual([r["profile"] for r in cases], [0, 1, 2], key)
                self.assertEqual([r["request"] for r in cases], ["AEL1", "AEL1", "AFL1"])
                self.assertEqual([r["slot"] for r in cases], [1, 1, 2])
                self.assertEqual([r["release"]["request"] for r in cases], ["AEL0", "AEL0", "AFL0"])
            self.assertTrue(all(r["release"]["remaining_slot"] is None for r in rows))
            denied = [r for r in rows if r.get("guard") == 0]
            self.assertEqual([r["request"] for r in denied], [None])
            failed = [r for r in rows if r["result"] == 1]
            self.assertEqual({r["request"] for r in failed}, {"AEL1", "AFL1"})
            for r in denied + failed:
                self.assertIsNone(r["slot"])
                self.assertIsNone(r["release"]["request"])

    def test_profile_change_releases_the_other_service(self):
        for info in KEYS.values():
            rows = [r for r in info["ordinary"] if "changed_release" in r]
            self.assertEqual([(r["request"], r["changed_release"]["profile"],
                               r["changed_release"]["request"], r["changed_release"]["remaining_slot"])
                              for r in rows], [("AEL1", 2, "AFL0", 1), ("AFL1", 0, "AEL0", 2)])
        self.assertEqual([(r["profile"], r["lock_class"]) for r in DATA["invalid"]], [(3, 2), (255, 2)])

    def test_latch_and_action_overrides(self):
        for info in KEYS.values():
            rows = info["ordinary"]
            toggle = [r for r in rows if r.get("toggle")]
            self.assertEqual([(r["latched"], r["request"], r["slot"], r["release"]["request"])
                              for r in toggle], [] if info["forced"] else
                             [(0, "AEL1", None, None), (1, "AEL0", None, None)])
            overrides = [r for r in rows if r["action"] != 7]
            self.assertEqual([(r["action"], r["request"], r["release"]["request"]) for r in overrides],
                             [(8, "AEL1", None), (9, "AFL1", "AFL0"), (9, "AFL1", "AFL0")]
                             if info["setting"] in DATA["schema"]["ael_afl"] else [])

    def test_handlers_that_skip_ordinary_dispatch(self):
        choices = [22, 84, 88, 106, 473, 605, 2000, 2111, 2134, 2247, 2268, 2351]
        self.assertEqual(sum(len(v["alternate"]) for v in KEYS.values()), 158)
        for row in KEYS.values():
            other = [r for r in row["alternate"] if r["handler"] == "0x60bafbf1"]
            self.assertEqual([(r["profile"], r["request"]) for r in other], [(0, None), (2, "AFL1")])
            target = [r for r in row["alternate"] if r["handler"] == "0x60badc80"]
            self.assertTrue(all(r["remap_flag"] == 1 for r in target))
            if row["setting"] in DATA["schema"]["ael_afl"]:
                self.assertEqual([r["value"] for r in target], choices)
                self.assertTrue(all(r["profile"] is None and r["request"] == "AFL1" for r in target))
            for r in other + target:
                self.assertEqual(r["boundary"] == "0x60737115", r["request"] == "AFL1")

    def test_service_event_type_and_polarity(self):
        self.assertEqual([(r["wrapper"], r["argument"], r["kind"], r["event_value"])
                          for r in DATA["operations"]], [
            ("0x60737728", 0, "0x4028", 1), ("0x60737728", 1, "0x4028", 0),
            ("0x60737115", 0, "0x4029", 1), ("0x60737115", 1, "0x4029", 0)])
        for row in DATA["operations"]:
            self.assertEqual(row["prefix"]["boundary"], row["operation"])
            self.assertEqual(row["send"]["boundary"], "0x606f11e8")

    def test_both_menu_orders_and_language_loads(self):
        self.assertEqual([r["mode"] for r in LANGS], list(range(34)))
        self.assertEqual([r["tag"] for r in LANGS],
                         "jpn enu deu fra esp chs cht kor ptg ita rus csy nld sve dan nor fin "
                         "hrv slv hun plk ell sky trk lvi eti lth ukr srb tha bgr ind msl rom".split())
        self.assertEqual(DATA["languages"]["excluded_lc"], [30, 32, 33, 37, 38, 39])
        self.assertEqual(sorted([r["lc"] for r in LANGS] + DATA["languages"]["excluded_lc"]),
                         list(range(40)))
        menu = DATA["menu"]
        self.assertEqual(len(menu["choices"]), 68)
        for i, variant in enumerate((0, 2)):
            rows = [r for r in menu["choices"] if r["variant"] == variant]
            self.assertEqual(sorted(r["index"] for r in rows), list(range(34)))
            self.assertEqual([(r["index"], r["mode"]) for r in rows],
                             [(r["menu_indexes"][i], r["mode"]) for r in LANGS])
        self.assertEqual([(r["mode"], r["requests"], r["status"]) for r in menu["loads"]],
                         [(r["mode"], [r["font_bank"], r["string_bank"]], 1) for r in LANGS])
        self.assertEqual([(r["requests"], r["status"]) for r in menu["controls"]],
                         [([42], 0), ([42, 8], 0), ([0], 0)])

    def test_notice_catalogue_for_every_active_pair(self):
        self.assertEqual(languages.NOTICES, {
            "enu": {"focus": "AFL blocked", "button": "Button blocked"},
        })
        self.assertEqual(languages.TAGS, [r["tag"] for r in LANGS])
        for row in LANGS:
            mode, tag = row["mode"], row["tag"]
            expected = "enu"
            self.assertEqual(languages.notice_language(mode, tag), expected)
            for kind, text in languages.NOTICES[expected].items():
                self.assertEqual(languages.notice_asset(mode, tag, kind), text)
                self.assertEqual(languages.notice_asset(mode, tag, kind, fits=False), "icon-" + kind)

    def test_incoherent_resources_fail_validation_but_show_english(self):
        for mode, tag in ((-1, "rom"), (34, "enu"), (False, "jpn"), (True, "enu"),
                          (4.0, "esp"), ("4", "esp"), (0, "enu"), (4, "enu"), (4, "deu"), (2, None)):
            self.assertIsNone(languages.notice_language(mode, tag))
            for kind, text in languages.NOTICES["enu"].items():
                self.assertEqual(languages.notice_asset(mode, tag, kind), text)
                self.assertEqual(languages.notice_asset(mode, tag, kind, fits=False), "icon-" + kind)
            self.assertIsNone(languages.notice_asset(mode, tag, "unknown"))
        self.assertIsNone(languages.notice_asset(1, "enu", "unknown"))

    def test_documented_inventory_and_key_table(self):
        def rows(path):
            for line in (HERE / path).read_text(encoding="utf-8").splitlines():
                if line.startswith("| "):
                    yield [x.strip() for x in line.strip("|").split("|")]

        messages = [r[1:] for r in rows("NOTICE.md") if r[0] in ("Focus lock", "Entire assignment")]
        self.assertEqual(messages, [[languages.NOTICES[tag][kind] for tag in ("enu",)]
                                    for kind in ("focus", "button")])
        diagram = ET.parse(HERE.parents[2] / "docs/focus/pen-f/assets/snap-locks.svg")
        labels = [node.text for node in diagram.findall(".//{*}text[@class='message']")]
        english = languages.NOTICES["enu"]
        self.assertEqual(labels, [english["focus"], english["focus"], english["button"]])
        description = " ".join(diagram.findtext("{*}desc").split())
        for label in english.values():
            self.assertIn(label, description)
        policy = "Both notices stay in English for every menu language."
        self.assertIn(policy, description)
        self.assertIn(policy, [node.text for node in diagram.findall(".//{*}text")])
        inventory = [r for r in rows("NOTICE.md") if r[0].isdigit()]
        self.assertEqual(len(inventory), 34)
        for text, record in zip(inventory, LANGS):
            self.assertEqual(text[:1] + text[2:9] + text[10:], list(map(str, [
                record["mode"], record["tag"], "/".join(map(str, record["menu_indexes"])),
                record["lc"], record["string_bank"], record["font_bank"], record["font_id"],
                record["primary"], record["unique_glyphs"], record["unmatched_units"],
                languages.notice_language(record["mode"], record["tag"])])))
        presses = [r for r in rows("README.md") if len(r) == 6 and r[3] == "AE / AF"]
        self.assertEqual(len(presses), len(KEYS))
        for row in presses:
            source, application = row[1].split(" → ")
            info = KEYS[int(source, 16)]
            self.assertEqual(int(application, 16) | 0x1000000, int(info["key"], 16))
            self.assertEqual(row[2], str(info["setting"]) if info["setting"] else "Fixed action 7")
            self.assertEqual("forced" in row[5], info["forced"])
            self.assertEqual(row[4] == "Remap",
                             any(r["profile"] is None for r in info["alternate"]))

    def test_font_joins_and_limits(self):
        self.assertEqual(sorted(r["string_bank"] for r in LANGS), list(range(1, 35)))
        self.assertEqual(sorted(r["font_bank"] for r in LANGS), list(range(35, 69)))
        self.assertEqual(sorted(r["font_id"] for r in LANGS), list(range(11, 147, 4)))
        self.assertEqual([r["mode"] for r in LANGS if 11 + 4*r["mode"] != r["font_id"]],
                         [2, 3, 30, 31, 33])
        self.assertEqual({r["tag"]: r["primary"] for r in LANGS if r["primary"] != 4},
                         {"chs": 1, "cht": 2, "jpn": 3, "tha": 5, "kor": 6})
        self.assertTrue(all("4" in r["slots"] and not r["infinity"] for r in LANGS))
        self.assertEqual(LANGS[28]["scripts"], {"Latin extended": 9})
        self.assertEqual(LANGS[1]["unique_glyphs"], 95)
        self.assertGreater(LANGS[5]["unmatched_units"], 0)


if __name__ == "__main__":
    unittest.main()
