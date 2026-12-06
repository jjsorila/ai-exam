# Offline exam review

[MacBook Pro M5 setup and container checklist for Antigrav](MAC-SETUP.md)

[Windows verification results and example submission reports](docs/evidence/windows-docker/README.md)

PostgreSQL, Ollama and SonarQube run in containers with persistent volumes. They share a network namespace so SonarQube reaches the database on 127.0.0.1:5432. The model API listens on port 11434 within that namespace.

## Record a dashboard demo

After setup, leave the exam services running. The optional dashboard needs Python 3.10 or newer on the host and uses only the standard library. Run these commands from the exam folder.

**Mac Terminal with rootless Podman**

```sh
python3 dashboard/server.py
```

**Windows PowerShell with Docker Desktop and Git Bash**

```powershell
py -3 dashboard/server.py
```

1. Open [Patchwork](http://127.0.0.1:8765). Wait for **Ready**. The dashboard reads previous demo runs from this workstation. A fresh checkout displays labeled examples from the Windows evidence folder.
2. Click **New review**, choose **Inventory demo** and **Self-healing**, then click **Run review**. Each demo uses a fresh copy of the fixture. The progress bar names the current CLI stage while the previous report stays visible.
3. When the new report appears, expand each finding to show the remediation hint. Open **Scan history** to show the original issues, test outcome and rescan. Click **Export JSON** to save the evidence.
4. Repeat with **Circuit breaker** to demonstrate three failed attempts and the expected manual review. **Clean scan** generates separate staged and working reports.
5. Press Ctrl+C in the server terminal when finished recording. The containers keep running.

To enable reviews of your own trusted repository, append `--repo "/absolute/path/to/repository"` to the launch command. Select it under **New review**, choose the working files, staged files or latest commit, and confirm permission to edit files. Inspect changes with Git before committing. See [USAGE.md](USAGE.md) for the manual workflow.

## Prepare the workstation

Set the runtime for the preparation commands in the shell where you will run them. The default model on both machines is `qwen2.5:3b`.

| Workstation | Shell | Preparation setting |
|---|---|---|
| Windows laptop | Git Bash | `export REVIEW_ENGINE=docker` |
| MacBook Pro M5 | Terminal | `export REVIEW_ENGINE=podman` |

On the Mac, start a rootless Podman machine and configure a Compose provider. Allocate sufficient VM memory for SonarQube, its Java scanner, PostgreSQL and the model together. Before disconnecting the workstation, cache the engine images, Trivy databases and model with the command below. The preparation script creates a temporary connected Ollama container to seed the same named volume used in the offline runtime. On Apple silicon it builds the native scanner from the pinned official scanner distribution and an ARM64 Java runtime.

```sh
sh bin/prepare "$REVIEW_ENGINE"
```

Set `EXAM_DB_PASSWORD` in untracked `infra/.env` before first startup and keep it when reusing the database volume. For Windows development only, `EXAM_PG_PORT` and `EXAM_OLLAMA_PORT` override the host publications if ports are occupied. The internal exam ports stay 5432 and 11434. SonarQube uses port 9000.

```sh
sh bin/runtime "$REVIEW_ENGINE" up
# After the local SonarQube API reports status UP:
sh bin/runtime "$REVIEW_ENGINE" check
```

At http://127.0.0.1:9000, create a local SonarQube token with permission to create projects, execute analysis and read results. Supply it via `SONAR_TOKEN` or place it in the ignored file `.exam/sonar-token` in this checkout. A fresh disconnected workstation also needs local assets and credentials. For an offline archive on a matching Linux architecture, run `sh bin/bundle export ENGINE ARCH EMPTY_DIRECTORY` on the prepared machine, then `sh bin/bundle import ENGINE ARCH DIRECTORY` on a machine with empty project model and DB-cache volumes. Use `amd64` or `arm64` for ARCH. The bundle contains images and scanner/model assets. Keep local database credentials and the target Sonar token outside it.

## Review a repository

```sh
sh bin/review --repo /path/to/inventory --source staged
sh bin/review --repo /path/to/inventory --source working
sh bin/install-hook /path/to/inventory
```

The hook reviews the committed revision after each local commit. Invoke `--source commit` for the same review manually. Repairs update matching working files and leave the index available for inspection. Git post-commit hooks run after a successful commit, so automation that requires a blocking status should invoke the review command directly.

The default project test command is `python -B -m unittest discover -v`. Override `EXAM_TEST_ARGV` with a JSON array of executable and arguments for a different offline suite; its dependencies must already be installed in `EXAM_PYTHON_IMAGE`. Model edits target Python application lines flagged by scanners. Non-editable findings, including dependency findings, go to manual review. Each candidate runs its tests in a disposable container with networking disabled and a read-only source mount. A clean gate skips inference.

Each completed run prints its JSON report path under the target repository’s Git directory in `exam-reviews/`. Exit 0 means clean, 1 means cadet manual review, and an incomplete scan is an error. The report records the revision, each analysis ID and its findings, repair count, redacted retry diagnostics and final verdict. Local service data survives `sh bin/runtime "$REVIEW_ENGINE" down`.

## Reproduce the demo

After preparing and starting the stack, run `sh bin/verify` in Git Bash on Windows or Terminal on the Mac. It runs the harness unit suite and all four scenarios, stopping at the first failure. It selects Docker in Windows Git Bash and Podman on macOS. An explicit `REVIEW_ENGINE` overrides this selection. For exam evidence, run this command on the disconnected Mac after its offline cold start.

Run the following in the checkout. Each fixture lives in a fresh ignored directory under `.exam/runs/`. The breaker fixture intentionally fails the project unit suite to verify rollback. The acceptance command succeeds when it observes the expected inner verdict, including exit 1 for the breaker.

```sh
sh bin/acceptance "$REVIEW_ENGINE" clean
sh bin/acceptance "$REVIEW_ENGINE" heal
sh bin/acceptance "$REVIEW_ENGINE" breaker
sh bin/acceptance "$REVIEW_ENGINE" isolation
```

For exam evidence, disconnect Wi-Fi and Ethernet, cold-start the preloaded rootless Podman stack on the Mac and run all four commands there. Windows Docker provides a development rehearsal. Run all harness unit tests offline with `sh bin/runtime test`. On a development machine with Python, Git and Bash installed, `python -m unittest discover -s tests -v` runs the same suite.
