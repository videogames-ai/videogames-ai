# videogames-ai

Write a private Python agent, play against it and benchmark it in a local research environment. The `videogames-ai` package installs the `vgsai` command and the `videogames_ai` Python module. Each game repository provides its own runner, observations, defaults and starter project.

No account, game package publication or upload is required. Use trusted game checkouts and agents. Tests and matches run local code with your permissions. A local report cannot certify which method produced it.

## Install the SDK

The SDK supports Python 3.10 and later. Use Python 3.12 for the full NHL94 walkthrough. To install a published release in a virtual environment, run

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install videogames-ai
vgsai games
```

For development, install from the [SDK checkout](https://github.com/videogames-ai/videogames-ai) with `python -m pip install -e .` in an active virtual environment.

## Link a game and create an agent

Set `GAME` to your local [nhl94-ai](https://github.com/videogames-ai/nhl94-ai) checkout containing `vgsai-game.toml`. Run these commands from the workspace where you want to keep your agent.

```bash
GAME="$HOME/github/nhl94-ai"
vgsai link "$GAME"
vgsai games
vgsai describe nhl94
vgsai init nhl94 my-hockey-bot
cd my-hockey-bot
vgsai test
```

These steps work without a ROM, emulator or ML framework. Discovery reads the manifest. `init` copies only the files listed in the game's `templates.files` into a new directory. `test` discovers Python unittests under `tests/` and fails if no tests run. The NHL94 starter uses synthetic observations.

Edit `agent.py` or change the `module:Class` reference in `vgsai.toml`. The class extends `videogames_ai.Agent` and takes no constructor arguments. The NHL94 runner creates a fresh instance per match. It calls `reset()`, `act(observation)` on each native frame and `close()` when the match ends. Only `act` is required.

## Run NHL94 matches

Use the linked game's setup instructions to install its dependencies and import your own compatible Genesis ROM. If you already have a configured game environment, point the link at its interpreter.

```bash
vgsai link "$GAME" --python /path/to/game-venv/bin/python
```

Alternatively, with Python 3.12 you can use the active SDK environment and the local NHL94 checkout. Omit `[display]` for headless benchmarking.

```bash
python -m pip install -e "${GAME}[display]" 'stable-retro==1.0.2'
python -m stable_retro.import /path/to/your/rom-directory
```

From the generated project, run a quick check, record a full home-and-away pair against Classic or play against your own agent.

```bash
vgsai benchmark --seconds 30 --json
vgsai benchmark --pairs 1 --seed 42 --record-dir runs/first --output runs/first/report.json
vgsai play --human-side home
```

CLI options override `vgsai.toml`. Each pair uses the same seed twice with sides reversed. Additional pairs increment the seed. Choose a new directory for `--record-dir` each time. The SDK creates missing parent directories when saving a report with `--output` or `result.save()`. The generated README covers NHL94 controls, timings and replay inspection.

## Python API

Run from the agent project. Links persist across CLI commands and Python processes.

```python
import videogames_ai as vg

print(vg.games())
print(vg.describe("nhl94")["observations"])

result = vg.benchmark(
    "nhl94", agent="agent:MyAgent", opponent="classic-v1", pairs=1, seed=42
)
result.save("report.json")
if result.complete:
    print(result.summary)
else:
    print(result.matches, result.missing)

# With display support, try a match against the agent.
# vg.play("nhl94", agent="agent:MyAgent", human_side="away")
```

The CLI's `--json` flag writes one document to stdout. Diagnostics go to stderr. Failed commands and incomplete benchmarks exit nonzero. Reports use `vgai-benchmark-v1` and `verification="local"`. Only completed games count toward the score. Compare identical settings and seeds, then check additional seeds before drawing conclusions.

## Manage local environments

- `vgsai games` lists local registrations. A fresh SDK starts with an empty list.
- `vgsai link PATH` records the absolute checkout path and reads its current manifest on each use. No repository files are copied at link time. Changes in the linked checkout can affect future runs.
- Python games use the SDK interpreter by default. `--python` selects a separate interpreter for the game, agent and project tests. Install your model dependencies there. Link the same path again without this option to reset it.
- `vgsai unlink nhl94` removes only the registration. If a checkout moves, unlink the old ID and link the new path.
- Links live under `$XDG_CONFIG_HOME/vgsai/links` or `~/.config/vgsai/links`. Set `VGSAI_HOME` to use an isolated directory.

## Development

See [the game protocol](https://github.com/videogames-ai/videogames-ai/blob/main/docs/game-protocol.md) to add a game without modifying this SDK. Codex and Claude Code can use the same CLI and [local agent skill](https://github.com/videogames-ai/videogames-ai/blob/main/skills/videogames-ai/SKILL.md). Review assistant data settings before granting access to private code or models.

After installing the SDK, run `python -m unittest discover -s tests -v` from this repository. The offline suite uses a synthetic game. The [v0.1 plan](https://github.com/videogames-ai/videogames-ai/blob/main/docs/sdk-v0.1-plan.md) describes scope and follow-up work. The [stable-retro-scripts archive](https://github.com/videogames-ai/videogames-ai/tree/stable-retro-scripts) contains the original scripts and models.
