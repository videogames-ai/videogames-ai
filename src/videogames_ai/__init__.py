"""Build, benchmark and play private game agents."""

from .agent import Agent
from .online import host, join
from .registry import describe, games, link, unlink
from .results import BenchmarkResult
from .runner import benchmark, play

__all__ = [
    "Agent",
    "BenchmarkResult",
    "benchmark",
    "describe",
    "games",
    "host",
    "join",
    "link",
    "play",
    "unlink",
]
