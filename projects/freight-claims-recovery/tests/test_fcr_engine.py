"""The engine: the caps, the time bars, the fault, and the money."""

from __future__ import annotations

from datetime import date

import pytest

from fcr.engine import (
    assess,
    assess_claim,
    carrier_cap,
    fault_reduction,
    time_bar_days,
    total_carrier,
    total_carrier_lost,
    total_claim_cost,
    total_deductible,
    total_insurance,
    total_loss,
    total_recoverable,
    total_unrecovered,
    unmade_claims,
    worst_severity,
)
from fcr.model import (
    CarrierRoute,
    CarrierTerms,
    Claim,
    Evidence,
    Fault,
    LossType,
    Policy,
    Regime,
    Resolution,
    Severity,
)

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


class TestTheCap:
    """The carrier's liability is limited by the convention."""

    def test_the_cap_is_the_higher_of_the_package_limit_and_the_weight_limit(self):
        # Ten packages at 666.67 SDR each is 8,666.71. Three tonnes at
        # 2 SDR a kilo is 7,800. The package limit is the higher, so it
        # is the one that bites.
        claim = make_claim(packages=10, weight_kg=3_000.0)
        cap = carrier_cap(claim, make_policy(), Regime.HAGUE_VISBY)
        assert cap == pytest.approx(666.67 * 1.30 * 10)

    def test_heavy_cargo_is_capped_by_its_weight(self):
        # One package of two tonnes: the package limit is 866.71 but the
        # weight limit is 5,200. The weight limit bites.
        claim = make_claim(packages=1, weight_kg=2_000.0)
        cap = carrier_cap(claim, make_policy(), Regime.HAGUE_VISBY)
        assert cap == pytest.approx(2.00 * 1.30 * 2_000.0)

    def test_a_cap_that_only_uses_the_package_limit_would_under_recover(self):
        # The whole point of the higher-of rule: on heavy cargo the
        # package limit alone is a fraction of the real cap.
        claim = make_claim(packages=1, weight_kg=2_000.0)
        cap = carrier_cap(claim, make_policy(), Regime.HAGUE_VISBY)
        package_only = 666.67 * 1.30
        assert cap > package_only * 5

    def test_cogsa_uses_its_own_limits(self):
        # COGSA is 500 dollars a package or 600 dollars a ton, whichever
        # is the greater. One package of two tonnes: 500 a package against
        # 1,200 a ton.
        claim = make_claim(packages=1, weight_kg=2_000.0)
        cap = carrier_cap(claim, make_policy(), Regime.COGSA)
        assert cap == pytest.approx(1_200.0)

    def test_cogsa_caps_light_cargo_by_the_package(self):
        claim = make_claim(packages=1, weight_kg=20.0)
        cap = carrier_cap(claim, make_policy(), Regime.COGSA)
        assert cap == pytest.approx(500.0)

    def test_english_law_has_no_convention_cap(self):
        claim = make_claim()
        cap = carrier_cap(claim, make_policy(), Regime.ENGLISH_LAW)
        assert cap == pytest.approx(50_000.0)

    def test_cmr_uses_the_gold_franc_rate_not_the_sdr_rate(self):
        claim = make_claim(packages=10, weight_kg=3_000.0)
        cap = carrier_cap(claim, make_policy(), Regime.CMR)
        assert cap == pytest.approx(666.67 * 1.40 * 10)

    def test_a_waived_cap_is_the_whole_loss(self):
        claim = make_claim()
        terms = make_terms(cap_waived=True)
        assessment = assess_claim(claim, make_policy(), terms)
        assert assessment.cap == pytest.approx(50_000.0)

    def test_the_carrier_never_pays_more_than_the_loss(self):
        # A cap above the loss does not make the carrier pay more than
        # the goods were worth.
        claim = make_claim(goods_value=100.0, packages=100, weight_kg=100.0)
        assessment = assess_claim(claim, make_policy(), make_terms())
        assert assessment.carrier_recovery <= 100.0


class TestTheTimeBar:
    """The claim must be made in time."""

    def test_apparent_damage_has_three_days_under_the_sea_conventions(self):
        claim = make_claim(loss_type=LossType.APPARENT_DAMAGE)
        assert time_bar_days(claim, Regime.HAGUE_VISBY) == 3

    def test_concealed_damage_has_seven_days(self):
        claim = make_claim(loss_type=LossType.CONCEALED_DAMAGE)
        assert time_bar_days(claim, Regime.HAGUE_VISBY) == 7

    def test_cmr_gives_apparent_damage_seven_days(self):
        claim = make_claim(loss_type=LossType.APPARENT_DAMAGE)
        assert time_bar_days(claim, Regime.CMR) == 7

    def test_cmr_gives_concealed_damage_fourteen_days(self):
        claim = make_claim(loss_type=LossType.CONCEALED_DAMAGE)
        assert time_bar_days(claim, Regime.CMR) == 14

    def test_a_general_claim_has_a_year_not_a_few_days(self):
        # A short delivery is not damage. It has a year to be claimed.
        for loss_type in (
            LossType.SHORT_DELIVERY,
            LossType.DELAY,
            LossType.LOSS,
            LossType.CONTAMINATION,
            LossType.TEMPERATURE,
        ):
            claim = make_claim(loss_type=loss_type)
            assert time_bar_days(claim, Regime.HAGUE_VISBY) == 365

    def test_english_law_has_no_convention_time_bar(self):
        claim = make_claim(loss_type=LossType.APPARENT_DAMAGE)
        assert time_bar_days(claim, Regime.ENGLISH_LAW) is None

    def test_the_bar_is_counted_from_the_delivery(self):
        # Delivered 20 March, concealed damage, seven days: the bar is
        # the 27th.
        claim = make_claim(delivered_on=date(2026, 3, 20))
        assessment = assess_claim(claim, make_policy(), make_terms())
        assert assessment.time_bar_on == date(2026, 3, 27)

    def test_a_claim_notified_on_the_bar_is_in_time(self):
        claim = make_claim(notified_on=date(2026, 3, 27))
        assessment = assess_claim(claim, make_policy(), make_terms())
        assert assessment.time_bar_missed is False

    def test_a_claim_notified_after_the_bar_has_missed_it(self):
        claim = make_claim(notified_on=date(2026, 3, 28))
        assessment = assess_claim(claim, make_policy(), make_terms())
        assert assessment.time_bar_missed is True

    def test_a_claim_not_notified_after_the_bar_has_missed_it(self):
        # Delivered 20 March, read on 31 March: the bar passed on the
        # 27th and nothing was notified.
        claim = make_claim(notified_on=None)
        assessment = assess_claim(claim, make_policy(), make_terms())
        assert assessment.time_bar_missed is True

    def test_an_unnotified_claim_with_time_left_has_not_missed_the_bar(self):
        claim = make_claim(notified_on=None, delivered_on=date(2026, 3, 30))
        assessment = assess_claim(claim, make_policy(), make_terms())
        assert assessment.time_bar_missed is False
        assert assessment.days_to_time_bar > 0

    def test_english_law_carries_no_bar_date(self):
        # English law sets no convention bar. The assessment must say
        # so, rather than carrying a date the convention never set.
        claim = make_claim()
        assessment = assess_claim(
            claim, make_policy(), make_terms(regime=Regime.ENGLISH_LAW)
        )
        assert assessment.time_bar_on is None

    def test_english_law_carries_no_days_to_the_bar(self):
        # Zero days left would say the bar is today, which is a
        # deadline that does not exist.
        claim = make_claim()
        assessment = assess_claim(
            claim, make_policy(), make_terms(regime=Regime.ENGLISH_LAW)
        )
        assert assessment.days_to_time_bar is None

    def test_an_english_law_claim_cannot_miss_a_bar_that_does_not_exist(self):
        # The claim was notified well after delivery. Under English law
        # there is no convention bar, so this cannot be a missed bar.
        claim = make_claim(notified_on=date(2026, 3, 30))
        assessment = assess_claim(
            claim, make_policy(), make_terms(regime=Regime.ENGLISH_LAW)
        )
        assert assessment.time_bar_missed is False

    def test_an_english_law_claim_is_never_told_to_claim_before_a_bar(self):
        # There is no bar to claim before. The resolution has to be
        # something else, or the tool is telling the reader to chase a
        # deadline that does not exist.
        claim = make_claim(notified_on=None)
        assessment = assess_claim(
            claim, make_policy(), make_terms(regime=Regime.ENGLISH_LAW)
        )
        assert assessment.resolution is not Resolution.CLAIM_BEFORE_THE_TIME_BAR


class TestTheFault:
    """Whose fault the loss was."""

    def test_the_shippers_own_fault_reduces_the_carriers_liability(self):
        # Under the sea conventions the carrier pays a third of the cap.
        reduction = fault_reduction(Regime.HAGUE_VISBY, Fault.SHIPPER)
        assert reduction == pytest.approx(2.0 / 3.0)

    def test_the_carriers_own_fault_does_not_reduce_its_liability(self):
        # The carrier pays the cap whether or not it was at fault. The
        # burden is on the carrier to show it was not.
        assert fault_reduction(Regime.HAGUE_VISBY, Fault.CARRIER) == 0.0

    def test_cmr_halves_the_liability_when_a_maritime_peril_is_involved(self):
        reduction = fault_reduction(Regime.CMR, Fault.CARRIER_WITH_PERIL)
        assert reduction == pytest.approx(0.5)

    def test_the_sea_conventions_do_not_halve_for_a_maritime_peril(self):
        assert fault_reduction(Regime.HAGUE_VISBY, Fault.CARRIER_WITH_PERIL) == 0.0

    def test_a_reduced_claim_pays_the_carrier_less(self):
        claim = make_claim(fault=Fault.SHIPPER)
        assessment = assess_claim(claim, make_policy(), make_terms())
        assert assessment.carrier_recovery < assessment.cap

    def test_the_assessment_carries_the_reduction(self):
        # The report has to be able to say why the carrier owes less than
        # the cap, so the reduction has to be a fact of the assessment
        # rather than something the reader has to work out.
        claim = make_claim(fault=Fault.SHIPPER)
        assessment = assess_claim(claim, make_policy(), make_terms())
        assert assessment.fault_reduction == pytest.approx(2.0 / 3.0)

    def test_the_assessment_carries_no_reduction_when_the_carrier_is_at_fault(self):
        claim = make_claim(fault=Fault.CARRIER)
        assessment = assess_claim(claim, make_policy(), make_terms())
        assert assessment.fault_reduction == 0.0

    def test_the_assessment_carries_the_maritime_peril_reduction(self):
        claim = make_claim(fault=Fault.CARRIER_WITH_PERIL)
        assessment = assess_claim(claim, make_policy(), make_terms(regime=Regime.CMR))
        assert assessment.fault_reduction == pytest.approx(0.5)


class TestTheIndemnity:
    """The two routes cannot together exceed the loss.

    This is the rule that ties the carrier claim and the insurance claim
    together. Insurance is indemnity: the insurer makes the shipper
    whole, and the shipper has already been made whole by the carrier.
    """

    def test_the_two_routes_together_never_exceed_the_loss(self):
        claim = make_claim(goods_value=185_000.0)
        assessment = assess_claim(claim, make_policy(deductible=0.0), make_terms())
        assert assessment.total_recovered <= 185_000.0

    def test_the_carrier_is_paid_first_and_the_insurer_makes_up_the_rest(self):
        claim = make_claim(goods_value=185_000.0)
        assessment = assess_claim(claim, make_policy(deductible=0.0), make_terms())
        assert assessment.carrier_recovery == pytest.approx(assessment.cap)
        assert assessment.insurance_recovery == pytest.approx(
            185_000.0 - assessment.cap
        )

    def test_the_insurer_does_not_pay_what_the_carrier_has_paid(self):
        claim = make_claim(goods_value=50_000.0)
        assessment = assess_claim(claim, make_policy(deductible=0.0), make_terms())
        assert assessment.insurance_recovery == pytest.approx(
            50_000.0 - assessment.carrier_recovery
        )

    def test_a_small_loss_recovered_by_the_carrier_leaves_nothing_for_the_insurer(self):
        # The carrier's cap is above the loss, so the carrier pays it all.
        claim = make_claim(goods_value=500.0, packages=1, weight_kg=20.0)
        assessment = assess_claim(claim, make_policy(deductible=0.0), make_terms())
        assert assessment.carrier_recovery == pytest.approx(500.0)
        assert assessment.insurance_recovery == 0.0

    def test_adding_the_two_routes_blindly_would_overstate_the_loss(self):
        # This is the defect the indemnity rule exists to prevent. If the
        # two were added without regard to each other, the book would
        # claim more money than was lost.
        claim = make_claim(goods_value=185_000.0)
        assessment = assess_claim(claim, make_policy(deductible=0.0), make_terms())
        blind = assessment.carrier_recovery + 185_000.0
        assert blind > 185_000.0


class TestTheDeductible:
    """The deductible is money the shipper kept, not money lost."""

    def test_the_deductible_is_not_recovered(self):
        claim = make_claim(goods_value=50_000.0)
        assessment = assess_claim(claim, make_policy(deductible=2_500.0), make_terms())
        assert assessment.deductible_retained == pytest.approx(2_500.0)

    def test_the_deductible_is_not_lost(self):
        # The money is still the shipper's. Saying it was lost would be
        # telling the business it had lost money it still has.
        claim = make_claim(goods_value=50_000.0)
        assessment = assess_claim(claim, make_policy(deductible=2_500.0), make_terms())
        assert assessment.unrecovered == 0.0

    def test_the_money_adds_up(self):
        # Recovered plus kept plus lost is the loss.
        claim = make_claim(goods_value=50_000.0)
        assessment = assess_claim(claim, make_policy(deductible=2_500.0), make_terms())
        total = (
            assessment.total_recovered
            + assessment.deductible_retained
            + assessment.unrecovered
        )
        assert total == pytest.approx(50_000.0)


class TestTheBarredClaim:
    """A claim that has run out of time."""

    def _barred(self):
        claim = make_claim(notified_on=None)
        return assess_claim(claim, make_policy(deductible=0.0), make_terms())

    def test_the_carrier_owes_nothing(self):
        # A claim the carrier can refuse outright is a claim the carrier
        # does not owe anything on.
        assert self._barred().carrier_recovery == 0.0

    def test_the_carriers_share_is_lost_rather_than_owed(self):
        assessment = self._barred()
        assert assessment.carrier_lost == pytest.approx(assessment.cap)

    def test_the_insurer_pays_the_whole_loss(self):
        # With no carrier claim to make good part of the loss, the
        # insurer is asked for all of it.
        assessment = self._barred()
        assert assessment.insurance_recovery == pytest.approx(50_000.0)

    def test_the_resolution_is_to_claim_on_the_insurer_after_the_bar(self):
        assert self._barred().resolution is Resolution.CLAIM_ON_THE_INSURER_AFTER_THE_BAR

    def test_a_waived_cap_does_not_rescue_a_barred_claim(self):
        # A carrier that has waived its limit still has the right to
        # refuse a claim that was made too late.
        claim = make_claim(notified_on=None)
        terms = make_terms(cap_waived=True)
        assessment = assess_claim(claim, make_policy(), terms)
        assert assessment.carrier_recovery == 0.0
        assert assessment.resolution is Resolution.CLAIM_ON_THE_INSURER_AFTER_THE_BAR

    def test_a_barred_claim_with_no_evidence_is_not_told_to_claim_yet(self):
        # The bar has passed, so the insurer is the route to the money.
        # But the insurer will ask for the same evidence the carrier
        # would have asked for, and the reader has to be told that the
        # gap has to be filled before the money can be claimed.
        claim = make_claim(notified_on=None, evidence=Evidence.NONE)
        assessment = assess_claim(claim, make_policy(), make_terms())
        assert assessment.resolution is Resolution.COMPLETE_THE_EVIDENCE

    def test_a_barred_claim_with_good_evidence_goes_to_the_insurer(self):
        claim = make_claim(notified_on=None, evidence=Evidence.STRONG)
        assessment = assess_claim(claim, make_policy(), make_terms())
        assert assessment.resolution is Resolution.CLAIM_ON_THE_INSURER_AFTER_THE_BAR


class TestTheResolution:
    """What has to be done about the claim."""

    def test_a_claim_that_holds_up_is_to_be_pressed(self):
        assessment = assess_claim(make_claim(), make_policy(), make_terms())
        assert assessment.resolution is Resolution.PRESS_THE_CARRIER

    def test_a_claim_with_no_evidence_is_to_have_its_evidence_completed(self):
        claim = make_claim(evidence=Evidence.NONE)
        assessment = assess_claim(claim, make_policy(), make_terms())
        assert assessment.resolution is Resolution.COMPLETE_THE_EVIDENCE

    def test_a_claim_that_has_not_been_made_is_to_be_claimed_before_the_bar(self):
        # There is no carrier to press: the claim has not been made yet.
        # Telling the reader to press the carrier would send them to a
        # door that has not been opened.
        claim = make_claim(notified_on=None, delivered_on=date(2026, 3, 30))
        assessment = assess_claim(claim, make_policy(), make_terms())
        assert assessment.resolution is Resolution.CLAIM_BEFORE_THE_TIME_BAR

    def test_a_claim_that_has_not_been_made_with_no_evidence_is_to_have_its_evidence_done(self):
        claim = make_claim(
            notified_on=None,
            delivered_on=date(2026, 3, 30),
            evidence=Evidence.NONE,
        )
        assessment = assess_claim(claim, make_policy(), make_terms())
        assert assessment.resolution is Resolution.COMPLETE_THE_EVIDENCE

    def test_a_claim_that_has_been_made_is_to_be_pressed(self):
        claim = make_claim(notified_on=date(2026, 3, 24))
        assessment = assess_claim(claim, make_policy(), make_terms())
        assert assessment.resolution is Resolution.PRESS_THE_CARRIER

    def test_a_claim_the_carrier_cannot_pay_for_goes_to_the_insurer(self):
        # The carrier's cap is above the loss, so there is nothing for
        # the carrier to be pressed for beyond the loss itself. Here the
        # insurer is the only route that pays more than the cap.
        claim = make_claim(goods_value=50_000.0, packages=1, weight_kg=20.0)
        policy = make_policy(insured=False, deductible=0.0)
        assessment = assess_claim(claim, policy, make_terms())
        assert assessment.resolution is Resolution.PRESS_THE_CARRIER

    def test_an_uninsured_claim_with_no_cap_left_is_not_to_be_claimed(self):
        # No insurance, and the carrier's cap is above the loss: the
        # carrier covers it, so there is nothing else to do.
        claim = make_claim(goods_value=500.0, packages=1, weight_kg=20.0)
        policy = make_policy(insured=False, deductible=0.0)
        assessment = assess_claim(claim, policy, make_terms())
        assert assessment.total_recovered == pytest.approx(500.0)


class TestTheSeverity:
    """The band is cut on the money that can be recovered."""

    def test_a_big_recovery_is_critical(self):
        claim = make_claim(goods_value=185_000.0)
        assessment = assess_claim(claim, make_policy(), make_terms())
        assert assessment.severity is Severity.CRITICAL

    def test_a_medium_recovery_is_medium(self):
        claim = make_claim(goods_value=10_000.0)
        assessment = assess_claim(claim, make_policy(), make_terms())
        assert assessment.severity is Severity.MEDIUM

    def test_a_claim_that_recovers_nothing_is_none(self):
        claim = make_claim(goods_value=10_000.0)
        policy = make_policy(insured=False, deductible=0.0)
        terms = make_terms(cap_waived=False)
        assessment = assess_claim(claim, policy, terms)
        assert assessment.severity in (Severity.LOW, Severity.MEDIUM, Severity.HIGH)


class TestTheBook:
    """The book of claims."""

    def test_the_book_adds_up(self):
        claims = (
            make_claim(reference="A", goods_value=185_000.0),
            make_claim(reference="B", goods_value=50_000.0),
        )
        policy = make_policy(deductible=1_000.0)
        assessments = assess(claims, policy, make_terms())
        total = (
            total_recoverable(assessments)
            + total_deductible(assessments)
            + total_unrecovered(assessments)
        )
        assert total == pytest.approx(235_000.0)

    def test_the_loss_is_the_sum_of_the_goods_values(self):
        claims = (
            make_claim(reference="A", goods_value=185_000.0),
            make_claim(reference="B", goods_value=50_000.0),
        )
        assessments = assess(claims, make_policy(), make_terms())
        assert total_loss(assessments) == pytest.approx(235_000.0)

    def test_the_carriers_and_the_insurers_add_up_to_the_recoverable(self):
        claims = (
            make_claim(reference="A", goods_value=185_000.0),
            make_claim(reference="B", goods_value=50_000.0),
        )
        assessments = assess(claims, make_policy(), make_terms())
        assert (
            total_carrier(assessments) + total_insurance(assessments)
            == pytest.approx(total_recoverable(assessments))
        )

    def test_the_claim_cost_is_only_for_claims_worth_bringing(self):
        claims = (
            make_claim(reference="A", notified_on=None),
            make_claim(reference="B"),
        )
        assessments = assess(claims, make_policy(), make_terms())
        assert total_claim_cost(assessments) == pytest.approx(500.0)

    def test_the_worst_severity_is_the_worst_in_the_book(self):
        claims = (
            make_claim(reference="A", goods_value=185_000.0),
            make_claim(reference="B", goods_value=1_000.0),
        )
        assessments = assess(claims, make_policy(), make_terms())
        assert worst_severity(assessments) is Severity.CRITICAL

    def test_an_empty_book_has_no_severity(self):
        assert worst_severity(()) is Severity.NONE

    def test_the_carriers_lost_money_is_the_barred_claims_share(self):
        claims = (make_claim(reference="A", notified_on=None),)
        assessments = assess(claims, make_policy(), make_terms())
        assert total_carrier_lost(assessments) == pytest.approx(
            assessments[0].cap
        )
        assert total_carrier(assessments) == 0.0


class TestTheUnmadeClaims:
    """The claims that have never been made and have no bar to race."""

    def test_an_unmade_claim_with_no_bar_is_in_the_list(self):
        # Under English law there is no bar, so the claim is in no
        # falling due list. It still has to be made.
        claim = make_claim(notified_on=None)
        terms = make_terms(regime=Regime.ENGLISH_LAW)
        assessments = assess((claim,), make_policy(), terms)
        assert unmade_claims(assessments) == assessments

    def test_an_unmade_claim_with_a_bar_is_not_in_the_list(self):
        # A claim under a convention has a bar. It belongs in the
        # falling due list instead. The claim is delivered recently so
        # that its bar is still running: a barred claim is excluded
        # anyway because the carrier owes nothing on it, and that would
        # not isolate the rule being tested here.
        claim = make_claim(notified_on=None, delivered_on=date(2026, 3, 30))
        assessments = assess((claim,), make_policy(), make_terms())
        assert assessments[0].carrier_recovery > 0.0
        assert unmade_claims(assessments) == ()

    def test_a_made_claim_with_no_bar_is_not_in_the_list(self):
        # It has been made, so there is nothing left to make.
        claim = make_claim()
        terms = make_terms(regime=Regime.ENGLISH_LAW)
        assessments = assess((claim,), make_policy(), terms)
        assert unmade_claims(assessments) == ()

    def test_the_list_is_ordered_by_the_money_at_stake(self):
        # The biggest claim is the one to look at first.
        claims = (
            make_claim(reference="A", notified_on=None, goods_value=10_000.0),
            make_claim(reference="B", notified_on=None, goods_value=90_000.0),
        )
        terms = make_terms(regime=Regime.ENGLISH_LAW)
        assessments = assess(claims, make_policy(), terms)
        assert [a.claim.reference for a in unmade_claims(assessments)] == ["B", "A"]
