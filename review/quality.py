"""Read one completed local SonarQube analysis; never fall back to older data."""
import json
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def read_quality(token, project_key, ce_task_id, timeout=180, fetch=None):
    def local_get(endpoint, params):
        url = "http://127.0.0.1:9000/api/" + endpoint + "?" + urlencode(params)
        request = Request(url, headers={"Authorization": "Bearer " + token})
        with urlopen(request, timeout=10) as response:
            return json.load(response)

    get = fetch or local_get
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        task = get("ce/task", {"id": ce_task_id})["task"]
        if task["id"] != ce_task_id or task["componentKey"] != project_key:
            raise ValueError("Sonar analysis identity mismatch")
        if task["status"] == "SUCCESS":
            break
        if task["status"] not in ("PENDING", "IN_PROGRESS"):
            raise ValueError("Sonar analysis failed")
        time.sleep(1)
    else:
        raise TimeoutError("Sonar analysis did not finish")
    analysis_id = task["analysisId"]
    issues = []
    page = 1
    while True:
        result = get("issues/search", {"componentKeys": project_key, "resolved": "false",
                                       "p": page, "ps": 100})
        for item in result["issues"]:
            issues.append({"rule": item["rule"], "path": item["component"].removeprefix(project_key + ":"),
                           "line": item.get("line"), "tool": "sonar",
                           "hint": {"python:S1481": "Remove the assignment by returning an empty lines array [].",
                                    "python:S3457": "Remove the unnecessary string formatting."}.get(
                                        item["rule"], "Review the local Sonar rule guidance.")})
        if len(issues) >= result["paging"]["total"]:
            break
        if not result["issues"]:
            raise ValueError("Incomplete Sonar issue list")
        page += 1
    gate = get("qualitygates/project_status", {"analysisId": analysis_id})["projectStatus"]
    conditions = [{k: condition[k] for k in ("metricKey", "actualValue", "comparator", "errorThreshold")
                   if k in condition} for condition in gate.get("conditions", [])
                  if condition.get("status") == "ERROR"]
    return {"issues": issues, "gate": gate["status"], "analysis_id": analysis_id,
            "failed_conditions": conditions}


if __name__ == "__main__":
    import os
    import sys

    print(json.dumps(read_quality(os.environ["SONAR_TOKEN"], *sys.argv[1:])))
