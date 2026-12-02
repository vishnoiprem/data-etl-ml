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
        name="X1 -- the two sides of the comparison were put on different bases",
        file="src/euv/engine.py",
        old=(
            "    declared = sum(line.declared_value for line in entry.declared)\n"
            "    if entry.basis is ValuationBasis.CIF:\n"
            "        return declared\n"
            "    return declared + entry.freight + entry.insurance\n"
        ),
        new=(
            "    declared = sum(line.declared_value for line in entry.declared)\n"
            "    if entry.basis is ValuationBasis.CIF:\n"
            "        return declared - entry.freight - entry.insurance\n"
            "    return declared\n"
        ),
        caught_by=(
            "tests/test_euv_engine.py::TestTheBasis::"
            "test_both_sides_are_put_on_the_same_basis"
        ),
    ),
    Revert(
        name="X2 -- a cif invoice was grossed up a second time",
        file="src/euv/engine.py",
        old=(
            "    goods = _invoice_goods_value(entry.charges)\n"
            "    if entry.invoice_basis is ValuationBasis.CIF:\n"
            "        return goods\n"
            "    return goods + entry.freight + entry.insurance\n"
        ),
        new=(
            "    goods = _invoice_goods_value(entry.charges)\n"
            "    return goods + entry.freight + entry.insurance\n"
        ),
        caught_by=(
            "tests/test_euv_engine.py::TestTheBasis::"
            "test_a_cif_invoice_is_not_grossed_up_again"
        ),
    ),
    Revert(
        name="X3 -- the duty was assessed at the invoice's code, not the declared one",
        file="src/euv/engine.py",
        old=(
            "    duty = 0.0\n"
            "    for line in entry.declared:\n"
            "        duty += (\n"
            "            line.declared_value\n"
            "            * policy.exchange_rate\n"
            "            * line.declared_duty_rate\n"
            "        )\n"
            "    return duty\n"
        ),
        new=(
            "    rates = {charge.reference: charge.duty_rate for charge in entry.charges}\n"
            "    duty = 0.0\n"
            "    for line in entry.declared:\n"
            "        duty += (\n"
            "            line.declared_value\n"
            "            * policy.exchange_rate\n"
            "            * rates.get(line.reference, 0.0)\n"
            "        )\n"
            "    return duty\n"
        ),
        caught_by=(
            "tests/test_euv_engine.py::TestTheDuty::"
            "test_the_duty_paid_is_at_the_code_that_was_declared"
        ),
    ),
    Revert(
        name="X4 -- a mismatched quantity was not reported",
        file="src/euv/engine.py",
        old=(
            "    elif discrepancy is Discrepancy.NONE and quantity_mismatch:\n"
            "        discrepancy = Discrepancy.QUANTITY_MISMATCH\n"
        ),
        new=(
            "    elif False:\n"
            "        discrepancy = Discrepancy.QUANTITY_MISMATCH\n"
        ),
        caught_by=(
            "tests/test_euv_engine.py::TestTheQuantity::"
            "test_a_mismatched_quantity_is_reported"
        ),
    ),
    Revert(
        name="X5 -- the goods left out of the quantity were worth nothing",
        file="src/euv/engine.py",
        old=(
            "        missing = abs(line.quantity - invoiced) * price * policy.exchange_rate\n"
            "        rate = rates.get(line.reference, 0.0)\n"
            "        gap = max(gap, missing + missing * rate)\n"
        ),
        new=(
            "        gap = max(gap, abs(line.quantity - invoiced))\n"
        ),
        caught_by=(
            "tests/test_euv_engine.py::TestTheQuantity::"
            "test_the_goods_left_out_are_worth_something"
        ),
    ),
    Revert(
        name="X6 -- an over-declared entry risked nothing",
        file="src/euv/model.py",
        old=(
            "            recoverable = self.duty_paid - self.duty_assessed\n"
            "            if recoverable > 0.0:\n"
            "                return recoverable\n"
            "            return abs(self.adjusted_gap)\n"
        ),
        new=(
            "            return self.duty_paid - self.duty_assessed\n"
        ),
        caught_by=(
            "tests/test_euv_engine.py::TestTheOverDeclaration::"
            "test_a_duty_free_line_recovers_nothing_but_still_costs"
        ),
    ),
    Revert(
        name="X7 -- the value over-declared was not reported",
        file="src/euv/model.py",
        old=(
            "        if self.discrepancy is Discrepancy.OVER_DECLARED:\n"
            "            return abs(self.adjusted_gap)\n"
            "        return 0.0\n"
        ),
        new=(
            "        return 0.0\n"
        ),
        caught_by=(
            "tests/test_euv_engine.py::TestTheOverDeclaration::"
            "test_the_value_over_declared_is_reported"
        ),
    ),
    Revert(
        name="X8 -- a value gap with no duty behind it risked nothing",
        file="src/euv/model.py",
        old=(
            "        if self.duty_shortfall > 0.0:\n"
            "            return self.duty_shortfall + self.penalty\n"
            "        return abs(self.adjusted_gap)\n"
        ),
        new=(
            "        if self.duty_shortfall > 0.0:\n"
            "            return self.duty_shortfall + self.penalty\n"
            "        return 0.0\n"
        ),
        caught_by=(
            "tests/test_euv_engine.py::TestTheRisk::"
            "test_a_value_gap_with_no_duty_consequence_still_risks_the_gap"
        ),
    ),
    Revert(
        name="X9 -- an entry that was not lodged was not reported as late",
        file="src/euv/engine.py",
        old=(
            "        if not entry.lodged:\n"
            "            if entry.due_on < policy.as_at:\n"
            "                overdue = True\n"
            "                days_overdue = (policy.as_at - entry.due_on).days\n"
        ),
        new=(
            "        if False:\n"
            "            if entry.due_on < policy.as_at:\n"
            "                overdue = True\n"
            "                days_overdue = (policy.as_at - entry.due_on).days\n"
        ),
        caught_by=(
            "tests/test_euv_engine.py::TestTheLateness::"
            "test_an_entry_that_was_not_lodged_is_late"
        ),
    ),
    Revert(
        name="X10 -- an entry lodged on time was called late",
        file="src/euv/engine.py",
        old=(
            "        elif entry.lodged_on is not None and entry.lodged_on > entry.due_on:\n"
            "            overdue = True\n"
            "            days_overdue = (entry.lodged_on - entry.due_on).days\n"
        ),
        new=(
            "        elif entry.due_on < policy.as_at:\n"
            "            overdue = True\n"
            "            days_overdue = (policy.as_at - entry.due_on).days\n"
        ),
        caught_by=(
            "tests/test_euv_engine.py::TestTheLateness::"
            "test_an_entry_lodged_on_time_is_not_late"
        ),
    ),
    Revert(
        name="X11 -- a late lodgement was told the goods were being held",
        file="src/euv/report.py",
        old=(
            "    if assessment.resolution is Resolution.LATE_LODGEMENT:\n"
            "        return (\n"
            "            f\"The entry for {entry.entry_number} was due on \"\n"
        ),
        new=(
            "    if assessment.resolution is Resolution.LODGE_THE_ENTRY:\n"
            "        return (\n"
            "            f\"The entry for {entry.entry_number} was due on \"\n"
        ),
        also_in=[
            (
                "src/euv/engine.py",
                "            if entry.lodged:\n"
                "                resolution = Resolution.LATE_LODGEMENT\n"
                "            else:\n"
                "                resolution = Resolution.LODGE_THE_ENTRY\n",
                "            resolution = Resolution.LODGE_THE_ENTRY\n",
            ),
        ],
        caught_by=(
            "tests/test_euv_report.py::TestWhatToDo::"
            "test_a_late_lodgement_does_not_say_the_goods_are_held"
        ),
    ),
    Revert(
        name="X12 -- the cost of the delay did not accrue by the day",
        file="src/euv/engine.py",
        old=(
            "            remedy_cost = policy.daily_cost * max(0, days_overdue)\n"
        ),
        new=(
            "            remedy_cost = 0.0\n"
        ),
        caught_by=(
            "tests/test_euv_engine.py::TestTheLateness::"
            "test_the_cost_of_the_delay_accrues_by_the_day"
        ),
    ),
    Revert(
        name="X13 -- an entry that was already accepted could be amended",
        file="src/euv/engine.py",
        old=(
            "    elif entry.accepted:\n"
            "        resolution = Resolution.REQUEST_AMENDMENT\n"
            "        remedy_cost = policy.amendment_cost\n"
        ),
        new=(
            "    elif False:\n"
            "        resolution = Resolution.REQUEST_AMENDMENT\n"
            "        remedy_cost = policy.amendment_cost\n"
        ),
        caught_by=(
            "tests/test_euv_engine.py::TestTheAcceptedEntry::"
            "test_it_cannot_be_amended_so_an_amendment_is_asked_for"
        ),
    ),
    Revert(
        name="X14 -- the severity was cut on the invoice value",
        file="src/euv/engine.py",
        old=(
            "    return replace(\n"
            "        assessment, severity=_severity_for(assessment.risk_amount, policy)\n"
            "    )\n"
        ),
        new=(
            "    return replace(assessment, severity=_severity_for(invoice_value, policy))\n"
        ),
        caught_by=(
            "tests/test_euv_engine.py::TestTheSeverity::"
            "test_the_band_is_cut_on_the_money_at_risk"
        ),
    ),
    Revert(
        name="X15 -- the worst severity was taken over the whole book",
        file="src/euv/engine.py",
        old=(
            "    action = entries_needing_action(assessments)\n"
            "    if not action:\n"
            "        return Severity.NONE\n"
            "    return min((a.severity for a in action), key=order.get)\n"
        ),
        new=(
            "    if not assessments:\n"
            "        return Severity.NONE\n"
            "    return min((a.severity for a in assessments), key=order.get)\n"
        ),
        # The filter on its own is invisible: a correct entry has a
        # severity of none, and none never wins the minimum. The
        # defect only shows when a correct entry carries a severity of
        # its own, which is what cutting the band on the invoice value
        # did. So the revert puts both back together.
        also_in=[
            (
                "src/euv/engine.py",
                "    return replace(\n"
                "        assessment, severity=_severity_for(assessment.risk_amount, policy)\n"
                "    )\n",
                "    return replace(assessment, severity=_severity_for(invoice_value, policy))\n",
            ),
        ],
        caught_by=(
            "tests/test_euv_engine.py::TestTheBook::"
            "test_the_worst_severity_is_among_the_entries_needing_action"
        ),
    ),
    Revert(
        name="X16 -- the penalty was charged on an over-declared entry",
        file="src/euv/engine.py",
        old=(
            "    penalty = duty_shortfall * policy.penalty_rate\n"
        ),
        new=(
            "    penalty = abs(duty_assessed - duty_paid) * policy.penalty_rate\n"
        ),
        caught_by=(
            "tests/test_euv_engine.py::TestTheDuty::"
            "test_the_penalty_is_not_charged_on_an_over_declared_entry"
        ),
    ),
    Revert(
        name="X17 -- the report did not say what the figures in the list were",
        file="src/euv/report.py",
        old=(
            "    lines.append(\"  the figures are the money at risk on each entry\")\n"
        ),
        new=(
            "    lines.append(\"  the figures are the duty that was not paid\")\n"
        ),
        caught_by=(
            "tests/test_euv_report.py::TestTheAttentionList::"
            "test_it_says_what_the_figures_are"
        ),
    ),
    Revert(
        name="X18 -- the report did not say the value was on a cif basis",
        file="src/euv/report.py",
        old=(
            "        f\"  {_money(sum(a.invoice_value for a in assessments))} of value \"\n"
            "        f\"came in across the book, on a cif basis\"\n"
        ),
        new=(
            "        f\"  {_money(sum(a.invoice_value for a in assessments))} of goods \"\n"
            "        f\"was declared across the book\"\n"
        ),
        caught_by=(
            "tests/test_euv_report.py::TestTheHeadline::"
            "test_it_says_the_invoice_value_is_on_a_cif_basis"
        ),
    ),
    Revert(
        name="X19 -- an entry with no duty to claim back said nothing",
        file="src/euv/report.py",
        old=(
            "    if not recoverable_entries:\n"
            "        lines.append(\n"
            "            \"  nothing: no entry was over-declared on a line that carries duty\"\n"
            "        )\n"
        ),
        new=(
            "    if not recoverable_entries:\n"
            "        pass\n"
        ),
        caught_by=(
            "tests/test_euv_report.py::TestWhatCanBeClaimedBack::"
            "test_it_says_when_there_is_nothing_to_claim"
        ),
    ),
    Revert(
        name="X20 -- a value gap with no duty behind it said duty was unpaid",
        file="src/euv/report.py",
        old=(
            "    if assessment.duty_shortfall <= 0.0:\n"
            "        return (\n"
            "            f\"The entry for {entry.entry_number} was declared at \"\n"
        ),
        new=(
            "    if False:\n"
            "        return (\n"
            "            f\"The entry for {entry.entry_number} was declared at \"\n"
        ),
        caught_by=(
            "tests/test_euv_report.py::TestWhatToDo::"
            "test_a_value_gap_with_no_duty_says_so"
        ),
    ),
    Revert(
        name="X21 -- the report did not say the duty at the declared codes",
        file="src/euv/report.py",
        old=(
            "    lines.append(\n"
            "        f\"    duty at codes   {_money(assessment.duty_at_declared_codes)}\"\n"
            "    )\n"
        ),
        new=(
            "    lines.append(f\"    duty at codes   {_money(assessment.duty_assessed)}\")\n"
        ),
        caught_by=(
            "tests/test_euv_report.py::TestTheEntryBlock::"
            "test_it_shows_the_duty_at_the_declared_codes"
        ),
    ),
    Revert(
        name="X22 -- the report did not show the quantity gap",
        file="src/euv/report.py",
        old=(
            "    lines.append(f\"    quantity gap    {_units(assessment.quantity_gap)} units\")\n"
        ),
        new=(
            "    lines.append(\"    quantity gap    0 units\")\n"
        ),
        caught_by=(
            "tests/test_euv_report.py::TestTheEntryBlock::"
            "test_it_shows_the_quantity_gap"
        ),
    ),
    Revert(
        name="X23 -- the report did not say an entry had not been lodged",
        file="src/euv/report.py",
        old=(
            "    lodged_on = entry.lodged_on.isoformat() if entry.lodged_on else \"not lodged\"\n"
        ),
        new=(
            "    lodged_on = entry.lodged_on.isoformat() if entry.lodged_on else \"none\"\n"
        ),
        caught_by=(
            "tests/test_euv_report.py::TestTheEntryBlock::"
            "test_it_says_not_lodged_for_an_entry_that_was_not"
        ),
    ),
    Revert(
        name="X24 -- the over-declaration did not say the cash was tied up",
        file="src/euv/report.py",
        old=(
            "            f\"tied up at the border that it does not owe. Ask for a \"\n"
            "            f\"reassessment so the entry comes down to what the invoice \"\n"
            "            f\"says.\"\n"
        ),
        new=(
            "            f\"tied up at the border that it does not owe.\"\n"
        ),
        caught_by=(
            "tests/test_euv_report.py::TestWhatToDo::"
            "test_an_over_declaration_with_no_duty_says_the_cash_is_tied_up"
        ),
    ),
    Revert(
        name="X25 -- a quantity gap was rendered as a sum of money",
        file="src/euv/report.py",
        old=(
            "    return f\"{value:,.0f}\"\n"
        ),
        new=(
            "    return f\"{value:,.2f}\"\n"
        ),
        caught_by=(
            "tests/test_euv_report.py::TestWhatToDo::"
            "test_a_quantity_gap_is_counted_in_units_and_not_in_money"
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
