"""Run the project's tests in the networkless candidate container."""
import json
import os
import shutil
import subprocess
import sys


def main():
    shutil.copytree("/src", "/tmp/project")
    supplied = os.environ.get("EXAM_TEST_ARGV")
    try:
        argv = json.loads(supplied) if supplied else ["python", "-B", "-m", "unittest", "discover", "-v"]
    except ValueError:
        sys.exit(126)
    if not isinstance(argv, list) or not argv or not all(isinstance(arg, str) for arg in argv):
        sys.exit(126)
    try:
        result = subprocess.run(argv, cwd="/tmp/project", timeout=60, check=False)
    except subprocess.TimeoutExpired:
        sys.exit(124)
    except OSError:
        sys.exit(126)
    sys.exit(result.returncode)


if __name__ == "__main__":
    main()
