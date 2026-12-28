#!/usr/bin/env python3
"""Prove a candidate TCP client sends zero application bytes before it is ever
pointed at the camera.

Phase 2 of the shell plan requires a raw client (``nc <host> 23``) that emits
no payload on connect or at rest: ``telnet`` and PuTTY in Telnet mode auto-send
IAC option negotiation, and stock PEN-F IAC handling is unknown, the leading
suspect for a shell that accepts the connection yet never answers. This harness
points the client at a loopback fixture that records every byte the client
sends and, optionally, feeds it a scripted greeting to check it still stays
silent after receiving data (an IAC-on-data client fails here too). It binds
only to the loopback host and never touches a camera or any other network.

A pass here means the client sent nothing on this machine during the
observation window; it cannot promise the same against unknown firmware, nor
rule out a client that stays quiet in-window and negotiates later. It only
removes the client itself as a cause within what was observed.
"""

from __future__ import annotations

import argparse
import selectors
import shlex
import socket
import subprocess
import sys
from dataclasses import dataclass


@dataclass
class Observation:
    connected: bool
    sent_by_client: bytes
    greeting_bytes: int
    window: float
    reset: bool = False

    @property
    def silent(self) -> bool:
        # A reset can drop bytes the client sent before they are read, so it
        # cannot certify silence: fail closed.
        return self.connected and not self.reset and self.sent_by_client == b""


def _render(template: list[str], host: str, port: int) -> list[str]:
    # Token replacement, not str.format: the client argv can be Python or shell
    # code whose own braces must survive untouched.
    return [arg.replace("{host}", host).replace("{port}", str(port)) for arg in template]


def observe_client(
    argv_template: list[str],
    *,
    seconds: float = 3.0,
    greeting: bytes = b"",
    host: str = "127.0.0.1",
    connect_timeout: float = 10.0,
) -> Observation:
    """Run the client against a loopback fixture and report what it sent.

    argv_template is the client command as an argv list; each ``{host}`` and
    ``{port}`` token is replaced with the fixture's address. The fixture accepts
    one connection, sends greeting (if any), then reads for seconds, collecting
    every byte the client sends. The client's own stdin is closed so that an
    interactive reader forwards nothing, mirroring an operator who types nothing.

    connect_timeout bounds the wait for the client to connect; it is kept
    separate from and larger than the observation window so a slow interpreter
    start under load is not mistaken for a client that never connects.
    """
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        listener.bind((host, 0))
        listener.listen(1)
        port = listener.getsockname()[1]
        listener.settimeout(connect_timeout)

        client = subprocess.Popen(
            _render(argv_template, host, port),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            try:
                conn, _ = listener.accept()
            except socket.timeout:
                return Observation(connected=False, sent_by_client=b"",
                                   greeting_bytes=0, window=seconds)
            with conn:
                if greeting:
                    conn.sendall(greeting)
                conn.setblocking(False)
                received, reset = _drain(conn, seconds)
            return Observation(connected=True, sent_by_client=received,
                               greeting_bytes=len(greeting), window=seconds, reset=reset)
        finally:
            client.terminate()
            try:
                client.wait(timeout=5)
            except subprocess.TimeoutExpired:
                client.kill()
                client.wait()
    finally:
        listener.close()


def _drain(conn: socket.socket, seconds: float) -> tuple[bytes, bool]:
    sel = selectors.DefaultSelector()
    sel.register(conn, selectors.EVENT_READ)
    deadline = _clock() + seconds
    chunks: list[bytes] = []
    reset = False
    try:
        while True:
            remaining = deadline - _clock()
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
                break
            chunks.append(chunk)
    finally:
        sel.close()
    return b"".join(chunks), reset


def _clock() -> float:
    import time

    return time.monotonic()


def _format(observation: Observation) -> str:
    if not observation.connected:
        return "NO CONNECTION: the client never reached the fixture."
    if observation.reset:
        return ("UNRELIABLE: the connection was reset before the window closed; "
                "bytes the client sent may have been dropped. Cannot certify silence.")
    if observation.silent:
        detail = " after a greeting" if observation.greeting_bytes else ""
        return (f"PASS: client sent 0 bytes in {observation.window:g}s{detail}. "
                "This window cannot catch negotiation sent later.")
    dump = observation.sent_by_client.hex(" ")
    return (f"FAIL: client sent {len(observation.sent_by_client)} byte(s): {dump}\n"
            "A raw client must send nothing. telnet and PuTTY send IAC "
            "negotiation; use nc or a client proven silent here.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--client", required=True,
                        help="client command with {host} and {port} tokens, e.g. 'nc {host} {port}'")
    parser.add_argument("--seconds", type=float, default=3.0,
                        help="observation window in seconds (default 3.0)")
    parser.add_argument("--greeting-hex", default="",
                        help="optional bytes the fixture sends to the client, as hex")
    args = parser.parse_args(argv)

    try:
        greeting = bytes.fromhex(args.greeting_hex) if args.greeting_hex else b""
    except ValueError:
        parser.error("--greeting-hex must be valid hex with an even number of digits")

    observation = observe_client(shlex.split(args.client), seconds=args.seconds, greeting=greeting)
    print(_format(observation))
    return 0 if observation.silent else 1


if __name__ == "__main__":
    sys.exit(main())
