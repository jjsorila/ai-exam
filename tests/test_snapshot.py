import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


class GitSnapshots(unittest.TestCase):
    def test_commit_index_and_working_bytes(self):
        script = Path(__file__).resolve().parents[1] / "bin" / "snapshot"
        shell = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git/bin/bash.exe" if os.name == "nt" else shutil.which("bash")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            repo = root / "repo with spaces"
            repo.mkdir()

            def git(*args):
                subprocess.run(["git", "-c", "user.name=Exam", "-c", "user.email=exam@localhost",
                                *args], cwd=repo, check=True, stdout=subprocess.DEVNULL)

            git("init", "-q")
            git("config", "core.autocrlf", "false")
            file = repo / ".paths"
            file.write_text("committed")
            git("add", ".")
            git("commit", "-qm", "fixture")
            file.write_text("staged")
            git("add", ".")
            file.write_text("working")
            for mode, expected in [("commit", "committed"), ("staged", "staged"), ("working", "working")]:
                dest = root / mode
                dest.mkdir()
                subprocess.run([str(shell), str(script), str(repo), mode, str(dest)], check=True)
                self.assertEqual((dest / ".paths").read_text(), expected)
