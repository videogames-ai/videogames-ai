"""Private, unranked matches. The SDK owns connections and games own simulation."""

import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import suppress
from functools import partial
from pathlib import Path

from ._rooms import INVITE_SECONDS, LIMIT, decode, encode, local_room, remote_room
from .agent import split_reference
from .registry import linked
from .runner import _check_match, _run

PROTOCOL = "vgsai-online-v1"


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


def drive(link, cmd, root, env):
    """Relay bounded runner messages in order. Never forward diagnostics or session files."""
    with (
        subprocess.Popen(
            cmd, cwd=root, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=2
        ) as process,
        ThreadPoolExecutor(1) as pool,
    ):
        assert process.stdout and process.stdin
        step = 0
        try:
            while True:
                read = pool.submit(process.stdout.readline, LIMIT + 2)
                timeout = 120 if step == 0 else 30
                for _ in range(timeout // 5):
                    if wait([read], timeout=5).done:
                        break
                    link.maintain()
                else:
                    raise TimeoutError("Local runner did not respond")
                line = read.result()
                if not line:
                    process.wait(timeout=5)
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
        except subprocess.TimeoutExpired as exc:
            raise TimeoutError("Game runner failed to exit") from exc
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


def _match(game, agent, *, code, options, local, watch, record_dir, announce):
    entry = linked(game)
    if not entry.manifest.get("capabilities", {}).get("online"):
        raise ValueError(f"{game} does not support online matches. Update the linked checkout.")
    split_reference(agent)
    if record_dir is not None and Path(record_dir).expanduser().exists():
        raise FileExistsError("Choose a new recording directory")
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
            matches = result.get("matches")
            if not isinstance(matches, list) or not matches:
                raise ValueError("Online runner returned no matches")
            for row in matches:
                _check_match(row)
                if not row["completed"] or row.get("seed") != agreed["seed"]:
                    raise ValueError("Incomplete online match or incorrect seed")
            # Both runners must finish cleanly, including any local recording writes.
            done = {"complete": len(matches)}
            link.send(done)
            if link.receive(30) != done:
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
