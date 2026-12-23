# Round 59 · Chromium checks for the agreed Snap Focus design

**Open [snap-flow.html](../../docs/focus/pen-f/prototype/snap-flow.html) for the agreed design.**
The pinned [HISTORICAL prototype](../../docs/focus/pen-f/prototype/index.html)
still supplies the controller replay. This round started at `45a1d64`
and covers the Olympus PEN-F E122 stock 3.1 build 3101 desktop mockups.

## Layout findings

- At 0.3 m the yellow target completely covered the green Ready zone at
  f/1.8, f/2 and f/2.8 at all three widths. At 320 px and f/1.8 the zone
  spanned y = 353.83–354.52 CSS pixels inside the marker's 353.30–355.77.
  Chromium returned the marker at the centre of the zone. The mockup
  now paints the zone above the middle of the marker, leaving its yellow
  ends visible. A one CSS pixel minimum height keeps a narrow zone visible.
  Anchoring it at the near limit keeps that minimum inside the scale.
  The depth-of-field calculation and the numeric readout are unchanged.
- The line boxes for 2 and 3 m overlapped by about 0.7 px at 320 px and
  1 px at 420 px. Reducing the tick line height separates the boxes
  without moving the marks or shrinking the type.

To reproduce the first case, select 0.3 in AF/MF on the 17 mm, press
Fn1, wait for Ready and select f/1.8 with the strip closed. Compare
the bar at f/8. The [walkthrough](../../docs/focus/pen-f/SNAP_FLOW.md)
describes the full interaction.

## Browser evidence

Chrome Headless Shell 146.0.7680.31 passed 78 agreed mockup views and
296 historical LCD/EVF views at each of 320, 420 and 820 px. That gives
234 agreed and 888 historical views across all widths.

| Agreed mockup state | Per width | All widths |
| --- | ---: | ---: |
| Off | 13 | 39 |
| Focusing | 23 | 69 |
| Ready | 33 | 99 |
| Unavailable | 9 | 27 |

The [driver](snap_flow/check.py) runs a temporary local copy with a fresh
profile for each width. It blocks external resources and supplies expected
labels from the [Python model](../penf_snap_focus/snap_focus_ui.py).
The [script](snap_flow/check.js) waits for the embedded fonts and clicks
the page's controls. Chromium advances virtual time through the 900 ms
confirmation callback. Reduced motion keeps the scale still for measurement.

Each view checks viewport width, control and overlay bounds, row alignment,
the tag in the status row and distance at the top right. Snap leaves the
central third of both axes clear. The scene and grid remain visible.
Ordinary S-AF has its own target when Snap is off or unavailable.
The vertical scale shows the target during Focusing and Ready. Only Ready
gets a green zone. The test checks its size, bounds, target coverage and
which element is on top at its centre.

The rear dial visits all seven presets through Fn2, including both stops
and **INF**. Finite labels use **2.0 m** in status and **2** in the strip.
The front dial changes aperture with the strip closed. The partial SD
profile shows SNAP TEST, skips 0.3, 0.5 and 3 m, and rejects each of
those menu choices. The 14 mm preview greys all seven entries and refuses
Fn1. Touch shutter takes priority over bracketing. Clearing both returns
to Off even after the cancelled timer would have fired. Touch AF also
withdraws Ready and clears to Off.

As negative controls at 320 px, the test rejected the original page on
the 3 m tick and nine separate changes in disposable copies. These
covered a hidden zone behind the marker, a displaced scale, a centred
strip, a missing grey colour, a shortened distance label, a zone enabled
while Off, a displaced readout, a clipped strip and horizontal overflow.
The [tooling tests](../../tests/test_ci_offline.py) also reject missing
results, wrong widths and incomplete counts without starting a browser.

## Reproduction and limits

Use Python 3.12, Pillow, Node.js and the [offline prerequisites](../../docs/tooling/OFFLINE_CHECKS.md).
Put a local `chrome-headless-shell` on PATH for the last step. A startup
skip provides no browser evidence. Run the two [direct commands](../../docs/tooling/OFFLINE_CHECKS.md#local-viewport-checks)
to require a specific executable.

```sh
python3 -B docs/focus/pen-f/prototype/replay.py research/penf_snap_focus
sh research/penf_snap_focus/run_focus_checks.sh --offline
python3 -B research/penf_snap_integration/verify.py
python3 -B tools/ci_offline.py published_counts
python3 -B tools/ci_offline.py
python3 -B tools/ci_offline.py browser
```

To repeat the two layout regressions, run this from the same directory.
Both checks must reject their temporary inputs at 320 px.

```sh
python3 -B -S - <<'PY'
import subprocess
import sys
sys.path.insert(0, "research/penf_snap_integration")
from snap_flow import check

old = subprocess.check_output(["git", "show", "45a1d64:docs/focus/pen-f/prototype/snap-flow.html"], text=True)
covered = check.PAGE.read_text().replace("z-index: 1;", "z-index: auto;", 1)
for page, reason in [(old, "Scale tick 4"), (covered, "Depth-of-field zone covered")]:
    try:
        check.check_page("chrome-headless-shell", page)
    except AssertionError as error:
        assert "320px" in str(error) and reason in str(error), error
        print(error)
    else:
        raise AssertionError(reason)
PY
```

The embedded replay verified 64 frames and both label sets. Focus passed
313 main tests and 56 supplementary checks. Integration discovered 262
tests, passed 261 and skipped the GNU readiness comparison. The model
matched 685 scenarios, 9,262 events, 148 frames and 296 LCD/EVF views.
Both adapters matched 77,336 histories and 332,600 steps each.

All 22 offline CI steps passed. Counting repeated suites, 850 tests
passed and one GNU test was skipped. Published counts matched discovery,
the browser expectations and the integration manifest. The link check
covered 3,111 local links including 1,238 fragments in 120 Markdown files.

| Input or check | SHA-256 |
| --- | --- |
| Mockup at `45a1d64` | `cd1da296265c1c9b97b77a99a0a8234c9309556dea49362ce53bf730708478e9` |
| Agreed mockup after fixes | `194fe20d596c1b77fcc4b2f14359ff089404d7be233a606c060fee967247ca9a` |
| Chromium driver | `75661c6f7bf6e2cb2b24c01ae74f5c8450479d13afcf1fba785bea7169bfc1f1` |
| Browser script | `b0760a7d13947685f8f8279aa272f7f7cd155c22ca0045c36cb3668d771c7c79` |
| Historical page | `da5f160c497c27cd820c0bb5fd90bbd26cf05db8e596b9b4cfc56f7328bde163` |
| [Integration manifest](integration-r58.json) | `002f0908ea519ed3eb1ba30ee85d8bdc6bdae8ef882e8e2ec6fa13d5f3527ab4` |

The historical page, browser check and manifest remain byte-for-byte
unchanged. This is desktop layout evidence. No stock code or GNU native
probe ran in this round. The mockup simulates Ready. Optical focus,
physical controls and LCD/EVF rendering remain unverified. No camera
was connected and no firmware was built.
