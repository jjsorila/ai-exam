import unittest
from pathlib import Path


class ContainerRuntime(unittest.TestCase):
    def test_database_and_model_share_namespace_and_persist(self):
        text = (Path(__file__).resolve().parents[1] / "infra/compose.yaml").read_text()
        self.assertIn("  postgres:\n", text)
        self.assertIn("  ollama:\n", text)
        self.assertEqual(text.count("network_mode: service:postgres"), 2)
        self.assertIn("jdbc:postgresql://127.0.0.1:5432/sonar", text)
        self.assertIn("pgdata:/var/lib/postgresql/data", text)
        self.assertIn("models:/root/.ollama", text)
        self.assertEqual(text.count("pull_policy: never"), 3)
