"""Break each defect on purpose and check the tests notice.

A passing test suite does not prove the tool works. A test that
cannot fail on the broken code is not guarding anything. So every
defect found while building this is listed here, put back into the
source one at a time, and the suite is run: if the suite still
passes, the defect is not guarded and the guard has to be written
before the project is finished.

The cure for an unguarded defect is always to find out *why* -- the
fixture did not isolate the rule -- and fix the fixture. Never to
weaken the assertion.

Run it with: python3 check_tn_regressions.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "terms"


def block(*lines: str) -> str:
    """A block of source, written as separate lines.

    Writing the defect text as one long string makes the checker
    unreadable and the lines too long for the linter. So the text is
    written as it appears in the source, one line at a time.
    """
    return "\n".join(lines) + "\n"

#: The defects, each one a thing that was wrong at some point and a
#: thing the suite must now catch if it comes back.
DEFECTS = [
    (
        "the credit rate is not annualised",
        "engine.py",
        "return terms.discount_rate * (DAYS_IN_YEAR / max(1, terms.extra_days))",
        "return terms.discount_rate * max(1, terms.extra_days)",
    ),
    (
        "a silent supplier is charged a made-up rate",
        "engine.py",
        "    if not terms.has_discount:\n        return 0.0\n    return terms.discount_rate",
        "    if not terms.has_discount:\n        return 0.5\n    return terms.discount_rate",
    ),
    (
        "the value of the terms ignores the business's own cycle",
        "engine.py",
        "        extra = terms.net_days - policy.standard_net_days",
        "        extra = terms.net_days",
    ),
    (
        "the value of the terms ignores the spend",
        "engine.py",
        block(
            "    if not terms.has_discount:",
            "        # There is only one option: pay at the net date and hold the",
            "        # cash. The credit is worth what the business earns on it.",
            "        extra = terms.net_days - policy.standard_net_days",
            "        return spend * cost_of_money * (extra / DAYS_IN_YEAR)",
        ),
        block(
            "    if not terms.has_discount:",
            "        # There is only one option: pay at the net date and hold the",
            "        # cash. The credit is worth what the business earns on it.",
            "        extra = terms.net_days - policy.standard_net_days",
            "        return cost_of_money * (extra / DAYS_IN_YEAR)",
        ),
    ),
    (
        "taking a discount is not charged for the cash it costs",
        "engine.py",
        block(
            "    take = (",
            "        spend * terms.discount_rate",
            "        - spend * cost_of_money * (terms.extra_days / DAYS_IN_YEAR)",
            "        + wait",
            "    )",
        ),
        "    take = spend * terms.discount_rate + wait\n",
    ),
    (
        "waiting and taking are added together instead of chosen between",
        "engine.py",
        "    return max(wait, take)",
        "    return wait + take",
    ),
    (
        "the business always waits, so a discount is never captured",
        "engine.py",
        "    return max(wait, take)",
        "    return wait",
    ),
    (
        "the business always takes, so a bad discount is captured",
        "engine.py",
        "    return max(wait, take)",
        "    return take",
    ),
    (
        "the saving is not the difference between the two values",
        "engine.py",
        block(
            "    current = annual_value_of_terms(supplier.terms, supplier.spend,"
            " cost_of_money, policy)",
            "    wanted = annual_value_of_terms(target.as_terms, supplier.spend,"
            " cost_of_money, policy)",
            "    return wanted - current",
        ),
        block(
            "    current = annual_value_of_terms(supplier.terms, supplier.spend,"
            " cost_of_money, policy)",
            "    wanted = annual_value_of_terms(target.as_terms, supplier.spend,"
            " cost_of_money, policy)",
            "    return wanted",
        ),
    ),
    (
        "the cost of money ignores the cash the business holds",
        "engine.py",
        block(
            "    if funding.available_cash > 0 and funding.cash_yield > 0:",
            "        return funding.cash_yield",
            "    return funding.borrowing_rate",
        ),
        "    return funding.borrowing_rate\n",
    ),
    (
        "the threshold is not the business's policy",
        "engine.py",
        "    if result.annual_saving < policy.min_saving_to_negotiate:\n"
        "        result.outcome = Outcome.ACCEPT\n"
        "        result.reason = (\n"
        "            f\"Negotiating would be worth {result.annual_saving:,.2f} a year, \"",
        "    if result.annual_saving < 1e9:\n"
        "        result.outcome = Outcome.ACCEPT\n"
        "        result.reason = (\n"
        "            f\"Negotiating would be worth {result.annual_saving:,.2f} a year, \"",
    ),
    (
        "a saving worth less than the threshold is still worth calling about",
        "engine.py",
        "    if result.annual_saving < policy.min_saving_to_negotiate:\n"
        "        result.outcome = Outcome.ACCEPT\n"
        "        result.reason = (\n"
        "            f\"Negotiating would be worth {result.annual_saving:,.2f} a year, \"",
        "    if False:\n"
        "        result.outcome = Outcome.ACCEPT\n"
        "        result.reason = (\n"
        "            f\"Negotiating would be worth {result.annual_saving:,.2f} a year, \"",
    ),
    (
        "the threshold does not apply to terms worse than the business's cycle",
        "engine.py",
        "        if result.annual_saving < policy.min_saving_to_negotiate:\n"
        "            result.outcome = Outcome.ACCEPT\n"
        "            result.reason = (\n"
        "                f\"These terms are worth {result.annual_value:,.2f} a year to \"",
        "        if False:\n"
        "            result.outcome = Outcome.ACCEPT\n"
        "            result.reason = (\n"
        "                f\"These terms are worth {result.annual_value:,.2f} a year to \"",
    ),
    (
        "terms worse than the business's cycle are not noticed",
        "engine.py",
        "    if result.annual_value < 0:",
        "    if result.annual_value < -1e9:",
    ),
    (
        "a supplier that cannot be improved is not worth replacing",
        "engine.py",
        "        if result.target_value <= 0:\n            result.outcome = Outcome.REPLACE",
        "        if result.target_value <= -1e9:\n            result.outcome = Outcome.REPLACE",
    ),
    (
        "a target with no discount still gets a recommendation",
        "engine.py",
        "    if not target.as_terms.has_discount:\n        result.outcome = Outcome.NOTHING_TO_DO",
        "    if False:\n        result.outcome = Outcome.NOTHING_TO_DO",
    ),
    (
        "the plan does not order the calls by money",
        "model.py",
        "            key=lambda n: n.annual_saving,\n            reverse=True,",
        "            key=lambda n: n.supplier.supplier_name,\n            reverse=False,",
    ),
    (
        "the plan does not total the savings",
        "model.py",
        "        return sum(n.annual_saving for n in self.worth_negotiating)",
        "        return 0.0",
    ),
    (
        "the report prints a credit rate for a supplier who states nothing",
        "report.py",
        "    if negotiation.credit_rate > 0:",
        "    if True:",
    ),
    (
        "the report prints a saving that is not there",
        "report.py",
        "    if negotiation.annual_saving > 0:",
        "    if True:",
    ),
    (
        "the report hides the calls when there are some",
        "report.py",
        "    if worth:\n        lines.append(\"  WHO TO CALL FIRST\")",
        "    if False:\n        lines.append(\"  WHO TO CALL FIRST\")",
    ),
    (
        "the report does not explain what the worth column means",
        "report.py",
        "    lines.append(\"    measured against the cycle it would pay on anyway. Zero means\")",
        "    lines.append(\"    a number.\")",
    ),
]


def run_tests(root: Path) -> bool:
    """Run the suite in the copy at `root`. True if it passed."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-x", "-q"],
        cwd=root,
        capture_output=True,
        text=True,
        env={"PYTHONPATH": str(root / "src"), "PATH": "/usr/bin:/bin:/usr/local/bin"},
    )
    return result.returncode == 0


def apply_defect(source: str, old: str, new: str) -> str:
    """The source with the defect put back in."""
    if old not in source:
        raise AssertionError(f"the defect text is not in the source:\n{old!r}")
    return source.replace(old, new, 1)


def main() -> int:
    """Break each defect and check the suite notices."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "project"
        shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))

        if not run_tests(work):
            print("FAIL: the suite does not pass on the clean source.")
            return 1
        print("The suite passes on the clean source.")

        failures: list[str] = []
        for name, filename, old, new in DEFECTS:
            target = work / "src" / "terms" / filename
            original = target.read_text()
            target.write_text(apply_defect(original, old, new))
            passed = run_tests(work)
            target.write_text(original)
            if passed:
                failures.append(name)
                print(f"  NOT GUARDED  {name}")
            else:
                print(f"  guarded      {name}")

        print()
        if failures:
            print(f"FAIL: {len(failures)} of {len(DEFECTS)} defects are not guarded:")
            for name in failures:
                print(f"  - {name}")
            print()
            print("The cure is to find out why the fixture did not isolate the")
            print("rule, and fix the fixture. Never to weaken the assertion.")
            return 1
        print(f"All {len(DEFECTS)} defects are guarded by a test.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
