"""Exercise the port-23 shell client against loopback fixtures only."""

import contextlib
import io
import socket
import threading
import time
import unittest

if __package__:
    from . import shell_cmd
else:
    import shell_cmd

REPLY = b"b0 ad 00 00\r\nUSR> "


def _loopback_available():
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        probe.bind(("127.0.0.1", 0))
        return True
    except OSError:
        return False
    finally:
        probe.close()


def _recv_line(conn):
    buf = b""
    while b"\r\n" not in buf:
        chunk = conn.recv(64)
        if not chunk:
            break
        buf += chunk
    return buf


@contextlib.contextmanager
def fixture(behavior):
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    server.settimeout(5)

    def run():
        try:
            conn, _ = server.accept()
        except OSError:
            return
        with conn:
            try:
                behavior(conn)
            except OSError:
                pass

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    try:
        yield server.getsockname()[1]
    finally:
        server.close()
        thread.join(timeout=2)


def _prompt_on_connect(conn):
    conn.sendall(b"USR> ")
    _recv_line(conn)
    conn.sendall(REPLY)


def _prompt_after_line(conn):
    _recv_line(conn)
    conn.sendall(b"USR> ")
    _recv_line(conn)
    conn.sendall(REPLY)


def _never_prompts(conn):
    _recv_line(conn)
    _recv_line(conn)


@unittest.skipUnless(_loopback_available(), "loopback TCP bind unavailable")
class ShellCmdTests(unittest.TestCase):
    def run_main(self, port, **extra):
        argv = ["--host", "127.0.0.1", "--port", str(port),
                "--seconds", "1", "--prompt-wait", "1"]
        for key, value in extra.items():
            argv += [f"--{key.replace('_', '-')}", str(value)]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = shell_cmd.main(argv)
        return code, out.getvalue()

    def test_reads_the_reply_when_the_prompt_arrives_on_connect(self):
        with fixture(_prompt_on_connect) as port:
            code, text = self.run_main(port)
        self.assertEqual(code, 0)
        self.assertIn("prompt seen: True", text)
        self.assertIn("b0 ad 00 00", text)

    def test_primes_with_crlf_when_the_prompt_follows_a_line(self):
        with fixture(_prompt_after_line) as port:
            code, text = self.run_main(port)
        self.assertEqual(code, 0)
        self.assertIn("prompt seen: True", text)
        self.assertIn("b0 ad 00 00", text)

    def test_a_missing_prompt_refuses_to_send_and_exits_nonzero(self):
        with fixture(_never_prompts) as port:
            code, text = self.run_main(port)
        self.assertEqual(code, 2)
        self.assertIn("prompt seen: False", text)
        self.assertIn("command NOT sent", text)
        self.assertNotIn("sent CRLF", text)

    def test_a_prompt_split_across_reads_is_still_matched(self):
        near, far = socket.socketpair()
        sel = shell_cmd._reader(near)
        try:
            far.sendall(b"US")
            _, got, _ = shell_cmd.read_until(sel, near, shell_cmd.PROMPT,
                                             time.monotonic() + 0.3)
            self.assertFalse(got)
            far.sendall(b"R> ")
            banner, got, _ = shell_cmd.read_until(sel, near, shell_cmd.PROMPT,
                                                  time.monotonic() + 0.3, prefix=b"US")
            self.assertTrue(got)
            self.assertIn(b"USR>", banner)
        finally:
            sel.close()
            near.close()
            far.close()

    def test_a_closed_port_is_reported_as_no_connection(self):
        spare = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        spare.bind(("127.0.0.1", 0))
        port = spare.getsockname()[1]
        spare.close()
        code, text = self.run_main(port, connect_timeout=2)
        self.assertEqual(code, 1)
        self.assertIn("NO CONNECTION", text)


if __name__ == "__main__":
    unittest.main()
