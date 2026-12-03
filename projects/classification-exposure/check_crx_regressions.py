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

    #: The single test that must fail on this revert.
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
                f"{self.name}: the anchor appears {text.count(self.old)} times in "
                f"{self.file}, so the revert is not safe to apply"
            )
        text = text.replace(self.old, self.new)
        for old, new in self.also:
            if text.count(old) != 1:
                raise AssertionError(
                    f"{self.name}: the second anchor appears {text.count(old)} times"
                )
            text = text.replace(old, new)
        target.write_text(text)

        for other_file, old, new in self.also_in:
            other = root / other_file
            other_text = other.read_text()
            if other_text.count(old) != 1:
                raise AssertionError(
                    f"{self.name}: the anchor in {other_file} appears "
                    f"{other_text.count(old)} times"
                )
            other.write_text(other_text.replace(old, new))




#: The defects found while building this project.
REVERTS: list[Revert] = [
    Revert(
        name="X1 -- a ruling about another product was applied to every product",
        file="src/crx/engine.py",
        old=(
            "    return [ruling for ruling in book.rulings if ruling.concerns(product)]\n"
        ),
        new=(
            "    return list(book.rulings)\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheRulings::"
            "test_a_ruling_about_another_product_says_nothing"
        ),
    ),
    Revert(
        name="X2 -- a ruling with no subject was treated as about everything",
        file="src/crx/model.py",
        old=(
            "def _same_goods(left: str, right: str) -> bool:\n"
            "    \"\"\"Whether two descriptions are about the same goods.\"\"\"\n"
            "    return _words(left) == _words(right)\n"
        ),
        new=(
            "def _same_goods(left: str, right: str) -> bool:\n"
            "    \"\"\"Whether two descriptions are about the same goods.\"\"\"\n"
            "    if not left or not right:\n"
            "        return True\n"
            "    return _words(left) == _words(right)\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheRulings::"
            "test_a_ruling_with_no_subject_is_about_nothing"
        ),
    ),
    Revert(
        name="X3 -- money paid above what was owed was reported as money at risk",
        file="src/crx/engine.py",
        old=(
            "    underpaid = duty_correct - duty_paid\n"
            "    if underpaid > 0.0:\n"
            "        exposure = underpaid * policy.challenge_success_rate\n"
            "    else:\n"
            "        exposure = 0.0\n"
        ),
        new=(
            "    difference = duty_paid - duty_correct\n"
            "    if difference > 0.0:\n"
            "        exposure = difference * policy.challenge_success_rate\n"
            "    else:\n"
            "        exposure = -difference\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheExposure::"
            "test_money_paid_above_what_was_owed_is_not_exposure"
        ),
    ),
    Revert(
        name="X4 -- money paid below what was owed was reported as safe",
        file="src/crx/engine.py",
        old=(
            "    underpaid = duty_correct - duty_paid\n"
            "    if underpaid > 0.0:\n"
            "        exposure = underpaid * policy.challenge_success_rate\n"
            "    else:\n"
            "        exposure = 0.0\n"
        ),
        new=(
            "    underpaid = duty_correct - duty_paid\n"
            "    if underpaid > 0.0:\n"
            "        exposure = 0.0\n"
            "    else:\n"
            "        exposure = 0.0\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheExposure::"
            "test_money_paid_below_what_was_owed_is_exposure"
        ),
    ),
    Revert(
        name="X5 -- the money a ruling settles did not count what was overpaid",
        file="src/crx/engine.py",
        old=(
            "        recoverable = max(0.0, duty_paid - duty_correct)\n"
            "        at_stake = exposure + recoverable\n"
        ),
        new=(
            "        at_stake = exposure\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheRulingWorthGetting::"
            "test_the_money_a_ruling_settles_includes_what_was_overpaid"
        ),
    ),
    Revert(
        name="X6 -- a stale classification could reach the top of the list on its own",
        file="src/crx/engine.py",
        old=(
            "    if annual_value >= policy.critical_value:\n"
            "        return Severity.CRITICAL if misstated else Severity.MEDIUM\n"
        ),
        new=(
            "    if annual_value >= policy.critical_value:\n"
            "        return Severity.CRITICAL\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheSeverity::"
            "test_a_stale_classification_alone_does_not_reach_the_top"
        ),
    ),
    Revert(
        name="X7 -- a misstatement on a big product no longer reached the top",
        file="src/crx/engine.py",
        old=(
            "    if annual_value >= policy.critical_value:\n"
            "        return Severity.CRITICAL if misstated else Severity.MEDIUM\n"
        ),
        new=(
            "    if annual_value >= policy.critical_value:\n"
            "        return Severity.MEDIUM\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheSeverity::"
            "test_a_misstatement_on_a_big_product_still_reaches_the_top"
        ),
    ),
    Revert(
        name="X8 -- the business was told to get a ruling it already had",
        file="src/crx/engine.py",
        old=(
            "    already_ruled = bool(_rulings_for(book, product))\n"
        ),
        new=(
            "    already_ruled = False\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheBindingRuling::"
            "test_a_product_that_already_has_a_ruling_does_not_need_another"
        ),
    ),
    Revert(
        name="X9 -- a product with a wide spread and no ruling was not flagged",
        file="src/crx/engine.py",
        old=(
            "        spread = abs(classification.rate - classification.alternative_rate)\n"
            "        if spread >= policy.ruling_worth_minimum_spread and not "
            "product.has_binding_ruling:\n"
        ),
        new=(
            "        spread = abs(classification.rate - classification.alternative_rate)\n"
            "        if False and spread >= policy.ruling_worth_minimum_spread and not "
            "product.has_binding_ruling:\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheBindingRuling::"
            "test_a_wide_spread_with_no_ruling_is_a_risk"
        ),
    ),
    Revert(
        name="X10 -- a product the business holds a ruling on was told to get one",
        file="src/crx/engine.py",
        old=(
            "and not product.has_binding_ruling:\n"
        ),
        new=(
            "and True:\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheBindingRuling::"
            "test_a_product_the_business_holds_a_ruling_on_does_not_need_another"
        ),
    ),
    Revert(
        name="X11 -- a product that had changed was not flagged",
        file="src/crx/engine.py",
        old=(
            "    if product.changed_since_classification:\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheProduct::"
            "test_a_product_that_has_changed_is_a_risk"
        ),
    ),
    Revert(
        name="X12 -- a description that had drifted was not flagged",
        file="src/crx/engine.py",
        old=(
            "    if not _description_matches(product.description, "
            "product.classified_description):\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheProduct::"
            "test_a_description_that_has_drifted_is_a_risk"
        ),
    ),
    Revert(
        name="X13 -- a product with several uses was not flagged",
        file="src/crx/engine.py",
        old=(
            "    if product.other_uses:\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheProduct::"
            "test_a_product_with_several_uses_is_a_risk"
        ),
    ),
    Revert(
        name="X14 -- an old classification was not flagged",
        file="src/crx/engine.py",
        old=(
            "    if age_days > policy.classification_horizon_days:\n"
        ),
        new=(
            "    if False:\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheAge::"
            "test_an_old_classification_is_a_risk"
        ),
    ),
    Revert(
        name="X15 -- the horizon was not the business's to set",
        file="src/crx/engine.py",
        old=(
            "    if age_days > policy.classification_horizon_days:\n"
        ),
        new=(
            "    if age_days > 1095:\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheAge::"
            "test_the_horizon_is_the_businesss_to_set"
        ),
    ),
    Revert(
        name="X16 -- the spread that counts was not the business's to set",
        file="src/crx/engine.py",
        old=(
            "        if spread >= policy.ruling_worth_minimum_spread and not "
            "product.has_binding_ruling:\n"
        ),
        new=(
            "        if spread >= 0.01 and not product.has_binding_ruling:\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheBindingRuling::"
            "test_the_spread_that_counts_is_the_businesss_to_set"
        ),
    ),
    Revert(
        name="X17 -- the chance of a challenge was not applied",
        file="src/crx/engine.py",
        old=(
            "        exposure = underpaid * policy.challenge_success_rate\n"
        ),
        new=(
            "        exposure = underpaid\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheExposure::"
            "test_the_exposure_is_the_shortfall_times_the_chance_of_a_challenge"
        ),
    ),
    Revert(
        name="X18 -- a code with no alternative was treated as though it had one",
        file="src/crx/engine.py",
        old=(
            "    if classification.alternative_rate is None:\n"
            "        # Nothing else is known about this code, so nothing is claimed\n"
            "        # about what it should have cost.\n"
            "        return duty_paid, duty_paid, 0.0\n"
        ),
        new=(
            "    if classification.alternative_rate is None:\n"
            "        return duty_paid, 0.0, duty_paid\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheDuty::"
            "test_a_code_with_no_alternative_says_nothing_about_the_right_duty"
        ),
    ),
    Revert(
        name="X19 -- a product with no value was given a duty anyway",
        file="src/crx/engine.py",
        old=(
            "        annual_value = max(0.0, book.value_by_product.get(product.name, 0.0))\n"
        ),
        new=(
            "        annual_value = book.value_by_product.get(product.name, 0.0)\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheDuty::"
            "test_a_negative_value_is_taken_as_nothing"
        ),
    ),
    Revert(
        name="X20 -- the page called overpaid money money at risk",
        file="src/crx/report.py",
        old=(
            "    lines.append(\n"
            "        f\"  {_money(total_underpaid(assessments))} of duty was paid below "
            "what was owed\"\n"
            "    )\n"
            "    lines.append(\n"
            "        f\"  {_money(total_exposure(assessments))} of that is at risk if the \"\n"
            "        f\"authority finds the classifications wrong\"\n"
            "    )\n"
            "    lines.append(\n"
            "        f\"  {_money(total_overpaid(assessments))} of duty was paid above "
            "what was owed\"\n"
            "    )\n"
        ),
        new=(
            "    lines.append(\n"
            "        f\"  {_money(total_exposure(assessments))} of duty is at risk from a \"\n"
            "        f\"classification that does not hold\"\n"
            "    )\n"
            "    lines.append(\n"
            "        f\"  {_money(total_underpaid(assessments))} of duty was paid below "
            "what was owed\"\n"
            "    )\n"
            "    lines.append(\n"
            "        f\"  {_money(total_overpaid(assessments))} of duty was paid above "
            "what was owed\"\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_crx_report.py::TestTheBook::"
            "test_the_book_leads_with_the_money_that_is_owed"
        ),
    ),
    Revert(
        name="X21 -- the page asked for a ruling the business already had",
        file="src/crx/report.py",
        old=(
            "            if assessment.ruling_worth_getting and not already_asked:\n"
        ),
        new=(
            "            if assessment.ruling_worth_getting:\n"
        ),
        caught_by=(
            "tests/test_crx_report.py::TestTheBook::"
            "test_the_book_does_not_ask_for_a_ruling_twice"
        ),
    ),
    Revert(
        name="X22 -- the page showed a heading with nothing under it",
        file="src/crx/report.py",
        old=(
            "    if with_work:\n"
            "        lines.append(\"WHAT NEEDS ATTENTION\")\n"
        ),
        new=(
            "    if True:\n"
            "        lines.append(\"WHAT NEEDS ATTENTION\")\n"
        ),
        caught_by=(
            "tests/test_crx_report.py::TestTheBook::"
            "test_a_book_with_no_risks_does_not_list_what_needs_attention"
        ),
    ),
    Revert(
        name="X23 -- the block did not say how much was underpaid",
        file="src/crx/report.py",
        old=(
            "    if shortfall > 0.0:\n"
            "        lines.append(f\"    underpaid by        {_money(shortfall)}\")\n"
            "        lines.append(f\"    at risk             "
            "{_money(assessment.exposure)}\")\n"
        ),
        new=(
            "    if shortfall > 0.0:\n"
            "        pass\n"
        ),
        caught_by=(
            "tests/test_crx_report.py::TestTheProductBlock::"
            "test_the_block_says_how_much_was_underpaid"
        ),
    ),
    Revert(
        name="X24 -- the block did not say how much was overpaid",
        file="src/crx/report.py",
        old=(
            "    if excess > 0.0:\n"
            "        lines.append(f\"    overpaid by         {_money(excess)}\")\n"
        ),
        new=(
            "    if False:\n"
            "        pass\n"
        ),
        caught_by=(
            "tests/test_crx_report.py::TestTheProductBlock::"
            "test_the_block_says_how_much_was_overpaid"
        ),
    ),
    Revert(
        name="X25 -- the page listed a product once per risk",
        file="src/crx/report.py",
        old=(
            "            kinds = \", \".join(risk.kind.value for risk in assessment.risks)\n"
            "            severity = assessment.risks[0].severity.value\n"
            "            value = _money(assessment.annual_value)\n"
            "            lines.append(f\"  {assessment.product.name}  {value}  "
            "{severity}  {kinds}\")\n"
        ),
        new=(
            "            for risk in assessment.risks:\n"
            "                severity = risk.severity.value\n"
            "                value = _money(assessment.annual_value)\n"
            "                lines.append(\n"
            "                    f\"  {assessment.product.name}  {value}  {severity}  "
            "{risk.kind.value}\"\n"
            "                )\n"
        ),
        caught_by=(
            "tests/test_crx_report.py::TestTheBook::"
            "test_the_book_lists_a_product_once"
        ),
    ),
    Revert(
        name="X26 -- the block did not show every risk",
        file="src/crx/report.py",
        old=(
            "    if assessment.risks:\n"
            "        for risk in assessment.risks:\n"
            "            lines.append(f\"    risk                {risk.kind.value}\")\n"
        ),
        new=(
            "    if assessment.risks:\n"
            "        for risk in assessment.risks[:1]:\n"
            "            lines.append(f\"    risk                {risk.kind.value}\")\n"
        ),
        caught_by=(
            "tests/test_crx_report.py::TestTheRisks::"
            "test_the_block_shows_every_risk"
        ),
    ),
    Revert(
        name="X27 -- a ruling about another product was shown in the block",
        file="src/crx/engine.py",
        old=(
            "    return [ruling for ruling in book.rulings if ruling.concerns(product)]\n"
        ),
        new=(
            "    return list(book.rulings)\n"
        ),
        caught_by=(
            "tests/test_crx_report.py::TestTheRisks::"
            "test_a_ruling_about_another_product_is_not_reported"
        ),
    ),
    Revert(
        name="X28 -- the same ruling that gives the code was called a contradiction",
        file="src/crx/engine.py",
        old=(
            "        if ruling.classification == product.classification:\n"
            "            continue\n"
        ),
        new=(
            "        if False:\n"
            "            continue\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheRulings::"
            "test_a_ruling_that_gives_the_same_code_is_not_a_contradiction"
        ),
    ),
    Revert(
        name="X29 -- a ruling the business already holds was worth buying again",
        file="src/crx/engine.py",
        old=(
            "            and at_stake > book.policy.ruling_cost\n"
            "            and not already_has_ruling\n"
        ),
        new=(
            "            and at_stake > book.policy.ruling_cost\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheRulingTheBusinessAlreadyHas::"
            "test_a_ruling_is_not_worth_getting_when_the_business_already_has_one"
        ),
    ),
    Revert(
        name="X30 -- money paid above what was owed was never claimed",
        file="src/crx/engine.py",
        old=(
            "            if recoverable > 0.0:\n"
            "                risks.append(\n"
            "                    Risk(\n"
            "                        kind=RiskKind.OVERPAID_DUTY,\n"
        ),
        new=(
            "            if False:\n"
            "                risks.append(\n"
            "                    Risk(\n"
            "                        kind=RiskKind.OVERPAID_DUTY,\n"
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheOverpaidDuty::test_an_overpayment_is_a_risk"
        ),
    ),
    Revert(
        name="X31 -- the overpayment was reported but never told to be claimed",
        file="src/crx/engine.py",
        old=(
            '                            f"Claim back the {recoverable:,.2f} of duty paid above "\n'
            '                            f"what was owed, by claiming the difference on the "\n'
        ),
        new=(
            '                            f"Note the {recoverable:,.2f} of duty paid above "\n'
            '                            f"what was owed, which is a figure only. "\n'
        ),
        caught_by=(
            "tests/test_crx_engine.py::TestTheOverpaidDuty::test_the_risk_says_to_claim_it"
        ),
    ),
]


def _noticed(output: str) -> bool:
    """Whether a test actually noticed, as opposed to the suite breaking.

    A revert that leaves the source unimportable produces a collection
    ERROR. That is not a test noticing the defect: it is the checker
    breaking, and it would count as guarded for every defect it
    touched. Only a FAILED test counts.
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
