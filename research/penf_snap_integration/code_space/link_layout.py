"""Link detached Snap sections in memory and measure GNU MN10300 captures."""

import argparse
from dataclasses import replace
import json
from struct import pack

from probe import HERE, budget, catalogue, checked, compact, digest, measurements, sources, verify
from penf_emulator import INITIAL_SP, Region, execute
from protocol import Event, Op, State, Status

STUDY = "ffe4d6a8538b77209fa2d47f9c70f6fa656d89f0a7eb3d71c09a547fb7d205dd"


def study():
    report = json.loads(checked(HERE / "evidence.json", STUDY))
    checked(verify.BASELINE, report["inputs"]["integration_sha256"])
    verify.compare(sources(), report["inputs"]["sources"], "study sources")
    verify.compare(measurements(), report["controller"], "compact copies")
    rows = report["supply"]["sections"]
    plan = report["estimates"]["en"]
    verify.compare(budget.planning(rows, report["controller"]["variants"]["inline"]["size"]),
                   plan, "section groups")
    return {str(r["section"]): r["budget"] for r in rows if r["budget"]}, plan


def pool(strings):
    """Use byte offsets relative to the first terminated UTF-16LE string."""
    text, offsets = bytearray(), bytearray()
    for message in strings:
        offsets.extend(pack("<H", len(text)))
        text.extend((message + "\0").encode("utf-16le"))
    return bytes(text), bytes(offsets)


def components():
    messages, offsets = pool(catalogue.MESSAGES)
    return dict(controller=compact.build(short=True, share=True)[0],
                messages=messages, offsets=offsets, heading=pool([catalogue.HEADING])[0],
                labels=pool(catalogue.DISTANCES)[0], other_states=b"".join(pool(catalogue.ERRORS)),
                experimental=b"".join(pool(catalogue.SD)))


def parts(plan, design):
    """Materialize real literals and code. Zero reservations have no behavior."""
    low = plan["low"]
    sizes = {k: v for group in ("code", "ro", "sd_code", "sd_ro") for k, v in low[group].items()}
    data = components()
    return {key: {item: data[item] if item in data else bytes(sizes[item])
                  for item in group["items"]} for key, group in plan[design]["sections"].items()}


def assemble(bounds, groups):
    linked = {}
    for key, items in groups.items():
        block = bytearray()
        for part in items.values():
            block.extend(part)
            block.extend(bytes(-len(block) % 4))
        linked[key] = (int(bounds[key]["start"], 16), bytes(block))
    return linked


def measure(bounds, sections):
    """Check each observed extent before crediting any aggregate margin."""
    verify.compare(set(sections), set(bounds), "section set")
    rows = {}
    for key, (address, data) in sections.items():
        tail = bounds[key]
        verify.compare(address, int(tail["start"], 16), f"section {key} origin")
        slack = int(tail["end"], 16) - address - len(data)
        if slack < 0:
            raise ValueError(f"Section {key} exceeds its interior by {-slack} bytes")
        rows[key] = dict(bytes=len(data), slack=slack, sha256=digest(data))
    return rows


def call(regions, *, table=False, sd=False):
    """Resolve the synthetic caller's signed displacement to the linked copy."""
    state = State(last_seq=2, session=1, switch_seq=2, clear=1, available=127, sd=int(sd), levels=0)
    event = Event(Op.START, 3, 1, session=1, calibration_session=1, mm=2000,
                  calibration_mm=2000, target=100, deadline=2)
    inputs, regs, stop = compact.native.inputs_for(state, event)
    caller, _, context, source, stack = inputs
    frame = compact.SAVE_A2 if table else caller.data[-2:]
    target = regions["code" if table else "8"].address
    wrapper = caller.data[:1] + pack("<i", target - caller.address) + frame
    if table:
        stack = replace(stack, address=INITIAL_SP - 8, data=bytes(12))
    result = execute([replace(caller, data=wrapper), context, source, stack, *regions.values()],
                     regs, stop, limit=500)
    updated = compact.native.check_return(result)
    verify.compare(result["engine_sha256"], verify.ENGINE_SHA256, "GNU engine")
    expected = replace(state, status=Status.PENDING, last_seq=3, attempt=3, field=400,
                       clear_at_selection=2, target=100, tolerance=1, deadline=2, now=1)
    verify.compare(updated, expected, "synthetic 2 m request")
    captured = {m["name"]: (m["address"], bytes.fromhex(m["hex"]))
                for m in result["memory"] if m["name"] != context.name}
    verify.compare(captured, {key: (r.address, r.data) for key, r in regions.items()}, "GNU captures")
    return captured, result["completed"]


def report():
    bounds, plan = study()
    verify.verify_engine()
    layouts = {}
    for design in ("first", "hybrid"):
        linked = assemble(bounds, parts(plan, design))
        measure(bounds, linked)
        regions = {k: Region(k, address, data, "rx" if k == "8" else "r", True)
                   for k, (address, data) in linked.items() if data}
        captured, steps = call(regions, sd=design == "hybrid")
        # GNU cannot map an empty buffer. BIN leaves section 6 unused.
        captured.update({k: row for k, row in linked.items() if not row[1]})
        rows = measure(bounds, captured)
        for key, row in rows.items():
            for field in ("bytes", "slack"):
                verify.compare(row[field], plan[design]["sections"][key][field],
                               f"{design} section {key} {field}")
        layouts[design] = dict(sections=rows, steps=steps)
    # This alternative retains its existing synthetic map, outside both designs.
    code = compact.build(short=True, share=True, table=True)[0]
    table, steps = call({"code": Region("code", compact.native.CODE, code, "rx", True),
                         "rows": Region("rows", compact.TABLE, compact.ROWS, "r", True)}, table=True)
    return dict(study_sha256=STUDY, source_sha256=digest((HERE / "link_layout.py").read_bytes()),
                engine_sha256=verify.ENGINE_SHA256, layouts=layouts,
                table=dict(code_bytes=len(table["code"][1]), ro_bytes=len(table["rows"][1]), steps=steps),
                qualified=False, physical_tests=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    output = json.dumps(report(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.compare:
        if output.encode() != (HERE / "linked.json").read_bytes():
            raise SystemExit("Linked section captures differ from saved evidence")
        print("Linked section captures match byte for byte.")
    else:
        print(output, end="")
