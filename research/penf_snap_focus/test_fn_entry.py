"""Saved Fn entry traces for E122 3101. No private inputs or native tools."""

from hashlib import sha256
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
DIGEST = "b3826b079ebc04c1df4f67dc1a438f6d63ded2a4302b3ee8a25201611e5da03e"


class FnEntry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = (HERE / "menu_trace/fn-entry.json").read_bytes()
        if sha256(data).hexdigest() != DIGEST:
            raise ValueError("Unexpected Fn entry report")
        cls.report = json.loads(data)

    def test_scope_and_identity(self):
        manifest = json.loads((HERE / "firmware-decode-manifest.json").read_bytes())
        engine = json.loads((HERE / "penf-build-verified.json").read_bytes())
        self.assertEqual(self.report["main_sha256"], manifest["blocks"][0]["decoded_sha256"])
        self.assertEqual(self.report["engine_sha256"],
                         engine["sha256"]["toolchains/mn103-gnu-build/penf-mn103"])
        for gate in ("physical_tests", "binding_qualified", "ready"):
            self.assertIs(self.report[gate], False)

    def test_pickers_and_consistency(self):
        tokens = [0x7001, 0x7002]
        self.assertEqual(self.report["tokens"], tokens)
        self.assertEqual(self.report["labels"], ["Snap", "Snap distance"])
        for text in self.report["labels"] + self.report["help"]:
            self.assertLessEqual(len(text.encode("ascii")), 32)
        for key, rules in [(47, (98, 74, 51, 50)), (571, (97, 73, 50, 0))]:
            for mode, rule in zip(("photo", "ART", "movie", "effect"), rules):
                case = self.report["pickers"][f"{key}/{mode}"]
                self.assertEqual(case["rule"], rule)
                self.assertLessEqual(case["build"][0], 900000)
                moves = case["up"]
                if mode in ("photo", "ART"):
                    self.assertEqual(case["effective"], tokens)
                    self.assertEqual(case["flags"], [0, 0])
                    self.assertEqual([s["index"] for s in moves], [24, 23])
                    self.assertEqual([s["requested"] for s in moves], tokens[::-1])
                    self.assertTrue(all(s["viewer"][0] > 0 for s in moves))
                else:
                    forced = key == 571 and mode == "effect"
                    self.assertEqual(case["effective"], [2344 if forced else 2000]*2)
                    self.assertEqual(case["flags"], [1, 1])
                    self.assertEqual([s["index"] for s in moves], [25 if forced else 22])
                    self.assertNotIn("requested", moves[0])

    def test_original_key_and_direct_request(self):
        for i, key in enumerate(("47", "571")):
            for up in (0, 1):
                edge = self.report["edges"][str(0x5C+4*i+up)]
                original = 0x0100002E+4*i+up
                self.assertEqual(edge["source"], [0x0100006F+up, original, 0x0B000000])
                self.assertEqual(edge["forwarded"], [0x0100002E+up, original, 1])
            delivery = self.report["delivery"][key]
            self.assertEqual(delivery["press"]["command"], 157)
            self.assertEqual(delivery["press"]["pending"], 1)
            ui = delivery["ui"]
            self.assertEqual((ui["selector"], ui["key"], ui["event"]), (29+i, 2346+i, "0xa309"))
            self.assertEqual(ui["children"], [9, 6] if i else [6, 9])
            self.assertEqual(delivery["unmapped"]["command"], 1)
            for reason, count in (("disabled", 0), ("preview", 3), ("zoom", 4),
                                  ("changing", 11), ("unlock", 13)):
                case = delivery["denials"][reason]
                self.assertEqual((case["predicates"], case["command"], case["pending"]), (count, 1, 0))

    def test_release_depends_on_active_state(self):
        for delivery in self.report["delivery"].values():
            for names, command, pending, handler in (
                (("other_down", "same_down_pending"), 1, 1, "0x60bacfe3"),
                (("other_up",), 1, 1, "0x60bacc28"),
                (("matching_up", "direct_child", "changed_assignment"), 173, 0, "0x60bacc28"),
                (("second_up",), 1, 0, "0x60bacc28"),
                (("same_down_released", "same_action_other_key"), 158, 0, "0x60bacfe3"),
                (("different_action",), 1, 0, "0x60bacfe3"),
                (("back_to_still",), 1, 1, "0x60ba51d7"),
                (("unpaired_up",), 1, 0, "0x60ba51d7"),
                (("null_down", "null_child"), 1, 1, "0x0"),
            ):
                for name in names:
                    case = delivery[name]
                    self.assertEqual((case["command"], case["pending"], case["handler"]),
                                     (command, pending, handler), name)

    def test_immediate_turn_and_rejection(self):
        strip = self.report["strip"]
        self.assertEqual(strip["choices"], ["0.3", "0.5", "1", "2", "3", "5", "INF"])
        self.assertEqual((strip["initial"], strip["event"]), (3, "0xa308"))
        for dial, direction in (("0x9031", 1), ("0x9032", -1)):
            path = [(3+i*direction) % 7 for i in range(1, 8)]
            turn = strip["turns"][dial]
            self.assertEqual(turn["indices"], path)
            self.assertEqual(turn["display"], [20+i for i in path])
            self.assertEqual(turn["runs"]["cases"], 14)
        self.assertEqual({e: v["status"] for e, v in strip["exits"].items()},
                         {"0x9000": 0, "0x900c": 2, "0x900e": 3, "0x972b": 2})
        callback, failure = strip["instance"], strip["rejected"]
        self.assertEqual((callback["event"], callback["index"], callback["writes"]), (0x900C, 4, 0))
        self.assertEqual((failure["cursor"], failure["actual"], failure["status"]), (4, 3, 1))

    def test_cost_scenarios(self):
        cost = self.report["estimate"]
        self.assertEqual(cost["controller_allocations"], 550)
        self.assertEqual(sum(cost["marginal"].values()), 1038)
        self.assertEqual(sum(cost["copies"].values()), 21306)
        self.assertGreater(cost["copies"]["maps"], 7232)
        self.assertGreater(cost["marginal"]["maps"], 504)


if __name__ == "__main__":
    unittest.main()
