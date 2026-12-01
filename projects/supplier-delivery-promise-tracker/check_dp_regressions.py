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

Run it with: python3 check_dp_regressions.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "deliv"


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
        "the late days are priced on the days past the due date",
        "engine.py",
        block(
            "    for d in delivered:",
            "        days = d.days_late",
            "        if days <= 0:",
            "            continue",
            "        total += d.amount * rate * (days / DAYS_IN_YEAR)",
        ),
        block(
            "    for d in delivered:",
            "        days = d.cash_held_over",
            "        if days <= 0:",
            "            continue",
            "        total += d.amount * rate * (days / DAYS_IN_YEAR)",
        ),
    ),
    (
        "the insurance stock is sized on the average of the late deliveries",
        "engine.py",
        "    days_to_cover = worst_days_late(delivered)",
        "    days_to_cover = average_days_late(delivered)",
    ),
    (
        "a stoppage is not priced at all",
        "engine.py",
        "    return sum(1 for d in delivered if d.caused_stockout) * funding.stoppage_cost",
        "    return 0.0",
    ),
    (
        "the stoppages are not part of the annual cost",
        "model.py",
        "        return self.stoppage_loss + self.late_cost + self.insurance_cost",
        "        return self.late_cost + self.insurance_cost",
    ),
    (
        "a supplier that stopped the works is not ranked first",
        "model.py",
        "            key=lambda s: (s.stockouts > 0, s.annual_cost),",
        "            key=lambda s: (s.annual_cost,),",
    ),
    (
        "a supplier below the bar is put on the list of worth fixing",
        "model.py",
        block(
            "                if s.outcome in (Outcome.FIX, Outcome.REPLACE)",
            "                and s.annual_cost >= MIN_ANNUAL_COST_TO_ACT",
        ),
        "                if s.outcome in (Outcome.FIX, Outcome.REPLACE)\n",
    ),
    (
        "the verdict depends on what the supplier costs",
        "engine.py",
        block(
            "    if on_time_value >= ON_TIME_RATE_FOR_WATCH:",
            "        return Outcome.RELIABLE",
            "",
            "    if on_time_value >= ON_TIME_RATE_FOR_FIX:",
            "        return Outcome.WATCH",
            "",
            "    return Outcome.FIX",
        ),
        block(
            "    if on_time_value >= ON_TIME_RATE_FOR_WATCH and annual_cost >= 500.0:",
            "        return Outcome.RELIABLE",
            "",
            "    if on_time_value >= ON_TIME_RATE_FOR_FIX and annual_cost >= 500.0:",
            "        return Outcome.WATCH",
            "",
            "    return Outcome.FIX",
        ),
    ),
    (
        "a stoppage does not make the verdict replace",
        "engine.py",
        block(
            "    if stockouts > 0:",
            "        # A delivery that stopped the business is a delivery that cost",
            "        # more than the arithmetic can see, and there is no way to",
            "        # talk a supplier out of causing one.",
            "        return Outcome.REPLACE",
        ),
        "    pass\n",
    ),
    (
        "a pending delivery is counted as late",
        "engine.py",
        block(
            "    arrived = [d for d in delivered if d.is_delivered]",
            "    if not arrived:",
            "        return 0.0",
            "    on_time = sum(1 for d in arrived if d.is_on_time)",
            "    return on_time / len(arrived)",
        ),
        block(
            "    if not delivered:",
            "        return 0.0",
            "    on_time = sum(1 for d in delivered if d.is_on_time)",
            "    return on_time / len(delivered)",
        ),
    ),
    (
        "the money paid for and not received is a cost, not a tie-up",
        "engine.py",
        block(
            "    paid_for_nothing = sum(",
            "        d.amount for s in suppliers for d in s.delivered if d.days_late > 0",
            "    )",
        ),
        block(
            "    paid_for_nothing = sum(",
            "        d.amount * (d.cash_held_over / DAYS_IN_YEAR) * cost_of_money_for(funding)",
            "        for s in suppliers",
            "        for d in s.delivered",
            "    )",
        ),
    ),
    (
        "the record supports less than the requirement",
        "engine.py",
        "    reliable = max(supplier.required_lead_days, int(round(actual)))",
        "    reliable = int(round(actual))",
    ),
    (
        "the report does not show the stoppages",
        "report.py",
        block(
            "    lines.append(",
            '        f"  The stoppages, what they cost          "',
            '        f"{_money(_stoppage_loss(plan)):>12}"',
            "    )",
        ),
        "    pass\n",
    ),
    (
        "the report does not say which suppliers are not worth it yet",
        "report.py",
        block(
            "    if passed_over:",
            '        lines.append("  NOT WORTH A CONVERSATION YET")',
        ),
        "    if False:\n        pass\n",
    ),
    (
        "the report does not rank the table",
        "report.py",
        "    for service in _ranked(plan):",
        "    for service in plan.services:",
    ),
    (
        "the report does not say what worth a year means",
        "report.py",
        '    lines.append("    and the insurance stock the business carries to cover them.")',
        '    lines.append("    A number.")',
    ),
    (
        "the single supplier report does not show the stoppage cost",
        "report.py",
        block(
            "    lines.append(",
            '        f"  What the stoppages cost                  '
            '{_money(service.stoppage_loss):>12}"',
            "    )",
        ),
        "    pass\n",
    ),
    (
        "the single supplier report does not show the insurance stock",
        "report.py",
        block(
            "    lines.append(",
            '        f"  The extra stock carried as insurance      '
            '{_money(service.insurance_stock):>12}"',
            "    )",
        ),
        "    pass\n",
    ),
    (
        "the report does not say when a stoppage has not been priced",
        "engine.py",
        block(
            "        + (",
            '            f", of which {stoppage_loss:,.2f} is the stoppages themselves. "',
            '            f"There is nothing to negotiate."',
            "            if stoppage_loss > 0",
            '            else ". The business has not said what a stoppage costs, so the "',
            '            "stoppages are not priced. There is nothing to negotiate."',
            "        )",
        ),
        block(
            "        + (",
            '            f", of which {stoppage_loss:,.2f} is the stoppages themselves. "',
            '            f"There is nothing to negotiate."',
            "        )",
        ),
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
        shutil.copytree(
            ROOT,
            work,
            ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".ruff_cache"),
        )

        if not run_tests(work):
            print("FAIL: the suite does not pass on the clean source.")
            return 1
        print("The suite passes on the clean source.")

        failures: list[str] = []
        for name, filename, old, new in DEFECTS:
            target = work / "src" / "deliv" / filename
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
