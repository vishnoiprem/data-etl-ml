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
        name="X1 -- a different registration number silenced the shipment entirely",
        file="src/scr/engine.py",
        old=(
            "        if overlap < 0.60:\n"
            "            return MatchStrength.NONE, MatchBasis.NAME\n"
            "        return MatchStrength.POSSIBLE, MatchBasis.REGISTRATION_DIFFERS\n"
        ),
        new=(
            "        if overlap < 0.60:\n"
            "            return MatchStrength.NONE, MatchBasis.NAME\n"
            "        return MatchStrength.NONE, MatchBasis.NAME\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheMatch::"
            "test_a_name_close_to_a_listed_name_with_a_different_number_is_still_looked_at"
        ),
    ),
    Revert(
        name="X2 -- the state-owned rule only fired when the name matched a list",
        file="src/scr/engine.py",
        old=(
            "    for party in shipment.parties():\n"
            "        if not party.state_owned:\n"
            "            continue\n"
        ),
        new=(
            "    for party in shipment.parties():\n"
            "        if not party.state_owned or best_strength is MatchStrength.NONE:\n"
            "            continue\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheStateOwnedRule::"
            "test_a_state_owned_party_is_flagged_even_when_its_name_is_on_no_list"
        ),
    ),
    Revert(
        name="X3 -- a shipment with a risk and no money was called none",
        file="src/scr/engine.py",
        old=(
            "    if not risks:\n"
            "        return Severity.NONE\n"
            "    if exposure <= 0.0:\n"
            "        return Severity.LOW\n"
        ),
        new=(
            "    if exposure <= 0.0:\n"
            "        return Severity.NONE\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheSeverity::"
            "test_a_shipment_with_a_risk_and_no_money_is_low_and_not_none"
        ),
    ),
    Revert(
        name="X4 -- a bank match told the business to ship and to hold at once",
        file="src/scr/engine.py",
        old=(
            "                action_text=(\n"
            "                    f\"Do not ship this. The {party_role.value} is a listed \"\n"
            "                    f\"party, and the goods will be taken and the deal \"\n"
            "                    f\"penalised if they move.\"\n"
            "                    if not replaceable\n"
            "                    else f\"Change the {party_role.value} on this shipment. \"\n"
            "                    f\"{party_name} is a listed party, and the authority will \"\n"
            "                    f\"not let the payment go through it.\"\n"
            "                ),\n"
        ),
        new=(
            "                action_text=(\n"
            "                    f\"Do not ship this. The {party_role.value} is a listed \"\n"
            "                    f\"party, and the goods will be taken and the deal \"\n"
            "                    f\"penalised if they move.\"\n"
            "                ),\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheActions::"
            "test_a_carrier_match_is_told_to_change_the_carrier"
        ),
    ),
    Revert(
        name="X5 -- a match on a carrier carried the whole value of the goods",
        file="src/scr/engine.py",
        old=(
            "    if replaceable and best_strength is MatchStrength.EXACT:\n"
            "        exposure = 0.0\n"
            "        remediation_cost = _remediation_for(shipment, policy)\n"
            "        clearance_cost = 0.0\n"
            "    else:\n"
        ),
        new=(
            "    if False:\n"
            "        exposure = 0.0\n"
            "        remediation_cost = _remediation_for(shipment, policy)\n"
            "        clearance_cost = 0.0\n"
            "    else:\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheExposure::"
            "test_a_match_on_a_carrier_carries_no_exposure"
        ),
    ),
    Revert(
        name="X6 -- the headline count and the row verdict were made on different rules",
        file="src/scr/report.py",
        old=(
            "    look_into = sum(1 for assessment in assessments if assessment.needs_checking)\n"
        ),
        new=(
            "    look_into = sum(\n"
            "        1\n"
            "        for assessment in assessments\n"
            "        if assessment.clear_to_ship and assessment.risks\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_scr_report.py::TestTheBook::"
            "test_the_look_into_count_matches_the_rows"
        ),
    ),
    Revert(
        name="X7 -- a possible match was never held, however much was behind it",
        file="src/scr/engine.py",
        old=(
            "    else:\n"
            "        clear_to_ship = not _worth_holding(shipment, best_strength, policy)\n"
        ),
        new=(
            "    else:\n"
            "        clear_to_ship = True\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheVerdict::"
            "test_a_possible_match_on_the_supplier_is_held_when_it_is_worth_holding"
        ),
    ),
    Revert(
        name="X8 -- a held possible match was worth only the cost of looking at it",
        file="src/scr/engine.py",
        old=(
            "    penalty = shipment.value * policy.penalty_rate\n"
            "    goods = shipment.value * policy.goods_loss_rate\n"
            "    exposure = penalty + goods\n"
            "    if strength is MatchStrength.POSSIBLE and not held:\n"
            "        exposure += shipment.value * policy.review_cost_rate\n"
            "    return exposure\n"
        ),
        new=(
            "    penalty = shipment.value * policy.penalty_rate\n"
            "    goods = shipment.value * policy.goods_loss_rate\n"
            "    exposure = penalty + goods\n"
            "    if strength is MatchStrength.POSSIBLE:\n"
            "        exposure = shipment.value * policy.review_cost_rate\n"
            "    return exposure\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheExposure::"
            "test_a_held_possible_match_carries_the_value_of_the_goods"
        ),
    ),
    Revert(
        name="X9 -- the block said the goods were at risk beside a clear-to-ship verdict",
        file="src/scr/report.py",
        old=(
            "    if assessment.exposure > 0.0:\n"
            "        lines.append(f\"    at risk          {_money(assessment.exposure)}\")\n"
            "    else:\n"
            "        lines.append(\"    at risk          0.00\")\n"
        ),
        new=(
            "    lines.append(f\"    at risk          {_money(assessment.shipment.value)}\")\n"
        ),
        caught_by=(
            "tests/test_scr_report.py::TestTheShipmentBlock::"
            "test_the_block_does_not_contradict_the_verdict"
        ),
    ),
    Revert(
        name="X10 -- the attention row showed the value of the goods on a let-go shipment",
        file="src/scr/report.py",
        old=(
            "        if assessment.exposure > 0.0:\n"
            "            at_stake = _money(assessment.exposure)\n"
            "        else:\n"
            "            at_stake = _money(assessment.remediation_cost)\n"
        ),
        new=(
            "        at_stake = _money(assessment.exposure)\n"
        ),
        caught_by=(
            "tests/test_scr_report.py::TestTheAttentionRows::"
            "test_a_row_for_a_shipment_that_will_not_be_stopped_shows_the_cost_of_putting_it_right"
        ),
    ),
    Revert(
        name="X11 -- the cost of putting a shipment right was not reported",
        file="src/scr/report.py",
        old=(
            "    remediation = total_remediation_cost(assessments)\n"
            "    if remediation > 0.0:\n"
            "        lines.append(\n"
            "            f\"  {_money(remediation)} is what it would cost to put right the \"\n"
            "            f\"shipments that can move once a party has been changed\"\n"
            "        )\n"
        ),
        new=(
            "    remediation = total_remediation_cost(assessments)\n"
        ),
        caught_by=(
            "tests/test_scr_report.py::TestTheBook::"
            "test_the_remediation_cost_is_stated_separately"
        ),
    ),
    Revert(
        name="X12 -- the legend listed a risk the engine could never produce",
        file="src/scr/model.py",
        old=(
            "    #: The party matched is not the party the authority would stop.\n"
            "    LOW_IMPACT_ROLE = \"low_impact_role\"\n"
        ),
        new=(
            "    #: The party matched is not the party the authority would stop.\n"
            "    LOW_IMPACT_ROLE = \"low_impact_role\"\n"
            "\n"
            "    #: The shipment has already been screened against this list.\n"
            "    ALREADY_SCREENED = \"already_screened\"\n"
        ),
        caught_by=(
            "tests/test_scr_report.py::TestTheLegend::"
            "test_the_legend_does_not_claim_a_risk_the_engine_cannot_produce"
        ),
    ),
    Revert(
        name="X13 -- a held possible match was told it could move",
        file="src/scr/engine.py",
        old=(
            "        if not clear_to_ship:\n"
            "            # The shipment is being held, so the action has to say what\n"
            "            # to do while it is held. Telling the reader that the\n"
            "            # shipment can move once the paperwork is reissued, on a\n"
            "            # shipment the tool has just said is held, is a page that\n"
            "            # says two contradictory things at once.\n"
            "            action_text = (\n"
            "                f\"Hold this shipment. \"\n"
            "                f\"{action_text} \"\n"
            "                f\"The shipment does not move until somebody has looked at it.\"\n"
            "            )\n"
        ),
        new=(
            "        if False:\n"
            "            action_text = action_text\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheActions::"
            "test_a_held_possible_match_is_told_to_hold"
        ),
    ),
    Revert(
        name="X14 -- a registration mismatch was asked as a question with no answer",
        file="src/scr/engine.py",
        old=(
            "                action_text = (\n"
            "                    f\"Check the registration number on {party_name}'s \"\n"
            "                    f\"paperwork against the list entry {listed_name}. If the \"\n"
            "                    f\"number on the paperwork is wrong, this shipment can \"\n"
            "                    f\"move once the paperwork is reissued; if the number is \"\n"
            "                    f\"right and the name on the list is wrong, the list entry \"\n"
            "                    f\"has to be corrected instead.\"\n"
            "                )\n"
        ),
        new=(
            "                action_text = (\n"
            "                    f\"Check whether {party_name} is {listed_name}. If it is, \"\n"
            "                    f\"this shipment cannot move; if it is not, screen it \"\n"
            "                    f\"again and keep the record of the check.\"\n"
            "                )\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheActions::"
            "test_a_registration_mismatch_is_not_a_question_about_whether_a_name_is_itself"
        ),
    ),
    Revert(
        name="X15 -- the low-impact role gave two instructions where one was wanted",
        file="src/scr/engine.py",
        old=(
            "                action_text=(\n"
            "                    f\"Screening note for the file: the {party_role.value} on \"\n"
            "                    f\"this shipment is a listed party. The shipment itself \"\n"
            "                    f\"does not have to be held.\"\n"
            "                ),\n"
        ),
        new=(
            "                action_text=(\n"
            "                    f\"Hold this shipment until the {party_role.value} has been \"\n"
            "                    f\"changed.\"\n"
            "                ),\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheActions::"
            "test_a_carrier_match_does_not_tell_the_business_to_hold_the_goods"
        ),
    ),
    Revert(
        name="X16 -- a shipment that is not held was charged for clearing",
        file="src/scr/report.py",
        old=(
            "    if assessment.clearance_cost > 0.0 and not assessment.clear_to_ship:\n"
        ),
        new=(
            "    if assessment.clearance_cost > 0.0:\n"
        ),
        caught_by=(
            "tests/test_scr_report.py::TestTheShipmentBlock::"
            "test_a_shipment_that_is_not_held_is_not_charged_for_clearing"
        ),
    ),
    Revert(
        name="X17 -- the risk counts on the book were not reported",
        file="src/scr/report.py",
        old=(
            "    if found:\n"
            "        lines.append(f\"  the risks on the book are: {found}\")\n"
        ),
        new=(
            "    if False:\n"
            "        lines.append(f\"  the risks on the book are: {found}\")\n"
        ),
        caught_by=(
            "tests/test_scr_report.py::TestTheBook::test_the_risk_counts_are_stated"
        ),
    ),
    Revert(
        name="X18 -- a match on a carrier held the shipment",
        file="src/scr/engine.py",
        old=(
            "    if replaceable:\n"
            "        clear_to_ship = True\n"
            "    elif best_strength in (MatchStrength.EXACT, MatchStrength.STRONG):\n"
            "        clear_to_ship = False\n"
        ),
        new=(
            "    if best_strength in (MatchStrength.EXACT, MatchStrength.STRONG):\n"
            "        clear_to_ship = False\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheVerdict::"
            "test_a_match_on_the_carrier_is_not_held"
        ),
    ),
    Revert(
        name="X19 -- the words that say nothing were compared as if they said something",
        file="src/scr/engine.py",
        old=(
            "    words = re.split(r\"[^a-z0-9]+\", name.lower())\n"
            "    return frozenset(word for word in words if word and word not in _NOISE)\n"
        ),
        new=(
            "    words = re.split(r\"[^a-z0-9]+\", name.lower())\n"
            "    return frozenset(word for word in words if word)\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheMatch::"
            "test_the_company_suffix_is_not_part_of_the_name"
        ),
    ),
    Revert(
        name="X20 -- the exposure counted a shipment that is not going to be stopped",
        file="src/scr/engine.py",
        old=(
            "def total_exposure(assessments: tuple[ShipmentAssessment, ...]) -> float:\n"
            "    \"\"\"The money at risk across the book.\n"
            "\n"
            "    This is the money lost if the authority stops the shipments that\n"
            "    are going to be stopped. A shipment that is not going to be\n"
            "    stopped is not counted here, whatever it is worth: the goods on\n"
            "    it are not going to be taken.\n"
            "    \"\"\"\n"
            "    return sum(assessment.exposure for assessment in assessments)\n"
        ),
        new=(
            "def total_exposure(assessments: tuple[ShipmentAssessment, ...]) -> float:\n"
            "    \"\"\"The money at risk across the book.\"\"\"\n"
            "    return sum(\n"
            "        assessment.shipment.value\n"
            "        for assessment in assessments\n"
            "        if assessment.clear_to_ship\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheTotals::"
            "test_the_exposure_does_not_count_a_shipment_that_will_not_be_stopped"
        ),
    ),
    Revert(
        name="X21 -- the clearance cost counted shipments that are not held",
        file="src/scr/engine.py",
        old=(
            "    return sum(\n"
            "        assessment.clearance_cost\n"
            "        for assessment in assessments\n"
            "        if not assessment.clear_to_ship\n"
            "    )\n"
        ),
        new=(
            "    return sum(\n"
            "        assessment.clearance_cost\n"
            "        for assessment in assessments\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheTotals::"
            "test_the_clearance_cost_counts_only_the_shipments_that_are_held"
        ),
    ),
    Revert(
        name="X22 -- the remediation cost was added to the exposure",
        file="src/scr/engine.py",
        old=(
            "    return sum(assessment.remediation_cost for assessment in assessments)\n"
        ),
        new=(
            "    return sum(\n"
            "        assessment.remediation_cost + assessment.exposure\n"
            "        for assessment in assessments\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheTotals::"
            "test_the_remediation_cost_is_never_added_to_the_exposure"
        ),
    ),
    Revert(
        name="X23 -- a shipment was worth holding however little it was worth",
        file="src/scr/engine.py",
        old=(
            "    if strength is MatchStrength.POSSIBLE:\n"
            "        return shipment.value > _clearance_cost_for(shipment, policy) > 0.0\n"
            "    return False\n"
        ),
        new=(
            "    if strength is MatchStrength.POSSIBLE:\n"
            "        return True\n"
            "    return False\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheVerdict::"
            "test_a_possible_match_is_not_held_when_it_is_not_worth_holding"
        ),
    ),
    Revert(
        name="X24 -- the worst shipment did not come first in the attention list",
        file="src/scr/report.py",
        old=(
            "    return sorted(\n"
            "        assessments,\n"
            "        key=lambda assessment: (\n"
            "            order[assessment.severity],\n"
            "            -assessment.exposure,\n"
            "            assessment.shipment.shipment_number,\n"
            "        ),\n"
            "    )\n"
        ),
        new=(
            "    return sorted(\n"
            "        assessments,\n"
            "        key=lambda assessment: assessment.shipment.shipment_number,\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_scr_report.py::TestTheAttentionRows::"
            "test_the_worst_shipment_comes_first"
        ),
    ),
    Revert(
        name="X25 -- a clean shipment said the risk was none twice",
        file="src/scr/report.py",
        old=(
            "    if assessment.risks:\n"
            "        for risk in assessment.risks:\n"
            "            lines.append(f\"    risk                {risk.kind.value}\")\n"
            "            lines.append(f\"      {risk.reason_text}\")\n"
            "            lines.append(f\"      WHAT TO DO        {risk.action_text}\")\n"
            "    else:\n"
            "        lines.append(\"    risk                none\")\n"
        ),
        new=(
            "    lines.append(\"    risk                none\")\n"
            "    if assessment.risks:\n"
            "        for risk in assessment.risks:\n"
            "            lines.append(f\"    risk                {risk.kind.value}\")\n"
            "            lines.append(f\"      {risk.reason_text}\")\n"
            "            lines.append(f\"      WHAT TO DO        {risk.action_text}\")\n"
        ),
        caught_by=(
            "tests/test_scr_report.py::TestTheShipmentBlock::"
            "test_a_shipment_with_a_risk_does_not_also_say_the_risk_is_none"
        ),
    ),
    Revert(
        name="X26 -- the value of the goods was not reported on a shipment",
        file="src/scr/report.py",
        old=(
            "    lines.append(f\"    value            {_money(shipment.value)}\")\n"
        ),
        new=(
            "    lines.append(\"    value            unknown\")\n"
        ),
        caught_by=(
            "tests/test_scr_report.py::TestTheShipmentBlock::test_the_block_states_the_value"
        ),
    ),
    Revert(
        name="X27 -- the shipment was not named on its block",
        file="src/scr/report.py",
        old=(
            "    lines: list[str] = [f\"  {shipment.shipment_number}\"]\n"
        ),
        new=(
            "    lines: list[str] = [\"  a shipment\"]\n"
        ),
        caught_by=(
            "tests/test_scr_report.py::TestTheShipmentBlock::"
            "test_the_block_is_headed_with_the_shipment_number"
        ),
    ),
    Revert(
        name="X28 -- the matched party and the list entry were not named",
        file="src/scr/report.py",
        old=(
            "    if assessment.matched_party is not None:\n"
            "        lines.append(f\"    matched party    "
            "{assessment.matched_party.name}\")\n"
            "        lines.append(f\"    party role       "
            "{assessment.matched_party.role.value}\")\n"
            "    if assessment.matched_listed is not None:\n"
            "        lines.append(f\"    listed as        "
            "{assessment.matched_listed.name}\")\n"
        ),
        new=(
            "    if assessment.matched_party is not None:\n"
            "        lines.append(f\"    party role       "
            "{assessment.matched_party.role.value}\")\n"
        ),
        caught_by=(
            "tests/test_scr_report.py::TestTheShipmentBlock::"
            "test_the_block_names_the_matched_party_and_the_list_entry"
        ),
    ),
    Revert(
        name="X29 -- the shipment was held and told not to ship at the same time",
        file="src/scr/report.py",
        old=(
            "    lines.append(f\"    verdict          {assessment.verdict}\")\n"
        ),
        new=(
            "    lines.append(\"    verdict          clear to ship\")\n"
        ),
        caught_by=(
            "tests/test_scr_report.py::TestTheShipmentBlock::test_the_block_states_the_verdict"
        ),
    ),
    Revert(
        name="X30 -- the report did not say what to do",
        file="src/scr/report.py",
        old=(
            "    lines.append(\"\")\n"
            "    lines.append(\"WHAT TO DO\")\n"
            "    for assessment in _by_severity(assessments):\n"
            "        if not assessment.risks:\n"
            "            continue\n"
            "        lines.append(f\"  {assessment.shipment.shipment_number}\")\n"
            "        for risk in assessment.risks:\n"
            "            lines.append(f\"    {risk.action_text}\")\n"
        ),
        new=(
            "    lines.append(\"\")\n"
            "    lines.append(\"WHAT TO DO\")\n"
        ),
        caught_by=(
            "tests/test_scr_report.py::TestTheWholeReport::"
            "test_the_report_states_what_to_do"
        ),
    ),
    Revert(
        name="X31 -- a let-go possible match was worth only the cost of the check",
        file="src/scr/engine.py",
        old=(
            "    penalty = shipment.value * policy.penalty_rate\n"
            "    goods = shipment.value * policy.goods_loss_rate\n"
            "    exposure = penalty + goods\n"
            "    if strength is MatchStrength.POSSIBLE and not held:\n"
            "        exposure += shipment.value * policy.review_cost_rate\n"
            "    return exposure\n"
        ),
        new=(
            "    if strength is MatchStrength.POSSIBLE:\n"
            "        if not held:\n"
            "            return shipment.value * policy.review_cost_rate\n"
            "    penalty = shipment.value * policy.penalty_rate\n"
            "    goods = shipment.value * policy.goods_loss_rate\n"
            "    return penalty + goods\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheExposure::"
            "test_a_let_go_possible_match_still_carries_the_goods_at_risk"
        ),
    ),
    Revert(
        name="X32 -- clearing a small shipment was free",
        file="src/scr/engine.py",
        old=(
            "    return max(\n"
            "        shipment.value * policy.clearance_cost_rate,\n"
            "        policy.min_clearance_cost,\n"
            "    )\n"
        ),
        new=(
            "    return shipment.value * policy.clearance_cost_rate\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheClearanceFloor::"
            "test_a_small_shipment_still_costs_something_to_clear"
        ),
    ),
    Revert(
        name="X33 -- a shipment that had to be checked was called clear to ship",
        file="src/scr/model.py",
        old=(
            "        if self.needs_checking:\n"
            "            return \"check it before it moves\"\n"
        ),
        new=(
            "        if False:\n"
            "            return \"check it before it moves\"\n"
        ),
        caught_by=(
            "tests/test_scr_engine.py::TestTheVerdictWords::"
            "test_a_let_go_possible_match_has_to_be_checked_before_it_moves"
        ),
    ),
    Revert(
        name="X34 -- the headline counted every shipment with a risk on it",
        file="src/scr/report.py",
        old=(
            "    look_into = sum(1 for assessment in assessments if assessment.needs_checking)\n"
        ),
        new=(
            "    look_into = sum(\n"
            "        1\n"
            "        for assessment in assessments\n"
            "        if assessment.clear_to_ship and assessment.risks\n"
            "    )\n"
        ),
        caught_by=(
            "tests/test_scr_report.py::TestTheBook::"
            "test_the_look_into_count_matches_the_rows"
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
