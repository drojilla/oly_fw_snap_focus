"""Measure detached SD option A objects with pinned GNU MN10300 binutils."""

import argparse
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from binutils_check import literals
import lens_layouts as lenses
import link_layout as link
from calibration_loading import lens_table
from probe import HERE, ROOT, checked, digest, verify
from protocol import EVENT_WORDS, STATE_WORDS, Event, Op, State

SAVED = HERE / "native_sizes.json"
LINKED = "c5a47032d5146aad304a322fbcdef4d58c13caa43b33f51d6681728e749c7e30"
TOOLS = {
    "gas/as-new": "cca47f2f685bec52fae993756a6d07c3c63355aa7f177994428e2dd150f3c576",
    "ld/ld-new": "d700295eaa21165083ff55b5267171ef8252b797aedc24d93913ba56106315cc",
    "binutils/size": "a1bfc3cb112deabe38165e5380dfcdffaad018cf148740d28a7fdf43613d840d",
    "binutils/nm-new": "40c93221d7e3f8d027d1c33d54e98e7dcc687b11b54cf7a98763c3d1bc1b3e7c",
    "binutils/objdump": "d484706475c1293874fde767b0cd5fa9a7bc2e1e5847f2ce324a2f34541dd289",
    "binutils/objcopy": "bd90984ff6202b7c89bc3cb8b839c7020e67b9f18fcacf5f604219a0717fd544",
}
AS = ["--fatal-warnings"]
LD = ["--no-relax", "--no-undefined", "--fatal-warnings"]


def controller_stack(listing, code):
    """Check every decoded byte, including paths outside the saved START replay."""
    targets, starts = set(), set()
    pc = 0
    for line in listing.splitlines():
        if not re.match(r"^\s*[0-9a-f]+:", line):
            continue
        address, raw, op, args = line.strip().split("\t")
        data = bytes.fromhex(raw)
        if int(address[:-1], 16) != pc or not data or data != code[pc:pc+len(data)]:
            raise ValueError("Discontinuous controller decoding")
        starts.add(pc)
        pc += len(data)
        if op in ("bcc", "bcs", "beq", "bhi", "bls", "bne", "jmp"):
            target = int(args.split()[0], 16)
            if target < pc:
                raise ValueError("Unexpected backward transfer")
            targets.add(target)
            continue
        if op == "mov":
            load = re.fullmatch(r"\((?:(\d+),)?a([01])\),d[01]", args)
            store = re.fullmatch(r"d0,\((?:(\d+),)?a0\)", args)
            if load or store:
                offset = int((load or store)[1] or 0)
                limit = EVENT_WORDS.size if load and load[2] == "1" else STATE_WORDS.size
                if offset % 4 or offset + 4 > limit:
                    raise ValueError("Access outside controller ABI")
                continue
            if re.fullmatch(r"-?\d+,d[01]", args):
                continue
        if op == "cmp" and re.fullmatch(r"(d1|\d+),d0", args):
            continue
        if (op, args) in (("clr", "d0"), ("add", "d1,d0"), ("and", "d1,d0")):
            continue
        if (op, args) == ("ret", "[],4") and pc == len(code):
            break
        raise ValueError(f"Unreviewed controller operation at offset {address} {op} {args}")
    else:
        raise ValueError("Missing final controller return")
    if not targets <= starts:
        raise ValueError("Transfer outside decoded instruction boundaries")
    regions, regs, _ = link.compact.native.inputs_for(State(), Event(Op.TICK, 1, 0))
    caller, _, state, event, stack = regions
    verify.compare(caller.data[-2:], bytes((0, 4)), "synthetic CALL mask and frame")
    verify.compare((len(state.data), len(event.data)), (STATE_WORDS.size, EVENT_WORDS.size), "ABI")
    verify.compare(stack.address, regs["sp"] - 4, "synthetic stack start")
    return dict(instructions=len(starts), branch_targets=len(targets), callees=[],
                local_bytes=0, call_frame=4, stack_mapping=len(stack.data), stock_high_water=None)


def unit_source(name, data):
    if name == "controller":
        lines = [".text", ".type controller,@function", "controller:",
                 *literals(data[:-3]), "ret [],4"]
    else:
        lines = ['.section .rodata,"a"', f".type {name},@object", f"{name}:", *literals(data)]
    return "\n".join([f".globl {name}", *lines, f".size {name},.-{name}", ""])


class GNU:
    def __init__(self, build, root):
        self.root = root
        self.tools = {}
        for path, pin in TOOLS.items():
            tool = (build / path).resolve()
            checked(tool, pin)
            self.tools[tool.name] = tool

    def run(self, tool, *args, overflow=False):
        result = subprocess.run([self.tools[tool], *args], cwd=self.root, timeout=15,
                                text=True, capture_output=True)
        if overflow:
            if (result.returncode != 1 or len(result.stderr.splitlines()) != 1
                    or not result.stderr.strip().endswith("Section 1 overflow")):
                raise ValueError(f"Expected only section 1 overflow, got {result.stderr!r}")
        elif result.returncode or result.stderr:
            raise ValueError(f"{tool} {args} failed {result.stderr}")
        return result.stdout

    def assemble(self, name, source):
        (self.root / f"{name}.s").write_text(source)
        self.run("as-new", *AS, "-o", f"{name}.o", f"{name}.s")

    def inspect(self, path, expected_symbols):
        # Reject any extra or unresolved symbol, including in otherwise empty sections.
        symbols = self.run("nm-new", "-P", "-S", "-t", "d", path)
        verify.compare(sorted(symbols.splitlines()), sorted(expected_symbols), f"{path} symbols")
        sizes = {name: (int(size), int(vma)) for name, size, vma in re.findall(
            r"^(\.\S+)\s+(\d+)\s+(\d+)$", self.run("size", "-A", "-d", path), re.M)}
        headers = self.run("objdump", "-h", path)
        sections = {name: (int(size, 16), int(vma, 16)) for name, size, vma in re.findall(
            r"^\s*\d+\s+(\S+)\s+([0-9a-f]+)\s+([0-9a-f]+)", headers, re.M)}
        verify.compare(sizes, sections, f"{path} section headers")
        return {key: pair for key, pair in sizes.items() if pair[0]}

    def unit(self, name, data):
        self.assemble(name, unit_source(name, data))
        kind = "T" if name == "controller" else "R"
        sections = self.inspect(f"{name}.o", [f"{name} {kind} 0 {len(data)}"])
        verify.compare(sections, {".text" if kind == "T" else ".rodata": (len(data), 0)}, name)
        return dict(sha256=digest(data), **{k: sections.get("." + k, (0, 0))[0]
                                           for k in ("text", "rodata", "data", "bss")})

    def layout(self, bounds, groups, known, rows, *, overflow=False):
        """Link the same measured objects twice. Keep all estimates in a separate object."""
        script, reserves, symbols, objects = ["SECTIONS {"], [], [], []
        for key, items in groups.items():
            if not items:
                continue
            section = f".snap_{key}"
            start, end = bounds[key]["start"], bounds[key]["end"]
            address = int(start, 16)
            script.append(f"{section} {start} : {{")
            for name, data in items.items():
                if name in known[key]:
                    kind = "T" if name == "controller" else "R"
                    symbols.append(f"{name} {kind} {address} {len(data)}")
                    objects.append(f"{name}.o")
                    source = f"{name}.o(.text)" if kind == "T" else f"{name}.o(.rodata)"
                else:
                    verify.compare(data, bytes(len(data)), f"{name} reservation")
                    reserves.extend([f'.section .reserve_{name},"a"', f".space {len(data)},0"])
                    source = f"reserves.o(.reserve_{name})"
                script.append(f"  {source} . = ALIGN(4);")
                address += (len(data) + 3) & ~3
            script.extend(["} =0", f'ASSERT(ADDR({section}) + SIZEOF({section}) <= {end}, '
                           f'"Section {key} overflow")'])
        if reserves:
            self.assemble("reserves", "\n".join(reserves) + "\n")
            objects.append("reserves.o")
        (self.root / "layout.ld").write_text("\n".join(script + ["}", ""]))
        output = "reserved.elf" if reserves else "measured.elf"
        self.run("ld-new", *LD, "-T", "layout.ld", "-o", output, *objects, overflow=overflow)
        if overflow:
            return
        sections = self.inspect(output, symbols)
        expected = {f".snap_{k}": (row["bytes"], int(bounds[k]["start"], 16))
                    for k, row in rows.items() if row["bytes"]}
        verify.compare(sections, expected, f"{output} sizes and origins")
        for section in sections:
            self.run("objcopy", "-O", "binary", f"--only-section={section}", output, "section.bytes")
            data = (self.root / "section.bytes").read_bytes()
            verify.compare(digest(data), rows[section.removeprefix(".snap_")]["sha256"], section)


def report(build):
    bounds, plan = link.study()
    baseline = json.loads(checked(HERE / "linked.json", LINKED))["layouts"]["hybrid"]
    saved = json.loads(checked(lenses.SAVED, lens_table.LAYOUT_HASH))
    verify.compare(verify.fingerprints(ROOT / path for path in saved["sources"]),
                   saved["sources"], "lens layout sources")
    generated = HERE.parent / "generated"
    generated.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=generated) as folder:
        gnu = GNU(build, Path(folder))
        parts = link.components()
        units = {name: gnu.unit(name, data) for name, data in parts.items()}
        listing = gnu.run("objdump", "-dw", "--insn-width=8", "controller.o")
        stack = controller_stack(listing, parts["controller"])
        links = {}
        for count, data in lenses.tables():
            row = saved["layouts"][str(count)]
            groups = lenses.groups(plan, "hybrid", data)
            known = lenses.implemented(groups)
            measured = lenses.measured(bounds, groups)
            verify.compare(measured, row["measured_sd_a"], "measured subset")
            units[f"calibration_{count}"] = gnu.unit("calibration", data)
            gnu.layout(bounds, known, known, measured["sections"])
            estimate = row["hybrid"]["sections"]
            for key, item in measured["sections"].items():
                slack = item["slack_before_reservations"] - item["reserved"]
                verify.compare(slack, estimate[key]["slack"], f"section {key} estimate")
                if key != "1":
                    verify.compare(estimate[key], baseline["sections"][key], f"section {key} capture")
            gnu.layout(bounds, groups, known, estimate, overflow=count == 4)
            links[str(count)] = dict(measured_bytes=measured["bytes"],
                                     reserved_link="section 1 overflow" if count == 4 else "matched")
    return dict(tools=TOOLS, assembler_flags=AS, linker_flags=LD, units=units,
                linked_sha256=LINKED, layouts_sha256=lens_table.LAYOUT_HASH, study_sha256=link.STUDY,
                source_sha256=digest(Path(__file__).read_bytes()), controller_stack=stack,
                sd_option_a=links, release_qualified=False, physical_tests=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", required=True, type=Path, help="Pinned mn10300-elf binutils build")
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    output = json.dumps(report(args.build), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.compare:
        if output.encode() != SAVED.read_bytes():
            raise SystemExit("Native size evidence differs from the saved report")
        print("GNU object sizes, controller stack and SD option A links match.")
    else:
        print(output, end="")
