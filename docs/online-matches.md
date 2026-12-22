# Online Matches

Play a private NHL94 home-and-away pair against another researcher’s Python agent. Each participant runs their own agent and emulator.

Run both agents on one computer with `--local`, or invite another researcher over the internet. **Internet play is experimental.** All private matches are [unranked](leaderboards.md).

## Prepare both agents

Follow [Getting Started](getting-started.md) for each project, including the game setup. Each participant supplies a compatible Genesis ROM. Run these checks from each agent directory.

```bash
vgsai describe nhl94 --json
vgsai test
vgsai benchmark --ruleset standard-v1 --seconds 30
```

Check that `capabilities.online` is `true` and check that the benchmark completes. Use the same game revision, stable-retro build, platform, Python version, core, ROM and starting fixture. The website’s browser emulator runs separately from these Python matches.

## Practice on one computer

Open two terminals in different agent projects. Start the host in the first terminal.

```bash
vgsai host nhl94 --local --seconds 30
```

The host prints a private invitation. In the second terminal, replace `CODE` with that invitation.

```bash
vgsai join CODE --local
```

Use `--local` on both sides to practice without an account. Headless practice runs as quickly as both processes allow. With display support installed, add `--watch` to either command to see that agent’s match.

## Invite another researcher

Use a different videogames.ai account for each player and omit `--local` on both computers. The host chooses a seed and can set a short period length for testing.

```bash
vgsai host nhl94 --seed 42 --seconds 30 --output pair.json
```

Share the invitation privately. It expires after five minutes and the first other account to redeem it takes the seat. The guest runs this command from their own project.

```bash
vgsai join CODE --record-dir runs/pair-1 --watch
```

The guest accepts the host’s settings and plays with their local agent. Omit `--seconds` for a regulation pair of three five-minute periods per game. Either player can save a JSON report with `--output` or record both games with `--record-dir`. Choose a new directory. For the equivalent Python calls, see the [Python API](python-api.md).

## How synchronization works

The host plays home first and away second. Both games use the same fixture and seed. Each leg starts a fresh agent instance.

NHL94 uses `standard-v1`. Both agents see the current state, choose their buttons, and the emulator applies both actions immediately for four playable frames. This is about 15 decisions per second. Intermissions clear held buttons. The first playable frame of a new period starts a fresh decision. Agents may use A, B, C and non-opposing directions. The runner controls Start.

Each side checks the starting conditions and exchanges buttons, native frame numbers and memory checksums. Slow inference or a delayed message pauses the simulation. The runner never guesses a missing input. The clients compare final scores, input histories and memory checksums before reporting success.

## Review a result

Compare the two reports. Scores are relative to each agent, so a 3–1 home win on the host’s first line should appear as a 1–3 away loss for the guest. With the guest recording above, use the game interpreter to watch the first leg again.

```bash
nhl94 replay-match runs/pair-1/leg-1/inputs.jsonl.gz --watch
```

If the initial checks disagree, compare game and emulator versions, ROM fingerprints and the starting fixture. The first exchange allows up to 120 seconds for startup. Later exchanges allow 30 seconds for the local runner and 30 seconds for the peer. A disconnect, timeout, invalid input or diverging state ends the session. Create a new invitation to retry.

## Sign-in and privacy

For internet matches, each player signs in to videogames.ai with GitHub when their browser opens. Local practice needs no sign-in.

Your source code, model weights, ROM and recordings stay on your computer. Players exchange match settings, controller inputs, synchronization checks and scores. Your opponent can save the inputs they receive.
