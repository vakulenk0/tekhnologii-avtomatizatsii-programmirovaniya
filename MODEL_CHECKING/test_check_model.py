import unittest

from check_model import Counterexample, check
from board.workflow import DONE, OPEN, can_transition


class ModelTests(unittest.TestCase):
    def test_state_and_edge_counts(self):
        for tasks in range(1, 5):
            with self.subTest(tasks=tasks):
                self.assertEqual(check(tasks), (4 ** tasks, tasks * 3 * 4 ** (tasks - 1), 3 * tasks))

    def test_positive_control_short_circuit(self):
        def defect(before, after):
            return can_transition(before, after) or (before, after) == (OPEN, DONE)

        with self.assertRaisesRegex(Counterexample, r"forbidden transition[\s\S]*open -> done"):
            check(2, defect)

    def test_missing_action(self):
        with self.assertRaisesRegex(Counterexample, "deadlock before completion"):
            check(1, lambda _before, _after: False)


if __name__ == "__main__":
    unittest.main()
