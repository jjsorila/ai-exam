import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from review.quality import read_quality
from review.security import read_security


class AgentTests(unittest.TestCase):
    def test_failed_sonar_task_never_queries_old_results(self):
        def fetch(endpoint, params):
            self.assertEqual(endpoint, "ce/task")
            return {"task": {"id": "t", "componentKey": "inventory", "status": "FAILED"}}
        with self.assertRaisesRegex(ValueError, "analysis failed"):
            read_quality("", "inventory", "t", fetch=fetch)

    def test_sonar_timeout_never_queries_results(self):
        with self.assertRaises(TimeoutError):
            read_quality("", "inventory", "t", timeout=0, fetch=lambda *_: self.fail())
    def test_secret_is_omitted_from_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            reports = {"gitleaks": [{"Secret": "dummy-value", "RuleID": "example",
                                     "File": "app.py", "StartLine": 7}],
                       "semgrep": {"results": [], "errors": []},
                       "trivy": {"SchemaVersion": 2, "ArtifactName": "/src"}}
            for name, data in reports.items():
                (path / (name + ".json")).write_text(json.dumps(data))
            findings = read_security(path)
            self.assertNotIn("dummy-value", json.dumps(findings))
            self.assertEqual(findings[0]["line"], 7)

    def test_sonar_waits_for_submitted_task(self):
        calls = []
        statuses = iter(["PENDING", "SUCCESS"])

        def fetch(endpoint, params):
            calls.append(endpoint)
            if endpoint == "ce/task":
                return {"task": dict(id="t", componentKey="inventory", analysisId="a",
                                     status=next(statuses))}
            if endpoint == "issues/search":
                return {"paging": {"total": 0}, "issues": []}
            self.assertEqual(params, {"analysisId": "a"})
            return {"projectStatus": {"status": "OK"}}

        with patch("review.quality.time.sleep"):
            self.assertEqual(read_quality("", "inventory", "t", fetch=fetch)["gate"], "OK")
        self.assertEqual(calls, ["ce/task", "ce/task", "issues/search", "qualitygates/project_status"])
