"""Two real CLI processes over loopback, plus offline Supabase protocol checks."""

import json
import os
import subprocess
import sys
import unittest
from collections import deque
from contextlib import nullcontext
from http.client import HTTPConnection
from http.server import HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent
from threading import Thread
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

import videogames_ai as vg
from videogames_ai._auth import Project
from videogames_ai._rooms import Realtime, decode, remote_room
from videogames_ai.online import _negotiate, _options
from videogames_ai.project import init_project

FIXTURE = Path(__file__).parent / "fixtures" / "duel"


class OnlineTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        patcher = patch.dict(os.environ, VGSAI_HOME=str(self.base), VGSAI_ACCESS_TOKEN="private")
        patcher.start()
        self.addCleanup(patcher.stop)
        vg.link(FIXTURE)
        init_project("duel", self.base / "one")
        init_project("duel", self.base / "two")

    def test_cli_pair(self):
        cli = [sys.executable, "-m", "videogames_ai.cli"]
        with subprocess.Popen(
            [*cli, "host", "duel", "--seed", "92", "--local", "--json"],
            cwd=self.base / "one",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        ) as process:
            try:
                invitation = process.stderr.readline()
                self.assertIn("Invite", invitation)
                code = invitation.strip().split()[-1]
                guest = subprocess.run(
                    [*cli, "join", code, "--local", "--output", "~/runs/pair.json"],
                    cwd=self.base / "two",
                    env={**os.environ, "HOME": str(self.base), "USERPROFILE": str(self.base)},
                    text=True,
                    capture_output=True,
                    timeout=15,
                    check=True,
                )
                out, err = process.communicate(timeout=10)
                self.assertEqual(process.returncode, 0, err)
            finally:
                if process.poll() is None:
                    process.kill()
        self.assertIn("Game diagnostics", err)
        self.assertIn("Unranked", guest.stdout)
        self.assertNotIn(code, out + guest.stdout)
        self.assertNotIn("private", out + err + guest.stdout + guest.stderr)
        self.assertFalse((self.base / "two/~").exists())
        host, other = json.loads(out), json.loads((self.base / "runs/pair.json").read_text())
        self.assertEqual(host["verification"], "unverified")
        self.assertTrue(host["complete"])
        self.assertEqual(host["settings"], {"seed": 92})
        self.assertEqual(other["versions"], {"duel": "1.0"})
        self.assertEqual(other["matches"][0]["seed"], 92)
        self.assertEqual(host["matches"][0]["score_for"], other["matches"][0]["score_against"])

    def test_unsupported_recording_never_opens_a_room(self):
        options = {"agent": "policy:Bot", "record_dir": self.base / "new"}
        with (
            patch("videogames_ai.online.remote_room") as remote,
            patch("videogames_ai.online.local_room") as local,
        ):
            with self.assertRaisesRegex(ValueError, "does not support recordings"):
                vg.join("duel", "unused", **options)
            with self.assertRaisesRegex(ValueError, "does not support recordings"):
                vg.host("duel", local=True, **options)
            remote.assert_not_called()
            local.assert_not_called()

    def test_invalid_results_abort_before_completion(self):
        row = {"completed": True, "score_for": 1, "score_against": 0, "seed": 42}
        valid = {"settings": {}, "versions": {}, "matches": [dict(row, agent_side="home")]}
        cases = [
            ({"matches": valid["matches"], "versions": {}}, "settings"),
            ({"matches": valid["matches"], "settings": {}}, "versions"),
            (dict(valid, settings=[]), "settings"),
            (dict(valid, versions="1"), "versions"),
            (dict(valid, matches=[row]), "agent_side"),
            (dict(valid, matches=[dict(row, agent_side=" ")]), "agent_side"),
            (dict(valid, matches=[dict(row, agent_side=1)]), "agent_side"),
        ]
        for result, error in cases:
            link = Mock()
            with (
                self.subTest(result=result),
                patch("videogames_ai.online.local_room", return_value=nullcontext(link)),
                patch("videogames_ai.online._negotiate", return_value={"seed": 42}),
                patch("videogames_ai.online._run", return_value=result),
                self.assertRaisesRegex((TypeError, ValueError), error),
            ):
                vg.host("duel", agent="policy:Bot", local=True)
            link.send.assert_called_once_with({"abort": True})
            link.receive.assert_not_called()

    def test_browser_and_its_children_cannot_write_to_json_stdout(self):
        # Exercise actual file descriptors without redirecting the test process.
        script = dedent("""
            import json, os, subprocess, sys
            from unittest.mock import patch
            from videogames_ai._auth import _open_browser

            def noisy_browser(url):
                print("launcher output")
                os.write(1, b"direct output\\n")
                subprocess.run([sys.executable, "-c", "print('child output')"], check=True)
                if url == "failed":
                    raise OSError("browser failed")

            with patch("webbrowser.open", noisy_browser):
                _open_browser("ok")
                os.write(1, b'{"ok":')
                try:
                    _open_browser("failed")
                except OSError:
                    print(json.dumps(True) + "}")
        """)
        result = subprocess.run(
            [sys.executable, "-c", script],
            cwd=self.base,
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
        self.assertEqual(json.loads(result.stdout), {"ok": True})
        for diagnostic in ("launcher output", "direct output", "child output"):
            self.assertEqual(result.stderr.count(diagnostic), 2)

    def test_bad_invite_and_settings_never_launch_a_game(self):
        with self.assertRaises(ValueError):
            vg.join("duel", "12345", agent="policy:Bot", local=True)
        with self.assertRaises(ValueError):
            vg.join("duel", "not-uuid", agent="policy:Bot")
        with self.assertRaises(ValueError):
            vg.host("duel", agent="policy:Bot", seed=True)
        with self.assertRaisesRegex(ValueError, "Unsupported ruleset"):
            vg.benchmark("duel", agent="policy:Bot", ruleset="unknown")
        defaults = {"seed": 1, "fixture": None, "seconds": 5}
        for update in [
            {"agent": "remote:Code"},
            {"seed": -1},
            {"fixture": "../x"},
            {"seconds": False},
        ]:
            with self.assertRaises(ValueError):
                _options({**defaults, **update})
        link = Mock()
        link.receive.return_value = {"role": "guest", "game": "unknown"}
        with self.assertRaises(ValueError):
            _negotiate(link, "duel", "host", defaults)
        link.send.assert_not_called()
        self.assertEqual(decode("{}"), {})
        for raw in ["null", '{"x":', "X" * 4097]:
            with self.assertRaises((ValueError, TypeError)):
                decode(raw)

    def test_realtime_private_topics_heartbeat_and_rejection(self):
        ws = Mock()
        packets = deque(
            json.dumps({"event": "phx_reply", "ref": ref, "payload": {"status": "ok"}})
            for ref in ("1", "2")
        )
        ws.recv.side_effect = lambda **_: packets.popleft()
        project = Project()
        link = Realtime(project, ws, "abc", "host")
        for call in ws.send.call_args_list:
            join = json.loads(call.args[0])
            self.assertTrue(join["payload"]["config"]["private"])
            self.assertEqual(join["payload"]["access_token"], "private")
        link.heartbeat -= 25
        link.send({"step": 1, "data": {"buttons": 0}})
        self.assertEqual(json.loads(ws.send.call_args_list[-2].args[0])["event"], "heartbeat")
        last = ws.send.call_args.args[0]
        self.assertNotIn("private", last)
        packet = json.loads(last)
        self.assertEqual(packet["topic"], "realtime:vgsai:abc:host")
        packets.append(last)
        with self.assertRaisesRegex(ValueError, "Unexpected room"):
            link.receive(1)
        packet["topic"] = "realtime:vgsai:abc:guest"
        packets.append(json.dumps(packet))
        self.assertEqual(link.receive(1)["step"], 1)
        # The private channel wrapper does not count against the game message limit.
        packet["payload"]["payload"] = {"value": "x" * 4084}
        packets.append(json.dumps(packet))
        self.assertEqual(link.receive(1), packet["payload"]["payload"])
        packet["payload"]["payload"]["value"] += "x"
        packets.append(json.dumps(packet))
        with self.assertRaisesRegex(ValueError, "too large"):
            link.receive(1)
        packets.append(json.dumps({"event": "phx_reply", "payload": {"status": "error"}}))
        with self.assertRaises(ConnectionError):
            link.receive(1)

    def test_reject_insecure_project(self):
        with (
            patch.dict(
                os.environ, VGSAI_SUPABASE_URL="http://example.org", VGSAI_SUPABASE_KEY="fake"
            ),
            self.assertRaises(ValueError),
        ):
            Project()

    def test_login_loopback_and_session_refresh(self):
        from videogames_ai import _auth

        client = Project()
        client.token = None
        calls = []
        workers = []

        def listen(_address, handler):
            server = HTTPServer(("127.0.0.1", 0), handler)
            return server

        def open_browser(url):
            query = parse_qs(urlsplit(url).query)
            self.assertEqual(query["provider"], ["github"])
            self.assertEqual(query["code_challenge_method"], ["s256"])
            target = urlsplit(query["redirect_to"][0])

            def callback():
                conn = HTTPConnection("127.0.0.1", target.port, timeout=5)
                conn.request("GET", target.path + "?code=test")
                calls.append(conn.getresponse().status)
                conn.close()

            thread = Thread(target=callback)
            thread.start()
            workers.append(thread)

        with (
            patch.object(_auth, "HTTPServer", side_effect=listen),
            patch.object(_auth.webbrowser, "open", side_effect=open_browser),
            patch.object(
                client, "post", return_value={"access_token": "session", "refresh_token": "refresh"}
            ) as post,
        ):
            client.login()
            self.assertEqual(post.call_args.args[1]["auth_code"], "test")
            self.assertGreaterEqual(len(post.call_args.args[1]["code_verifier"]), 43)
            self.assertEqual(client.token, "session")
            self.assertFalse(client.renew())
            client.refresh_at = 0
            self.assertTrue(client.renew())
            post.assert_called_with(
                "/auth/v1/token?grant_type=refresh_token", {"refresh_token": "refresh"}
            )
        workers[0].join(5)
        self.assertEqual(calls, [200])

    def test_room_rpc_private_subscription_and_invite(self):
        from uuid import uuid4

        room, invite = str(uuid4()), str(uuid4())
        ws = Mock()
        ws.recv.side_effect = [
            json.dumps({"event": "phx_reply", "ref": ref, "payload": {"status": "ok"}})
            for ref in ("1", "2", "1", "2")
        ]
        announce = Mock()
        with (
            patch.object(Project, "post", return_value={"room": room, "invite": invite}) as rpc,
            patch("websockets.sync.client.connect") as connect,
        ):
            connect.return_value.__enter__.return_value = ws
            with remote_room("duel", None, announce) as host:
                announce.assert_called_once_with(invite)
                self.assertEqual(host.mine, f"realtime:vgsai:{room}:host")
                rpc.assert_called_with("/rest/v1/rpc/vgsai_create_room", {"game_id": "duel"})
            with remote_room("duel", invite, None) as guest:
                self.assertEqual(guest.theirs, host.mine)
                self.assertEqual(guest.mine, host.theirs)
                rpc.assert_called_with(
                    "/rest/v1/rpc/vgsai_join_room", {"game_id": "duel", "invite": invite}
                )
            url = connect.call_args.args[0]
            self.assertTrue(url.startswith("wss://"))
            self.assertNotIn("private", url)
            self.assertNotIn(invite, url)
