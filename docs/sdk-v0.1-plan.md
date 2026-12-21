# videogames-ai · Python SDK v0.1

**v0.1 scope**

A researcher can write a private Python agent, play against it, benchmark it on both sides against Classic, and inspect a loss. A coding assistant can run the same experiment from the terminal and read the result as JSON. Everything runs locally.

## 1. Preserve stable-retro-scripts

The local `stable-retro-scripts` branch preserves the **82 tracked files** at `f4dee3ca4a01d1ba9b574759076d36904617e78d`. This was the shared local and GitHub `main` tip on 2026-12-20. The SDK work started on `sdk/v0.1` from that commit, carrying forward `LICENSE`. Keeping history preserves existing commit links. Old models remain in Git history and stay out of the SDK distribution.

### Before a future public release

1. Recheck the baseline, remote branches and any new work on `main`. The archive was created locally only. When publication is approved, publish it and verify the remote points to the intended legacy commit before replacing the tree on `main`.
2. Link the README to the published archive. Check old tutorial links to files on `main` individually.
3. Review the SDK changes and packaging checks before merging. If a rollback is needed, revert the bootstrap PR and keep the archive available.

## 2. Use linked game repositories

The SDK provides the Python agent interface, `vgsai` CLI, local registry, project generation, process execution and common benchmark reports. A game repository supplies a versioned manifest, observation types, starter, controller mapping, native evaluation and replay.

Start with `vgsai link /path/to/nhl94-ai`, then use `vgsai init nhl94 my-bot`. Link reads local files. Any checkout implementing the [local game protocol](game-protocol.md) can be used without creating a PyPI distribution or editing the SDK. The [quickstart](getting-started.md) covers the new project workflow.

## 3. Verify the split

| Area | Acceptance check |
| --- | --- |
| SDK | Build and install the wheel outside the checkout. Run offline tests on Python 3.10–3.12 using a synthetic game. Verify no game-specific code or templates ship in the wheel. |
| NHL94 | Run the standalone suite without the SDK. Keep normal play, training and external evaluation independent of linking. |
| Starter | Link the checkout, inspect the manifest, initialize a private bot and run its synthetic tests without a ROM. |
| Integration | Run a real pair with seed 42 against Classic. Check both sides, scores, completion status, recordings, replay and human controls. Keep private artifacts out of source control. |
| Reports | Use `vgai-benchmark-v1` and `verification="local"`. Exclude incomplete scores and list missing sides. Keep per-game metrics and fingerprints. |

## 4. Later work

Evaluate the protocol with a second game before extending it. Two arbitrary agents, a shared replay API, downloading pinned game revisions, online matchmaking, submissions and official verification remain separate milestones.
