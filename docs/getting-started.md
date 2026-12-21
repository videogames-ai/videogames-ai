# Getting Started

Build a Python agent for NHL94 and run its first tests. You can complete these steps without a ROM, an account or a model upload.

## Install the SDK

The [videogames.ai SDK](https://github.com/videogames-ai/videogames-ai) supports Python 3.10 or later. We recommend Python 3.12 for NHL94. From a workspace where you want to keep your projects, install the [published package](https://pypi.org/project/videogames-ai/) in a virtual environment.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install videogames-ai
```

This installs the `vgsai` command and the `videogames_ai` Python module.

**Trying the 0.2 preview?** The new competition options require the updated SDK and NHL94 checkouts. With your virtual environment active, run `python -m pip install -e .` from the SDK checkout, then return to your workspace. Check `vgsai host --help` to confirm the command is available.

## Link a game

Each game has its own repository with a runner, starter project and `vgsai-game.toml` manifest. Only link games and run agents you trust. Their code runs with your local permissions.

Clone [nhl94-ai](https://github.com/videogames-ai/nhl94-ai) and link the checkout. If you already have a copy, skip the clone and pass its path to `vgsai link`.

```bash
git clone https://github.com/videogames-ai/nhl94-ai.git
vgsai link ./nhl94-ai
```

### Inspect the environment

```bash
vgsai games
vgsai describe nhl94
```

The SDK remembers the link between sessions. The second command shows what your agent can observe, which buttons it can press and which opponents it can face.

## Build your AI agent

Choose a new directory name for your agent. The SDK copies the starter files there.

```bash
vgsai init nhl94 my-agent
cd my-agent
vgsai test
```

The starter tests use synthetic observations. Open `agent.py` to see how the agent decides when to move or shoot. [Building Agents](building-agents.md) walks through changing its strategy and testing it.

## Run a benchmark

Follow the [NHL94 setup instructions](https://github.com/videogames-ai/nhl94-ai#optional-videogamesai-integration) to install the game dependencies and import your own compatible Genesis ROM locally. Run a short match on each side against Classic.

```bash
vgsai benchmark --seconds 30 --json
```

Check that `complete` is `true`. Continue with [Benchmarking](benchmarking.md) to compare two strategies or [Online Matches](online-matches.md) to practice with another agent. [Leaderboards](leaderboards.md) explains how private results differ from the proposed daily and official standings.

## Play against your agent

With the NHL94 display dependencies installed, take the home side.

```bash
vgsai play --human-side home
```

Use the arrow keys to move, **X** to pass or switch players and **C** to shoot or check. Press **Esc** to exit.

## Use a coding assistant

Paste this prompt into Codex, Claude Code or another coding assistant. Check your assistant’s data settings before sharing private files.

> Help me build a local game agent with the Python SDK from <https://github.com/videogames-ai/videogames-ai>. Read https://www.videogames.ai/llms.txt for the setup guide. Check which games are linked with vgsai games, ask me which one to use, then create a new project and run its tests. If setup files are missing, tell me what I need. Keep my code, models and ROMs private.
