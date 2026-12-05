# Use the AI exam project on your Mac

Complete [the Mac setup guide](MAC-SETUP.md) once, including the SonarQube token step. Then use this guide whenever you want to run a review. If you just want to see the project work, follow steps 1–3. To review your own code, continue through step 6.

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

When you see **Database, pinned SonarQube API and local model are available.**, go to step 3.

If you shut the project down after setup, run `podman machine list`. If the machine is stopped, run `podman machine start`. Then start the services:

```sh
sh bin/runtime podman up
```

Open the [SonarQube status page](http://127.0.0.1:9000/api/system/status) and refresh until the status is `UP`. Run the check again before continuing.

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
