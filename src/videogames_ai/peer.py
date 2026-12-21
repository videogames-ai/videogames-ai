"""Runner-side interface for a trusted game. Only explicitly exchanged data goes online."""

import json
import os
import sys


class Peer:
    def __init__(self):
        # Reserve the protocol stream before importing the game or user agent.
        self._out = os.fdopen(os.dup(sys.stdout.fileno()), "w", encoding="utf-8")
        os.dup2(sys.stderr.fileno(), sys.stdout.fileno())

    def exchange(self, message: dict) -> dict:
        """Submit one public message and wait for the other seat at the same step."""
        print(json.dumps(message, allow_nan=False), file=self._out, flush=True)
        line = sys.stdin.buffer.readline(4098)
        if not line:
            raise ConnectionError("Online session ended")
        return json.loads(line)

    def close(self):
        self._out.close()
