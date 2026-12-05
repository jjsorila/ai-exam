# Run the AI exam on a MacBook Pro M5

Use macOS Terminal in the project checkout. Complete steps 1–6 while connected to the internet. Step 7 runs the exam offline. The Windows rehearsal passed; running step 7 on the M5 produces the native Podman evidence.

## Container checklist for Antigrav

After startup, **three application services should stay running** in the `ai-exam` Compose project. Use the service names below in commands. Compose providers can generate different container names.

| Compose service | What it does | Ready when |
|---|---|---|
| `postgres` | Stores SonarQube data and owns the shared network namespace | `pg_isready` accepts connections on port 5432 |
| `sonarqube` | Serves the quality dashboard and processes analyses | The status API on port 9000 returns `UP` and the server version is `26.3.0.120487` |
| `ollama` | Generates local repairs | The API responds on port 11434 and the container has `qwen2.5:3b` |

Inspect all three from the project root:

```sh
podman compose -p ai-exam -f infra/compose.yaml ps -a
sh bin/runtime podman check
```

All three ports are published on `127.0.0.1` through `postgres`. Seeing port mappings only on that row is expected. The Podman machine is the VM that hosts the containers. The additional HAProxy service in `infra/docker.yaml` belongs to the Windows Docker setup.

**Short-lived containers are launched automatically.** Semgrep scans source code, Gitleaks detects secrets, Trivy checks dependencies and infrastructure configuration, and SonarScanner CLI submits analysis to SonarQube. Python workers process reports, request repairs and run tests. A temporary Ollama container seeds the model during connected preparation. These jobs exit after use; an idle stack with only the three application services is normal. The CLI runs the full workflow, and SonarQube provides the browser dashboard.

## 1. Open the project on the Mac

Replace the placeholder with the clone URL of your GitHub repository:

```sh
git clone YOUR_GITHUB_REPO_URL ai-exam
cd ai-exam
uname -m
ls bin/verify
```

Expect `arm64` and `bin/verify`. For an existing clone, open its directory and run `git pull --ff-only`. Use the same Terminal window for the following steps.

## 2. Start rootless Podman

Run `podman machine list`. If the machine is stopped, run `podman machine start`. If the list is empty, create and start a machine with `podman machine init --rootful=false --now`. Allocate enough VM memory for the database, SonarQube, its scanner and the model to run together.

```sh
podman info --format '{{.Host.Security.Rootless}}'
podman compose version
```

Continue when the first command prints `true` and the second prints a version. If the Compose provider is missing and Homebrew is installed, run `brew install podman-compose`, then repeat the version check. [Podman machine options](https://docs.podman.io/en/latest/markdown/podman-machine-init.1.html) · [Compose providers](https://docs.podman.io/en/latest/markdown/podman-compose.1.html)

## 3. Cache the ARM64 images, scanners and model

This project runs its dependencies in containers. After cloning, use the preparation command below once while online. You can skip `npm install` and `pip install` on the Mac.

```sh
export REVIEW_ENGINE=podman
export EXAM_MODEL=qwen2.5:3b
sh bin/prepare podman
```

Wait for successful completion. This builds the Apple silicon scanner and tools image, downloads the scanner databases, and provisions the model in the project's Ollama volume.

## 4. Set the local database password and check the ports

On a fresh checkout, the following creates a private password file. Keep that password for subsequent starts of the same PostgreSQL volume.

```sh
umask 077
if [ ! -e infra/.env ]; then
  printf 'EXAM_DB_PASSWORD=%s\n' "$(openssl rand -hex 24)" > infra/.env
fi
set -a
. ./infra/.env
set +a
lsof -nP -iTCP:5432 -iTCP:9000 -iTCP:11434 -sTCP:LISTEN
```

On first startup, an empty listener list means the ports are available. If the Mac's native PostgreSQL or Ollama is listening, stop that host service using its usual service manager before starting the exam containers.

## 5. Start the stack and verify readiness

```sh
sh bin/runtime podman up
podman compose -p ai-exam -f infra/compose.yaml ps -a
curl -sS http://127.0.0.1:9000/api/system/status
```

Repeat the last command until the status is `UP`, then run `sh bin/runtime podman check`. Its success message is `Database, pinned SonarQube API and local model are available.` If startup stalls, inspect the service logs:

```sh
podman compose -p ai-exam -f infra/compose.yaml logs --tail 80 postgres sonarqube ollama
```

## 6. Create the local SonarQube token

1. Open [the local dashboard](http://127.0.0.1:9000). On a fresh installation, sign in with `admin` / `admin` and change the initial password when prompted.
2. Under **My Account → Security**, generate a **User Token** named `ai-exam-local`. Its account needs permission to create projects, execute analysis and read results.
3. Copy the token. While it is on the Mac clipboard, run the commands below. The harness reads the ignored token file automatically. [SonarQube token guide](https://docs.sonarsource.com/sonarqube-community-build/user-guide/managing-tokens)

```sh
mkdir -p .exam
pbpaste | tr -d '\r\n' > .exam/sonar-token
chmod 600 .exam/sonar-token
test -s .exam/sonar-token && echo "Token saved"
```

## 7. Cold-start offline and run the exam

Run `sh bin/runtime podman down` to stop the project and retain its volumes. **Turn off Wi-Fi and unplug Ethernet**, leaving the Podman machine running. Then:

```sh
sh bin/runtime podman up
curl -sS http://127.0.0.1:9000/api/system/status
```

Once SonarQube reports `UP`, run the checks from Terminal and save the output:

```sh
set -o pipefail
sh bin/verify 2>&1 | tee .exam/mac-podman-verification.log
```

The final success line is **`All checks passed with podman.`** The clean scenario skips model generation. The healing scenario tests the repair and rescans. In the breaker scenario, an inner review exit of 1 and a manual-review report are the expected outcomes; the verification command succeeds when it observes them.

## 8. Collect the evidence and leave the project running

```sh
find .exam/runs -path '*/exam-reviews/*.json' -type f -print
podman compose -p ai-exam -f infra/compose.yaml ps
sh bin/runtime podman check
```

Confirm that `postgres`, `sonarqube`, and `ollama` are running and the check prints **Database, pinned SonarQube API and local model are available.** Keep the reports and `.exam/mac-podman-verification.log`. You can reconnect to the internet now. Leave the Podman machine and services running.

For usage after startup, see [USAGE.md](USAGE.md).

## Prompt for agy

> Read `MAC-SETUP.md` and follow steps 1–8 on this MacBook Pro M5 using Podman. The repository is already cloned. Run the commands and check the expected results. Handle step 6 for me. Reuse the local SonarQube token if it works. Otherwise, generate the User Token in my local SonarQube instance, save it to `.exam/sonar-token` with mode `600`, and verify authentication without printing the token. Pause only if you need me to sign in, choose a new admin password, or complete a browser action you cannot perform. Before the offline test, give me the commands to run locally in case disconnecting interrupts this session. After verification, leave the Podman machine and project services running. I will follow `USAGE.md` manually. Report the test results, the final service status, and anything that needs my attention.
