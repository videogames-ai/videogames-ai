# Adding a Game

Game protocol v1 lets a game repository provide its own environment. The SDK discovers a game from `vgsai-game.toml` at the checkout root. No Python entry point, package upload or central registration is needed. See [the synthetic game](https://github.com/videogames-ai/videogames-ai/tree/main/tests/fixtures/duel) for an executable example.

## Manifest

```toml
id = "duel"
name = "Synthetic Duel"
version = "1.0"
protocol = 1

[runner]
command = ["python", "run.py"]

[templates]
default = "starter"
files = ["vgsai.toml", "policy.py", "tests/test_policy.py"]

[capabilities]
benchmark = true
play = true
replay = false

[description]
buttons = ["GO"]
```

Use a stable lowercase ID containing letters, digits, underscores and hyphens, beginning with a letter or digit. The ID must match the starter's `game` value. Version identifies the environment. Protocol identifies this contract. Omitted capabilities are disabled. Set `replay` to accept a benchmark recording directory.

The optional `description` table holds JSON-compatible information for `vgsai describe`, such as observations, units, actions, fixtures, opponents and setup instructions. Do not include credentials or private paths.

For `vgsai init`, set `templates.default` to a directory inside the checkout. List each file to distribute in `templates.files`, relative to that directory. Include `vgsai.toml`, the Python agent and its tests. Directories, symlinks, absolute paths and `..` are rejected. Unlisted files stay in the checkout. Omit the entire `[templates]` table for games without a starter.

Set `game` and `agent` in the starter's `vgsai.toml`. A project can also set `fixture`, `opponent`, `seed` and `pairs`. Provide at least one unittest in `tests/test_*.py` or a package under `tests/`.

## Execution

The SDK invokes the command as an argument list without a shell. The working directory is the checkout root. Use `./runner` for a local executable. The literal first argument `python` selects the current SDK interpreter or the linked `--python` executable. Python children can import the linked source tree and SDK. Game and agent dependencies belong in the selected environment. On Python 3.10 this includes `tomli` for the SDK.

The SDK appends `--request ABSOLUTE_PATH --output ABSOLUTE_PATH`. Both files are UTF-8 JSON. For local operations, stdout and stderr from the child go to the CLI's stderr. The process runs with the user's permissions. Treat the checkout, dependencies and project as trusted code.

A benchmark request looks like this.

```json
{
  "protocol": 1, "game": "duel", "operation": "benchmark",
  "project": "/home/researcher/bot", "agent": "policy:Bot",
  "seed": 42, "pairs": 1, "opponent": "dummy"
}
```

The runner resolves the agent in the absolute project directory. Use that directory for relative model paths. The SDK passes supplied options and leaves omitted values to the game.

| Operation | Always provided | Optional |
| --- | --- | --- |
| Both | `protocol`, `game`, `operation`, `project`, `agent`, `seed` | `fixture` |
| `benchmark` | `pairs` | `opponent`, `seconds`, `record_dir`, `ruleset` |
| `play` | | `human_side` |

A recording directory is an absolute path that must be created by the game. A Python agent uses `module:Class`. The runner owns agent creation, observations and cleanup. The file protocol carries one request per session. Frame-level callbacks stay inside the game process. The optional [online extension](online-matches.md) adds a separate channel for exchanging match messages.

## Response

Echo the request's `protocol`, `game` and `operation`. Write one result, then exit successfully. All numbers must be finite, including optional metrics. Use JSON `null` for an unavailable metric.

```json
{
  "protocol": 1, "game": "duel", "operation": "benchmark",
  "result": {
    "settings": {"opponent": "dummy"},
    "versions": {"duel": "1.0"},
    "matches": [
      {"seed": 42, "agent_side": "red", "completed": true, "score_for": 2, "score_against": 1},
      {"seed": 42, "agent_side": "blue", "completed": true, "score_for": 1, "score_against": 1}
    ],
    "missing": []
  }
}
```

- Include two distinct agent sides per seed from `seed` through `seed + pairs - 1`. Scores are integers from the agent's perspective. Supply the effective opponent and fixture in `settings` when requested and describe game-specific timing there. Optional `versions` records runtime versions. A row may include metrics, fingerprints and a local replay path.
- Mark interrupted rows with `completed=false`. Report an absent row in `missing` with its seed and agent side. Return this partial result with process status zero so the SDK can save it and exit nonzero. The SDK computes wins, losses and draws from completed rows.
- For `play`, the result is a single match object with seed, scores, completion flag, `human_side` and boolean `user_quit`. A deliberate quit can end an unfinished interactive session successfully.
- For an error, echo the same header with an `error` message in place of `result` and exit nonzero. Keep private model data, ROMs and secrets out of responses.

## Optional competition rules

Set `capabilities.rulesets = true` and list versioned IDs in `description.rulesets`. A benchmark can request one with `--ruleset`, the `ruleset` project setting or the Python keyword. Preserve prior behavior if omitted. Return the selected ID in `settings.ruleset`. The SDK rejects a missing or conflicting selection when one was requested. The runner owns decision timing, validation, scoring and recording.

## Online runner interface

Game protocol 1 keeps the usual request and response files. A manifest with
`capabilities.online = true` can also receive `operation="online"` with local
`agent`, `project`, `role` (host or guest), `watch`, `pace` and optional
`record_dir`. The peers agree on the game, seed and optional fixture and
seconds. Online rules belong to the game.

A Python runner creates `videogames_ai.peer.Peer()` before loading agents or
writing diagnostics. This reserves the child process stdin and original stdout
for newline-delimited JSON. Subsequent stdout goes to stderr. Call
`peer.exchange(public_dict)` once per synchronization point and validate its
return value in the game. Each envelope including its sequence number is
limited to 4096 encoded bytes. Only exchange data intended for the opponent.
Close the peer in a finally block. After closing the stream, the runner has
up to 30 seconds to finish recordings, write the response and exit.
The result must contain `settings` and `versions` objects and a nonempty
`matches` array. Each match needs a nonempty `agent_side` string, the agreed
integer `seed`, integer `score_for` and `score_against` values relative to the
agent, and `completed` set to `true`. Both clients validate their local
results before confirming completion.
