# Working on the Python SDK

- The package is `videogames-ai`, the Python import is `videogames_ai` and the CLI is `vgsai`. Keep the CLI and Python API on the same runner.
- Game repositories own their manifests, templates, observation types, controls, scoring conventions, dependencies and native runners. Keep game-specific imports and defaults out of the SDK. See `docs/game-protocol.md`.
- Keep link, discovery and project generation free of game code execution. Use a temporary `VGSAI_HOME` for tests. Preserve local projects and registrations.
- Check human output and `--json`. Keep stdout available for one JSON document. Summaries count only completed matches and use the agent's perspective.
- Install with `python -m pip install -e .` and run `python -m unittest discover -s tests -v`. For packaging changes, test a wheel outside this checkout using `tests/fixtures/duel` as the game.
- Only execute trusted local code. Keep ROMs, models, recordings and generated reports out of Git and CI artifacts. Distinguish synthetic checks from native game checks.
