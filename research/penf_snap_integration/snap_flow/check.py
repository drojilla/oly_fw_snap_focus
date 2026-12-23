"""Check the agreed PEN-F 3101 mockup in a local Chromium executable."""

import argparse
import html
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PAGE = ROOT / "docs/focus/pen-f/prototype/snap-flow.html"
WIDTHS = (320, 420, 820)
EXPECTED = {"Off": 13, "Focusing": 23, "Ready": 33, "Unavailable": 9}


def instrument(page):
    """Keep the original page and timers. Supply labels independently from Python."""
    focus = str(ROOT / "research/penf_snap_focus")
    if focus not in sys.path:
        sys.path.insert(0, focus)
    from snap_focus_ui import DISTANCE_UNIT, PRESETS_MM, STRIP_LABELS, distance_label

    labels = dict(unit=DISTANCE_UNIT, strip=STRIP_LABELS,
                  status=[distance_label(mm) for mm in PRESETS_MM])
    script = (HERE / "check.js").read_text(encoding="utf-8")
    policy = """<meta http-equiv="Content-Security-Policy"
        content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; font-src data:">"""
    if page.count("<head>") != 1 or page.count("</body>") != 1:
        raise ValueError("Unexpected snap-flow.html structure")
    page = page.replace("<head>", "<head>" + policy)
    return page.replace("</body>", f"<script>({script})({json.dumps(labels)})</script></body>")


def check_page(browser, page):
    with tempfile.TemporaryDirectory(prefix="penf-snap-flow-") as tmp:
        path = Path(tmp) / "check.html"
        path.write_text(instrument(page), encoding="utf-8")
        for width in WIDTHS:
            proc = subprocess.run([
                browser, "--headless", "--no-first-run", "--disable-background-networking",
                "--disable-gpu", "--host-resolver-rules=MAP * ~NOTFOUND",
                "--force-prefers-reduced-motion", "--virtual-time-budget=30000",
                f"--user-data-dir={tmp}/profile-{width}", f"--window-size={width},1000",
                "--dump-dom", path.as_uri(),
            ], capture_output=True, timeout=45, text=True)
            match = re.search(r'<pre id="snap-flow-check">([^<]+)</pre>', proc.stdout)
            if proc.returncode or not match:
                raise RuntimeError(f"No snap-flow.html result for {width}px. {proc.stderr[-500:]}")
            message = html.unescape(match[1])
            if message.startswith("FAIL") or json.loads(message) != {"width": width, "views": EXPECTED}:
                raise AssertionError(f"snap-flow.html at {width}px: {message}")
            print(f"Chromium passed {sum(EXPECTED.values())} snap-flow.html views at {width} px.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", required=True, type=Path, help="Local Chromium executable")
    check_page(parser.parse_args().browser, PAGE.read_text(encoding="utf-8"))
