"""Exercise the same finalization step dispatched by bin/review."""
import importlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class PartialRepairTests(unittest.TestCase):
    def test_io_failure_is_distinct_from_manual_review(self):
        with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "review"), *sys.path]):
            workflow = importlib.import_module("workflow")
        with patch.object(workflow, "action", side_effect=OSError("private diagnostic")), \
                patch.object(sys, "stderr") as stream:
            self.assertEqual(workflow.main("finish"), 2)
            self.assertNotIn("private diagnostic", str(stream.write.call_args_list))

    def test_manual_verdict_keeps_an_earlier_validated_edit(self):
        with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "review"), *sys.path]):
            workflow = importlib.import_module("workflow")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for name in ("baseline", "snapshot", "destination"):
                path = root / name
                path.mkdir()
                (path / "app.py").write_text("fixed" if name == "snapshot" else "before")
            report = root / "report.json"
            report.write_text(json.dumps({"validation": ["Unit tests passed"],
                                          "findings": [{"tool": "trivy"}]}))
            with patch.multiple(workflow, work=root, snapshot=root/"snapshot", baseline=root/"baseline",
                                report=report), patch.object(sys, "argv", ["worker", "finish", "manual"]), \
                    patch.object(workflow, "destination", root/"destination"):
                self.assertEqual(workflow.action("finish"), 1)
            self.assertEqual((root/"destination/app.py").read_text(), "fixed")
            self.assertEqual(json.loads(report.read_text())["title"], "Cadet Manual Review")
