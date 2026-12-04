import os
import shutil
import subprocess
import unittest
from pathlib import Path


class PortableVerification(unittest.TestCase):
    def dispatch(self, system, fail_at="", override=""):
        shell = (Path(os.environ["ProgramFiles"]) / "Git/bin/bash.exe"
                 if os.name == "nt" else shutil.which("bash"))
        probe = """
uname() {
    case "$1" in -s) echo "$TEST_SYSTEM";; -sm) echo "$TEST_SYSTEM arm64";; esac
}
sh() {
    echo "dispatch:$REVIEW_ENGINE:$*"
    if [ -n "$FAIL_AT" ] && [ "${3:-}" = "$FAIL_AT" ]; then return 7; fi
}
. ./bin/verify
"""
        return subprocess.run(
            [str(shell), "-c", probe, "bin/verify"],
            cwd=Path(__file__).resolve().parents[1],
            env={**os.environ, "TEST_SYSTEM": system, "FAIL_AT": fail_at, "REVIEW_ENGINE": override},
            text=True, capture_output=True)

    def test_same_checks_on_both_platforms(self):
        for system, engine in (("MINGW64_NT-10.0", "docker"), ("Darwin", "podman")):
            with self.subTest(system=system):
                run = self.dispatch(system)
                self.assertEqual(run.returncode, 0, run.stderr)
                calls = [s for s in run.stdout.splitlines() if s.startswith("dispatch:")]
                self.assertEqual(calls, [f"dispatch:{engine}:bin/runtime test"] + [
                    f"dispatch:{engine}:bin/acceptance {engine} {scenario}"
                    for scenario in ("isolation", "clean", "heal", "breaker")])

    def test_failure_is_propagated_with_an_explicit_engine(self):
        run = self.dispatch("Darwin", fail_at="clean", override="docker")
        self.assertEqual(run.returncode, 7)
        self.assertIn("dispatch:docker:bin/acceptance docker clean", run.stdout)
        self.assertNotIn("Running heal", run.stdout)
