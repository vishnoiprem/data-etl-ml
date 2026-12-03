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
                f"{self.name}: the anchor appears {text.count(self.old)} times in "
                f"{self.file}, so the revert is not safe to apply"
            )
        text = text.replace(self.old, self.new)
        for old, new in self.also:
            if text.count(old) != 1:
                raise AssertionError(
                    f"{self.name}: the second anchor appears {text.count(old)} "
                    f"times in {self.file}, so the revert is not safe to apply"
                )
            text = text.replace(old, new)
        target.write_text(text)

        for other_file, old, new in self.also_in:
            other = root / other_file
            other_text = other.read_text()
            if other_text.count(old) != 1:
                raise AssertionError(
                    f"{self.name}: the anchor in {other_file} appears "
                    f"{other_text.count(old)} times, so the revert is not safe "
                    f"to apply"
                )
            other.write_text(other_text.replace(old, new))


#: The defects found while building this project.
REVERTS: list[Revert] = [
    Revert(
        name=(
            "M1 -- the timely filing limit was measured from the date the "
            "claim was submitted, not the date of service"
        ),
        file="src/mep/engine.py",
        old=(
            "    deadline = _filing_deadline(charge, payer)\n"
            "\n"
            "    # Every claim carrying this charge, including the main one.\n"
        ),
        new=(
            "    deadline = _filing_deadline(charge, payer)\n"
            "    # the wrong reading: the clock runs from the day the claim\n"
            "    # went in, not the day the work was done\n"
            "    deadline = claim.submitted_on\n"
            "\n"
            "    # Every claim carrying this charge, including the main one.\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheFilingLimit::"
            "test_the_limit_runs_from_the_date_of_service"
        ),
    ),
    Revert(
        name="M2 -- a charge that was never submitted was charged for an appeal",
        file="src/mep/engine.py",
        old=(
            "    if GapKind.NEVER_SUBMITTED in kinds:\n"
            "        cost += policy.filing_cost\n"
        ),
        new=(
            "    if GapKind.NEVER_SUBMITTED in kinds:\n"
            "        cost += policy.filing_cost + policy.appeal_cost\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheFilingLimit::"
            "test_a_never_submitted_charge_is_not_charged_for_an_appeal"
        ),
    ),
    Revert(
        name=(
            "M3 -- the documentation rule fired for payers that ask for no "
            "documents at all"
        ),
        file="src/mep/engine.py",
        old=(
            "    for kind in payer.required_documents:\n"
            "        if charge.has_document(kind):\n"
            "            continue\n"
        ),
        new=(
            "    for kind in (\n"
            "        DocumentKind.SIGNED_ORDER,\n"
            "        DocumentKind.IMAGING_REPORT,\n"
            "        DocumentKind.REFERRAL,\n"
            "        DocumentKind.CLINICAL_NOTES,\n"
            "    ):\n"
            "        if charge.has_document(kind):\n"
            "            continue\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheMissingDocument::"
            "test_a_payer_that_asks_for_nothing_gets_no_gap"
        ),
    ),
    Revert(
        name=(
            "M4 -- the pre-authorisation rule fired for every code rather "
            "than only the ones the payer names"
        ),
        file="src/mep/model.py",
        old=(
            "        if not self.pre_authorisation_codes:\n"
            "            return True\n"
            "        return procedure_code in self.pre_authorisation_codes\n"
        ),
        new=(
            "        if not self.pre_authorisation_codes:\n"
            "            return True\n"
            "        return True\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestThePreAuthorisation::"
            "test_a_code_the_payer_does_not_name_needs_no_authorisation"
        ),
    ),
    Revert(
        name=(
            "M5 -- a charge filed too late was also told to go and get a "
            "document"
        ),
        file="src/mep/engine.py",
        old=(
            "        if late is not None:\n"
            "            gaps.append(late)\n"
            "            if late.recoverability is Recoverability.UNRECOVERABLE:\n"
            "                # Nothing else can be worked round. A claim that is\n"
            "                # outside the filing window is not paid whatever\n"
            "                # paperwork is attached to it, so there is no point\n"
            "                # telling the clerk to go and get a document.\n"
            "                return gaps\n"
        ),
        new=(
            "        if late is not None:\n"
            "            gaps.append(late)\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheFilingLimit::"
            "test_a_late_charge_is_not_told_to_go_and_get_a_document"
        ),
    ),
    Revert(
        name=(
            "M6 -- one patient's charge was counted against another patient's "
            "total"
        ),
        file="src/mep/engine.py",
        old=(
            "    rows: dict[str, list[ChargeAssessment]] = {}\n"
            "    for assessment in assessments:\n"
            "        if not assessment.gaps:\n"
            "            continue\n"
            "        patient_id = assessment.charge.patient.patient_id\n"
            "        rows.setdefault(patient_id, []).append(assessment)\n"
            "    return rows\n"
        ),
        new=(
            "    rows: dict[str, list[ChargeAssessment]] = {}\n"
            "    for assessment in assessments:\n"
            "        if not assessment.gaps:\n"
            "            continue\n"
            "        patient_id = assessment.charge.patient.patient_id\n"
            "        rows.setdefault(patient_id, []).append(assessment)\n"
            "    # the wrong grouping: every patient's list holds every\n"
            "    # patient's rows\n"
            "    every = [a for group in rows.values() for a in group]\n"
            "    for patient_id in list(rows):\n"
            "        rows[patient_id] = every\n"
            "    return rows\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestThePatientTotals::"
            "test_each_patient_gets_only_their_own_money"
        ),
    ),
    Revert(
        name="M7 -- the headline total included the clean charges",
        file="src/mep/engine.py",
        old=(
            "    return sum(assessment.amount_at_stake for assessment in _broken(assessments))\n"
        ),
        new=(
            "    return sum(assessment.amount_at_stake for assessment in assessments)\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheTotals::"
            "test_the_headline_leaves_out_the_clean_charges"
        ),
    ),
    Revert(
        name="M8 -- the severity was cut on the share of the charge that was lost",
        file="src/mep/engine.py",
        old=(
            "    severity = (\n"
            "        _severity_for(charge.charge_amount, policy) if gaps else Severity.NONE\n"
            "    )\n"
        ),
        new=(
            "    severity = (\n"
            "        _severity_for(\n"
            "            1.0 if gaps and not recoverable else 0.0, policy\n"
            "        )\n"
            "        if gaps\n"
            "        else Severity.NONE\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheSeverity::"
            "test_the_severity_is_cut_on_the_amount_billed"
        ),
    ),
    Revert(
        name="M9 -- the headline total did not say how many charges it covers",
        file="src/mep/report.py",
        old=(
            "    broken = engine.broken_count(assessments)\n"
        ),
        new=(
            "    broken = 0\n"
        ),
        caught_by=(
            "tests/test_mep_report.py::TestTheHeadline::"
            "test_the_totals_say_how_many_charges_they_cover"
        ),
    ),
    Revert(
        name="M10 -- a clean charge was counted as money at stake",
        file="src/mep/engine.py",
        old=(
            "    return sum(\n"
            "        assessment.amount_at_stake\n"
            "        for assessment in _broken(assessments)\n"
            "        if assessment.recoverable\n"
            "    )\n"
        ),
        new=(
            "    return sum(\n"
            "        assessment.amount_at_stake\n"
            "        for assessment in assessments\n"
            "        if assessment.recoverable\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheTotals::"
            "test_the_recoverable_money_is_the_money_that_can_be_had"
        ),
    ),
    Revert(
        name="M11 -- the money that is gone was counted as money that can be had",
        file="src/mep/engine.py",
        old=(
            "    return sum(\n"
            "        assessment.amount_at_stake\n"
            "        for assessment in _broken(assessments)\n"
            "        if not assessment.recoverable\n"
            "    )\n"
        ),
        new=(
            "    return sum(\n"
            "        assessment.amount_at_stake\n"
            "        for assessment in _broken(assessments)\n"
            "        if assessment.recoverable\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheTotals::"
            "test_the_unrecoverable_money_is_the_money_that_is_gone"
        ),
    ),
    Revert(
        name=(
            "M12 -- the cost of doing the work was added into the money at "
            "stake, so the headline was not the sum of the rows"
        ),
        file="src/mep/engine.py",
        old=(
            "    return sum(assessment.amount_at_stake for assessment in _broken(assessments))\n"
        ),
        new=(
            "    return sum(\n"
            "        assessment.amount_at_stake + assessment.recovery_cost\n"
            "        for assessment in _broken(assessments)\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheTotals::"
            "test_the_recoverable_and_unrecoverable_money_add_up_to_the_headline"
        ),
    ),
    Revert(
        name=(
            "M13 -- the wrong-payer rule was measured against the patient's "
            "cover instead of the charge"
        ),
        file="src/mep/engine.py",
        old=(
            "    if claim.plan_id == charge.plan_id:\n"
            "        return None\n"
        ),
        new=(
            "    if claim.plan_id == charge.patient.plan_id:\n"
            "        return None\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheWrongPayer::"
            "test_the_gap_is_measured_against_the_charge_not_the_patient"
        ),
    ),
    Revert(
        name=(
            "M14 -- a charge that was never submitted was also reported as "
            "missing a document"
        ),
        file="src/mep/engine.py",
        old=(
            "    # The paperwork is only a gap on a claim that has been filed. A\n"
            "    # charge that has never been submitted has no claim to be missing\n"
            "    # a document from, and reporting it as one would put two\n"
            "    # problems on one charge where there is only one.\n"
            "    if claim is None:\n"
            "        return gaps\n"
            "\n"
        ),
        new=(
            "    # The paperwork is only a gap on a claim that has been filed. A\n"
            "    # charge that has never been submitted has no claim to be missing\n"
            "    # a document from, and reporting it as one would put two\n"
            "    # problems on one charge where there is only one.\n"
            "\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheMissingDocument::"
            "test_a_never_submitted_charge_is_not_also_missing_a_document"
        ),
    ),
    Revert(
        name=(
            "M15 -- a clean charge was shown an amount at stake beside it"
        ),
        file="src/mep/report.py",
        old=(
            "        lines.append(\"    money at stake  nothing at stake, "
            "this charge is clean\")\n"
        ),
        new=(
            "        lines.append(f\"    money at stake  "
            "{_money(assessment.amount_at_stake)}\")\n"
        ),
        caught_by=(
            "tests/test_mep_report.py::TestTheChargeBlock::"
            "test_a_clean_charge_shows_no_money_at_stake"
        ),
    ),
    Revert(
        name="M16 -- the document was named with its machine name",
        file="src/mep/model.py",
        old=(
            "        return _DOCUMENT_NAMES[self]\n"
        ),
        new=(
            "        return self.value.replace(\"_\", \" \")\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheDocumentNames::"
            "test_every_document_has_a_name_of_its_own"
        ),
    ),
    Revert(
        name=(
            "M17 -- the wrong-payer message said the two payers the wrong way "
            "round"
        ),
        file="src/mep/engine.py",
        old=(
            "            f\"Take the claim off {sent_to} and send it to {booked}, or change \"\n"
        ),
        new=(
            "            f\"Take the claim off {booked} and send it to {sent_to}, or change \"\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheWrongPayer::"
            "test_the_action_says_which_payer_to_take_the_claim_off"
        ),
    ),
    Revert(
        name=(
            "M18 -- a charge that was never submitted was reported as a late "
            "claim even inside the filing window"
        ),
        file="src/mep/engine.py",
        old=(
            "    if today > deadline:\n"
            "        days_late = _days_between(deadline, today)\n"
        ),
        new=(
            "    if today >= deadline:\n"
            "        days_late = _days_between(deadline, today)\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheFilingLimit::"
            "test_a_never_submitted_charge_on_the_last_day_of_the_window_is_not_late"
        ),
    ),
    Revert(
        name=(
            "M19 -- a plan the practice does not know about was given a "
            "zero-day filing limit, so every claim against it came out late"
        ),
        file="src/mep/engine.py",
        old=(
            "    if payer is None:\n"
            "        return None\n"
            "\n"
            "    deadline = _filing_deadline(charge, payer)\n"
        ),
        new=(
            "    if payer is None:\n"
            "        payer = Payer(\n"
            "            plan_id=charge.plan_id,\n"
            "            plan_name=charge.plan_id,\n"
            "            timely_filing_days=0,\n"
            "        )\n"
            "\n"
            "    deadline = _filing_deadline(charge, payer)\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheFilingLimit::"
            "test_an_unknown_plan_is_not_a_late_claim"
        ),
    ),
    Revert(
        name=(
            "M20 -- the code-contradiction rule fired even when the two "
            "codes were the same"
        ),
        file="src/mep/engine.py",
        old=(
            "    if charge.supported_code == charge.procedure_code:\n"
            "        return None\n"
        ),
        new=(
            "    if False:\n"
            "        return None\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheCodeThatContradicts::"
            "test_the_same_code_on_both_sides_is_not_a_contradiction"
        ),
    ),
    Revert(
        name=(
            "M21 -- a charge with several gaps was told to do the last one "
            "rather than the first"
        ),
        file="src/mep/model.py",
        old=(
            "        for gap in self.gaps:\n"
            "            if gap.action is not Action.WRITE_OFF:\n"
            "                return gap.action\n"
            "        # Every gap is a write-off. If the money can still be had, the\n"
            "        # charge is not to be written off.\n"
            "        if self.recoverable:\n"
            "            return Action.WORK_THE_LIVE_CLAIM\n"
            "        return self.gaps[0].action\n"
        ),
        new=(
            "        for gap in reversed(self.gaps):\n"
            "            if gap.action is not Action.WRITE_OFF:\n"
            "                return gap.action\n"
            "        return self.gaps[-1].action\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheTotals::"
            "test_the_verdict_is_the_first_thing_that_can_be_done"
        ),
    ),
    Revert(
        name=(
            "M22 -- the cost of the work was charged on a charge whose money "
            "is gone, where nobody does any work"
        ),
        file="src/mep/engine.py",
        old=(
            "    if any(\n"
            "        gap.recoverability is Recoverability.UNRECOVERABLE for gap in gaps\n"
            "    ):\n"
            "        return 0.0\n"
        ),
        new=(
            "    if any(\n"
            "        gap.recoverability is Recoverability.UNRECOVERABLE for gap in gaps\n"
            "    ):\n"
            "        return policy.appeal_cost\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheFilingLimit::"
            "test_a_charge_that_cannot_be_recovered_costs_nothing_to_fix"
        ),
    ),
    Revert(
        name=(
            "M23 -- only the first claim carrying a charge was looked at, so "
            "the order the claims came in decided whether the money was lost"
        ),
        file="src/mep/engine.py",
        old=(
            "    # Every claim carrying this charge, including the main one.\n"
            "    every = carrying if carrying else (claim,)\n"
        ),
        new=(
            "    # Every claim carrying this charge, including the main one.\n"
            "    # the wrong reading: only the first claim is looked at\n"
            "    every = (claim,)\n"
        ),
        also=[
            (
                "    carrying = _claims_for(charge, claims)\n"
                "    if not carrying:\n"
                "        return None\n"
                "\n"
                "    for claim in carrying:\n"
                "        if claim.status == \"paid\":\n"
                "            return claim\n"
                "\n"
                "    deadline = (\n"
                "        _filing_deadline(charge, payer) if payer is not None else None\n"
                "    )\n"
                "\n"
                "    def _in_time(claim: Claim) -> bool:\n"
                "        if deadline is None:\n"
                "            return True\n"
                "        return claim.submitted_on <= deadline\n"
                "\n"
                "    for claim in carrying:\n"
                "        if _in_time(claim) and claim.status != \"denied\":\n"
                "            return claim\n"
                "    for claim in carrying:\n"
                "        if claim.status != \"denied\":\n"
                "            return claim\n"
                "    return carrying[0]\n",
                "    carrying = _claims_for(charge, claims)\n"
                "    if not carrying:\n"
                "        return None\n"
                "\n"
                "    # the wrong reading: the first claim carrying the charge\n"
                "    # wins, and the order the claims are in decides the answer\n"
                "    return carrying[0]\n",
            ),
        ],
        caught_by=(
            "tests/test_mep_engine.py::TestTheChargeOnMoreThanOneClaim::"
            "test_the_answer_does_not_depend_on_the_order_of_the_claims"
        ),
    ),
    Revert(
        name=(
            "M24 -- a claim the payer had already paid was still reported as "
            "a problem, and its money went into the headline"
        ),
        file="src/mep/engine.py",
        old=(
            "    if any(other.status == \"paid\" for other in carrying):\n"
            "        return gaps\n"
        ),
        new=(
            "    if any(other.status == \"paid\" for other in carrying):\n"
            "        # the wrong reading: a paid claim is still a problem\n"
            "        pass\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheClaimThePayerHasAlreadyDecided::"
            "test_a_paid_claim_is_not_a_problem"
        ),
    ),
    Revert(
        name=(
            "M25 -- a claim the payer had denied was not appealable, so the "
            "practice was told to chase paperwork the payer had already "
            "refused"
        ),
        file="src/mep/engine.py",
        old=(
            "    if claim.status == \"denied\":\n"
            "        gaps = [_as_an_appeal(gap, claim) for gap in gaps]\n"
        ),
        new=(
            "    if claim.status == \"denied\":\n"
            "        # the wrong reading: a refusal is still a paperwork gap\n"
            "        pass\n"
        ),
        caught_by=(
            "tests/test_mep_engine.py::TestTheClaimThePayerHasAlreadyDecided::"
            "test_a_denied_claim_can_be_appealed"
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
