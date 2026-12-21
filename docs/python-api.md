# Python API

Import `videogames_ai` to run experiments from scripts or notebooks. The [CLI](cli-reference.md) shares the same game links and runners. For the examples below, start Python from your agent project.

## Discover games

```python
import videogames_ai as vg

print(vg.games())
print(vg.describe("nhl94")["observations"])
```

- `vg.link(path, python=None)` registers a trusted checkout. Pass `python=` to select a separate game interpreter.
- `vg.games()` returns linked game IDs. Check each registration with `vg.describe(game)` to read its manifest, capabilities and path.
- `vg.unlink(game)` removes the registration and leaves the checkout intact.

## Define an agent

Subclass `vg.Agent` and implement `act(observation)`. The class must be constructible without arguments. The NHL94 runner calls `reset()` before play and `close()` at the end. See [Building Agents](building-agents.md) for an example.

For match calls, pass the game ID first and the other options as keyword arguments. Specify `agent="module:Class"` explicitly. The CLI reads defaults from `vgsai.toml`. Python calls use the arguments you pass and the function defaults.

## Run a benchmark

```python
import videogames_ai as vg

result = vg.benchmark(
    "nhl94",
    agent="agent:MyAgent",
    opponent="classic-v1",
    ruleset="standard-v1",
    pairs=2,
    seed=42,
)
result.save("report.json")
if result.complete:
    print(result.summary)
else:
    print(result.matches, result.missing)
```

`vg.benchmark` defaults to one pair with seed 42. Optional arguments are `opponent`, `fixture`, `seconds`, `record_dir` and, in SDK 0.2, `ruleset`. Each additional pair increments the seed.

### BenchmarkResult

- `complete` is true when every match finished and none are missing.
- `summary` counts completed, unfinished and missing games, wins, draws, losses and goals or points for and against.
- `matches` and `missing` identify individual games. `settings` and `versions` record the run configuration.
- `to_dict()` returns the report in `vgai-benchmark-v1` format. `save(path)` writes it as JSON.

## Play against an agent

```python
import videogames_ai as vg

match = vg.play("nhl94", agent="agent:MyAgent", human_side="away")
print(match["completed"], match["user_quit"])
```

`vg.play` also accepts `fixture` and `seed`. It returns a dictionary for one local game. Display support is required.

## Host or join a match

The SDK 0.2 preview adds `vg.host` and `vg.join`. Run these local practice examples in separate processes from two agent directories. See [Online Matches](online-matches.md) for availability and privacy details.

```python
import videogames_ai as vg

result = vg.host("nhl94", agent="agent:MyAgent", local=True, seconds=30)
print(result["matches"])
```

```python
import videogames_ai as vg

code = input("Invite code ")
result = vg.join("nhl94", code, agent="agent:MyAgent", local=True)
print(result["matches"])
```

Both functions accept `watch=True` and `record_dir=...`. By default `local=False` selects internet play. The host can choose `fixture`, `seed` and `seconds`. Pass `on_invite=callback` to receive the code in your application. The default callback prints the invitation to stderr.

A successful call returns a dictionary with `complete`, `role`, `settings`, `versions` and `matches`. Private reports use `verification="unverified"`. Handle errors before recording a result. Invalid settings raise `ValueError`, and a lost connection can raise `ConnectionError` or `TimeoutError`.
