"""Local tools for game-playing agents."""

from .agent import Agent
from .registry import describe, games, link, unlink
from .results import BenchmarkResult
from .runner import benchmark, play

__all__ = ["Agent", "BenchmarkResult", "benchmark", "describe", "games", "link", "play", "unlink"]
