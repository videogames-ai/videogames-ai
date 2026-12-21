"""Small agent interface shared by local game integrations."""

from abc import ABC, abstractmethod
from collections.abc import Sequence
from importlib import import_module
from typing import Generic, TypeVar

Observation = TypeVar("Observation")


class Agent(ABC, Generic[Observation]):
    """A fresh instance is created for each match, including the return leg."""

    def reset(self) -> None:
        """Clear any history before the opening frame."""

    @abstractmethod
    def act(self, observation: Observation) -> Sequence[str]:
        """Return all buttons held until the next decision. An empty sequence releases them."""

    def close(self) -> None:
        """Release any resources at the end of a match."""


def split_reference(reference: str) -> tuple[str, str]:
    module, _, name = reference.partition(":")
    if not name.isidentifier() or not all(part.isidentifier() for part in module.split(".")):
        raise ValueError("Use an importable module:Class, for example agent:MyAgent")
    return module, name


def load_agent(reference: str) -> Agent:
    """Import only the trusted project explicitly selected by the caller."""
    module, name = split_reference(reference)
    cls = getattr(import_module(module), name, None)
    if not isinstance(cls, type) or not issubclass(cls, Agent):
        raise TypeError(f"{reference} must be a videogames_ai.Agent subclass")
    return cls()
