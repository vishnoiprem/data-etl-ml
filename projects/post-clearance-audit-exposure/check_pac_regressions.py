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
        name="X1 -- the self-audit verdict was made on the exposure",
        file="src/pac/model.py",
        old=(
            "        return self.penalty_avoided > self.self_audit_cost > 0.0\n"
        ),
        new=(
            "        return self.exposure > self.self_audit_cost > 0.0\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheSelfAudit::"
            "test_the_verdict_is_not_made_on_the_exposure"
        ),
    ),
    Revert(
        name="X2 -- an entry out of time was still reported as money at risk",
        file="src/pac/engine.py",
        old=(
            "        if out_of_window or settled:\n"
            "            # The authority cannot look at this entry any more, so\n"
            "            # there is nothing at stake on it and nothing to spend\n"
            "            # putting right. No duty is owed on it either: the whole\n"
            "            # point of being out of time is that the entry cannot be\n"
            "            # re-assessed, so reporting money owed would contradict the\n"
            "            # zero exposure printed beside it.\n"
            "            shortfall = 0.0\n"
            "            excess = 0.0\n"
            "            exposure = 0.0\n"
            "            self_audit_cost = 0.0\n"
            "            penalty_avoided = 0.0\n"
        ),
        new=(
            "        if out_of_window or settled:\n"
            "            exposure = 0.0\n"
            "            self_audit_cost = 0.0\n"
            "            penalty_avoided = 0.0\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheAuditWindow::"
            "test_an_entry_out_of_time_owes_no_duty"
        ),
    ),
    Revert(
        name="X3 -- an entry out of time still reported the errors on it",
        file="src/pac/engine.py",
        old=(
            "        if out_of_window and not settled:\n"
            "            # The authority cannot re-assess this entry, so nothing on it\n"
            "            # is exposed. Reporting the errors anyway would send the\n"
            "            # business to work on an entry nobody can touch, and the\n"
            "            # action would contradict the reason.\n"
            "            risks.append(\n"
            "                Risk(\n"
            "                    kind=RiskKind.OUT_OF_WINDOW,\n"
            "                    entry_number=entry.entry_number,\n"
            "                    severity=Severity.NONE,\n"
            "                    reason_text=(\n"
            "                        f\"The entry fell out of the audit window \"\n"
            "                        f\"{abs(days_left)} days ago. The authority can no \"\n"
            "                        f\"longer re-assess it, so nothing on it is exposed.\"\n"
            "                    ),\n"
            "                    action_text=(\n"
            "                        f\"Leave this entry alone. It is out of time, so the \"\n"
            "                        f\"authority cannot re-assess it and there is nothing \"\n"
            "                        f\"to do on it.\"\n"
            "                    ),\n"
            "                )\n"
            "            )\n"
            "        elif not settled:\n"
            "            for kind in kinds:\n"
            "                risks.append(_risk_for(kind, entry, days_left, policy))\n"
        ),
        new=(
            "        if not settled:\n"
            "            for kind in kinds:\n"
            "                risks.append(_risk_for(kind, entry, days_left, policy))\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheAuditWindow::"
            "test_an_entry_out_of_time_reports_no_audit_error"
        ),
    ),
    Revert(
        name="X4 -- an already audited entry was still exposed",
        file="src/pac/engine.py",
        old=(
            "        elif not settled:\n"
            "            for kind in kinds:\n"
            "                risks.append(_risk_for(kind, entry, days_left, policy))\n"
        ),
        new=(
            "        else:\n"
            "            for kind in kinds:\n"
            "                risks.append(_risk_for(kind, entry, days_left, policy))\n"
        ),
        also=[
            (
                "        settled = entry.already_audited\n"
                "        kinds = _error_kinds(entry) if not settled else []\n",
                "        settled = entry.already_audited\n"
                "        kinds = _error_kinds(entry)\n",
            ),
        ],
        caught_by=(
            "tests/test_pac_engine.py::TestTheAlreadyAudited::"
            "test_an_already_audited_entry_reports_no_audit_error"
        ),
    ),
    Revert(
        name="X5 -- an already audited entry was told to pay duty",
        file="src/pac/engine.py",
        old=(
            "            shortfall = 0.0\n"
            "            excess = 0.0\n"
            "            exposure = 0.0\n"
        ),
        new=(
            "            exposure = 0.0\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheAlreadyAudited::"
            "test_an_already_audited_entry_owes_no_duty"
        ),
    ),
    Revert(
        name="X6 -- an already audited entry was also told to leave it alone",
        file="src/pac/engine.py",
        old=(
            "        if out_of_window and not settled:\n"
        ),
        new=(
            "        if out_of_window:\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheAlreadyAudited::"
            "test_an_already_audited_entry_does_not_also_say_to_leave_it_alone"
        ),
    ),
    Revert(
        name="X7 -- the reason told the authority it could look at an entry it cannot",
        file="src/pac/engine.py",
        old=(
            "                        f\"The entry fell out of the audit window \"\n"
            "                        f\"{abs(days_left)} days ago. The authority can no \"\n"
            "                        f\"longer re-assess it, so nothing on it is exposed.\"\n"
        ),
        new=(
            "                        f\"The authority can look at this entry for another \"\n"
            "                        f\"{days_left} days, so nothing on it is exposed.\"\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheAuditWindow::"
            "test_the_reason_does_not_say_the_authority_can_look"
        ),
    ),
    Revert(
        name="X8 -- the action told the business to pay duty on an entry nobody can touch",
        file="src/pac/engine.py",
        old=(
            "                        f\"Leave this entry alone. It is out of time, so the \"\n"
            "                        f\"authority cannot re-assess it and there is nothing \"\n"
            "                        f\"to do on it.\"\n"
        ),
        new=(
            "                        f\"Re-assess this entry and pay the duty that is owed, \"\n"
            "                        f\"before the authority asks for it.\"\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheAuditWindow::"
            "test_the_action_on_an_out_of_time_entry_says_to_leave_it_alone"
        ),
    ),
    Revert(
        name="X9 -- a clean entry was reported as low instead of none",
        file="src/pac/engine.py",
        old=(
            "    if not risks:\n"
            "        return Severity.NONE\n"
            "    if exposure <= 0.0:\n"
            "        return Severity.LOW\n"
        ),
        new=(
            "    if exposure <= 0.0:\n"
            "        return Severity.LOW\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheSeverity::test_a_clean_entry_is_none"
        ),
    ),
    Revert(
        name="X10 -- the severity followed the size of the entry instead of the money",
        file="src/pac/engine.py",
        old=(
            "        severity = _severity_for(exposure, risks, policy)\n"
        ),
        new=(
            "        severity = _severity_for(entry.duty_paid, risks, policy)\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheSeverity::"
            "test_the_severity_follows_the_exposure_and_not_the_duty"
        ),
    ),
    Revert(
        name="X11 -- the cost of looking covered the entries the tool said to leave",
        file="src/pac/engine.py",
        old=(
            "        if assessment.worth_self_auditing\n"
        ),
        new=(
            "        if assessment.exposure > 0.0\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheSelfAudit::"
            "test_the_cost_of_looking_covers_only_the_entries_worth_looking_at"
        ),
    ),
    Revert(
        name="X12 -- an overstatement was treated as money owed on top",
        file="src/pac/engine.py",
        old=(
            "    penalty = shortfall * policy.penalty_rate + flat\n"
            "    return penalty\n"
        ),
        new=(
            "    penalty = shortfall * policy.penalty_rate + flat\n"
            "    if _value_excess(entry) > 0.0:\n"
            "        penalty += entry.duty_paid * policy.penalty_rate\n"
            "    return penalty\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheOverstatedValue::"
            "test_an_overstatement_carries_no_exposure"
        ),
    ),
    Revert(
        name="X13 -- the claim on an overpayment was made on the wrong thing",
        file="src/pac/engine.py",
        old=(
            "                f\"on this entry, by claiming the difference on the \"\n"
            "                f\"{entry.entry_number} declaration.\"\n"
        ),
        new=(
            "                f\"on this entry, by claiming the difference on the \"\n"
            "                f\"{entry.entry_number} entries.\"\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheOverstatedValue::"
            "test_the_action_claims_on_one_declaration_not_several"
        ),
    ),
    Revert(
        name="X14 -- a first-sale entry was reported as an understated value",
        file="src/pac/engine.py",
        old=(
            "    if entry.basis is Basis.FIRST_SALE:\n"
            "        # A first-sale valuation is not the price the goods were sold\n"
            "        # for. The authority assesses it on the price the goods were\n"
            "        # sold for, so the value it works from is the correct value\n"
            "        # and the duty follows from it, not from the first sale.\n"
            "        return 0.0\n"
        ),
        new=(
            ""
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheUnderstatedValue::"
            "test_a_first_sale_entry_is_not_understated"
        ),
    ),
    Revert(
        name="X15 -- the split shipment was charged a share of the duty twice",
        file="src/pac/engine.py",
        old=(
            "    if ErrorKind.SPLIT_SHIPMENT in kinds:\n"
            "        flat += entry.duty_paid * policy.flat_penalty_rate\n"
        ),
        new=(
            "    if ErrorKind.SPLIT_SHIPMENT in kinds:\n"
            "        flat += entry.duty_paid * policy.flat_penalty_rate * 2\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheSplitShipment::"
            "test_the_penalty_is_a_flat_share_of_the_duty"
        ),
    ),
    Revert(
        name="X16 -- a preference claimed with the right to it was still a risk",
        file="src/pac/engine.py",
        old=(
            "    if entry.claimed_preference and not entry.preference_entitled:\n"
            "        kinds.append(ErrorKind.PREFERENCE_NOT_ENTITLED)\n"
        ),
        new=(
            "    if entry.claimed_preference:\n"
            "        kinds.append(ErrorKind.PREFERENCE_NOT_ENTITLED)\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestThePreference::"
            "test_a_preference_claimed_with_entitlement_is_not_a_risk"
        ),
    ),
    Revert(
        name="X17 -- the split shipment was reported on every entry in the book",
        file="src/pac/engine.py",
        old=(
            "    if entry.part_of_split:\n"
            "        kinds.append(ErrorKind.SPLIT_SHIPMENT)\n"
        ),
        new=(
            "    if entry.part_of_split or book_is_split:\n"
            "        kinds.append(ErrorKind.SPLIT_SHIPMENT)\n"
        ),
        also=[
            (
                "def _error_kinds(entry: Entry) -> list[ErrorKind]:\n",
                "def _error_kinds(entry: Entry, book_is_split: bool = False) -> list[ErrorKind]:\n",
            ),
            (
                "        kinds = _error_kinds(entry) if not settled else []\n",
                "        kinds = _error_kinds(entry, book_is_split=True) if not settled else []\n",
            ),
        ],
        caught_by=(
            "tests/test_pac_engine.py::TestTheSplitShipment::"
            "test_a_split_shipment_on_its_own_is_a_risk"
        ),
    ),
    Revert(
        name="X18 -- the row carried the duty instead of the money at stake",
        file="src/pac/report.py",
        old=(
            "        at_stake = _money(assessment.exposure)\n"
        ),
        new=(
            "        at_stake = _money(assessment.duty_paid)\n"
        ),
        caught_by=(
            "tests/test_pac_report.py::TestTheAttentionRows::"
            "test_the_row_carries_the_money_at_stake_and_not_the_duty"
        ),
    ),
    Revert(
        name="X19 -- the block said the risk was none twice",
        file="src/pac/report.py",
        old=(
            "        for risk in assessment.risks:\n"
            "            lines.append(f\"    risk                {risk.kind.value}\")\n"
            "            lines.append(f\"      {risk.reason_text}\")\n"
            "            lines.append(f\"      WHAT TO DO        {risk.action_text}\")\n"
            "    else:\n"
            "        lines.append(\"    risk                none\")\n"
        ),
        new=(
            "        for risk in assessment.risks:\n"
            "            lines.append(f\"    risk                {risk.kind.value}\")\n"
            "            lines.append(f\"      {risk.reason_text}\")\n"
            "            lines.append(f\"      WHAT TO DO        {risk.action_text}\")\n"
            "    else:\n"
            "        lines.append(\"    risk                none\")\n"
            "    if not assessment.risks:\n"
            "        lines.append(\"    risk                none\")\n"
        ),
        caught_by=(
            "tests/test_pac_report.py::TestTheEntryBlock::"
            "test_a_clean_entry_does_not_say_none_twice"
        ),
    ),
    Revert(
        name="X20 -- a clean entry was given the cost of looking",
        file="src/pac/report.py",
        old=(
            "    if assessment.risks:\n"
            "        # The cost of looking is only worth printing on an entry where\n"
            "        # there is something to look for and looking is a choice.\n"
            "        if assessment.exposure > 0.0:\n"
            "            lines.append(\n"
            "                f\"    to look yourself  {_money(assessment.self_audit_cost)}\"\n"
            "            )\n"
            "            lines.append(\n"
            "                f\"    penalty avoided   {_money(assessment.penalty_avoided)}\"\n"
            "            )\n"
            "            if assessment.worth_self_auditing:\n"
            "                lines.append(\"    verdict           audit it yourself\")\n"
            "            else:\n"
            "                lines.append(\"    verdict           wait\")\n"
            "        for risk in assessment.risks:\n"
            "            lines.append(f\"    risk                {risk.kind.value}\")\n"
            "            lines.append(f\"      {risk.reason_text}\")\n"
            "            lines.append(f\"      WHAT TO DO        {risk.action_text}\")\n"
            "    else:\n"
            "        lines.append(\"    risk                none\")\n"
        ),
        new=(
            "    if True:\n"
            "        # The cost of looking is only worth printing on an entry where\n"
            "        # there is something to look for and looking is a choice.\n"
            "        if assessment.exposure > 0.0 or True:\n"
            "            lines.append(\n"
            "                f\"    to look yourself  {_money(assessment.self_audit_cost)}\"\n"
            "            )\n"
            "            lines.append(\n"
            "                f\"    penalty avoided   {_money(assessment.penalty_avoided)}\"\n"
            "            )\n"
            "            if assessment.worth_self_auditing:\n"
            "                lines.append(\"    verdict           audit it yourself\")\n"
            "            else:\n"
            "                lines.append(\"    verdict           wait\")\n"
            "        for risk in assessment.risks:\n"
            "            lines.append(f\"    risk                {risk.kind.value}\")\n"
            "            lines.append(f\"      {risk.reason_text}\")\n"
            "            lines.append(f\"      WHAT TO DO        {risk.action_text}\")\n"
            "    if not assessment.risks:\n"
            "        lines.append(\"    risk                none\")\n"
        ),
        caught_by=(
            "tests/test_pac_report.py::TestTheEntryBlock::"
            "test_a_clean_entry_shows_no_cost_of_looking"
        ),
    ),
    Revert(
        name="X21 -- an entry with nothing at stake was given a verdict",
        file="src/pac/report.py",
        old=(
            "        if assessment.exposure > 0.0:\n"
            "            lines.append(\n"
            "                f\"    to look yourself  {_money(assessment.self_audit_cost)}\"\n"
            "            )\n"
            "            lines.append(\n"
            "                f\"    penalty avoided   {_money(assessment.penalty_avoided)}\"\n"
            "            )\n"
            "            if assessment.worth_self_auditing:\n"
            "                lines.append(\"    verdict           audit it yourself\")\n"
            "            else:\n"
            "                lines.append(\"    verdict           wait\")\n"
        ),
        new=(
            "        if assessment.exposure > 0.0 or assessment.excess > 0.0:\n"
            "            lines.append(\n"
            "                f\"    to look yourself  {_money(assessment.self_audit_cost)}\"\n"
            "            )\n"
            "            lines.append(\n"
            "                f\"    penalty avoided   {_money(assessment.penalty_avoided)}\"\n"
            "            )\n"
            "            if assessment.worth_self_auditing:\n"
            "                lines.append(\"    verdict           audit it yourself\")\n"
            "            else:\n"
            "                lines.append(\"    verdict           wait\")\n"
        ),
        caught_by=(
            "tests/test_pac_report.py::TestTheVerdict::"
            "test_an_entry_with_no_exposure_is_given_no_verdict"
        ),
    ),
    Revert(
        name="X22 -- the penalty avoided was the penalty, not the penalty less the chance",
        file="src/pac/engine.py",
        old=(
            "    return penalty * (1.0 - policy.audit_rate)\n"
        ),
        new=(
            "    return penalty\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheSelfAudit::"
            "test_the_penalty_avoided_is_the_penalty_less_the_chance"
        ),
    ),
    Revert(
        name="X23 -- the two errors on one entry were not added together",
        file="src/pac/engine.py",
        old=(
            "    penalty = shortfall * policy.penalty_rate + flat\n"
            "    return penalty\n"
        ),
        new=(
            "    penalty = shortfall * policy.penalty_rate\n"
            "    return penalty\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheExposure::"
            "test_two_errors_on_one_entry_add_together"
        ),
    ),
    Revert(
        name="X24 -- the action on a preference did not say to withdraw the claim",
        file="src/pac/engine.py",
        old=(
            "                f\"Withdraw the preferential claim on this entry and pay the \"\n"
        ),
        new=(
            "                f\"Keep the preferential claim on this entry and pay the \"\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestThePreference::"
            "test_the_action_says_to_withdraw_the_claim"
        ),
    ),
    Revert(
        name="X25 -- the number of entries in the book was wrong",
        file="src/pac/report.py",
        old=(
            "    lines.append(f\"  {entry_count} entries in the book\")\n"
        ),
        new=(
            "    lines.append(f\"  {entry_count + 1} entries in the book\")\n"
        ),
        caught_by=(
            "tests/test_pac_report.py::TestTheBook::test_the_book_counts_the_entries"
        ),
    ),
    Revert(
        name="X26 -- the number of entries worth looking at was wrong",
        file="src/pac/report.py",
        old=(
            "    lines.append(\n"
            "        f\"  {worth} of them are worth auditing before the authority does\"\n"
            "    )\n"
        ),
        new=(
            "    lines.append(\n"
            "        f\"  {exposed} of them are worth auditing before the authority does\"\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_pac_report.py::TestTheBook::"
            "test_the_book_counts_the_entries_worth_looking_at"
        ),
    ),
    Revert(
        name="X27 -- an entry was missing from the page",
        file="src/pac/report.py",
        old=(
            "    for assessment in _by_severity(assessments):\n"
            "        lines.append(\"\")\n"
            "        lines.extend(render_entry(assessment, policy))\n"
        ),
        new=(
            "    for assessment in _by_severity(assessments)[:-1]:\n"
            "        lines.append(\"\")\n"
            "        lines.extend(render_entry(assessment, policy))\n"
        ),
        caught_by=(
            "tests/test_pac_report.py::TestEveryEntryIsShown::test_every_entry_appears"
        ),
    ),
    Revert(
        name="X28 -- the reason did not name the penalty the authority would charge",
        file="src/pac/engine.py",
        old=(
            "                f\"it charges a penalty of {penalty:,.2f} on top of the duty.\"\n"
        ),
        new=(
            "                f\"it charges a penalty on top of the duty.\"\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestThePreference::"
            "test_the_penalty_is_named_in_the_reason"
        ),
    ),
    Revert(
        name="X29 -- the action on an overpayment did not say to claim the money back",
        file="src/pac/engine.py",
        old=(
            "                f\"Claim back the {gap:,.2f} of duty paid above what was owed \"\n"
        ),
        new=(
            "                f\"Note the {gap:,.2f} of duty paid above what was owed \"\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheOverstatedValue::"
            "test_the_action_says_to_claim_the_money_back"
        ),
    ),
    Revert(
        name="X30 -- the shortfall was the gap in the values rather than the duty",
        file="src/pac/engine.py",
        old=(
            "    return max(0.0, entry.correct_duty - entry.duty_paid)\n"
        ),
        new=(
            "    return max(0.0, entry.correct_value - entry.declared_value)\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheUnderstatedValue::"
            "test_the_shortfall_is_the_gap_between_the_duties"
        ),
    ),
    Revert(
        name="X31 -- the excess was the gap in the values rather than the duty",
        file="src/pac/engine.py",
        old=(
            "    return max(0.0, entry.duty_paid - entry.correct_duty)\n"
        ),
        new=(
            "    return max(0.0, entry.declared_value - entry.correct_value)\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheOverstatedValue::"
            "test_the_excess_is_the_gap_between_the_duties"
        ),
    ),
    Revert(
        name="X32 -- the worst severity in the book was not reported",
        file="src/pac/report.py",
        old=(
            "    lines.append(f\"  the worst of them is {worst_severity(assessments).value}\")\n"
        ),
        new=(
            "    lines.append(\"  the worst of them is unknown\")\n"
        ),
        caught_by=(
            "tests/test_pac_report.py::TestTheBook::test_the_book_states_the_worst_severity"
        ),
    ),
    Revert(
        name="X33 -- the cost of looking was not worked out from the duty",
        file="src/pac/engine.py",
        old=(
            "    return entry.duty_paid * policy.self_audit_cost_rate\n"
        ),
        new=(
            "    return 0.0\n"
        ),
        caught_by=(
            "tests/test_pac_engine.py::TestTheSelfAudit::"
            "test_the_cost_of_looking_is_a_share_of_the_duty"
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
