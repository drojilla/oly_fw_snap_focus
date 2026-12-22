"""Check saved PEN-F 3101 menu observations without private inputs or GNU."""

from hashlib import sha256
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
DIGEST = "a75634bbc2f20af30c18c29994e45a647d504770f64b0d681a28cd27df193c32"


class MenuTrace(unittest.TestCase):
    def test_overlay_checks_all_gnu_output_without_private_inputs(self):
        from menu_trace import overlay

        self.assertEqual(overlay.GNU_SHA256,
                         "1f2c7c93578c612d8526ca5d4c27c4a89da8827a2f642962b6b255dfda671bbb")
        sample = "static\nsynthetic case\n"
        with patch.object(overlay, "GNU_SHA256", sha256(sample.encode()).hexdigest()), \
                patch.object(overlay, "run") as run, redirect_stdout(StringIO()):
            run.side_effect = lambda gnu: print(sample, end="")
            overlay.main(["--compare"])
            run.assert_called_once_with(True)
            run.side_effect = lambda gnu: print(sample)
            with self.assertRaisesRegex(AssertionError, "Overlay evidence mismatch"):
                overlay.main(["--gnu", "--compare"])

    @classmethod
    def setUpClass(cls):
        data = (HERE / "menu_trace/evidence.json").read_bytes()
        if sha256(data).hexdigest() != DIGEST:
            raise ValueError("Unexpected menu trace report")
        cls.report = json.loads(data)

    def test_scope_and_identity(self):
        manifest = json.loads((HERE / "firmware-decode-manifest.json").read_bytes())
        engine = json.loads((HERE / "penf-build-verified.json").read_bytes())
        self.assertEqual(self.report["main_sha256"], manifest["blocks"][0]["decoded_sha256"])
        self.assertEqual(self.report["engine_sha256"],
                         engine["sha256"]["toolchains/mn103-gnu-build/penf-mn103"])
        self.assertIs(self.report["physical_tests"], False)
        self.assertIs(self.report["option_b_qualified"], False)

    def test_selection_commit_and_rejection(self):
        s = self.report["scalar"]
        self.assertEqual(s["open"], dict(depth=2, row=5, index=0, live=0, current=0, gate=0, count=0))
        self.assertEqual(s["down"], dict(s["open"], index=1))
        self.assertEqual(s["cancel"]["calls"], [])
        self.assertEqual(s["busy"]["calls"], ["0x607363b3", "0x606b4aa6"])
        self.assertEqual(s["confirm"]["calls"], [
            "0x607363b3", "0x602bfca9", "0x603069b1", "0x6075fedb", "0x607607a1"])
        for branch in ("cancel", "busy", "confirm"):
            states = s[branch]["states"]
            self.assertEqual([x["gate"] for x in states],
                             [0] if branch == "cancel" else [0x9AC6, 0x9AC6, 0])
            self.assertEqual([x["count"] for x in states], [0] if branch == "cancel" else [0, 1, 0])
            for i, state in enumerate(states):
                closed = i == len(states)-1
                expected = int(branch == "confirm")
                self.assertEqual((state["live"], state["current"]), (expected, expected))
                self.assertEqual((state["row"], state["depth"], state["index"]),
                                 (5, 1, None) if closed else (5, 2, 1))

    def test_routes_and_skips(self):
        self.assertEqual(self.report["routes"]["button_function"], [14, 33])
        self.assertEqual(self.report["routes"]["targets"], {"47": [8, 168], "571": [8, 43]})
        self.assertEqual(self.report["record_unassigned"]["skipped"], [])
        self.assertEqual(self.report["alternate"]["skipped"], [44, 22])
        movie = {44, 106, 84, 2134, 88, 22, 2111, 684, 2268, 473, 605, 2351}
        rules = {"47": (98, 74, 51, 50), "571": (97, 73, 50, 0)}
        self.assertEqual(self.report["contexts"]["ART"]["111"], 101)
        expected = set()
        for k, indices in rules.items():
            for mode, rule in zip(("photo", "ART", "movie", "effect"), indices):
                name = f"{k}/{mode}"
                expected.add(name)
                row = self.report["pickers"][name]
                self.assertEqual(row["rule"], rule)
                self.assertLess(row["instructions"], 900000)
                frozen = mode == "effect" and k == "571"
                if frozen:
                    self.assertEqual(len(set(row["skipped"])), 24)
                    self.assertEqual(row["start"], 12)
                else:
                    self.assertEqual(set(row["skipped"]), {
                        "photo": {44}, "ART": {44, 22}, "movie": movie, "effect": movie | {34},
                    }[mode])
                for step in ("down", "up"):
                    self.assertEqual(row[step]["runs"]["cases"], 25-len(row["skipped"]))
                    self.assertEqual(row[step]["first_step"] == row["start"], frozen)
                self.assertNotIn(1205, row["skipped"])
                self.assertEqual([x["value"] for x in row["checks"]], [88, 22, 2000])
                for check in row["checks"]:
                    v = check["value"]
                    self.assertEqual(check["accepted"], v not in row["skipped"])
                    self.assertEqual(check["effective"], 2344 if frozen else
                                     2000 if v in row["skipped"] else v)
                candidate, = self.report["candidate"][name]["checks"]
                mf = row["checks"][0]
                self.assertEqual(candidate, dict(value=1205, accepted=mf["accepted"],
                                                  effective=1205 if mf["accepted"] else mf["effective"]))
        self.assertEqual(set(self.report["pickers"]), expected)
        self.assertEqual(set(self.report["candidate"]), expected)

    def test_unlisted_current_and_application_lookup(self):
        for k in ("47", "571"):
            row = self.report["injected"][k]
            self.assertEqual((row["start"], row["ok_request"], row["cancel_setter"]), (0, 2247, False))
        actual = {(r["setting"], r["movie"], r["value"]): (r["lookup"], r["action"])
                  for r in self.report["application"]["lookups"]}
        expected = {(k, mode, value): (69, 9) if mode and value == 2000 else (value, action)
                    for k in (47, 571) for mode in (0, 1)
                    for value, action in [(88, 12), (22, 13), (2000, 0), (1205, 0)]}
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
