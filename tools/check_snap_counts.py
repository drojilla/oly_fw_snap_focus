"""Check the current PEN-F summaries against discovered tests and pinned reports."""

import json
from pathlib import Path
import re
import sys
import unittest


def discover(directory):
    loader = unittest.TestLoader()
    suite = loader.discover(str(directory), pattern="test_*.py")
    if loader.errors:
        raise SystemExit("\n".join(loader.errors))
    return suite


def skipped_images(suite):
    """With site packages disabled, count both class and method Pillow skips."""
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from skipped_images(test)
        elif any("Pillow" in getattr(item, "__unittest_skip_why__", "")
                 for item in (test, getattr(test, test._testMethodName))):
            yield test


def check(page, *phrases):
    text = " ".join(page.read_text(encoding="utf-8").split())
    for phrase in phrases:
        if not re.search(r"(?<![\d,])" + re.escape(phrase) + r"(?!\w)", text):
            raise SystemExit(f"{page} is missing the current figure or link {phrase!r}")


def main():
    if not sys.flags.no_site:
        raise SystemExit("Run python3 -B tools/ci_offline.py published_counts to count Pillow skips")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research/penf_snap_integration"))
    from lab_paths import FOCUS, HERE, ROOT
    from snap_flow.check import EXPECTED, WIDTHS
    from test_contract_oracle import histories
    from verify import BASELINE

    lengths = [len(events) for _, _, events in histories()]
    focus = discover(FOCUS)
    images = sum(1 for _ in skipped_images(focus))
    common = (f"{focus.countTestCases()} main tests",
              f"{len(lengths):,} synthetic histories and {sum(lengths):,} steps")
    check(FOCUS / "README.md", *common, f"{discover(HERE).countTestCases()} unit tests",
          f"{images} image tests")

    ready = json.loads((HERE / "readiness/coverage.json").read_text())
    steps = ready["adapter_inputs"]["steps"]
    per_history, remainder = divmod(steps, ready["histories"])
    if remainder:
        raise SystemExit("Readiness input total is not a whole number of steps per history")
    report = json.loads(BASELINE.read_text())["controller"]
    trace, display = report["traces"], report["display"]
    browser = (f"{sum(EXPECTED.values())} agreed mockup views",
               f"{display['views']} historical LCD/EVF views",
               f"{WIDTHS[0]}, {WIDTHS[1]} and {WIDTHS[2]} px")
    check(ROOT / "docs/tooling/OFFLINE_CHECKS.md", *browser)
    check(HERE / "README.md", *browser)
    readiness = (f"{ready['events']:,} events per path", f"{ready['histories']:,} histories",
                 f"{per_history} paired inputs", f"{steps:,} additional steps")
    check(HERE / "readiness/PLAN.md", *readiness)
    replay = (*readiness, f"{trace['scenarios']:,} scenarios and {trace['events']:,} events",
              f"](../penf_snap_integration/{BASELINE.name})")
    check(FOCUS / "OFFLINE-PLAN.md", *common, *replay, f"{images} image tests")

    space = HERE / "code_space"
    # The lens, size and symbol figure in OFFLINE_CHECKS.md must match discovery,
    # and its parenthetical total must equal the per-step table on the same page.
    loader = unittest.TestLoader()
    lens_size_symbol = sum(loader.discover(str(space), pattern=pattern).countTestCases()
                           for pattern in ("test_lens_layouts.py", "test_symbols.py"))
    if loader.errors:
        raise SystemExit("\n".join(loader.errors))
    offline = ROOT / "docs/tooling/OFFLINE_CHECKS.md"
    table_total = sum(int(n) for n in re.findall(
        r"^\| `\w+` \| (\d+) \|", offline.read_text(encoding="utf-8"), re.M))
    check(offline, f"{lens_size_symbol} lens layout, native size and adapter tests",
          f"{table_total} tests counting each suite once")
    controller = json.loads((space / "evidence.json").read_text())["controller"]
    original = controller["baseline"]["size"]
    inline = controller["variants"]["inline"]["size"]
    layouts = json.loads((space / "linked.json").read_text())["layouts"]
    status = FOCUS / "SNAP-FOCUS-STATUS.md"
    check(status, *common, *replay, *browser,
          f"{display['frames']} frames and {display['views']} LCD/EVF views",
          f"measures {inline:,} bytes", f"measures {original:,} bytes")
    for name, label in (("first", "BIN"), ("hybrid", "SD option A")):
        sections = layouts[name]["sections"]
        margins = [row["slack"] for row in sections.values()]
        used, left = sections["8"]["bytes"], sections["8"]["slack"]
        capacity = used + left
        check(status, f"{sum(margins):,} bytes for {label}", f"{min(margins)} bytes left",
              f"{used:,} bytes after alignment", f"leaving {left} bytes",
              f"{capacity:,}-byte interior by {original - capacity} bytes")
    adapters = json.loads((space / "native_adapters.json").read_text())
    calls = sum(row["cases"]["calls"] for row in adapters["links"].values())
    sweep = adapters["links"]["2"]["cases"]["sweep"]
    calls += sweep["calls"]
    two = json.loads((space / "lens_layouts.json").read_text())["layouts"]["2"]["native_sd_a"]
    stock = json.loads((space / "symbols.json").read_text())
    outcomes = stock["counts"]
    unbound = {row["bound_link"]["unbound_sites"] for row in adapters["links"].values()}
    if len(unbound) != 1:
        raise SystemExit("Unbound call sites differ between lens layouts")
    # Round 64 changed the measured and estimated byte totals, the margin and the
    # replay call count, so its report owns the live adapter figures. The earlier
    # round reports and the shared status page keep their own historical numbers.
    check(HERE / "ROUND-64.md", f"{calls:,} simulator calls",
          f"{sum(sweep['pairs'].values()):,} distinct pairs",
          f"{outcomes['resolved']} resolved", f"{outcomes['candidate']} candidates",
          f"{outcomes['not found']} not found", f"{unbound.pop()} unbound call sites",
          f"{two['measured']:,} measured bytes", f"{two['estimated']:,} estimated bytes",
          f"{two['margin_with_estimates']} bytes overall",
          f"{two['sections']['1']['measured_margin']} bytes free in section 1",
          f"{two['sections']['1']['margin_with_estimates']} bytes after estimates",
          f"{len(stock['strings'])} searched fragments")
    print(f"Published counts match discovery, generated histories, browser checks and {BASELINE.name}.")


if __name__ == "__main__":
    main()
