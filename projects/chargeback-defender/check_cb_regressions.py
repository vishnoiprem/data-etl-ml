#!/usr/bin/env python3
"""Break the code on purpose, and check the tests notice.

Every defect that was found while building this project is listed
below. Each one is a real mistake that was made, found by running the
thing and reading the output, and fixed. The fix is in the source
code; the test is the guard.

This script puts each defect back, runs the suite, and checks that the
suite fails. A defect that the suite still passes is not guarded by
anything, and the guard has to be written before the project is
finished.

The rule that keeps this honest: a revert that changes no behaviour
passes the suite, and a test that asserts a figure appears *somewhere*
passes whatever the total says. Both are failures here, not passes.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# (label, file relative to the project root, old text, new text)
REVERTS: list[tuple[str, str, str, str]] = [
    (
        "the age limit on the evidence is never applied",
        "src/chargeback_defender/engine.py",
        "    if evidence.is_stale(today(), policy.evidence_max_age_days):\n"
        "        return False\n"
        "    return True",
        "    return True",
    ),
    (
        "the age limit is hardcoded instead of read from the policy",
        "src/chargeback_defender/engine.py",
        "    if evidence.is_stale(today(), policy.evidence_max_age_days):",
        "    if evidence.is_stale(today(), 365):",
    ),
    (
        "the reason for rejecting old evidence blames the wrong rule",
        "src/chargeback_defender/engine.py",
        "    age = evidence.age_in_days(today())\n"
        "    return (\n"
        "        f\"The {evidence.evidence_type.label.lower()} was collected on \"\n"
        "        f\"{evidence.collected_on.isoformat()}, {age} days ago, which is \"\n"
        "        f\"older than the {policy.evidence_max_age_days} day limit on the age \"\n"
        "        \"of evidence.\"\n"
        "    )",
        "    days_after_raised = (evidence.collected_on - dispute.raised_on).days\n"
        "    return (\n"
        "        f\"The {evidence.evidence_type.label.lower()} was collected \"\n"
        "        f\"{days_after_raised} days after the dispute was raised, outside \"\n"
        "        f\"the {policy.evidence_max_days_after_raised} day window.\"\n"
        "    )",
    ),
    (
        "evidence dated in the future counts as negative days old",
        "src/chargeback_defender/model.py",
        "        return max(0, (as_of - self.collected_on).days)",
        "        return (as_of - self.collected_on).days",
    ),
    (
        "the window after the dispute was raised is never applied",
        "src/chargeback_defender/engine.py",
        "    days_after_raised = (evidence.collected_on - dispute.raised_on).days\n"
        "    if days_after_raised > policy.evidence_max_days_after_raised:\n"
        "        return False",
        "    days_after_raised = (evidence.collected_on - dispute.raised_on).days\n"
        "    if False:\n"
        "        return False",
    ),
    (
        "the minimum quality is never applied",
        "src/chargeback_defender/engine.py",
        "    if evidence.quality.points < policy.minimum_quality.points:\n"
        "        return False",
        "    if False:\n"
        "        return False",
    ),
    (
        "evidence collected before the dispute still counts",
        "src/chargeback_defender/engine.py",
        "    if dispute.evidence_predates_dispute(evidence):\n"
        "        return False",
        "    if False:\n"
        "        return False",
    ),
    (
        "a dispute too small to defend is still fought",
        "src/chargeback_defender/engine.py",
        "    if dispute.amount < policy.min_amount_to_defend:",
        "    if False:",
    ),
    (
        "a dispute past its deadline is not expired",
        "src/chargeback_defender/engine.py",
        "    if dispute.deadline_passed:",
        "    if False:",
    ),
    (
        "the defence cost cap is a wall rather than a guideline",
        "src/chargeback_defender/engine.py",
        "        if expected_gain < dispute.defence_cost * policy.min_gain_multiple:",
        "        if True:",
    ),
    (
        "the expected gain is not weighted by the win rate",
        "src/chargeback_defender/engine.py",
        "    expected_gain = dispute.amount * dispute.win_rate",
        "    expected_gain = dispute.amount",
    ),
    (
        "a dispute the merchant rarely wins is still fought",
        "src/chargeback_defender/engine.py",
        "    if dispute.win_rate < policy.min_win_rate:",
        "    if False:",
    ),
    (
        "an incomplete pack is reported as ready to file",
        "src/chargeback_defender/engine.py",
        "    outcome = Outcome.FILE if evidence_complete else Outcome.GATHER_EVIDENCE",
        "    outcome = Outcome.FILE",
    ),
    (
        "the strength of the pack is not the sum of the accepted points",
        "src/chargeback_defender/engine.py",
        "    strength = sum(item.quality.points for item in accepted)",
        "    strength = len(accepted) * 3",
    ),
    (
        "evidence the reason code does not ask for is still counted",
        "src/chargeback_defender/engine.py",
        "        if item.evidence_type not in required:\n"
        "            continue",
        "        if False:\n"
        "            continue",
    ),
    (
        "the reason code does not decide what evidence is needed",
        "src/chargeback_defender/engine.py",
        "    required = required_evidence(dispute.reason_code)",
        "    required = (EvidenceType.ORDER_DETAILS,)",
    ),
    (
        "a pack can be filed while it is missing evidence",
        "src/chargeback_defender/engine.py",
        "    return assessment.outcome is Outcome.FILE and assessment.evidence_complete",
        "    return assessment.outcome is Outcome.FILE",
    ),
    (
        "the book is not ordered by what needs attention first",
        "src/chargeback_defender/report.py",
        "        order = {\n"
        "            Outcome.GATHER_EVIDENCE: 0,\n"
        "            Outcome.FILE: 0,\n"
        "            Outcome.ACCEPT_LOSS: 1,\n"
        "            Outcome.EXPIRED: 2,\n"
        "        }",
        "        order = {\n"
        "            Outcome.GATHER_EVIDENCE: 0,\n"
        "            Outcome.FILE: 0,\n"
        "            Outcome.ACCEPT_LOSS: 0,\n"
        "            Outcome.EXPIRED: 0,\n"
        "        }",
    ),
    (
        "the money still missing evidence is not totalled",
        "src/chargeback_defender/report.py",
        "    at_risk = sum(\n"
        "        a.dispute.amount\n"
        "        for a in assessments\n"
        "        if a.outcome is Outcome.GATHER_EVIDENCE\n"
        "    )",
        "    at_risk = 0.0",
    ),
    (
        "the urgent dispute is not marked in the book",
        "src/chargeback_defender/report.py",
        "            if policy is not None and assessment.is_urgent(policy):\n"
        "                days_text += \"!\"",
        "            if False:\n"
        "                days_text += \"!\"",
    ),
]


def run_suite(project: Path) -> tuple[bool, str]:
    """Run the test suite in the project. Returns (passed, output)."""
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider"],
        cwd=project,
        capture_output=True,
        text=True,
        timeout=300,
    )
    return completed.returncode == 0, completed.stdout + completed.stderr


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "chargeback-defender"
        shutil.copytree(
            ROOT,
            base,
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "*.pyc"),
        )

        print("baseline: suite passes")
        ok, output = run_suite(base)
        if not ok:
            print(output)
            print("  BROKEN       the suite does not pass before anything is broken")
            return 1

        caught = 0
        uncaught: list[str] = []

        for label, relpath, old, new in REVERTS:
            target = base / relpath
            original = target.read_text()
            if old not in original:
                uncaught.append(f"{label} (the code to break is not there)")
                print(f"  NOT GUARDED {label} (the code to break is not there)")
                continue

            target.write_text(original.replace(old, new, 1))
            ok, output = run_suite(base)
            target.write_text(original)

            if ok:
                uncaught.append(label)
                print(f"  NOT GUARDED {label} again")
            else:
                caught += 1
                print(f"  caught      {label} again")

        print()
        print(f"{caught} of {len(REVERTS)} defects are guarded by a test")

        if uncaught:
            print()
            print("these defects are not guarded by anything:")
            for label in uncaught:
                print(f"  - {label}")
            return 1

        print("every defect found while building this is guarded by a test")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
