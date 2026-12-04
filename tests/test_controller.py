import unittest
from unittest.mock import Mock
from review.controller import Assessment, run_review


class ControllerTests(unittest.TestCase):
    clean = Assessment([], "OK")
    dirty = Assessment([{"tool": "semgrep", "path": "app.py", "line": 7,
                         "rule": "inventory-parameterize-query",
                         "hint": "Bind parameters."}], "OK")

    def test_clean_skips_model(self):
        repair = Mock()
        code, result = run_review(lambda: self.clean, repair, lambda: True)
        self.assertEqual((code, result["attempts"]), (0, 0))
        repair.assert_not_called()

    def test_verified_repair(self):
        scan = Mock(side_effect=[self.dirty, self.clean])
        code, result = run_review(scan, Mock(return_value=(True, "")), lambda: True)
        self.assertEqual((code, result["attempts"], scan.call_count), (0, 1, 2))

    def test_breaker_preserves_findings(self):
        repair = Mock(return_value=(False, "AssertionError: expected quantity 2"))
        code, result = run_review(lambda: self.dirty, repair, lambda: True)
        self.assertEqual((code, repair.call_count, result["findings"]), (1, 3, self.dirty.findings))
        self.assertEqual(len(repair.call_args.args[1]), 2)

    def test_dependency_manual(self):
        repair = Mock()
        code, _ = run_review(lambda: Assessment([{"tool": "trivy"}], "OK"), repair, lambda: True)
        self.assertEqual(code, 1)
        repair.assert_not_called()
