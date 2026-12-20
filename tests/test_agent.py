import unittest

from videogames_ai import Agent
from videogames_ai.agent import load_agent, split_reference


class Example(Agent):
    def act(self, observation):
        return []


class AgentTests(unittest.TestCase):
    def test_loading(self):
        self.assertIsInstance(load_agent(f"{__name__}:Example"), Example)
        with self.assertRaises(TypeError):
            load_agent("builtins:dict")
        for invalid in ("", "agent.py", ".agent:Bot", "a:b:c", "a:do()", "foo..bar:Bot"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                split_reference(invalid)
