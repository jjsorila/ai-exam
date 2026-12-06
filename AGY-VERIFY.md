# Verify Patchwork on the MacBook Pro M5

Run these checks from the updated `ai-exam` checkout using rootless Podman. Setup and the offline CLI exam run were completed previously. Verify the updated dashboard in a real browser and leave it ready for my video. Use only disposable Inventory fixtures. Keep credentials out of logs and screenshots.

## 1. Check the existing setup

```sh
export REVIEW_ENGINE=podman
uname -m
python3 --version
ls dashboard/server.py dashboard/app.js dashboard/index.html dashboard/style.css
podman machine list
```

Expect `arm64` and Python 3.10 or newer. Start the existing Podman machine if stopped. Confirm the following command prints `true`.

```sh
podman info --format '{{.Host.Security.Rootless}}'
```

If the connection is rootful, pause before switching. Check the project services.

```sh
podman compose -p ai-exam -f infra/compose.yaml ps
test -s .exam/sonar-token && echo "Token file present"
sh bin/runtime podman check
```

If services are stopped, run `sh bin/runtime podman up`, wait for [SonarQube](http://127.0.0.1:9000/api/system/status) to report `UP`, and repeat the check. Expect PostgreSQL, SonarQube and Ollama to be available. Use [MAC-SETUP.md](MAC-SETUP.md) for missing prerequisites.

## 2. Start the dashboard

Check whether port 8765 already serves this checkout. Reuse a current instance. If the port is free, start the server in a persistent terminal so it survives the end of your session.

```sh
python3 dashboard/server.py
```

Open [Patchwork](http://127.0.0.1:8765) and wait for **Podman · Ready**. If browser control is unavailable, ask me to perform the browser steps and mark them pending until confirmed.

## 3. Run fresh reviews through the browser

Record the existing review IDs from `/api/state` before each run. Click **New review**, select **Inventory demo**, choose the review type, and click **Run review**. Wait for each run to finish before starting the next. Check that the selected report is new.

| Review type | Expected evidence |
| --- | --- |
| Clean scan | Two new reports for staged and working files. Both have zero attempts, zero findings and exit code 0. |
| Circuit breaker | Three failed repair attempts, a final scan, manual review and exit code 1. Confirm remaining findings include paths, lines, rule IDs and hints. This is the expected outcome. |
| Self-healing | Three initial findings from Semgrep, Gitleaks and SonarQube. Watch for Ollama generation, unit testing and a rescan. Expect one to three attempts, passing tests, zero open findings, gate OK and exit code 0. |

For each scenario, inspect **Scan history** and **Report**. Click **Export JSON** and compare the downloaded JSON with the selected report. Verify the dummy credential stays redacted. Check browser console errors and failed requests. Confirm history search, finding expansion and report selection work at desktop and mobile widths.

## 4. Check repository selection with a disposable copy

After the clean demo, locate its new JSON report under `.exam/runs/clean.*/.git/exam-reviews/`. Use the enclosing `clean.*` Git repository as `SOURCE`. With no review running, stop only the dashboard you launched. If the server belongs to another session, ask before restarting it.

```sh
TARGET=$(mktemp -d "$PWD/.exam/video-repo.XXXXXX") &&
git clone --no-hardlinks "${SOURCE:?Set SOURCE to the clean demo repository}" "$TARGET" &&
python3 dashboard/server.py --repo "$TARGET"
```

Refresh the browser. Select the temporary repository and **Working files**. Verify the consent checkbox is required, then grant consent for this copy and run the review. Expect a new clean report with exit code 0. Confirm `git -C "$TARGET" status --short` is empty.

## 5. Leave the project ready to record

Stop the temporary repository server and relaunch `python3 dashboard/server.py` in a persistent terminal. Refresh Patchwork, clear the search, select the successful self-healing report and open **Findings**. Confirm **Podman · Ready** and repeat the service checks from step 1. Leave the dashboard, Podman machine and all three services running.

Report each check as passed, failed or skipped. Include the dashboard URL, fresh report paths, final service status and any action I need to take. Distinguish this browser run from the previous offline exam verification. I will record the walkthrough using [USAGE.md](USAGE.md) myself.
