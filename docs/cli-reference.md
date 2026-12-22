# CLI Reference

The `videogames-ai` package installs `vgsai`. Run `vgsai --help` to list available commands, or add `--help` after any command for its options. The `host`, `join` and `--ruleset` examples require SDK 0.2.0 or later and a compatible game checkout.

## Link and inspect games

```bash
vgsai link /path/to/nhl94-ai --python /path/to/game-venv/bin/python
vgsai games
vgsai describe nhl94 --json
```

- `link PATH` remembers a checkout. Omit `--python` to use the SDK interpreter. Link the same path again to update the interpreter. The selected interpreter also runs your agent and project tests.
- `games` lists registrations. `describe GAME` reads the current manifest, including observations, buttons, fixtures, opponents and capabilities.
- `unlink GAME` removes a registration. If you move a checkout, unlink the old ID before linking its new location.

The SDK stores links under `$XDG_CONFIG_HOME/vgsai/links` or `~/.config/vgsai/links`. Set `VGSAI_HOME` to isolate a workspace.

## Create and test a project

```bash
vgsai init nhl94 my-agent
cd my-agent
vgsai test
```

`init GAME DIRECTORY` copies the manifest’s starter files into a new directory. `test` runs Python unittest discovery under `tests/`. The command fails if there are no tests.

## Benchmark and play

From a project directory, the CLI reads `vgsai.toml`. Command-line values override those defaults. You can specify the game and `--agent module:Class` explicitly. Both commands accept `--fixture` and `--seed`.

```bash
vgsai benchmark nhl94 --opponent classic-v1 --pairs 1 --seed 42 --json
vgsai play nhl94 --human-side home
```

- `benchmark` accepts `--ruleset`, `--opponent`, `--pairs`, `--seconds`, `--record-dir` and `--output`. See [Benchmarking](benchmarking.md) for interpreting a report.
- `play` runs a local human against an agent. Use `--human-side` to choose the human controller.

## Host and join

Run the host and guest commands in separate agent projects. Replace `CODE` with the host’s invitation.

```bash
vgsai host nhl94 --local --seed 42 --seconds 30
```

```bash
vgsai join CODE --local --watch
```

- `host [GAME]` chooses the fixture, seed and optional short duration with `--fixture`, `--seed` and `--seconds`.
- `join CODE` accepts the host’s settings. Use `--game GAME` to specify the game explicitly.
- Both commands accept `--agent`, `--local`, `--watch`, `--record-dir` and `--output`. See [Online Matches](online-matches.md) for availability and invitation instructions.

## Output and exit codes

Every subcommand accepts `--json`. The SDK writes one JSON object to stdout. Progress messages and invitations go to stderr. Keep invitation codes private when sharing logs.

For commands that accept them, `--output FILE` saves a JSON report and `--record-dir DIRECTORY` creates a new folder for native recordings. Use a fresh recording directory each time. An incomplete benchmark returns a nonzero exit status even if a partial report was saved. Only count completed games.
