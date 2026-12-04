# Offline Security and Quality Review Loop Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Review a local Inventory Git repository after each successful commit, validate repairs offline, and return evidence for either clean submission or cadet review.

**Architecture:** A small Git-shell launcher owns container lifecycle. Python in a local tools image owns scanning decisions, HTTP calls, patch validation and reports. The exam runtime uses rootless Podman and a Compose manifest.

**Tech Stack:** Git, POSIX sh, Python standard library and unittest, Podman CLI, PostgreSQL, SonarQube, Ollama and the four exam scanners.

**Spec:** [A.I. Native Final Exam.pdf](../../../A.I.%20Native%20Final%20Exam.pdf), pp. 1–4. The Windows verification results are recorded under `docs/evidence/`. The disconnected M5 run is pending.

## Global Constraints

**Implementation status.** Windows Docker runs the review workflow end to end. The [verification record](../../evidence/windows-docker/README.md) links the four saved verdicts and identifies the remaining disconnected M5 acceptance run. The checklist below preserves the original implementation sequence.

- “zero external network egress”; runtime inputs including model weights, scanner binaries, analyzers, rules, and databases must already be local.
- Persistent services: `sonarqube:26.3.0.120487-community`, PostgreSQL on `:5432`, Ollama on `localhost:11434`, SonarQube on `localhost:9000`. Host publications bind exclusively to `127.0.0.1`.
- Ephemeral Semgrep CE, Gitleaks, Trivy and SonarScanner CLI use read-only repository mounts (`:ro,Z` on Podman). Use separate writable output and scanner working directories.
- “Maximum of 3 iterations per run.” Interpret the DoD’s “3-retry” as three repair opportunities after baseline assessment. The verification after attempt three can declare clean or manual review but cannot authorize a fourth patch.
- Clean requires every scanner to complete, zero actionable findings, zero open Sonar issues and gate `OK`. Clean exits `0`; unresolved findings exit `1`. Use `2` for incomplete analysis or infrastructure errors.
- Only Git and the engine are workstation prerequisites at runtime; keep language runtimes, tests, hashing and bundle utilities inside images.

[Platform compatibility requirements](../../../PLATFORM-PREFERENCES.md)

## Review Focus

1. A missing image for the selected architecture, model blob or offline DB must fail preflight before a commit is declared clean (Tasks 1 and 7).
2. A dummy secret echoed by a second scanner or a failed test must never reach retries, logs or Ollama (Tasks 3 and 5).
3. Delayed, failed or overlapping Sonar analyses must never return a preceding run’s clean result (Task 4).
4. Partial staging, CRLF, symlinks and edits during review must not cause an unrelated change to be overwritten (Tasks 2 and 5).
5. A third failed patch or a dependency CVE without an offline fix must produce a usable manual report with no extra generation (Task 6).

---

## File and execution map

Tasks 1–7 each have their own verification and commit. Runtime and scanner integration can be reviewed independently, but a clean submission depends on all of them. Use one plan so that the same snapshot, finding and verdict contracts reach the final demo.

| Files | Responsibility |
|---|---|
| `infra/compose.yaml`, `infra/tools.Containerfile`, `bin/runtime`, `bin/bundle`, `infra/assets.lock.json` | Rootless services, local assets and offline provisioning |
| `bin/review`, `hooks/post-commit`, `bin/snapshot` | Git entry points, isolation, engine dispatch and guarded delivery |
| `review/security.py`, `rules/inventory.yml` | Three scanner adapters, safe finding schema and local SAST rules |
| `review/quality.py` | Submit analysis and wait for matching Sonar result |
| `review/repair.py` | Local model request, bounded edit and transactional test |
| `review/controller.py`, `review/workflow.py` | Next action, counters, exit codes and local evidence |
| `fixtures/inventory/`, `bin/acceptance`, `README.md`, `tests/` | Repeatable exam scenarios, platform instructions and contract tests |

Run shell commands from the project root in a POSIX shell. Use a disposable Git repo for integration tests. Before the first implementation commit, initialize Git if needed. For Tasks 2–6, `bin/runtime test MODULE` runs `python -m unittest MODULE -v` in the tools container with source and tests mounted. The example assertions below belong in the named test files; each test constructs its own fixtures or injected fakes.

### Task 1: Bring up the offline runtime

**Files:** Create the five infra/runtime/bundle files in the map and `tests/runtime.sh`.

**Interfaces:** `bin/runtime ENGINE up|check|down`, support ENGINE = docker or podman throughout, with podman for exam verification. `bin/runtime test MODULE` uses the selected engine (`REVIEW_ENGINE`, default podman). `bin/bundle export|import ENGINE ARCH DIRECTORY` transports local OCI images and volume seed archives with a SHA-256 manifest.

- [ ] **1. Write the failing test.** In `tests/runtime.sh`, assert a missing seed fails `check`, all three ports have IPv4 loopback-only host bindings, and `/api/server/version` returns `26.3.0.120487`. Probe public IP connectivity from the service namespace and require failure even with host networking available.
- [ ] **2. Confirm red.** Run `sh tests/runtime.sh podman`. Expect missing runtime entry point.
- [ ] **3. Implement.** Start by resolving the exact Sonar tag and every scanner/base image for the workstation architecture. Record real digests, PostgreSQL compatibility, model ID/digest, rule hashes, analyzer cache and Trivy DB metadata in the lock; verify a native model response and Sonar startup on the target workstation. Flag any unavailable required image before promising native execution. Build tools per architecture. Preseed during connected preparation; import checksums before populating named volumes and run with pulls disabled. Use an internal network with loopback-only published ports; Podman services share the pod namespace and Docker services share a namespace holder using container network mode; only the namespace owner publishes loopback ports. Sonar uses loopback JDBC. Persist data and supply credentials via untracked local configuration. Check VM memory, disk and Sonar kernel prerequisites; record working settings. Check image, model, rule, analyzer and DB usability offline. Do not mount an engine socket into a container.
- [ ] **4. Confirm green.** Run `sh tests/runtime.sh podman`. Expect service health, blocked egress and a failed corrupt-seed check; `down` preserves volumes.
- [ ] **5. Commit** the listed files with `git commit -m "feat: provision portable offline review runtime"` after staging them.

### Task 2: Capture the exact Git input

**Files:** Create `bin/review`, `hooks/post-commit`, `bin/snapshot`, `tests/test_snapshot.py`.

**Interfaces:** `bin/review --repo PATH --source commit|staged|working` returns the controller status. `capture(repo, source, destination) -> Snapshot` records relative paths, source bytes, file modes and baseline identities.

- [ ] **1. Write the failing test.** `test_partial_stage` stages A and then edits to B; assert `staged.bytes(path) == A` and `working.bytes(path) == B`. `test_commit_hook` asserts the requested revision is HEAD even if the working file differs.
- [ ] **2. Confirm red.** Run `bin/runtime test tests.test_snapshot`. Expect snapshot module missing.
- [ ] **3. Implement.** Install hook via documented local `core.hooksPath` opt-in. A post-commit hook reports results and never auto-commits; a hook exit cannot undo the original commit. Materialize full project context from the selected tree/index or working files including nonignored untracked files. Record deleted paths. Exclude Git metadata and review outputs. Lock each target repository across the run. Scan the materialized repo read-only; retain source identity for Task 5. Use quoted absolute bind paths and suppress Git Bash argument path conversion only for engine calls.
- [ ] **4. Confirm green.** Run `bin/runtime test tests.test_snapshot`. Expect tests pass including a repository path with spaces and a staged deletion.
- [ ] **5. Commit** the listed files with `git commit -m "feat: capture isolated Git review snapshots"` after staging them.

### Task 3: Run and normalize the security scanners

**Files:** Create `review/security.py`, `rules/inventory.yml`, `tests/test_security.py`; extend `bin/runtime` with ephemeral scanner commands.

**Interfaces:** `read_security(outputs: Path) -> list[Finding]`; Finding fields are tool, rule, path, line, hint, fixable. Scanner failure raises `ScanError`.

- [ ] **1. Write the failing test.** `test_secret_echo` feeds a synthetic token in Gitleaks and a Semgrep message; assert `token not in serialized_findings` and the path/line survive. `test_missing_db` asserts `ScanError` even if the findings array is empty.
- [ ] **2. Confirm red.** Run `bin/runtime test tests.test_security`. Expect security adapter missing.
- [ ] **3. Implement.** Launch each scanner sequentially with `--rm`, pull disabled, `--network=none`, snapshot read-only. Semgrep uses local YAML and `--metrics=off`; Gitleaks scans snapshot files with `--redact`; Trivy enables vulnerabilities and misconfiguration, uses local caches, disables DB/check updates and enables offline scan. Distinguish documented finding statuses from tool failures. Parse JSON in private scratch; allowlist identifiers, paths, numbers and curated hints, discard raw messages/snippets and suppress raw console streams. Mark offline-unfixable dependency CVEs for immediate review. Resolve dependency locations from manifests or lockfiles, preserving the actual declaration line.
- [ ] **4. Confirm green.** Run `bin/runtime test tests.test_security`. Expect redaction, positive findings, empty results and scanner errors pass.
- [ ] **5. Commit** the listed files with `git commit -m "feat: normalize offline security findings"` after staging them.

### Task 4: Wait for the matching Sonar analysis

**Files:** Create `review/quality.py`, `tests/test_quality.py`; extend `bin/runtime` for SonarScanner.

**Interfaces:** `read_quality(base_url, token, project_key, ce_task_id, deadline) -> Quality` with `issues`, `gate`, `analysis_id`.

- [ ] **1. Write the failing test.** `test_pending_then_success` supplies PENDING, IN_PROGRESS, SUCCESS; assert no issue or gate query precedes SUCCESS and the final gate uses that analysisId. `test_failed_or_timeout` asserts `ScanError` and zero result queries.
- [ ] **2. Confirm red.** Run `bin/runtime test tests.test_quality`. Expect quality adapter missing.
- [ ] **3. Implement.** Use an isolated project key per run and serialized uploads per iteration. Join the service network namespace for CLI and HTTP worker so `127.0.0.1:9000` resolves correctly. Supply writable scanner work/cache and unique metadata output. Read this submission’s ceTaskId from report-task.txt. Poll `/api/ce/task?id=<ceTaskId>` with bounded backoff and a monotonic deadline. On SUCCESS page through `/api/issues/search` for all unresolved project issues, then call `/api/qualitygates/project_status` with analysisId. Fail closed on missing metadata, canceled tasks or API errors. Use a provisioned, documented quality profile and gate for the fixture.
- [ ] **4. Confirm green.** Run `bin/runtime test tests.test_quality`. Expect ordering, stale-task, pagination and terminal failure tests pass.
- [ ] **5. Commit** the listed files with `git commit -m "feat: verify each completed Sonar analysis"` after staging them.

### Task 5: Validate one bounded patch transaction

**Files:** Create `review/repair.py`, `tests/test_repair.py`; extend `bin/snapshot` and `bin/runtime`.

**Interfaces:** `attempt(snapshot, findings, retry_context) -> Attempt` returns accepted flag and sanitized diagnostic; `deliver(snapshot, destination) -> Delivery` checks baseline identities.

- [ ] **1. Write the failing test.** `test_bad_patch` and `test_test_timeout` assert exact pre-patch bytes and mode including CRLF; `test_concurrent_edit` asserts newer user bytes and index survive; `test_retry_redaction` asserts the next Ollama request contains the redacted assertion failure or patch-validation error and the restored source window. Assert the working file and retained snapshot match their pre-attempt bytes and the synthetic token is absent from every captured request, diagnostic and console stream.
- [ ] **2. Confirm red.** Run `bin/runtime test tests.test_repair`. Expect repair module missing.
- [ ] **3. Implement.** Request structured JSON from local Ollama at `127.0.0.1:11434` with an allowlisted file, bounded line interval, expected content digest and replacement lines. Supply masked source windows; omit secret-bearing lines or substitute placeholders before serialization, including overlapping tool findings. Permit a batch of bounded edits for related findings, reject traversal, symlink escapes, overlapping edits, test/hook/config tampering and out-of-window edits. Apply in a disposable candidate copy. Run the original project’s configured argv immediately in an offline test container with timeout and no service credentials. Promote only after tests pass; discard the failed candidate and append a bounded, redacted excerpt of the actual failing test output or patch-validation error to retry context, with the file and test name when available. Redact before truncation. Build the next request from the restored snapshot and accumulated retry context. Deliver validated edits to matching working files only, preserving the index. If staged/commit content diverged, save a private local candidate for manual application and report that delivery is pending.
- [ ] **4. Confirm green.** Run `bin/runtime test tests.test_repair`. Expect all rollback, guarded delivery, window and secret assertions pass.
- [ ] **5. Commit** the listed files with `git commit -m "feat: validate and roll back bounded local repairs"` after staging them.

### Task 6: Implement the bounded controller and reports

**Files:** Create `review/controller.py`, `review/workflow.py`, `tests/test_controller.py`; connect `bin/review` to all engine operations.

**Interfaces:** `decide(state, security, quality) -> clean|repair|manual`; shell dispatches tool actions on request from the containerized controller. `write_report(result, directory) -> Path`.

- [ ] **1. Write the failing test.** `test_clean` asserts `(exit_code, model_calls) == (0,0)`; `test_exhausted` asserts `(1,3)` after three rejected patches and final verification; `test_dependency` asserts `(1,0)`. `test_pass_then_clean` asserts tests precede a full four-tool rescan.
- [ ] **2. Confirm red.** Run `bin/runtime test tests.test_controller`. Expect controller module missing.
- [ ] **3. Implement.** Persist per-run state outside the target. Baseline scan, then increment attempts on every model request including malformed output. Retry rolled-back candidates with sanitized context. After accepted edits rerun all scanners; after final rejection verify restored snapshot. Halt on unfixable CVE after verifying current results. Gate failure alone blocks clean. Deliver before declaring success; conflicting delivery exits 1. Write `Clean Lab Submission Report` or `Cadet Manual Review` locally with status, attempts, revision, exact paths, lines, rule IDs and curated hints. For project-level gate failures label the metric and threshold; retain tool errors separately and exit 2.
- [ ] **4. Confirm green.** Run `bin/runtime test tests.test_controller`. Expect clean, gate-only, incomplete scan, successful repair, exhausted budget and CVE tests pass.
- [ ] **5. Commit** the listed files with `git commit -m "feat: enforce bounded review and local verdicts"` after staging them.

### Task 7: Demonstrate offline remediation and manual review

**Files:** Create `fixtures/inventory/app.py`, `fixtures/inventory/test_app.py`, `bin/acceptance`, `tests/test_acceptance.py`, `README.md`.

**Interfaces:** `bin/acceptance ENGINE clean|heal|breaker|isolation` generates a disposable Git repo and local evidence under an ignored run directory.

- [ ] **1. Write the failing test.** `test_evidence_contract` runs clean against both staged and modified working files. For each, assert all three security scanners completed with zero actionable findings, the current Sonar task succeeded with zero open issues and gate OK, the harness exited 0, no Ollama generation was requested, and the on-disk report identifies itself as a Clean Lab Submission Report. For heal, assert exactly one baseline SAST flaw, one dummy secret and one Sonar smell, a tested repair, a full clean rescan and exit 0. For breaker, assert three actual attempts, final verification, exit 1 and an on-disk Cadet Manual Review report containing the expected relative path, exact line, rule ID and remediation hint for each outstanding fixture finding. Use fixture expectations independent of scanner output. For secret-bearing runs, assert the dummy token is absent from captured console output, every decoded Ollama payload and every emitted report file. Keep raw test captures in memory and persist only redacted evidence. Invalid or missing isolation evidence fails acceptance.
- [ ] **2. Confirm red.** Run `bin/runtime test tests.test_acceptance`. Expect evidence contract missing.
- [ ] **3. Implement.** Use a small local Python Inventory fixture and behavioral unit tests. Seed an unsafe query construction pattern for static detection, a synthetic Gitleaks rule match and an enabled Sonar smell; verify baseline rule IDs on the pinned versions. Exercise a real commit trigger and real local Ollama in heal. Force breaker deterministically by having the test harness reject every candidate in the unit-test phase. Record redacted per-attempt results. Verify that Podman reports rootless execution. Start the services with `sh bin/runtime podman up` using the configured Podman Compose provider. Disable workstation Wi-Fi/Ethernet before cold-starting the preloaded stack. Inspect host listeners, mounted repo write refusal, scanner network modes, service namespace egress denial and local service reachability. Record engine versions, VM resources, asset digests and run duration. Cover persistence by restarting services and querying the same local analysis.
- [ ] **4. Confirm green.** Run `bin/runtime test tests.test_acceptance`. Expect contract suite passes; run all four `bin/acceptance podman` modes on the disconnected workstation. Require expected inner verdicts 0/0/1 and isolation pass; outer acceptance command succeeds only when observed evidence matches.
- [ ] **5. Commit** the listed files with `git commit -m "test: demonstrate offline rootless Podman acceptance"` after staging them.

## Acceptance trace

| Exam item | Evidence |
|---|---|
| AC1 and persistent services / caches | Tasks 1, 3, 4 and 7: runtime inspect, listener checks, offline cold start and read-only probe |
| AC2 clean gate | Tasks 4, 6 and 7: matching analysis, zero findings, zero model calls, report and exit 0 |
| AC3 secret redaction | Tasks 3 and 5: sentinel absent from model requests, console, reports and retries |
| AC4 compute engine | Task 4: ordered API trace through SUCCESS on the submitted task |
| AC5 patch validation | Tasks 5–7: accepted change, immediate tests, rollback and full rescan |
| AC6 circuit breaker and fixture DoD | Tasks 6–7: three rejected attempts, precise manual diagnostics, exit 1 and separate dependency case |

Record the rootless Podman results alongside the fixture revision used for the demonstration.
