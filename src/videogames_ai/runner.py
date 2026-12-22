"""Run trusted local games through a versioned JSON file interface."""

import json
import math
import subprocess
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from tempfile import TemporaryDirectory

from .agent import split_reference
from .registry import PROTOCOL, linked
from .results import BenchmarkResult


def _finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"Game response contains a non-finite number: {value}")
    return number


def _recording_path(game: str, capabilities: dict, record_dir: str | Path) -> str:
    if not capabilities.get("replay"):
        raise ValueError(f"{game} does not support recordings")
    path = Path(record_dir).expanduser().resolve()
    if path.exists():
        raise FileExistsError(f"Choose a new recording directory. {path} already exists.")
    return str(path)


def _run(game: str, operation: str, agent: str, seed: int, *, launch=None, **options) -> dict:
    entry = linked(game)
    capabilities = entry.manifest.get("capabilities", {})
    if not capabilities.get(operation):
        raise ValueError(f"{game} does not support {operation}")
    split_reference(agent)
    if type(seed) is not int or seed < 0:
        raise ValueError("seed must be a nonnegative integer")
    if options.get("record_dir") is not None:
        options["record_dir"] = _recording_path(game, capabilities, options["record_dir"])

    header = {"protocol": PROTOCOL, "game": game, "operation": operation}
    request = {
        **header,
        "project": str(Path.cwd()),
        "agent": agent,
        "seed": seed,
        **{k: v for k, v in options.items() if v is not None},
    }
    with TemporaryDirectory(prefix="vgsai-") as temp:
        source = Path(temp) / "request.json"
        output = Path(temp) / "response.json"
        source.write_text(json.dumps(request, allow_nan=False), encoding="utf-8")
        # Progress and agent prints go to stderr, including in CLI JSON mode.
        cmd = [*entry.command, "--request", str(source), "--output", str(output)]
        env = entry.environment(Path(temp))
        if launch is None:
            process = subprocess.run(cmd, cwd=entry.root, env=env, stdout=2, check=False)
        else:
            process = launch(cmd, entry.root, env)
        if not output.is_file():
            raise RuntimeError(
                f"{game} returned no response (exit {process.returncode}). See stderr."
            )
        response = json.loads(
            output.read_text(encoding="utf-8"),
            parse_float=_finite_float,
            parse_constant=_finite_float,
        )
    if (
        not isinstance(response, dict)
        or type(response.get("protocol")) is not int
        or any(response.get(k) != v for k, v in header.items())
    ):
        raise ValueError(f"Unexpected {game} response protocol, game or operation")
    if response.get("error"):
        raise RuntimeError(str(response["error"]))
    if process.returncode:
        raise RuntimeError(f"{game} runner failed with exit code {process.returncode}")
    result = response.get("result")
    if not isinstance(result, dict):
        raise TypeError("Game runner must return a result object")
    return result


def _check_match(row: dict) -> None:
    if not isinstance(row, dict) or type(row.get("completed")) is not bool:
        raise ValueError("Invalid match completion flag")
    for key in ("score_for", "score_against"):
        if type(row.get(key)) is not int:
            raise ValueError(f"Invalid match {key}")


def play(
    game: str,
    *,
    agent: str,
    human_side: str | None = None,
    fixture: str | None = None,
    seed: int = 42,
) -> dict:
    """Play one local match against an agent."""
    match = _run(game, "play", agent, seed, human_side=human_side, fixture=fixture)
    _check_match(match)
    if match.get("seed") != seed or type(match.get("user_quit")) is not bool:
        raise ValueError("Unexpected play result")
    if human_side is not None and match.get("human_side") != human_side:
        raise ValueError("Unexpected human controller assignment")
    return {**match, "game": game}


def benchmark(
    game: str,
    *,
    agent: str,
    opponent: str | None = None,
    ruleset: str | None = None,
    pairs: int = 1,
    seed: int = 42,
    fixture: str | None = None,
    seconds: int | None = None,
    record_dir: str | Path | None = None,
) -> BenchmarkResult:
    """Run one pair per seed. The game selects defaults for omitted options."""
    if type(pairs) is not int or pairs < 1:
        raise ValueError("pairs must be a positive integer")
    if seconds is not None and (type(seconds) is not int or seconds < 1):
        raise ValueError("seconds must be a positive integer")
    if ruleset is not None:
        manifest = linked(game).manifest
        if not manifest.get("capabilities", {}).get("rulesets") or ruleset not in manifest.get(
            "description", {}
        ).get("rulesets", []):
            raise ValueError(f"Unsupported ruleset {ruleset!r} for {game}")
    data = _run(
        game,
        "benchmark",
        agent,
        seed,
        pairs=pairs,
        opponent=opponent,
        ruleset=ruleset,
        fixture=fixture,
        seconds=seconds,
        record_dir=record_dir,
    )
    matches, missing = data.get("matches"), data.get("missing")
    settings, versions = data.get("settings"), data.get("versions", {})
    if not isinstance(settings, dict) or not isinstance(versions, dict):
        raise TypeError("Invalid benchmark settings or versions")
    for key, value in (("opponent", opponent), ("fixture", fixture), ("ruleset", ruleset)):
        if value is not None and settings.get(key) != value:
            raise ValueError(f"Benchmark disagrees with requested {key}")
    if (
        not isinstance(matches, list)
        or not isinstance(missing, list)
        or len(matches) + len(missing) != 2 * pairs
    ):
        raise ValueError("Expected two matches or missing entries per seed")
    for row in matches:
        _check_match(row)
    sides = {}
    for row in matches + missing:
        if not isinstance(row, dict) or type(row.get("seed")) is not int:
            raise ValueError("Invalid match seed")
        side = row.get("agent_side")
        seen = sides.setdefault(row["seed"], set())
        if (
            not seed <= row["seed"] < seed + pairs
            or not isinstance(side, str)
            or not side
            or side in seen
            or len(seen) >= 2
        ):
            raise ValueError("Unexpected or duplicate match")
        seen.add(side)
    settings.update(game=game, agent=agent, seed=seed, pairs=pairs, last_seed=seed + pairs - 1)
    try:
        versions["videogames-ai"] = version("videogames-ai")
    except PackageNotFoundError:
        versions["videogames-ai"] = "unknown"
    return BenchmarkResult(settings, matches, missing, versions)
