"""Private, unranked matches. The SDK owns connections and games own simulation."""

import os
import re
import selectors
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import suppress
from functools import partial
from pathlib import Path

from ._rooms import INVITE_SECONDS, LIMIT, decode, encode, local_room, remote_room
from .agent import split_reference
from .registry import linked
from .runner import _check_match, _recording_path, _run

PROTOCOL = "vgsai-online-v1"
STARTUP_SECONDS = 120
STEP_SECONDS = 30
FINALIZE_SECONDS = 30
KEEPALIVE_SECONDS = 5


def _announce(code):
    print(f"Invite (expires in 5 minutes): {code}", file=sys.stderr, flush=True)


def _options(values):
    if set(values) != {"fixture", "seed", "seconds"}:
        raise ValueError("Invalid match settings")
    fixture = values["fixture"]
    if fixture is not None and (
        not isinstance(fixture, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", fixture)
    ):
        raise ValueError("Invalid fixture ID")
    if type(values["seed"]) is not int or not 0 <= values["seed"] < 2**32:
        raise ValueError("Seed must be an unsigned 32-bit integer")
    seconds = values["seconds"]
    if seconds is not None and (type(seconds) is not int or seconds < 1):
        raise ValueError("Seconds must be a positive integer")
    return values


def _negotiate(link, game, role, options):
    hello = {"protocol": PROTOCOL, "game": game, "role": "guest"}
    if role == "host":
        if link.receive(INVITE_SECONDS) != hello:
            raise ValueError("Incompatible game or online protocol")
        link.send({**hello, "role": "host", "options": options})
        return options
    link.send(hello)
    offer = link.receive(20)
    settings = offer.pop("options", None)
    if offer != {**hello, "role": "host"} or not isinstance(settings, dict):
        raise ValueError("Incompatible host or online protocol")
    return _options(settings)


def _intervals(link, timeout):
    deadline = time.monotonic() + timeout
    while (remaining := deadline - time.monotonic()) > 0:
        yield min(remaining, KEEPALIVE_SECONDS)
        link.maintain()


def _read_line(stream, reader, link, timeout):
    if os.name == "posix":
        # A forked worker can keep the write end open indefinitely. Never
        # block in readline() or wait for EOF on cancellation, even mid-line.
        line = bytearray()
        for interval in _intervals(link, timeout):
            if reader.select(interval):
                chunk = stream.read1(LIMIT + 2 - len(line))
                if not chunk:
                    return bytes(line)
                line.extend(chunk)
                if b"\n" in chunk or len(line) >= LIMIT + 2:
                    return bytes(line)
    else:
        # Windows selectors cannot monitor subprocess pipes.
        read = reader.submit(stream.readline, LIMIT + 2)
        for interval in _intervals(link, timeout):
            if wait([read], timeout=interval).done:
                return read.result()
    raise TimeoutError("Local runner did not respond")


def _finish_runner(process, link):
    # The runner can close its protocol stream before saving the final report.
    for interval in _intervals(link, FINALIZE_SECONDS):
        try:
            process.wait(timeout=interval)
            return
        except subprocess.TimeoutExpired:
            pass
    raise TimeoutError("Game runner failed to exit")


def drive(link, cmd, root, env):
    """Relay bounded runner messages in order. Never forward diagnostics or session files."""
    with (
        subprocess.Popen(
            cmd,
            cwd=root,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=2,
            start_new_session=os.name == "posix",
        ) as process,
        selectors.DefaultSelector() if os.name == "posix" else ThreadPoolExecutor(1) as reader,
    ):
        assert process.stdout and process.stdin
        step = 0
        try:
            if os.name == "posix":
                reader.register(process.stdout, selectors.EVENT_READ)
            while True:
                timeout = STARTUP_SECONDS if step == 0 else STEP_SECONDS
                line = _read_line(process.stdout, reader, link, timeout)
                if not line:
                    _finish_runner(process, link)
                    return process
                if not line.endswith(b"\n"):
                    raise ValueError("Oversized runner message")
                payload = decode(line)
                link.send({"step": step, "data": payload})
                remote = link.receive(timeout)
                if remote.get("abort") is True:
                    raise ConnectionError("Opponent stopped the session")
                if (
                    set(remote) != {"step", "data"}
                    or type(remote["step"]) is not int
                    or remote["step"] != step
                    or not isinstance(remote["data"], dict)
                ):
                    raise ValueError("Unexpected or out-of-order online message")
                process.stdin.write((encode(remote["data"]) + "\n").encode())
                process.stdin.flush()
                step += 1
        finally:
            if process.returncode is None:
                # Cancel workers in the runner's process group as well.
                if os.name == "posix":
                    with suppress(ProcessLookupError):
                        os.killpg(process.pid, signal.SIGKILL)
                else:
                    process.kill()
                process.wait()


def _match(game, agent, *, code, options, local, watch, record_dir, announce):
    entry = linked(game)
    capabilities = entry.manifest.get("capabilities", {})
    if not capabilities.get("online"):
        raise ValueError(f"{game} does not support online matches. Update the linked checkout.")
    split_reference(agent)
    if record_dir is not None:
        # Check before consuming a one-use invite. The runner checks again
        # after negotiation in case a directory appeared while waiting.
        record_dir = _recording_path(game, capabilities, record_dir)
    role = "host" if code is None else "guest"
    room = local_room if local else remote_room
    with room(game, code, announce) as link:
        try:
            agreed = _negotiate(link, game, role, options)
            print(f"Connected as {role}. Starting {game} (unranked).", file=sys.stderr, flush=True)
            result = _run(
                game,
                "online",
                agent,
                **agreed,
                role=role,
                pace=not local,
                watch=watch,
                record_dir=record_dir,
                launch=partial(drive, link),
            )
            for key in ("settings", "versions"):
                if not isinstance(result.get(key), dict):
                    raise TypeError(f"Invalid online {key}")
            matches = result.get("matches")
            if not isinstance(matches, list) or not matches:
                raise ValueError("Online runner returned no matches")
            for row in matches:
                _check_match(row)
                side = row.get("agent_side")
                if not isinstance(side, str) or not side.strip():
                    raise ValueError("Invalid online agent_side")
                seed = row.get("seed")
                if not row["completed"] or type(seed) is not int or seed != agreed["seed"]:
                    raise ValueError("Incomplete online match or incorrect seed")
            # Both runners must finish cleanly, including any local recording writes.
            done = {"complete": len(matches)}
            link.send(done)
            # The other side may still need to finish its last step, close
            # its protocol stream and flush recordings before confirming.
            if link.receive(STEP_SECONDS + FINALIZE_SECONDS + KEEPALIVE_SECONDS) != done:
                raise ConnectionError("Opponent did not confirm match completion")
            return {
                **result,
                "format": PROTOCOL,
                "game": game,
                "role": role,
                "verification": "unverified",
                "complete": True,
            }
        except BaseException:
            with suppress(Exception):  # Preserve the original failure if the room has closed.
                link.send({"abort": True})
            raise


def host(
    game: str,
    *,
    agent: str,
    fixture: str | None = None,
    seed: int = 42,
    seconds: int | None = None,
    local: bool = False,
    watch: bool = False,
    record_dir: str | Path | None = None,
    on_invite=_announce,
) -> dict:
    """Create one private invitation. on_invite receives the code before play."""
    settings = _options({"seed": seed, "fixture": fixture, "seconds": seconds})
    return _match(
        game,
        agent,
        code=None,
        options=settings,
        local=local,
        watch=watch,
        record_dir=record_dir,
        announce=on_invite,
    )


def join(
    game: str,
    code: str,
    *,
    agent: str,
    local: bool = False,
    watch: bool = False,
    record_dir: str | Path | None = None,
) -> dict:
    """Accept one invitation from a project for the same game."""
    if not isinstance(code, str) or not code:
        raise ValueError("Expected an invitation code")
    return _match(
        game,
        agent,
        code=code,
        options=None,
        local=local,
        watch=watch,
        record_dir=record_dir,
        announce=None,
    )
