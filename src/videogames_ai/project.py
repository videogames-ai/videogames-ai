"""Project defaults and starter files for the vgsai CLI."""

import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from .agent import split_reference
from .registry import linked, tomllib

CONFIG = Path("vgsai.toml")


def init_project(game: str, path: Path) -> dict:
    """Copy a game's example without executing it or merging with an existing project."""
    entry = linked(game)
    template = entry.template
    if path.resolve().is_relative_to(template):
        raise ValueError("Choose a destination outside the starter template")
    if any(item.is_symlink() for item in template.rglob("*")):
        raise ValueError("Starter templates cannot contain symbolic links")
    config = defaults(template / CONFIG)
    if config.get("game") != game or not config.get("agent"):
        raise ValueError(f"Expected game {game!r} and agent in the starter {CONFIG}")
    split_reference(config["agent"])
    path.mkdir(parents=True, exist_ok=False)
    for name in entry.manifest["templates"]["files"]:
        destination = path / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(template / name, destination)
    return {"project": str(path), "game": game, "agent": config["agent"]}


def defaults(path: Path = CONFIG) -> dict:
    if not path.exists():
        return {}
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    types = {
        "game": str,
        "agent": str,
        "opponent": str,
        "fixture": str,
        "ruleset": str,
        "seed": int,
        "pairs": int,
    }
    for key, value in data.items():
        if key not in types or type(value) is not types[key]:
            raise ValueError(f"Unknown setting or invalid type in {CONFIG}: {key}")
    return data


def test_project() -> dict:
    config = defaults()
    if not config.get("game") or not config.get("agent"):
        raise ValueError("Run vgsai test in a project with game and agent set in vgsai.toml")
    game = linked(config["game"])
    split_reference(config["agent"])
    if not Path("tests").is_dir():
        raise ValueError("No tests found in this project's tests directory")
    with TemporaryDirectory(prefix="vgsai-test-") as temp:
        result = subprocess.run(
            [game.python or sys.executable, "-m", "videogames_ai._run_tests"],
            env=game.environment(Path(temp)),
            stdout=2,
            check=False,
        )
    return {"passed": result.returncode == 0, "agent": config["agent"]}
