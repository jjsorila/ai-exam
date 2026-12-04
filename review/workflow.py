"""Trusted container-side steps; the shell only dispatches local engine operations."""
import json
import os
import re
import shutil
import sys
from delivery import publish
from pathlib import Path

from controller import Assessment
from repair import apply, propose, windows

work = Path("/run-data")
snapshot = work / "snapshot"
candidate = work / "candidate"
baseline = work / "baseline"
report = work / "report.json"
destination = Path("/destination")


def load(name):
    return json.loads((work / name).read_bytes())


def save(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2) + "\n")
    tmp.replace(path)


def action(command):
    if command == "init":
        shutil.copytree(snapshot, baseline)
        save(report, {"title": "Review in progress", "revision": os.environ["EXAM_REVISION"],
                      "attempts": 0, "scans": [], "retry_context": [], "validation": []})
        return
    state = load("report.json")
    if command == "assess":
        q = load("quality.json")
        result = Assessment(load("security.json") + q["issues"], q["gate"])
        state.update(findings=result.findings, quality_gate=q["gate"],
                     failed_gate_conditions=q.get("failed_conditions", []))
        state["scans"].append({"analysis_id": q["analysis_id"], "gate": q["gate"],
                               "findings": result.findings})
        decision = result.decision(state["attempts"])
        if decision == "repair" and not windows(snapshot, result.findings):
            decision = "manual"
        print(decision)
    elif command == "repair":
        state["attempts"] += 1
        save(report, state)
        shutil.copytree(snapshot, candidate)
        slots = windows(snapshot, state["findings"])
        try:
            patch = propose(slots, state["retry_context"])
            apply(candidate, slots, patch)
        except (KeyError, IndexError, ValueError, TypeError) as error:
            reason = str(error)
            if reason not in {"expected edits", "invalid slot", "invalid replacement lines",
                              "source window changed", "redacted assignment must keep its name"}:
                reason = "expected valid JSON edits for the listed slots"
            state["retry_context"].append("Patch validation failed: " + reason)
            state["validation"].append("Malformed patch discarded")
            shutil.rmtree(candidate)
            save(report, state)
            return 1
    elif command == "accept":
        state["validation"].append("Unit tests passed")
        snapshot.rename(work / "previous")
        candidate.rename(snapshot)
        shutil.rmtree(work / "previous")
    elif command == "reject":
        # Keep only known unittest diagnostic prefixes; arbitrary test stdout may include secrets.
        diagnostic = "Local unit tests failed."
        log = (work / "test-output").read_text(errors="replace")
        for line in log.splitlines():
            name_error = re.fullmatch(r"NameError: name '([A-Za-z_]\w{0,32})' is not defined", line)
            if name_error:
                diagnostic = "NameError: replacement used an undefined variable. Keep the original expressions."
                break
            if line.startswith("UnboundLocalError:"):
                diagnostic = "UnboundLocalError: remove an unused assignment with lines=[], not a Python del statement."
                break
            if line.startswith(("sqlite3.", "TypeError:", "AttributeError:", "ImportError:")):
                diagnostic = (line if re.fullmatch(
                    r"sqlite3\.ProgrammingError: Incorrect number of bindings supplied\. "
                    r"The current statement uses \d{1,3}, and there are \d{1,3} supplied\.", line)
                    else line.split(":")[0] + ": invalid replacement during project tests")
                break
            if line.startswith(("AssertionError:", "SyntaxError:", "IndentationError:")):
                numeric = re.fullmatch(r"AssertionError: -?\d{1,4} != -?\d{1,4}", line)
                diagnostic = line if numeric else line.split(":")[0] + ": [details redacted]"
                break
        state["retry_context"].append(diagnostic)
        state["validation"].append("Candidate discarded after failed unit tests")
        shutil.rmtree(candidate)
    elif command == "finish":
        clean = sys.argv[2] == "clean"
        if "Unit tests passed" in state["validation"]:
            conflict = publish(baseline, snapshot, destination)
            if conflict:
                clean = False
                state["delivery"] = "Working file changed or unavailable: " + conflict
                pending = work / "pending"
                for source in snapshot.rglob("*"):
                    name = source.relative_to(snapshot)
                    if source.is_file() and source.read_bytes() != (baseline / name).read_bytes():
                        (pending / name).parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(source, pending / name)
        state["title"] = "Clean Lab Submission Report" if clean else "Cadet Manual Review"
        state["exit_code"] = 0 if clean else 1
        save(report, state)
        return state["exit_code"]
    save(report, state)


def main(command):
    try:
        return action(command)
    except (OSError, ValueError, KeyError, TypeError, IndexError, shutil.Error):
        print(f"Review incomplete during {command}.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
