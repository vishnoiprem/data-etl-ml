#!/usr/bin/env python3
"""Prove the tests guard the defects.

Every defect found while building this project is listed below as a
**revert**: a change that puts the defect back. The checker applies
each revert to a copy of the source, runs the suite, and checks that a
test actually **failed**.

Two rules make the result mean something.

**A suite that BREAKS is not a suite that NOTICED.** A revert that
leaves the source unimportable produces a collection ERROR. That is
not a test noticing the defect -- it is the checker breaking, and it
would count as guarded for every defect it touched. Only a `FAILED `
line counts.

**Every revert needs a test that fails on it ALONE.** Running the
whole suite proves the revert is caught *somewhere*, which is not the
same thing: two reverts that both touch one number mask each other.
Each revert below names the single test that must catch it, and the
checker runs that test on its own.

Run it with no arguments to check every revert.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

PROJECT = Path(__file__).resolve().parent


@dataclass
class Revert:
    """One defect, and the change that puts it back."""

    #: What this defect was.
    name: str

    #: The file to change, relative to the project.
    file: str

    #: The text to find.
    old: str

    #: The text to put in its place.
    new: str

    #: The single test that must catch it.
    caught_by: str

    #: More changes to the same file, applied together.
    also: list[tuple[str, str]] = field(default_factory=list)

    #: Changes to other files, applied together.
    also_in: list[tuple[str, str, str]] = field(default_factory=list)

    def apply(self, root: Path) -> None:
        """Put this defect back in the copy of the project."""
        target = root / self.file
        text = target.read_text()
        if text.count(self.old) != 1:
            raise AssertionError(
                f"the anchor appears {text.count(self.old)} times in {self.file}, "
                f"so the revert is not safe to apply"
            )
        target.write_text(text.replace(self.old, self.new))
        for extra_old, extra_new in self.also:
            text = target.read_text()
            if text.count(extra_old) != 1:
                raise AssertionError(
                    f"the extra anchor appears {text.count(extra_old)} times in "
                    f"{self.file}, so the revert is not safe to apply"
                )
            target.write_text(text.replace(extra_old, extra_new))
        for other_file, other_old, other_new in self.also_in:
            other = root / other_file
            text = other.read_text()
            if text.count(other_old) != 1:
                raise AssertionError(
                    f"the anchor appears {text.count(other_old)} times in "
                    f"{other_file}, so the revert is not safe to apply"
                )
            other.write_text(text.replace(other_old, other_new))


REVERTS = [
    Revert(
        name="X1 -- the money allowance was applied to the whole difference instead of the excess over the rate",
        file="src/p2p/engine.py",
        old=(
            "    allowed_money = policy.price_tolerance_rate * agreed_price * units\n"
            "    excess = difference * units - allowed_money\n"
            "    return excess > policy.price_tolerance_amount\n"
        ),
        new=(
            "    return difference * units > policy.price_tolerance_amount\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestThePriceTolerance::"
            "test_the_allowance_is_measured_on_the_excess_and_not_on_the_whole_difference"
        ),
    ),
    Revert(
        name="X2 -- the money allowance was measured on the unit price instead of on the whole line",
        file="src/p2p/engine.py",
        old=(
            "    allowed_money = policy.price_tolerance_rate * agreed_price * units\n"
            "    excess = difference * units - allowed_money\n"
            "    return excess > policy.price_tolerance_amount\n"
        ),
        new=(
            "    allowed_money = policy.price_tolerance_rate * agreed_price\n"
            "    excess = difference - allowed_money\n"
            "    return excess > policy.price_tolerance_amount\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestThePriceTolerance::"
            "test_the_allowance_is_measured_on_the_whole_line_not_the_unit"
        ),
    ),
    Revert(
        name="X3 -- the price variance money was worked out on the whole invoice",
        file="src/p2p/engine.py",
        old=(
            "        difference = line.unit_price - agreed\n"
            "        money = billed_units * difference\n"
        ),
        new=(
            "        difference = line.unit_price - agreed\n"
            "        money = invoice.net * difference\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestThePriceVarianceMoney::"
            "test_the_money_is_worked_out_on_the_differing_quantity_only"
        ),
    ),
    Revert(
        name="X4 -- a price below the agreed price was flagged as a variance",
        file="src/p2p/engine.py",
        old=(
            "    if invoice_price <= agreed_price:\n"
            "        return False\n"
        ),
        new=(
            "    if invoice_price < agreed_price:\n"
            "        return True\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestThePriceTolerance::"
            "test_a_price_below_the_agreed_price_is_not_a_variance"
        ),
    ),
    Revert(
        name="X5 -- a short receipt was also charged as a price variance",
        file="src/p2p/engine.py",
        old=(
            "        billed_units = line.quantity\n"
            "        if receipt is not None:\n"
            "            received = _received_line(receipt, line.line_ref)\n"
            "            if received is not None:\n"
            "                billed_units = min(billed_units, received.quantity)\n"
        ),
        new=(
            "        billed_units = line.quantity\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheShortReceipt::"
            "test_a_short_receipt_is_not_also_charged_as_a_price_variance"
        ),
    ),
    Revert(
        name="X6 -- a short receipt charged the missing units at the billed price instead of the agreed one",
        file="src/p2p/engine.py",
        old=(
            "        missing = line.quantity - received.quantity\n"
            "        money = missing * ordered.unit_price\n"
        ),
        new=(
            "        missing = line.quantity - received.quantity\n"
            "        money = missing * line.unit_price\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheShortReceipt::"
            "test_a_short_receipt_is_not_also_charged_as_a_price_variance"
        ),
    ),
    Revert(
        name="X7 -- a discount that was still available was booked as a loss",
        file="src/p2p/engine.py",
        old=(
            "    available, amount, deadline = _discount_state(invoice, supplier, book)\n"
            "    if available or amount <= 0 or deadline is None:\n"
            "        return []\n"
        ),
        new=(
            "    available, amount, deadline = _discount_state(invoice, supplier, book)\n"
            "    if amount <= 0 or deadline is None:\n"
            "        return []\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheDiscount::"
            "test_a_discount_that_is_still_available_is_not_a_loss"
        ),
    ),
    Revert(
        name="X8 -- a missed discount was filed under past due instead of under its own kind",
        file="src/p2p/engine.py",
        old=(
            "            kind=ExceptionKind.DISCOUNT_MISSED,\n"
        ),
        new=(
            "            kind=ExceptionKind.PAST_DUE,\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheDiscount::"
            "test_a_discount_is_its_own_kind_of_exception"
        ),
    ),
    Revert(
        name="X9 -- the discount deadline was counted from the day the invoice arrived",
        file="src/p2p/engine.py",
        old=(
            "    deadline = invoice.invoice_date + timedelta(days=supplier.discount_days)\n"
        ),
        new=(
            "    deadline = (\n"
            "        invoice.received_on or invoice.invoice_date\n"
            "    ) + timedelta(days=supplier.discount_days)\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheDiscount::"
            "test_the_deadline_is_counted_from_the_invoice_date"
        ),
    ),
    Revert(
        name="X10 -- a credit note was charged a late payment penalty",
        file="src/p2p/engine.py",
        old=(
            "    if invoice.is_credit_note:\n"
            "        return []\n"
            "\n"
            "    if already_paid:\n"
            "        return []\n"
        ),
        new=(
            "    if already_paid:\n"
            "        return []\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheLatePayment::"
            "test_a_credit_note_is_never_late"
        ),
    ),
    Revert(
        name="X11 -- a paid invoice was also charged a late payment penalty",
        file="src/p2p/engine.py",
        old=(
            "    if already_paid:\n"
            "        return []\n"
        ),
        new=(
            "    if False:\n"
            "        return []\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheDuplicate::"
            "test_a_paid_invoice_is_not_also_charged_a_late_penalty"
        ),
    ),
    Revert(
        name="X12 -- the late clock ran from the due date even when the invoice arrived after it",
        file="src/p2p/engine.py",
        old=(
            "    if start > invoice.due_date:\n"
            "        return []\n"
            "\n"
            "    days_late = _days_between(invoice.due_date, today)\n"
        ),
        new=(
            "    days_late = _days_between(invoice.due_date, today)\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheLatePayment::"
            "test_the_clock_runs_from_the_day_the_invoice_arrived"
        ),
    ),
    Revert(
        name="X13 -- the grace period on late payment was ignored",
        file="src/p2p/engine.py",
        old=(
            "    grace = book.policy.late_days_grace\n"
            "    if days_late <= grace:\n"
            "        return []\n"
        ),
        new=(
            "    grace = 0\n"
            "    if days_late <= grace:\n"
            "        return []\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheLatePayment::"
            "test_an_invoice_inside_the_grace_period_is_not_late"
        ),
    ),
    Revert(
        name="X14 -- an invoice with no order and no contract was counted twice",
        file="src/p2p/engine.py",
        old=(
            "    money = 0.0 if order is None else invoice.total\n"
        ),
        new=(
            "    money = invoice.total\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheMissingPaperwork::"
            "test_an_invoice_with_no_order_and_no_contract_is_not_counted_twice"
        ),
    ),
    Revert(
        name="X15 -- a contract that had run out was still used as the agreed price",
        file="src/p2p/engine.py",
        old=(
            "    if (\n"
            "        supplier is not None\n"
            "        and supplier.contract_price is not None\n"
            "        and supplier.contract_active\n"
            "    ):\n"
            "        return supplier.contract_price\n"
        ),
        new=(
            "    if supplier is not None and supplier.contract_price is not None:\n"
            "        return supplier.contract_price\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheMissingPaperwork::"
            "test_a_run_out_contract_is_not_used_as_the_agreed_price"
        ),
    ),
    Revert(
        name="X16 -- the severity was cut on the invoice value instead of on the money at stake",
        file="src/p2p/engine.py",
        old=(
            "        severity=_severity_for(exposure, book.policy),\n"
        ),
        new=(
            "        severity=_severity_for(invoice.total, book.policy),\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheSeverity::"
            "test_the_severity_is_cut_on_the_money_at_stake"
        ),
    ),
    Revert(
        name="X17 -- the headline total did not reconcile with the money on the rows",
        file="src/p2p/report.py",
        old=(
            "        f\"  {_money(total_exposure(assessments))} is what it costs to leave \"\n"
        ),
        new=(
            "        f\"  {_money(sum(a.invoice_total for a in assessments if a.exceptions and not a.invoice.is_credit_note))} is what it costs to leave \"\n"
        ),
        caught_by=(
            "tests/test_p2p_report.py::TestTheHeadline::"
            "test_the_headline_is_the_sum_of_the_money_on_the_rows"
        ),
    ),
    Revert(
        name="X18 -- a clean invoice was left in the money totals",
        file="src/p2p/engine.py",
        old=(
            "        if assessment.exceptions and not assessment.invoice.is_credit_note\n"
        ),
        new=(
            "        if not assessment.invoice.is_credit_note\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheTotals::"
            "test_a_clean_invoice_is_not_in_the_total"
        ),
    ),
    Revert(
        name="X19 -- a credit note was left in the money totals",
        file="src/p2p/engine.py",
        old=(
            "        if assessment.exceptions and not assessment.invoice.is_credit_note\n"
        ),
        new=(
            "        if assessment.exceptions\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheCreditNote::"
            "test_a_credit_note_is_not_in_the_money_totals"
        ),
    ),
    Revert(
        name="X20 -- the total did not say how many invoices it covered",
        file="src/p2p/report.py",
        old=(
            "    covered = exception_count(assessments)\n"
        ),
        new=(
            "    covered = 0\n"
        ),
        caught_by=(
            "tests/test_p2p_report.py::TestTheHeadline::"
            "test_the_totals_say_how_many_invoices_they_cover"
        ),
    ),
    Revert(
        name="X21 -- the discount still on the table was added into the exposure total",
        file="src/p2p/engine.py",
        old=(
            "    return sum(\n"
            "        assessment.discount_amount\n"
            "        for assessment in assessments\n"
            "        if assessment.discount_available\n"
            "    )\n"
        ),
        new=(
            "    return sum(\n"
            "        assessment.discount_amount\n"
            "        for assessment in assessments\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheDiscount::"
            "test_the_discount_still_on_the_table_is_a_separate_total"
        ),
    ),
    Revert(
        name="X22 -- an invoice with a live discount was not asked to take it",
        file="src/p2p/engine.py",
        old=(
            "    if discount_available:\n"
            "        return Action.PAY_AND_TAKE_DISCOUNT\n"
        ),
        new=(
            "    if False:\n"
            "        return Action.PAY_AND_TAKE_DISCOUNT\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheDiscount::"
            "test_a_discount_that_is_still_available_is_asked_to_be_taken"
        ),
    ),
    Revert(
        name="X23 -- a duplicate was booked as money the business still owes",
        file="src/p2p/engine.py",
        old=(
            "                money_at_stake=payment.amount,\n"
        ),
        new=(
            "                money_at_stake=payment.amount + invoice.total,\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheDuplicate::"
            "test_a_duplicate_is_never_worth_more_than_the_money_already_paid"
        ),
    ),
    Revert(
        name="X24 -- the chase cost was not compared against the money on the invoice",
        file="src/p2p/engine.py",
        old=(
            "    worth_chasing = exposure > book.policy.chase_cost\n"
        ),
        new=(
            "    worth_chasing = True\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheChaseCost::"
            "test_a_small_exception_is_not_worth_chasing"
        ),
    ),
    Revert(
        name="X25 -- the wrong tax rate was not checked against the contract",
        file="src/p2p/engine.py",
        old=(
            "    if invoice.tax_rate == supplier.contract_tax_rate:\n"
            "        return []\n"
        ),
        new=(
            "    return []\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheMissingPaperwork::"
            "test_the_tax_is_checked_against_the_contract"
        ),
    ),
    Revert(
        name="X26 -- the invoice price was not checked against the agreed price at all",
        file="src/p2p/engine.py",
        old=(
            "        if not _is_price_variance(line.unit_price, agreed, billed_units, policy):\n"
            "            continue\n"
        ),
        new=(
            "        continue\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestThePriceTolerance::"
            "test_a_variance_over_the_percentage_and_over_the_allowance_is_flagged"
        ),
    ),
    Revert(
        name="X27 -- the goods receipt was not checked against the invoice",
        file="src/p2p/engine.py",
        old=(
            "        if line.quantity <= received.quantity:\n"
            "            continue\n"
        ),
        new=(
            "        if True:\n"
            "            continue\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheShortReceipt::"
            "test_the_money_is_on_the_units_that_never_arrived"
        ),
    ),
    Revert(
        name="X28 -- the payment record was not checked for a duplicate",
        file="src/p2p/engine.py",
        old=(
            "    if not payments:\n"
            "        return []\n"
        ),
        new=(
            "    return []\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheDuplicate::"
            "test_a_paid_invoice_is_a_duplicate"
        ),
    ),
    Revert(
        name="X29 -- the purchase order was not checked for existence",
        file="src/p2p/engine.py",
        old=(
            "    if order is not None:\n"
            "        return []\n"
        ),
        new=(
            "    if True:\n"
            "        return []\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheMissingPaperwork::"
            "test_an_invoice_with_no_purchase_order_is_an_exception"
        ),
    ),
    Revert(
        name="X30 -- the exception counts at the top of the report were left empty",
        file="src/p2p/report.py",
        old=(
            "    counts = exception_counts(assessments)\n"
        ),
        new=(
            "    counts = {}\n"
        ),
        caught_by=(
            "tests/test_p2p_report.py::TestTheHeadline::"
            "test_the_breakdown_names_each_kind_and_how_many"
        ),
    ),
    Revert(
        name=(
            "X31 -- the early payment discount was checked before the "
            "duplicate, so an invoice the business had already paid was "
            "told to be paid again to take the discount"
        ),
        file="src/p2p/engine.py",
        old=(
            "    if ExceptionKind.DUPLICATE in kinds:\n"
            "        return Action.RECOVER\n"
            "\n"
            "    if discount_available:\n"
            "        return Action.PAY_AND_TAKE_DISCOUNT\n"
        ),
        new=(
            "    if discount_available:\n"
            "        return Action.PAY_AND_TAKE_DISCOUNT\n"
            "\n"
            "    if ExceptionKind.DUPLICATE in kinds:\n"
            "        return Action.RECOVER\n"
        ),
        caught_by=(
            "tests/test_p2p_engine.py::TestTheOrderOfTheVerdicts::"
            "test_a_paid_invoice_is_never_told_to_be_paid"
        ),
    ),
]


def _noticed(output: str) -> bool:
    """Whether a test actually failed.

    A suite that BREAKS is not a suite that NOTICED. A collection
    ERROR -- the package will not import, or the file will not parse
    -- is the checker breaking, and it would count as guarded for
    every defect it touched. Only a FAILED test counts.
    """
    for line in output.splitlines():
        if line.startswith("FAILED "):
            return True
    return False


def _summary(output: str) -> str:
    """The last few lines of the output, for the reader."""
    lines = [line for line in output.splitlines() if line.strip()]
    return "\n              ".join(lines[-6:])


def _run(root: Path, test_id: str | None = None) -> tuple[int, str]:
    """Run pytest in the copy, and return the output."""
    command = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider"]
    if test_id is not None:
        command.append(test_id)
    result = subprocess.run(
        command,
        cwd=root,
        capture_output=True,
        text=True,
    )
    return result.returncode, result.stdout + result.stderr


def check_one(revert: Revert) -> tuple[bool, str]:
    """Whether one revert is guarded by a test that fails on it alone.

    The single test named on the revert is run on its own, not the
    whole suite. Running the whole suite proves the revert is caught
    *somewhere*, which is not the same thing: two reverts that both
    touch one number mask each other, and a revert that only trips an
    unrelated test is not guarded at all.
    """
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "project"
        shutil.copytree(PROJECT, root, ignore=shutil.ignore_patterns("__pycache__"))
        try:
            revert.apply(root)
        except AssertionError as exc:
            return False, str(exc)

        code, output = _run(root, revert.caught_by)
        if code == 0:
            return False, (
                f"the test that should catch it passed on the reverted code "
                f"({revert.caught_by})"
            )
        if not _noticed(output):
            return False, f"the suite broke rather than a test failing\n{_summary(output)}"
        return True, ""


def main() -> int:
    """Check every revert, and report."""
    print(f"checking {len(REVERTS)} reverts in {PROJECT.name}")
    print()

    unguarded: list[str] = []
    for revert in REVERTS:
        guarded, why = check_one(revert)
        if guarded:
            print(f"  guarded    {revert.name}")
        else:
            unguarded.append(f"{revert.name} -- {why}")
            print(f"  UNGUARDED  {revert.name}")
            print(f"              {why}")

    print()
    if unguarded:
        print(f"{len(unguarded)} of {len(REVERTS)} defects are NOT guarded by a test:")
        for item in unguarded:
            print(f"  - {item}")
        return 1

    print(
        f"every defect found while building this is guarded by a test "
        f"({len(REVERTS)} of {len(REVERTS)})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
