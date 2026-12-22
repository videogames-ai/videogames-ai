"""Synthetic runner for testing the SDK without a game distribution or emulator."""

import argparse
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--request", type=Path)
parser.add_argument("--output", type=Path)
args = parser.parse_args()
request = json.loads(args.request.read_text(encoding="utf-8"))
assert request["protocol"] == 1
assert Path(request["project"]).is_dir()
assert request["agent"] == "policy:Bot"
if request["operation"] == "online":
    import os

    from videogames_ai.peer import Peer

    peer = Peer()
    assert "VGSAI_ACCESS_TOKEN" not in os.environ
print("Game diagnostics")
header = {key: request[key] for key in ("operation", "game", "protocol")}
seed = request["seed"]
if request["operation"] == "online":
    own = int(request["role"] == "host")
    message = peer.exchange({"seed": seed, "buttons": own})
    assert message == {"seed": seed, "buttons": 1 - own}
    peer.close()
    result = {
        "settings": {"seed": seed},
        "versions": {"duel": "1.0"},
        "matches": [
            {
                "seed": seed,
                "agent_side": request["role"],
                "completed": True,
                "score_for": own,
                "score_against": 1 - own,
            }
        ],
    }
elif request["operation"] == "play":
    result = {
        "human_side": request.get("human_side", "red"),
        "seed": seed,
        "score_for": 1,
        "score_against": 0,
        "completed": True,
        "user_quit": False,
    }
else:
    matches = []
    for current in range(seed, seed + request["pairs"]):
        for side in ("red", "blue"):
            matches.append(
                {
                    "seed": current,
                    "agent_side": side,
                    "completed": True,
                    "score_for": 2,
                    "score_against": 1,
                }
            )
    result = {
        "settings": {"opponent": request.get("opponent", "dummy")},
        "matches": matches,
        "missing": [],
    }
args.output.write_text(json.dumps({**header, "result": result}), encoding="utf-8")
