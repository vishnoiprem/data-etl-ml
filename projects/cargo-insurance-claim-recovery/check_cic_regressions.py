#!/usr/bin/env python3
"""Prove the tests guard something.

Each entry undoes one decision the code makes. The suite must FAIL
when the decision is undone. A revert that passes silently proves
nothing, and the cure is always to find out why the fixture did not
isolate the rule -- never to weaken the assertion.

Run it with no arguments.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "cic"
ENGINE = SRC / "engine.py"
REPORT = SRC / "report.py"
MODEL = SRC / "model.py"
INIT = SRC / "__init__.py"

PYTEST = [sys.executable, "-m", "pytest", "-p", "no:cacheprovider"]


@dataclass
class Revert:
    """One decision, undone."""

    #: What the revert is called.
    name: str

    #: The file it changes.
    path: Path

    #: The text it replaces.
    old: str

    #: What it replaces it with.
    new: str

    #: The one test that must fail when this revert is applied.
    test: str

    #: More changes to the same file.
    also: tuple[tuple[str, str], ...] = field(default_factory=tuple)

    #: Changes to other files, as (path, old, new).
    also_in: tuple[tuple[Path, str, str], ...] = field(default_factory=tuple)


REVERTS = (
    Revert(
        name="the shortfall counts a claim that was never filed",
        path=ENGINE,
        old=(
            "    shortfall = 0.0\n"
            "    if claim.status is not Status.PAID:\n"
            "        if not covered:"
        ),
        new=(
            "    shortfall = 0.0\n"
            "    if True:\n"
            "        if claim.filed_on is None:\n"
            "            shortfall = max(0.0, claim.claimed_amount)\n"
            "        elif not covered:"
        ),
        test=(
            "tests/test_cic_engine.py::"
            "TestTheShortfall::"
            "test_an_unfiled_claim_has_not_lost_anything"
        ),
    ),
    Revert(
        name="a paid claim is counted as money lost",
        path=ENGINE,
        old=(
            "    if claim.status is not Status.PAID:\n"
            "        if not covered:"
        ),
        new=(
            "    if True:\n"
            "        if not covered:"
        ),
        test="tests/test_cic_engine.py::TestTheShortfall::test_a_paid_claim_has_not_lost_anything",
    ),
    Revert(
        name="the severity is cut on what is recoverable rather than what is at stake",
        path=ENGINE,
        old=(
            "    return replace(assessment, severity="
            "_severity_for(assessment.amount_at_stake, policy))"
        ),
        new=(
            "    return replace(assessment, severity="
            "_severity_for(assessment.recoverable_amount, policy))"
        ),
        test=(
            "tests/test_cic_engine.py::"
            "TestTheSeverity::"
            "test_an_unfiled_claim_of_real_value_is_not_none"
        ),
    ),
    Revert(
        name="the severity band is cut on the goods value rather than the ceiling",
        path=ENGINE,
        old=(
            "    at_stake = ceiling if covered else 0.0"
        ),
        new=(
            "    at_stake = claim.goods_value if covered else 0.0"
        ),
        test=(
            "tests/test_cic_engine.py::"
            "TestTheGoodsValueIsTheCeiling::"
            "test_the_band_is_cut_on_the_ceiling_and_not_on_the_goods_value"
        ),
    ),
    Revert(
        name="a paid claim still has money at stake",
        path=ENGINE,
        old=(
            "    elif claim.status is Status.PAID:\n"
            "        # The claim was settled. The money came in. There is nothing\n"
            "        # left at stake on it and nothing left to do.\n"
            "        at_stake = 0.0\n"
            "    elif declined:"
        ),
        new=(
            "    elif False:\n"
            "        pass\n"
            "    elif declined:"
        ),
        test="tests/test_cic_engine.py::TestTheSeverity::test_a_paid_claim_has_nothing_at_stake",
    ),
    Revert(
        name="a declined claim still has money at stake",
        path=ENGINE,
        old=(
            "    elif declined:\n"
            "        # The insurer has refused this one. Nothing is at stake on it:\n"
            "        # the claim was made and it was turned down.\n"
            "        at_stake = 0.0\n"
        ),
        new="",
        test=(
            "tests/test_cic_engine.py::"
            "TestTheResolution::"
            "test_a_declined_claim_has_nothing_at_stake"
        ),
    ),
    Revert(
        name="a declined claim is pressed for payment",
        path=ENGINE,
        old=(
            "    if claim.status is Status.DECLINED:\n"
            "        # The insurer has already refused it. There is nothing left to\n"
            "        # do about this claim unless there is a fresh reason to appeal,\n"
            "        # and the tool has no way of knowing that.\n"
            "        return Resolution.NOTHING_TO_DO\n"
        ),
        new="",
        test="tests/test_cic_engine.py::TestTheResolution::test_a_declined_claim_has_nothing_to_do",
    ),
    Revert(
        name="the lead days are hardcoded rather than read from the policy",
        path=ENGINE,
        old=(
            "        and 0 <= a.days_to_deadline <= policy.lead_days"
        ),
        new=(
            "        and 0 <= a.days_to_deadline <= 14"
        ),
        test=(
            "tests/test_cic_engine.py::"
            "TestTheClaimsThatFallDue::"
            "test_the_lead_days_come_from_the_policy"
        ),
    ),
    Revert(
        name="the filing days are hardcoded rather than read from the policy",
        path=ENGINE,
        old=(
            "    deadline = claim.loss_on.toordinal() + policy.filing_days\n"
            "    days_to_deadline = deadline - policy.as_at.toordinal()"
        ),
        new=(
            "    deadline = claim.loss_on.toordinal() + 30\n"
            "    days_to_deadline = deadline - policy.as_at.toordinal()"
        ),
        test=(
            "tests/test_cic_engine.py::"
            "TestTheFilingDeadline::"
            "test_the_filing_days_come_from_the_policy"
        ),
    ),
    Revert(
        name="the remedy cost is hardcoded rather than read from the policy",
        path=ENGINE,
        old=(
            "    return sum(policy.remedy_cost for a in assessments if a.amount_at_stake > 0.0)"
        ),
        new=(
            "    return sum(500.0 for a in assessments if a.amount_at_stake > 0.0)"
        ),
        test="tests/test_cic_engine.py::TestTheBook::test_the_remedy_cost_comes_from_the_policy",
    ),
    Revert(
        name="the remedy cost is charged on claims that cannot be recovered",
        path=ENGINE,
        old=(
            "    return sum(policy.remedy_cost for a in assessments if a.amount_at_stake > 0.0)"
        ),
        new=(
            "    return sum(policy.remedy_cost for a in assessments)"
        ),
        test=(
            "tests/test_cic_engine.py::"
            "TestTheBook::"
            "test_the_remedy_cost_is_only_for_claims_worth_putting_right"
        ),
    ),
    Revert(
        name="the worst severity is taken over the claims that recover something",
        path=ENGINE,
        old=(
            "    action = [a for a in assessments if a.amount_at_stake > 0.0]"
        ),
        new=(
            "    action = recoverable_claims(assessments)"
        ),
        test=(
            "tests/test_cic_engine.py::"
            "TestTheBook::"
            "test_the_worst_severity_counts_a_claim_that_is_not_filed"
        ),
    ),
    Revert(
        name="a packing error is treated as a covered loss",
        path=ENGINE,
        old=(
            "    if claim.cause is Cause.PACKING_ERROR:\n"
            "        return False\n"
        ),
        new="",
        test=(
            "tests/test_cic_engine.py::"
            "TestTheCauseDecidesCoverage::"
            "test_a_packing_error_is_not_covered"
        ),
    ),
    Revert(
        name="the goods value is not the ceiling on what can be recovered",
        path=ENGINE,
        old=(
            "    ceiling = min(claim.claimed_amount, claim.goods_value)"
        ),
        new=(
            "    ceiling = claim.claimed_amount"
        ),
        test=(
            "tests/test_cic_engine.py::"
            "TestTheGoodsValueIsTheCeiling::"
            "test_a_claim_cannot_recover_more_than_the_goods_were_worth"
        ),
    ),
    Revert(
        name="weak evidence is enough to hold up a claim",
        path=ENGINE,
        old=(
            "    return claim.evidence in (Evidence.PARTIAL, Evidence.STRONG)"
        ),
        new=(
            "    return claim.evidence in (Evidence.WEAK, Evidence.PARTIAL, Evidence.STRONG)"
        ),
        test=(
            "tests/test_cic_engine.py::"
            "TestTheEvidence::"
            "test_a_claim_with_weak_evidence_does_not_hold_up"
        ),
    ),
    Revert(
        name="a claim with no papers is allowed to hold up",
        path=ENGINE,
        old=(
            "    if _missing_documents(claim, policy):\n"
            "        return False\n"
        ),
        new="",
        test=(
            "tests/test_cic_engine.py::"
            "TestTheEvidence::"
            "test_a_claim_with_no_papers_does_not_hold_up"
        ),
    ),
    Revert(
        name="the papers each loss needs are not read from the policy",
        path=ENGINE,
        old=(
            "    for kind, documents in policy.required_documents:\n"
            "        if kind is claim.kind:\n"
            "            return documents\n"
        ),
        new="",
        test=(
            "tests/test_cic_engine.py::"
            "TestTheEvidence::"
            "test_the_papers_needed_come_from_the_policy"
        ),
    ),
    Revert(
        name="a claim filed on the deadline is treated as late",
        path=ENGINE,
        old=(
            "        filed_in_time = claim.filed_on.toordinal() <= deadline"
        ),
        new=(
            "        filed_in_time = claim.filed_on.toordinal() < deadline"
        ),
        test=(
            "tests/test_cic_engine.py::"
            "TestTheFilingDeadline::"
            "test_a_claim_filed_on_the_deadline_is_in_time"
        ),
    ),
    Revert(
        name="an unfiled claim past its deadline is still recoverable",
        path=ENGINE,
        old=(
            "        and filed_in_time\n"
            "        and not declined\n"
            "        and evidence_holds\n"
            "        and claim.status is not Status.PAID"
        ),
        new=(
            "        and not declined\n"
            "        and claim.status is not Status.PAID"
        ),
        test=(
            "tests/test_cic_engine.py::"
            "TestTheFilingDeadline::"
            "test_an_unfiled_claim_with_the_window_closed_is_not_recoverable"
        ),
    ),
    Revert(
        name="an unfiled claim is not put right at all",
        path=ENGINE,
        old=(
            "    if claim.filed_on is None:\n"
            "        deadline = claim.loss_on.toordinal() + policy.filing_days\n"
            "        if deadline < policy.as_at.toordinal():\n"
            "            # The window has closed. The money is not recoverable,\n"
            "            # whatever else is true of the claim.\n"
            "            return Resolution.DO_NOT_CLAIM\n"
            "        return Resolution.FILE_WITHIN_THE_DEADLINE"
        ),
        new=(
            "    if claim.filed_on is None:\n"
            "        return Resolution.DO_NOT_CLAIM"
        ),
        test=(
            "tests/test_cic_engine.py::"
            "TestTheResolution::"
            "test_an_unfiled_claim_with_time_left_is_to_be_filed"
        ),
    ),
    Revert(
        name="a late claim is not resubmitted",
        path=ENGINE,
        old=(
            "    if not filed_in_time:\n"
            "        return Resolution.RESUBMIT_THE_CLAIM\n"
        ),
        new="",
        test="tests/test_cic_engine.py::TestTheResolution::test_a_late_claim_is_to_be_resubmitted",
    ),
    Revert(
        name="the report calls an unfiled claim money that cannot be recovered",
        path=REPORT,
        old=(
            "            f\"    {_money(assessment.amount_at_stake)} is at stake and can \"\n"
            "            f\"still be recovered. Nothing has been recovered yet because \"\n"
            "            f\"{why}. \""
        ),
        new=(
            "            f\"    {_money(assessment.shortfall_amount)} of the money claimed \"\n"
            "            f\"cannot be recovered. \""
        ),
        test=(
            "tests/test_cic_report.py::"
            "TestTheMoneyIsNotConfused::"
            "test_an_unfiled_claim_is_said_to_be_at_stake"
        ),
    ),
    Revert(
        name="the report tells an uncovered claim about the filing deadline",
        path=REPORT,
        old=(
            "    if not assessment.covered or assessment.declined:\n"
            "        pass\n"
            "    elif assessment.days_late:"
        ),
        new=(
            "    if assessment.days_late:"
        ),
        test=(
            "tests/test_cic_report.py::"
            "TestTheUncoveredClaim::"
            "test_it_does_not_talk_about_a_filing_deadline"
        ),
    ),
    Revert(
        name="the report shows the days to the deadline for an uncovered claim",
        path=REPORT,
        old=(
            "    if assessment.covered:\n"
            "        lines.append(f\"    days to deadline {assessment.days_to_deadline}\")"
        ),
        new=(
            "    lines.append(f\"    days to deadline {assessment.days_to_deadline}\")"
        ),
        test=(
            "tests/test_cic_report.py::"
            "TestTheUncoveredClaim::"
            "test_it_does_not_show_a_days_to_deadline_figure"
        ),
    ),
    Revert(
        name="the report says the policy does not cover it twice",
        path=REPORT,
        old=(
            "    else:\n"
            "        lines.append(\n"
            "            f\"    The loss was caused by {_cause_text(claim.cause)}. \"\n"
            "            f\"The goods were worth {_money(claim.goods_value)}, so that is \"\n"
            "            f\"the most the claim can recover, and the policy covers it.\"\n"
            "        )\n"
            "\n"
            "    if not assessment.covered or assessment.declined:"
        ),
        new=(
            "    else:\n"
            "        lines.append(\n"
            "            f\"    The loss was caused by {claim.cause.value.replace('_', ' ')}. \"\n"
            "            f\"The goods were worth {_money(claim.goods_value)}, so that is \"\n"
            "            f\"the most the claim can recover, and the policy covers it.\"\n"
            "        )\n"
            "\n"
            "    if not assessment.covered:\n"
            "        lines.append(\"    The policy does not cover this loss.\")\n"
            "\n"
            "    if not assessment.covered or assessment.declined:"
        ),
        test=(
            "tests/test_cic_report.py::"
            "TestTheUncoveredClaim::"
            "test_it_does_not_say_the_policy_does_not_cover_it_twice"
        ),
    ),
    Revert(
        name="the falling due list shows what is recovered rather than what is at stake",
        path=REPORT,
        old=(
            "                f\"    {a.claim.reference}  {_money(a.amount_at_stake)}  \""
        ),
        new=(
            "                f\"    {a.claim.reference}  {_money(a.recoverable_amount)}  \""
        ),
        test=(
            "tests/test_cic_report.py::"
            "TestTheFallingDue::"
            "test_it_shows_what_is_at_stake_not_what_is_recovered"
        ),
    ),
    Revert(
        name="the resolutions heading is written twice",
        path=REPORT,
        old=(
            "    lines.append(_RESOLUTION_MEANINGS)"
        ),
        new=(
            "    lines.append(\"WHAT THE RESOLUTIONS MEAN\")\n"
            "    lines.append(_RESOLUTION_MEANINGS)"
        ),
        test="tests/test_cic_report.py::TestTheHeadings::test_the_resolutions_heading_appears_once",
    ),
    Revert(
        name="the severities heading is written twice",
        path=REPORT,
        old=(
            "    lines.append(_SEVERITY_MEANINGS)"
        ),
        new=(
            "    lines.append(\"WHAT THE SEVERITIES MEAN\")\n"
            "    lines.append(_SEVERITY_MEANINGS)"
        ),
        test="tests/test_cic_report.py::TestTheHeadings::test_the_severities_heading_appears_once",
    ),
    Revert(
        name="a declined claim is buried with the claims that need work",
        path=REPORT,
        old=(
            "            and a.claim.status is not Status.DECLINED\n"
        ),
        new="",
        test=(
            "tests/test_cic_report.py::"
            "TestTheDeclinedClaim::"
            "test_it_is_not_in_the_section_for_claims_that_need_work"
        ),
    ),
    Revert(
        name="the report says to file a claim that was already filed",
        path=REPORT,
        old=(
            "    if resolution is Resolution.PRESS_THE_CLAIM:\n"
            "        return (\n"
            "            \"Press the claim with the insurer for payment. The papers are in \"\n"
            "            \"order and the claim was filed in time, so it is ready to be paid\"\n"
            "        )"
        ),
        new=(
            "    if resolution is Resolution.PRESS_THE_CLAIM:\n"
            "        return (\n"
            "            \"File the claim with the insurer. The papers are in \"\n"
            "            \"order and the claim was filed in time, so it is ready to be paid\"\n"
            "        )"
        ),
        test=(
            "tests/test_cic_report.py::"
            "TestTheClaimThatHoldsUp::"
            "test_it_says_to_press_the_claim_not_to_file_it"
        ),
    ),
    Revert(
        name="the instruction for a claim is not indented",
        path=REPORT,
        old=(
            "            lines.append(f\"    {_instruction(assessment.resolution)}.\")"
        ),
        new=(
            "            lines.append(_instruction(assessment.resolution))"
        ),
        test=(
            "tests/test_cic_report.py::"
            "TestTheUncoveredClaim::"
            "test_a_claim_with_nothing_left_s_instruction_is_indented"
        ),
    ),
    Revert(
        name="the severities are explained in terms of what is recoverable",
        path=REPORT,
        old=(
            "      More than the critical value is at stake. These have to be worked\n"
            "      first."
        ),
        new=(
            "      More than the critical value is recoverable. These have to be worked\n"
            "      first."
        ),
        test=(
            "tests/test_cic_report.py::"
            "TestTheExplanations::"
            "test_the_severities_are_explained_in_terms_of_money_at_stake"
        ),
    ),
    Revert(
        name="the glossary does not say that a declined claim has nothing to do",
        path=REPORT,
        old=(
            "      The claim is settled, it has been declined, or it does not apply to\n"
            "      this business.\"\"\""
        ),
        new=(
            "      The claim is settled, or it does not apply to this business.\"\"\""
        ),
        test=(
            "tests/test_cic_report.py::"
            "TestTheExplanations::"
            "test_nothing_to_do_covers_a_declined_claim"
        ),
    ),
    Revert(
        name="a claim that is waiting on papers recovers money anyway",
        path=ENGINE,
        old=(
            "        and evidence_holds\n"
            "        and claim.status is not Status.PAID"
        ),
        new=(
            "        and claim.status is not Status.PAID"
        ),
        test=(
            "tests/test_cic_engine.py::"
            "TestTheEvidence::"
            "test_a_claim_that_is_waiting_on_papers_recovers_nothing_yet"
        ),
    ),
    Revert(
        name="the report says an unfiled claim is waiting on papers",
        path=REPORT,
        old=(
            "        if claim.filed_on is None:\n"
            "            why = \"the claim has not been filed\"\n"
            "        else:\n"
            "            why = \"the papers and the evidence are not yet in order\""
        ),
        new=(
            "        why = \"the papers and the evidence are not yet in order\""
        ),
        test=(
            "tests/test_cic_report.py::"
            "TestTheMoneyIsNotConfused::"
            "test_an_unfiled_claim_says_it_has_not_been_filed"
        ),
    ),
    Revert(
        name="the cause is shown as a raw label",
        path=REPORT,
        old=(
            "            f\"    The loss was caused by {_cause_text(claim.cause)}. \"\n"
            "            f\"The goods were worth {_money(claim.goods_value)}, so that is \"\n"
            "            f\"the most the claim can recover, and the policy covers it.\""
        ),
        new=(
            "            f\"    The loss was caused by {claim.cause.value}. \"\n"
            "            f\"The goods were worth {_money(claim.goods_value)}, so that is \"\n"
            "            f\"the most the claim can recover, and the policy covers it.\""
        ),
        test="tests/test_cic_report.py::TestTheCauseWording::test_a_storm_is_a_storm",
    ),
    Revert(
        name="the headline counts money that was paid as money lost",
        path=REPORT,
        old=(
            "        f\"{_money(shortfall)} has been lost for good. \""
        ),
        new=(
            "        f\"{_money(shortfall)} cannot be recovered at all. \""
        ),
        test=(
            "tests/test_cic_report.py::"
            "TestTheHeadline::"
            "test_the_headline_does_not_call_money_that_was_paid_lost"
        ),
    ),
)


def run_one(test: str) -> tuple[bool, str]:
    """Run one test. Return whether it failed, and the output."""
    result = subprocess.run(
        [*PYTEST, test, "-v"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    failed = "FAILED " in result.stdout or "FAILED " in result.stderr
    return failed, result.stdout + result.stderr


def apply_revert(revert: Revert) -> list[Path]:
    """Undo one decision. Return the files that were changed."""
    changed: list[Path] = []
    for path, old, new in [
        (revert.path, revert.old, revert.new),
        *[(p, o, n) for p, o, n in revert.also_in],
    ]:
        text = path.read_text()
        if old not in text:
            raise SystemExit(f"the anchor is not in {path}: {old[:70]!r}")
        path.write_text(text.replace(old, new, 1))
        changed.append(path)
    for old, new in revert.also:
        text = revert.path.read_text()
        if old not in text:
            raise SystemExit(f"the second anchor is not in {revert.path}: {old[:70]!r}")
        revert.path.write_text(text.replace(old, new, 1))
    return changed


def main() -> int:
    """Run every revert and check the suite notices."""
    print(f"Checking {len(REVERTS)} reverts.")
    print()

    passed = 0
    unguarded: list[str] = []
    broken: list[str] = []

    for revert in REVERTS:
        backups = {
            path: path.read_text()
            for path in {revert.path, *(p for p, _, _ in revert.also_in)}
        }
        try:
            apply_revert(revert)
        except SystemExit as exc:
            print(f"BROKEN  {revert.name}\n        {exc}")
            broken.append(revert.name)
            for path, text in backups.items():
                path.write_text(text)
            continue

        failed, output = run_one(revert.test)
        for path, text in backups.items():
            path.write_text(text)

        if failed:
            passed += 1
            print(f"guarded {revert.name}")
        else:
            unguarded.append(revert.name)
            print(f"UNGUARDED  {revert.name}")
            print(f"        the test that should notice is {revert.test}")
            print("        the fixture does not isolate the rule. Fix the fixture,")
            print("        the test or the revert. Never weaken the assertion.")

    print()
    print(f"{passed} of {len(REVERTS)} reverts are guarded.")

    if broken:
        print()
        print(f"{len(broken)} reverts could not be applied:")
        for name in broken:
            print(f"  {name}")
        return 1

    if unguarded:
        print()
        print(f"{len(unguarded)} reverts are not guarded:")
        for name in unguarded:
            print(f"  {name}")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
