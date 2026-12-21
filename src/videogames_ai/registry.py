"""Local game checkouts. Discovery only reads manifests and link records."""

import json
import os
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

MANIFEST = "vgsai-game.toml"
PROTOCOL = 1


def _links() -> Path:
    config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return Path(os.environ.get("VGSAI_HOME", config / "vgsai")).expanduser() / "links"


def _record(game: str) -> Path:
    if not isinstance(game, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", game):
        raise ValueError(f"Invalid game ID {game!r}. Use lowercase letters, digits, _ or -")
    return _links() / f"{game}.json"


@dataclass(frozen=True)
class Game:
    root: Path
    manifest: dict
    python: str | None = None

    @property
    def command(self) -> list[str]:
        program, *args = self.manifest["runner"]["command"]
        if program == "python":
            program = self.python or sys.executable
        return [program, *args]

    @property
    def template(self) -> Path:
        relative = self.manifest.get("templates", {}).get("default")
        if not relative or not isinstance(relative, str) or Path(relative).is_absolute():
            raise ValueError(f"Expected a relative templates.default directory in {MANIFEST}")
        path = self.root / relative
        if self.root not in path.parents or path.resolve() != path or not path.is_dir():
            raise ValueError("Starter template must be a directory inside the game checkout")
        return path

    def environment(self, temp: Path) -> dict[str, str]:
        """Expose the linked game and SDK without injecting another venv's site-packages."""
        paths = [str(self.root)]
        if self.python:
            # The game interpreter may have no SDK installed. Share only its pure Python code.
            package = Path(__file__).resolve().parent
            shutil.copytree(
                package, temp / package.name, ignore=shutil.ignore_patterns("__pycache__")
            )
            paths.append(str(temp))
        if os.environ.get("PYTHONPATH"):
            paths.extend(os.path.abspath(p) for p in os.environ["PYTHONPATH"].split(os.pathsep))
        env = {**os.environ, "PYTHONPATH": os.pathsep.join(paths)}
        # The SDK alone needs room credentials, including when a user tests an agent.
        for key in ("VGSAI_ACCESS_TOKEN", "VGSAI_SUPABASE_KEY", "VGSAI_SUPABASE_URL"):
            env.pop(key, None)
        return env


def _read(root: Path, python: str | None = None) -> Game:
    with (root / MANIFEST).open("rb") as stream:
        data = tomllib.load(stream)
    _record(data.get("id"))
    for key in ("name", "version"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f"Expected a nonempty {key} in {MANIFEST}")
    if type(data.get("protocol")) is not int or data["protocol"] != PROTOCOL:
        raise ValueError(f"Unsupported game protocol. Expected {PROTOCOL}")
    for section in ("runner", "capabilities", "description", "templates"):
        if not isinstance(data.get(section, {}), dict):
            raise TypeError(f"Expected a [{section}] table in {MANIFEST}")
    cmd = data.get("runner", {}).get("command")
    if (
        not isinstance(cmd, list)
        or not cmd
        or not all(isinstance(s, str) and s.strip() for s in cmd)
    ):
        raise ValueError("runner.command must be a nonempty array of strings")
    if python and cmd[0] != "python":
        raise ValueError("--python requires a runner starting with python")
    if not all(type(value) is bool for value in data.get("capabilities", {}).values()):
        raise ValueError("Capability values must be booleans")
    # TOML also allows dates and non-finite floats, which cannot appear in our JSON.
    try:
        json.dumps(data.get("description", {}), allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("Game description must be JSON-compatible") from exc
    game = Game(root, data, python)
    if "templates" in data:
        template = game.template
        files = data["templates"].get("files")
        if not isinstance(files, list) or "vgsai.toml" not in files:
            raise ValueError("templates.files must list the starter files including vgsai.toml")
        for name in files:
            if not isinstance(name, str) or not name:
                raise ValueError("Expected file names in templates.files")
            relative = Path(name)
            if relative.anchor or ".." in relative.parts or ".git" in relative.parts:
                raise ValueError(f"Invalid starter path: {name!r}")
            source = template / relative
            if source.resolve() != source or not source.is_file():
                raise ValueError(f"Expected a regular starter file without symlinks: {name!r}")
    return game


def link(path: str | Path, *, python: str | Path | None = None) -> dict:
    """Remember a checkout without copying it or executing its runner."""
    root = Path(path).expanduser().resolve()
    if python is not None:
        # Resolving a virtualenv's python symlink would select the system interpreter.
        python = str(Path(python).expanduser().absolute())
        if not Path(python).is_file() or not os.access(python, os.X_OK):
            raise ValueError(f"Invalid Python executable: {python}")
    game = _read(root, python).manifest["id"]
    target = _record(game)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and _read_record(game)["path"] != str(root):
        raise ValueError(f"{game} is already linked elsewhere. Run vgsai unlink {game} first.")
    record = {"path": str(root), "python": python}
    with NamedTemporaryFile("w", dir=target.parent, encoding="utf-8", delete=False) as handle:
        json.dump(record, handle)
    Path(handle.name).replace(target)
    return {"game": game, **record}


def unlink(game: str) -> dict:
    """Forget a link, including a broken one. Never touch the checkout."""
    _record(game).unlink()
    return {"game": game}


def _read_record(game: str) -> dict:
    target = _record(game)
    if not target.is_file():
        raise ValueError(f"Game {game!r} is not linked. Run vgsai link PATH first.")
    record = json.loads(target.read_text(encoding="utf-8"))
    if (
        not isinstance(record, dict)
        or not isinstance(record.get("path"), str)
        or (record.get("python") is not None and not isinstance(record["python"], str))
    ):
        raise ValueError(f"Invalid link for {game}. Run vgsai unlink {game} and link again.")
    return record


def linked(game: str) -> Game:
    record = _read_record(game)
    entry = _read(Path(record["path"]), record.get("python"))
    if entry.manifest["id"] != game:
        raise ValueError(f"Game ID changed. Run vgsai unlink {game} and link the checkout again.")
    return entry


def games() -> list[str]:
    """List locally registered game IDs."""
    return sorted(path.stem for path in _links().glob("*.json"))


def describe(game: str) -> dict:
    entry = linked(game)
    data = entry.manifest
    return {
        **data.get("description", {}),
        "game": game,
        "name": data["name"],
        "version": data["version"],
        "protocol": data["protocol"],
        "capabilities": data.get("capabilities", {}),
        "path": str(entry.root),
    }
