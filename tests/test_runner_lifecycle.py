"""Exercise the runner pipe using small, real child processes."""

import os
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent
from unittest.mock import Mock, patch

from videogames_ai import online
from videogames_ai._rooms import LIMIT, encode


class RunnerLifecycleTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.link = Mock()
        self.link.receive.side_effect = lambda timeout: self.link.send.call_args.args[0]

    def drive(self, script):
        command = [sys.executable, "-c", dedent(script)]
        return online.drive(self.link, command, self.root, os.environ.copy())

    def test_compact_message_fits_while_pretty_printed_message_would_overflow(self):
        process = self.drive("""
            from videogames_ai.peer import Peer
            peer = Peer()
            message = {"inputs": [0] * 1500}
            assert peer.exchange(message) == message
            peer.close()
        """)
        self.assertEqual(process.returncode, 0)
        envelope = self.link.send.call_args.args[0]
        self.assertLess(len(encode(envelope)), LIMIT)
        self.assertEqual(envelope["data"]["inputs"], [0] * 1500)

    def test_finalization_keeps_room_alive_and_waits_for_exit(self):
        with patch.object(online, "KEEPALIVE_SECONDS", 0.05):
            process = self.drive("""
                import time
                from pathlib import Path
                from videogames_ai.peer import Peer
                peer = Peer()
                peer.exchange({"frame": 0})
                peer.close()
                time.sleep(0.25)
                Path("saved").touch()
            """)
        self.assertEqual(process.returncode, 0)
        self.assertTrue((self.root / "saved").exists())
        self.assertGreaterEqual(self.link.maintain.call_count, 2)

    def test_hung_finalization_times_out(self):
        with (
            patch.object(online, "FINALIZE_SECONDS", 0.15),
            patch.object(online, "KEEPALIVE_SECONDS", 0.05),
            self.assertRaisesRegex(TimeoutError, "failed to exit"),
        ):
            self.drive("""
                import time
                from videogames_ai.peer import Peer
                Peer().close()
                time.sleep(4)
            """)
        self.link.maintain.assert_called()

    @unittest.skipUnless(hasattr(os, "fork"), "detached protocol writers require POSIX")
    def test_timeout_mid_message_with_detached_writer(self):
        # The worker is outside the runner's process group. It keeps stdout
        # open until the SDK closes stdin, with a safety timeout for failures.
        with (
            patch.object(online, "STEP_SECONDS", 0.3),
            self.assertRaisesRegex(TimeoutError, "did not respond"),
        ):
            start = time.monotonic()
            self.drive("""
                import os, select, time
                print("{}", flush=True)
                input()
                if os.fork() == 0:
                    os.setsid()
                    os.write(1, b'{')
                    select.select([0], [], [], 4)
                    os._exit(0)
                time.sleep(4)
            """)
        self.assertLess(time.monotonic() - start, 3)

    @unittest.skipUnless(hasattr(os, "fork"), "forked protocol writers require POSIX")
    def test_interrupt_and_timeout_do_not_wait_for_forked_writers(self):
        script = """
            import os, time
            from videogames_ai.peer import Peer
            peer = Peer()
            if os.fork() == 0:
                time.sleep(4)
                os._exit(0)
            peer.exchange({"ready": True})
            time.sleep(4)
        """
        for error in (KeyboardInterrupt, TimeoutError):
            self.link.reset_mock()

            def maintain(error=error):
                if self.link.send.called and error is KeyboardInterrupt:
                    raise KeyboardInterrupt

            self.link.maintain.side_effect = maintain
            with (
                self.subTest(error=error),
                patch.object(online, "STEP_SECONDS", 0.3),
                patch.object(online, "KEEPALIVE_SECONDS", 0.05),
            ):
                start = time.monotonic()
                with self.assertRaises(error):
                    self.drive(script)
                self.link.send.assert_called_once()
                self.assertLess(time.monotonic() - start, 3)
