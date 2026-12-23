"""Reproduce the PEN-F 3101 space study. Output only measurements and hashes."""

import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path.insert(0, str(LAB))

import verify
from evidence import FOCUS, ROOT, STOCK, digest, summary, verify_stock
from protocol import EVENT_WORDS, STATE_WORDS
from variants.audit import checked, supplements
import budget
import catalogue
import compact
import supply

MANIFEST = "e5d33058884c8bb6e078fb1033256e1f7d8734a267496310f527ba401ccf91ae"
BASELINE = "002f0908ea519ed3eb1ba30ee85d8bdc6bdae8ef882e8e2ec6fa13d5f3527ab4"


def measurements():
    original, graph = compact.build()
    verify.compare(original, verify.controller(), "copy of original isolated function")
    baseline = dict(size=len(original), sha256=digest(original), event_bytes=EVENT_WORDS.size,
                    state_bytes=STATE_WORDS.size)
    variants = {}
    for name in ("inline", "table"):
        table = name == "table"
        code, emitter = compact.build(short=True, share=True, table=table)
        variants[name] = dict(size=len(code), sha256=digest(code), short=emitter.short,
                              via_shared_jump=emitter.shared, stack_mapping=12 if table else 8,
                              ro_bytes=len(compact.ROWS) if table else 0)
    return dict(baseline=baseline, variants=variants, split=compact.split_cost(graph),
                short_only_bytes=len(compact.build(short=True)[0]),
                table_sha256=digest(compact.ROWS))


def differential(offline, measurements):
    model = dict(traces=verify.check_controller(False), routing=verify.check_routing(False),
                 frames=verify.summary(verify.all_scenarios(False)))
    expected = dict(traces=offline["traces"], routing=offline["routing"],
                    frames=offline["display"]["scenarios"])
    verify.compare(model, expected, "Python scenario baseline")
    outcomes = {}
    for name, row in measurements["variants"].items():
        table = name == "table"
        code, _ = compact.build(short=True, share=True, table=table)
        verify.compare(digest(code), row["sha256"], name)
        actual, stats = compact.replay(code, table)
        verify.compare(actual, model, name)
        outcomes[name] = dict(**stats, sha256=summary(actual)["sha256"])
    return dict(model_sha256=summary(model)["sha256"], outcomes=outcomes,
                scenarios=model["traces"]["scenarios"], events=model["traces"]["events"],
                routing=sum(group["cases"] for group in model["routing"].values()),
                display_frames=offline["display"]["frames"])


def site_windows(main, rows):
    """Fingerprint landmarks. Eight bytes identify context, never a patch extent."""
    windows = {}
    for section, roles in budget.OBSERVATIONS.items():
        row = rows[section-1]
        for role, address in roles.items():
            assert int(row["destination"], 16) <= address < address + 8 <= int(row["end"], 16)
            start = address - supply.BASE
            windows[role] = dict(section=section, start=hex(address), end=hex(address + 8),
                                 sha256=digest(main[start:start+8]))
    return windows


def sources():
    files = [HERE / name for name in ("probe.py", "compact.py", "budget.py", "catalogue.py", "supply.py")]
    files += [LAB / name for name in ("variants/audit.py", "afl_assignments/languages.py",
                                      "afl_assignments/evidence.json",
                                      "native_controller.py", "mn103.py", "protocol.py", "traces.py")]
    files += [ROOT / "tools" / f"penf_{name}.py" for name in (
        "emulator", "probe", "boot_emulator", "diagnostic_lifetime_probe", "code_space_audit",
        "code_space_load_probe")]
    files += [FOCUS / "snap_focus_calibration.py", FOCUS / "snap_focus_ui.py",
              FOCUS / "snap_focus_notices.py", FOCUS / "calibration_loading/calibration_file.py",
              FOCUS / "calibration_loading/evidence.json"]
    return verify.fingerprints(files)


def report():
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    checked(FOCUS / "firmware-decode-manifest.json", MANIFEST)
    offline = json.loads(checked(verify.BASELINE, BASELINE))["offline"]
    fingerprints = sources()
    measurements_now = measurements()
    verify.compare(measurements_now["baseline"], offline["controller"], "controller ABI")
    pins = verify_stock()
    blocks = supply.inputs()
    extra = supplements([], blocks["0x100"])
    pins.update(stock_manifest_sha256=MANIFEST, container_provenance=STOCK,
                integration_sha256=BASELINE, components={k: digest(v) for k, v in blocks.items()},
                supplemental_windows=sum(v["count"] for v in extra.values()),
                sources=fingerprints)
    data = supply.survey(blocks)
    rows = data["sections"]
    sites = site_windows(blocks["0x100"], rows)
    costs = {"en": budget.planning(rows, measurements_now["variants"]["inline"]["size"])}
    glyphs = catalogue.glyphs()
    comparison = differential(offline, measurements_now)
    verify.compare(sources(), fingerprints, "study inputs after run")
    return dict(base="96d102dc3ad1f031f4fafb31e005f5f7c33f5db5", inputs=pins,
                controller=measurements_now, differential=comparison, supply=data,
                observation_windows=sites, estimates=costs, glyphs=glyphs,
                writable_estimate=budget.ram(STATE_WORDS.size, EVENT_WORDS.size),
                physical_tests=0, release_qualified=False, hybrid_qualified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="Compare without writing")
    args = parser.parse_args()
    output = json.dumps(report(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.compare:
        if output.encode() != (HERE / "evidence.json").read_bytes():
            raise SystemExit("Code space study differs from saved evidence")
        print("Code space evidence matches byte for byte.")
    else:
        sys.stdout.write(output)


if __name__ == "__main__":
    main()
