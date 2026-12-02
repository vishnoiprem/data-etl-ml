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
    # -- the funding model ----------------------------------------------------
    (
        "borrowed money is treated as free money",
        "src/earlypay/engine.py",
        "        if borrow_rate < own_rate:",
        "        if False:",
    ),
    (
        "the business's own cash is priced at the borrowing rate",
        "src/earlypay/engine.py",
        "        own_cost = own_cash * own_rate * days\n"
        "        borrow_cost = borrowed * borrow_rate * days + funding.borrowing_fee",
        "        own_cost = own_cash * borrow_rate * days\n"
        "        borrow_cost = borrowed * borrow_rate * days + funding.borrowing_fee",
    ),
    (
        "a business with no cash gets the yield on the money it borrowed",
        "src/earlypay/engine.py",
        "    return _Funding(cost=cost, borrowed=invoice.amount, reason=reason)",
        "    return _Funding(\n"
        "        cost=cost,\n"
        "        gain=invoice.amount * own_rate * days,\n"
        "        borrowed=invoice.amount,\n"
        "        reason=reason,\n"
        "    )",
    ),
    (
        "the gain on borrowed money is netted into the cost",
        "src/earlypay/engine.py",
        "            cost = interest + own_cost + funding.borrowing_fee",
        "            cost = interest - gain + own_cost + funding.borrowing_fee",
    ),
    (
        "the cost of paying early is the discount rate, not the yield",
        "src/earlypay/engine.py",
        "        own_cost = own_cash * own_rate * days",
        "        own_cost = own_cash * borrow_rate * days",
    ),
    # -- the borrowing facility -----------------------------------------------
    (
        "the borrowing limit is not enforced",
        "src/earlypay/engine.py",
        "    if borrowed > headroom:",
        "    if False:",
    ),
    (
        "what is already borrowed does not count against the limit",
        "src/earlypay/model.py",
        "        return max(0.0, self.borrowing_limit - self.borrowed_so_far)",
        "        return max(0.0, self.borrowing_limit)",
    ),
    # -- the book --------------------------------------------------------------
    (
        "each invoice in the book is decided against the same cash",
        "src/earlypay/engine.py",
        "            available_cash=cash_left,",
        "            available_cash=funding.available_cash,",
    ),
    (
        "the cash is spent even when the invoice is waited on",
        "src/earlypay/engine.py",
        "        result.paid_from_cash = money.paid_from_cash\n"
        "        result.borrowed = money.borrowed",
        "        result.paid_from_cash = money.paid_from_cash\n"
        "        result.borrowed = money.borrowed\n"
        "        result.decision = Outcome.PAY_FULL",
    ),
    (
        "the borrowed money is taken out of the business's own balance",
        "src/earlypay/engine.py",
        "            cash_left -= decision.paid_from_cash",
        "            cash_left -= decision.paid_from_cash + decision.borrowed",
    ),
    (
        "the invoices are decided in the order they were given",
        "src/earlypay/engine.py",
        "    ordered = sorted(\n"
        "        invoices,\n"
        "        key=lambda i: (i.discount_deadline(), -i.amount, i.invoice_id),\n"
        "    )",
        "    ordered = list(invoices)",
    ),
    # -- the report ------------------------------------------------------------
    (
        "the report calls the outcome by the wrong name",
        "src/earlypay/report.py",
        "    if decision is Outcome.TAKE_DISCOUNT:\n"
        "        return \"TAKE THE DISCOUNT\"",
        "    if decision is Outcome.TAKE_DISCOUNT:\n"
        "        return \"TAKE IT\"",
    ),
    (
        "the report hides the gain on borrowed money",
        "src/earlypay/report.py",
        "    if result.gain_on_borrowed:\n"
        "        lines.append(\n"
        "            f\"  {'Borrowed money earns':<28}{_money(result.gain_on_borrowed):>22}\"\n"
        "        )",
        "    if False:\n"
        "        lines.append(\n"
        "            f\"  {'Borrowed money earns':<28}{_money(result.gain_on_borrowed):>22}\"\n"
        "        )",
    ),
    (
        "the report gives the whole book's discount as the one being given up",
        "src/earlypay/report.py",
        "    wait_discount = sum(d.discount_amount for d in wait)",
        "    wait_discount = total_discount",
    ),
    (
        "the report shows a discount deadline for terms that have no discount",
        "src/earlypay/report.py",
        "    if terms.has_discount:\n"
        "        # A deadline is only a deadline when there is a discount to",
        "    if True:\n"
        "        # A deadline is only a deadline when there is a discount to",
    ),
    (
        "the report hides the cash available for terms with no discount",
        "src/earlypay/report.py",
        "    lines.append(f\"  {'Cash available':<28}{_money(result.cash_available):>22}\")",
        "    if terms.has_discount:\n"
        "        lines.append(f\"  {'Cash available':<28}{_money(result.cash_available):>22}\")",
    ),
    (
        "the report shows the total value twice",
        "src/earlypay/report.py",
        "    if result.gain_on_borrowed:\n"
        "        # Only worth a second line when there is a gain to add to it.\n"
        "        # Otherwise \"Total value\" would be the same figure twice.\n"
        "        lines.append(f\"  {'Total value':<28}{_money(result.total_value):>22}\")",
        "    if True:\n"
        "        lines.append(f\"  {'Total value':<28}{_money(result.total_value):>22}\")",
    ),
    (
        "the batch report does not say how many invoices need no decision",
        "src/earlypay/report.py",
        "    if settled:\n"
        "        lines.append(f\"  {'Nothing to decide':<28}{len(settled):>22}\")",
        "    if False:\n"
        "        lines.append(f\"  {'Nothing to decide':<28}{len(settled):>22}\")",
    ),
]


def run_suite(root: Path) -> tuple[bool, str]:
    """Run the tests. Returns whether they passed, and the output."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider"],
        cwd=root,
        capture_output=True,
        text=True,
    )
    return result.returncode == 0, result.stdout + result.stderr


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "earlypay"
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
