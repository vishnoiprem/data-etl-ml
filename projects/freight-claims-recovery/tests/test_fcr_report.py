"""The report: what the reader is shown, and what they are not shown."""

from __future__ import annotations

from datetime import date

from fcr.engine import assess
from fcr.model import (
    CarrierRoute,
    CarrierTerms,
    Claim,
    Evidence,
    Fault,
    LossType,
    Policy,
    Regime,
)
from fcr.report import render_claim, render_report

AS_AT = date(2026, 3, 31)


def make_policy(**overrides) -> Policy:
    """A policy, with the settings the demo uses."""
    base = {
        "as_at": AS_AT,
        "insured": True,
        "deductible": 0.0,
        "covers_loss": True,
        "sdr_rate": 1.30,
        "gold_franc_rate": 1.40,
        "claim_cost": 500.0,
        "critical_value": 100_000.0,
        "high_value": 25_000.0,
        "medium_value": 5_000.0,
        "lead_days": 30,
    }
    base.update(overrides)
    return Policy(**base)


def make_claim(**overrides) -> Claim:
    """A claim, with sensible defaults."""
    base = {
        "reference": "FRT-TEST-0001",
        "loss_type": LossType.CONCEALED_DAMAGE,
        "fault": Fault.CARRIER,
        "goods_value": 50_000.0,
        "packages": 10,
        "weight_kg": 3_000.0,
        "delivered_on": date(2026, 3, 20),
        "notified_on": date(2026, 3, 24),
        "evidence": Evidence.STRONG,
        "note": "a pallet went missing",
    }
    base.update(overrides)
    return Claim(**base)


def make_terms(**overrides) -> CarrierTerms:
    """The terms of a carriage."""
    base = {"regime": Regime.HAGUE_VISBY, "route": CarrierRoute.CONVENTION}
    base.update(overrides)
    return CarrierTerms(**base)


def report_for(*claims, policy=None, terms=None) -> str:
    """The report for a set of claims."""
    the_policy = policy or make_policy()
    the_terms = terms or make_terms()
    return render_report(assess(tuple(claims), the_policy, the_terms), the_policy)


def section(text: str, heading: str) -> str:
    """One section of the report, by its heading.

    A section runs from its heading to the next heading. The headings
    are the lines in capitals; the claims inside a section start in
    column one, so indentation cannot be used to find the end.
    """
    lines = text.splitlines()
    out: list[str] = []
    inside = False
    for line in lines:
        if line.startswith(heading):
            inside = True
            continue
        if inside and line and not line.startswith(" ") and line.isupper():
            break
        if inside:
            out.append(line)
    return "\n".join(out)


class TestTheHeadline:
    """The first thing the reader sees."""

    def test_it_says_what_the_book_lost(self):
        text = report_for(make_claim())
        assert "The book lost 50,000.00" in text

    def test_it_says_what_can_be_recovered(self):
        text = report_for(make_claim())
        assert "of it can be recovered" in text

    def test_it_says_what_the_carriers_owe(self):
        text = report_for(make_claim())
        assert "from the carriers" in text

    def test_it_says_what_the_insurers_owe(self):
        text = report_for(make_claim())
        assert "from the insurers" in text

    def test_it_says_the_loss_and_the_recovery_add_up(self):
        # The book summary shows the loss and the recovery, so a reader
        # can check the arithmetic.
        text = report_for(make_claim(goods_value=185_000.0))
        assert "money lost             185,000.00" in text


class TestTheMoneyIsNotConfused:
    """The figures are kept apart."""

    def test_the_deductible_is_not_said_to_be_unrecoverable(self):
        # The deductible is money the shipper kept. Calling it money
        # that cannot be recovered tells the business it has lost money
        # it still has.
        claim = make_claim(goods_value=50_000.0)
        text = report_for(claim, policy=make_policy(deductible=2_500.0))
        assert "2,500.00 cannot be recovered by either route" not in text

    def test_the_deductible_is_shown_as_kept(self):
        claim = make_claim(goods_value=50_000.0)
        text = report_for(claim, policy=make_policy(deductible=2_500.0))
        assert "deductible kept   2,500.00" in text

    def test_the_book_says_the_deductible_is_kept(self):
        claim = make_claim(goods_value=50_000.0)
        text = report_for(claim, policy=make_policy(deductible=2_500.0))
        assert "kept under deductible  2,500.00" in text

    def test_the_carrier_never_owes_more_than_the_loss(self):
        claim = make_claim(goods_value=500.0, packages=1, weight_kg=20.0)
        text = report_for(claim)
        assert "carrier owes      500.00" in text

    def test_the_two_routes_do_not_exceed_the_loss(self):
        claim = make_claim(goods_value=185_000.0)
        text = report_for(claim)
        assert "total recovered   185,000.00" in text


class TestTheBarredClaim:
    """A claim that has run out of time."""

    def _text(self):
        return report_for(make_claim(notified_on=None))

    def test_it_says_the_bar_has_passed(self):
        # The bar passing is the most urgent fact on the claim and it
        # cannot be left to be inferred from a negative number.
        assert "The time bar has passed" in self._text()

    def test_it_says_the_carrier_can_refuse_it_outright(self):
        assert "the carrier can refuse it outright" in self._text()

    def test_it_does_not_say_the_carrier_owes_money(self):
        # A claim the carrier can refuse is a claim the carrier does not
        # owe anything on.
        assert "carrier owes      0.00" in self._text()

    def test_it_shows_the_carriers_share_as_lost(self):
        assert "carrier lost      " in self._text()

    def test_it_says_the_carriers_share_is_lost(self):
        assert "that money is lost" in self._text()

    def test_it_says_to_claim_on_the_insurer(self):
        assert "Claim on the insurer for the whole loss" in self._text()

    def test_it_does_not_say_the_caps_too_low(self):
        # A claim that ran out of time is a different mistake from a
        # claim the carrier's cap could not cover.
        assert "The carrier's cap is too low to cover it" not in self._text()

    def test_it_does_not_quote_the_cost_of_bringing_a_dead_claim(self):
        # There is no carrier claim left to bring.
        assert "to bring the carrier claim" not in self._text()

    def test_a_waived_cap_does_not_rescue_it(self):
        # A carrier that has waived its limit still has the right to
        # refuse a claim that was made too late, so the report must not
        # say the carrier owes the whole loss.
        text = report_for(make_claim(notified_on=None), terms=make_terms(cap_waived=True))
        assert "the carrier owes the whole loss" not in text

    def test_it_does_not_contradict_itself_about_the_waiver(self):
        text = report_for(make_claim(notified_on=None), terms=make_terms(cap_waived=True))
        assert "waive its limit" not in text


class TestTheCap:
    """The cap is the carrier's limit, not a limit on the loss."""

    def test_it_says_the_carriers_liability_is_limited(self):
        text = report_for(make_claim())
        assert "the carrier's liability is limited to" in text

    def test_english_law_is_not_given_a_convention_limit(self):
        # English law sets no convention limit. Saying "limited to" is
        # wrong, because there is no limit to state.
        text = report_for(make_claim(), terms=make_terms(regime=Regime.ENGLISH_LAW))
        assert "the carrier's liability is limited to" not in text
        assert "sets no convention limit" in text

    def test_it_says_why_the_shippers_own_fault_reduces_the_carriers_liability(self):
        # The cap and the amount owed are different numbers. Without the
        # reason the reader is left with a gap and no explanation of it.
        claim = make_claim(fault=Fault.SHIPPER)
        text = report_for(claim)
        assert "takes off two thirds of the carrier's liability" in text

    def test_it_says_why_a_maritime_peril_halves_the_carriers_liability(self):
        claim = make_claim(fault=Fault.CARRIER_WITH_PERIL)
        text = report_for(claim, terms=make_terms(regime=Regime.CMR))
        assert "takes off half of the carrier's liability" in text

    def test_it_does_not_blame_the_shipper_when_the_carrier_was_at_fault(self):
        # The burden of showing the carrier was not at fault is on the
        # carrier, so nothing is taken off its liability.
        claim = make_claim(fault=Fault.CARRIER)
        text = report_for(claim)
        assert "takes off" not in text


class TestTheUninsuredClaim:
    """A shipment with no cargo insurance."""

    def _text(self):
        return report_for(
            make_claim(goods_value=29_000.0),
            policy=make_policy(insured=False, covers_loss=False),
        )

    def test_it_says_there_is_no_cargo_insurance(self):
        assert "There is no cargo insurance on this shipment" in self._text()

    def test_it_says_the_carrier_is_the_only_route(self):
        assert "the carrier is the only route to the money" in self._text()

    def test_it_does_not_say_the_insurer_owes_nothing(self):
        # "The insurer owes 0.00" reads as a shortfall. When there is no
        # insurance at all there is no insurer to talk about.
        assert "The insurer owes" not in self._text()

    def test_it_shows_the_money_that_is_lost(self):
        assert "cannot be recovered by either route" in self._text()


class TestTheWording:
    """The prose reads properly."""

    def test_weak_evidence_is_said_to_be_a_problem(self):
        # "The evidence is weak" on its own is a fact the reader has to
        # act on by themselves. The report has to say that it will not
        # hold a claim up on its own.
        claim = make_claim(evidence=Evidence.WEAK)
        text = report_for(claim)
        assert "it will not hold a claim up on its own" in text

    def test_good_evidence_is_not_said_to_be_a_problem(self):
        claim = make_claim(evidence=Evidence.STRONG)
        text = report_for(claim)
        assert "it will not hold a claim up on its own" not in text

    def test_a_barred_claim_with_weak_evidence_says_to_claim_on_the_insurer(self):
        # There is no carrier claim left to bring, so the reader must not
        # be told to press the carrier. The evidence has to be put in
        # order first, whoever the claim is against.
        claim = make_claim(notified_on=None, evidence=Evidence.WEAK)
        text = report_for(claim)
        assert "Get the evidence in order, then claim on the insurer" in text
        assert "then press the carrier" not in text

    def test_a_barred_claim_with_no_evidence_says_to_claim_on_the_insurer(self):
        # The evidence does not hold the claim up at all, so the only
        # route to the money is the insurer. The reader must not be sent
        # to the carrier: there is no carrier claim left to bring.
        claim = make_claim(notified_on=None, evidence=Evidence.NONE)
        text = report_for(claim)
        assert "Get the evidence in order, then claim on the insurer" in text
        assert "then press the carrier" not in text

    def test_a_claim_that_has_not_been_made_is_not_told_to_press_the_carrier(self):
        # The claim has not been made. Telling the reader to press the
        # carrier would send them to a door that has not been opened, and
        # it would contradict the line above it.
        claim = make_claim(notified_on=None, delivered_on=date(2026, 3, 30))
        text = report_for(claim)
        assert "Claim the carrier before the time bar" in text
        assert "Press the carrier for payment" not in text

    def test_a_claim_that_has_not_been_made_does_not_say_it_was_made_in_time(self):
        # This is the claim's own sentence. The glossary uses the same
        # phrase for a different resolution, so the assertion has to be
        # made on the claim and not on the whole report.
        claim = make_claim(notified_on=None, delivered_on=date(2026, 3, 30))
        text = render_claim(assess((claim,), make_policy(), make_terms())[0])
        assert "it was made in time" not in text

    def test_a_claim_that_has_not_been_made_with_no_evidence_is_told_to_make_it(self):
        claim = make_claim(
            notified_on=None,
            delivered_on=date(2026, 3, 30),
            evidence=Evidence.NONE,
        )
        text = report_for(claim)
        assert "then claim the carrier before the time bar" in text
        assert "then press the carrier" not in text

    def test_a_claim_that_has_not_been_made_with_weak_evidence_is_told_to_fix_it_first(self):
        # The claim has not been made and the evidence is weak. Both gaps
        # have to be named, and the evidence comes first because the claim
        # cannot be made without it.
        claim = make_claim(
            notified_on=None,
            delivered_on=date(2026, 3, 30),
            evidence=Evidence.WEAK,
        )
        text = report_for(claim)
        assert "Get the evidence in order, then claim the carrier before the time bar" in text

    def test_an_apparent_damage_claim_takes_an_an(self):
        claim = make_claim(loss_type=LossType.APPARENT_DAMAGE)
        text = report_for(claim)
        assert "an apparent damage claim" in text

    def test_a_concealed_damage_claim_takes_an_a(self):
        text = report_for(make_claim(loss_type=LossType.CONCEALED_DAMAGE))
        assert "a concealed damage claim" in text

    def test_one_package_is_not_one_packages(self):
        claim = make_claim(packages=1)
        text = report_for(claim)
        assert "carried in 1 package weighing" in text

    def test_several_packages_are_plural(self):
        claim = make_claim(packages=12)
        text = report_for(claim)
        assert "carried in 12 packages weighing" in text

    def test_the_fault_is_a_reason_not_a_label(self):
        claim = make_claim(fault=Fault.SHIPPER)
        text = report_for(claim)
        assert "The loss was the shipper's own fault" in text

    def test_no_raw_underscores_are_shown(self):
        claim = make_claim(fault=Fault.CARRIER_WITH_PERIL)
        text = report_for(claim)
        assert "carrier_with_peril" not in text

    def test_it_says_the_carrier_makes_good_the_whole_loss_only_when_it_does(self):
        # The carrier's cap is above the loss here, so the carrier is
        # making good all of it.
        claim = make_claim(goods_value=500.0, packages=1, weight_kg=20.0)
        text = report_for(claim)
        assert "The carrier is making good the whole loss" in text

    def test_it_does_not_say_the_carrier_makes_good_the_whole_loss_when_it_does_not(self):
        # The carrier's cap is below the loss here, so saying the carrier
        # is making good the whole loss would be false.
        claim = make_claim(goods_value=29_000.0)
        text = report_for(claim)
        assert "The carrier is making good the whole loss" not in text

    def test_the_deductible_ending_the_insurance_is_not_called_a_whole_loss(
        self,
    ):
        # The carrier pays 8,666.71 of a 29,000 loss and the rest is
        # below the deductible, so the insurer is asked for nothing. The
        # carrier has still not made good the whole loss, and saying it
        # has would leave the 20,333.29 looking like it was lost.
        claim = make_claim(goods_value=29_000.0)
        policy = make_policy(deductible=25_000.0)
        text = report_for(claim, policy=policy)
        assert "The carrier is making good the whole loss" not in text

    def test_it_says_the_money_under_the_deductible_is_kept(self):
        # What is under the deductible was never lost. The shipper keeps
        # it, and the report has to say so. This is the claim's own
        # sentence: the book summary says the same thing in its own
        # words, so the assertion has to be made on the claim.
        claim = make_claim(goods_value=29_000.0)
        policy = make_policy(deductible=25_000.0)
        text = render_claim(assess((claim,), policy, make_terms())[0])
        assert "20,333.29 is kept" in text
        assert "is kept under the deductibles" not in text

    def test_it_does_not_say_the_insurer_owes_nothing_is_a_shortfall(self):
        # "The insurer owes 0.00 for the rest of the loss" reads as a
        # shortfall. Nothing is short: the money is under the deductible.
        claim = make_claim(goods_value=29_000.0)
        policy = make_policy(deductible=25_000.0)
        text = report_for(claim, policy=policy)
        assert "The insurer owes 0.00" not in text

    def test_it_says_the_insurer_pays_the_whole_loss_when_there_is_no_carrier_claim(self):
        claim = make_claim(notified_on=None)
        text = report_for(claim)
        assert "for the whole loss, less the deductible" in text

    def test_it_says_the_insurer_pays_the_rest_when_the_carrier_is_paying(self):
        text = report_for(make_claim())
        assert "for the rest of the loss" in text


class TestTheFallingDue:
    """The claims whose time bar is close."""

    def test_it_shows_the_whole_amount_at_stake_not_just_the_carriers_share(self):
        # The list is a list of what is at stake. The insurer's money is
        # at stake on the claim as much as the carrier's, so showing only
        # the carrier's share makes the claim look far smaller than it is.
        claim = make_claim(notified_on=None, delivered_on=date(2026, 3, 30))
        text = report_for(claim)
        row = [
            line
            for line in text.splitlines()
            if "FRT-TEST-0001" in line and "days left" in line
        ]
        assert row, "the claim should appear in the falling due list"
        assert "50,000.00" in row[0]

    def test_it_shows_the_days_left(self):
        claim = make_claim(notified_on=None, delivered_on=date(2026, 3, 30))
        text = report_for(claim)
        row = [
            line
            for line in text.splitlines()
            if "FRT-TEST-0001" in line and "days left" in line
        ]
        assert row, "the claim should appear in the falling due list"
        assert "6 days left" in row[0]

    def test_it_uses_the_lead_days_from_the_policy(self):
        # The claim is 6 days from its bar. With a lead of 8 days it
        # falls due soon; with a lead of 2 days it does not.
        claim = make_claim(notified_on=None, delivered_on=date(2026, 3, 30))
        assert "WHAT FALLS DUE SOON" in report_for(claim, policy=make_policy(lead_days=8))
        assert "WHAT FALLS DUE SOON" not in report_for(claim, policy=make_policy(lead_days=2))


class TestTheUnmadeClaims:
    """The claims that have never been made and have no bar to race."""

    def _text(self):
        claim = make_claim(notified_on=None)
        terms = make_terms(regime=Regime.ENGLISH_LAW)
        return render_report(assess((claim,), make_policy(), terms), make_policy())

    def test_it_has_its_own_section(self):
        # A claim with no bar is in no falling due list. Without a
        # section of its own it is invisible to anyone reading by
        # headings.
        assert "WHAT STILL NEEDS MAKING" in self._text()

    def test_it_names_the_claim(self):
        assert "FRT-TEST-0001" in self._text()

    def test_it_shows_the_whole_amount_at_stake(self):
        row = [
            line
            for line in self._text().splitlines()
            if "FRT-TEST-0001" in line and "no convention bar" in line
        ]
        assert row, "the claim should appear in the section"
        assert "50,000.00" in row[0]

    def test_it_says_the_limitation_period_has_to_be_checked(self):
        assert "the limitation period has to be checked" in self._text()

    def test_a_claim_with_a_bar_is_not_in_the_section(self):
        # A claim under a convention has a bar, so it belongs in the
        # falling due list, not here.
        claim = make_claim(notified_on=None, delivered_on=date(2026, 3, 30))
        assert "WHAT STILL NEEDS MAKING" not in report_for(claim)

    def test_a_made_claim_is_not_in_the_section(self):
        # The claim has been made, so there is nothing left to make.
        claim = make_claim()
        terms = make_terms(regime=Regime.ENGLISH_LAW)
        text = render_report(assess((claim,), make_policy(), terms), make_policy())
        assert "WHAT STILL NEEDS MAKING" not in text


class TestTheHeadings:
    """The report is not written twice."""

    def test_the_resolutions_heading_appears_once(self):
        text = report_for(make_claim())
        assert text.count("WHAT THE RESOLUTIONS MEAN") == 1

    def test_the_severities_heading_appears_once(self):
        text = report_for(make_claim())
        assert text.count("WHAT THE SEVERITIES MEAN") == 1


class TestTheExplanations:
    """The glossaries at the end."""

    def test_every_resolution_is_explained(self):
        text = report_for(make_claim())
        for phrase in (
            "Press the carrier",
            "Claim before the time bar",
            "Complete the evidence",
            "Claim on the insurer",
            "Claim on the insurer after the bar",
            "Do not claim",
            "Nothing to do",
        ):
            assert phrase in text

    def test_the_severities_are_explained_in_terms_of_what_can_be_recovered(self):
        text = report_for(make_claim())
        glossary = section(text, "WHAT THE SEVERITIES MEAN")
        assert "can still be recovered" in glossary


class TestTheEnglishLawClaim:
    """English law sets no convention bar, and the report must not invent one."""

    def _text(self, **overrides):
        claim = make_claim(**overrides)
        terms = make_terms(regime=Regime.ENGLISH_LAW)
        return render_claim(assess((claim,), make_policy(), terms)[0])

    def test_it_says_english_law_sets_no_convention_time_bar(self):
        assert "English law sets no convention time bar" in self._text()

    def test_it_does_not_invent_a_bar_date(self):
        # The old code put today's date in this field, which reads as
        # "the bar is today" -- a deadline that does not exist.
        assert "time bar on       2026-03-31" not in self._text()

    def test_it_shows_that_there_is_no_bar(self):
        assert "time bar on       none" in self._text()

    def test_it_does_not_invent_days_to_the_bar(self):
        assert "days to time bar  0" not in self._text()

    def test_it_does_not_say_the_claim_was_made_in_time(self):
        # There is no bar, so the claim cannot be in time against it.
        assert "within the time bar" not in self._text()

    def test_it_does_not_say_the_claim_was_made_in_time_in_the_instruction(self):
        # The instruction is a separate sentence from the notification
        # line, and it makes the same claim. Both have to be guarded.
        assert "was made in time" not in self._text()

    def test_the_instruction_points_at_the_limitation_period(self):
        # The reader has to be told what to check, because the tool
        # cannot check it.
        assert "the limitation period is what has to be checked" in self._text()

    def test_it_does_not_say_the_bar_has_passed(self):
        assert "The time bar has passed" not in self._text()

    def test_an_unnotified_claim_is_not_given_a_bar_to_count_down_to(self):
        # Without the English law branch the report falls through to the
        # convention wording and says the bar is today, which is a
        # deadline that does not exist.
        text = self._text(notified_on=None)
        assert "The time bar is" not in text

    def test_an_unnotified_claim_is_not_given_days_remaining(self):
        text = self._text(notified_on=None)
        assert "days away" not in text

    def test_an_unnotified_claim_is_not_told_to_claim_before_a_bar(self):
        # There is no bar to race. The reader would be chasing a
        # deadline the convention never set.
        assert "before the time bar" not in self._text(notified_on=None)

    def test_an_unnotified_claim_is_told_to_claim_the_carrier(self):
        assert "Claim the carrier." in self._text(notified_on=None)

    def test_an_unnotified_claim_points_at_the_limitation_period(self):
        assert "the limitation period is what has to be checked" in self._text(
            notified_on=None
        )

    def test_it_says_the_carrier_owes_the_whole_loss(self):
        # English law sets no convention cap, so the carrier's liability
        # is the loss itself.
        assert "English law sets no convention limit" in self._text()

    def test_it_does_not_say_the_carrier_makes_good_the_whole_loss_twice(self):
        # The carrier owes the whole loss under English law, so the
        # insurer is not asked for anything.
        assert "nothing for the insurer to pay" in self._text()


class TestTheClaimOnItsOwn:
    """One claim, rendered on its own."""

    def test_it_carries_the_reference(self):
        text = render_claim(assess((make_claim(),), make_policy(), make_terms())[0])
        assert "FRT-TEST-0001" in text

    def test_it_carries_the_money_figures(self):
        text = render_claim(assess((make_claim(),), make_policy(), make_terms())[0])
        assert "goods value       50,000.00" in text
        assert "carrier owes      " in text
        assert "insurer owes      " in text
        assert "total recovered   " in text

    def test_it_uses_the_policy_the_claim_was_assessed_against(self):
        # A book can hold claims read against different policies. Each
        # claim has to be described as it was actually read.
        claim = make_claim(goods_value=29_000.0)
        policy = make_policy(insured=False, covers_loss=False)
        text = render_claim(assess((claim,), policy, make_terms())[0])
        assert "There is no cargo insurance on this shipment" in text

    def test_a_book_never_describes_an_uninsured_claim_as_insured(self):
        # The book is rendered with one policy, but the uninsured claim
        # was read against a different one. The book's policy must not
        # reach back and call the uninsured claim insured.
        insured = make_policy()
        uninsured = make_policy(insured=False, covers_loss=False)
        claims = (
            make_claim(reference="FRT-TEST-0001", goods_value=29_000.0),
            make_claim(reference="FRT-TEST-0002", goods_value=29_000.0),
        )
        assessments = assess(claims[:1], insured, make_terms()) + assess(
            claims[1:], uninsured, make_terms()
        )
        text = render_report(assessments, insured)
        assert "There is no cargo insurance on this shipment" in text
        assert "the carrier is the only route to the money" in text
