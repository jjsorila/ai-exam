import tempfile
import unittest
from pathlib import Path
import io
import json
from unittest.mock import patch

from review.repair import apply, propose, windows


class RepairTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.file = self.root / "app.py"
        self.file.write_bytes(b'KEY = "dummy-sensitive"\r\n')

    def test_masks_secret_line_even_with_overlapping_finding(self):
        finding = dict(path="app.py", line=1, rule="fixture", hint="Use local configuration")
        slots = windows(self.root, [dict(finding, tool=t) for t in ("semgrep", "gitleaks")])
        self.assertNotIn("dummy-sensitive", str(slots))
        apply(self.root, slots, {"edits": [{"slot": 0, "lines": ["KEY = None"]}]})
        self.assertEqual(self.file.read_bytes(), b"KEY = None\r\n")

    def test_invalid_slot_preserves_input(self):
        with self.assertRaises(ValueError):
            apply(self.root, [], {"edits": [{"slot": 1, "lines": []}]})
        self.assertIn(b"dummy-sensitive", self.file.read_bytes())

    def test_http_request_never_contains_detected_secret(self):
        slots = windows(self.root, [dict(path="app.py", line=1, tool="gitleaks", hint="Use local configuration")])
        def send(req, timeout):
            self.assertEqual(req.full_url, "http://127.0.0.1:11434/api/generate")
            body = json.loads(req.data)
            self.assertNotIn("dummy-sensitive", body["prompt"])
            self.assertIn("[REDACTED]", body["prompt"])
            self.assertIn("AssertionError: 1 != 2", body["prompt"])
            return io.BytesIO(json.dumps({"response": json.dumps({"app.py:1": ["KEY = None"]})}).encode())
        with patch("review.repair.os.environ", {"EXAM_MODEL": "fixture"}), patch("review.repair.urlopen", send):
            self.assertEqual(propose(slots, ["AssertionError: 1 != 2"]), {"edits": [{"slot": 0, "lines": ["KEY = None"]}]})

    def test_excludes_test_file_and_escape(self):
        finding = dict(line=1, rule="fixture", hint="", tool="sonar")
        self.assertEqual(windows(self.root, [dict(finding, path="test_app.py")]), [])
        self.assertEqual(windows(self.root, [dict(finding, path="../app.py")]), [])
