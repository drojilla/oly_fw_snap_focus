"""Check the PEN-F 3101 offline integration without changing any input or baseline."""

import argparse
import json
from pathlib import Path
import unittest

from browser import check_dom, check_page
from evidence import ENGINE_SHA256, digest, hsl_sources, stock_checks, summary, verify_engine, verify_stock
from lab import DEMO, Lab
from lab_paths import FOCUS, HERE, ROOT, TOOLS
from native_controller import controller
from preview import REVISION, UI_HASH, MissingUI, all_scenarios, render
from protocol import EVENT_WORDS, STATE_WORDS
from routing import routing
from traces import scenarios

BASELINE = HERE / "integration-evidence.json"
STOCK_REPORT = HERE / "stock-evidence.json"
MODEL = ("snap_focus_calibration", "snap_focus_controller", "snap_focus_model", "snap_focus_session",
         "snap_focus_ui", "snap_focus_locks", "snap_focus_notices", "focus_trace", "focus_replay")
PROBES = ("a3", "callbacks", "display", "landmarks", "native", "signals", "status", "transport")
TOOLS_USED = ("emulator", "probe", "capture_transition_probe", "color_controls_probe",
              "input_recovery_probe", "profile_context_probe")


def fingerprints(files):
    return {str(path.relative_to(ROOT)): digest(path.read_bytes()) for path in files}


def compare(actual, expected, label):
    if actual == expected:
        return
    if isinstance(actual, dict) and isinstance(expected, dict):
        for key in sorted(set(actual) | set(expected)):
            if key not in actual or key not in expected:
                raise AssertionError(f"Different keys in {label} at {key}")
            compare(actual[key], expected[key], f"{label}.{key}")
    raise AssertionError(f"Mismatch in {label}")


def compare_section(actual, expected, label):
    """When the page is absent, still check every model frame and other digest."""
    if actual["display"].get("status") == "skipped":
        display = dict(actual["display"])
        del display["status"], display["reason"]
        baseline = {k: v for k, v in expected["display"].items() if k not in ("sha256", "views")}
        actual = dict(actual, display=display)
        expected = dict(expected, display=baseline)
    compare(actual, expected, label)


def check_controller(native):
    traces = scenarios(native)
    return dict(groups={key: summary(rows) for key, rows in traces.items()},
                scenarios=sum(len(v) for v in traces.values()),
                events=sum(row["events"] for group in traces.values() for row in group))


def check_routing(native):
    return {key: summary(rows) for key, rows in routing(native).items()}


def check_screen(frames, native, source, *, require_page=False):
    result = dict(frames=sum(map(len, frames.values())), scenarios=summary(frames))
    try:
        page = render(frames, native, source=source)
    except MissingUI as exc:
        if require_page:
            raise MissingUI(f"--browser requires the pinned UI. {exc}") from exc
        return dict(result, status="skipped", reason=str(exc)), None
    result.update(sha256=digest(page.encode("utf-8")), views=check_dom(page, frames)["count"])
    return result, page


def demonstration(native):
    lab = Lab(native)
    for command in DEMO:
        lab.step(command)
    return dict(frames=summary(lab.frames), events=lab.body.trace.record())


def run(native=False, source=None, browser=None, log=print, *, controller_only=False):
    """Return canonical results. No report or preview is written by this function."""
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    files = sorted(p for p in HERE.iterdir() if p.suffix in (".py", ".js")
                   and not p.name.startswith("test_"))
    files.extend((HERE / "afl_assignments/languages.py", HERE / "nominal-presets.json"))
    local = dict(
        integration_sources=fingerprints(files),
        model_sources=fingerprints(FOCUS / f"{name}.py" for name in MODEL),
        hsl_sources=summary(hsl_sources()),
        ui_revision=REVISION, ui_sha256=UI_HASH,
        controller=dict(sha256=digest(controller()), size=len(controller()),
                        event_bytes=EVENT_WORDS.size, state_bytes=STATE_WORDS.size),
        traces=check_controller(False), routing=check_routing(False), demo=demonstration(False),
    )
    frames = all_scenarios()
    require_page = browser is not None
    local["display"], page = check_screen(frames, False, source, require_page=require_page)
    log(f"Model passed {local['traces']['scenarios']} scenarios, {local['traces']['events']} events, "
        f"{local['display']['frames']} display frames.")
    if page is None:
        log(f"LCD/EVF rendering skipped. {local['display']['reason']}")
    else:
        log(f"Checked {local['display']['views']} LCD/EVF views.")
    report = {"offline": local}
    if native:
        verify_stock()
    if native or controller_only:
        verify_engine()
        log("Checking the isolated controller and virtual controls on GNU MN10300.")
        isolated = dict(engine_sha256=ENGINE_SHA256, traces=check_controller(True),
                        routing=check_routing(True))
        compare(isolated["traces"], local["traces"], "controller")
        compare(isolated["routing"], local["routing"], "routing")
        virtual_frames = all_scenarios(True, stock=False)
        compare(virtual_frames, frames, "controller display")
        isolated["display"], page = check_screen(virtual_frames, True, source, require_page=require_page)
        report["controller"] = isolated
    if native:
        from coexist import regressions
        probes = [FOCUS / f"check_focus_{name}.py" for name in PROBES]
        probes.extend(TOOLS / f"penf_{name}.py" for name in TOOLS_USED)
        observed = dict(sources=fingerprints(probes))
        log("Checking stock snapshots, translation and lens evidence.")
        stock = stock_checks()
        compare(stock, json.loads(STOCK_REPORT.read_text()), "SF-013")
        observed["stock_evidence"] = summary(stock)
        observed["demo"] = demonstration(True)
        compare(observed["demo"], local["demo"], "interactive console")
        log("Comparing the end-to-end replay, frame by frame.")
        actual_frames = all_scenarios(True)
        compare(actual_frames, frames, "display frames")
        observed["display"], page = check_screen(actual_frames, True, source, require_page=require_page)
        compare(observed["display"], isolated["display"], "stock and simulated display")
        observed["regressions"] = {}
        for name, result in regressions():
            log(f"{name} passed {result['cases']} checks.")
            observed["regressions"][name] = result
        compare(fingerprints(probes), observed["sources"], "probe sources after run")
        report["native"] = observed
    if require_page:
        results = check_page(page, frames, browser)
        for row in results:
            log(f"Chromium passed {row['count']} views at {row['width']} px.")
    compare(fingerprints(FOCUS / f"{name}.py" for name in MODEL),
            local["model_sources"], "model sources after run")
    compare(fingerprints(files), local["integration_sources"], "integration sources after run")
    return report


def write_report(path, report):
    with path.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2, sort_keys=True, allow_nan=False)
        file.write("\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--native", action="store_true", help="Run pinned stock and GNU checks")
    mode.add_argument("--controller-only", action="store_true", help="Run GNU checks without firmware")
    parser.add_argument("--source", type=Path, help="Local copy of the exact pinned UI file")
    parser.add_argument("--browser", type=Path, help="Also test with this local Chromium executable")
    parser.add_argument("--report", type=Path, help="Write verified results to a new JSON file")
    args = parser.parse_args()
    if args.report and (args.report.suffix.lower() != ".json" or args.report.exists()):
        parser.error("Choose a new .json file")
    if not __debug__:
        parser.error("Run with Python assertions enabled")
    tests = unittest.defaultTestLoader.discover(str(HERE), pattern="test_*.py")
    if not unittest.TextTestRunner().run(tests).wasSuccessful():
        raise SystemExit(1)
    expected = json.loads(BASELINE.read_text())
    try:
        actual = run(args.native, args.source, args.browser, log=lambda s: print(s, flush=True),
                     controller_only=args.controller_only)
    except MissingUI as exc:
        parser.error(str(exc))
    for section, result in actual.items():
        compare_section(result, expected[section], section)
    if args.report:
        write_report(args.report, actual)
    if any(item["display"].get("status") == "skipped" for item in actual.values()):
        print("All non-rendering digests matched. LCD/EVF rendering skipped. "
              "No device I/O or firmware output.")
    else:
        print("All requested digests matched. No device I/O or firmware output.")


if __name__ == "__main__":
    main()
