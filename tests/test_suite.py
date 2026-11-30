import unittest

from nerfwatch.graders import grade
from nerfwatch.suite import CATEGORIES, load_suite

# Suite v1 is frozen. If this hash changes, a task, prompt, tool or grading rule changed:
# ship the change as a new suite version instead of editing v1.
V1_HASH = "22e8882f16689227298d89d4db8f8b3848d7774737b5bcd525a6cb107608f7aa"


class SuiteTest(unittest.TestCase):
    def setUp(self):
        self.suite = load_suite("v1")

    def test_shape(self):
        self.assertEqual(len(self.suite.tasks), 78)
        self.assertEqual(self.suite.categories(),
                         {"coding": 20, "math": 20, "instructions": 18, "long_context": 8, "tool_use": 12})
        ids = [t.id for t in self.suite.tasks]
        self.assertEqual(len(ids), len(set(ids)))
        for task in self.suite.tasks:
            self.assertIn(task.category, CATEGORIES)
            self.assertTrue(task.id.startswith(task.category + "/"))
            self.assertTrue(task.prompt.strip() and task.system.strip() and task.title)
            self.assertIsNotNone(task.reference)
            self.assertTrue(task.wrong, f"{task.id} has no known-wrong answers")

    def test_frozen_hash(self):
        self.assertEqual(self.suite.hash, V1_HASH)

    def test_generation_is_deterministic(self):
        from nerfwatch.suite.v1 import build

        again = build()
        self.assertEqual([t.spec() for t in again], [t.spec() for t in self.suite.tasks])

    def test_long_context_sizes(self):
        sizes = {t.id: len(t.prompt) // 4 for t in self.suite.tasks if t.category == "long_context"}
        self.assertTrue(all(1800 <= v <= 17500 for v in sizes.values()), sizes)
        self.assertGreater(sizes["long_context/passphrase_16k"], 15000)

    def test_references_pass_and_wrong_answers_fail(self):
        for task in self.suite.tasks:
            with self.subTest(task=task.id):
                verdict = grade(task, task.reference)
                self.assertTrue(verdict.passed, f"{task.id} reference failed: {verdict.detail}")
                for i, wrong in enumerate(task.wrong):
                    verdict = grade(task, wrong)
                    self.assertFalse(verdict.passed, f"{task.id} wrong #{i} passed: {verdict.detail}")

    def test_select_keeps_hash(self):
        view = self.suite.select(only=["math"], skip=None)
        self.assertEqual(len(view.tasks), 20)
        self.assertEqual(view.hash, self.suite.hash)
        view = self.suite.select(skip=["coding"], patterns=["*_16k"])
        self.assertEqual([t.id for t in view.tasks], ["long_context/passphrase_16k", "long_context/sum_values_16k"])


if __name__ == "__main__":
    unittest.main()
