"""Exercise the silent-client verifier with loopback clients only."""

import shlex
import subprocess
import sys
import unittest

if __package__:
    from . import verify_silent_client
else:
    import verify_silent_client


def _client(snippet):
    # host and port arrive as argv, so the snippet's own braces never meet the
    # verifier's {host}/{port} token replacement.
    return [sys.executable, "-c", snippet, "{host}", "{port}"]


CONNECT = "import socket,sys,time\ns=socket.create_connection((sys.argv[1],int(sys.argv[2])))\n"
SILENT = CONNECT + "time.sleep(0.3)\n"
IAC_ON_CONNECT = CONNECT + "s.sendall(b'\\xff\\xfd\\x03')\ntime.sleep(0.3)\n"
NEWLINE = CONNECT + "s.sendall(b'\\r\\n')\ntime.sleep(0.3)\n"
REPLY_AFTER_GREETING = CONNECT + "s.recv(64)\ns.sendall(b'PONG')\ntime.sleep(0.3)\n"
READER_SILENT = CONNECT + "s.recv(64)\ntime.sleep(0.3)\n"
NO_CONNECT = "import sys\nsys.exit(0)\n"


class SilentClientTests(unittest.TestCase):
    def observe(self, snippet, **kwargs):
        kwargs.setdefault("seconds", 2.0)
        return verify_silent_client.observe_client(_client(snippet), **kwargs)

    def test_a_raw_silent_client_passes(self):
        observation = self.observe(SILENT)
        self.assertTrue(observation.connected)
        self.assertTrue(observation.silent)
        self.assertEqual(observation.sent_by_client, b"")

    def test_iac_negotiation_on_connect_is_caught(self):
        observation = self.observe(IAC_ON_CONNECT)
        self.assertFalse(observation.silent)
        self.assertEqual(observation.sent_by_client, b"\xff\xfd\x03")

    def test_a_bare_newline_is_caught(self):
        observation = self.observe(NEWLINE)
        self.assertFalse(observation.silent)
        self.assertEqual(observation.sent_by_client, b"\r\n")

    def test_bytes_sent_only_after_the_greeting_are_caught(self):
        observation = self.observe(REPLY_AFTER_GREETING, greeting=b"GREET")
        self.assertFalse(observation.silent)
        self.assertEqual(observation.sent_by_client, b"PONG")
        self.assertEqual(observation.greeting_bytes, 5)

    def test_a_client_that_only_reads_the_greeting_passes(self):
        observation = self.observe(READER_SILENT, greeting=b"GREET")
        self.assertTrue(observation.silent)
        self.assertEqual(observation.sent_by_client, b"")

    def test_a_client_that_never_connects_is_not_silent(self):
        observation = self.observe(NO_CONNECT, seconds=1.0)
        self.assertFalse(observation.connected)
        self.assertFalse(observation.silent)

    def test_cli_exit_code_and_verdict(self):
        passing = subprocess.run(
            [sys.executable, "-B", "-S", verify_silent_client.__file__,
             "--client", shlex.join(_client(SILENT)), "--seconds", "2"],
            capture_output=True, text=True)
        self.assertEqual(passing.returncode, 0)
        self.assertIn("PASS", passing.stdout)

        failing = subprocess.run(
            [sys.executable, "-B", "-S", verify_silent_client.__file__,
             "--client", shlex.join(_client(IAC_ON_CONNECT)), "--seconds", "2"],
            capture_output=True, text=True)
        self.assertEqual(failing.returncode, 1)
        self.assertIn("FAIL", failing.stdout)
        self.assertIn("ff fd 03", failing.stdout)


if __name__ == "__main__":
    unittest.main()
