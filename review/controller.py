"""Drive local adapters. Scanner or transport exceptions propagate as incomplete runs."""
from dataclasses import dataclass


@dataclass
class Assessment:
    findings: list
    gate: str

    @property
    def clean(self):
        return not self.findings and self.gate == "OK"

    def decision(self, attempts):
        if self.clean:
            return "clean"
        if attempts >= 3 or not self.findings or any(f["tool"] == "trivy" for f in self.findings):
            return "manual"
        return "repair"


def run_review(scan, repair, deliver):
    """repair returns (accepted, redacted_diagnostic); rejected edits are discarded."""
    attempts = 0
    retry_context = []
    current = scan()
    while current.decision(attempts) == "repair":
        attempts += 1
        accepted, diagnostic = repair(current.findings, tuple(retry_context))
        if accepted:
            current = scan()
        else:
            retry_context.append(diagnostic)
            if attempts == 3:
                current = scan()
    clean = current.clean and deliver()
    return (0 if clean else 1), {
        "title": "Clean Lab Submission Report" if clean else "Cadet Manual Review",
        "attempts": attempts, "findings": current.findings, "quality_gate": current.gate,
        "retry_context": retry_context,
    }
