"""Verify the printed dimensions and preset labels without a renderer."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

if __package__:
    from . import focus_chart
else:
    import focus_chart
from snap_focus_calibration import PRESETS_MM


SVG = "{http://www.w3.org/2000/svg}"


class ChartTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name) / "generated"
        self.pages = {p.name: ET.parse(p).getroot() for p in focus_chart.generate(self.directory)}

    def test_preset_pages(self):
        self.assertEqual(len(self.pages), len(PRESETS_MM) + 1)
        for mm in PRESETS_MM:
            key = "inf" if mm is None else str(mm)
            page = self.pages[f"focus-{key}.svg"]
            labels = [t.text for t in page.iter(SVG + "text")]
            self.assertIn("SNAP INF" if mm is None else f"SNAP {mm / 1000:.1f} m", labels)
            self.assertIn("Infinity" if mm is None else f"{mm} mm", labels)
            self.assertEqual(len(page.findall(f".//*[@id='siemens-star']/{SVG}path")), 72)
            edges = page.findall(f".//*[@id='slanted-edges']/{SVG}rect")
            self.assertEqual(len(edges), 4)
            self.assertTrue(all(e.get("transform").startswith("rotate(5 ") for e in edges))
        self.assertIn("distant subject", "".join(self.pages["focus-inf.svg"].itertext()))
        for key in ("3000", "5000"):
            self.assertIn("staggered depth targets", "".join(self.pages[f"focus-{key}.svg"].itertext()))

    def test_pending_minimum_and_separate_sets(self):
        names = {"17": "M.Zuiko Digital 17 mm F1.8", "25": "M.Zuiko Digital 25 mm F1.8",
                 "45": "M.Zuiko Digital 45 mm F1.8",
                 "14": "Panasonic Lumix G 14 mm f/2.5 II (H-H014A)"}
        self.assertEqual(names.keys(), focus_chart.LENSES.keys())
        sets = {}
        for lens, name in names.items():
            paths = list(focus_chart.generate(self.directory, lens=lens))
            self.assertEqual({p.name for p in paths}, self.pages.keys())
            for index, path in enumerate(paths, 1):
                labels = list(ET.parse(path).getroot().itertext())
                self.assertIn(f"{name}      {index:02}  /  08", labels)
                self.assertIn("Minimum focus distance pending", labels)
                self.assertNotIn(path, sets)
                sets[path] = lens
        self.assertEqual(sets[self.directory / "focus-ruler.svg"], "17")

    def test_documented_minimum_would_filter_and_renumber(self):
        # A synthetic boundary exercises filtering without asserting a real lens specification.
        with patch.dict(focus_chart.LENSES, {"fixture": focus_chart.Lens("Fixture", 500)}):
            paths = list(focus_chart.generate(self.directory, lens="fixture"))
            self.assertEqual([p.stem[6:] for p in paths], ["500", "1000", "2000", "3000", "5000", "inf", "ruler"])
            for index, path in enumerate(paths, 1):
                labels = list(ET.parse(path).getroot().itertext())
                self.assertIn(f"Fixture      {index:02}  /  07", labels)
                self.assertNotIn("Minimum focus distance pending", labels)
            with self.assertRaisesRegex(ValueError, "below the minimum"):
                list(focus_chart.generate(self.directory, "300", lens="fixture"))
            self.assertFalse((paths[0].parent / "focus-300.svg").exists())

    def test_a4_and_print_scale(self):
        for name, page in self.pages.items():
            with self.subTest(page=name):
                self.assertEqual(page.tag, SVG + "svg")
                self.assertEqual((page.get("width"), page.get("height"), page.get("viewBox")),
                                 ("210mm", "297mm", "0 0 210 297"))
                labels = {t.text for t in page.iter(SVG + "text")}
                self.assertTrue({"100 mm", "A4   /   100%", "Date", "Shot #"} <= labels)
                scale = page.find(".//*[@id='print-scale']")
                base, *ticks = scale.findall(SVG + "line")
                self.assertEqual(float(base.get("x2")) - float(base.get("x1")), 100)
                self.assertEqual(base.get("y1"), base.get("y2"))
                self.assertEqual([float(t.get("x1")) - float(base.get("x1")) for t in ticks],
                                 list(range(101)))
                self.assertTrue(all(t.get("x1") == t.get("x2") for t in ticks))
                if name != "focus-ruler.svg":
                    scale = page.find(".//*[@id='vertical-scale']")
                    bar, top, bottom = scale.findall(SVG + "line")
                    self.assertEqual(bar.get("x1"), bar.get("x2"))
                    self.assertEqual(float(bottom.get("y1")) - float(top.get("y1")), 100)

    def test_signed_ruler(self):
        page = self.pages["focus-ruler.svg"]
        strip = page.find(".//*[@id='paper-mm']")
        self.assertIn("45°", list(page.itertext()))
        labels = {t.text: float(t.get("y")) for t in strip.iter(SVG + "text")}
        self.assertLess(labels["+ FAR"], labels["0"])
        self.assertGreater(labels["− NEAR"], labels["0"])
        for mm in range(-120, 121, 10):
            self.assertEqual(labels["0"] - labels[f"{mm:+}" if mm else "0"], mm)
        for side in ("76", "134"):
            ticks = [float(t.get("y1")) for t in strip.iter(SVG + "line") if t.get("x1") == side]
            self.assertEqual(sorted(ticks), [148.5 + n for n in range(-120, 121)])

    def test_individual_page_matches_set(self):
        for name in self.pages:
            key = Path(name).stem.removeprefix("focus-")
            single, = focus_chart.generate(self.directory / key, key)
            self.assertEqual(single.name, name)
            self.assertEqual(single.read_bytes(), (self.directory / name).read_bytes())

    def test_cli_rejects_non_preset(self):
        result = subprocess.run([sys.executable, "-B", "-S", focus_chart.__file__, "--page", "0"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid choice", result.stderr)


if __name__ == "__main__":
    unittest.main()
