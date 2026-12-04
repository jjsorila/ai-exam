# Platform preferences

The complete review workflow must run on both workstations, including the Git hook, all four scanners, SonarQube with PostgreSQL, local Ollama inference, patch validation, rollback and reporting.

| Workstation | Container runtime | Shell setting for project scripts |
|---|---|---|
| Windows laptop | Docker running Linux containers | Git Bash with `export REVIEW_ENGINE=docker` |
| MacBook Pro M5 | Rootless Podman machine running Linux ARM64 containers | Terminal with `export REVIEW_ENGINE=podman` |

## Implementation and verification

Use one set of scanner rules, model settings, fixtures and tests. Keep engine-specific networking and bind-mount handling in the runtime launcher. Resolve each pinned image for the Windows Docker engine’s Linux architecture and for Linux ARM64 on the Mac. Keep shell scripts LF-terminated and test repository paths containing spaces.

On each workstation, provision the local assets, disconnect from the internet, and run the unit suite plus all four acceptance scenarios with the selected engine. Verify that a clean repository skips Ollama, a validated repair exits 0, three rejected repairs produce a manual-review report and exit 1, and isolation checks pass. Record results separately for each engine. The rootless Podman run supplies the exam evidence.

[Exam implementation plan](docs/superpowers/plans/2026-12-04-offline-review-loop.md)
