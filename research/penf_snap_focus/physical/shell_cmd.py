#!/usr/bin/env python3
"""Connect to the PEN-F port-23 shell, wait for its USR> prompt, then send one
command terminated with CRLF and print the reply with arrival times.

The shell needs CRLF and needs the command sent after its prompt: with LF, or
with the line sent before the prompt, it stays mute. Read-only commands only;
never send flash/file/prm or anything that writes or moves.
"""

import argparse
import selectors
import socket
import sys
import time

PROMPT = b"USR>"


def _reader(conn):
    sel = selectors.DefaultSelector()
    sel.register(conn, selectors.EVENT_READ)
    return sel


def read_until(sel, conn, marker, deadline, prefix=b""):
    buf = prefix
    if marker in buf:
        return buf, True, False
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return buf, (marker in buf), False
        if not sel.select(remaining):
            return buf, (marker in buf), False
        try:
            chunk = conn.recv(4096)
        except (BlockingIOError, InterruptedError):
            continue
        except ConnectionResetError:
            return buf, (marker in buf), True
        if not chunk:
            return buf, (marker in buf), True
        buf += chunk
        if marker in buf:
            return buf, True, False


def collect(sel, conn, seconds, start):
    events = []
    deadline = time.monotonic() + seconds
    reset = closed = False
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        if not sel.select(remaining):
            break
        try:
            chunk = conn.recv(4096)
        except (BlockingIOError, InterruptedError):
            continue
        except ConnectionResetError:
            reset = True
            break
        if not chunk:
            closed = True
            break
        events.append((time.monotonic() - start, chunk))
    return events, reset, closed


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", required=True)
    parser.add_argument("--port", type=int, default=23)
    parser.add_argument("--command", default="lens focus b 0")
    parser.add_argument("--seconds", type=float, default=12.0)
    parser.add_argument("--prompt-wait", type=float, default=4.0)
    parser.add_argument("--connect-timeout", type=float, default=10.0)
    args = parser.parse_args(argv)

    try:
        conn = socket.create_connection((args.host, args.port), timeout=args.connect_timeout)
    except OSError as exc:
        print(f"NO CONNECTION to {args.host}:{args.port} ({exc})")
        return 1

    # The socket stays blocking: the selector only gates when to read, and
    # sendall on a non-blocking socket could raise BlockingIOError mid-send.
    start = time.monotonic()
    sel = _reader(conn)
    try:
        banner, got, dead = read_until(sel, conn, PROMPT, start + args.prompt_wait)
        if not got and not dead:
            # The prompt may only appear after a line: prime once with a bare
            # CRLF (an empty command), then keep searching the same buffer.
            conn.sendall(b"\r\n")
            banner, got, dead = read_until(sel, conn, PROMPT,
                                           time.monotonic() + args.prompt_wait, prefix=banner)
        print(f"prompt seen: {got}   banner={banner!r}")
        if dead:
            print("peer closed before the prompt")
            return 1
        if not got:
            # Sending the command now would go to a mute/backlog-1 shell and
            # poison the next reconnect; refuse and report instead.
            print("prompt never seen; command NOT sent. Space the next "
                  "connection ~30 s and retry.")
            return 2

        conn.sendall(args.command.encode("ascii") + b"\r\n")
        print(f"sent CRLF: {args.command!r}")
        events, reset, closed = collect(sel, conn, args.seconds, start)
    finally:
        sel.close()
        conn.close()

    data = b"".join(chunk for _, chunk in events)
    print(f"reply bytes={len(data)} window={args.seconds:g}s"
          + (" RESET" if reset else "") + (" PEER-CLOSED" if closed else ""))
    for offset, chunk in events:
        print(f"  +{offset:5.2f}s  {chunk.hex(' ')}  {chunk!r}")
    if reset or not data:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
