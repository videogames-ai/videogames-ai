# Benchmarking

A benchmark measures your agent against a known opponent. For NHL94, a pair means one home game and one away game from the same starting fixture and seed. This lets you check whether an apparent improvement depends on which side your agent plays.

## Choose a decision rate

From a [configured agent project](getting-started.md), check that the game runs before starting a longer experiment. Use `standard-v1` to practice with the same rules as private matches.

```bash
vgsai benchmark --ruleset standard-v1 --seconds 30
```

| NHL94 setting | Decisions during play | Use |
| --- | --- | --- |
| `standard-v1` | Every four native frames, about 15 Hz | Practice for private matches |
| `research-v1` | Every native frame, about 60 Hz | Local full-rate experiments |
| No ruleset selected | Game defaults | Reproduce earlier benchmarks |

In standard mode, both agents see the current state before their inputs take effect. Their buttons apply immediately and remain held for four playable frames. Under the original game defaults, Classic can react between its tactical decisions. Keep the same ruleset for both runs of a comparison.

## Compare two strategies

Start with a full pair against Classic. Choose a new recording directory for each run.

```bash
vgsai benchmark --ruleset standard-v1 --pairs 1 --seed 42 \
  --record-dir runs/before --output runs/before/report.json
```

In the NHL94 starter’s `agent.py`, change the shooting threshold from `150` to `105` so the agent tries to shoot from farther away. Test the change and repeat the same pair.

```bash
vgsai test
vgsai benchmark --ruleset standard-v1 --pairs 1 --seed 42 \
  --record-dir runs/after --output runs/after/report.json
```

## Read a report

Check `complete` first. An unfinished game appears in `matches` with `completed` set to `false`. A missing game appears in `missing`. Only finished matches contribute to wins, draws, losses and scores.

Compare rows by `seed` and `agent_side`. Look at `metrics.shots_for` and subtract `score_against` from `score_for`. If the agent takes more shots but scores fewer goals, watch the recording to see where those shots came from.

A single pair can be misleading. Try `--pairs 5 --seed 42` to play ten games with seeds 42 through 46. Keep the fixture, opponent, game version and decision rate fixed.

## Replay a game

Use the recording path in the match’s `replay` field. Run this command with the game interpreter and display dependencies installed.

```bash
nhl94 replay-match /path/to/inputs.jsonl.gz --watch
```

A benchmark stays on your computer. Its report has `verification="local"` and does not enter a [leaderboard](leaderboards.md).
