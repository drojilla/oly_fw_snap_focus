"""Classify the round 60 external Snap names against stock PEN-F 3101 main.

Static analysis only. The pinned GNU objdump decodes bounded windows of
the exact main block. Raw scans count direct CALL, CALLS and JMP encodings
and 32-bit literals. Nothing runs, no camera is involved and no image,
listing or vendor byte is written: the report keeps addresses, counts,
frames and hashes. A name is resolved only when its callers, return
frames, argument convention, adapter call site and hardware boundary agree.
"""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
from struct import pack
import subprocess

import native_sizes as pins
from probe import HERE, digest, verify

SAVED = HERE / "symbols.json"
ADAPTERS = HERE / "adapters.s"
OBJDUMP = "binutils/objdump"
OUTCOMES = ("resolved", "candidate", "not found")
# Linear sweep limit for one function window and lead-ins for caller checks.
LIMIT = 0x1000
LEADS = (64, 128)
SAMPLE = 4

SF = "research/penf_snap_focus"
LAB = "research/penf_snap_integration"

# Every entry was read in the cited study and re-decoded here. Roles,
# arguments and limits restate those studies. They name no Olympus API.
NAMES = {
    "file_client_60ab6162": dict(
        job="Request a supplied 8.3 file from the card into a caller buffer.",
        outcome="resolved",
        entries=[(0x60AB6162, "combined file client, queue 34 command 0x72")],
        convention=dict(
            arguments="a0 = NUL-terminated directory and 8.3 name, a1 = destination buffer, "
                      "d0 = drive number (zero-extended halfword), d1 = pointer to the 32-bit "
                      "requested count",
            result="d0 = status halfword, zero-extended to 32 bits: the normal return "
                   "applies an unsigned halfword extension before the RET and the gate "
                   "return loads an immediate below 0x8000, so the upper half is proven "
                   "zero and the adapter's 32-bit compare of the stored status is exact. "
                   "Zero writes the reported count back through d1. 0x1301 is returned "
                   "without a request when bit 0 of the gate result is set",
            preserved="d2, d3, a2 and a3 through the matching RET",
            clobbered="d0, d1, a0, a1, MDR and the flags",
            stack="CALL frame 32 bytes including 16 for saved registers. Deepest direct "
                  "callee frame 72 bytes at 0x6006d323. Nested kernel depth unknown"),
        hardware="Stops at the inter-task request 0x6006d323 (queue 34, command 0x72) to the "
                 "file task. Card access, transfer, EOF and blocking time are not modeled.",
        open="Stock callers load d0 from halfword +10044 of a service object. No direct "
             "16-bit store to that offset was found. The adapter's drive zero rests on the "
             "file fixture. The reported count is metadata, not a copy witness.",
        evidence=[f"{SF}/calibration_loading/README.md", f"{SF}/calibration_loading/sd_reader.py"],
        strings=[b"File:%s"]),
    "need_mount_snapshot": dict(
        job="Copy a coherent 16-byte identity of the mounted lens for profile lookup.",
        outcome="candidate",
        entries=[(0x60160FB1, "presence-checked lens descriptor getter")],
        hardware="Reads RAM descriptors only in this window.",
        confirm="Returns a live descriptor pointer, not a copy. Confirm which descriptor bytes "
                "form the 16-byte identity, a lock against remount and a physical mapping to "
                "real lens IDs.",
        evidence=[f"{SF}/check_focus_native.py", f"{SF}/LUMIX-STOCK-PATHS.md",
                  f"{SF}/calibration_loading/README.md"],
        strings=[b"LensID"]),
    "need_ui_tick": dict(
        job="Report whether the UI clock can time a notice.",
        outcome="candidate",
        entries=[(0x60022EE7, "free-running counter read wrapper"),
                 (0x60022EEF, "counter read, 0x3fffffff minus register 0x98900074")],
        hardware="Reads MMIO register 0x98900074. Frequency, wrap and continuity across sleep "
                 "are unknown. Not modeled past the read.",
        confirm="Measure the counter frequency and wrap, and add a deadline comparison. The "
                "adapter expects a yes/no answer, not a raw count.",
        evidence=[f"{SF}/SF-008.md", f"{LAB}/afl_assignments/NOTICE.md"],
        strings=[b"1tick lsb"]),
    "need_idle_worker": dict(
        job="Prove that the file worker and photo worker are idle before an SD read.",
        outcome="not found",
        examined=[(0x6059A278, "file gate"), (0x6059C8DB, "task classification")],
        searched=["File gate and task classification windows: they test the current task and "
                  "an unconfirmed input 0x1506, not worker idleness.",
                  "Third-party task and media-state references (EXTERNAL-EVIDENCE N07) are RAM "
                  "literals without observed values."],
        evidence=[f"{SF}/calibration_loading/README.md", f"{SF}/EXTERNAL-EVIDENCE.md"],
        strings=[b"take_idle"]),
    "need_copy_and_eof": dict(
        job="Independently confirm that the file bytes were copied and EOF was reached.",
        outcome="candidate",
        entries=[(0x60599715, "fread-style handle read"), (0x60599595, "fopen-style open"),
                 (0x6059959E, "fclose-style close")],
        hardware="Each reaches the inter-task request 0x6006d323 to the file task. Card "
                 "transfer is not modeled.",
        confirm="Run the handle read against a synthetic FAT and show that the returned count "
                "equals the bytes written to the buffer, including short reads and EOF. The "
                "combined client's count is metadata.",
        evidence=[f"{SF}/EXTERNAL-EVIDENCE.md", f"{SF}/calibration_loading/README.md"],
        strings=[b"DFS_E_DETECTED_EOF", b"fread_err"]),
    "need_lock_and_snapshot": dict(
        job="Serialize Snap input handling and snapshot its inputs.",
        outcome="candidate",
        entries=[(0x60086C0B, "interrupt and dispatch state save")],
        hardware="Reads the shared flag word 0x8ff003fc and calls dispatch and interrupt "
                 "services. Exclusion against the other core is not established.",
        confirm="Returns a token, not the adapter's success flag. Confirm cross-core exclusion, "
                "nesting and a stock input snapshot. No snapshot service was found.",
        evidence=["tools/penf_compact_ownership_probe.py", f"{SF}/fn_release/README.md"],
        strings=[b"mutex.owner", b"OlySemaphoreWait"]),
    "need_ordered_dispatch": dict(
        job="Deliver an accepted input edge to the Snap controller in order.",
        outcome="not found",
        examined=[(0x60069429, "queue send"), (0x6006D323, "synchronous queue request")],
        searched=["Queue primitives need a queue identifier and a receiving task. Snap has "
                  "neither and no stock queue delivers to Snap code."],
        evidence=[f"{LAB}/BOUNDARIES.md", f"{SF}/fn_release/README.md"],
        strings=[b"PostEventToCA"]),
    "need_withdraw_and_forget": dict(
        job="Withdraw Snap and forget a rejected edge.",
        outcome="not found",
        examined=[],
        searched=["Withdrawal is a Snap-side rule in the AFL specification. No stock address is "
                  "tied to it."],
        evidence=[f"{LAB}/afl_assignments/SPEC.md"],
        strings=[]),
    "need_unlock": dict(
        job="Release the serialization taken by need_lock_and_snapshot.",
        outcome="candidate",
        entries=[(0x60086C54, "interrupt and dispatch state restore")],
        hardware="Reads the shared flag word 0x8ff003fc and calls dispatch and interrupt "
                 "services. Exclusion against the other core is not established.",
        confirm="Takes the token from the save in d0. The adapter does not keep that token yet. "
                "Confirm pairing and cross-core behaviour.",
        evidence=["tools/penf_compact_ownership_probe.py", f"{SF}/fn_release/README.md"],
        strings=[]),
    "need_serial_owner": dict(
        job="Own the serial lens transport for one focus attempt.",
        outcome="not found",
        examined=[(0x60170610, "type 3 request queue"), (0x60180E67, "transport submission")],
        searched=["The queue and submission arbitrate internally (conflict statuses 6505 and "
                  "6508, pending record 0x6184e5f8). No entry grants or reports ownership to "
                  "a caller."],
        evidence=[f"{SF}/LUMIX-STOCK-PATHS.md", f"{SF}/SF-007.md"],
        strings=[]),
    "need_fresh_query": dict(
        job="Request a fresh lens position after a reply.",
        outcome="candidate",
        entries=[(0x60180505, "recurring D1/AD query builder")],
        hardware="Enqueues a lens transport request. Packet transfer is not modeled.",
        confirm="Builds into a fixed static block and is called only by deferred work. Confirm "
                "reuse outside that caller, the gate flags and that its reply is fresh after an "
                "A3 attempt. SF-007 found no such freshness.",
        evidence=[f"{SF}/SF-007.md", f"{SF}/check_focus_native.py", f"{SF}/LUMIX-STOCK-PATHS.md"],
        strings=[b"ASK_LD_PLS"]),
    "need_independent_stop": dict(
        job="Report that the focus motor has physically stopped.",
        outcome="not found",
        examined=[(0x6046D52C, "MF tracking stop-check loop"),
                  (0x6046DB56, "second stop-check loop")],
        searched=["Both stop-check loops and their debug strings were reviewed. SF-008: neither "
                  "observation qualifies a stop for an A3 attempt."],
        evidence=[f"{SF}/SF-008.md"],
        strings=[b"chk_lens_stop"]),
    "need_position_request": dict(
        job="Submit an absolute focus distance request to the lens.",
        outcome="candidate",
        entries=[(0x6017BB6F, "synchronous lens request with kernel wait")],
        hardware="Reaches lens packet programming (register 0x9bb00044 in SF-006) and blocks in "
                 "the kernel wait at 0x60069138. Not modeled past those boundaries.",
        confirm="Takes a request object, not the adapter's distance in d0, and blocks its "
                "caller. Confirm a safe calling task, the object layout and a stop contract.",
        evidence=[f"{SF}/SF-006.md", f"{LAB}/BOUNDARIES.md"],
        strings=[b"LENS_FOCUS_MODE_DST_ABS"]),
    "need_cancel_or_drain": dict(
        job="Cancel an outstanding lens request or prove the queue has drained.",
        outcome="not found",
        examined=[(0x60087433, "timer cancellation"), (0x6017D43C, "busy marker clear"),
                  (0x60180410, "cancellation callback path")],
        searched=["SF-008: neither a cancellation result nor a repeated handle supplies a "
                  "terminal callback. Clearing the busy marker leaves a callback pending."],
        evidence=[f"{SF}/SF-007.md", f"{SF}/SF-008.md"],
        strings=[]),
    "need_press_owner": dict(
        job="Tell which owner holds a lock button press.",
        outcome="not found",
        examined=[(0x60BA5562, "held-key registry writer"), (0x60BA55E8, "release match")],
        searched=["Both entries change the held-key registry at 0x619a8d24. The AFL "
                  "specification forbids editing it. No side-effect-free owner query was found."],
        evidence=[f"{LAB}/afl_assignments/README.md", f"{LAB}/afl_assignments/SPEC.md"],
        strings=[]),
    "need_lock_transition": dict(
        job="Apply an AEL or AFL transition in stock.",
        outcome="candidate",
        entries=[(0x60737728, "AEL setter in the shooting receiver table"),
                 (0x60737115, "AFL setter in the shooting receiver table")],
        hardware="Posts shooting events. Effects beyond the event constructors are not modeled.",
        confirm="Reached only through the receiver table. Confirm receiver resolution, task "
                "context and the owner policy that forbids converting a focus press.",
        evidence=[f"{LAB}/afl_assignments/README.md", f"{LAB}/COEXISTENCE.md",
                  f"{LAB}/afl_assignments/SPEC.md"],
        strings=[b"AELock"]),
    "need_reconcile": dict(
        job="Reconcile Snap lock state with stock when uncertain.",
        outcome="candidate",
        entries=[(0x607375FC, "AEL level getter in the shooting receiver table")],
        hardware="Reads shooting state only in this window.",
        confirm="Covers the AEL level only. Confirm a fresh reading in the caller's task and an "
                "AFL counterpart. No FOCUS_CLEAR entry was found.",
        evidence=[f"{LAB}/afl_assignments/README.md"],
        strings=[]),
    "need_photo_and_assignment": dict(
        job="Check still-photo mode and the pressed key's assignment.",
        outcome="candidate",
        entries=[(0x60B961B6, "key assignment to action lookup"),
                 (0x607359EF, "current setting getter")],
        hardware="Reads settings and key tables only in these windows.",
        confirm="The lookup maps an application key to an action. Confirm photo mode, the "
                "physical key identity and freshness in the input task.",
        evidence=[f"{SF}/menu_trace/FN-ENTRY.md", f"{LAB}/coexistence_stock/README.md"],
        strings=[b"KeyAssignment"]),
    "need_selection_event": dict(
        job="Signal a preset selection to the Snap display and controller.",
        outcome="not found",
        examined=[(0x600424DC, "raw input delivery"), (0x60BB6521, "application event callback")],
        searched=["Both deliver stock events. No event identifier or receiver exists for a "
                  "Snap selection, and RENDERING.md warns that injected events alter stock."],
        evidence=[f"{LAB}/coexistence_stock/README.md", f"{SF}/RENDERING.md"],
        strings=[b"PostEventToCA"]),
    "need_live_panel": dict(
        job="Check that the live view panel is active and drawable.",
        outcome="candidate",
        entries=[(0x60B9739D, "display output classifier"), (0x60CB83E5, "panel choice")],
        hardware="The classifier asks display services. Eye sensor and output timing are not "
                 "modeled.",
        confirm="Confirm that one panel number and output state identify live view on every "
                "route into it, and a drawing context that is safe to use.",
        evidence=[f"{SF}/RENDERING.md", f"{SF}/check_focus_rendering.py"],
        strings=[b"ShowPanel"]),
    "need_draw_view": dict(
        job="Draw the Snap strip and status text on live view.",
        outcome="candidate",
        entries=[(0x60BC1FBF, "text and symbol formatter")],
        hardware="Ends in raster submission. Painting is not modeled.",
        confirm="Needs a 684-byte drawing context, a placement rectangle and a paint slot. "
                "RENDERING.md proves none of them.",
        evidence=[f"{SF}/RENDERING.md", "docs/tooling/pen-f/RESOURCES.md"],
        strings=[]),
    "need_hide_view": dict(
        job="Hide or erase the Snap overlay.",
        outcome="candidate",
        entries=[(0x60BB9AF0, "child visibility setter in the GUI method tables")],
        hardware="Calls GUI methods through object tables. The setter was never executed.",
        confirm="Confirm the child object, its owner and that hiding cannot change stock "
                "controls.",
        evidence=[f"{SF}/RENDERING.md", f"{SF}/check_focus_rendering.py"],
        strings=[]),
    "need_observation": dict(
        job="Receive a role number from a guarded trampoline at a stock landmark.",
        outcome="not found",
        examined=[],
        searched=["The target is Snap code. The 30 landmarks in budget.py are hook sites without "
                  "approved windows, not stock callees."],
        evidence=[f"{LAB}/code_space/README.md", f"{LAB}/code_space/budget.py"],
        strings=[]),
}


class Image:
    """The exact main block and the pinned GNU objdump."""

    def __init__(self, build):
        from penf_emulator import BASE, IMAGE, MAIN_SHA256, firmware
        self.data, self.base, self.path, self.sha256 = firmware(), BASE, IMAGE, MAIN_SHA256
        self.objdump = (build / OBJDUMP).resolve()
        pins.checked(self.objdump, pins.TOOLS[OBJDUMP])

    def decode(self, start, stop):
        if not self.base <= start < stop <= self.base + len(self.data):
            raise ValueError("Window outside the main mapping")
        output = subprocess.run(
            [self.objdump, "-b", "binary", "-m", "mn10300", "-D", "-z", "--insn-width=16",
             f"--adjust-vma={self.base:#x}", f"--start-address={start:#x}",
             f"--stop-address={stop:#x}", self.path], text=True, capture_output=True,
            timeout=30, check=True).stdout
        rows = []
        for line in output.splitlines():
            match = re.match(r"^\s*([0-9a-f]+):\t([0-9a-f ]+?)\s*\t(\S+)\s*(.*)$", line)
            if match:
                rows.append((int(match[1], 16), bytes.fromhex(match[2].replace(" ", "")),
                             match[3], match[4].strip()))
        return rows

    def bytes_at(self, start, stop):
        return self.data[start - self.base:stop - self.base]


def target(args):
    match = re.match(r"(0x[0-9a-f]+)", args)
    return int(match[1], 16) if match else None


def function(image, entry):
    """Sweep to the first return at or beyond every forward branch target."""
    rows, furthest = [], entry
    for row in image.decode(entry, entry + LIMIT):
        address, raw, op, args = row
        if rows and address != rows[-1][0] + len(rows[-1][1]) or op == "(bad)":
            raise ValueError(f"Unreviewed decoding at {address:#x}")
        rows.append(row)
        if op not in ("call", "calls") and target(args) is not None and op[0] in "bj":
            furthest = max(furthest, target(args))
        if (op in ("ret", "retf", "rets", "rti") or op == "jmp" and not args.startswith("(")) \
                and address >= furthest:
            return rows
    raise ValueError(f"No return within {LIMIT} bytes of {entry:#x}")


# Single-byte opcodes of the d8 short branches (bra and every Bcc). They were
# missed before, so a tail branch to a resolved entry went uncounted.
SHORT = frozenset(range(0xC0, 0xCB))


def scan(image, wanted):
    """Raw direct transfers to the wanted entries, including d8 short branches.
    Each hit is only a candidate; the short branches are confirmed in static."""
    hits = {address: [] for address in wanted}
    data, base = image.data, image.base
    forms = ((rb"[\xcc\xcd\xdc\xdd]", 1), (rb"\xfa\xff|\xfc\xff", 2), (rb"[\xc0-\xca]", 1))
    for pattern, skip in forms:
        for match in re.finditer(pattern, data):
            at = match.start()
            op = data[at]
            if op in SHORT:
                size, kind = 1, "short"
            else:
                size = 4 if op in (0xDC, 0xDD, 0xFC) else 2
                kind = {0xCC: "jmp", 0xDC: "jmp", 0xCD: "call", 0xDD: "call"}.get(op, "calls")
            delta = int.from_bytes(data[at + skip:at + skip + size], "little", signed=True)
            if base + at + delta in hits:
                frame = data[at + skip + size:at + skip + size + 2] if kind == "call" else b""
                hits[base + at + delta].append((base + at, kind, frame.hex()))
    return hits


def confirm(image, site, entry):
    """Both lead-ins must decode a transfer to the entry exactly at the site."""
    texts = set()
    for lead in LEADS:
        rows = {row[0]: row for row in image.decode(site - lead, site + 8)}
        if site not in rows or target(rows[site][3]) != entry:
            return None
        texts.add(f"{rows[site][2]} {rows[site][3]}".replace(f"{entry:#x}", "entry"))
    return texts.pop() if len(texts) == 1 else None


def static(image, entry, hits, sample=SAMPLE):
    rows = function(image, entry)
    end = rows[-1][0] + len(rows[-1][1])
    returns = sorted({f"{op} {args}" for _, _, op, args in rows if op in ("ret", "retf", "rets", "rti")})
    callees = sorted({args.split(",")[0] for _, _, op, args in rows if op in ("call", "calls")})
    absolute = sorted({value for _, _, _, args in rows
                       for value in re.findall(r"\((0x[0-9a-f]{6,8})\)", args)})
    sites, short = [], []
    for site, kind, frame in hits[entry]:
        if kind == "short":
            # A raw d8 opcode may fall inside another instruction. Confirm the
            # decoded branch exactly at the site before it counts as a transfer.
            text = confirm(image, site, entry)
            if text is None:
                continue
            short.append(dict(site=hex(site), decoded=text))
            kind = text.split()[0]
        sites.append((site, kind, frame))
    kinds = Counter(f"{kind} {frame}".strip() for _, kind, frame in sites)
    checked = [site for site, kind, _ in sites if kind == "call"][:sample]
    decoded = Counter(confirm(image, site, entry) for site in checked)
    pointers = image.data.count(pack("<I", entry))
    return dict(address=hex(entry), window=[hex(entry), hex(end)],
                sha256=digest(image.bytes_at(entry, end)), instructions=len(rows),
                returns=returns, callees=callees, absolute=absolute,
                direct=dict(sorted(kinds.items())), first_sites=[hex(s) for s, _, _ in sites[:SAMPLE]],
                confirmed=dict(sorted((str(k), v) for k, v in decoded.items())),
                short_branches=short, literal_pointers=pointers)


def strings(image, needle):
    data, base = image.data, image.base
    starts = []
    at = data.find(needle)
    while at != -1:
        start = at
        while start and 32 <= data[start - 1] < 127:
            start -= 1
        starts.append(base + start)
        at = data.find(needle, at + 1)
    unique = sorted(set(starts))
    refs = sum(data.count(pack("<I", start)) for start in unique)
    return dict(matches=len(starts), strings=len(unique), first=[hex(s) for s in unique[:SAMPLE]],
                literal_refs=refs)


def adapter_frames():
    """CALL register lists and frames used by the adapter for each external name."""
    frames = {}
    for name, regs, size in re.findall(r"call (\w+),\[([^\]]*)\],(\d+)", ADAPTERS.read_text()):
        if name in NAMES:
            frames.setdefault(name, set()).add(f"[{regs}],{size}")
    return {name: sorted(values) for name, values in frames.items()}


def check(name, row, frames):
    """Fail closed. A resolution needs agreement of every static witness."""
    if row["outcome"] not in OUTCOMES:
        raise ValueError(f"Unknown outcome for {name}")
    if row["outcome"] == "not found":
        if not row["searched"] or row.get("entries"):
            raise ValueError(f"{name} needs a search record and no entry")
        return
    if not row["entries"] or not row.get("hardware"):
        raise ValueError(f"{name} needs an entry and a hardware boundary")
    if row["outcome"] == "candidate":
        if not row.get("confirm") or row.get("convention"):
            raise ValueError(f"{name} candidate needs a confirmation step")
        return
    entry, = row["entries"]
    frame, = frames[name]
    if set(entry["returns"]) != {f"ret {frame}"} or not entry["confirmed"]:
        raise ValueError(f"{name} returns disagree with the adapter frame")
    encodings = set(entry["direct"])
    if len(encodings) != 1 or not encodings.pop().startswith("call "):
        raise ValueError(f"{name} callers use mixed transfers")
    if set(entry["confirmed"]) != {f"call entry,{frame}"} or \
            sum(entry["confirmed"].values()) != sum(entry["direct"].values()):
        raise ValueError(f"{name} callers are not all confirmed with the adapter frame")
    if entry["literal_pointers"] or not set(row["convention"]) >= {
            "arguments", "result", "preserved", "clobbered", "stack"}:
        raise ValueError(f"{name} has indirect users or an incomplete convention")


def report(build):
    image = Image(build)
    wanted = {address for row in NAMES.values()
              for address, _ in row.get("entries", []) + row.get("examined", [])}
    hits = scan(image, wanted)
    frames = adapter_frames()
    verify.compare(set(frames), set(NAMES), "adapter names")
    names, needles = {}, {}
    for name, spec in NAMES.items():
        row = {key: value for key, value in spec.items() if key not in ("entries", "examined", "strings")}
        for field in ("entries", "examined"):
            if field in spec:
                # Confirm every caller of a proposed resolution, a sample otherwise.
                sample = None if spec["outcome"] == "resolved" else SAMPLE
                row[field] = [dict(static(image, address, hits, sample), role=role)
                              for address, role in spec[field]]
        row["adapter_frames"] = frames[name]
        row["strings"] = [needle.decode() for needle in spec["strings"]]
        for needle in spec["strings"]:
            needles[needle.decode()] = strings(image, needle)
        check(name, row, frames)
        names[name] = row
    counts = Counter(row["outcome"] for row in names.values())
    resolved = {name: row["entries"][0]["address"] for name, row in names.items()
                if row["outcome"] == "resolved"}
    return dict(scope="Olympus PEN-F E122 stock 3.1 build 3101 main block, static analysis only",
                main_sha256=image.sha256, cpu_base=hex(image.base),
                objdump_sha256=pins.TOOLS[OBJDUMP], source_sha256=digest(Path(__file__).read_bytes()),
                adapters_sha256=digest(ADAPTERS.read_bytes()),
                method=dict(window_limit=LIMIT, caller_leads=list(LEADS), caller_sample=SAMPLE),
                counts={outcome: counts[outcome] for outcome in OUTCOMES},
                resolved=resolved, names=names, strings=needles,
                executed_stock_instructions=0, physical_tests=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", required=True, type=Path)
    parser.add_argument("--compare", action="store_true")
    args = parser.parse_args()
    output = json.dumps(report(args.build), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.compare:
        if output.encode() != SAVED.read_bytes():
            raise SystemExit("Stock symbol evidence differs")
        print("Stock symbol classification matches byte for byte.")
    else:
        print(output, end="")
