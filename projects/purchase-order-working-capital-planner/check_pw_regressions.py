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

Run it with: python3 check_pw_regressions.py
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "purch"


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
        "the purchase comes round as many times as the horizon allows",
        "model.py",
        block(
            "        out: list[Occurrence] = []",
            "        for index in range(self.recurrence.times_per_year):",
            "            day = first + timedelta(days=index * self.interval_days)",
            "            if (day - first).days > horizon_days:",
            "                break",
            "            out.append(Occurrence(order=self, index=index, invoice_date=day))",
            "        return out",
        ),
        block(
            "        out: list[Occurrence] = []",
            "        index = 0",
            "        while True:",
            "            day = first + timedelta(days=index * self.interval_days)",
            "            if (day - first).days > horizon_days:",
            "                break",
            "            out.append(Occurrence(order=self, index=index, invoice_date=day))",
            "            index += 1",
            "        return out",
        ),
    ),
    (
        "the schedule counts the order once, not once per repeat",
        "engine.py",
        "    for occurrence in occurrences_of(orders, horizon_days, start):\n"
        "        due = occurrence.due_date",
        "    for occurrence in occurrences_of(orders, horizon_days, start)[:len(orders)]:\n"
        "        due = occurrence.due_date",
    ),
    (
        "the working capital counts the order once, not once per repeat",
        "engine.py",
        "    for occurrence in occurrences_of(orders, horizon_days, start):\n"
        "        if occurrence.invoice_date < start or occurrence.due_date > end:",
        "    for occurrence in occurrences_of(orders, horizon_days, start)[:len(orders)]:\n"
        "        if occurrence.invoice_date < start or occurrence.due_date > end:",
    ),
    (
        "the value of a move is not multiplied by how often it comes round",
        "engine.py",
        "    annual_value = best_value * order.recurrence.times_per_year",
        "    annual_value = best_value",
    ),
    (
        "the threshold is applied to one occurrence, not to the year",
        "engine.py",
        "    if annual_value < MIN_VALUE_TO_MOVE:",
        "    if best_value < MIN_VALUE_TO_MOVE:",
    ),
    (
        "a move worth less than the threshold still gets a verdict",
        "engine.py",
        "    if annual_value < MIN_VALUE_TO_MOVE:",
        "    if annual_value < -1e9:",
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
        "the days moved are counted the wrong way round",
        "engine.py",
        "    days_moved = (occurrence.due_date - moved_date).days",
        "    days_moved = (moved_date - occurrence.due_date).days",
    ),
    (
        "the cost of the days moved is not charged against the discount",
        "engine.py",
        "    cost = occurrence.amount * cost_of_money * (days_moved / DAYS_IN_YEAR)\n"
        "    return discount_captured - cost",
        "    cost = occurrence.amount * cost_of_money * (days_moved / DAYS_IN_YEAR)\n"
        "    return discount_captured + cost",
    ),
    (
        "a discount that costs more than it pays is not noticed",
        "engine.py",
        "            elif value < 0:",
        "            elif False:",
    ),
    (
        "a discount that costs more than it pays is still captured",
        "engine.py",
        "    best_value = 0.0\n    best_date = first.due_date",
        "    best_value = -1e9\n    best_date = first.due_date",
    ),
    (
        "a supplier who will wait is never pushed back",
        "engine.py",
        "    if order.max_delay_days > 0:",
        "    if False:",
    ),
    (
        "the pull-forward is not offered when the supplier has no discount",
        "engine.py",
        "    if order.has_discount:\n        discount_date = first.discount_date",
        "    if False:\n        discount_date = first.discount_date",
    ),
    (
        "the two moves are added together instead of chosen between",
        "engine.py",
        "        if value > best_value:\n"
        "            best_value = value\n"
        "            best_date = latest",
        "        if value > 0:\n"
        "            best_value = best_value + value\n"
        "            best_date = latest",
    ),
    (
        "an invoice paid after the horizon is left outstanding for good",
        "engine.py",
        "        if occurrence.invoice_date < start or occurrence.due_date > end:\n"
        "            continue",
        "        if occurrence.invoice_date < start:\n"
        "            continue",
    ),
    (
        "the spare cash is the bank balance, not the cash in hand",
        "engine.py",
        "        series[day] = available_cash - working_capital.get(day, 0.0)",
        "        running -= working_capital.get(day, 0.0)\n"
        "        series[day] = running",
    ),
    (
        "the shortfall is the balance on the first bad day",
        "engine.py",
        "            result.shortfall = -result.lowest_balance",
        "            result.shortfall = -balance",
    ),
    (
        "the worst day is not found",
        "engine.py",
        "    day = max(schedule, key=lambda d: schedule[d])\n"
        "    return day, schedule[day]",
        "    return min(schedule), schedule[min(schedule)]\n",
    ),
    (
        "the plan does not order the moves by money",
        "model.py",
        "            key=lambda p: p.annual_value,\n            reverse=True,",
        "            key=lambda p: p.order.order_id,\n            reverse=False,",
    ),
    (
        "the plan does not total the value of the moves",
        "model.py",
        "        return sum(p.annual_value for p in self.worth_moving)",
        "        return 0.0",
    ),
    (
        "the report prints a discount for a supplier who offers none",
        "report.py",
        "    if pull.order.has_discount:\n"
        '        return "the discount costs more to capture than it pays"',
        "    if True:\n"
        '        return "the discount costs more to capture than it pays"',
    ),
    (
        "the report does not say which way the cash moves",
        "report.py",
        '    if pull.days_moved > 0:\n        return f"{pull.days_moved} earlier"',
        "    if False:\n        return f\"{pull.days_moved} earlier\"",
    ),
    (
        "the report does not show the heaviest day",
        "report.py",
        block(
            "    lines.append(",
            '        f"  The heaviest single day                 "',
            '        f"{_money(plan.peak_payment):>12}"',
            "    )",
            "    lines.append(",
            '        f"  On                                    "',
            '        f"{plan.peak_payment_day.isoformat():>12}"',
            "    )",
        ),
        "    pass\n",
    ),
    (
        "the report does not explain what worth a year means",
        "report.py",
        '    lines.append("    is counted as many times as it comes round.")',
        '    lines.append("    A number.")',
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
            target = work / "src" / "purch" / filename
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
