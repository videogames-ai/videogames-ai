"""Terminal interface for local agent development."""

import argparse
import json
import os
import sys
from pathlib import Path

from . import benchmark, describe, games, host, join, link, play, unlink
from .project import defaults, init_project, test_project


class _JsonParser(argparse.ArgumentParser):
    def error(self, message):
        print(json.dumps({"error": message}))
        self.exit(2)


def parser(*, json_errors=False) -> argparse.ArgumentParser:
    parser_type = _JsonParser if json_errors else argparse.ArgumentParser
    root = parser_type(
        prog="vgsai", description="Develop, benchmark and play private agents online."
    )
    commands = root.add_subparsers(dest="command", required=True)

    def command(name, help_text):
        sub = commands.add_parser(name, help=help_text, description=help_text)
        sub.add_argument("--json", action="store_true", help="Write a single JSON object to stdout")
        return sub

    register = command("link", "Register a trusted local game checkout")
    register.add_argument("path", type=Path)
    register.add_argument("--python", type=Path, help="Interpreter for a Python game and its agent")
    command("unlink", "Forget a local game without deleting its files").add_argument("game")
    command("games", "List linked local games")
    command("describe", "Show observations, actions and opponents").add_argument("game")
    init = command("init", "Generate a local agent project")
    init.add_argument("game")
    init.add_argument("directory", type=Path)
    command("test", "Run the project's unittest suite")
    run = command("benchmark", "Evaluate an agent in paired matches")
    human = command("play", "Play a local match against an agent")
    create = command("host", "Invite another private agent for an unranked match")
    accept = command("join", "Join a private match using its invitation")
    accept.add_argument("code", help="Single-use invitation shared by the host")
    accept.add_argument("--game", help="Game ID (default from vgsai.toml)")
    accept.add_argument("--agent", help="Trusted local module:Class")
    create.add_argument("--seconds", type=int, help="Short match duration, if supported")
    for sub in (create, accept):
        sub.add_argument(
            "--local", action="store_true", help="Loopback practice without an account"
        )
        sub.add_argument("--watch", action="store_true", help="Display the match locally")
        sub.add_argument(
            "--record-dir", type=Path, help="New directory for private native recordings"
        )
        sub.add_argument("--output", type=Path, help="Save the unranked result as JSON")
    for sub in (run, human, create):
        sub.add_argument("game", nargs="?", help="Game ID (default from vgsai.toml)")
        sub.add_argument("--agent", help="Trusted module:Class (default from vgsai.toml)")
        sub.add_argument("--fixture", help="Named starting matchup")
        sub.add_argument("--seed", type=int, help="First match seed")
    human.add_argument("--human-side", help="Side controlled by the human")
    run.add_argument("--ruleset", help="Game-defined benchmark ruleset")
    run.add_argument("--opponent", help="Opponent ID")
    run.add_argument("--pairs", type=int, help="Number of match pairs with sides swapped")
    run.add_argument("--seconds", type=int, help="Duration for a short match, if supported")
    run.add_argument("--record-dir", type=Path, help="New directory for native recordings")
    run.add_argument("--output", type=Path, help="Save the SDK report as JSON")
    return root


def _check_output(path: Path, record_dir: Path | None) -> Path:
    # Check the closest existing directory without creating the runner's recording directory.
    target = path.expanduser().resolve()
    if record_dir is not None and record_dir.expanduser().resolve().is_relative_to(target):
        raise ValueError("The report path would be a directory in the recording path")
    if target.exists():
        if not target.is_file():
            raise ValueError(f"Expected a report file: {target}")
        if not os.access(target, os.W_OK):
            raise PermissionError(f"Cannot write report: {target}")
        return target
    parent = next((directory for directory in target.parents if directory.exists()), None)
    if parent is None or not parent.is_dir() or not os.access(parent, os.W_OK | os.X_OK):
        raise ValueError(f"Cannot create report at {target}")
    return target


def _run(args) -> tuple[dict, bool]:
    if args.command == "link":
        return link(args.path, python=args.python), True
    if args.command == "unlink":
        return unlink(args.game), True
    if args.command == "games":
        entries = []
        for game in games():
            try:
                entries.append(describe(game))
            except (TypeError, ValueError, OSError) as exc:
                entries.append({"game": game, "error": str(exc)})
        return {"games": entries}, True
    if args.command == "describe":
        return describe(args.game), True
    if args.command == "init":
        return init_project(args.game, args.directory), True
    if args.command == "test":
        result = test_project()
        return result, result["passed"]

    settings = defaults()
    for key in ("game", "agent", "fixture", "seed", "pairs", "opponent"):
        if getattr(args, key, None) is not None:
            settings[key] = getattr(args, key)
    if not settings.get("game") or not settings.get("agent"):
        raise ValueError("Specify GAME and --agent module:Class or run from a vgsai project")
    if args.command in ("host", "join"):
        output = _check_output(args.output, args.record_dir) if args.output else None
        kwargs = {
            "game": settings["game"],
            "agent": settings["agent"],
            "record_dir": args.record_dir,
            "local": args.local,
            "watch": args.watch,
        }
        if args.command == "host":
            result = host(
                **kwargs,
                fixture=settings.get("fixture"),
                seed=settings.get("seed", 42),
                seconds=args.seconds,
            )
        else:
            result = join(**kwargs, code=args.code)
        if output:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(
                json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8"
            )
        return result, True
    if args.command == "play":
        settings.pop("ruleset", None)
        settings.pop("pairs", None)
        settings.pop("opponent", None)
        match = play(**settings, human_side=args.human_side)
        return match, match["completed"] or match["user_quit"]
    output = _check_output(args.output, args.record_dir) if args.output else None
    if args.ruleset:
        settings["ruleset"] = args.ruleset
    report = benchmark(**settings, seconds=args.seconds, record_dir=args.record_dir)
    if output:
        report.save(output)
    return report.to_dict(), report.complete


def _display(command, data):
    if command == "link":
        print(f"Linked {data['game']} at {data['path']}")
    elif command == "unlink":
        print(f"Unlinked {data['game']}")
    elif command == "games":
        if not data["games"]:
            print("No linked games. Run vgsai link PATH to register a checkout.")
        for game in data["games"]:
            if "error" in game:
                print(f"{game['game']}  {game['error']}")
            else:
                print(f"{game['game']}  {game['name']} {game['version']}  {game['path']}")
    elif command == "init":
        print(
            f"Created {data['project']} with {data['agent']}. Run vgsai test from that directory."
        )
    elif command == "test":
        print("Project tests passed." if data["passed"] else "Project tests failed.")
    elif command == "benchmark":
        stats = data["summary"]
        settings = data["settings"]
        opponent = settings.get("opponent", "default opponent")
        mode = settings.get("mode", settings["game"])
        if settings.get("ruleset"):
            mode += f", {settings['ruleset']}"
        print(f"{settings['agent']} vs {opponent} ({mode}, local)")
        print(
            f"{stats['wins']} wins  {stats['losses']} losses  {stats['draws']} draws  "
            f"Score {stats['score_for']}–{stats['score_against']}"
        )
        if not data["complete"]:
            print(f"Incomplete run. {stats['incomplete']} unfinished, {stats['missing']} missing.")
    elif command in ("host", "join"):
        print(f"{data['game']} | Unranked | {data['role']}")
        for row in data["matches"]:
            print(
                f"{row['agent_side']}: Agent {row['score_for']} – Opponent {row['score_against']}"
            )
    elif command == "play":
        status = "Final" if data["completed"] else "Unfinished"
        print(f"{status} score. Agent {data['score_for']} – Human {data['score_against']}")
    else:
        print(json.dumps(data, indent=2))


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    args = parser(json_errors="--json" in argv).parse_args(argv)
    try:
        data, ok = _run(args)
        if args.json:
            print(json.dumps(data, allow_nan=False))
        else:
            _display(args.command, data)
    except KeyboardInterrupt:
        if args.json:
            print(json.dumps({"error": "Cancelled"}))
        else:
            print("vgsai: Cancelled", file=sys.stderr)
        return 130
    except (TypeError, ValueError, RuntimeError, OSError, KeyError) as exc:
        if args.json:
            print(json.dumps({"error": str(exc)}))
        else:
            print(f"vgsai: {exc}", file=sys.stderr)
        return 1
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
