#!/usr/bin/env python3
"""Run all PEN-F 3101 offline CI checks, or one named workflow step."""

import argparse
from pathlib import Path
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
FOCUS = Path("research/penf_snap_focus")
LAB = Path("research/penf_snap_integration")
UI = Path("docs/focus/pen-f/prototype/index.html")


def python(*args, cwd=ROOT):
    subprocess.run([sys.executable, "-B", *args], cwd=cwd, check=True)


def exclusions():
    # Keep the same scope even in worktrees with private inputs.
    print("SKIP tools/run_checks.py --native and remaining native tests/ cases"
          " (stock 3101 or GNU MN10300 required)")
    print("SKIP run_focus_checks.sh without --offline or with --compare"
          " (check_focus_landmarks.py needs stock 3101, check_focus_native.py also needs GNU)")
    for probe in ("deferred_switches/probe.py", "fn_release/probe.py", "storage/probe.py",
                  "calibration_loading/probe.py", "clutch_source/probe.py", "clutch_source/focus_queue.py",
                  "coexistence_stock/probe.py",
                  "afl_assignments/probe.py", "afl_assignments/sleep.py", "afl_assignments/two_keys.py",
                  "code_space/probe.py", "check_focus_rendering.py", "menu_trace/probe.py"):
        print(f"SKIP {probe} --compare (stock 3101 and GNU MN10300 required)")
    print("SKIP code_space/link_layout.py --compare (GNU MN10300 simulator required)")
    print("SKIP code_space/lens_layouts.py --compare (GNU MN10300 simulator required)")
    print("SKIP code_space/native_sizes.py --build ... --compare (GNU MN10300 binutils required)")
    print("SKIP code_space/native_adapters.py --compare (pinned GNU binutils and simulator required)")
    print("SKIP code_space/symbols.py --compare (stock 3101 and pinned GNU objdump required)")
    print("SKIP menu_trace/overlay.py --gnu and --compare (stock 3101 and GNU MN10300 required)")
    print("SKIP verify.py --native (stock 3101 and GNU MN10300 required)")
    print("SKIP verify.py --controller-only (GNU MN10300 required even without stock)")
    print("SKIP test_records.py --native (GNU MN10300 required even without stock)")
    print("SKIP browser (snap-flow.html and historical index.html are opt-in,"
          " require chrome-headless-shell on PATH)")


def upstream():
    python("tools/run_checks.py")


def contracts():
    # These three tests share modules with fixtures that require stock or GNU.
    python("-m", "unittest", "-v",
           "test_penf_sd_dependencies.SDClientTests."
           "test_initial_watchdog_is_owned_by_existing_boot_model",
           "test_penf_section_completion.SectionCompletionProtocolTests."
           "test_driver_preserves_inherited_class_contract_and_restores_bindings",
           "test_penf_semaphore_release.SemaphoreReleaseTests."
           "test_driver_retains_class_interface_and_restores_original_bindings",
           cwd=ROOT / "tests")


def loopback():
    python("-m", "unittest", "discover", "-s", "tests", "-p", "check_loopback.py", "-v",
           cwd=ROOT / "camera_client")


def tooling():
    python("-S", "tests/test_ci_offline.py", "-v")
    python("-S", "tests/test_build_mn103_emulator.py", "-v")


def deferred_switches():
    python("-S", FOCUS / "deferred_switches/test_evidence.py", "-v")


def fn_release():
    python("-S", FOCUS / "fn_release/test_evidence.py", "-v")


def storage():
    python("-S", FOCUS / "storage/test_evidence.py", "-v")


def calibration_loading():
    python("-S", FOCUS / "calibration_loading/test_evidence.py", "-v")
    python("-S", FOCUS / "calibration_loading/test_profiles.py", "-v")
    python("-S", FOCUS / "calibration_loading/test_lens_roster.py", "-v")
    python("-S", FOCUS / "calibration_loading/test_lens_identity.py", "-v")
    python("-S", FOCUS / "calibration_loading/test_identity_selection.py", "-v")


def clutch_source():
    python("-S", FOCUS / "clutch_source/test_evidence.py", "-v")
    python("-S", FOCUS / "clutch_source/test_focus_queue.py", "-v")


def coexistence_stock():
    python("-S", LAB / "coexistence_stock/test_evidence.py", "-v")


def afl_assignments():
    python("-S", LAB / "afl_assignments/test_evidence.py", "-v")


def variants():
    python("-S", LAB / "variants/test_evidence.py", "-v")


def code_space():
    python("-S", LAB / "code_space/test_evidence.py", "-v")
    python("-S", LAB / "code_space/test_lens_layouts.py", "-v")
    python("-S", LAB / "code_space/test_symbols.py", "-v")


def rendering():
    python(FOCUS / "test_focus_rendering.py", "-v")


def physical():
    python("-S", FOCUS / "physical/test_focus_chart.py", "-v")
    python("-S", FOCUS / "physical/test_verify_silent_client.py", "-v")
    python("-S", FOCUS / "physical/test_shell_cmd.py", "-v")
    python("-S", FOCUS / "physical/test_phase4_lumix_move.py", "-v")


def focus():
    # Check the interpreter used by the shell runner, which otherwise skips image tests.
    subprocess.run(["python3", "-B", "-c", "from PIL import Image"], check=True)
    subprocess.run(["sh", FOCUS / "run_focus_checks.sh", "--offline"], cwd=ROOT, check=True)


def timing():
    python("-S", FOCUS / "focus_trace.py", FOCUS / "synthetic-timed-events.csv")


def interruption_order():
    python("-m", "unittest", "-v",
           "test_body.LensSafety.test_every_interruption_position_and_delivery_gap",
           cwd=ROOT / LAB)


def lock_sequences():
    python("-m", "unittest", "-v", "test_lock_sequences", cwd=ROOT / LAB)


def integration():
    # An explicit page makes missing UI evidence an error instead of a rendering skip.
    python(LAB / "verify.py", "--source", UI)


def contract_oracle():
    python("-m", "unittest", LAB / "test_contract_oracle.py")


def browser():
    shell = shutil.which("chrome-headless-shell")
    pages = "snap-flow.html and historical index.html"
    if not shell:
        print(f"SKIP browser ({pages}, chrome-headless-shell missing from PATH)")
        return
    # Check startup separately so a real layout or integration failure still fails.
    with tempfile.TemporaryDirectory(prefix="penf-browser-") as profile:
        try:
            subprocess.run([shell, "--headless", "--no-first-run", "--disable-background-networking",
                            "--disable-gpu", f"--user-data-dir={profile}", "--dump-dom", "about:blank"],
                           capture_output=True, timeout=15, check=True)
        except (OSError, subprocess.SubprocessError) as error:
            print(f"SKIP browser ({pages}, chrome-headless-shell could not start: {error})")
            return
    print("Checking the pinned historical index.html replay", flush=True)
    python(LAB / "verify.py", "--browser", shell)
    print("Checking the agreed snap-flow.html design", flush=True)
    python("-S", LAB / "snap_flow/check.py", "--browser", shell)


def published_counts():
    python("-S", "tools/check_snap_counts.py")


def links():
    """Check local inline Markdown links and heading fragments against tracked paths."""
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT, text=True)
    files = set(paths.rstrip("\0").split("\0"))
    targets = files | {str(parent) for path in files for parent in Path(path).parents}
    documents = {}
    anchors = {}
    for path in sorted(files):
        if not path.endswith(".md"):
            continue
        # Proposed index entries in fenced examples are relative to other files.
        source = (ROOT / path).read_text(encoding="utf-8")
        body = re.sub(r"^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?^ {0,3}\1[ \t]*$",
                      "", source, flags=re.MULTILINE | re.DOTALL)
        documents[path] = re.sub(r"`[^`\n]+`", "", body)
        anchors[path] = {re.sub(r"[^\w -]", "", title.lower()).strip().replace(" ", "-")
                         for title in re.findall(r"^#{1,6} +(.+)$", body, re.MULTILINE)}

    count = fragments = 0
    broken = []
    for path, body in documents.items():
        for link in re.findall(r"\]\(([^)\s]+)\)", body):
            url = urlsplit(link)
            if url.scheme or url.netloc:
                continue
            count += 1
            target = path
            if url.path:
                target = posixpath.normpath(posixpath.join(posixpath.dirname(path), unquote(url.path)))
            fragment = unquote(url.fragment)
            if fragment:
                fragments += 1
            if (target not in targets or not (ROOT / target).exists()
                    or (fragment and fragment not in anchors.get(target, ()))):
                broken.append(f"{path} -> {link}")
    if broken:
        raise SystemExit("Broken local links\n" + "\n".join(broken))
    print(f"Checked {count} local links including {fragments} fragments "
          f"in {len(documents)} Markdown files.")


WORKFLOW = (
    exclusions, upstream, contracts, loopback, tooling, deferred_switches, fn_release,
    storage, calibration_loading, clutch_source, coexistence_stock, afl_assignments, variants,
    code_space, rendering, physical, focus, timing, interruption_order, integration, published_counts, links,
)


def main():
    checks = {fn.__name__: fn for fn in (*WORKFLOW, browser, lock_sequences, contract_oracle)}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", nargs="?", choices=checks,
                        help="Run one check. The local browser check is opt-in.")
    args = parser.parse_args()
    for check in ([checks[args.check]] if args.check else WORKFLOW):
        name = check.__name__
        print(f"Running {name}", flush=True)
        try:
            check()
        except subprocess.CalledProcessError as error:
            raise SystemExit(f"{name} failed with exit code {error.returncode}") from error


if __name__ == "__main__":
    main()
