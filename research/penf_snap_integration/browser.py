"""Run file-only LCD/EVF checks in an isolated headless Chrome profile."""

import html
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from lab_paths import HERE
from preview import replace_once


def check_page(page, scenarios, browser=None):
    if not browser:
        browser = next((path for name in (
            "chrome-headless-shell", "chromium", "chromium-browser", "google-chrome",
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
        ) if (path := shutil.which(name))), None)
    if not browser:
        raise RuntimeError("Provide a local Chromium executable")
    script = (HERE / "browser.js").read_text()
    tests = replace_once(page, "</html>", f"<script>{script}</script></html>")
    expected = 2 * sum(map(len, scenarios.values()))
    results = []
    with tempfile.TemporaryDirectory(prefix="penf-sf015-") as tmp:
        path = Path(tmp) / "check.html"
        path.write_text(tests, encoding="utf-8")
        for width in (320, 420, 820):
            proc = subprocess.run([
                browser, "--headless", "--no-first-run", "--disable-background-networking",
                "--disable-gpu", f"--user-data-dir={tmp}/profile-{width}",
                f"--window-size={width},1000", "--dump-dom", path.as_uri(),
            ], capture_output=True, timeout=45, text=True)
            match = re.search(r'<pre id="integration-check">([^<]+)</pre>', proc.stdout)
            if proc.returncode or not match:
                raise RuntimeError(f"No browser result for {width}px. {proc.stderr[-500:]}")
            message = html.unescape(match[1])
            if message.startswith("FAIL"):
                raise AssertionError(message)
            result = json.loads(message)
            if result != {"count": expected, "width": width}:
                raise AssertionError(result)
            results.append(result)
    return results


def check_dom(page, scenarios):
    """Run the actual script with a small deterministic DOM. No browser required."""
    script = page.split("<script>")[1].split("</script>")[0]
    code = "\n".join([(HERE / "dom.js").read_text(), script, (HERE / "dom_test.js").read_text()])
    proc = subprocess.run(["node", "-"], input=code, capture_output=True, text=True, timeout=20)
    if proc.returncode:
        raise RuntimeError(proc.stderr[-1200:])
    result = json.loads(proc.stdout)
    if result != {"count": 2 * sum(map(len, scenarios.values()))}:
        raise AssertionError(result)
    return result
