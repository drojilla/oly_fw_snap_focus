"""Print local A4 focus targets for the PEN-F E122 3101 optical baseline."""

import argparse
from dataclasses import dataclass
from math import cos, sin, tau
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

FOCUS = Path(__file__).resolve().parents[1]
OUTPUT = FOCUS.parents[1] / "generated" / "penf-focus"
sys.path.insert(0, str(FOCUS))
from snap_focus_calibration import PRESETS_MM
from snap_focus_ui import display_snap


PAGES = {"inf" if mm is None else str(mm): mm for mm in PRESETS_MM}
SVG_NS = "http://www.w3.org/2000/svg"
MID = 148.5


@dataclass(frozen=True)
class Lens:
    name: str
    minimum_mm: int | None = None  # Require an exact variant and a citation in TEST-PLAN.md.

    def pages(self):
        return [key for key, mm in PAGES.items()
                if mm is None or self.minimum_mm is None or mm >= self.minimum_mm] + ["ruler"]


DEFAULT = "17"
LENSES = {
    DEFAULT: Lens("M.Zuiko Digital 17 mm F1.8"),
    "25": Lens("M.Zuiko Digital 25 mm F1.8"),
    "45": Lens("M.Zuiko Digital 45 mm F1.8"),
    "14": Lens("Panasonic Lumix G 14 mm f/2.5 II (H-H014A)"),
}


def line(parent, x1, y1, x2, y2, width=0.3, **attributes):
    ET.SubElement(parent, "line", x1=str(x1), y1=str(y1), x2=str(x2), y2=str(y2),
                  stroke="black", **{"stroke-width": str(width)}, **attributes)


def label(parent, x, y, text, size=3.5, anchor="start", bold=False):
    ET.SubElement(parent, "text", x=str(x), y=str(y), **{
        "font-size": str(size), "text-anchor": anchor,
        "font-weight": "bold" if bold else "normal",
    }).text = text


def sheet(title, key, lens):
    # One viewBox unit is one printed millimetre at actual size.
    page = ET.Element("svg", xmlns=SVG_NS, width="210mm", height="297mm",
                      viewBox="0 0 210 297", **{"font-family": "Arial, sans-serif"})
    ET.SubElement(page, "title").text = title
    ET.SubElement(page, "rect", width="210", height="297", fill="white")
    label(page, 14, 16, "OLYMPUS PEN-F    /    E122    /    3101", bold=True)
    pages = lens.pages()
    label(page, 196, 16, f"{lens.name}      {pages.index(key) + 1:02}  /  {len(pages):02}", anchor="end")
    line(page, 14, 20, 196, 20, 0.6)
    if lens.minimum_mm is None:
        label(page, 196, 26, "Minimum focus distance pending", 3, "end")
    return page


def print_check(page, y):
    scale = ET.SubElement(page, "g", id="print-scale")
    label(scale, 14, y, "100 mm", 4, bold=True)
    label(scale, 196, y, "A4   /   100%", 4, "end", True)
    line(scale, 55, y, 155, y, 0.4)
    for mm in range(101):
        length = 6 if mm % 10 == 0 else 4 if mm % 5 == 0 else 2
        line(scale, 55 + mm, y, 55 + mm, y - length, 0.25)
        if mm % 10 == 0:
            label(scale, 55 + mm, y + 5, str(mm), 3, "middle")


def field(page, x, y, end, name):
    label(page, x, y, name, bold=True)
    line(page, x + 17, y, end, y)


def draw_star(page):
    # Alternate equal black and white sectors. Keep the centre clear for aiming.
    sectors = 144
    star = ET.SubElement(page, "g", id="siemens-star", transform=f"translate(105 {MID})")
    for i in range(0, sectors, 2):
        a, b = tau * i / sectors, tau * (i + 1) / sectors
        start = f"{68 * cos(a):.5f} {68 * sin(a):.5f}"
        end = f"{68 * cos(b):.5f} {68 * sin(b):.5f}"
        ET.SubElement(star, "path", d=f"M0 0 L{start} A68 68 0 0 1 {end} Z")
    ET.SubElement(star, "circle", r="3", fill="white")
    line(star, -2, 0, 2, 0, 0.5)
    line(star, 0, -2, 0, 2, 0.5)
    for x in (14, 180):
        line(page, x, MID, x + 16, MID, 0.6)


def target(key, lens):
    mm = PAGES[key]
    name = display_snap(mm, "pending").label
    page = sheet(name, key, lens)
    label(page, 14, 37, name, 12, bold=True)
    label(page, 196, 37, "Infinity" if mm is None else f"{mm} mm", 6, "end", True)
    if mm is None:
        note = "Use a distant subject. This card at a finite distance cannot represent infinity."
    elif mm >= 3000:
        note = "Measure from the sensor plane. Use staggered depth targets for the far series."
    else:
        note = "Measure from the sensor plane. Align the ruler zero with the centre cross."
    label(page, 14, 46, note, 4)
    draw_star(page)
    vertical = ET.SubElement(page, "g", id="vertical-scale")
    line(vertical, 16, MID - 50, 16, MID + 50)
    for y in (MID - 50, MID + 50):
        line(vertical, 14, y, 19, y)
    label(vertical, 20, MID - 49, "100 mm", 3)
    edges = ET.SubElement(page, "g", id="slanted-edges")
    for x in (34, 176):
        for y in (75, 222):
            ET.SubElement(edges, "rect", x=str(x - 16), y=str(y - 16),
                          width="32", height="32", transform=f"rotate(5 {x} {y})")
    # Equal black and white bars, from coarse to fine.
    for y in (57, 226):
        for index, count in enumerate((5, 10, 20, 40)):
            width = 10 / count
            for bar in range(count):
                ET.SubElement(page, "rect", x=str(59 + 24 * index + 2 * bar * width),
                              y=str(y), width=str(width), height="14")
    line(page, 14, 249, 196, 249)
    print_check(page, 261)
    field(page, 14, 282, 96, "Date")
    field(page, 114, 282, 196, "Shot #")
    return page


def ruler(lens):
    page = sheet("45° depth ruler", "ruler", lens)
    label(page, 14, 37, "45°", 12, bold=True)
    label(page, 14, 47, "Depth ruler", 6, bold=True)
    for y, heading, lines in (
        (66, "01   /   PRINT", ("Check both axes.", "From −50 to +50", "must be 100 mm.")),
        (104, "02   /   CUT", ("Cut on the dashes.", "Keep the strip flat", "on a rigid support.")),
        (166, "03   /   ALIGN", ("Place zero beside", "the star in the same", "plane. Tilt the strip", "45° with + farther", "from the camera.")),
    ):
        label(page, 14, y, heading, bold=True)
        for i, text in enumerate(lines, 1):
            label(page, 14, y + i * 7, text)
    field(page, 14, 231, 66, "Date")
    field(page, 14, 251, 66, "Shot #")
    label(page, 146, 37, "Paper to depth", 5, bold=True)
    label(page, 146, 47, "Signed paper mm")
    label(page, 146, 54, "× 0.707 at 45°")
    for i, mm in enumerate((10, 20, 50, 100, 120)):
        label(page, 146, 70 + 8 * i, f"{mm} mm")
        label(page, 196, 70 + 8 * i, f"{mm / 2**0.5:.1f} mm", anchor="end", bold=True)
    label(page, 146, 124, "SIDE VIEW", bold=True)
    label(page, 146, 133, "Camera on left")
    # A right isosceles triangle shows the strip rising away from the camera.
    line(page, 150, 144, 192, 144)
    line(page, 150, 144, 150, 186)
    line(page, 150, 186, 192, 144, 0.9)
    label(page, 150, 193, "−")
    label(page, 192, 141, "+", anchor="end")
    label(page, 155, 154, "45°", bold=True)
    label(page, 146, 210, "Read the sharpest")
    label(page, 146, 217, "band. If it is wide,")
    label(page, 146, 224, "record the range.")
    label(page, 146, 238, "Scale in paper mm", bold=True)
    for x in (72, 138):
        line(page, x, 22, x, 274, 0.25, **{"stroke-dasharray": "2 2"})
    strip = ET.SubElement(page, "g", id="paper-mm")
    label(strip, 105, 25, "+ FAR", 3.5, "middle", True)
    label(strip, 105, 274, "− NEAR", 3.5, "middle", True)
    for mm in range(-120, 121):
        y = MID - mm
        length = 10 if mm % 10 == 0 else 7 if mm % 5 == 0 else 4
        for x, direction in ((76, 1), (134, -1)):
            line(strip, x, y, x + direction * length, y, 0.35 if mm % 5 == 0 else 0.2)
            if mm % 2 == 0:
                line(strip, x + direction * 13, y, x + direction * 19, y, 1)
        if mm % 10 == 0:
            label(strip, 105, y + 1.5, f"{mm:+}" if mm else "0", 4.5, "middle", True)
    for x in (72, 116):
        line(strip, x, MID, x + 22, MID, 1.2)
    print_check(page, 280)
    return page


def generate(directory, selection=None, *, lens=DEFAULT):
    profile = LENSES[lens]
    keys = profile.pages()
    if selection is not None:
        if selection not in keys:
            raise ValueError(f"{selection} mm is below the minimum for {profile.name}")
        keys = [selection]
    if lens != DEFAULT:
        directory = directory / f"{lens}mm"
    directory.mkdir(parents=True, exist_ok=True)
    for key in keys:
        page = ruler(profile) if key == "ruler" else target(key, profile)
        path = directory / f"focus-{key}.svg"
        ET.indent(page)
        ET.ElementTree(page).write(path, encoding="utf-8", xml_declaration=True)
        yield path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lens", choices=LENSES, default=DEFAULT, help="Focal length in mm (default 17)")
    parser.add_argument("--page", choices=[*PAGES, "ruler"], help="Write just this page (default all)")
    args = parser.parse_args()
    try:
        for output in generate(OUTPUT, args.page, lens=args.lens):
            print(output)
    except ValueError as exc:
        parser.error(str(exc))
