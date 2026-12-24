"""SF-015. Feed controller output to a pinned, unmodified-on-disk UI source."""

import argparse
import json
from pathlib import Path

from evidence import digest, verify_stock
from lab_paths import HERE, ROOT
from protocol import Op
from traces import mounted
from snap_focus_calibration import PRESETS_MM
from snap_focus_notices import NOTICES
from snap_focus_ui import display_snap

REVISION = "blob d4d7d335afe16f16059477cb4dc2eb5527ff4d34"
SOURCE = "docs/focus/pen-f/prototype/index.html"
UI_HASH = "8b8f5ea25f1bf1a96571020b6d2998145f78bfe59bf7fe2af765594c3b319c27"


class MissingUI(ValueError):
    """The vendored page is absent from this checkout."""


def original(source=None):
    if source is not None:
        data = Path(source).read_bytes()
    else:
        try:
            data = (ROOT / SOURCE).read_bytes()
        except FileNotFoundError as exc:
            raise MissingUI(f"Missing local UI at {SOURCE}. Supply the page from {REVISION} "
                            "with --source.") from exc
    if digest(data) != UI_HASH:
        raise ValueError(f"Expected {SOURCE} at {REVISION}")
    return data.decode("utf-8")


def frame(tr, mm, mode, description, bank=None):
    state = tr.state.name if tr.native else tr.oracle.status
    sd = tr.state.sd if tr.native else tr.oracle.sd
    source = ("SD" if sd else "BIN") if tr.oracle.available else None
    display = display_snap(mm, state, source=source)
    return dict(source=source, tick=tr.now, event=description, mode=mode, mm=mm, bank=bank,
                available=tuple(bool(tr.oracle.available & (1 << i)) for i in range(len(PRESETS_MM))),
                label=display.label if display else "",
                status=display.status if display else "Off",
                history=[f"Session {tr.oracle.session}", f"Attempt {tr.oracle.attempt}",
                         f"Query {tr.oracle.activation}"])


def display_checks(native=False):
    """Render every status for every preset using controller decisions."""
    scenarios = {}
    for mm in PRESETS_MM:
        tr = mounted(native)
        frames = [frame(tr, mm, "S-AF", "The simulated lens is attached. Snap starts off.")]
        tr.begin(mm)
        frames.append(frame(tr, mm, "MF", "Request submitted. The position is unconfirmed."))
        tr.ack()
        frames.append(frame(tr, mm, "MF", "A3 succeeded. Acknowledgement alone is insufficient."))
        tr.send(Op.STOP, value=1)
        tr.send(Op.QUERY)
        tr.copied()
        frames.append(frame(tr, mm, "MF", "Synthetic stop and fresh D1 copy. Callback pending."))
        tr.send(Op.CALLBACK)
        frames.append(frame(tr, mm, "MF", "The matching query completed within tolerance."))
        tr.send(Op.SLOT, pulse=101)
        frames.append(frame(tr, mm, "MF", "A conflicting slot write withdrew confirmation."))
        tr.send(Op.QUERY)
        tr.copied(102)
        tr.send(Op.CALLBACK)
        frames.append(frame(tr, mm, "MF", "The next pulse is outside the simulated tolerance."))
        tr.send(Op.TICK, now=100)
        frames.append(frame(tr, mm, "MF", "The original deadline has expired."))
        tr.begin(mm, deadline=200)
        tr.send(Op.ACK, value=1)
        frames.append(frame(tr, mm, "MF", "A new request returned a terminal transport error."))
        tr.send(Op.LOST)
        frames.append(frame(tr, mm, "S-AF", "Lens removed. Ordinary focus mode restored."))
        if [f["status"] for f in frames] != [
                "Off", "Focusing", "Focusing", "Focusing", "Ready", "Focusing",
                "Out of tolerance", "Timed out", "Focus error", "Unavailable"]:
            raise AssertionError(frames)
        scenarios[frames[1]["label"] + " · Position checks"] = frames
    return scenarios


def all_scenarios(native=False, *, stock=None):
    from workflow import lens_preview, lock_preview, safety_preview, workflows
    stock = native if stock is None else stock
    return {**workflows(native=native, stock=stock),
            "Exposure and focus locks · Text and icons": lock_preview(native, stock),
            "Lens availability · Fn2 and AF/MF": lens_preview(native, stock),
            "SD profiles · Touch shutter and focus bracketing": safety_preview(native, stock),
            **display_checks(native)}


NOTICE_CONTROLS = """<fieldset>
 <legend>Blocked buttons in MF</legend>
 <div class="controls">
  <button id="blockFocus">Try focus lock</button>
  <button id="blockButton">Try inseparable locks</button>
 </div>
 <p>Enable Snap to try a blocked press. Snap notices always use English.</p>
</fieldset>"""

# The shapes and slash are drawn independently of stock fonts and icons.
NOTICE_STYLE = """
#lockNotice[hidden]{display:none}
#lockNotice{color:white;margin:.25em auto 0;font-weight:650}
#lockNotice[data-asset^=icon-]{position:relative;width:1.75em;height:1.3em}
#lockNotice[data-asset^=icon-]::before{content:"";position:absolute;inset:10%;border:2px solid}
#lockNotice[data-asset=icon-focus]::before{clip-path:polygon(
 0 0,34% 0,34% 33%,66% 33%,66% 0,100% 0,100% 36%,66% 36%,
 66% 64%,100% 64%,100% 100%,66% 100%,66% 67%,34% 67%,34% 100%,
 0 100%,0 64%,34% 64%,34% 36%,0 36%)}
#lockNotice[data-asset=icon-button]::before{border-radius:50%}
#lockNotice[data-asset^=icon-]::after{content:"";position:absolute;inset:46% -5% auto;
 height:2px;background:white;transform:rotate(-40deg);box-shadow:0 0 0 1px #090d10}
"""


def replace_once(page, old, new):
    if page.count(old) != 1:
        raise ValueError(f"Unexpected preview structure at {old[:36]}")
    return page.replace(old, new)


def render(scenarios, native, *, source=None):
    """Create a file-only replay. Manual injection remains a separate visual study."""
    page = original(source)
    mode = "GNU MN10300 + Python" if native else "Python model"
    payload = json.dumps(dict(scenarios=scenarios), separators=(",", ":"), allow_nan=False)
    payload = payload.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    line = next(s for s in page.splitlines() if s.startswith("const replayData="))
    page = replace_once(page, line, "const replayData=" + payload + ";")
    script = ("const lockCatalogue=" + json.dumps(NOTICES["enu"]) + ";\n"
              + (HERE / "notice.js").read_text())
    for old, new in (
        ("</style>", NOTICE_STYLE + "</style>"),
        ('<aside id="shortcuts">', NOTICE_CONTROLS + '\n<aside id="shortcuts">'),
        ("function applyConditions(){", script + "\nfunction applyConditions(){\n clearNotice();"),
        ("presets[distance],status);", "presets[distance],status);\n"
         "  if(!lockNotice.hidden) out.append(lockNotice);"),
        ("out.hidden=state.value==='Off';", "out.hidden=state.value==='Off';\n"
         " find('blockFocus').disabled=find('blockButton').disabled=!['Ready','Focusing'].includes(state.value);"),
        (" settings.showModal();", " clearNotice();\n settings.showModal();"),
        (" panel.showModal();", " clearNotice();\n panel.showModal();"),
        ("function setView(evf){", "function setView(evf){\n checkNotice(noticeGeneration);"),
        (" else pause();\n render();", " else pause();\n clearNotice();\n render();\n"
         " if(frame.notice) showNotice(frame.notice,frame.remaining);"),
        ("PEN-F · Snap Focus preview", "PEN-F · Offline integration"),
        ('<meta charset="utf-8">', '<meta charset="utf-8">\n<meta http-equiv="Content-Security-Policy" '
         'content="default-src \'none\'; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'; '
         'base-uri \'none\'; form-action \'none\'">'),
        ("Python model · Synthetic inputs", mode + " · Synthetic inputs"),
        ("Recorded from the offline session model.", "Controller replay with simulated lens evidence."),
        ("'Exit replay':'Replay session'", "'Explore controls':'Controller replay'"),
        ("<div id=\"manual\">", '<div id="manual"><p><strong>Visual sandbox</strong> · '
         'States here are injected manually. Return to Controller replay for measured software results.</p>'),
        ("</script>", "find('run').click();\n</script>"),
    ):
        page = replace_once(page, old, new)
    return page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Local copy of the exact pinned UI file")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--native", action="store_true", help="Run the controller and stock probes")
    mode.add_argument("--controller-only", action="store_true", help="Use GNU libsim without firmware")
    parser.add_argument("out", type=Path, help="New .html file")
    args = parser.parse_args()
    if args.out.suffix.lower() != ".html" or args.out.exists():
        parser.error("Choose a new .html file")
    if args.native:
        verify_stock()
    elif args.controller_only:
        from evidence import verify_engine
        verify_engine()
    native = args.native or args.controller_only
    scenarios = all_scenarios(native, stock=args.native)
    page = render(scenarios, native, source=args.source)
    with args.out.open("x", encoding="utf-8") as output:
        output.write(page)
    print(f"{len(scenarios)} scenarios in {args.out}")


if __name__ == "__main__":
    main()
