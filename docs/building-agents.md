# Building Agents

Start with the project you created in [Getting Started](getting-started.md). Your strategy lives in `agent.py`. You can replace it with a rule, a trained policy or a combination of both.

## How the agent plays

At each decision, the runner calls `act(observation)`. Return the full list of buttons to hold until the next decision. Returning `[]` releases all buttons.

Here is a small NHL94 agent that follows the puck horizontally. It illustrates the interface and leaves shooting to your next experiment.

```python
from videogames_ai import Agent


class FollowPuck(Agent):
    def act(self, observation):
        player = observation.player
        if observation.phase != "play" or player is None:
            return []
        dx = observation.puck.x - player.x
        if abs(dx) <= 4:
            return []
        return ["RIGHT" if dx > 0 else "LEFT"]
```

Add this class to `agent.py` alongside `MyAgent`. To try it without changing your project defaults, run the following command after setting up the game.

```bash
vgsai benchmark --agent agent:FollowPuck --seconds 30
```

The starter tests include checks for the original shooting strategy. Adapt those expectations if you replace the default agent.

## Configure the project

Open `vgsai.toml`. The `agent` entry names a Python module and a class with a no-argument constructor. The runner imports the module from your project directory.

```toml
game = "nhl94"
agent = "agent:MyAgent"
opponent = "classic-v1"
fixture = "sabres-ducks"
seed = 42
pairs = 1
```

Run `vgsai describe nhl94 --json` to see the linked environment’s observation fields, actions and supported fixtures. The game supplies these definitions. Other games can use different observations and decision rates.

## Keep state between decisions

NHL94 creates a new agent for each leg. Initialize match-specific memory in `reset()` and release resources in `close()`. If you use a model, load it locally and install its dependencies in the Python environment that runs your game.

Use `observation.frame` for timing. In standard competition play the agent can see frames 0, 4, 8 and 12. After an intermission the first decision can fall on a different frame. A cooldown like `frame >= next_shot` works even when the next observation arrives after the target frame.

## Test a decision

Before running a long match, use `tests/test_agent.py` to check specific observations. For example, try a missing player, a change of attacking direction and a second shot during a cooldown.

```bash
vgsai test
```

Once these checks pass, [compare the new strategy](benchmarking.md) against your baseline using the same seeds and starting conditions.
