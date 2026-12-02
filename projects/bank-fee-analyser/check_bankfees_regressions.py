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
    # -- the interest ---------------------------------------------------------
    (
        "the interest on other terms is the interest the old terms paid",
        "src/bankfees/engine.py",
        "        statement_interest_belongs_to_these_terms=False,\n"
        "    )",
        "        statement_interest_belongs_to_these_terms=True,\n"
        "    )",
    ),
    (
        "the interest on other terms is never worked out from the new terms",
        "src/bankfees/engine.py",
        "        interest = terms.interest_paid(average_balance, days)\n"
        "\n"
        "    # What the account would have cost with no fees at all",
        "        interest = 0.0\n"
        "\n"
        "    # What the account would have cost with no fees at all",
    ),
    (
        "the interest is not charged on the balance above the allowance",
        "src/bankfees/model.py",
        "        standard_slice = balance - self.interest_free_allowance",
        "        standard_slice = balance",
    ),
    (
        "the interest above the threshold is charged on the whole balance",
        "src/bankfees/model.py",
        "            interest += (balance - self.tier_interest_threshold)"
        " * self.tier_interest_rate",
        "            interest += balance * self.tier_interest_rate",
    ),
    (
        "the interest is not scaled by the days it was earned for",
        "src/bankfees/model.py",
        "        return interest * year_fraction",
        "        return interest",
    ),
    (
        "the rate named is the tier rate for the whole balance",
        "src/bankfees/model.py",
        "        return self.interest_paid(balance, DAYS_IN_YEAR) / balance",
        "        if balance <= self.interest_free_allowance:\n"
        "            return 0.0\n"
        "        if self.tier_interest_threshold and balance > self.tier_interest_threshold:\n"
        "            return self.tier_interest_rate\n"
        "        return self.interest_rate",
    ),
    (
        "the rate named is the standard rate for the whole balance",
        "src/bankfees/model.py",
        "        return self.interest_paid(balance, DAYS_IN_YEAR) / balance",
        "        if balance <= self.interest_free_allowance:\n"
        "            return 0.0\n"
        "        return self.interest_rate",
    ),
    (
        "the tier rate is not named on its own",
        "src/bankfees/model.py",
        "        if not self.tier_interest_threshold:\n"
        "            return None\n"
        "        return self.tier_interest_rate",
        "        return None",
    ),
    # -- the fees -------------------------------------------------------------
    (
        "the monthly fee is charged once for the whole period",
        "src/bankfees/engine.py",
        "                FeeCharge(name=fee.name, amount=fee.amount * months)",
        "                FeeCharge(name=fee.name, amount=fee.amount)",
    ),
    (
        "the per-transaction fee is charged on the fees and the interest",
        "src/bankfees/engine.py",
        "            chargeable = [t for t in transactions if t.kind.counts_as_turnover]",
        "            chargeable = list(transactions)",
    ),
    (
        "the percentage fee is not held to its cap",
        "src/bankfees/engine.py",
        "    if fee.cap:\n"
        "        amount = min(amount, fee.cap)",
        "    if False:\n"
        "        amount = min(amount, fee.cap)",
    ),
    (
        "the percentage fee is not held to its floor",
        "src/bankfees/engine.py",
        "    if fee.floor:\n"
        "        amount = max(amount, fee.floor)",
        "    if False:\n"
        "        amount = max(amount, fee.floor)",
    ),
    (
        "a fee that does not apply in the account's tier is charged anyway",
        "src/bankfees/engine.py",
        "    return [fee for fee in terms.fees if fee.applies_in_tier(tier)]",
        "    return list(terms.fees)",
    ),
    (
        "the below-minimum fee is charged for every transaction below the minimum",
        "src/bankfees/engine.py",
        "                    amount=terms.below_minimum_fee * len(breaches),",
        "                    amount=terms.below_minimum_fee * len(\n"
        "                        [t for run in breaches for t in run]\n"
        "                    ),",
    ),
    (
        "a transaction that brings the balance back does not end the breach",
        "src/bankfees/engine.py",
        "        else:\n"
        "            if current:\n"
        "                runs.append(current)\n"
        "                current = []",
        "        else:\n"
        "            pass",
    ),
    # -- the turnover and the tier --------------------------------------------
    (
        "a transfer between the merchant's own accounts counts as turnover",
        "src/bankfees/model.py",
        "        return self not in (TransactionKind.TRANSFER, TransactionKind.FEE,\n"
        "                            TransactionKind.INTEREST, TransactionKind.CHARGEBACK)",
        "        return self not in (TransactionKind.FEE, TransactionKind.INTEREST)",
    ),
    (
        "a chargeback counts as turnover",
        "src/bankfees/model.py",
        "        return self not in (TransactionKind.TRANSFER, TransactionKind.FEE,\n"
        "                            TransactionKind.INTEREST, TransactionKind.CHARGEBACK)",
        "        return self not in (TransactionKind.TRANSFER, TransactionKind.FEE,\n"
        "                            TransactionKind.INTEREST)",
    ),
    (
        "the tier is worked out from the balance and not the transactions",
        "src/bankfees/model.py",
        "        if self.tier_transaction_threshold and transaction_count"
        " >= self.tier_transaction_threshold:\n"
        "            return 1",
        "        if False:\n"
        "            return 1",
    ),
    # -- the balances ---------------------------------------------------------
    (
        "the opening balance is left out of the average",
        "src/bankfees/engine.py",
        "        balances = [opening_balance] + balances",
        "        balances = balances",
    ),
    (
        "the lowest balance is the closing balance",
        "src/bankfees/engine.py",
        "        return sum(balances) / len(balances), min(balances), balances[-1]",
        "        return sum(balances) / len(balances), balances[-1], balances[-1]",
    ),
    # -- the breakeven balance ------------------------------------------------
    (
        "the breakeven balance is found by dividing the fees by the rate",
        "src/bankfees/engine.py",
        "    return crossing_in(allowance, high)",
        "    return fixed / terms.interest_rate if terms.interest_rate else None",
    ),
    (
        "the reconstructed balance is weighted by the days since the first transaction",
        "src/bankfees/engine.py",
        "    for index, transaction in enumerate(transactions):\n"
        "        if index + 1 < len(transactions):\n"
        "            days_held = (transactions[index + 1].posted_on - transaction.posted_on).days\n"
        "        else:\n"
        "            days_held = (period_end - transaction.posted_on).days\n"
        "        held.append(max(days_held, 0))",
        "    for index, transaction in enumerate(transactions):\n"
        "        days_held = (transaction.posted_on - transactions[0].posted_on).days\n"
        "        held.append(max(days_held, 1))",
    ),
    # -- the costs ------------------------------------------------------------
    (
        "the net cost is the fees plus the interest",
        "src/bankfees/model.py",
        "        return self.fees_paid - self.interest_earned",
        "        return self.fees_paid + self.interest_earned",
    ),
    (
        "the net cost is not scaled to a year",
        "src/bankfees/model.py",
        "        return self.net_cost * (365.0 / self.days)",
        "        return self.net_cost",
    ),
    (
        "the saving from moving is the wrong way round",
        "src/bankfees/engine.py",
        "    return current.net_annualised_cost - alternative.net_annualised_cost",
        "    return alternative.net_annualised_cost - current.net_annualised_cost",
    ),
    # -- the report -----------------------------------------------------------
    (
        "the alternatives table does not show the interest",
        "src/bankfees/report.py",
        "            f\"{_money(analysis.interest_earned):>14}\"",
        "            f\"{'':>14}\"",
    ),
    (
        "the net cost per year is not shown",
        "src/bankfees/report.py",
        "    lines.append(f\"  {'NET COST PER YEAR':<28}"
        "{_money(analysis.net_annualised_cost):>22}\")",
        "    lines.append(f\"  {'NET COST PER YEAR':<28}{_money(analysis.net_cost):>22}\")",
    ),
    (
        "the fee table does not show the share of the total",
        "src/bankfees/report.py",
        "            f\"  {fee.name:<28}{_money(fee.amount):>16}{_percent(share):>10}{count:>9}\"",
        "            f\"  {fee.name:<28}{_money(fee.amount):>16}{'':>10}{count:>9}\"",
    ),
    (
        "the money is written without the two decimals",
        "src/bankfees/report.py",
        "    return f\"{value:,.2f}\"",
        "    return f\"{value:,.0f}\"",
    ),
    # -- the fee-free figure --------------------------------------------------
    (
        "the fee-free interest is the interest that was actually paid",
        "src/bankfees/engine.py",
        "    return terms.interest_paid(average_balance + fees_paid, days)",
        "    return terms.interest_paid(average_balance, days)",
    ),
    (
        "the fee-free balance is not the balance with the fees left in",
        "src/bankfees/engine.py",
        "    return terms.interest_paid(average_balance + fees_paid, days)",
        "    return terms.interest_paid(average_balance * 2, days)",
    ),
    (
        "the report shows the interest that was paid as the fee-free figure",
        "src/bankfees/report.py",
        "        f\"{_money(analysis.interest_without_fees)} over the period.\"",
        "        f\"{_money(analysis.interest_earned)} over the period.\"",
    ),
]


def run_suite(project: Path) -> tuple[bool, str]:
    """Run the test suite in the project. Returns (passed, output)."""
    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=project,
        capture_output=True,
        text=True,
        timeout=300,
    )
    return completed.returncode == 0, completed.stdout + completed.stderr


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "bankfees"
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
