"""Drive the virtual PEN-F step by step. All lens evidence and timing are synthetic."""

import argparse
from pathlib import Path
import sys

from body import BANKS, CONTEXTS, SUPPORTED
from controls import MF_SWITCH
from evidence import verify_stock
from preview import render
from protocol import Op
from workflow import drained_off, PROFILES, acknowledge, edge, fixture, query, record

KEYS = dict(fn1="CUSTOM_KEY", fn2="CUSTOM2_KEY", ok="OK_KEY", menu="MENU_KEY",
            up="UP_KEY", down="DOWN_KEY", left="LEFT_KEY", right="RIGHT_KEY")
DEMO = ("fn1", "ack", "sample", "stop", "stale", "sample", "move", "stop", "miss",
        "sample", "fn2", "retry", "ack", "stop", "sample", "hint", "clear", "fn1", "fn1",
        "old-ack", "fn1", "fn1", "timeout", "c3", "restart")
HELP = """Virtual controls
  fn1                        Dismiss Unavailable or toggle Snap when assigned
  fn2                        Cycle the preset, or toggle the strip in strip mode
  strip                      Use the Fn2 distance strip with left/right, OK and MENU
  distance                   Open the simulated stock AF/MF distance row
  setup, arrows, ok, menu    Edit the proposed menu using up, down, left and right
  c1 .. c4                   Apply a bank with a synthetic C-AF mode
  photo, video, playback, hsl, sleep, restart
Synthetic observations
  attach, unknown, remove, clear, manual, hint
  ack, old-ack, retry, stop, move, sample, stale, miss, timeout
  sample is a fresh position. stale inhibits the copy. miss offsets the pulse by two.
  Only stop supplies the independent motion-stop observation.
Type help for this list or quit to finish."""


class Lab:
    def __init__(self, native=False):
        if native:
            verify_stock()
        self.native = native
        self.body = fixture(native)
        self.frames = [record(self.body, "Synthetic lens attached. Simulated Fn keys assigned.")]

    def step(self, command):
        key = command.strip().lower()
        body, model = self.body, self.body.trace.oracle
        prefix = key
        if key in KEYS:
            gen = body.key_clock + 1
            owned = [body.route(edge(KEYS[key], release, self.native), sequence=gen + release, generation=gen)
                     for release in (0, 1)]
            if not any(owned):
                prefix += " passed through"
        elif key == "strip":
            body.live_strip = True
        elif key == "distance":
            body.open_distance_menu()
        elif key == "setup":
            body.open_setup()
        elif key in CONTEXTS:
            body.enter(key)
        elif key.upper() in BANKS:
            body.change_mode("C-AF", bank=key.upper())
        elif key == "restart":
            body.restart()
        elif key in ("attach", "unknown"):
            body.attach(SUPPORTED if key == "attach" else "unidentified", PROFILES)
            drained_off(body)
        elif key == "remove":
            body.attach(None)
        elif key == "hint":
            body.route(MF_SWITCH, sequence=body.key_clock + 1)
        elif key in ("clear", "manual"):
            if not model.session:
                raise ValueError("Attach the synthetic lens first")
            # These commands generate ordered synthetic levels. The hint cannot attest to a clear level.
            body.manual(model.session, key == "manual", sequence=body.key_clock + 1)
        elif key in ("ack", "old-ack", "retry", "stop", "move", "sample", "stale", "miss", "timeout"):
            if not body.active or body.status in ("timeout", "transfer_error"):
                raise ValueError("Start a fresh request first")
            if key in ("ack", "old-ack", "retry") and model.succeeded:
                raise ValueError("This attempt already completed its A3 transfer")
            if key in ("ack", "old-ack"):
                acknowledge(body, 0, self.native, inhibited=key == "old-ack")
            elif key in ("sample", "stale", "miss"):
                if not model.succeeded:
                    raise ValueError("Supply the A3 result with ack first")
                query(body, stock=self.native, inhibited=key == "stale", offset=2 if key == "miss" else 0)
            elif key == "timeout":
                body.observe(Op.TICK, now=model.target.deadline)
            elif key == "stop":
                body.observe(Op.STOP, value=1)
            else:
                body.observe(Op.MOVEMENT if key == "move" else Op.RETRY)
        else:
            raise ValueError("Unknown command. Type help for available inputs.")
        if body.picker:
            prefix += f" · {body.picker.kind} · {distance(body.picker.distance)}"
            if body.picker.distance not in body.profiles:
                prefix += " (grey)"
        if body.draft:
            d = body.draft
            values = ("Snap on" if d.enabled else "Snap off", distance(d.distance),
                      "Fn keys assigned" if d.assigned else "Fn keys unassigned")
            prefix += " · Editing " + values[d.row]
        row = record(body, prefix)
        self.frames.append(row)
        return row

    def replay(self):
        return {"Interactive session": self.frames}


def distance(mm):
    return "∞" if mm is None else f"{mm / 1000:g} m"


def describe(row):
    return (f"{row['tick']:4d}  {row['event']:<24}  {row['mode']:<10}  "
            f"{distance(row['mm']):>6}  {row['status']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", action="store_true", help="Compare each step on GNU MN10300")
    parser.add_argument("--demo", action="store_true", help="Run the bundled example")
    parser.add_argument("--html", type=Path, help="Save a replay to a new .html file")
    parser.add_argument("--source", type=Path, help="Local copy of the exact pinned UI file")
    parser.add_argument("commands", nargs="*", help="Run these commands instead of the console")
    args = parser.parse_args()
    if args.html and (args.html.suffix.lower() != ".html" or args.html.exists()):
        parser.error("Choose a new .html file")
    if args.demo and args.commands:
        parser.error("Choose a demo or an explicit command list")
    lab = Lab(args.native)
    print("PEN-F 3101 · Synthetic lens, clock and stop. No camera access.")
    print(describe(lab.frames[0]))
    commands = DEMO if args.demo else args.commands
    interactive = not commands and sys.stdin.isatty()
    if interactive:
        print(HELP)
    for command in commands or sys.stdin:
        key = command.strip().lower()
        if not key:
            continue
        if key == "quit":
            break
        if key == "help":
            print(HELP)
            continue
        try:
            print(describe(lab.step(command)), flush=True)
        except ValueError as exc:
            if not interactive:
                parser.error(str(exc))
            print(str(exc), file=sys.stderr)
    if args.html:
        page = render(lab.replay(), args.native, source=args.source)
        with args.html.open("x", encoding="utf-8") as file:
            file.write(page)
        print(f"Saved {len(lab.frames)} frames to {args.html}")


if __name__ == "__main__":
    main()
