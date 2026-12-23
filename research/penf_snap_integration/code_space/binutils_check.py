"""Cross-check the in-memory Snap links with GNU mn10300-elf binutils."""

import argparse
from pathlib import Path
from shutil import which
import subprocess
from tempfile import TemporaryDirectory

from link_layout import HERE, assemble, compact, digest, measure, parts, study, verify
import lens_layouts
from penf_emulator import WRAPPER


def literals(data):
    return [".byte " + ",".join(map(str, data[i:i+24])) for i in range(0, len(data), 24)]


def inputs(groups, bounds, table):
    """Preserve relaxed instruction encodings. Let gas and ld resolve the far call."""
    frame = "[a2],8" if table else "[],4"
    source = ['.section .caller,"ax"', f"call controller,{frame}"]
    script = ["SECTIONS {", f".caller {hex(WRAPPER)} : {{ *(.caller) }}"]
    for key, items in groups.items():
        name = f".snap_{key}"
        flags = "ax" if "controller" in items else "a"
        source.append(f'.section {name},"{flags}"')
        for item, data in items.items():
            source.append(f"{item}:")
            if item == "controller":
                code = data[:-3]
                if table:
                    head, code = code.split(b"\xfc\xde" + compact.TABLE.to_bytes(4, "little"))
                    source.extend(literals(head))
                    source.append("mov presets,a2")
                source.extend(literals(code))
                source.append(f"ret {frame}")
            elif any(data):
                source.extend(literals(data))
            else:
                source.append(f".space {len(data)},0")
            if not table:
                source.append(".balign 4,0")
        start = bounds[key]["start"]
        script.append(f"{name} {start} : {{ *({name}) }}")
        if not table:
            end = bounds[key]["end"]
            script.append(f'ASSERT(ADDR({name}) + SIZEOF({name}) <= {end}, "Section {key} overflow")')
    return "\n".join(source) + "\n", "\n".join(script + ["}"]) + "\n"


def check(tools, groups, bounds, expected, table=False, *, overflow=None):
    source, script = inputs(groups, bounds, table)
    with TemporaryDirectory(dir=HERE.parent / "generated") as folder:
        root = Path(folder)
        (root / "sections.s").write_text(source)
        (root / "layout.ld").write_text(script)
        subprocess.run([tools["as"], "--fatal-warnings", "-o", "sections.o", "sections.s"],
                       cwd=root, check=True, timeout=15)
        link = subprocess.run([tools["ld"], "--no-relax", "-T", "layout.ld", "-o", "study.elf",
                               "sections.o"], cwd=root, check=overflow is None, timeout=15,
                              stderr=subprocess.PIPE if overflow else None, text=True)
        if overflow:
            if link.returncode != 1 or not link.stderr.strip().endswith(overflow):
                raise ValueError(f"Expected GNU ld to reject {overflow}, got {link.stderr}")
            print(f"GNU ld rejected {overflow} as expected")
            return
        target = expected["code" if table else "8"][0]
        frame = compact.SAVE_A2 if table else bytes((0, 4))
        caller = b"\xdd" + (target - WRAPPER).to_bytes(4, "little", signed=True) + frame
        extracts = {".caller": caller, **{f".snap_{k}": data for k, (_, data) in expected.items() if data}}
        for name, data in extracts.items():
            subprocess.run([tools["objcopy"], "-O", "binary", f"--only-section={name}",
                            "study.elf", "section.bytes"], cwd=root, check=True, timeout=15)
            actual = (root / "section.bytes").read_bytes()
            verify.compare(actual, data, f"GNU linked {name}")
            margin = ""
            if not table and name != ".caller":
                row = bounds[name.removeprefix(".snap_")]
                margin = f', {row["interior"] - len(actual)} left'
            print(f"{name} {len(actual)} bytes{margin}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, help="Local GNU mn10300-elf binutils build directory")
    build = parser.parse_args().build
    tools = {}
    for name, local in (("as", "gas/as-new"), ("ld", "ld/ld-new"), ("objcopy", "binutils/objcopy")):
        tool = build / local if build else which("mn10300-elf-" + name)
        if not tool or not Path(tool).is_file():
            parser.error(f"Missing mn10300-elf-{name}. Supply a local binutils tree with --build.")
        tools[name] = Path(tool).resolve()
        print(name, digest(tools[name].read_bytes()))
    bounds, plan = study()
    (HERE.parent / "generated").mkdir(exist_ok=True)
    for design in ("first", "hybrid"):
        groups = parts(plan, design)
        expected = assemble(bounds, groups)
        measure(bounds, expected)
        print(design)
        check(tools, groups, bounds, expected)
    print("detached table")
    code = compact.build(short=True, share=True, table=True)[0]
    check(tools, {"code": {"controller": code}, "rows": {"presets": compact.ROWS}},
          {"code": {"start": hex(compact.native.CODE)}, "rows": {"start": hex(compact.TABLE)}},
          {"code": (compact.native.CODE, code), "rows": (compact.TABLE, compact.ROWS)}, table=True)
    for count, data in lens_layouts.tables():
        for design in ("first", "hybrid"):
            print(f"{design}, {count} synthetic lens records")
            groups = lens_layouts.groups(plan, design, data)
            expected = assemble(bounds, groups)
            overflow = None
            if count == 4 and design == "hybrid":
                overflow = "Section 1 overflow"
            else:
                measure(bounds, expected)
            check(tools, groups, bounds, expected, overflow=overflow)


if __name__ == "__main__":
    main()
