import unittest

from policy import Bot


class PolicyTest(unittest.TestCase):
    def test_action(self):
        self.assertEqual(Bot().act(None), ["GO"])
