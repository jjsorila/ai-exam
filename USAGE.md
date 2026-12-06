# Use the AI exam project on your Mac

Complete [the Mac setup guide](MAC-SETUP.md) once, including the SonarQube token step. Start with steps 1–2 below. For your video, follow [Use the Patchwork dashboard](#use-the-patchwork-dashboard). For a Terminal-only review, skip to [step 3](#3-try-a-repair-on-the-bundled-example).

## 1. Open Terminal in the exam project folder

In Terminal, type `cd` followed by a space. Drag the cloned `ai-exam` folder from Finder into Terminal and press Return. Then run:

```sh
export REVIEW_ENGINE=podman
ls bin/review
```

You should see `bin/review`. Keep this Terminal window open and run the remaining commands here.

## 2. Check that the services are ready

```sh
sh bin/runtime podman check
```

If you see **Database, pinned SonarQube API and local model are available.**, the services are ready. Skip the restart instructions and choose the dashboard or Terminal workflow.

If you shut the project down after setup, run `podman machine list`. If the machine is stopped, run `podman machine start`. Then start the services:

```sh
sh bin/runtime podman up
```

Open the [SonarQube status page](http://127.0.0.1:9000/api/system/status) and refresh until the status is `UP`. Run the check again before continuing.

## Use the Patchwork dashboard

### A. Open the frontend

1. Run `python3 --version` in the same Terminal window. The dashboard requires Python 3.10 or newer on your Mac. It uses the Python standard library.
2. Start the dashboard from the `ai-exam` folder.

   ```sh
   python3 dashboard/server.py
   ```

3. Leave Terminal open. When it prints `Open http://127.0.0.1:8765`, open [Patchwork](http://127.0.0.1:8765) in your browser.
4. Wait for **Podman · Ready** in the top bar. If it says **Unavailable**, repeat step 2 in another Terminal window from the same folder.

### B. Record a self-healing review

1. Click **New review**. Set **Repository** to **Inventory demo** and **Review type** to **Self-healing**.
2. Click **Run review**. Each demo uses a fresh copy of the sample project.
3. Watch the progress message as the scanners run, Ollama proposes a repair, and the project tests and rescans it. The previous report stays visible until the new one is ready.
4. When the new report opens, look for **Review passed**, **3 initial findings**, **0 open findings**, and exit code **0**.
5. Under **Findings**, click each row to show the suggested fix. Open **Scan history** to show the unit test outcome and how the findings changed between scans.
6. Open **Report** to see the full JSON. Click **Export JSON** to download the selected report.

### C. Show the other exam outcomes

Click **New review** again, keep **Inventory demo** selected, choose a review type, and click **Run review**.

| Review type | Expected result |
| --- | --- |
| **Circuit breaker** | The demo deliberately fails unit tests. After three attempts, **Manual review needed** and exit code **1** show that the retry limit worked. |
| **Clean scan** | Two reports appear, one for staged changes and one for working files. Both should show zero repair attempts and exit code **0**. |

Click any entry in **Review history** to revisit it. Entries marked **Saved example** come from the bundled Windows reports. Choose a timestamped entry to show a run from your Mac.

### D. Review your own repository (optional)

1. Wait for any active review to finish. In the dashboard Terminal, press **Control+C** to stop the server.
2. Follow [step 4](#4-choose-the-repository-you-want-to-review) below to set `TARGET` and confirm the folder. Stay in the same Terminal window.
3. Restart the dashboard with the repository enabled.

   ```sh
   python3 dashboard/server.py --repo "$TARGET"
   ```

4. Refresh [Patchwork](http://127.0.0.1:8765), click **New review**, and select your repository by name.
5. Choose **Working files**, **Staged files**, or **Latest commit**. This selects which version to scan. Validated repairs can edit your working files in all three modes.
6. Check **Allow validated repairs to edit my working files**, then click **Run review**. Inspect the findings and use the Git commands in step 6 below before committing.

### E. Stop the dashboard

When the review finishes, press **Control+C** in the Terminal running the dashboard. PostgreSQL, SonarQube, and Ollama stay running. To reopen the dashboard, repeat section A or use the launch command in section D.

## 3. Try a repair on the bundled example

```sh
sh bin/acceptance podman heal
```

Wait for **heal passed**. The project has scanned the sample, used Ollama to repair it, tested the change, and scanned it again. You can finish here if you only wanted a demonstration.

## 4. Choose the repository you want to review

For your first review, choose a local Python Git repository with tests that run with Python’s `unittest`. The reviewer can edit files when it finds a problem.

Type `TARGET=` in Terminal, **without a space after the equals sign**. Drag the folder containing the code you want to review from Finder into Terminal and press Return. Check which repository you selected:

```sh
git -C "$TARGET" rev-parse --show-toplevel
git -C "$TARGET" status --short
```

The first command should print the folder you intended. The second lists existing changes so you can recognize them after the review. Empty output means the working tree is clean.

## 5. Review the current files

```sh
sh bin/review --repo "$TARGET" --source working
echo "Review exit code: $?"
```

Run both lines together so the second line shows the result of the review.

| Exit code | What to do |
| --- | --- |
| 0 | The final scan passed. Go to step 6 to see whether a repair was made. |
| 1 | The run needs manual review. Read the report in step 6 for the remaining findings. |
| 2 | The review could not finish. Read the error in Terminal and recheck the services in step 2. |

## 6. Read the report and inspect any edits

Find the line beginning with `Report:` in Terminal. Copy the full path after it. In Finder, press **Command–Shift–G**, paste the path, and press Return to select the JSON report. Open it with TextEdit to read the findings and final verdict.

Return to Terminal to see the current changes in your repository:

```sh
git -C "$TARGET" status --short
git -C "$TARGET" diff
```

The diff includes any unstaged edits you had before the review. If it opens in a scrolling view, press `q` to return to Terminal. Inspect the edits before deciding what to commit. You can also browse the scan in the [SonarQube dashboard](http://localhost:9000).

## Optional — Run a review after each commit

For manual reviews, repeat steps 4–6. If you prefer a review to start automatically after each commit in the selected repository, run this once:

```sh
sh bin/install-hook "$TARGET"
```

Any repair appears in your working files after the commit. Inspect it using the commands in step 6.
