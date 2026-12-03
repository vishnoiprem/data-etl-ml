"""The engine: what each shipment is worth getting back.

These tests are about the money being right and the statuses being
right, because those are the two things the tool is for. A report that
reads well and says the wrong figure is worse than no report.

The cases that matter most are the ones where the bill does not match
the rate: a business that under-declared, one that over-declared, and
one that paid nothing. Those are where a tool that computes the
"overpayment" from the rates alone goes wrong, and they are the ones
this file leans on.
"""

from __future__ import annotations

from datetime import date

import pytest

from pcr import (
    Agreement,
    ClaimKind,
    Policy,
    Qualification,
    Severity,
    Shipment,
    Status,
    assess,
    total_in_flight,
    total_over_declared,
    total_recoverable,
    total_under_declared,
    worst_severity,
)

EVFTA = Agreement(
    agreement_id="EVFTA",
    description="the free trade agreement between the EU and Vietnam",
    standard_rate=0.08,
    preferential_rate=0.00,
    expires_on=date(2030, 12, 31),
    effective_from=date(2020, 8, 1),
)

ATIGA = Agreement(
    agreement_id="ATIGA",
    description="the free trade agreement between ASEAN and Australia",
    standard_rate=0.05,
    preferential_rate=0.00,
    expires_on=date(2029, 12, 31),
    effective_from=date(2020, 1, 1),
)

#: A preference that is worth something but not everything. Some
#: agreements phase the preference down, and a phased agreement is
#: where the arithmetic has the most room to go wrong.
PARTIAL = Agreement(
    agreement_id="PHASED",
    description="an agreement whose preference is phased down",
    standard_rate=0.08,
    preferential_rate=0.04,
    expires_on=date(2030, 12, 31),
    effective_from=date(2020, 1, 1),
)

POLICY = Policy(
    default_standard_rate=0.05,
    minimum_recovery_value=1_000.0,
    recovery_cost=500.0,
    recovery_rate=0.80,
    critical_recovery_value=10_000.0,
    high_recovery_value=5_000.0,
    medium_recovery_value=2_000.0,
)

CHEAP_POLICY = Policy(
    default_standard_rate=0.05,
    minimum_recovery_value=0.0,
    recovery_cost=0.0,
    recovery_rate=1.0,
    critical_recovery_value=10_000.0,
    high_recovery_value=5_000.0,
    medium_recovery_value=2_000.0,
)


def make_shipment(
    shipment_id: str = "PCR-1",
    tariff_code: str = "2009.12",
    origin: str = "Vietnam",
    value: float = 100_000.0,
    duty_paid: float = 8_000.0,
    claim_kind: ClaimKind = ClaimKind.NOT_CLAIMED,
    qualifies: bool = True,
    reason: str = "meets the value tolerance in the agreement",
    established_on: date | None = date(2026, 1, 1),
    agreement: Agreement | None = EVFTA,
    declared_on: date | None = date(2026, 1, 15),
    claim_submitted: bool = False,
    note: str = "",
) -> Shipment:
    """A shipment with the facts that matter."""
    return Shipment(
        shipment_id=shipment_id,
        description="a thing",
        tariff_code=tariff_code,
        origin=origin,
        value=value,
        duty_paid=duty_paid,
        claim_kind=claim_kind,
        qualification=Qualification(
            qualifies=qualifies,
            reason=reason,
            established_on=established_on,
        ),
        agreement=agreement,
        declared_on=declared_on,
        claim_submitted=claim_submitted,
        note=note,
    )


def assess_one(shipment: Shipment, policy: Policy = POLICY):
    """Assess one shipment."""
    return assess((shipment,), policy)[0]


class TestTheStatus:
    """Where the shipment stands."""

    def test_a_preference_that_was_claimed_and_allowed_is_recovered(self) -> None:
        recovery = assess_one(make_shipment(claim_kind=ClaimKind.CLAIMED_ALLOWED))
        assert recovery.status is Status.RECOVERED

    def test_a_preference_that_was_not_claimed_is_recoverable(self) -> None:
        recovery = assess_one(make_shipment(claim_kind=ClaimKind.NOT_CLAIMED))
        assert recovery.status is Status.RECOVERABLE

    def test_a_preference_that_was_claimed_and_refused_is_appealable(self) -> None:
        recovery = assess_one(make_shipment(claim_kind=ClaimKind.CLAIMED_REFUSED))
        assert recovery.status is Status.APPEALABLE

    def test_a_recovery_already_asked_for_is_in_flight(self) -> None:
        recovery = assess_one(make_shipment(claim_submitted=True))
        assert recovery.status is Status.RECOVERABLE_CLAIMED

    def test_an_appeal_already_made_is_in_flight(self) -> None:
        recovery = assess_one(
            make_shipment(claim_kind=ClaimKind.CLAIMED_REFUSED, claim_submitted=True)
        )
        assert recovery.status is Status.APPEALABLE_APPEALED

    def test_goods_that_do_not_qualify_qualify_not(self) -> None:
        recovery = assess_one(make_shipment(qualifies=False))
        assert recovery.status is Status.QUALIFIES_NOT

    def test_a_shipment_with_no_agreement_qualifies_not(self) -> None:
        recovery = assess_one(make_shipment(agreement=None))
        assert recovery.status is Status.QUALIFIES_NOT

    def test_an_expired_agreement_qualifies_not(self) -> None:
        recovery = assess_one(make_shipment(declared_on=date(2031, 6, 1)))
        assert recovery.status is Status.QUALIFIES_NOT

    def test_an_agreement_that_had_not_started_qualifies_not(self) -> None:
        recovery = assess_one(make_shipment(declared_on=date(2019, 1, 1)))
        assert recovery.status is Status.QUALIFIES_NOT

    def test_a_preference_worth_nothing_qualifies_not(self) -> None:
        # The preferential rate is not below the standard one, so there
        # is no difference to recover.
        agreement = Agreement(
            agreement_id="X",
            description="a preference worth nothing",
            standard_rate=0.08,
            preferential_rate=0.08,
        )
        recovery = assess_one(make_shipment(agreement=agreement))
        assert recovery.status is Status.QUALIFIES_NOT

    def test_a_qualification_established_after_the_shipment_does_not_help(self) -> None:
        recovery = assess_one(
            make_shipment(declared_on=date(2026, 3, 14), established_on=date(2026, 4, 1))
        )
        assert recovery.status is Status.QUALIFIES_NOT

    def test_a_qualification_established_before_the_shipment_helps(self) -> None:
        recovery = assess_one(
            make_shipment(declared_on=date(2026, 3, 14), established_on=date(2026, 3, 1))
        )
        assert recovery.status is Status.RECOVERABLE

    def test_a_shipment_claimed_and_allowed_is_never_also_recoverable(self) -> None:
        recovery = assess_one(make_shipment(claim_kind=ClaimKind.CLAIMED_ALLOWED))
        assert recovery.overpaid == 0.0
        assert recovery.net_recovery == 0.0

    def test_goods_that_do_not_qualify_are_never_recoverable(self) -> None:
        recovery = assess_one(make_shipment(qualifies=False))
        assert recovery.overpaid == 0.0
        assert recovery.net_recovery == 0.0


class TestTheMoney:
    """The figures, and which figure is which."""

    def test_the_duty_at_the_preferential_rate_is_its_own_figure(self) -> None:
        recovery = assess_one(make_shipment())
        assert recovery.duty_at_preferential == 0.0

    def test_the_duty_at_the_standard_rate_is_its_own_figure(self) -> None:
        recovery = assess_one(make_shipment(value=100_000.0))
        assert recovery.duty_at_standard == 8_000.0

    def test_the_duty_paid_is_its_own_figure(self) -> None:
        recovery = assess_one(make_shipment(duty_paid=1_234.56))
        assert recovery.duty_paid == 1_234.56

    def test_the_preference_is_worth_the_difference_between_the_rates(self) -> None:
        recovery = assess_one(make_shipment(value=100_000.0, duty_paid=8_000.0))
        assert recovery.overpaid == 8_000.0

    def test_the_net_recovery_is_after_the_cost_and_the_rate(self) -> None:
        # (8,000 - 500) * 0.80
        recovery = assess_one(make_shipment(value=100_000.0, duty_paid=8_000.0))
        assert recovery.net_recovery == pytest.approx(6_000.0)

    def test_a_recovery_that_costs_more_than_it_returns_is_nothing(self) -> None:
        policy = Policy(
            default_standard_rate=0.05,
            minimum_recovery_value=0.0,
            recovery_cost=10_000.0,
            recovery_rate=1.0,
        )
        recovery = assess_one(make_shipment(value=100_000.0, duty_paid=8_000.0), policy)
        assert recovery.net_recovery == 0.0

    def test_a_recovery_rate_below_one_reduces_the_money(self) -> None:
        policy = Policy(
            default_standard_rate=0.05,
            minimum_recovery_value=0.0,
            recovery_cost=0.0,
            recovery_rate=0.50,
        )
        recovery = assess_one(make_shipment(value=100_000.0, duty_paid=8_000.0), policy)
        assert recovery.net_recovery == pytest.approx(4_000.0)

    def test_a_shipment_with_no_agreement_uses_the_policy_default_rate(self) -> None:
        recovery = assess_one(make_shipment(agreement=None, value=100_000.0))
        assert recovery.duty_at_standard == 5_000.0
        assert recovery.preferential_rate == 0.0
        assert recovery.standard_rate == 0.05


class TestTheBill:
    """The money depends on what was actually paid.

    This is the class of defect the tool exists to avoid: computing the
    "overpayment" from the rates alone, and so reporting a recovery on
    a shipment where no duty was ever overpaid.
    """

    def test_a_shipment_that_paid_nothing_has_nothing_overpaid(self) -> None:
        # Nothing was overpaid: the business paid no duty at all.
        recovery = assess_one(make_shipment(duty_paid=0.0))
        assert recovery.overpaid == 0.0
        assert recovery.net_recovery == 0.0

    def test_a_shipment_that_paid_part_of_the_duty_overpaid_only_that_part(self) -> None:
        # It paid 2,000 against a standard rate of 8,000. The other
        # 6,000 was never collected, so it is not a recovery.
        recovery = assess_one(make_shipment(duty_paid=2_000.0))
        assert recovery.overpaid == 2_000.0

    def test_a_shipment_that_paid_part_of_the_duty_owes_the_rest(self) -> None:
        recovery = assess_one(make_shipment(duty_paid=2_000.0))
        assert recovery.under_declared == 6_000.0

    def test_a_shipment_that_paid_the_standard_rate_owes_nothing(self) -> None:
        recovery = assess_one(make_shipment(duty_paid=8_000.0))
        assert recovery.under_declared == 0.0
        assert recovery.over_declared == 0.0

    def test_a_shipment_that_paid_more_than_the_standard_rate_owes_the_excess(self) -> None:
        recovery = assess_one(make_shipment(duty_paid=16_000.0))
        assert recovery.over_declared == 8_000.0

    def test_the_recovery_is_capped_at_what_the_preference_is_worth(self) -> None:
        # It paid 16,000 against a standard rate of 8,000. The
        # preference is worth 8,000; the other 8,000 is an
        # over-declaration, not a recovery.
        recovery = assess_one(make_shipment(duty_paid=16_000.0))
        assert recovery.overpaid == 8_000.0

    def test_a_shipment_that_paid_more_is_not_a_bigger_recovery(self) -> None:
        # The recovery is bounded by the bill, not by the rate alone.
        standard = assess_one(make_shipment(duty_paid=8_000.0))
        double = assess_one(make_shipment(duty_paid=16_000.0))
        assert double.overpaid == standard.overpaid

    def test_the_bill_is_what_decides_the_overpayment(self) -> None:
        # Same value, same rates, three different bills.
        assert assess_one(make_shipment(duty_paid=0.0)).overpaid == 0.0
        assert assess_one(make_shipment(duty_paid=4_000.0)).overpaid == 4_000.0
        assert assess_one(make_shipment(duty_paid=8_000.0)).overpaid == 8_000.0

    def test_a_shipment_that_paid_nothing_is_still_recoverable_but_worth_nothing(self) -> None:
        # It qualifies, so the status is right; but there is no money.
        recovery = assess_one(make_shipment(duty_paid=0.0))
        assert recovery.status is Status.RECOVERABLE
        assert recovery.worth_acting is False


class TestAPartialPreference:
    """An agreement whose preference is worth something, not everything.

    Some agreements phase the preference down. That is where the
    arithmetic has the most room to go wrong, because the recovery is
    neither the whole difference nor none of it.
    """

    def test_the_preference_is_worth_the_difference_between_the_rates(self) -> None:
        recovery = assess_one(
            make_shipment(agreement=PARTIAL, value=100_000.0, duty_paid=8_000.0)
        )
        assert recovery.duty_at_standard == 8_000.0
        assert recovery.duty_at_preferential == 4_000.0
        assert recovery.overpaid == 4_000.0

    def test_a_recovery_is_never_negative(self) -> None:
        # It paid nothing. The preferential duty was 4,000 and none of
        # it was paid, so there is no recovery -- not a negative one.
        recovery = assess_one(
            make_shipment(agreement=PARTIAL, value=100_000.0, duty_paid=0.0)
        )
        assert recovery.overpaid == 0.0
        assert recovery.net_recovery == 0.0

    def test_a_shipment_that_paid_less_than_the_preferential_duty_recovers_nothing(self) -> None:
        # It paid 1,000 against a preferential duty of 4,000. The
        # recovery cannot be less than nothing.
        recovery = assess_one(
            make_shipment(agreement=PARTIAL, value=100_000.0, duty_paid=1_000.0)
        )
        assert recovery.overpaid == 0.0

    def test_a_shipment_that_paid_the_preferential_duty_recovers_nothing(self) -> None:
        recovery = assess_one(
            make_shipment(agreement=PARTIAL, value=100_000.0, duty_paid=4_000.0)
        )
        assert recovery.overpaid == 0.0

    def test_a_shipment_that_paid_the_standard_rate_recovers_the_difference(self) -> None:
        recovery = assess_one(
            make_shipment(agreement=PARTIAL, value=100_000.0, duty_paid=8_000.0)
        )
        assert recovery.overpaid == 4_000.0

    def test_a_shipment_that_paid_too_much_does_not_recover_more_than_the_difference(self) -> None:
        recovery = assess_one(
            make_shipment(agreement=PARTIAL, value=100_000.0, duty_paid=16_000.0)
        )
        assert recovery.overpaid == 4_000.0
        assert recovery.over_declared == 8_000.0

    def test_a_shipment_that_paid_too_much_is_not_a_bigger_recovery(self) -> None:
        exact = assess_one(
            make_shipment(agreement=PARTIAL, value=100_000.0, duty_paid=8_000.0)
        )
        double = assess_one(
            make_shipment(agreement=PARTIAL, value=100_000.0, duty_paid=16_000.0)
        )
        assert double.overpaid == exact.overpaid


class TestTheThreshold:
    """The policy's minimum recovery value.

    It decides whether a recovery is worth the work of chasing, and
    nothing else. It must never decide whether money is owed.
    """

    def test_a_recovery_below_the_threshold_is_not_worth_acting_on(self) -> None:
        recovery = assess_one(make_shipment(value=10_000.0, duty_paid=800.0))
        assert recovery.net_recovery == pytest.approx(240.0)
        assert recovery.worth_acting is False

    def test_a_recovery_above_the_threshold_is_worth_acting_on(self) -> None:
        recovery = assess_one(make_shipment(value=100_000.0, duty_paid=8_000.0))
        assert recovery.worth_acting is True

    def test_the_threshold_does_not_change_the_money_owed(self) -> None:
        # The money is owed whatever the threshold says.
        recovery = assess_one(make_shipment(value=10_000.0, duty_paid=800.0))
        assert recovery.overpaid == 800.0
        assert recovery.status is Status.RECOVERABLE

    def test_the_threshold_does_not_change_whether_the_goods_qualify(self) -> None:
        recovery = assess_one(make_shipment(value=10_000.0, duty_paid=800.0))
        assert recovery.status is not Status.QUALIFIES_NOT

    def test_a_zero_threshold_means_every_recovery_is_worth_acting_on(self) -> None:
        recovery = assess_one(
            make_shipment(value=1_000.0, duty_paid=80.0),
            CHEAP_POLICY,
        )
        assert recovery.net_recovery == pytest.approx(80.0)
        assert recovery.worth_acting is True

    def test_the_threshold_is_not_used_to_build_the_severity_bands(self) -> None:
        # A large threshold must not drag the worst cases down with it.
        policy = Policy(
            default_standard_rate=0.05,
            minimum_recovery_value=1_000_000.0,
            recovery_cost=0.0,
            recovery_rate=1.0,
            critical_recovery_value=10_000.0,
            high_recovery_value=5_000.0,
            medium_recovery_value=2_000.0,
        )
        recovery = assess_one(make_shipment(value=200_000.0, duty_paid=16_000.0), policy)
        assert recovery.severity is Severity.CRITICAL


class TestTheSeverity:
    """How much it matters."""

    def test_a_recovery_with_nothing_in_it_is_none(self) -> None:
        recovery = assess_one(make_shipment(value=1_000.0, duty_paid=80.0))
        assert recovery.severity is Severity.NONE

    def test_a_recovery_that_is_not_worth_acting_on_is_low(self) -> None:
        recovery = assess_one(make_shipment(value=20_000.0, duty_paid=1_600.0))
        assert recovery.severity is Severity.LOW

    def test_a_recovery_above_the_medium_band_is_medium(self) -> None:
        # 3,000 gross becomes 2,000 net, which reaches the medium band.
        recovery = assess_one(make_shipment(value=37_500.0, duty_paid=3_000.0))
        assert recovery.net_recovery == pytest.approx(2_000.0)
        assert recovery.severity is Severity.MEDIUM

    def test_a_recovery_above_the_high_band_is_high(self) -> None:
        recovery = assess_one(make_shipment(value=100_000.0, duty_paid=8_000.0))
        assert recovery.severity is Severity.HIGH

    def test_a_recovery_above_the_critical_band_is_critical(self) -> None:
        recovery = assess_one(make_shipment(value=200_000.0, duty_paid=16_000.0))
        assert recovery.severity is Severity.CRITICAL

    def test_a_shipment_that_qualifies_not_is_none(self) -> None:
        recovery = assess_one(make_shipment(qualifies=False))
        assert recovery.severity is Severity.NONE

    def test_a_shipment_that_was_recovered_is_none(self) -> None:
        recovery = assess_one(make_shipment(claim_kind=ClaimKind.CLAIMED_ALLOWED))
        assert recovery.severity is Severity.NONE


class TestTheBook:
    """The whole book."""

    def test_the_recoveries_come_back_in_the_order_of_the_shipments(self) -> None:
        shipments = (
            make_shipment(shipment_id="A"),
            make_shipment(shipment_id="B"),
            make_shipment(shipment_id="C"),
        )
        recoveries = assess(shipments, POLICY)
        assert [r.shipment.shipment_id for r in recoveries] == ["A", "B", "C"]

    def test_the_recoverable_total_leaves_out_money_already_asked_for(self) -> None:
        shipments = (
            make_shipment(shipment_id="A", value=100_000.0, duty_paid=8_000.0),
            make_shipment(
                shipment_id="B", value=100_000.0, duty_paid=8_000.0, claim_submitted=True
            ),
        )
        recoveries = assess(shipments, POLICY)
        assert total_recoverable(recoveries) == pytest.approx(6_000.0)
        assert total_in_flight(recoveries) == pytest.approx(6_000.0)

    def test_the_two_totals_add_up_to_the_gross(self) -> None:
        shipments = (
            make_shipment(shipment_id="A", value=100_000.0, duty_paid=8_000.0),
            make_shipment(
                shipment_id="B", value=100_000.0, duty_paid=8_000.0, claim_submitted=True
            ),
        )
        recoveries = assess(shipments, POLICY)
        gross = sum(r.net_recovery for r in recoveries)
        assert total_recoverable(recoveries) + total_in_flight(recoveries) == pytest.approx(
            gross
        )

    def test_the_recoverable_total_leaves_out_recoveries_below_the_threshold(self) -> None:
        shipments = (make_shipment(shipment_id="A", value=10_000.0, duty_paid=800.0),)
        recoveries = assess(shipments, POLICY)
        assert total_recoverable(recoveries) == 0.0

    def test_the_over_declared_total_is_reported(self) -> None:
        shipments = (make_shipment(shipment_id="A", duty_paid=16_000.0),)
        recoveries = assess(shipments, POLICY)
        assert total_over_declared(recoveries) == 8_000.0

    def test_the_under_declared_total_is_reported(self) -> None:
        shipments = (make_shipment(shipment_id="A", duty_paid=2_000.0),)
        recoveries = assess(shipments, POLICY)
        assert total_under_declared(recoveries) == 6_000.0

    def test_the_worst_severity_is_the_worst_in_the_book(self) -> None:
        shipments = (
            make_shipment(shipment_id="A", value=20_000.0, duty_paid=1_600.0),
            make_shipment(shipment_id="B", value=200_000.0, duty_paid=16_000.0),
        )
        recoveries = assess(shipments, POLICY)
        assert worst_severity(recoveries) is Severity.CRITICAL

    def test_an_empty_book_has_no_worst_severity(self) -> None:
        assert worst_severity(()) is Severity.NONE

    def test_an_empty_book_has_no_money(self) -> None:
        assert total_recoverable(()) == 0.0


class TestTheReasons:
    """What the engine says and why."""

    def test_a_recoverable_shipment_says_the_preference_was_not_claimed(self) -> None:
        recovery = assess_one(make_shipment())
        assert "not claimed on the declaration" in recovery.reason_text

    def test_the_reason_names_the_agreement(self) -> None:
        recovery = assess_one(make_shipment())
        assert "EVFTA" in recovery.reason_text

    def test_a_shipment_that_paid_the_standard_rate_says_so(self) -> None:
        recovery = assess_one(make_shipment(duty_paid=8_000.0))
        assert "standard rate was paid in full" in recovery.reason_text

    def test_a_shipment_that_paid_too_much_says_so(self) -> None:
        # It did not pay the standard rate in full, and the reason
        # must not say that it did.
        recovery = assess_one(make_shipment(duty_paid=16_000.0))
        assert "standard rate was paid in full" not in recovery.reason_text
        assert "above the" in recovery.reason_text

    def test_a_shipment_that_paid_too_little_says_so(self) -> None:
        recovery = assess_one(make_shipment(duty_paid=2_000.0))
        assert "standard rate was paid in full" not in recovery.reason_text
        assert "below the" in recovery.reason_text

    def test_goods_that_do_not_qualify_say_why(self) -> None:
        recovery = assess_one(make_shipment(qualifies=False, reason="shipped via Malaysia"))
        assert "shipped via Malaysia" in recovery.reason_text

    def test_an_expired_agreement_says_so(self) -> None:
        recovery = assess_one(make_shipment(declared_on=date(2031, 6, 1)))
        assert "not in force" in recovery.reason_text

    def test_a_late_qualification_says_so(self) -> None:
        recovery = assess_one(
            make_shipment(declared_on=date(2026, 3, 14), established_on=date(2026, 4, 1))
        )
        assert "established after" in recovery.reason_text

    def test_a_shipment_with_no_agreement_says_so(self) -> None:
        recovery = assess_one(make_shipment(agreement=None))
        assert "no trade agreement" in recovery.reason_text


class TestTheActions:
    """What the engine tells the reader to do."""

    def test_a_recoverable_shipment_says_to_claim_the_preference(self) -> None:
        recovery = assess_one(make_shipment())
        assert "Claim the EVFTA preference" in recovery.action_text

    def test_a_recoverable_shipment_says_how_much_to_set_aside(self) -> None:
        recovery = assess_one(make_shipment(value=100_000.0, duty_paid=8_000.0))
        assert "6,000.00" in recovery.action_text

    def test_an_appealable_shipment_says_to_appeal(self) -> None:
        recovery = assess_one(make_shipment(claim_kind=ClaimKind.CLAIMED_REFUSED))
        assert "Appeal the refusal" in recovery.action_text

    def test_a_submitted_recovery_says_to_chase_it(self) -> None:
        recovery = assess_one(make_shipment(claim_submitted=True))
        assert "Chase the recovery" in recovery.action_text

    def test_a_shipment_that_qualifies_not_says_to_do_nothing(self) -> None:
        recovery = assess_one(make_shipment(qualifies=False))
        assert "Nothing to do" in recovery.action_text

    def test_a_recovery_below_the_threshold_says_it_is_not_worth_chasing(self) -> None:
        recovery = assess_one(make_shipment(value=10_000.0, duty_paid=800.0))
        assert "not worth chasing" in recovery.action_text

    def test_an_over_declared_shipment_says_to_settle_the_debt(self) -> None:
        recovery = assess_one(make_shipment(duty_paid=16_000.0))
        # The whole phrase, not a part of it: the money has to be
        # described as a debt, not as something to claim back.
        assert (
            "Settle the 8,000.00 of duty paid above the standard rate -- "
            "that is owed, not recoverable." in recovery.action_text
        )

    def test_an_under_declared_shipment_says_to_settle_the_debt(self) -> None:
        recovery = assess_one(make_shipment(duty_paid=2_000.0))
        assert "6,000.00 of duty that was never paid" in recovery.action_text

    def test_a_debt_is_not_described_as_recoverable(self) -> None:
        recovery = assess_one(make_shipment(duty_paid=16_000.0))
        assert "owed, not recoverable" in recovery.action_text
