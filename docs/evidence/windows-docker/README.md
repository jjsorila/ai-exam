# Windows Docker verification

The Windows laptop ran the Inventory fixture with containerized Ollama (`qwen2.5:3b`), PostgreSQL 16 and SonarQube Community Build 26.3.0.120487. The JSON files in this directory are copies of reports written by the review command. Each report includes the fixture revision and the Sonar analysis ID for each scan.

| Scenario | Expected evidence | Report |
|---|---|---|
| Staged changes | Clean scan, zero repair attempts, exit 0 | [Staged report](clean-staged.json) |
| Working changes | Clean scan, zero repair attempts, exit 0 | [Working report](clean-working.json) |
| Git commit with three seeded findings | One SAST finding, one dummy credential and one Sonar smell. Ollama produced a patch, the Inventory tests passed, and all four tools rescanned the repaired snapshot. | [Self-healing report](self-healing.json) |
| Forced unit-test failure | Three repair attempts, final verification, manual-review diagnostics and exit 1 | [Manual-review report](manual-review.json) |

The network-disabled tools container passed 19 harness tests. The isolation scenario verified that the repository mount rejects writes, the service namespace can reach its three local ports and a connection to an external IP fails. The Windows host published SonarQube on 9000, PostgreSQL on 15432 and Ollama on 21434, all on 127.0.0.1. After a Docker restart, the final analysis ID in the self-healing report still returned gate status `OK`.

The Linux ARM64 scanner also completed a fixture analysis under Docker emulation. The remaining platform check is a cold start and all four acceptance scenarios on the M5 using rootless Podman with Wi-Fi and Ethernet disabled. Commands are in the [project README](../../../README.md).
