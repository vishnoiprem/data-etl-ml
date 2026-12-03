#!/usr/bin/env python3
"""Prove the tests guard something.

Each entry undoes one decision the code makes. The suite must FAIL
when the decision is undone. A revert that passes silently proves
nothing, and the cure is always to find out why the fixture did not
isolate the rule -- never to weaken the assertion.

Run it with no arguments.
"""

from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "fcr"
ENGINE = SRC / "engine.py"
REPORT = SRC / "report.py"
MODEL = SRC / "model.py"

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
        name="the cap is the package limit only, and not the higher of the two",
        path=ENGINE,
        old=(
            "    per_package = SDR_PER_PACKAGE * rate * claim.packages\n"
            "    per_kilogram = SDR_PER_KILOGRAM * rate * claim.weight_kg\n"
            "    return max(per_package, per_kilogram)"
        ),
        new=(
            "    per_package = SDR_PER_PACKAGE * rate * claim.packages\n"
            "    return per_package"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheCap::"
            "test_heavy_cargo_is_capped_by_its_weight"
        ),
    ),
    Revert(
        name="the sea conventions are given COGSA's limits",
        path=ENGINE,
        old=(
            "    if regime is Regime.COGSA:\n"
            "        per_package = COGSA_PER_PACKAGE * claim.packages\n"
            "        per_ton = COGSA_PER_TON / 1000.0 * claim.weight_kg\n"
            "        return max(per_package, per_ton)"
        ),
        new=(
            "    if regime is Regime.HAGUE_VISBY:\n"
            "        per_package = COGSA_PER_PACKAGE * claim.packages\n"
            "        per_ton = COGSA_PER_TON / 1000.0 * claim.weight_kg\n"
            "        return max(per_package, per_ton)"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheCap::"
            "test_cogsa_uses_its_own_limits"
        ),
    ),
    Revert(
        name="CMR is given the SDR rate instead of the gold franc rate",
        path=ENGINE,
        old=(
            "    rate = policy.gold_franc_rate if regime is Regime.CMR else policy.sdr_rate"
        ),
        new=(
            "    rate = policy.sdr_rate"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheCap::"
            "test_cmr_uses_the_gold_franc_rate_not_the_sdr_rate"
        ),
    ),
    Revert(
        name="English law is given a convention cap",
        path=ENGINE,
        old=(
            "    if regime is Regime.ENGLISH_LAW:\n"
            "        # English law has no convention cap. The carrier's liability is\n"
            "        # the loss, subject to the common law of negligence.\n"
            "        return claim.goods_value"
        ),
        new=(
            "    if regime is Regime.ENGLISH_LAW:\n"
            "        return 666.67 * policy.sdr_rate * claim.packages"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheCap::"
            "test_english_law_has_no_convention_cap"
        ),
    ),
    Revert(
        name="a general claim is given the damage time bar",
        path=ENGINE,
        old=(
            "    if claim.loss_type in _DAMAGE_LOSSES:\n"
            "        return TIME_BARS[regime].get(claim.loss_type, GENERAL_CLAIM_DAYS)\n"
            "    return GENERAL_CLAIM_DAYS"
        ),
        new=(
            "    if claim.loss_type in _DAMAGE_LOSSES:\n"
            "        return TIME_BARS[regime].get(claim.loss_type, GENERAL_CLAIM_DAYS)\n"
            "    return 3"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheTimeBar::"
            "test_a_general_claim_has_a_year_not_a_few_days"
        ),
    ),
    Revert(
        name="CMR is given the sea conventions' damage time bars",
        path=ENGINE,
        old=(
            "    Regime.CMR: {\n"
            "        LossType.APPARENT_DAMAGE: 7,\n"
            "        LossType.CONCEALED_DAMAGE: 14,\n"
            "    },"
        ),
        new=(
            "    Regime.CMR: {\n"
            "        LossType.APPARENT_DAMAGE: 3,\n"
            "        LossType.CONCEALED_DAMAGE: 7,\n"
            "    },"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheTimeBar::"
            "test_cmr_gives_apparent_damage_seven_days"
        ),
    ),
    Revert(
        name="a claim notified after the bar is treated as in time",
        path=ENGINE,
        old=(
            "        time_bar_missed = (\n"
            "            claim.notified_on is None\n"
            "            and days_to_bar < 0\n"
            "        ) or (\n"
            "            claim.notified_on is not None\n"
            "            and claim.notified_on.toordinal() > time_bar_on.toordinal()\n"
            "        )"
        ),
        new=(
            "        time_bar_missed = (\n"
            "            claim.notified_on is None\n"
            "            and days_to_bar < 0\n"
            "        )"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheTimeBar::"
            "test_a_claim_notified_after_the_bar_has_missed_it"
        ),
    ),
    Revert(
        name="the shipper's own fault does not reduce the carrier's liability",
        path=ENGINE,
        old=(
            "    if fault is Fault.SHIPPER:\n"
            "        return 2.0 / 3.0"
        ),
        new=(
            "    if fault is Fault.SHIPPER:\n"
            "        return 0.0"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheFault::"
            "test_the_shippers_own_fault_reduces_the_carriers_liability"
        ),
    ),
    Revert(
        name="a maritime peril does not halve the liability under CMR",
        path=ENGINE,
        old=(
            "    if regime is Regime.CMR and fault is Fault.CARRIER_WITH_PERIL:\n"
            "        return 0.5"
        ),
        new=(
            "    if regime is Regime.CMR and fault is Fault.CARRIER_WITH_PERIL:\n"
            "        return 0.0"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheFault::"
            "test_cmr_halves_the_liability_when_a_maritime_peril_is_involved"
        ),
    ),
    Revert(
        name="the carrier's fault reduces its liability under the sea conventions",
        path=ENGINE,
        old=(
            "    if fault is Fault.SHIPPER:\n"
            "        return 2.0 / 3.0\n"
            "    if regime is Regime.CMR and fault is Fault.CARRIER_WITH_PERIL:\n"
            "        return 0.5\n"
            "    return 0.0"
        ),
        new=(
            "    if fault is Fault.SHIPPER:\n"
            "        return 2.0 / 3.0\n"
            "    if regime is Regime.CMR and fault is Fault.CARRIER_WITH_PERIL:\n"
            "        return 0.5\n"
            "    if fault is Fault.CARRIER:\n"
            "        return 0.5\n"
            "    return 0.0"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheFault::"
            "test_the_carriers_own_fault_does_not_reduce_its_liability"
        ),
    ),
    Revert(
        name="the insurer pays the whole loss on top of what the carrier pays",
        path=ENGINE,
        old=(
            "        insurance_recovery = max(0.0, min(loss - carrier_recovery, "
            "loss) - policy.deductible)"
        ),
        new=(
            "        insurance_recovery = max(0.0, min(loss, loss) - policy.deductible)"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheIndemnity::"
            "test_the_insurer_does_not_pay_what_the_carrier_has_paid"
        ),
    ),
    Revert(
        name="the two routes together are allowed to exceed the loss",
        path=ENGINE,
        old=(
            "        insurance_recovery = max(0.0, min(loss - carrier_recovery, "
            "loss) - policy.deductible)"
        ),
        new=(
            "        insurance_recovery = max(0.0, min(loss - carrier_recovery, "
            "loss) - policy.deductible)\n"
            "        insurance_recovery += carrier_recovery"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheIndemnity::"
            "test_the_two_routes_together_never_exceed_the_loss"
        ),
    ),
    Revert(
        name="the deductible is treated as money that cannot be recovered",
        path=ENGINE,
        old=(
            "    deductible_retained = min(policy.deductible, max(0.0, loss - total))\n"
            "\n"
            "    # What is lost for good: the carrier's share on a claim that has run\n"
            "    # out of time, and the part of the loss neither route reaches.\n"
            "    unrecovered = max(0.0, loss - total - deductible_retained)"
        ),
        new=(
            "    deductible_retained = 0.0\n"
            "\n"
            "    # What is lost for good: the carrier's share on a claim that has run\n"
            "    # out of time, and the part of the loss neither route reaches.\n"
            "    unrecovered = max(0.0, loss - total)"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheDeductible::"
            "test_the_deductible_is_not_lost"
        ),
    ),
    Revert(
        name="the deductible is not shown as money the shipper kept",
        path=ENGINE,
        old=(
            "    deductible_retained = min(policy.deductible, max(0.0, loss - total))"
        ),
        new=(
            "    deductible_retained = 0.0"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheDeductible::"
            "test_the_deductible_is_not_recovered"
        ),
    ),
    Revert(
        name="a barred claim still shows the carrier owing money",
        path=ENGINE,
        old=(
            "    if time_bar_missed:\n"
            "        carrier_recovery = 0.0\n"
            "        carrier_lost = would_pay\n"
            "    else:\n"
            "        carrier_recovery = would_pay\n"
            "        carrier_lost = 0.0"
        ),
        new=(
            "    carrier_recovery = would_pay\n"
            "    carrier_lost = 0.0"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheBarredClaim::"
            "test_the_carrier_owes_nothing"
        ),
    ),
    Revert(
        name="a barred claim's carrier share is not shown as lost",
        path=ENGINE,
        old=(
            "    if time_bar_missed:\n"
            "        carrier_recovery = 0.0\n"
            "        carrier_lost = would_pay\n"
            "    else:\n"
            "        carrier_recovery = would_pay\n"
            "        carrier_lost = 0.0"
        ),
        new=(
            "    carrier_recovery = would_pay\n"
            "    carrier_lost = 0.0"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheBarredClaim::"
            "test_the_carriers_share_is_lost_rather_than_owed"
        ),
    ),
    Revert(
        name="a barred claim is told to claim on the insurer for the wrong reason",
        path=ENGINE,
        old=(
            "            return Resolution.CLAIM_ON_THE_INSURER_AFTER_THE_BAR"
        ),
        new=(
            "            return Resolution.CLAIM_ON_THE_INSURER"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheBarredClaim::"
            "test_the_resolution_is_to_claim_on_the_insurer_after_the_bar"
        ),
    ),
    Revert(
        name="a waived cap rescues a barred claim",
        path=ENGINE,
        old=(
            "    if time_bar_missed:\n"
            "        carrier_recovery = 0.0\n"
            "        carrier_lost = would_pay\n"
            "    else:\n"
            "        carrier_recovery = would_pay\n"
            "        carrier_lost = 0.0"
        ),
        new=(
            "    carrier_recovery = would_pay\n"
            "    carrier_lost = 0.0"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheBarredClaim::"
            "test_a_waived_cap_does_not_rescue_a_barred_claim"
        ),
    ),
    Revert(
        name="the carrier is allowed to pay more than the goods were worth",
        path=ENGINE,
        old=(
            "    would_pay = min(after_fault, loss)"
        ),
        new=(
            "    would_pay = after_fault"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheCap::"
            "test_the_carrier_never_pays_more_than_the_loss"
        ),
    ),
    Revert(
        name="the claim cost is charged on claims that cannot be brought",
        path=ENGINE,
        old=(
            "        if a.carrier_recovery > 0.0 and a.resolution is not Resolution.DO_NOT_CLAIM"
        ),
        new=(
            "        if a.resolution is not Resolution.DO_NOT_CLAIM"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheBook::"
            "test_the_claim_cost_is_only_for_claims_worth_bringing"
        ),
    ),
    Revert(
        name="the report does not say the time bar has passed",
        path=REPORT,
        old=(
            "    if assessment.time_bar_missed:\n"
            "        lines.append(\n"
            "            f\"    The time bar has passed. The claim has to be notified to \"\n"
            "            f\"the carrier by {assessment.time_bar_on.isoformat()}, and that \"\n"
            "            f\"date is behind us, so the carrier can refuse it outright.\"\n"
            "        )"
        ),
        new=(
            "    if False:\n"
            "        lines.append(\n"
            "            f\"    The time bar has passed. The claim has to be notified to \"\n"
            "            f\"the carrier by {assessment.time_bar_on.isoformat()}, and that \"\n"
            "            f\"date is behind us, so the carrier can refuse it outright.\"\n"
            "        )"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheBarredClaim::"
            "test_it_says_the_bar_has_passed"
        ),
    ),
    Revert(
        name="the report does not say the carrier's share is lost",
        path=REPORT,
        old=(
            "            f\"been {_money(assessment.cap)} at most. Because the claim has \"\n"
            "            f\"run out of time, that money is lost.\""
        ),
        new=(
            "            f\"been {_money(assessment.cap)} at most. Because the claim has \"\n"
            "            f\"run out of time, that money is lost.\".replace(\"lost\", \"held\")"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheBarredClaim::"
            "test_it_says_the_carriers_share_is_lost"
        ),
    ),
    Revert(
        name="the report quotes the cost of bringing a claim that is dead",
        path=REPORT,
        old=(
            "    elif assessment.carrier_recovery > 0.0:\n"
            "        lines.append(\n"
            "            f\"    {_money(assessment.total_recovered)} of the loss can be \"\n"
            "            f\"recovered. {_instruction(assessment)}: it costs \"\n"
            "            f\"{_money(the_policy.claim_cost)} to bring the carrier claim.\"\n"
            "        )"
        ),
        new=(
            "    elif assessment.carrier_recovery > 0.0 or assessment.total_recovered > 0.0:\n"
            "        lines.append(\n"
            "            f\"    {_money(assessment.total_recovered)} of the loss can be \"\n"
            "            f\"recovered. {_instruction(assessment)}: it costs \"\n"
            "            f\"{_money(the_policy.claim_cost)} to bring the carrier claim.\"\n"
            "        )"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheBarredClaim::"
            "test_it_does_not_quote_the_cost_of_bringing_a_dead_claim"
        ),
    ),
    Revert(
        name="a barred claim is told the cap was too low rather than that the bar passed",
        path=REPORT,
        old=(
            "            \"Claim on the insurer for the whole loss. The claim against the \"\n"
            "            \"carrier ran out of time, so the carrier's share is lost and \"\n"
            "            \"there is nothing to bring\""
        ),
        new=(
            "            \"Claim on the insurer for the whole loss. The carrier's cap is \"\n"
            "            \"too low to cover it\""
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheBarredClaim::"
            "test_it_does_not_say_the_caps_too_low"
        ),
    ),
    Revert(
        name="a waived cap is said to rescue a claim that has run out of time",
        path=REPORT,
        old=(
            "    if assessment.time_bar_missed:\n"
            "        # The carrier owes nothing, whatever the cap. A carrier that has\n"
            "        # waived its limit still has the right to refuse a claim that was\n"
            "        # made too late, so the waiver cannot rescue a barred claim.\n"
            "        lines.append(\n"
            "            f\"    Under this convention the carrier's liability would have \"\n"
            "            f\"been {_money(assessment.cap)} at most. Because the claim has \"\n"
            "            f\"run out of time, that money is lost.\"\n"
            "        )\n"
            "    elif assessment.terms.cap_waived:"
        ),
        new=(
            "    if assessment.terms.cap_waived:"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheBarredClaim::"
            "test_it_does_not_contradict_itself_about_the_waiver"
        ),
    ),
    Revert(
        name="English law is given a convention limit in the report",
        path=REPORT,
        old=(
            "    elif assessment.terms.regime is Regime.ENGLISH_LAW:\n"
            "        lines.append(\n"
            "            f\"    English law sets no convention limit on the carrier's \"\n"
            "            f\"liability, so the carrier owes \"\n"
            "            f\"{_money(assessment.carrier_recovery)}.\"\n"
            "        )"
        ),
        new=(
            "    elif False:\n"
            "        lines.append(\n"
            "            f\"    English law sets no convention limit on the carrier's \"\n"
            "            f\"liability, so the carrier owes \"\n"
            "            f\"{_money(assessment.carrier_recovery)}.\"\n"
            "        )"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheCap::"
            "test_english_law_is_not_given_a_convention_limit"
        ),
    ),
    Revert(
        name="the deductible is reported as money that cannot be recovered",
        path=REPORT,
        old=(
            "    if assessment.unrecovered > 0.0:\n"
            "        lines.append(\n"
            "            f\"    {_money(assessment.unrecovered)} cannot be recovered by \"\n"
            "            f\"either route. {_instruction(assessment)}.\"\n"
            "        )"
        ),
        new=(
            "    if assessment.unrecovered > 0.0 "
            "or assessment.deductible_retained > 0.0:\n"
            "        lines.append(\n"
            "            f\"    {_money(assessment.unrecovered "
            "+ assessment.deductible_retained)} \"\n"
            "            f\"cannot be recovered by either route. \"\n"
            "            f\"{_instruction(assessment)}.\"\n"
            "        )"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheMoneyIsNotConfused::"
            "test_the_deductible_is_not_said_to_be_unrecoverable"
        ),
    ),
    Revert(
        name="the deductible is not shown in the figures",
        path=REPORT,
        old=(
            "    lines.append(f\"    deductible kept   {_money(assessment.deductible_retained)}\")"
        ),
        new=(
            "    lines.append(f\"    deductible kept   {_money(0.0)}\")"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheMoneyIsNotConfused::"
            "test_the_deductible_is_shown_as_kept"
        ),
    ),
    Revert(
        name="an apparent damage claim is given an a",
        path=REPORT,
        old=(
            "    if text.startswith(_AN_VOWEL):\n"
            "        return \"an\"\n"
            "    return \"a\""
        ),
        new=(
            "    if False:\n"
            "        return \"an\"\n"
            "    return \"a\""
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheWording::"
            "test_an_apparent_damage_claim_takes_an_an"
        ),
    ),
    Revert(
        name="one package is written as one packages",
        path=REPORT,
        old=(
            "    if count == 1:\n"
            "        return \"1 package\"\n"
            "    return f\"{count} packages\""
        ),
        new=(
            "    return f\"{count} packages\""
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheWording::"
            "test_one_package_is_not_one_packages"
        ),
    ),
    Revert(
        name="the report says the carrier is making good the whole loss when it is not",
        path=REPORT,
        old=(
            "        if assessment.carrier_recovery >= claim.goods_value:"
        ),
        new=(
            "        if assessment.insurance_recovery <= 0.0:"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheWording::"
            "test_the_deductible_ending_the_insurance_is_not_called_a_whole_loss"
        ),
    ),
    Revert(
        name="the report says the money under the deductible was lost",
        path=REPORT,
        old=(
            "        else:\n"
            "            # The carrier has paid what it can, and what is left is below\n"
            "            # the deductible. The money is not lost: the shipper keeps it.\n"
            "            # Saying \"the insurer owes 0.00 for the rest of the loss\"\n"
            "            # would read as a shortfall when nothing is short.\n"
            "            lines.append(\n"
            "                f\"    The carrier owes {_money(assessment.carrier_recovery)}. \"\n"
            "                f\"What is left of the loss is below the deductible, so the \"\n"
            "                f\"insurer is not asked for anything and the \"\n"
            "                f\"{_money(assessment.deductible_retained)} is kept.\"\n"
            "            )"
        ),
        new=(
            "        else:\n"
            "            lines.append(\n"
            "                f\"    The insurer owes {_money(assessment.insurance_recovery)} \"\n"
            "                f\"for the rest of the loss. The two between them cannot \"\n"
            "                f\"exceed the loss, because insurance is indemnity.\"\n"
            "            )"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheWording::"
            "test_it_says_the_money_under_the_deductible_is_kept"
        ),
    ),
    Revert(
        name="the report says the insurer pays the rest of the loss when it pays all of it",
        path=REPORT,
        old=(
            "        elif assessment.insurance_recovery > 0.0 "
            "and assessment.carrier_recovery > 0.0:\n"
            "            lines.append(\n"
            "                f\"    The insurer owes {_money(assessment.insurance_recovery)} \"\n"
            "                f\"for the rest of the loss. The two between them cannot \"\n"
            "                f\"exceed the loss, because insurance is indemnity.\"\n"
            "            )"
        ),
        new=(
            "        elif assessment.insurance_recovery > 0.0:\n"
            "            lines.append(\n"
            "                f\"    The insurer owes {_money(assessment.insurance_recovery)} \"\n"
            "                f\"for the rest of the loss. The two between them cannot \"\n"
            "                f\"exceed the loss, because insurance is indemnity.\"\n"
            "            )"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheWording::"
            "test_it_says_the_insurer_pays_the_whole_loss_when_there_is_no_carrier_claim"
        ),
    ),
    Revert(
        name="the report describes an uninsured claim as if it were insured",
        path=REPORT,
        old=(
            "        lines.append(render_claim(a))"
        ),
        new=(
            "        lines.append(render_claim(replace(a, policy=policy)))"
        ),
        also=(
            (
                "from fcr.engine import (",
                "from dataclasses import replace\n"
                "from fcr.engine import (",
            ),
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheClaimOnItsOwn::"
            "test_a_book_never_describes_an_uninsured_claim_as_insured"
        ),
    ),
    Revert(
        name="the report says the insurer owes nothing on an uninsured claim",
        path=REPORT,
        old=(
            "    else:\n"
            "        lines.append(\n"
            "            f\"    There is no cargo insurance on this shipment, so the \"\n"
            "            f\"carrier is the only route to the money.\"\n"
            "        )"
        ),
        new=(
            "    else:\n"
            "        lines.append(\n"
            "            f\"    The insurer owes {_money(assessment.insurance_recovery)} \"\n"
            "            f\"for the rest of the loss. The two between them cannot \"\n"
            "            f\"exceed the loss, because insurance is indemnity.\"\n"
            "        )"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheUninsuredClaim::"
            "test_it_does_not_say_the_insurer_owes_nothing"
        ),
    ),
    Revert(
        name="the falling due list does not use the policy's lead days",
        path=ENGINE,
        old=(
            "        and a.days_to_time_bar <= policy.lead_days"
        ),
        new=(
            "        and a.days_to_time_bar <= 0"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheFallingDue::"
            "test_it_uses_the_lead_days_from_the_policy"
        ),
    ),
    Revert(
        name="the report does not say why the carrier owes less than the cap",
        path=REPORT,
        old=(
            "        if assessment.fault_reduction > 0.0:"
        ),
        new=(
            "        if False:"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheCap::"
            "test_it_says_why_the_shippers_own_fault_reduces_the_carriers_liability"
        ),
    ),
    Revert(
        name="the report blames the shipper for a loss that was the carrier's own",
        path=REPORT,
        old=(
            "    if assessment.claim.fault is Fault.SHIPPER:"
        ),
        new=(
            "    if assessment.fault_reduction >= 1.0 / 3.0:"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheCap::"
            "test_it_says_why_a_maritime_peril_halves_the_carriers_liability"
        ),
    ),
    Revert(
        name="the report does not say that weak evidence has to be put in order",
        path=REPORT,
        old=(
            "    if claim.evidence is Evidence.STRONG:"
        ),
        new=(
            "    if True:"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheWording::"
            "test_weak_evidence_is_said_to_be_a_problem"
        ),
    ),
    Revert(
        name="the report tells a barred claim to press the carrier",
        path=REPORT,
        old=(
            "        if assessment.time_bar_missed:\n"
            "            return (\n"
            "                \"Get the evidence in order, then claim on the insurer. The \"\n"
            "                \"claim against the carrier ran out of time, so the insurer \"\n"
            "                \"is the only route to the money\"\n"
            "            )"
        ),
        new=(
            "        if False:\n"
            "            return (\n"
            "                \"Get the evidence in order, then claim on the insurer. The \"\n"
            "                \"claim against the carrier ran out of time, so the insurer \"\n"
            "                \"is the only route to the money\"\n"
            "            )"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheWording::"
            "test_a_barred_claim_with_no_evidence_says_to_claim_on_the_insurer"
        ),
    ),
    Revert(
        name="the report does not say the evidence has to be put in order on a barred claim",
        path=REPORT,
        old=(
            "        if assessment.claim.evidence is not Evidence.STRONG:\n"
            "            return (\n"
            "                \"Get the evidence in order, then claim on the insurer for \"\n"
            "                \"the whole loss. The claim against the carrier ran out of \"\n"
            "                \"time, so the carrier's share is lost and there is nothing \"\n"
            "                \"to bring\"\n"
            "            )"
        ),
        new=(
            "        if False:\n"
            "            return (\n"
            "                \"Get the evidence in order, then claim on the insurer for \"\n"
            "                \"the whole loss. The claim against the carrier ran out of \"\n"
            "                \"time, so the carrier's share is lost and there is nothing \"\n"
            "                \"to bring\"\n"
            "            )"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheWording::"
            "test_a_barred_claim_with_weak_evidence_says_to_claim_on_the_insurer"
        ),
    ),
    Revert(
        name="a claim that has not been made is treated as one to press",
        path=ENGINE,
        old=(
            "    if claim.notified_on is None:\n"
            "        # The claim has not been made yet. There is no carrier to press:\n"
            "        # the claim has to be made first.\n"
            "        if not evidence_holds:\n"
            "            return Resolution.COMPLETE_THE_EVIDENCE\n"
            "        if not has_time_bar:"
        ),
        new=(
            "    if False:\n"
            "        # The claim has not been made yet. There is no carrier to press:\n"
            "        # the claim has to be made first.\n"
            "        if not evidence_holds:\n"
            "            return Resolution.COMPLETE_THE_EVIDENCE\n"
            "        if not has_time_bar:"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheResolution::"
            "test_a_claim_that_has_not_been_made_is_to_be_claimed_before_the_bar"
        ),
    ),
    Revert(
        name="the report tells a claim that has not been made to press the carrier",
        path=REPORT,
        old=(
            "        if assessment.claim.notified_on is None:\n"
            "            if assessment.time_bar_on is None:\n"
            "                return (\n"
            "                    \"Get the evidence in order, then claim the carrier. The \"\n"
            "                    \"claim has not been made yet, and English law sets no \"\n"
            "                    \"convention time bar, so the limitation period is what \"\n"
            "                    \"has to be checked\"\n"
            "                )\n"
            "            return (\n"
            "                \"Get the evidence in order, then claim the carrier before the \"\n"
            "                \"time bar. The claim has not been made yet, and after the bar \"\n"
            "                \"the carrier can refuse it outright\"\n"
            "            )"
        ),
        new=(
            "        if assessment.claim.notified_on is None:\n"
            "            if assessment.time_bar_on is None:\n"
            "                return (\n"
            "                    \"Get the evidence in order, then claim the carrier. The \"\n"
            "                    \"claim has not been made yet, and English law sets no \"\n"
            "                    \"convention time bar, so the limitation period is what \"\n"
            "                    \"has to be checked\"\n"
            "                )\n"
            "            if False:\n"
            "                return (\n"
            "                    \"Get the evidence in order, then claim the "
            "carrier before the \"\n"
            "                    \"time bar. The claim has not been made yet, "
            "and after the bar \"\n"
            "                    \"the carrier can refuse it outright\"\n"
            "                )"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheWording::"
            "test_a_claim_that_has_not_been_made_with_no_evidence_is_told_to_make_it"
        ),
    ),
    Revert(
        name="the report does not mention the evidence on a claim that has not been made",
        path=REPORT,
        old=(
            "    if resolution is Resolution.CLAIM_BEFORE_THE_TIME_BAR:\n"
            "        if assessment.claim.evidence is not Evidence.STRONG:"
        ),
        new=(
            "    if resolution is Resolution.CLAIM_BEFORE_THE_TIME_BAR:\n"
            "        if False:"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheWording::"
            "test_a_claim_that_has_not_been_made_with_weak_evidence_is_told_to_fix_it_first"
        ),
    ),
    Revert(
        name="the falling due list shows only the carrier's share of what is at stake",
        path=REPORT,
        old=(
            "                f\"    {a.claim.reference}  {_money(a.total_recovered)}  \""
        ),
        new=(
            "                f\"    {a.claim.reference}  {_money(a.carrier_recovery)}  \""
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheFallingDue::"
            "test_it_shows_the_whole_amount_at_stake_not_just_the_carriers_share"
        ),
    ),
    Revert(
        name="English law carries a convention bar date again",
        path=ENGINE,
        old=(
            "        time_bar_on = None\n"
            "        days_to_bar = None\n"
        ),
        new=(
            "        time_bar_on = policy.as_at\n"
            "        days_to_bar = 0\n"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheTimeBar::"
            "test_english_law_carries_no_bar_date"
        ),
    ),
    Revert(
        name="an unnotified English law claim races a bar that does not exist",
        path=ENGINE,
        old=(
            "        if not has_time_bar:"
        ),
        new=(
            "        if False:"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheTimeBar::"
            "test_an_english_law_claim_is_never_told_to_claim_before_a_bar"
        ),
    ),
    Revert(
        name="the report prints a bar date that the convention never set",
        path=REPORT,
        old=(
            "        lines.append(\"    time bar on       none\")"
        ),
        new=(
            "        lines.append(\n"
            "            f\"    time bar on       {assessment.time_bar_on.isoformat()}\"\n"
            "        )"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheEnglishLawClaim::"
            "test_it_shows_that_there_is_no_bar"
        ),
    ),
    Revert(
        name="the report gives an English law claim a bar to count down to",
        path=REPORT,
        old=(
            "    elif assessment.time_bar_on is None:"
        ),
        new=(
            "    elif False:"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheEnglishLawClaim::"
            "test_an_unnotified_claim_is_not_given_a_bar_to_count_down_to"
        ),
    ),
    Revert(
        name="the report calls an English law claim made in time",
        path=REPORT,
        old=(
            "        if assessment.time_bar_on is None:\n"
            "            # English law sets no convention bar, so the claim cannot be\n"
            "            # described as in time. Saying it was made in time would be a\n"
            "            # statement the tool cannot support.\n"
            "            return (\n"
            "                \"Press the carrier for payment. The claim is supported, and \"\n"
            "                \"English law sets no convention time bar, so the limitation \"\n"
            "                \"period is what has to be checked\"\n"
            "            )\n"
        ),
        new="",
        test=(
            "tests/test_fcr_report.py::"
            "TestTheEnglishLawClaim::"
            "test_it_does_not_say_the_claim_was_made_in_time_in_the_instruction"
        ),
    ),
    Revert(
        name="a claim that has no bar is never listed as still needing making",
        path=REPORT,
        old=(
            "    unmade = unmade_claims(assessments)\n"
            "    if unmade:"
        ),
        new=(
            "    unmade = unmade_claims(assessments)\n"
            "    if False:"
        ),
        test=(
            "tests/test_fcr_report.py::"
            "TestTheUnmadeClaims::"
            "test_it_has_its_own_section"
        ),
    ),
    Revert(
        name="the unmade list is empty even when there are unmade claims",
        path=ENGINE,
        old=(
            "    out = [\n"
            "        a\n"
            "        for a in assessments\n"
            "        if a.claim.notified_on is None\n"
            "        and a.days_to_time_bar is None\n"
            "        and a.carrier_recovery > 0.0\n"
            "    ]"
        ),
        new=(
            "    out = [\n"
            "        a\n"
            "        for a in assessments\n"
            "        if a.claim.notified_on is None\n"
            "        and a.days_to_time_bar is None\n"
            "        and a.carrier_recovery > 0.0\n"
            "        and False\n"
            "    ]"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheUnmadeClaims::"
            "test_an_unmade_claim_with_no_bar_is_in_the_list"
        ),
    ),
    Revert(
        name="a claim with a bar is listed as still needing making",
        path=ENGINE,
        old=(
            "        if a.claim.notified_on is None\n"
            "        and a.days_to_time_bar is None\n"
            "        and a.carrier_recovery > 0.0\n"
        ),
        new=(
            "        if a.claim.notified_on is None\n"
            "        and a.carrier_recovery > 0.0\n"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheUnmadeClaims::"
            "test_an_unmade_claim_with_a_bar_is_not_in_the_list"
        ),
    ),
    Revert(
        name="the unmade list is not ordered by the money at stake",
        path=ENGINE,
        old=(
            "    return tuple(sorted(out, key=lambda a: a.total_recovered, reverse=True))"
        ),
        new=(
            "    return tuple(out)"
        ),
        test=(
            "tests/test_fcr_engine.py::"
            "TestTheUnmadeClaims::"
            "test_the_list_is_ordered_by_the_money_at_stake"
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
