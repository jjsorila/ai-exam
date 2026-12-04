import json
import tempfile
import unittest
from pathlib import Path

from review.assets import verify


class OfflineAssets(unittest.TestCase):
    def test_missing_or_truncated_blob_blocks_review(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            model = root / "manifests/registry.ollama.ai/library/example/latest"
            model.parent.mkdir(parents=True)
            layer = {"digest": "sha256:" + "a"*64, "size": 2}
            model.write_text(json.dumps({"config": layer, "layers": [layer]}))
            (root / "db").mkdir()
            (root / "db/trivy.db").write_bytes(b"fixture")
            (root / "db/metadata.json").write_text('{"Version":2}')
            blob = root / "blobs" / ("sha256-" + "a"*64)
            blob.parent.mkdir()
            with self.assertRaises(FileNotFoundError):
                verify(root, root, "example")
            blob.write_bytes(b"x")
            with self.assertRaisesRegex(ValueError, "Incomplete Ollama"):
                verify(root, root, "example")
            blob.write_bytes(b"xx")
            verify(root, root, "example:latest")
