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
        "spend is counted as value",
        "src/hire_assessment/model.py",
        "        return self.revenue_uplift + self.cost_removed",
        "        return self.revenue_uplift + self.cost_removed + self.budget_owned",
    ),
    (
        "a product somebody merely used is counted as their own work",
        "src/hire_assessment/model.py",
        "        return self.kind in (EvidenceKind.BUILT, EvidenceKind.OWNED)",
        "        return True",
    ),
    (
        "the users of somebody else's product are credited to the candidate",
        "src/hire_assessment/model.py",
        "        own = [e for e in self.evidence if e.is_real]\n"
        "        if not own:\n"
        "            return 0\n"
        "        return max(e.users for e in own)",
        "        if not self.evidence:\n"
        "            return 0\n"
        "        return max(e.users for e in self.evidence)",
    ),
    (
        "the budget is summed rather than being the largest one",
        "src/hire_assessment/model.py",
        "        return max(e.budget_owned for e in self.evidence)",
        "        return sum((e.budget_owned for e in self.evidence), Decimal(\"0\"))",
    ),
    (
        "the things shipped include things the candidate merely used",
        "src/hire_assessment/model.py",
        "        return sum(1 for e in self.evidence if e.shipped and e.is_real)",
        "        return sum(1 for e in self.evidence if e.shipped)",
    ),
    (
        "owning a mistake scores nothing",
        "src/hire_assessment/model.py",
        "        if self.owned_a_mistake:\n            score += 30.0",
        "        if False:\n            score += 30.0",
    ),
    (
        "having had something fail scores nothing",
        "src/hire_assessment/model.py",
        "        if self.has_fired:\n            score += 30.0",
        "        if False:\n            score += 30.0",
    ),
    (
        "the verdict uses whether any bar was missed rather than the weakest",
        "src/hire_assessment/engine.py",
        "    if result.missed:\n        return \"not ready\"",
        "    if len(result.missed) > 1:\n        return \"not ready\"",
    ),
    (
        "the verdict averages the bars rather than taking the weakest",
        "src/hire_assessment/engine.py",
        "    if all(b.is_clear for b in result.bars):\n        return \"strong hire\"",
        "    if sum(b.multiple for b in result.bars) / len(result.bars) >= 2.0:\n"
        "        return \"strong hire\"",
    ),
    (
        "the count bars are held to the money margin",
        "src/hire_assessment/engine.py",
        "    \"things shipped\": 1.5,",
        "    \"things shipped\": 2.5,",
    ),
    (
        "the team bar is held to the money margin",
        "src/hire_assessment/engine.py",
        "    \"team led\": 1.5,",
        "    \"team led\": 2.5,",
    ),
    (
        "one margin fits every kind of bar",
        "src/hire_assessment/engine.py",
        "        return MARGINS.get(self.name, DEFAULT_MARGIN)",
        "        return DEFAULT_MARGIN",
    ),
    (
        "a missed bar is reported as cleared",
        "src/hire_assessment/engine.py",
        "        met=have >= need,",
        "        met=True,",
    ),
    (
        "the gap can close on somebody else's work",
        "src/hire_assessment/engine.py",
        "    own = [e for e in candidate.evidence if e.is_real]\n\n"
        "    if bar.name == \"money moved\":",
        "    own = list(candidate.evidence)\n\n"
        "    if bar.name == \"money moved\":",
    ),
    (
        "a gap closes from any scale at all",
        "src/hire_assessment/engine.py",
        "        return any(e.budget_owned >= role.budget_required / 2 for e in own)",
        "        return any(e.budget_owned > 0 for e in own)",
    ),
    (
        "the gap closes on the wrong candidate's evidence",
        "src/hire_assessment/engine.py",
        "        return any(e.shipped for e in own)",
        "        return True",
    ),
    (
        "the bystander's evidence is not reported",
        "src/hire_assessment/engine.py",
        "    if bystander:",
        "    if False:",
    ),
    (
        "thin judgement is not said out loud",
        "src/hire_assessment/engine.py",
        "    if candidate.judgement_score < 60:",
        "    if False:",
    ),
    (
        "the plan keeps only the first item of each phase",
        "src/hire_assessment/engine.py",
        "    return [\n"
        "        (\"Days 1-30\", _phase(first)),\n"
        "        (\"Days 31-60\", _phase(second)),\n"
        "        (\"Days 61-90\", _phase(third)),\n"
        "    ]",
        "    return [\n"
        "        (\"Days 1-30\", first[0]),\n"
        "        (\"Days 31-60\", second[0]),\n"
        "        (\"Days 61-90\", third[0]),\n"
        "    ]",
    ),
    (
        "the money has a space after the dollar sign",
        "src/hire_assessment/report.py",
        "    return f\"${amount:,.0f}\"",
        "    return f\"$   {amount:,.0f}\"",
    ),
    (
        "the label column is too narrow",
        "src/hire_assessment/report.py",
        "            f\"    {mark}  {_cell(bar.name, 16)}{_cell(bar.actual, 22)}\"\n"
        "            f\"{_cell(bar.label, 14)}\"",
        "            f\"    {mark}  {_cell(bar.name, 16)}{_cell(bar.actual, 22)}\"\n"
        "            f\"{_cell(bar.label, 8)}\"",
    ),
    (
        "the strongest is quoted as a raw number rather than as a multiple",
        "src/hire_assessment/engine.py",
        "    return f\"{best.name}, at {best.multiple:.0f} times the bar ({best.actual})\"",
        "    return f\"{best.name}, {best.actual} against a bar of {best.required}\"",
    ),
    (
        "a candidate who is not ready is given a plan for the job",
        "src/hire_assessment/report.py",
        "    if a.verdict == \"not ready\":\n"
        "        lines.append(f\"  WHAT WOULD HAVE TO HAPPEN FIRST  -  {a.candidate.name}\")\n"
        "    else:\n"
        "        lines.append(f\"  THE FIRST NINETY DAYS  -  {a.candidate.name}\")",
        "    lines.append(f\"  THE FIRST NINETY DAYS  -  {a.candidate.name}\")",
    ),
    (
        "the plan does not warn that it is not a plan",
        "src/hire_assessment/report.py",
        "    if a.verdict == \"not ready\":\n"
        "        lines.append(\n"
        "            \"  This is not a plan for the job. It is what would have to be\"\n"
        "        )\n"
        "        lines.append(\n"
        "            \"  true first if the role were to be given to them anyway.\"\n"
        "        )\n"
        "        lines.append(\"\")",
        "    if False:\n        lines.append(\"\")",
    ),
    (
        "the gap is said to be closeable whatever the scale",
        "src/hire_assessment/report.py",
        "    if a.could_close:\n"
        "        return (\n"
        "            \"The gap is in something they have done at a scale close to \"\n"
        "            \"this, so it is the kind of gap that closes with the right \"\n"
        "            \"remit.\"\n"
        "        )",
        "    if True:\n"
        "        return (\n"
        "            \"The gap is in something they have done at a scale close to \"\n"
        "            \"this, so it is the kind of gap that closes with the right \"\n"
        "            \"remit.\"\n"
        "        )",
    ),
    (
        "the items in a phase are run together with commas",
        "src/hire_assessment/engine.py",
        "    return \"; \".join(items)",
        "    return \", and \".join([\", \".join(items[:-1]), items[-1]])",
    ),
]


def run_suite(root: Path) -> tuple[bool, str]:
    """Run the tests in a copy of the project."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0, result.stdout + result.stderr


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "hire"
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
