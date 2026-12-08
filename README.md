# Offline AI Code Review & Automated Remediation Harness

An offline, containerized static-analysis and automated-remediation harness designed for air-gapped code review. The system integrates **Semgrep**, **Gitleaks**, **Trivy**, and **SonarQube** with a local **Ollama** inference service (`qwen2.5:3b`) and isolated **Python** test runners to detect security/quality findings, generate bounded patches, validate fixes against unit tests, and produce auditable JSON reports.

## Documentation Index

- [macOS (Apple Silicon / Rootless Podman) Setup Guide](MAC-SETUP.md)
- [Operator Usage Guide](USAGE.md)
- [Windows (Docker Desktop) Verification Evidence](docs/evidence/windows-docker/README.md)

## Architecture Overview

The runtime stack consists of three persistent containerized services sharing a single network namespace:

| Service | Role | Port (Namespace / Host) | Persistence |
| --- | --- | --- | --- |
| `postgres` | SonarQube backing database & shared network namespace owner | `5432` | Named volume (`ai-exam_pgdata`) |
| `sonarqube` | Static analysis dashboard & quality gate evaluation | `9000` | Named volumes (`ai-exam_sonardata`, `ai-exam_sonarlogs`, `ai-exam_sonarext`) |
| `ollama` | Local LLM inference for candidate patch generation (`qwen2.5:3b`) | `11434` | Named volume (`ai-exam_models`) |

Short-lived scanner and test containers (`Semgrep`, `Gitleaks`, `Trivy`, `SonarScanner CLI`, and Python test workers) are launched per review and removed upon completion. Test execution runs in disposable containers with networking disabled and read-only source mounts.

---

## Workstation Preparation

Configure the container runtime for the target platform before running preparation commands. The default model across both supported platforms is `qwen2.5:3b`.

| Platform | Shell | Environment Variable |
| --- | --- | --- |
| macOS (Apple Silicon) | Terminal | `export REVIEW_ENGINE=podman` |
| Windows | Git Bash | `export REVIEW_ENGINE=docker` |

### 1. Cache Images, Scanners, and Model Assets (Online)

On macOS, ensure a rootless Podman machine and Compose provider are active with sufficient VM memory allocated for PostgreSQL, SonarQube, SonarScanner, and Ollama. While connected to the internet, cache all pinned images, Trivy vulnerability databases, and the local model:

```sh
sh bin/prepare "$REVIEW_ENGINE"
```

On Apple Silicon, `bin/prepare` builds the native `arm64` SonarScanner image from the pinned official scanner distribution and an ARM64 Java runtime, and seeds the `ai-exam_models` volume using a temporary Ollama container.

### 2. Configure Credentials and Start Services

Before first startup, set `EXAM_DB_PASSWORD` in the untracked `infra/.env` file and retain it when reusing the PostgreSQL volume. (For Windows development only, `EXAM_PG_PORT` and `EXAM_OLLAMA_PORT` may be used to override host port bindings if conflicts exist; internal namespace ports remain `5432` and `11434`, and SonarQube listens on `9000`.)

```sh
sh bin/runtime "$REVIEW_ENGINE" up
# Once http://127.0.0.1:9000/api/system/status reports UP:
sh bin/runtime "$REVIEW_ENGINE" check
```

### 3. Provision SonarQube Authentication

At `http://127.0.0.1:9000`, generate a local SonarQube User Token with permissions to create projects, execute analysis, and read results. Provide the token via the `SONAR_TOKEN` environment variable or store it in the ignored `.exam/sonar-token` file (mode `600`).

### 4. Offline Bundle Transfer (Optional)

To provision a disconnected workstation on a matching Linux architecture:

```sh
# On the prepared machine:
sh bin/bundle export ENGINE ARCH EMPTY_DIRECTORY

# On the target machine with empty model and DB-cache volumes:
sh bin/bundle import ENGINE ARCH DIRECTORY
```

Specify `amd64` or `arm64` for `ARCH`. Bundles package container images, scanner assets, and model weights; keep database credentials and SonarQube tokens outside the bundle.

---

## Repository Review Workflow

Run reviews against a target Git repository from the project root:

```sh
sh bin/review --repo /path/to/repository --source staged
sh bin/review --repo /path/to/repository --source working
sh bin/review --repo /path/to/repository --source commit
```

To automatically trigger a review after each local commit, install the Git `post-commit` hook:

```sh
sh bin/install-hook /path/to/repository
```

### Execution & Exit Semantics

- **Repair Scope & Validation:** Automated edits target Python application lines flagged by the scanners; non-editable findings (such as dependency vulnerabilities) are routed to manual review. Each candidate patch is validated in a network-disabled container with a read-only mount before being applied to matching working files. Clean scans skip model inference.
- **Custom Test Suites:** By default, validation executes `python -B -m unittest discover -v`. Override `EXAM_TEST_ARGV` with a JSON array of executable and arguments to run an alternative offline suite (all dependencies must be pre-installed in `EXAM_PYTHON_IMAGE`).
- **Reports & Exit Codes:** Each completed run writes a JSON report under the target repository's `.git/exam-reviews/` directory containing the revision, analysis IDs, findings, repair attempt count, redacted retry diagnostics, and final verdict:
  - `0` — Clean / quality gate passed
  - `1` — Manual review required (circuit breaker triggered or non-editable findings remain)
  - `2` — Incomplete scan or runtime error
- **Hook Behavior:** Because Git `post-commit` hooks execute after a commit completes, CI or pre-commit enforcement requiring a blocking status should invoke `bin/review` directly.
- **Data Persistence:** Service volumes persist across `sh bin/runtime "$REVIEW_ENGINE" down`.

---

## Verification & Acceptance Testing

With the stack prepared and running, execute the full verification suite:

```sh
sh bin/verify
```

`bin/verify` runs the offline unit test suite and all four acceptance scenarios, halting on the first failure. It defaults to `docker` in Windows Git Bash and `podman` on macOS unless `REVIEW_ENGINE` is explicitly set.

Individual acceptance scenarios can also be executed directly (each provisions a disposable fixture under `.exam/runs/`):

```sh
sh bin/acceptance "$REVIEW_ENGINE" clean
sh bin/acceptance "$REVIEW_ENGINE" heal
sh bin/acceptance "$REVIEW_ENGINE" breaker
sh bin/acceptance "$REVIEW_ENGINE" isolation
```

- `clean`: Verifies clean staged and working-tree scans skip model inference and exit `0`.
- `heal`: Verifies end-to-end detection, Ollama patch generation, unit-test validation, and rescanning to exit `0`.
- `breaker`: Injects an unfixable unit-test failure to verify bounded retries (3 attempts), rollback protection, and manual-review escalation (inner exit `1`).
- `isolation`: Confirms read-only repository mounts, no external network egress from worker containers, and shared-namespace connectivity.

To execute the unit test suite independently:

```sh
sh bin/runtime test
# Or on a host with Python, Git, and Bash installed:
python -m unittest discover -s tests -v
```

For formal offline submission evidence on macOS, disconnect Wi-Fi and Ethernet, cold-start the preloaded rootless Podman stack, and run `sh bin/verify`.

---

## Patchwork Web Dashboard

An optional local web interface (`dashboard/server.py`, Python 3.10+ standard library only) is included for inspecting reports and triggering reviews interactively.

**macOS (Rootless Podman):**
```sh
python3 dashboard/server.py
```

**Windows (Docker Desktop & Git Bash):**
```powershell
py -3 dashboard/server.py
```

1. Open [http://127.0.0.1:8765](http://127.0.0.1:8765) and confirm **Ready** status in the header.
2. Under **New review**, select **Inventory demo** and choose **Self-healing**, **Circuit breaker**, or **Clean scan**, then click **Run review**.
3. Inspect **Findings**, **Scan history**, and **Report**, or click **Export JSON** to download the active report.
4. To review a local Git repository through the dashboard, launch with `--repo "/absolute/path/to/repository"`, select the repository under **New review**, choose the target source (`Working files`, `Staged files`, or `Latest commit`), grant edit consent, and inspect any resulting working-tree changes with `git diff` prior to committing. (See [USAGE.md](USAGE.md) for the complete operator workflow.)
