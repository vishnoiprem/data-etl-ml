#!/usr/bin/env python3
"""Prove the tests guard the defects.

Every defect found while building this project is listed below as a
**revert**: a change that puts the defect back. The checker applies
each revert to a copy of the source, runs **that one test**, and
requires a `FAILED ` line.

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
        name="X1 -- one flat markup rate was applied to every category",
        file="src/cho/model.py",
        old=(
            "        if category not in self.markup_applies_to:\n"
            "            return None\n"
            "        return self.markup_by_category.get(category, 0.0)\n"
        ),
        new=(
            "        if category not in self.markup_applies_to:\n"
            "            return None\n"
            "        return max(self.markup_by_category.values())\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestTheMarkupCeiling::"
            "test_each_category_uses_its_own_markup_rate"
        ),
    ),
    Revert(
        name="X2 -- the excess markup was the whole markup, not the difference",
        file="src/cho/engine.py",
        old=(
            "    excess = base * (line.markup_applied - allowed)\n"
        ),
        new=(
            "    excess = base * line.markup_applied\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestTheMarkupCeiling::"
            "test_the_excess_is_the_difference_not_the_whole_markup"
        ),
    ),
    Revert(
        name="X3 -- a markup on a category the contract does not cover was allowed",
        file="src/cho/engine.py",
        old=(
            "    if allowed is None:\n"
            "        # The contract says nothing about markups on this category, so\n"
            "        # any markup on it is outside the contract altogether. The\n"
            "        # whole of it is the excess, because none of it was allowed.\n"
            "        excess = base * line.markup_applied\n"
            "        if excess <= 0.0:\n"
            "            return None\n"
            "        return Finding(\n"
            "            kind=FindingKind.EXCESS_MARKUP,\n"
            "            reason_text=(\n"
            "                f\"The line for {line.description} is {line.category.name} \"\n"
            "                f\"work, and the contract does not allow a markup on \"\n"
            "                f\"{line.category.name} at all. The markup applied to it \"\n"
            "                f\"is {_rate(line.markup_applied)}, which is \"\n"
            "                f\"{_money(excess)} on top of {_money(base)} of work.\"\n"
            "            ),\n"
            "            action_text=(\n"
            "                f\"Approve the work at {_money(base)} with no markup on \"\n"
            "                f\"it. The whole {_money(excess)} of markup is outside \"\n"
            "                f\"the contract and can be taken off.\"\n"
            "            ),\n"
            "            amount=excess,\n"
            "            subject_amount=base,\n"
            "        )\n"
        ),
        new=(
            "    if allowed is None:\n"
            "        # The contract says nothing about markups on this category, so\n"
            "        # any markup on it is outside the contract altogether. The\n"
            "        # whole of it is the excess, because none of it was allowed.\n"
            "        return None\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestTheMarkupCeiling::"
            "test_a_markup_on_a_category_the_contract_does_not_cover_is_all_excess"
        ),
    ),
    Revert(
        name="X4 -- an unauthorised change was booked as a recovery",
        file="src/cho/engine.py",
        old=(
            "    elif payability is Payability.NOT_PAYABLE:\n"
        ),
        new=(
            "    elif False:\n"
        ),
        also=[
            (
                "                if change_order.is_authorised and payability in (\n"
                "                    Payability.PAYABLE,\n"
                "                    Payability.DISPUTED,\n"
                "                ):\n"
                "                    recoverable += finding.amount\n",
                "                if payability in (\n"
                "                    Payability.PAYABLE,\n"
                "                    Payability.DISPUTED,\n"
                "                    Payability.NOT_PAYABLE,\n"
                "                ):\n"
                "                    recoverable += finding.amount\n",
            ),
        ],
        caught_by=(
            "tests/test_cho_engine.py::TestThePayability::"
            "test_an_unauthorised_change_is_not_a_recovery"
        ),
    ),
    Revert(
        name="X5 -- a change that has been paid was counted as still recoverable",
        file="src/cho/engine.py",
        old=(
            "            if payability is Payability.ALREADY_PAID:\n"
            "                # The overcharge is real but the money has gone. It is\n"
            "                # not a recovery -- a recovery is money the owner can\n"
            "                # still get back -- but the owner should know that it\n"
            "                # has already been paid.\n"
            "                overcharged += finding.amount\n"
            "            else:\n"
            "                if change_order.is_authorised and payability in (\n"
            "                    Payability.PAYABLE,\n"
            "                    Payability.DISPUTED,\n"
            "                ):\n"
            "                    recoverable += finding.amount\n"
        ),
        new=(
            "            if change_order.is_authorised and payability in (\n"
            "                Payability.PAYABLE,\n"
            "                Payability.DISPUTED,\n"
            "                Payability.ALREADY_PAID,\n"
            "            ):\n"
            "                recoverable += finding.amount\n"
            "            elif payability is Payability.ALREADY_PAID:\n"
            "                overcharged += finding.amount\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestThePayability::"
            "test_a_paid_change_is_not_still_owed_or_still_recoverable"
        ),
    ),
    Revert(
        name="X6 -- a change raised after completion was treated as an ordinary change",
        file="src/cho/engine.py",
        old=(
            "    if (\n"
            "        contract.completion_date is not None\n"
            "        and change_order.submitted_on > contract.completion_date\n"
            "    ):\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestThePayability::"
            "test_a_change_raised_after_completion_is_a_claim"
        ),
    ),
    Revert(
        name="X7 -- a disputed change raised after completion was treated as a dispute",
        file="src/cho/engine.py",
        old=(
            "    if (\n"
            "        contract.completion_date is not None\n"
            "        and change_order.submitted_on > contract.completion_date\n"
            "    ):\n"
            "        # The contract was finished before this was raised. That is\n"
            "        # not a change order at all -- it is a claim for extra money,\n"
            "        # and it has to be settled on that footing. This is asked\n"
            "        # before the status is looked at, because a claim that the\n"
            "        # parties happen to be disputing is still a claim and not a\n"
            "        # change order.\n"
            "        return Payability.A_CLAIM\n"
            "\n"
            "    if change_order.status is CoStatus.DISPUTED:\n"
            "        return Payability.DISPUTED\n"
        ),
        new=(
            "    if change_order.status is CoStatus.DISPUTED:\n"
            "        return Payability.DISPUTED\n"
            "\n"
            "    if (\n"
            "        contract.completion_date is not None\n"
            "        and change_order.submitted_on > contract.completion_date\n"
            "    ):\n"
            "        # The contract was finished before this was raised. That is\n"
            "        # not a change order at all -- it is a claim for extra money,\n"
            "        # and it has to be settled on that footing. This is asked\n"
            "        # before the status is looked at, because a claim that the\n"
            "        # parties happen to be disputing is still a claim and not a\n"
            "        # change order.\n"
            "        return Payability.A_CLAIM\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestThePayability::"
            "test_a_change_raised_after_completion_is_a_claim_even_if_disputed"
        ),
    ),
    Revert(
        name="X8 -- a lump sum was compared against the contract's unit rates",
        file="src/cho/engine.py",
        old=(
            "        if change_order.is_lump_sum:\n"
            "            # A lump sum is a lump sum. There is no rate on it to\n"
            "            # compare with the contract's rates and no markup to test\n"
            "            # against the contract's markup, and treating one as\n"
            "            # though it had a rate would invent a rate nobody wrote\n"
            "            # down. The duplicate-scope check is the one that applies\n"
            "            # to it, because that is about the work rather than the\n"
            "            # price of it.\n"
            "            findings.extend(_lump_sum_findings(contract, change_order))\n"
            "        else:\n"
            "            findings.extend(_line_findings(contract, change_order, policy))\n"
        ),
        new=(
            "        findings.extend(_line_findings(contract, change_order, policy))\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestTheLumpSum::"
            "test_a_lump_sum_is_not_compared_against_a_contract_rate"
        ),
    ),
    Revert(
        name="X9 -- a lump sum with no lines was priced at zero",
        file="src/cho/model.py",
        old=(
            "        if (\n"
            "            self.change_order.quantity is not None\n"
            "            and self.change_order.unit_rate is not None\n"
            "        ):\n"
            "            return self.change_order.quantity * self.change_order.unit_rate\n"
            "        return None\n"
        ),
        new=(
            "        if (\n"
            "            self.change_order.quantity is not None\n"
            "            and self.change_order.unit_rate is not None\n"
            "        ):\n"
            "            return self.change_order.quantity * self.change_order.unit_rate\n"
            "        return 0.0\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestTheLumpSum::"
            "test_a_lump_sum_with_no_lines_and_no_rate_has_no_priced_value"
        ),
    ),
    Revert(
        name="X10 -- a variation on contract scope was called a duplicate",
        file="src/cho/engine.py",
        old=(
            "    wanted = _scope_key(description)\n"
            "    if not wanted:\n"
            "        return None\n"
            "    for contract_line in contract.lines:\n"
            "        if _scope_key(contract_line.scope_item) == wanted:\n"
            "            return contract_line\n"
            "    return None\n"
        ),
        new=(
            "    wanted = set(_scope_key(description).split())\n"
            "    if not wanted:\n"
            "        return None\n"
            "    for contract_line in contract.lines:\n"
            "        other = set(_scope_key(contract_line.scope_item).split())\n"
            "        if not other:\n"
            "            continue\n"
            "        shared = wanted & other\n"
            "        if not shared:\n"
            "            continue\n"
            "        if len(shared) >= min(len(wanted), len(other)):\n"
            "            return contract_line\n"
            "    return None\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestTheDuplicatedScope::"
            "test_a_variation_on_contract_scope_is_not_a_duplicate"
        ),
    ),
    Revert(
        name="X11 -- a line priced below the contract was called a duplicate",
        file="src/cho/engine.py",
        old=(
            "    if priced < contract_cost:\n"
            "        # The owner is paying less on the change than the contract\n"
            "        # charged for the same work. That is a saving, and it is not a\n"
            "        # duplication: the owner is not paying twice. Calling it a\n"
            "        # duplicate would put a recovery on the book where there is\n"
            "        # none, and would take the eye off the saving.\n"
            "        return None\n"
        ),
        new=(
            "    if False:\n"
            "        # The owner is paying less on the change than the contract\n"
            "        # charged for the same work. That is a saving, and it is not a\n"
            "        # duplication: the owner is not paying twice. Calling it a\n"
            "        # duplicate would put a recovery on the book where there is\n"
            "        # none, and would take the eye off the saving.\n"
            "        return None\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestTheDuplicatedScope::"
            "test_a_line_cheaper_than_the_contract_is_a_saving_not_a_duplicate"
        ),
    ),
    Revert(
        name="X12 -- a line priced above the contract was called a duplicate as well",
        file="src/cho/engine.py",
        old=(
            "    if line.unit_rate > contract_line.unit_rate:\n"
            "        # The owner is paying *more* for the work than the contract\n"
        ),
        new=(
            "    if False:\n"
            "        # The owner is paying *more* for the work than the contract\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestTheRates::"
            "test_a_rate_materially_above_the_contract_is_a_finding"
        ),
    ),
    Revert(
        name="X13 -- the rate finding and the ceiling finding both carried money",
        file="src/cho/engine.py",
        old=(
            "    ceiling_rate = contract_line.unit_rate * policy.negotiated_rate_ceiling\n"
            "    if line.unit_rate > ceiling_rate:\n"
            "        # The ceiling has been breached. That is the finding, and it\n"
            "        # carries the money.\n"
            "        return None\n"
        ),
        new=(
            "    ceiling_rate = contract_line.unit_rate * policy.negotiated_rate_ceiling\n"
            "    if False:\n"
            "        # The ceiling has been breached. That is the finding, and it\n"
            "        # carries the money.\n"
            "        return None\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestTheRates::"
            "test_a_rate_over_the_ceiling_is_not_also_reported_as_over_the_contract_rate"
        ),
    ),
    Revert(
        name="X14 -- a saving that had been shared was called a finding",
        file="src/cho/engine.py",
        old=(
            "    if line.markup_applied >= allowed:\n"
            "        # The owner is carrying the contract's own markup, so the\n"
            "        # saving has been shared. Nothing to recover.\n"
            "        return None\n"
        ),
        new=(
            "    if False:\n"
            "        # The owner is carrying the contract's own markup, so the\n"
            "        # saving has been shared. Nothing to recover.\n"
            "        return None\n"
        ),
        also=[
            (
                "    share = saving * (allowed - line.markup_applied)\n",
                "    share = saving\n",
            ),
        ],
        caught_by=(
            "tests/test_cho_engine.py::TestTheRates::"
            "test_a_saving_that_was_shared_is_not_a_finding"
        ),
    ),
    Revert(
        name="X15 -- the severity was cut on the recoverable money alone",
        file="src/cho/engine.py",
        old=(
            "        severity=_severity_for(\n"
            "            recoverable + not_payable + contested, policy\n"
            "        ),\n"
        ),
        new=(
            "        severity=_severity_for(recoverable, policy),\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestTheSeverity::"
            "test_the_severity_counts_the_money_that_must_not_be_paid"
        ),
    ),
    Revert(
        name="X16 -- the headline total did not reconcile with the rows",
        file="src/cho/engine.py",
        old=(
            "    return (\n"
            "        total_recoverable(assessments)\n"
            "        + total_not_payable(assessments)\n"
            "        + total_contested(assessments)\n"
            "    )\n"
        ),
        new=(
            "    return (\n"
            "        total_recoverable(assessments)\n"
            "        + total_not_payable(assessments)\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestTheTotals::"
            "test_the_at_stake_total_reconciles_with_the_parts"
        ),
    ),
    Revert(
        name="X17 -- the totals did not say how many change orders they covered",
        file="src/cho/report.py",
        old=(
            "    co_count = len(assessments)\n"
        ),
        new=(
            "    co_count = 0\n"
        ),
        caught_by=(
            "tests/test_cho_report.py::TestTheHeadline::"
            "test_the_totals_say_how_many_change_orders_they_cover"
        ),
    ),
    Revert(
        name="X18 -- a change that has been paid was listed as needing attention",
        file="src/cho/report.py",
        old=(
            "        if assessment.payability is Payability.ALREADY_PAID:\n"
            "            # The money has gone and there is no decision left to make\n"
            "            # about it. It is not in the list because there is nothing\n"
            "            # for the reader to do here; the overcharge is in the\n"
            "            # totals above and in the change order's own block.\n"
            "            continue\n"
        ),
        new=(
            "        if False:\n"
            "            # The money has gone and there is no decision left to make\n"
            "            # about it. It is not in the list because there is nothing\n"
            "            # for the reader to do here; the overcharge is in the\n"
            "            # totals above and in the change order's own block.\n"
            "            continue\n"
        ),
        caught_by=(
            "tests/test_cho_report.py::TestTheAttentionList::"
            "test_it_does_not_list_a_change_order_that_has_been_paid"
        ),
    ),
    Revert(
        name="X19 -- the overcharge on a paid change was booked as a recovery",
        file="src/cho/engine.py",
        old=(
            "                overcharged += finding.amount\n"
            "            else:\n"
            "                if change_order.is_authorised and payability in (\n"
        ),
        new=(
            "                overcharged += finding.amount\n"
            "                recoverable += finding.amount\n"
            "            else:\n"
            "                if change_order.is_authorised and payability in (\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestTheTotals::"
            "test_the_overpaid_total_is_not_in_the_recoverable_total"
        ),
    ),
    Revert(
        name="X20 -- the executed-but-unauthorised change was not flagged as a dispute",
        file="src/cho/engine.py",
        old=(
            "        if change_order.status is CoStatus.EXECUTED:\n"
            "            # The work has been done and nobody authorised it. That is\n"
        ),
        new=(
            "        if False:\n"
            "            # The work has been done and nobody authorised it. That is\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestThePayability::"
            "test_an_executed_unauthorised_change_is_a_dispute"
        ),
    ),
    Revert(
        name="X21 -- the report did not say how much of a paid change had been over-charged",
        file="src/cho/report.py",
        old=(
            "    if assessment.overpaid > 0.0:\n"
            "        lines.append(f\"    overpaid         {_money(assessment.overpaid)}\")\n"
        ),
        new=(
            "    if False:\n"
            "        lines.append(f\"    overpaid         {_money(assessment.overpaid)}\")\n"
        ),
        caught_by=(
            "tests/test_cho_report.py::TestTheChangeOrderBlock::"
            "test_a_paid_change_order_shows_the_overcharge_separately"
        ),
    ),
    Revert(
        name="X22 -- the scope match was case sensitive",
        file="src/cho/engine.py",
        old=(
            "    cleaned = \"\".join(\n"
            "        ch.lower() if ch.isalnum() else \" \" for ch in text\n"
            "    ).split()\n"
        ),
        new=(
            "    cleaned = \"\".join(\n"
            "        ch if ch.isalnum() else \" \" for ch in text\n"
            "    ).split()\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestTheDuplicatedScope::"
            "test_the_same_scope_item_is_a_duplicate"
        ),
    ),
    Revert(
        name="X23 -- a change raised after the review date was on the book",
        file="src/cho/engine.py",
        old=(
            "        if as_at is None or change_order.submitted_on <= as_at\n"
        ),
        new=(
            "        if True\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestTheBook::"
            "test_a_change_raised_after_the_review_date_is_not_on_the_book"
        ),
    ),
    Revert(
        name=(
            "X24 -- an unauthorised change was booked as recoverable money "
            "because it was disputed"
        ),
        file="src/cho/engine.py",
        old=(
            "                if change_order.is_authorised and payability in (\n"
            "                    Payability.PAYABLE,\n"
            "                    Payability.DISPUTED,\n"
            "                ):\n"
            "                    recoverable += finding.amount\n"
        ),
        new=(
            "                if payability in (\n"
            "                    Payability.PAYABLE,\n"
            "                    Payability.DISPUTED,\n"
            "                ):\n"
            "                    recoverable += finding.amount\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestThePayability::"
            "test_an_executed_unauthorised_change_is_not_a_recovery"
        ),
    ),
    Revert(
        name=(
            "X25 -- a change order naming another contract was priced "
            "against this one"
        ),
        file="src/cho/engine.py",
        old=(
            "    if change_order.contract_id != contract.contract_id:\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_cho_engine.py::TestThePayability::"
            "test_a_change_order_on_another_contract_is_not_priced_here"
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
