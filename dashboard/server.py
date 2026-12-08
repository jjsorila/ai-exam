"""Local control surface for the exam CLI."""
import argparse
import json
import os
import re
import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ENGINE = os.getenv("REVIEW_ENGINE") or ("docker" if os.name == "nt" else "podman")
SHELL = shutil.which("bash.exe") if os.name == "nt" else "/bin/sh"
if os.name == "nt":
    git = Path(shutil.which("git") or "git").resolve()
    for folder in (git.parent.parent, Path("C:/Program Files/Git")):
        if (folder / "bin/bash.exe").exists():
            SHELL = str(folder / "bin/bash.exe")
            break

HOST = "127.0.0.1:8765"
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
lock = threading.Lock()
job = {"busy": False, "message": ""}
health = "Checking"
target = None
report_dir = None


def reports():
    runs = ROOT / ".exam/runs"
    examples = ROOT / "docs/evidence/windows-docker"
    files = [(p, p.parents[2].name.split(".")[0], False)
             for p in runs.glob("*/.git/exam-reviews/exam-*.json")]
    if report_dir:
        files.extend((p, "repo", False) for p in report_dir.glob("exam-*.json"))
    if not files:
        files = [(examples / (name + ".json"), mode, True) for name, mode in
                 [("self-healing", "heal"), ("manual-review", "breaker"),
                  ("clean-working", "clean"), ("clean-staged", "clean")]]
    clean_groups = {}
    for p, mode, saved in files:
        if not saved and mode == "clean":
            clean_groups.setdefault(p.parents[2].name, []).append(p)
    clean_sources = {}
    for group in clean_groups.values():
        ordered = sorted(group, key=lambda item: (item.stat().st_mtime, item.name))
        for idx, item in enumerate(ordered):
            if len(ordered) == 2:
                clean_sources[item] = "Staged" if idx == 0 else "Working"
    result = []
    for p, mode, saved in files:
        try:
            if p.is_symlink() or (not saved and not p.resolve().is_relative_to(
                    report_dir if mode == "repo" else runs.resolve())):
                continue
            data = json.loads(p.read_text(encoding="utf-8"))
            if (data["exit_code"] not in (0, 1) or not data["scans"]
                    or not isinstance(data["revision"], str)
                    or not isinstance(data["findings"], list)
                    or not isinstance(data["attempts"], int)):
                continue
            if not all(isinstance(s["findings"], list) and
                       all(isinstance(f, dict) for f in s["findings"]) for s in data["scans"]):
                continue
            source = ("Staged" if p.stem == "clean-staged" else
                      "Working" if p.stem == "clean-working" else
                      clean_sources.get(p))
            result.append(dict(id=p.stem, mode=mode, saved=saved, source=source,
                               time=0 if saved else p.stat().st_mtime, report=data))
        except (ValueError, OSError, TypeError, KeyError):
            continue
    return sorted(result, key=lambda row: -row["time"])


def command(*args):
    return [SHELL, *args]


def check_services():
    global health
    try:
        check = subprocess.run(command("bin/runtime", ENGINE, "check"), cwd=ROOT,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=40)
        health = "Ready" if check.returncode == 0 else "Unavailable"
    except (OSError, subprocess.TimeoutExpired):
        health = "Unavailable"
    return health == "Ready"


def monitor():
    while True:
        if not job["busy"]:
            check_services()
        threading.Event().wait(30)


def run(mode):
    message = "Review interrupted. Check the project terminal."
    try:
        if not check_services():
            message = "Services unavailable. Start the exam stack and run the runtime check."
            return
        published = []
        args = command("bin/acceptance", ENGINE, mode)
        if mode in ("working", "staged", "commit"):
            args = command("bin/review", "--repo", target.as_posix(), "--source", mode)
        job["message"] = "Preparing repository"
        with subprocess.Popen(args, cwd=ROOT, env={**os.environ, "REVIEW_ENGINE": ENGINE,
                              "EXAM_PROGRESS": "1"}, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, encoding="utf-8", errors="replace") as proc:
            # Git forwards post-commit output to stderr, including progress and report paths.
            for line in proc.stdout:
                clean = ANSI.sub("", line).lstrip()
                if clean.startswith("EXAM_STAGE "):
                    job["message"] = clean[11:].strip()
                elif clean.startswith("Report: "):
                    published.append(Path(clean[8:].strip()).stem)
                else:
                    print(line, end="", flush=True)
            code = proc.wait()
        kind = "repo" if args[1] == "bin/review" else mode
        new = [row for row in reports() if row["id"] in published and row["mode"] == kind]
        if new and (code == 0 or (kind == "repo" and code == new[0]["report"]["exit_code"] == 1)):
            job["result"] = new[0]["id"]
            message = ""
        else:
            message = f"Review incomplete (exit {code}). Check the terminal and SonarQube token."
    except OSError as error:
        print(error, flush=True)
    finally:
        job.update(message=message, busy=False)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, value, status=200, mime="application/json"):
        body = value if isinstance(value, bytes) else json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != HOST:
            return self.reply({}, 403)
        if self.path == "/api/state":
            return self.reply(dict(engine=ENGINE, repo=target.name if target else None,
                                   health=health, job=job.copy(), runs=reports()))
        assets = {"/": ("index.html", "text/html; charset=utf-8"),
                  "/app.js": ("app.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
        if self.path not in assets:
            return self.reply({}, 404)
        name, mime = assets[self.path]
        self.reply((HERE / name).read_bytes(), mime=mime)

    def do_POST(self):
        if (self.path != "/api/run" or self.headers.get("Host") != HOST
                or self.headers.get("Origin") != "http://" + HOST
                or self.headers.get("X-Exam") != "review"):
            return self.reply({}, 403)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 256:
                raise ValueError
            body = json.loads(self.rfile.read(size))
            mode = body["mode"]
            if mode not in ("clean", "heal", "breaker") and not (
                    target and mode in ("working", "staged", "commit") and body.get("consent") is True):
                raise ValueError
        except (TypeError, ValueError, KeyError):
            return self.reply({}, 400)
        with lock:
            if job["busy"]:
                return self.reply({}, 409)
            job.update(busy=True, message="Checking local services", result=None)
            threading.Thread(target=run, args=(mode,)).start()
        self.reply({}, 202)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, help="Trusted Git repository to enable for local repairs")
    args = parser.parse_args()
    if not SHELL or ENGINE not in ("docker", "podman"):
        parser.error("Install Git Bash and select docker or podman.")
    if args.repo:
        target = args.repo.resolve()
        paths = subprocess.check_output(["git", "-C", str(target), "rev-parse",
                                         "--show-toplevel", "--absolute-git-dir"], text=True).splitlines()
        if Path(paths[0]).resolve() != target:
            parser.error("Choose the root of the Git repository.")
        report_dir = Path(paths[1]).resolve() / "exam-reviews"
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    threading.Thread(target=monitor, daemon=True).start()
    print("Open http://" + HOST, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
