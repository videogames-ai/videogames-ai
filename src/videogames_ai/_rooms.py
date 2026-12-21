"""One bidirectional private room, or a loopback-only practice connection."""

import json
import re
import secrets
import socket
import time
from contextlib import contextmanager
from urllib.parse import urlencode
from uuid import UUID

from ._auth import Project

LIMIT = 4096
REALTIME_LIMIT = 2 * LIMIT  # The service wraps our message in its own JSON envelope.
INVITE_SECONDS = 300


def encode(data):
    raw = json.dumps(data, allow_nan=False, separators=(",", ":"))
    if len(raw) > LIMIT:
        raise ValueError("Online message too large")
    return raw


def decode(raw, *, limit=LIMIT):
    if not raw:
        raise ConnectionError("Opponent disconnected")
    if len(raw) > limit:
        raise ValueError("Online message too large")
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise ValueError("Invalid online message") from exc
    if not isinstance(data, dict):
        raise TypeError("Expected an online message object")
    return data


class Realtime:
    """Supabase Realtime v1 JSON protocol. Each seat can write just one topic."""

    def __init__(self, project, ws, room, role):
        self.project = project
        self.ws = ws
        self.ref = 0
        self.heartbeat = time.monotonic()
        self.mine = f"realtime:vgsai:{room}:{role}"
        peer = "guest" if role == "host" else "host"
        self.theirs = f"realtime:vgsai:{room}:{peer}"
        # A guest only announces itself after both private subscriptions succeed.
        for topic in (self.theirs, self.mine):
            ref = self.push(
                topic,
                "phx_join",
                {
                    "access_token": project.token,
                    "config": {
                        "private": True,
                        "broadcast": {"ack": False, "self": False},
                        "presence": {"enabled": False},
                        "postgres_changes": [],
                    },
                },
            )
            self.receive(12, joining=ref)

    def push(self, topic, event, payload):
        self.ref += 1
        self.ws.send(
            json.dumps(
                {"topic": topic, "event": event, "payload": payload, "ref": str(self.ref)},
                allow_nan=False,
            )
        )
        return str(self.ref)

    def maintain(self):
        if self.project.renew():
            for topic in (self.mine, self.theirs):
                self.push(topic, "access_token", {"access_token": self.project.token})
        if time.monotonic() - self.heartbeat >= 18:
            self.push("phoenix", "heartbeat", {})
            self.heartbeat = time.monotonic()

    def send(self, data):
        encode(data)
        self.maintain()
        self.push(self.mine, "broadcast", {"type": "broadcast", "event": "match", "payload": data})

    def receive(self, timeout, joining=None):
        deadline = time.monotonic() + timeout
        while True:
            self.maintain()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Timed out waiting for the room or opponent")
            try:
                packet = self.ws.recv(timeout=min(remaining, 10))
            except TimeoutError:
                continue
            if not isinstance(packet, str):
                raise TypeError("Unexpected binary message")
            message = decode(packet, limit=REALTIME_LIMIT)
            if not isinstance(message, dict) or not isinstance(message.get("payload"), dict):
                raise TypeError("Invalid match message.")
            event, body = message.get("event"), message["payload"]
            if event in ("phx_error", "phx_close") or body.get("status") == "error":
                raise ConnectionError(
                    "Could not access the private match. Try again with a new invitation."
                )
            if event == "phx_reply" and joining and message.get("ref") == joining:
                if body.get("status") != "ok":
                    raise ConnectionError("Could not join the private match.")
                return
            if event == "broadcast":
                if joining or message.get("topic") != self.theirs or body.get("event") != "match":
                    raise ValueError("Unexpected room or message")
                return decode(encode(body.get("payload")))


@contextmanager
def remote_room(game, code, announce):
    from websockets.exceptions import WebSocketException
    from websockets.sync.client import connect

    project = Project()
    if code is not None:
        code = str(UUID(code))
    project.login()
    role = "host" if code is None else "guest"
    rpc = "vgsai_create_room" if code is None else "vgsai_join_room"
    args = {"game_id": game}
    if code is not None:
        args["invite"] = code
    result = project.post(f"/rest/v1/rpc/{rpc}", args)
    if not isinstance(result, dict) or not result.get("room"):
        raise RuntimeError("Could not open the private match.")
    room = str(UUID(result["room"]))
    scheme = "ws" if project.loopback else "wss"
    params = urlencode({"apikey": project.key, "vsn": "1.0.0"})
    url = f"{scheme}://{project.netloc}/realtime/v1/websocket?{params}"
    try:
        with connect(
            url, max_size=REALTIME_LIMIT, max_queue=8, close_timeout=2, compression=None
        ) as ws:
            link = Realtime(project, ws, room, role)
            if code is None:
                announce(str(UUID(result["invite"])))
            yield link
    except WebSocketException as exc:
        raise ConnectionError("The connection to the match failed or closed.") from exc


class Loopback:
    def __init__(self, sock, stream):
        self.sock, self.stream = sock, stream

    def maintain(self):
        pass

    def send(self, data):
        self.sock.settimeout(10)
        self.sock.sendall((encode(data) + "\n").encode())

    def receive(self, timeout):
        self.sock.settimeout(timeout)
        return decode(self.stream.readline(LIMIT + 2).rstrip(b"\n"))


@contextmanager
def local_room(game, code, announce):
    # No externally reachable listener, even on machines with multiple interfaces.
    address = "127.0.0.1"
    if code is None:
        secret = secrets.token_hex(16)
        with socket.socket() as listener:
            listener.bind((address, 0))
            listener.listen(1)
            listener.settimeout(INVITE_SECONDS)
            announce(f"{listener.getsockname()[1]}-{secret}")
            sock, _ = listener.accept()
    else:
        match = re.fullmatch(r"([0-9]{1,5})-([a-f0-9]{32})", code)
        if not match or not 0 < int(match[1]) <= 65535:
            raise ValueError("Expected a local invitation. Both players must use --local.")
        sock = socket.create_connection((address, int(match[1])), timeout=10)
        secret = match[2]
    with sock, sock.makefile("rb") as stream:
        link = Loopback(sock, stream)
        login = {"game": game, "invite": secret}
        if code is None:
            if link.receive(10) != login:
                raise ValueError("Incorrect local invitation or game")
        else:
            link.send(login)
        yield link
