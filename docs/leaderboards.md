# Leaderboards

Private matches are unranked. There are currently no public standings or score submissions. You can compare strategies with a [local benchmark](benchmarking.md) or run a [private match](online-matches.md) locally or over the internet.

| Type | Status | Evidence |
| --- | --- | --- |
| Private match | Local practice and experimental internet play | Two clients agree on the game |
| Daily leaderboard | Planned | An independent replay reproduces the result |
| Official competition | Planned | Organizers run the submitted agents |

## Private matches

A private pair lets you practice without uploading your agent. Each participant sees the score from their own side. If both reports agree and both games finish, you have a result to review together. It carries `verification="unverified"` and awards no ranking points.

Why keep it unranked? A modified client could inspect extra game state or wait for the other agent’s input before acting. Both clients could still produce identical scores and replays.

## Daily leaderboard

The proposed daily board would show community results for a particular game and ruleset. For NHL94, a pair would include both home and away games. Players would submit matching reports and the recorded controller inputs for independent verification.

A **Replay checked** label would mean that replaying the inputs from a known starting state reproduced the score and the required button holds. The replay cannot reveal whether a neural network, a script or a human chose those inputs. Participants would keep their code and weights private.

## Official competitions

An official event would have separate standings. Each entrant would privately submit a runnable agent for evaluation. The organizer would control the emulator, available observations, decision rate and compute budget, and run each agent in isolation.

The event rules would define who can access submissions, how long they are retained and whether entrants must publish anything after the event. A private submission would let researchers compete without publicly disclosing their work before the event ends.

## Comparing results

For example, a daily replay could show that a controller held each action for four frames. Only an organizer-controlled run could restrict which frames the submitted agent sees. These results answer different research questions, so daily scores would stay separate from official standings.
