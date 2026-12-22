# videogames-ai

Build and evaluate private game-playing agents in Python. Each game repository provides its own runner, observations and starter project. The SDK installs the `vgsai` command and the `videogames_ai` module.

[Documentation](https://www.videogames.ai/docs/) · [PyPI](https://pypi.org/project/videogames-ai/) · [Releases](https://github.com/videogames-ai/videogames-ai/releases) · [NHL94 research environment](https://github.com/videogames-ai/nhl94-ai)

## Get started

Use Python 3.10 or later. We recommend 3.12 for NHL94. In a virtual environment, install the published release.

```bash
python -m pip install videogames-ai
```

Follow [Getting Started](https://github.com/videogames-ai/videogames-ai/blob/main/docs/getting-started.md) to link a game and test your first agent without an account or ROM. Real NHL94 matches require your own compatible ROM. Run only trusted games and agents.

- [Build an agent](https://github.com/videogames-ai/videogames-ai/blob/main/docs/building-agents.md) and [benchmark it](https://github.com/videogames-ai/videogames-ai/blob/main/docs/benchmarking.md).
- Run [private matches](https://github.com/videogames-ai/videogames-ai/blob/main/docs/online-matches.md) on one computer or try experimental internet play with another researcher. Agents and models stay local. Read about [leaderboards](https://github.com/videogames-ai/videogames-ai/blob/main/docs/leaderboards.md) and verification.
- Browse the [CLI reference](https://github.com/videogames-ai/videogames-ai/blob/main/docs/cli-reference.md) and [Python API](https://github.com/videogames-ai/videogames-ai/blob/main/docs/python-api.md).

## Development

From this checkout, run `python -m pip install -e .` and `python -m unittest discover -s tests -v`. The offline suite uses a synthetic game. See [Adding a Game](https://github.com/videogames-ai/videogames-ai/blob/main/docs/game-protocol.md) to contribute another integration.

Edit the public guides in `docs/` and list new pages in `docs/navigation.json`. Start each guide with a single `# Title` and link to other guides by filename. The website builds its navigation, HTML, Markdown downloads, search and `llms.txt` from these sources.

Maintainers can follow the [release guide](https://github.com/videogames-ai/videogames-ai/blob/main/docs/releasing.md) to publish the tested distributions to GitHub and PyPI.

Codex and Claude Code can use the [agent skill](https://github.com/videogames-ai/videogames-ai/blob/main/skills/videogames-ai/SKILL.md). Review your assistant’s data settings before granting access to private files.

[Original SDK plan](https://github.com/videogames-ai/videogames-ai/blob/main/docs/sdk-v0.1-plan.md) · [Legacy stable-retro-scripts archive](https://github.com/videogames-ai/videogames-ai/tree/stable-retro-scripts)
