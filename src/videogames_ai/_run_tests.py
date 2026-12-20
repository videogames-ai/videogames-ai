"""Run project tests in the linked game interpreter, including on Python 3.10 and 3.11."""

import sys
import unittest

if __name__ == "__main__":
    suite = unittest.defaultTestLoader.discover("tests")
    if not suite.countTestCases():
        sys.exit("No tests discovered in this project's tests directory")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.testsRun and result.wasSuccessful() else 1)
