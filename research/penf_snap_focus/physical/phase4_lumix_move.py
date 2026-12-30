#!/usr/bin/env python3
"""Guarded single-step helper for the proposed phase 4 Lumix 14 mm first moves.

**Blocked / review tooling.** Phase 4 motion is NOT qualified (see
PHASE4-LUMIX-FIRST-MOVES.md). This helper exists only to make the host side of
a single, independently reviewed move impossible to get wrong once -- and only
once -- every safeguard in that document has been met. It does not relax any
safeguard and does not decide that a move is safe.

Design guarantees:

* It sends AT MOST ONE ``lens focus`` line per process run. A single approved
  step is resolved, the send fires once through ``SingleShot`` and the run ends.
  There is no loop, no retry, no resend-on-silence and no auto-advance. Passing
  more than one step to the approval flag is an argparse error, not a chain.
* It NEVER generates or hand-types an A3 value. The only lines it can send are
  the exact reviewed strings in ``WHITELIST``, copied byte for byte from the
  PHASE4 doc table and keyed by a step id (``4.1`` .. ``4.5`` and the three
  separately reviewed ``later-0.5m``, ``later-5m`` and ``last-inf`` lines). The
  excluded 0.3 m row has no line and no id, so it can never be selected.
* It refuses anything that is not a reviewed line: hand-typed values, a ``0x``
  prefix on either token, and the SF-006 parser traps (``3 2000`` = 8192 mm;
  ``0x0003 0x07d0`` = both zero). Rejection sends nothing and reports why.
* Sending requires the explicit ``--approved-step <id>`` flag plus ``--host``.
  Without the approval flag the tool only previews the required line and the
  approval checklist / abort pointers, and exits without sending.

``a3_field`` and the whitelist are pure (no I/O). The only send path calls
shell_cmd.main once; the real socket is reached only with a real ``--host`` and
``--approved-step``. The offline tests inject a fake sender, so they contact no
camera and open no socket.

A3 encoding (SF-006, "Lens focus diagnostic arguments"): for selector ``0003``
the argument is in millimetres. The builder treats it as a signed 32-bit
integer, divides by five truncating toward zero and keeps the low 16 bits; the
descriptor stores the low byte first. ``FFFFFFFF`` (-1) takes the special branch
that writes ``ffff``. So each finite A3 unit is 5 mm.
"""

import argparse
from collections import namedtuple
import sys

if __package__:
    from . import shell_cmd
else:
    import shell_cmd

# Selector 0003 = LENS_FOCUS_MODE_DST_ABS; argument in millimetres (SF-006).
SELECTOR = "0003"

# Pointers into the review sheet. Keep these as text, not live links: the whole
# point is to make a human open the sheet and clear the step before sending.
DOC = "research/penf_snap_focus/physical/PHASE4-LUMIX-FIRST-MOVES.md"
CHECKLIST_POINTER = f"{DOC} -> 'Required before any movement'"
ABORT_POINTER = f"{DOC} -> 'Stop and close'"


def a3_field(mm):
    """Encode a selector-0003 millimetre argument into the 16-bit A3 field.

    Mirrors the stock ``0x6017bcc1..0x6017bce0`` builder exactly: treat ``mm`` as
    a signed 32-bit integer, divide by five truncating toward zero, keep the low
    16 bits. The value -1 (``0xFFFFFFFF``) takes the special branch returning
    ``0xffff``; every other value is divided, so -10 (``0xFFFFFFF6``) gives
    ``0xfffe``, not the sentinel.
    """
    if not isinstance(mm, int) or isinstance(mm, bool):
        raise TypeError("a3_field expects an int millimetre argument")
    value = mm & 0xFFFFFFFF
    signed = value - 0x1_0000_0000 if value & 0x8000_0000 else value
    if signed == -1:                       # FFFFFFFF special branch -> ffff
        return 0xFFFF
    quotient = abs(signed) // 5            # truncate toward zero with ints
    if signed < 0:
        quotient = -quotient
    return quotient & 0xFFFF


def a3_bytes(field):
    """Return the two descriptor bytes for a 16-bit A3 field, low byte first."""
    return bytes((field & 0xFF, (field >> 8) & 0xFF))


def _signed_from_token(token):
    """Interpret a bare hexadecimal token as the signed 32-bit parser argument."""
    value = int(token, 16) & 0xFFFFFFFF
    return value - 0x1_0000_0000 if value & 0x8000_0000 else value


Step = namedtuple("Step", "step_id nominal token mm field line note")

# The reviewed PHASE4 table, copied byte for byte. mm and field are the SF-006
# values; the module self-check below proves each line, its mm and its field
# agree through a3_field, so a typo here fails at import time rather than on air.
_TABLE = (
    ("4.1",        "2 m",      "000007D0", 2000, 0x0190, "first move; current manual target"),
    ("4.2",        "1 m",      "000003E8", 1000, 0x00C8, "does the sharp plane move closer"),
    ("4.3",        "2 m",      "000007D0", 2000, 0x0190, "does the original plane return"),
    ("4.4",        "3 m",      "00000BB8", 3000, 0x0258, "does the sharp plane move farther"),
    ("4.5",        "2 m",      "000007D0", 2000, 0x0190, "does it return from this side too"),
    ("later-0.5m", "0.5 m",    "000001F4", 500,  0x0064, "later, separate review: near approach"),
    ("later-5m",   "5 m",      "00001388", 5000, 0x03E8, "later, separate review: far approach"),
    ("last-inf",   "Infinity", "FFFFFFFF", -1,   0xFFFF, "last, separate review: infinity endpoint"),
)


def _build_whitelist():
    whitelist = {}
    for step_id, nominal, token, mm, field, note in _TABLE:
        line = f"lens focus {SELECTOR} {token}"
        step = Step(step_id, nominal, token, mm, field, line, note)
        # Lock the table to SF-006: the token, its signed value and the field
        # must agree through a3_field. Any edit that breaks this fails on import.
        if _signed_from_token(token) != mm:
            raise AssertionError(f"token {token!r} does not parse to {mm} mm")
        if a3_field(mm) != field:
            raise AssertionError(f"a3_field({mm}) != {field:#06x} for step {step_id}")
        whitelist[step_id] = step
    return whitelist


WHITELIST = _build_whitelist()
REVIEWED_LINES = frozenset(step.line for step in WHITELIST.values())
_LINE_TO_STEP = {step.line: step for step in WHITELIST.values()}


def lookup_step(step_id):
    """Return the reviewed Step for a step id, or raise ValueError.

    Unknown ids -- including the excluded 0.3 m row, which has no id -- are
    rejected here, so nothing outside the reviewed table can ever be selected.
    """
    try:
        return WHITELIST[step_id]
    except KeyError:
        known = ", ".join(WHITELIST)
        raise ValueError(f"{step_id!r} is not a reviewed phase 4 step (known: {known})")


def ensure_sendable(line):
    """Return the matching Step if ``line`` is a reviewed line, else raise.

    Defense in depth around the send path. Rejects a ``0x`` prefix explicitly
    (both tokens would parse as zero) and rejects anything not byte-identical to
    a reviewed line: hand-typed values and the ``3 2000`` style traps included.
    """
    if "0x" in line.lower():
        raise ValueError(
            f"refusing a line with a 0x prefix (both tokens parse as zero): {line!r}")
    if line not in REVIEWED_LINES:
        raise ValueError(
            f"refusing a line that is not a reviewed phase 4 step: {line!r}")
    return _LINE_TO_STEP[line]


class SingleShot:
    """Wrap a sender so one instance fires at most once; a second call raises.

    This guards a single send_step call: the instance is created per call, so it
    catches a double fire within one send, not a loop over send_step itself. The
    process-level "one send per run" guarantee is kept by main(), which resolves
    one approved step and calls send_step exactly once before the run ends.
    """

    def __init__(self, sender):
        self._sender = sender
        self._fired = False

    def __call__(self, argv):
        if self._fired:
            raise RuntimeError("one approved step per run; refusing a second send")
        self._fired = True
        return self._sender(argv)


def send_step(step, host, port=23, sender=None):
    """Send exactly one reviewed step through shell_cmd.main (or an injected sender).

    ``step`` must be a Step from the whitelist. The line is revalidated, wrapped
    in SingleShot and sent once. Returns the sender's exit code.
    """
    ensure_sendable(step.line)             # never trust the caller's line
    shot = SingleShot(sender if sender is not None else shell_cmd.main)
    argv = ["--host", host, "--port", str(port), "--command", step.line]
    return shot(argv)


def _describe(step):
    field = a3_field(step.mm)
    pretty = f"{field:04x}"
    byte_pairs = a3_bytes(field).hex(" ")
    return (f"step {step.step_id} ({step.nominal}): {step.note}\n"
            f"  required line : {step.line}\n"
            f"  A3 field      : {pretty}  (bytes {byte_pairs}, low byte first)\n"
            f"  approval      : {CHECKLIST_POINTER}\n"
            f"  abort / stop  : {ABORT_POINTER}")


def _print_catalogue(stream):
    stream.write("Reviewed phase 4 steps (preview with --step, send with "
                 "--approved-step):\n")
    for step in WHITELIST.values():
        stream.write(f"  {step.step_id:<11} {step.nominal:<9} {step.line}\n")
    stream.write("Excluded: 0.3 m has no reviewed line and cannot be selected.\n")


def main(argv=None, sender=None):
    parser = argparse.ArgumentParser(
        description="Preview or send one reviewed phase 4 Lumix move. Blocked "
                    "tooling: a single approved step per run, no chaining.")
    parser.add_argument("--step", metavar="ID",
                        help="name a step to PREVIEW (prints the line and "
                             "pointers; sends nothing)")
    parser.add_argument("--approved-step", metavar="ID", dest="approved_step",
                        help="explicit approval flag: send this one reviewed "
                             "step (requires --host)")
    parser.add_argument("--host", help="camera host; only used with --approved-step")
    parser.add_argument("--port", type=int, default=23)
    parser.add_argument("--list", action="store_true",
                        help="list the reviewed steps and exit")
    args = parser.parse_args(argv)

    if args.list:
        _print_catalogue(sys.stdout)
        return 0

    # Preview-only path: no approval flag means print the required line and the
    # pointers, then exit without sending.
    if not args.approved_step:
        step_id = args.step
        if not step_id:
            print("No step named. Preview a step with --step <id> or send it "
                  "with --approved-step <id>.")
            _print_catalogue(sys.stdout)
            print(f"Approval checklist: {CHECKLIST_POINTER}")
            print(f"Abort / stop      : {ABORT_POINTER}")
            return 2
        try:
            step = lookup_step(step_id)
        except ValueError as error:
            print(f"ERROR: {error}")
            return 2
        print("PREVIEW ONLY - nothing sent. Add --approved-step and --host to send.")
        print(_describe(step))
        return 0

    # Send path: exactly one approved step, fired once.
    if args.step and args.step != args.approved_step:
        print(f"ERROR: --step {args.step!r} does not match "
              f"--approved-step {args.approved_step!r}")
        return 2
    try:
        step = lookup_step(args.approved_step)
    except ValueError as error:
        print(f"ERROR: {error}")
        return 2
    if not args.host:
        print("ERROR: --approved-step requires --host. Sending nothing.")
        print(f"Required line: {step.line}")
        return 2

    print(_describe(step))
    print(f"Sending one approved step {step.step_id} to {args.host}:{args.port} "
          f"(press nothing else; observe per the abort pointer).")
    return send_step(step, args.host, port=args.port, sender=sender)


if __name__ == "__main__":
    sys.exit(main())
