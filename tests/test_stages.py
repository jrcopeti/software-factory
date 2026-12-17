"""Every stage with a transition has a module in lib.stages.machine that routes and moves it."""

import sys
import unittest

from tests.harness import SOURCE

sys.path.insert(0, str(SOURCE / "factory"))
from lib.stages.machine import STAGES
from lib.store import TRANSITIONS


class StagesTest(unittest.TestCase):
    def test_every_stage_has_a_module_with_route_and_move(self):
        for stage in TRANSITIONS:
            with self.subTest(stage=stage):
                module = STAGES.get(stage)
                self.assertTrue(callable(getattr(module, "route", None)), f"no route for {stage}")
                self.assertTrue(callable(getattr(module, "move", None)), f"no move for {stage}")


if __name__ == "__main__":
    unittest.main()
