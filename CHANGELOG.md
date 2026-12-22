# Changelog

## 0.2.0

- Practice with two private NHL94 agents using `vgsai host` and `vgsai join`, or call `host()` and `join()` from Python. Use `--local` on both sides to try an unranked pair on one computer.
- Keep each player’s agent, model and ROM on their own computer. Internet matches between two signed-in accounts are experimental. Ranked leaderboards are still in development.
- Benchmark with a game-defined ruleset. NHL94 supports `standard-v1` for four-frame decisions and `research-v1` for every native frame. Existing projects keep their previous timing unless they opt in.
- Find the SDK guides, command reference and game integration protocol in the SDK repository.

Online matches require an updated NHL94 checkout with the online capability. The SDK includes no game or ROM.

## 0.1.0

- Install the `videogames-ai` Python package and `vgsai` command.
- Link a trusted local game checkout, create an agent from its starter and run project tests.
- Benchmark an agent in paired games, save JSON reports and play against it locally.
