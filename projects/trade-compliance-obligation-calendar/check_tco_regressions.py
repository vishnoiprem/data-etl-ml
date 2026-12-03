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
        name="X1 -- an obligation that was still to do had the whole book at stake",
        file="src/tco/model.py",
        old=(
            "        if not self.overdue:\n"
            "            return 0.0\n"
            "        return self.obligation.amount_at_risk + self.cost_so_far\n"
        ),
        new=(
            "        if self.obligation.status is Status.OPEN:\n"
            "            return self.obligation.amount_at_risk + self.cost_so_far\n"
            "        if self.obligation.status is Status.MET:\n"
            "            return 0.0\n"
            "        return self.obligation.amount_at_risk\n"
        ),
        caught_by=(
            "tests/test_tco_engine.py::TestTheMoneyAtStake::"
            "test_an_obligation_that_is_still_to_do_has_nothing_at_stake"
        ),
    ),
    Revert(
        name="X2 -- the cost of the delay was a share of the money at stake",
        file="src/tco/engine.py",
        old=(
            "    if obligation.status is Status.OPEN and days_overdue > 0:\n"
            "        cost_so_far = obligation.daily_cost * days_overdue\n"
            "    else:\n"
            "        cost_so_far = 0.0\n"
        ),
        new=(
            "    if obligation.status is Status.OPEN and days_overdue > 0:\n"
            "        cost_so_far = obligation.amount_at_risk * 0.005 * days_overdue\n"
            "    else:\n"
            "        cost_so_far = 0.0\n"
        ),
        caught_by=(
            "tests/test_tco_engine.py::TestTheCostOfTheDelay::"
            "test_it_is_the_obligation_own_daily_cost_and_not_a_share_of_the_value"
        ),
    ),
    Revert(
        name="X3 -- the cost of the delay did not stop when the work was done",
        file="src/tco/engine.py",
        old=(
            "    if obligation.status is Status.OPEN and days_overdue > 0:\n"
            "        cost_so_far = obligation.daily_cost * days_overdue\n"
            "    else:\n"
            "        cost_so_far = 0.0\n"
        ),
        new=(
            "    if days_overdue > 0:\n"
            "        cost_so_far = obligation.daily_cost * days_overdue\n"
            "    else:\n"
            "        cost_so_far = 0.0\n"
        ),
        caught_by=(
            "tests/test_tco_engine.py::TestTheCostOfTheDelay::"
            "test_it_stops_when_the_obligation_is_done"
        ),
    ),
    Revert(
        name="X4 -- the cost of the delay ran before the due date",
        file="src/tco/engine.py",
        old=(
            "    if obligation.status is Status.OPEN and days_overdue > 0:\n"
            "        cost_so_far = obligation.daily_cost * days_overdue\n"
            "    else:\n"
            "        cost_so_far = 0.0\n"
        ),
        new=(
            "    if obligation.status is Status.OPEN:\n"
            "        cost_so_far = obligation.daily_cost * max(0, days_until_due)\n"
            "    else:\n"
            "        cost_so_far = 0.0\n"
        ),
        caught_by=(
            "tests/test_tco_engine.py::TestTheCostOfTheDelay::"
            "test_it_does_not_run_before_the_due_date"
        ),
    ),
    Revert(
        name="X5 -- an obligation that was not yet due had nothing to do about it",
        file="src/tco/engine.py",
        old=(
            "    consequence = obligation.consequence\n"
            "    if consequence is Consequence.AUTOMATIC_DUTY:\n"
        ),
        new=(
            "    if not overdue:\n"
            "        return Resolution.NOTHING_TO_DO\n"
            "    consequence = obligation.consequence\n"
            "    if consequence is Consequence.AUTOMATIC_DUTY:\n"
        ),
        caught_by=(
            "tests/test_tco_engine.py::TestTheResolution::"
            "test_a_claim_that_is_not_due_yet_still_has_to_be_filed"
        ),
    ),
    Revert(
        name="X6 -- a missed claim was not told to be filed",
        file="src/tco/engine.py",
        old=(
            "    if consequence is Consequence.LOSS_OF_CLAIM:\n"
            "        return Resolution.FILE_A_CLAIM\n"
        ),
        new=(
            "    if consequence is Consequence.LOSS_OF_CLAIM:\n"
            "        return Resolution.COMPLETE_THE_OBLIGATION\n"
        ),
        caught_by=(
            "tests/test_tco_engine.py::TestTheResolution::"
            "test_an_overdue_claim_has_to_be_filed"
        ),
    ),
    Revert(
        name="X7 -- a missed bonded return was not told to provide security",
        file="src/tco/engine.py",
        old=(
            "    if consequence is Consequence.DEMAND_FOR_SECURITY:\n"
            "        return Resolution.PROVIDE_SECURITY\n"
        ),
        new=(
            "    if consequence is Consequence.DEMAND_FOR_SECURITY:\n"
            "        return Resolution.COMPLETE_THE_OBLIGATION\n"
        ),
        caught_by=(
            "tests/test_tco_engine.py::TestTheResolution::"
            "test_an_overdue_bonded_return_needs_security"
        ),
    ),
    Revert(
        name="X8 -- the worst severity was taken over the whole book",
        file="src/tco/engine.py",
        old=(
            "    action = overdue_obligations(assessments)\n"
            "    if not action:\n"
            "        return Severity.NONE\n"
            "    return min((a.severity for a in action), key=order.get)\n"
        ),
        new=(
            "    if not assessments:\n"
            "        return Severity.NONE\n"
            "    return min((a.severity for a in assessments), key=order.get)\n"
        ),
        # The filter on its own is invisible: an obligation that is
        # still to do has a severity of none, and none never wins the
        # minimum. The defect only shows when an obligation that is not
        # at risk carries a severity of its own, which is what cutting
        # the band on the obligation's value did. So the revert puts
        # both back together.
        also_in=[
            (
                "src/tco/engine.py",
                "    return replace(\n"
                "        assessment, severity=_severity_for(assessment.risk_amount, policy)\n"
                "    )\n",
                "    return replace(\n"
                "        assessment, severity=_severity_for(obligation.amount_at_risk, policy)\n"
                "    )\n",
            ),
        ],
        caught_by=(
            "tests/test_tco_engine.py::TestTheSeverity::"
            "test_the_worst_is_taken_over_the_overdue_ones"
        ),
    ),
    Revert(
        name="X9 -- the severity band was cut on the value and not on the risk",
        file="src/tco/engine.py",
        old=(
            "    return replace(\n"
            "        assessment, severity=_severity_for(assessment.risk_amount, policy)\n"
            "    )\n"
        ),
        new=(
            "    return replace(\n"
            "        assessment, severity=_severity_for(obligation.amount_at_risk, policy)\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_tco_engine.py::TestTheSeverity::"
            "test_it_is_cut_on_the_money_at_stake"
        ),
    ),
    Revert(
        name="X10 -- an obligation that was overdue was also called due soon",
        file="src/tco/engine.py",
        old=(
            "    due_soon = (\n"
            "        obligation.status is Status.OPEN\n"
            "        and not overdue\n"
            "        and days_until_due <= policy.lead_days\n"
            "    )\n"
        ),
        new=(
            "    due_soon = (\n"
            "        obligation.status is Status.OPEN\n"
            "        and days_until_due <= policy.lead_days\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_tco_engine.py::TestTheLeadTime::"
            "test_one_that_is_overdue_is_not_due_soon"
        ),
    ),
    Revert(
        name="X11 -- an obligation that was done was still called due soon",
        file="src/tco/engine.py",
        old=(
            "    due_soon = (\n"
            "        obligation.status is Status.OPEN\n"
            "        and not overdue\n"
            "        and days_until_due <= policy.lead_days\n"
            "    )\n"
        ),
        new=(
            "    due_soon = (\n"
            "        not overdue and days_until_due <= policy.lead_days\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_tco_engine.py::TestTheLeadTime::"
            "test_one_that_has_been_done_is_not_due_soon"
        ),
    ),
    Revert(
        name="X12 -- a late completion was not recorded as late",
        file="src/tco/engine.py",
        old=(
            "            days_overdue = max(\n"
            "                0, _days_between(obligation.completed_on, obligation.due_on)\n"
            "            )\n"
            "            completed_late = days_overdue > 0\n"
        ),
        new=(
            "            days_overdue = max(\n"
            "                0, _days_between(obligation.completed_on, obligation.due_on)\n"
            "            )\n"
            "            completed_late = False\n"
        ),
        caught_by=(
            "tests/test_tco_engine.py::TestTheLateness::"
            "test_an_obligation_that_was_done_late_records_the_delay"
        ),
    ),
    Revert(
        name="X13 -- the remedy cost was charged on obligations that were not late",
        file="src/tco/engine.py",
        old=(
            "    if obligation.status is Status.OPEN and overdue:\n"
            "        remedy_cost = policy.remedy_cost\n"
            "    else:\n"
            "        remedy_cost = 0.0\n"
        ),
        new=(
            "    if obligation.status is Status.OPEN:\n"
            "        remedy_cost = policy.remedy_cost\n"
            "    else:\n"
            "        remedy_cost = 0.0\n"
        ),
        caught_by=(
            "tests/test_tco_engine.py::TestTheRemedyCost::"
            "test_an_obligation_that_is_not_overdue_costs_nothing_yet"
        ),
    ),
    Revert(
        name="X14 -- the scheduled value was not reported separately from the risk",
        file="src/tco/engine.py",
        old=(
            "    return sum(\n"
            "        a.obligation.amount_at_risk\n"
            "        for a in assessments\n"
            "        if a.obligation.status is Status.OPEN and not a.overdue\n"
            "    )\n"
        ),
        new=(
            "    return sum(\n"
            "        a.obligation.amount_at_risk\n"
            "        for a in assessments\n"
            "        if a.obligation.status is Status.OPEN\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_tco_engine.py::TestTheMoneyAtStake::"
            "test_the_scheduled_value_is_reported_separately"
        ),
    ),
    Revert(
        name="X15 -- the report did not say the figure was the money at risk",
        file="src/tco/report.py",
        old=(
            "    lines.append(\"  the figures are the money at risk on each obligation\")\n"
        ),
        new=(
            "    lines.append(\"  the figures are the value of each obligation\")\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestTheOverdueList::"
            "test_it_says_what_the_figures_are"
        ),
    ),
    Revert(
        name="X16 -- the report did not separate the scheduled value from the risk",
        file="src/tco/report.py",
        old=(
            "    lines.append(\n"
            "        f\"  {_money(total_scheduled(assessments))} is scheduled to fall \"\n"
            "        f\"due on the ones that are still to do\"\n"
            "    )\n"
        ),
        new=(
            "    lines.append(\n"
            "        f\"  {_money(total_scheduled(assessments))} is on the book\"\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestTheHeadline::"
            "test_it_reports_the_scheduled_value_separately"
        ),
    ),
    Revert(
        name="X17 -- the report did not say what the cost of the delay was",
        file="src/tco/report.py",
        old=(
            "    lines.append(\n"
            "        f\"  {_money(total_cost_so_far(assessments))} of cost has run up \"\n"
            "        f\"while the overdue ones sat there\"\n"
            "    )\n"
        ),
        new=(
            "    lines.append(\n"
            "        f\"  {_money(total_cost_so_far(assessments))} of cost\"\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestTheHeadline::"
            "test_it_says_the_cost_of_the_delay"
        ),
    ),
    Revert(
        name="X18 -- an obligation due today was told to start it now",
        file="src/tco/report.py",
        old=(
            "        if assessment.days_until_due == 0:\n"
            "            return (\n"
            "                f\"The obligation {obligation.reference} falls due today, \"\n"
        ),
        new=(
            "        if assessment.due_soon:\n"
            "            return (\n"
            "                f\"The obligation {obligation.reference} falls due on \"\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestWhatToDo::"
            "test_an_obligation_due_today_is_told_it_is_due_today"
        ),
    ),
    Revert(
        name="X19 -- the report did not say what the authority would do",
        file="src/tco/report.py",
        old=(
            "    if consequence is Consequence.AUTOMATIC_DUTY:\n"
            "        return \"the duty is charged automatically\"\n"
        ),
        new=(
            "    if consequence is Consequence.AUTOMATIC_DUTY:\n"
            "        return \"nothing happens\"\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestWhatToDo::"
            "test_it_says_what_the_authority_will_do"
        ),
    ),
    Revert(
        name="X20 -- the report did not say what was at stake on an overdue obligation",
        file="src/tco/report.py",
        old=(
            "        f\"done, {what_happens}. What is at stake is \"\n"
            "        f\"{_money(assessment.risk_amount)}, which is \"\n"
            "        f\"{_money(obligation.amount_at_risk)} of duty plus \"\n"
        ),
        new=(
            "        f\"done, {what_happens}. \"\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestWhatToDo::"
            "test_it_says_what_is_at_stake"
        ),
    ),
    Revert(
        name="X21 -- a completed obligation had nowhere to appear",
        file="src/tco/report.py",
        old=(
            "    lines.append(\"\")\n"
            "    lines.append(\"WHAT WAS DONE LATE\")\n"
            "    late = [a for a in _by_severity(assessments) if a.completed_late]\n"
        ),
        new=(
            "    lines.append(\"\")\n"
            "    lines.append(\"WHAT WAS DONE LATE\")\n"
            "    late = []\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestWhatToDo::"
            "test_an_obligation_done_late_is_told_it_was_late"
        ),
    ),
    Revert(
        name="X22 -- an obligation done late was not told how late it was",
        file="src/tco/report.py",
        old=(
            "                f\"{obligation.completed_on.isoformat()}, \"\n"
            "                f\"{assessment.days_overdue} days late. It is done, so \"\n"
        ),
        new=(
            "                f\"{obligation.completed_on.isoformat()}. It is done, so \"\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestWhatToDo::"
            "test_an_obligation_done_late_is_told_it_was_late"
        ),
    ),
    Revert(
        name="X23 -- the report did not say an obligation did not apply",
        file="src/tco/report.py",
        old=(
            "    if obligation.status is Status.NOT_APPLICABLE:\n"
            "        return (\n"
            "            f\"The obligation {obligation.reference} does not apply to \"\n"
        ),
        new=(
            "    if obligation.status is Status.NOT_APPLICABLE:\n"
            "        return (\n"
            "            f\"The obligation {obligation.reference} is not on the book. \"\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestWhatToDo::"
            "test_an_obligation_that_does_not_apply_is_said_so"
        ),
    ),
    Revert(
        name="X24 -- the report did not say an obligation was done on time",
        file="src/tco/report.py",
        old=(
            "            f\"{obligation.due_on.isoformat()} and was done on time. \"\n"
            "            f\"There is nothing to do.\"\n"
        ),
        new=(
            "            f\"{obligation.due_on.isoformat()}. \"\n"
            "            f\"There is nothing to do.\"\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestWhatToDo::"
            "test_an_obligation_done_on_time_is_told_nothing_is_outstanding"
        ),
    ),
    Revert(
        name="X25 -- the block did not show the value and the risk separately",
        file="src/tco/report.py",
        old=(
            "    lines.append(f\"    at risk        {_money(assessment.risk_amount)}\")\n"
        ),
        new=(
            "    lines.append(f\"    at risk        {_money(obligation.amount_at_risk)}\")\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestTheObligationBlock::"
            "test_it_shows_the_value_and_what_is_at_stake_separately"
        ),
    ),
    Revert(
        name="X26 -- the block did not say the obligation was not done",
        file="src/tco/report.py",
        old=(
            "    completed = (\n"
            "        obligation.completed_on.isoformat() "
            "if obligation.completed_on else \"not done\"\n"
            "    )\n"
        ),
        new=(
            "    completed = (\n"
            "        obligation.completed_on.isoformat() "
            "if obligation.completed_on else \"none\"\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestTheObligationBlock::"
            "test_it_says_not_done_for_an_obligation_that_was_not_done"
        ),
    ),
    Revert(
        name="X27 -- the block did not show the consequence in words",
        file="src/tco/report.py",
        old=(
            "    if consequence is Consequence.DEMAND_FOR_SECURITY:\n"
            "        return \"security is demanded\"\n"
        ),
        new=(
            "    if consequence is Consequence.DEMAND_FOR_SECURITY:\n"
            "        return \"nothing happens\"\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestTheObligationBlock::"
            "test_it_shows_the_consequence_in_words"
        ),
    ),
    Revert(
        name="X28 -- the report did not explain what the resolutions meant",
        file="src/tco/report.py",
        old=(
            "    lines.append(\"\")\n"
            "    lines.append(\"WHAT THE RESOLUTIONS MEAN\")\n"
        ),
        new=(
            "    lines.append(\"\")\n"
            "    lines.append(\"WHAT TO DO INSTEAD\")\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestTheWholeReport::"
            "test_it_has_the_sections"
        ),
    ),
    Revert(
        name="X29 -- the report did not explain what the severities meant",
        file="src/tco/report.py",
        old=(
            "    lines.append(\"  critical     a great deal is at stake\")\n"
        ),
        new=(
            "    lines.append(\"  critical     the worst\")\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestTheWholeReport::"
            "test_it_explains_every_severity"
        ),
    ),
    Revert(
        name="X30 -- the report did not say the overdue list was the money at risk",
        file="src/tco/report.py",
        old=(
            "            f\"  {assessment.obligation.reference}  \"\n"
            "            f\"{_money(assessment.risk_amount)}  \"\n"
            "            f\"{assessment.severity.value}  \"\n"
        ),
        new=(
            "            f\"  {assessment.obligation.reference}  \"\n"
            "            f\"{_money(assessment.obligation.amount_at_risk)}  \"\n"
            "            f\"{assessment.severity.value}  \"\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestTheOverdueList::"
            "test_the_figure_beside_an_obligation_is_the_money_at_risk"
        ),
    ),
    Revert(
        name="X31 -- the report did not list the obligations that are coming",
        file="src/tco/report.py",
        old=(
            "    coming = [\n"
            "        a\n"
            "        for a in _by_severity(assessments)\n"
            "        if a.obligation.status is Status.OPEN and not a.overdue and not a.due_soon\n"
            "    ]\n"
        ),
        new=(
            "    coming = []\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestWhatIsComing::"
            "test_it_lists_the_ones_that_are_not_due_yet"
        ),
    ),
    Revert(
        name="X32 -- the report put an overdue obligation in the coming list",
        file="src/tco/report.py",
        old=(
            "        if a.obligation.status is Status.OPEN and not a.overdue and not a.due_soon\n"
        ),
        new=(
            "        if a.obligation.status is Status.OPEN and not a.due_soon\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestWhatIsComing::"
            "test_it_does_not_list_the_overdue_ones_there"
        ),
    ),
    Revert(
        name="X33 -- the report did not say when nothing fell due soon",
        file="src/tco/report.py",
        old=(
            "    if not soon:\n"
            "        lines.append(\"  nothing falls due in the lead time\")\n"
        ),
        new=(
            "    if not soon:\n"
            "        pass\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestTheDueSoonList::"
            "test_it_says_when_nothing_falls_due_soon"
        ),
    ),
    Revert(
        name="X34 -- the report did not say when nothing was overdue",
        file="src/tco/report.py",
        old=(
            "    if not overdue:\n"
            "        lines.append(\"  nothing: every obligation on the book is up to date\")\n"
        ),
        new=(
            "    if not overdue:\n"
            "        pass\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestTheOverdueList::"
            "test_it_says_when_there_is_nothing_overdue"
        ),
    ),
    Revert(
        name="X35 -- the report did not name the resolution beside an obligation",
        file="src/tco/report.py",
        old=(
            "    if assessment.resolution is Resolution.PROVIDE_SECURITY:\n"
            "        return \"provide security\"\n"
        ),
        new=(
            "    if assessment.resolution is Resolution.PROVIDE_SECURITY:\n"
            "        return \"complete the obligation\"\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestTheOverdueList::"
            "test_it_names_the_resolution"
        ),
    ),
    Revert(
        name="X36 -- a completed obligation had nowhere to appear",
        file="src/tco/report.py",
        old=(
            "    done = [\n"
            "        a for a in _by_severity(assessments) "
            "if a.obligation.status is Status.MET\n"
            "    ]\n"
        ),
        new=(
            "    done = []\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestWhatToDo::"
            "test_an_obligation_done_on_time_is_told_nothing_is_outstanding"
        ),
    ),
    Revert(
        name="X37 -- an obligation that does not apply had nowhere to appear",
        file="src/tco/report.py",
        old=(
            "    not_applicable = [\n"
            "        a\n"
            "        for a in _by_severity(assessments)\n"
            "        if a.obligation.status is Status.NOT_APPLICABLE\n"
            "    ]\n"
        ),
        new=(
            "    not_applicable = []\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestWhatToDo::"
            "test_an_obligation_that_does_not_apply_is_said_so"
        ),
    ),
    Revert(
        name="X38 -- a late completion was told about twice",
        file="src/tco/report.py",
        old=(
            "    for assessment in late:\n"
            "        lines.append(\n"
            "            f\"  {assessment.obligation.reference}  \"\n"
            "            f\"{assessment.days_overdue} days  \"\n"
            "            f\"{assessment.obligation.completed_on.isoformat()}\"\n"
            "        )\n"
        ),
        new=(
            "    for assessment in late:\n"
            "        lines.append(\n"
            "            f\"  {assessment.obligation.reference}  \"\n"
            "            f\"{assessment.days_overdue} days  \"\n"
            "            f\"{assessment.obligation.completed_on.isoformat()}\"\n"
            "        )\n"
            "        lines.append(f\"    {_action_text(assessment, policy)}\")\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestWhatToDo::"
            "test_a_completed_obligation_is_not_told_about_twice"
        ),
    ),
    Revert(
        name="X39 -- the block showed a negative number of days to a date that has passed",
        file="src/tco/report.py",
        old=(
            "    if assessment.days_until_due < 0:\n"
            "        lines.append(f\"    days to due    {-assessment.days_until_due} days ago\")\n"
            "    else:\n"
            "        lines.append(f\"    days to due    {assessment.days_until_due}\")\n"
        ),
        new=(
            "    lines.append(f\"    days to due    {assessment.days_until_due}\")\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestTheObligationBlock::"
            "test_it_does_not_show_a_negative_number_of_days_to_a_date_that_has_passed"
        ),
    ),
    Revert(
        name="X40 -- the prose reported the duty and not the money at stake",
        file="src/tco/report.py",
        old=(
            "        f\"{_money(assessment.risk_amount)}, which is \"\n"
            "        f\"{_money(obligation.amount_at_risk)} of duty plus \"\n"
        ),
        new=(
            "        f\"{_money(obligation.amount_at_risk)}, and \"\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestWhatToDo::"
            "test_it_says_what_is_at_stake"
        ),
    ),
    Revert(
        name="X41 -- an obligation due today was listed as zero days",
        file="src/tco/report.py",
        old=(
            "            f\"{_when(assessment.days_until_due)}  \"\n"
            "            f\"{_money(assessment.obligation.amount_at_risk)}  \"\n"
            "            f\"{_kind_text(assessment.obligation.kind)}\"\n"
        ),
        new=(
            "            f\"{assessment.days_until_due} days  \"\n"
            "            f\"{_money(assessment.obligation.amount_at_risk)}  \"\n"
            "            f\"{_kind_text(assessment.obligation.kind)}\"\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestTheDueSoonList::"
            "test_it_says_an_obligation_due_today_is_due_today"
        ),
    ),
    Revert(
        name="X42 -- the due soon list named the kind in codes",
        file="src/tco/report.py",
        old=(
            "            f\"{_kind_text(assessment.obligation.kind)}\"\n"
        ),
        new=(
            "            f\"{assessment.obligation.kind.value}\"\n"
        ),
        caught_by=(
            "tests/test_tco_report.py::TestTheDueSoonList::"
            "test_it_names_the_kind_in_words"
        ),
    ),
]


def _noticed(output: str) -> bool:
    """Whether a test actually failed.

    A suite that BREAKS is not a suite that NOTICED. A collection
    ERROR -- the package will not import, or the file will not parse --
    is the checker breaking, and it would count as guarded for every
    defect it touched. Only a FAILED test counts.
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
