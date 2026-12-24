"""Measure detached Snap v1 MN10300 adapters and replay their closed routines."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
from struct import pack
from tempfile import TemporaryDirectory

import native_sizes as old
import lens_layouts as lenses
import link_layout as link
from binutils_check import literals
from penf_emulator import Region
from probe import FOCUS, HERE, LAB, budget, checked, digest, verify
from snap_focus_locks import ARROWS, CUSTOM, REMAP, SHORTCUTS, SOURCES

SAVED = HERE / "native_adapters.json"
SYMBOLS = HERE / "symbols.json"
ASSEMBLY = ("profiles", "presentation", "adapters")
PARTIAL_LD = ["-r", "--no-relax", "--fatal-warnings"]
# GNU ld gives every name that stays unbound a zero target in this link only.
BOUND_LD = ["--no-relax", "--fatal-warnings", "--unresolved-symbols=ignore-all"]
# Round 63 binds only names that symbols.json resolves. The rest stay unbound.
STOCK_SITES = {"reader": "file_client_60ab6162"}
EXTERNAL = {
    "identity": "need_mount_snapshot",
    "notice": "need_ui_tick",
    "reader": "need_idle_worker need_copy_and_eof",
    "guards": "need_lock_and_snapshot need_ordered_dispatch need_withdraw_and_forget need_unlock",
    "lens": "need_serial_owner need_fresh_query need_independent_stop need_position_request need_cancel_or_drain",
    "locks": "need_press_owner need_lock_transition need_reconcile",
    "input": "need_photo_and_assignment need_selection_event",
    "display": "need_live_panel need_draw_view need_hide_view",
}


def dependencies():
    sites = {key: Counter(names.split()) for key, names in EXTERNAL.items()}
    for key, roles in budget.OBSERVATIONS.items():
        sites[f"local_{key}"] = Counter(need_observation=len(roles))
    return sites


def stock():
    """Resolved names with their stock entry and the CALL frame bytes of every stock caller."""
    report = json.loads(SYMBOLS.read_bytes())
    targets = {}
    for name, address in report["resolved"].items():
        row = report["names"][name]
        (encoding,) = row["entries"][0]["direct"]
        targets[name] = (int(address, 16), encoding.split()[1])
    sites = {key: Counter(names.split()) for key, names in STOCK_SITES.items()}
    verify.compare({name for row in sites.values() for name in row}, set(targets), "stock bindings")
    return targets, sites


def sources():
    files = [HERE / f"{stem}.s" for stem in ASSEMBLY]
    files += [HERE / name for name in ("native_adapters.py", "adapter_cases.py", "native_sizes.py",
                                       "budget.py", "link_layout.py", "binutils_check.py", "lens_layouts.py",
                                       "symbols.py", "symbols.json")]
    files += [FOCUS / name for name in ("snap_focus_calibration.py", "snap_focus_ui.py",
                                       "snap_focus_locks.py", "snap_focus_notices.py", "snap_focus_model.py")]
    files += [FOCUS / "calibration_loading" / name for name in (
        "calibration_file.py", "make_sd_profile.py", "file_cases.py", "synthetic-1.hex", "synthetic-4.hex")]
    files += [LAB / name for name in ("reference.py", "protocol.py", "traces.py")]
    return verify.fingerprints(files)


def assets():
    # Two independent 16x16 monochrome prototypes of the preview's slashed shapes.
    def pixel(x, y, circle):
        if abs(x + y - 15) <= 1:
            return True
        if circle:
            return 110 <= (2*x - 15)**2 + (2*y - 15)**2 <= 215
        u, v = min(x, 15-x), min(y, 15-y)
        return min(u, v) in (1, 2) and max(u, v) <= 5

    icons = b"".join(pack("<H", sum(pixel(x, y, circle) << x for x in range(16)))
                     for circle in (False, True) for y in range(16))
    keys = b"".join(bytes((key, key in ARROWS, key in CUSTOM, key in SHORTCUTS)) for key in SOURCES)
    return dict(path=b"SNAP\\FOCUS.DAT\0", notice_icons=icons, lock_keys=keys,
                remap_values=pack("<12H", *REMAP))


def assemble_data(gnu, table):
    parts = dict(**link.components(), **assets(), calibration=table)
    source = []
    for name, data in parts.items():
        unit = "locks" if name == "remap_values" else name
        section = ('.text.controller,"ax"' if name == "controller" else f'.rodata.{unit},"a"')
        source.extend([f".section {section}", f".global {name}", f"{name}:",
                       *literals(data), f".size {name},.-{name}"])
    gnu.assemble("assets", "\n".join(source) + "\n")
    return parts


def sizes(gnu, obj):
    output = gnu.run("size", "-A", "-d", obj)
    measured = {s: (int(n), int(v)) for s, n, v in re.findall(
        r"^(\.\S+)\s+(\d+)\s+(\d+)$", output, re.M) if int(n)}
    headers = gnu.run("objdump", "-h", obj)
    verify.compare(measured, {s: (int(n, 16), int(v, 16)) for s, n, v in re.findall(
        r"^\s*\d+\s+(\S+)\s+([0-9a-f]+)\s+([0-9a-f]+)", headers, re.M) if int(n, 16)}, obj)
    return measured


def undefined(gnu, obj):
    return {line.split()[0] for line in gnu.run("nm-new", "-P", "-u", obj).splitlines()}


def inventory(gnu, parts):
    units = {name: dict(text=0, rodata=0, bridge=0, data=0, bss=0, partial=name in budget.PARTIAL,
                        previous_raw=len(data)) for items in parts.values() for name, data in items.items()}
    targets, expected_stock = stock()
    sites, bound = {}, {}
    for stem in (*ASSEMBLY, "assets"):
        obj = stem + ".o"
        for section, (size, origin) in sizes(gnu, obj).items():
            _, kind, name = section.split(".")
            if origin or kind not in ("text", "bridge", "rodata"):
                raise ValueError(f"Unreviewed section {section}")
            units[name][kind] += size
            if kind == "bridge":
                units[name]["text"] += size
        # Each external relocation must be the operand of a seven-byte far CALL.
        listing = gnu.run("objdump", "-drw", "--insn-width=8", obj)
        for line in listing.splitlines():
            if line.startswith("Disassembly of section "):
                section = line.split()[-1].rstrip(":")
            match = re.search(r"R_MN10300_\w+\s+((?:need_|file_client_)\w+)", line)
            if match:
                call = re.search(r":\s+dd (?:[0-9a-f]{2} ){4}([0-9a-f]{2}) ([0-9a-f]{2})\s+call\s", line)
                if not section.startswith(".bridge.") or "R_MN10300_PCREL32" not in line or not call:
                    raise ValueError(f"Unreviewed external relocation {line}")
                group = sites
                if match[1] in targets:
                    # The adapter must encode the frame that every stock caller uses.
                    verify.compare(call[1] + call[2], targets[match[1]][1], f"{match[1]} frame")
                    group = bound
                group.setdefault(section.split(".")[-1], Counter())[match[1]] += 1
    verify.compare(sites, dependencies(), "external call sites")
    verify.compare(bound, expected_stock, "stock call sites")
    for name, unit in units.items():
        unit["external_calls"] = dict(sites.get(name, {}))
        unit["stock_calls"] = dict(bound.get(name, {}))
    return units


def script(bounds, parts, units, *, replay=False, reserve=False):
    lines = ["SECTIONS {", f"calibration_size = {len(parts['1']['calibration'])};"]
    if not replay:
        lines += [f"{name} = {address:#x};" for name, (address, _) in stock()[0].items()]
    spans = {}
    for key, items in parts.items():
        start, end = bounds[key]["start"], bounds[key]["end"]
        section = f".snap_{key}"
        lines.append(f"{section} {start} : {{")
        address = int(start, 16)
        for name, data in items.items():
            unit = units[name]
            size = unit["text"] + unit["rodata"]
            bridge = unit["bridge"]
            spans[name] = (key, address, size - bridge)
            lines.append(f" *(.rodata.{name}) *(.text.{name})")
            if replay and bridge:
                lines.append(f" . += {bridge};")
            else:
                lines.append(f" *(.bridge.{name})")
            if reserve and unit["partial"] and len(data) > size:
                lines.append(f" . += {len(data) - size};")
                size = len(data)
            lines.append(" . = ALIGN(4);")
            address += (size + 3) & ~3
        lines.extend(["} =0", f'ASSERT(ADDR({section}) + SIZEOF({section}) <= {end}, "Section {key} overflow")'])
    if replay:
        lines.append("/DISCARD/ : { *(.bridge.*) }")
    return "\n".join(lines + ["}", ""]), spans


def layout(gnu, bounds, parts, units, *, replay=False, reserve=False):
    body, spans = script(bounds, parts, units, replay=replay, reserve=reserve)
    (gnu.root / "candidate.ld").write_text(body)
    obj = "replay.elf" if replay else "partial.o"
    flags = old.LD if replay else PARTIAL_LD
    plan = budget.native_budget(bounds, parts, units)
    overflow = [k for k, row in plan["sections"].items()
                if row["margin_with_estimates" if reserve else "measured_margin"] < 0]
    if overflow and (replay or overflow != ["1"]):
        raise ValueError(f"Review overflowing sections {overflow} before replay")
    gnu.run("ld-new", *flags, "-T", "candidate.ld", "-o", obj,
            *(stem + ".o" for stem in (*ASSEMBLY, "assets")), overflow=bool(overflow))
    if overflow:
        return "section 1 overflow"
    required = {sym for sites in dependencies().values() for sym in sites}
    verify.compare(undefined(gnu, obj), set() if replay else required, f"{obj} unbound names")
    expected = {f".snap_{k}": (r["measured"] + (r["estimated"] if reserve else 0),
                                int(bounds[k]["start"], 16)) for k, r in plan["sections"].items()}
    verify.compare(sizes(gnu, obj), expected, f"{obj} section extents")
    if not replay:
        return "matched"
    symbols = {name: int(addr) for name, addr in re.findall(
        r"^(\w+)\s+\w\s+(\d+)", gnu.run("nm-new", "-P", "-g", "-S", "-t", "d", obj), re.M)}
    sections = {}
    for section, (size, base) in expected.items():
        if not any(k == section[-1] and length for k, _, length in spans.values()):
            continue
        gnu.run("objcopy", "-O", "binary", f"--only-section={section}", obj, "section.bytes")
        data = (gnu.root / "section.bytes").read_bytes()
        verify.compare(len(data), size, section)
        sections[section[-1]] = base, data
    # The simulation has no stock, unresolved sites, reserved bytes or padding.
    regions = []
    for name, (key, address, length) in spans.items():
        if not length:
            continue
        base, data = sections[key]
        ro = units[name]["rodata"]
        start = address - base
        for offset, stop, permissions in ((0, ro, "r"), (ro, length, "rx")):
            if stop > offset:
                regions.append(Region(name + permissions, address + offset,
                                      data[start + offset:start + stop], permissions))
    return symbols, regions


def bound(gnu, bounds, parts, units):
    """Measure the stock relocations. Read only the bound sites and section ends."""
    targets, expected = stock()
    relocated = {}
    for line in gnu.run("objdump", "-drw", "--insn-width=8", "partial.o").splitlines():
        match = re.search(r"^([0-9a-f]+):\s+dd .*R_MN10300_PCREL32\s+(\w+)\+0x1$", line.strip())
        if match and match[2] in targets:
            relocated.setdefault(match[2], []).append(int(match[1], 16))
    body, _ = script(bounds, parts, units)
    (gnu.root / "bound.ld").write_text(body)
    gnu.run("ld-new", *BOUND_LD, "-T", "bound.ld", "-o", "bound.elf",
            *(stem + ".o" for stem in (*ASSEMBLY, "assets")))
    plan = budget.native_budget(bounds, parts, units)
    extents = {f".snap_{k}": (r["measured"], int(bounds[k]["start"], 16)) for k, r in plan["sections"].items()}
    verify.compare(sizes(gnu, "bound.elf"), extents, "bound.elf section extents")
    inside = [(base, base + size) for size, base in extents.values()]
    stock_sites, unbound = {}, 0
    for line in gnu.run("objdump", "-d", "--insn-width=8", "bound.elf").splitlines():
        match = re.match(r"^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} )+)\s*call\s+([0-9a-f]+)\b", line)
        if not match:
            continue
        site, raw, target = int(match[1], 16), bytes.fromhex(match[2].replace(" ", "")), int(match[3], 16)
        if any(low <= target < high for low, high in inside):
            continue
        name = next((n for n, (address, _) in targets.items() if address == target), None)
        if name is None and target == 0 and raw[0] == 0xDD:
            unbound += 1
            continue
        if name is None:
            raise ValueError(f"Unreviewed call target {target:#x} at {site:#x}")
        encoding = b"\xdd" + pack("<i", target - site) + bytes.fromhex(targets[name][1])
        verify.compare(raw, encoding, f"{name} encoding at {site:#x}")
        stock_sites.setdefault(name, []).append(dict(site=hex(site), encoding=raw.hex()))
    verify.compare({name: [int(row["site"], 16) for row in rows] for name, rows in stock_sites.items()},
                   relocated, "bound sites against partial relocations")
    verify.compare({n: len(rows) for n, rows in stock_sites.items()},
                   {n: c for row in expected.values() for n, c in row.items()}, "bound site count")
    verify.compare(unbound, sum(sum(row.values()) for row in dependencies().values()), "unbound sites")
    return dict(sections="matched", sites=stock_sites, unbound_sites=unbound)


def report(build):
    from adapter_cases import replay
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    verify.verify_engine()
    bounds, plan = link.study()
    fingerprints = sources()
    checked(HERE / "linked.json", old.LINKED)
    generated = LAB / "generated"
    generated.mkdir(exist_ok=True)
    links = {}
    with TemporaryDirectory(dir=generated) as folder:
        gnu = old.GNU(build, Path(folder))
        for stem in ASSEMBLY:
            gnu.assemble(stem, (HERE / f"{stem}.s").read_text())
        object_hashes = {stem: digest((gnu.root / f"{stem}.o").read_bytes()) for stem in ASSEMBLY}
        for count, table in lenses.tables():
            data = assemble_data(gnu, table)
            parts = lenses.groups(plan, "hybrid", table)
            units = inventory(gnu, parts)
            measured = layout(gnu, bounds, parts, units)
            linked = bound(gnu, bounds, parts, units)
            reserved = layout(gnu, bounds, parts, units, reserve=True)
            symbols, regions = layout(gnu, bounds, parts, units, replay=True)
            for name, payload in data.items():
                verify.compare(next(r.data for r in regions if r.address == symbols[name]), payload, name)
            cases = replay(count, symbols, regions, table, gnu)
            links[str(count)] = dict(measured_link=measured, bound_link=linked, reserved_link=reserved, cases=cases,
                                     assets_object=digest((gnu.root / "assets.o").read_bytes()),
                                     table_sha256=digest(table), calibration=units.pop("calibration"),
                                     mapped={r.name: digest(r.data) for r in regions})
            if count == 1:
                common = units
            verify.compare(units, common, "shared unit sizes")
    verify.compare(sources(), fingerprints, "probe inputs after run")
    return dict(sources=fingerprints, tools=old.TOOLS, objects=object_hashes,
                assembler_flags=old.AS, partial_flags=PARTIAL_LD, bound_flags=BOUND_LD, replay_flags=old.LD,
                stock_targets={name: hex(address) for name, (address, _) in stock()[0].items()},
                study_sha256=link.STUDY, engine_sha256=verify.ENGINE_SHA256, units=common,
                links=links, release_qualified=False, physical_tests=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", required=True, type=Path)
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    output = json.dumps(report(args.build), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.compare:
        if output.encode() != SAVED.read_bytes():
            raise SystemExit("Native adapter evidence differs")
        print("Native adapter objects, links and differential results match byte for byte.")
    else:
        print(output, end="")
