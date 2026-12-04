"""Normalize local scanner reports without copying snippets or secret values."""
import json
import sys
from pathlib import Path


def finding(tool, rule, path, line, hint):
    return dict(tool=tool, rule=rule, path=path.removeprefix("/src/"),
                line=line, hint=hint)


def dependency_line(result, vuln, source):
    for package in result.get("Packages") or []:
        if (package.get("Name"), package.get("Version")) == (vuln.get("PkgName"), vuln.get("InstalledVersion")):
            for location in package.get("Locations") or []:
                if location.get("StartLine"):
                    return location["StartLine"]
    if source and (name := vuln.get("PkgName")):
        path = (source / result["Target"].removeprefix("/src/")).resolve()
        if source.resolve() in path.parents and path.is_file() and path.stat().st_size <= 8_000_000:
            matches = [n for n, line in enumerate(path.read_text(errors="replace").splitlines(), 1)
                       if name in line and vuln.get("InstalledVersion", "") in line]
            if len(matches) == 1:
                return matches[0]
    return None


def read_security(directory, source=None):
    def load(name):
        return json.loads((directory / (name + ".json")).read_bytes())

    sast = load("semgrep")
    if sast["errors"]:
        raise ValueError("incomplete Semgrep analysis")
    output = [finding("semgrep", row["check_id"], row["path"], row["start"]["line"],
                      "Use bound parameters for the query.")
              for row in sast["results"]]
    for row in load("gitleaks"):
        item = finding("gitleaks", row["RuleID"], row["File"], row["StartLine"],
                       "Load the credential from local configuration.")
        item["end_line"] = row.get("EndLine", row["StartLine"])
        output.append(item)
    report = load("trivy")
    if report.get("SchemaVersion") != 2 or not report.get("ArtifactName"):
        raise ValueError("invalid Trivy report")
    for result in report.get("Results", []):
        for vuln in result.get("Vulnerabilities", []):
            output.append(finding("trivy", vuln["VulnerabilityID"], result["Target"],
                                  dependency_line(result, vuln, source),
                                  "Review the affected dependency and available offline fixes."))
        for item in result.get("Misconfigurations", []):
            if item.get("Status") == "FAIL":
                output.append(finding("trivy", item["ID"], result["Target"],
                                      item.get("CauseMetadata", {}).get("StartLine"),
                                      "Review the flagged configuration setting."))
    return output


if __name__ == "__main__":
    try:
        print(json.dumps(read_security(Path(sys.argv[1]), Path("/src"))))
    except (OSError, ValueError, KeyError, TypeError):
        sys.exit("Invalid scanner report; review incomplete.")
