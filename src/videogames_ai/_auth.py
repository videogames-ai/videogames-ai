"""Short-lived SDK sessions. Only the parent process talks to Supabase."""

import base64
import hashlib
import http.client
import json
import os
import secrets
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

# Public browser settings. Users of another project must supply both values.
URL = "https://zzkguqkudusbdeydppwf.supabase.co"
KEY = "sb_publishable_2StHc_LxOYJwwRUbQnZszQ_Jzm8tEVL"
CALLBACK_PATH = "/auth/callback/"


def _open_browser(url):
    # Browser launchers can spawn children that write directly to fd 1.
    # Keep their output away from the CLI's JSON even after open() returns.
    sys.stdout.flush()
    saved = os.dup(1)
    try:
        os.dup2(2, 1)
        try:
            webbrowser.open(url)
        finally:
            sys.stdout.flush()
    finally:
        os.dup2(saved, 1)
        os.close(saved)


class Project:
    def __init__(self):
        self.url = os.getenv("VGSAI_SUPABASE_URL", URL).rstrip("/")
        self.key = os.getenv("VGSAI_SUPABASE_KEY", KEY if self.url == URL else "")
        target = urlsplit(self.url)
        self.loopback = target.scheme == "http" and target.hostname == "127.0.0.1"
        if (
            not self.key
            or not target.hostname
            or target.username
            or target.password
            or target.path
            or target.query
            or target.fragment
            or (target.scheme != "https" and not self.loopback)
        ):
            raise ValueError("Invalid online match settings.")
        self.netloc = target.netloc
        self.token = os.getenv("VGSAI_ACCESS_TOKEN")
        self.refresh = None
        self.refresh_at = float("inf")

    def post(self, path, body):
        connection = http.client.HTTPConnection if self.loopback else http.client.HTTPSConnection
        client = connection(self.netloc, timeout=12)
        headers = {"apikey": self.key, "Content-Type": "application/json"}
        if self.token and path.startswith("/rest/"):
            headers["Authorization"] = f"Bearer {self.token}"
        try:
            client.request("POST", path, body=json.dumps(body), headers=headers)
            response = client.getresponse()
            if response.status >= 400:
                if response.status == 404:
                    raise RuntimeError("Online matches are unavailable. Use --local to practice.")
                if response.status == 401:
                    raise RuntimeError("Your session expired. Sign in again to continue.")
                if path.endswith("vgsai_join_room"):
                    raise RuntimeError("Invite invalid, expired, already used or for another game.")
                raise RuntimeError(f"The match service rejected the request ({response.status}).")
            if response.status != 200:
                raise RuntimeError("Unexpected response from the match service.")
            return json.loads(response.read(65536))
        except http.client.HTTPException as exc:
            raise RuntimeError("Could not connect to the match service.") from exc
        finally:
            client.close()

    def _session(self, grant, body):
        session = self.post(f"/auth/v1/token?grant_type={grant}", body)
        if not isinstance(session, dict) or not session.get("access_token"):
            raise RuntimeError("Sign-in failed. Please try again.")
        self.token, self.refresh = session["access_token"], session.get("refresh_token")
        self.refresh_at = time.monotonic() + max(5, session.get("expires_in", 3600) - 90)

    def renew(self):
        if not self.refresh or time.monotonic() < self.refresh_at:
            return False
        self._session("refresh_token", {"refresh_token": self.refresh})
        return True

    def login(self):
        if self.token:
            return
        if self.loopback:
            raise ValueError("Browser sign-in is unavailable for this connection.")
        verifier = secrets.token_urlsafe(64)
        digest = hashlib.sha256(verifier.encode()).digest()
        code = []

        class Callback(BaseHTTPRequestHandler):
            def setup(self):
                self.request.settimeout(3)
                super().setup()

            def log_message(self, *args):
                pass  # Never log the authorization code.

            def do_GET(self):
                target = urlsplit(self.path)
                params = parse_qs(target.query)
                if (
                    self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}"
                    or target.path != CALLBACK_PATH
                    or "code" not in params
                ):
                    if target.path == CALLBACK_PATH and "error" in params:
                        code.append(None)
                    self.send_error(400, "Invalid sign-in link. Start sign-in again from vgsai.")
                    return
                code.append(params["code"][0])
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")
                self.end_headers()
                self.wfile.write(b"Return to vgsai to check sign-in. You can close this tab.")

        try:
            server = HTTPServer(("127.0.0.1", 4000), Callback)
        except OSError as exc:
            raise RuntimeError(
                "Cannot start sign-in. Close any other app using port 4000 and try again."
            ) from exc
        with server:
            query = urlencode(
                {
                    "provider": "github",
                    "redirect_to": f"http://127.0.0.1:{server.server_port}{CALLBACK_PATH}",
                    "code_challenge": base64.urlsafe_b64encode(digest).decode().rstrip("="),
                    "code_challenge_method": "s256",
                }
            )
            url = f"{self.url}/auth/v1/authorize?{query}"
            print(f"Sign in with GitHub in your browser\n{url}", file=sys.stderr, flush=True)
            _open_browser(url)
            deadline = time.monotonic() + 180
            while not code:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Sign-in timed out")
                server.timeout = 1
                server.handle_request()
        if not code[0]:
            raise RuntimeError("GitHub sign-in was declined or failed")
        self._session("pkce", {"auth_code": code[0], "code_verifier": verifier})
