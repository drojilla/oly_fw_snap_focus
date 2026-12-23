# Agent instructions
Target only Olympus PEN-F E122 stock 3.1 build 3101. Preserve upstream files and HSL behavior. Read README.md, REPRODUCING.md, CONTRIBUTING.md and docs/boot/pen-f/RECOVERY.md before changes.
Work offline first; never flash, connect to a camera, publish installable firmware or modify boot/update/calibration paths without explicit approval. Do not commit vendor binaries, dumps or proprietary disassembly. Pin hashes and record evidence, assumptions, unknowns and reproducible commands. Distinguish static analysis, modeled native execution and physical tests. Do not invent addresses or APIs. Use GNU MN103 tools and existing probes; stop on unknown hardware accesses. Keep changes on research branches and use tests. See ROADMAP.md, SPEC.md and RESEARCH.md.

## Snap Focus research reference

Before working on the PEN-F diagnostic `lens focus` command or A3 distance encoding, read [SF-006, Lens focus diagnostic arguments](research/penf_snap_focus/SF-006.md#lens-focus-diagnostic-arguments). The stock parser reads bare hexadecimal tokens. For selector `0003`, the argument is in millimetres and the encoded A3 field is in 5 mm units. The report includes the infinity sentinel, parser edge cases and reproducible offline checks.

## Language

Communicate with the user in Spanish (Castilian). Write all repository content in English, including documentation, research notes, code, comments, tests, diagnostics and commit messages. Once the project is complete, non-technical user guides will also be available in Spanish and Japanese. This is the only language exception.
