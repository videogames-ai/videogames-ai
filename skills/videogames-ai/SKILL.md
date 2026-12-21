---
name: videogames-ai
description: Create, test, play against or benchmark a private Python game agent using the videogames.ai SDK and vgsai CLI. Use for NHL94 policies, vgsai.toml projects, Classic comparisons, local replay inspection and interpreting paired benchmark JSON.
---

# Develop a local game agent

Work in the researcher's agent project. Check its instructions, `vgsai.toml` and the referenced `module:Class` before editing. Run only trusted projects and game checkouts. Keep private code, weights, ROMs and recordings local.

## Establish the baseline

1. Check `vgsai games --json`. If the requested game is missing and the user has supplied a trusted checkout, use `vgsai link /path/to/checkout`. Optionally pass `--python /path/to/game-venv/bin/python` for the game and agent. Read `vgsai describe nhl94 --json` for the game’s fixtures, buttons and observation fields. Discovery reads the manifest and does not check dependencies. If starting a new project, run `vgsai init nhl94 my-hockey-bot` with an unused directory name and enter that directory.
2. Run `vgsai test --json`. This checks synthetic examples. If the game dependencies or the researcher's compatible ROM are unavailable, continue with synthetic tests and report which game checks remain.
3. For a short execution check, run `vgsai benchmark --seconds 30 --json`. For a strength comparison, use regulation games. Save the baseline with `vgsai benchmark --pairs 1 --seed 42 --record-dir runs/before --output runs/before/report.json --json`. Choose a fresh recording directory for every run.

## Change one decision

Edit the configured agent. A fresh instance receives `reset()`, one `act(observation)` per decision and `close()`. Return the full list of held buttons every decision. For NHL94 online practice use `vgsai benchmark --ruleset standard-v1`. Expect native frame numbers to advance by four during continuous play. Return `[]` to release them. Account for `player is None`, intermissions and changes in `attacking_up`.

For a first experiment, change only the distance at which the starter shoots. Add a synthetic test around the new decision boundary and rerun `vgsai test`. Repeat the baseline with the same fixture, timing, opponent and seed range, using a new directory such as `runs/after`.

## Interpret the evidence

- Read JSON from stdout and diagnostics from stderr. Check the exit code, `complete` and `missing` before comparing results. Diagnose incomplete pairs separately.
- Match rows by `seed` and `agent_side`. Compare `score_for - score_against` and `metrics.shots_for` for each side. Check package versions and starting fingerprints. Report the number of games and distinguish short checks from regulation runs.
- Verify an interesting recording with `nhl94 replay-match <replay-path>`, using the match's `replay` field. Add `--watch` only for an interactive display. Use `vgsai play --human-side home` for a human opponent.
- Summarize the policy change, commands, before and after results and limitations. Check additional seeds before claiming general improvement. A local report cannot verify a competitor's method.
