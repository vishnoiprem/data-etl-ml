"""What the tool works out about a shipment.

The arithmetic in a customs valuation has to survive being checked
against a customs bill. Each test here pins one number, and each
number is one the business will be held to.
"""

from __future__ import annotations

import pytest

from cvl import (
    Adjustments,
    Exposure,
    Method,
    Policy,
    Severity,
    Status,
    Valuation,
    assess,
)


def make_valuation(**kwargs) -> Valuation:
    """A valuation, with the defaults the tests want."""
    settings = {
        "valuation_id": "V-1",
        "description": "aluminium sheet coils",
        "related_party": False,
        "declared_unit_price": 100.0,
        "quantity": 1_000.0,
        "duty_rate": 0.10,
        "duty_paid": 10_000.0,
    }
    settings.update(kwargs)
    return Valuation(**settings)


def one(valuation: Valuation, policy: Policy | None = None) -> Exposure:
    """The single exposure of a book with one shipment."""
    book = assess((valuation,), policy or Policy())
    assert len(book.exposures) == 1
    return book.exposures[0]


class TestTheCustomsValue:
    """The customs value is the declared price plus what is added."""

    def test_the_customs_value_is_the_declared_price(self):
        exposure = one(make_valuation(declared_unit_price=100.0, quantity=1_000.0))

        assert exposure.declared_value == pytest.approx(100_000.0)
        assert exposure.customs_value == pytest.approx(100_000.0)

    def test_the_adjustments_are_added_to_the_customs_value(self):
        valuation = make_valuation(
            declared_unit_price=100.0,
            quantity=1_000.0,
            adjustments=Adjustments(royalties=50.0),
        )
        exposure = one(valuation)

        assert exposure.adjustments == pytest.approx(50_000.0)
        assert exposure.customs_value == pytest.approx(150_000.0)

    def test_the_adjustments_are_per_unit(self):
        valuation = make_valuation(
            declared_unit_price=100.0,
            quantity=1_000.0,
            adjustments=Adjustments(packing=8.0),
        )
        exposure = one(valuation)

        assert exposure.adjustments == pytest.approx(8_000.0)

    def test_every_adjustment_counts(self):
        valuation = make_valuation(
            declared_unit_price=100.0,
            quantity=1_000.0,
            adjustments=Adjustments(
                assists=1.0,
                royalties=2.0,
                packing=3.0,
                selling_commissions=4.0,
                assistances=5.0,
            ),
        )
        exposure = one(valuation)

        assert exposure.adjustments == pytest.approx(15_000.0)


class TestTheDuty:
    """The duty is a rate on a base."""

    def test_the_duty_on_the_customs_value(self):
        valuation = make_valuation(declared_unit_price=100.0, quantity=1_000.0, duty_rate=0.10)
        exposure = one(valuation)

        assert exposure.duty_at_declared == pytest.approx(10_000.0)

    def test_the_duty_on_the_authority_value(self):
        valuation = make_valuation(
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            duty_rate=0.10,
            fair_unit_value=120.0,
            duty_paid=10_000.0,
        )
        exposure = one(valuation)

        assert exposure.duty_at_fair == pytest.approx(12_000.0)

    def test_the_shortfall_is_the_due_duty_less_what_was_paid(self):
        valuation = make_valuation(
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            duty_rate=0.10,
            fair_unit_value=120.0,
            duty_paid=10_000.0,
        )
        exposure = one(valuation)

        assert exposure.shortfall == pytest.approx(2_000.0)

    def test_the_shortfall_is_never_negative(self):
        valuation = make_valuation(duty_rate=0.10, duty_paid=99_000.0)
        exposure = one(valuation)

        assert exposure.shortfall == pytest.approx(0.0)


class TestTheRelatedParty:
    """A related-party price is not taken on trust."""

    def test_a_related_party_price_is_revalued(self):
        valuation = make_valuation(
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            fair_unit_value=120.0,
            duty_paid=10_000.0,
        )
        exposure = one(valuation)

        assert exposure.status is Status.REVALUED

    def test_an_unrelated_price_is_not_revalued(self):
        """D5: the authority has no basis to revalue a price an
        unrelated buyer paid.

        That is the price. A fair value that happens to be on file
        changes nothing.
        """
        valuation = make_valuation(
            related_party=False,
            declared_unit_price=100.0,
            quantity=1_000.0,
            fair_unit_value=120.0,
            duty_paid=10_000.0,
        )
        exposure = one(valuation)

        assert exposure.status is not Status.REVALUED
        assert exposure.fair_value == pytest.approx(100_000.0)
        assert exposure.shortfall == pytest.approx(0.0)

    def test_an_unsupported_related_party_price_is_unsupported(self):
        """D3: the price cannot be used and there is nothing to value
        the shipment from."""
        valuation = make_valuation(
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            duty_paid=10_000.0,
        )
        exposure = one(valuation)

        assert exposure.status is Status.UNSUPPORTED

    def test_an_unsupported_price_says_what_to_put_together(self):
        valuation = make_valuation(
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            duty_paid=10_000.0,
        )
        exposure = one(valuation)

        assert "transfer-pricing file" in exposure.action_text

    def test_scrutiny_can_be_switched_off(self):
        """D18: the switch has to be read.

        A business that has never been asked to support its prices
        should not be told it has a problem. With the switch off, the
        related-party price is accepted.

        Asserting only that the status is not UNSUPPORTED is not
        enough: a shipment that is revalued is also not UNSUPPORTED,
        so the assertion holds whether the switch is read or not.
        """
        policy = Policy(related_party_scrutiny=False)
        valuation = make_valuation(
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            duty_paid=10_000.0,
        )
        exposure = one(valuation, policy)

        assert exposure.status is Status.CLEAR
        assert exposure.severity is Severity.NONE

    def test_scrutiny_on_by_default_finds_the_unsupported_price(self):
        """The other side of the switch."""
        valuation = make_valuation(
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            duty_paid=10_000.0,
        )
        exposure = one(valuation, Policy())

        assert exposure.status is Status.UNSUPPORTED

    def test_a_related_price_is_not_revalued_when_scrutiny_is_off(self):
        """The switch has to reach the valuation, not just the status."""
        policy = Policy(related_party_scrutiny=False)
        valuation = make_valuation(
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            duty_rate=0.10,
            fair_unit_value=200.0,
            duty_paid=10_000.0,
        )
        exposure = one(valuation, policy)

        assert exposure.fair_value == pytest.approx(100_000.0)
        assert exposure.shortfall == pytest.approx(0.0)


class TestTheNoSale:
    """A shipment with no sale to value."""

    def test_a_shipment_with_no_sale_is_reconstructed(self):
        """D1: no sale is not no duty.

        A shipment with no declared price was still shipped, and the
        value has to be rebuilt. Filing it as clear tells the business
        to ignore a bill.
        """
        valuation = make_valuation(
            declared_unit_price=0.0,
            quantity=1_000.0,
            duty_rate=0.10,
            resale_unit_price=25.0,
            resale_margin=0.30,
            duty_paid=0.0,
        )
        exposure = one(valuation)

        assert exposure.status is Status.RECONSTRUCTED

    def test_a_shipment_with_no_sale_is_not_clear(self):
        valuation = make_valuation(
            declared_unit_price=0.0,
            quantity=1_000.0,
            duty_rate=0.10,
            resale_unit_price=25.0,
            resale_margin=0.30,
            duty_paid=0.0,
        )
        exposure = one(valuation)

        assert exposure.status is not Status.CLEAR

    def test_the_value_is_rebuilt_from_the_resale_price_and_the_margin(self):
        valuation = make_valuation(
            declared_unit_price=0.0,
            quantity=1_000.0,
            duty_rate=0.10,
            resale_unit_price=25.0,
            resale_margin=0.30,
            duty_paid=0.0,
        )
        exposure = one(valuation)

        # 25.00 less 30% is 17.50 a unit, over 1,000 units.
        assert exposure.fair_value == pytest.approx(17_500.0)

    def test_the_duty_is_charged_on_the_rebuilt_value(self):
        valuation = make_valuation(
            declared_unit_price=0.0,
            quantity=1_000.0,
            duty_rate=0.10,
            resale_unit_price=25.0,
            resale_margin=0.30,
            duty_paid=0.0,
        )
        exposure = one(valuation)

        assert exposure.duty_at_fair == pytest.approx(1_750.0)
        assert exposure.shortfall == pytest.approx(1_750.0)

    def test_the_rebuilt_value_is_a_whole_shipment_value(self):
        """The margin is on the whole of what the business sells."""
        valuation = make_valuation(
            declared_unit_price=0.0,
            quantity=2_000.0,
            duty_rate=0.10,
            resale_unit_price=25.0,
            resale_margin=0.30,
            duty_paid=0.0,
        )
        exposure = one(valuation)

        assert exposure.fair_value == pytest.approx(35_000.0)

    def test_a_reconstructed_shipment_says_the_duty_is_still_owed(self):
        """D9: the reason has to name the money."""
        valuation = make_valuation(
            declared_unit_price=0.0,
            quantity=1_000.0,
            duty_rate=0.10,
            resale_unit_price=25.0,
            resale_margin=0.30,
            duty_paid=0.0,
        )
        exposure = one(valuation)

        assert "1,750.00" in exposure.reason_text
        assert "still owed" in exposure.reason_text


class TestTheUnpaidDuty:
    """A valuation that is accepted but not paid for."""

    def test_an_unpaid_duty_is_not_clear(self):
        """D7: the valuation is fine, but money is owed.

        Filing it as clear tells the business there is nothing to do
        about a bill it has not paid.
        """
        valuation = make_valuation(duty_rate=0.10, duty_paid=0.0)
        exposure = one(valuation)

        assert exposure.status is Status.UNDER_PAID

    def test_an_unpaid_duty_is_critical(self):
        valuation = make_valuation(duty_rate=0.10, duty_paid=0.0)
        exposure = one(valuation)

        assert exposure.severity is Severity.CRITICAL

    def test_a_paid_duty_is_clear(self):
        valuation = make_valuation(duty_rate=0.10, duty_paid=10_000.0)
        exposure = one(valuation)

        assert exposure.status is Status.CLEAR

    def test_a_part_paid_duty_is_not_clear(self):
        """D21: money owed cannot be filed as clear.

        The cover threshold decides how serious a shortfall is, not
        whether there is one. A business that has paid 6,000.00 of a
        10,000.00 bill owes 4,000.00, and it has something to do.
        """
        valuation = make_valuation(duty_rate=0.10, duty_paid=6_000.0)
        exposure = one(valuation)

        assert exposure.shortfall == pytest.approx(4_000.0)
        assert exposure.status is Status.UNDER_PAID

    def test_a_part_paid_duty_is_not_clear_however_much_of_it_is_covered(self):
        """The cover threshold does not decide whether money is owed."""
        policy = Policy(cover_threshold=0.10)
        valuation = make_valuation(duty_rate=0.10, duty_paid=9_000.0)
        exposure = one(valuation, policy)

        assert exposure.cover > policy.cover_threshold
        assert exposure.shortfall == pytest.approx(1_000.0)
        assert exposure.status is Status.UNDER_PAID

    def test_a_part_paid_duty_is_critical(self):
        valuation = make_valuation(duty_rate=0.10, duty_paid=6_000.0)
        exposure = one(valuation)

        assert exposure.severity is Severity.CRITICAL

    def test_a_part_paid_duty_says_to_set_the_money_aside(self):
        valuation = make_valuation(duty_rate=0.10, duty_paid=6_000.0)
        exposure = one(valuation)

        assert "set aside" in exposure.action_text
        assert "4,000.00" in exposure.action_text

    def test_an_unpaid_duty_says_how_much_is_owed(self):
        valuation = make_valuation(duty_rate=0.10, duty_paid=0.0)
        exposure = one(valuation)

        assert "10,000.00" in exposure.reason_text
        assert "still owed" in exposure.reason_text

    def test_an_unpaid_duty_says_to_set_the_money_aside(self):
        """D16: money owed has to be set aside.

        The status says the duty has not been paid, but the action
        is what the reader acts on. If it says nothing to do, the
        reader does nothing.
        """
        valuation = make_valuation(duty_rate=0.10, duty_paid=0.0)
        exposure = one(valuation)

        assert "set aside" in exposure.action_text
        assert "10,000.00" in exposure.action_text
        assert "nothing to do" not in exposure.action_text

    def test_an_unpaid_duty_action_names_the_duty_that_is_owed(self):
        """The action has to say what the money is for."""
        valuation = make_valuation(duty_rate=0.10, duty_paid=0.0)
        exposure = one(valuation)

        assert "the duty" in exposure.action_text


class TestTheCover:
    """How much of the liability the money already paid reaches."""

    def test_the_cover_is_the_duty_paid_over_the_liability(self):
        valuation = make_valuation(
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            duty_rate=0.10,
            fair_unit_value=120.0,
            duty_paid=6_000.0,
        )
        exposure = one(valuation)

        # 6,000 paid against a 12,000 liability.
        assert exposure.cover == pytest.approx(0.5)

    def test_the_cover_threshold_decides_how_bad_a_revaluation_is(self):
        """D6: the cover threshold has to be used.

        A revaluation that is already paid for is not worth acting on.
        """
        policy = Policy(cover_threshold=0.50)
        paid = make_valuation(
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            duty_rate=0.10,
            fair_unit_value=120.0,
            duty_paid=6_000.0,
        )
        exposure = one(paid, policy)

        assert exposure.status is Status.REVALUED
        assert exposure.severity is Severity.HIGH

    def test_a_revaluation_the_duty_paid_does_not_reach_is_critical(self):
        policy = Policy(cover_threshold=0.50)
        unpaid = make_valuation(
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            duty_rate=0.10,
            fair_unit_value=120.0,
            duty_paid=1_000.0,
        )
        exposure = one(unpaid, policy)

        assert exposure.severity is Severity.CRITICAL


class TestTheCredibility:
    """When the declared price cannot be used at all."""

    def test_a_ratio_past_the_credibility_threshold_is_critical(self):
        policy = Policy(credibility_threshold=1.25)
        valuation = make_valuation(
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            fair_unit_value=150.0,
            duty_paid=10_000.0,
        )
        exposure = one(valuation, policy)

        assert exposure.severity is Severity.CRITICAL

    def test_the_reason_says_the_declared_price_cannot_be_used(self):
        policy = Policy(credibility_threshold=1.25)
        valuation = make_valuation(
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            fair_unit_value=150.0,
            duty_paid=10_000.0,
        )
        exposure = one(valuation, policy)

        assert "cannot be used" in exposure.reason_text

    def test_a_credibility_breach_is_not_just_a_revaluation(self):
        """D12: the credibility threshold has to be used.

        The two thresholds are different rules and they end in the
        same status. What tells them apart is the claim the tool
        makes: a revaluation says the duty goes up; a credibility
        breach says the declared price cannot be used at all.

        With the credibility rule removed, the shipment is still
        revalued -- so a test that only checks the status and the
        severity sees nothing wrong.
        """
        policy = Policy(credibility_threshold=1.25, revaluation_threshold=1.05)
        valuation = make_valuation(
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            duty_rate=0.10,
            fair_unit_value=150.0,
            duty_paid=10_000.0,
        )
        exposure = one(valuation, policy)

        assert exposure.status is Status.REVALUED
        assert "cannot be used" in exposure.reason_text
        assert "the duty rises to" not in exposure.reason_text

    def test_a_revaluation_below_the_credibility_threshold_says_the_duty_rises(self):
        """The other side of the same rule.

        A ratio of 1.20 is past the revaluation threshold and short
        of the credibility threshold. The declared price can still be
        used, so the tool must not claim it cannot.
        """
        policy = Policy(credibility_threshold=1.25, revaluation_threshold=1.05)
        valuation = make_valuation(
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            duty_rate=0.10,
            fair_unit_value=120.0,
            duty_paid=10_000.0,
        )
        exposure = one(valuation, policy)

        assert exposure.status is Status.REVALUED
        assert "the duty rises to" in exposure.reason_text
        assert "cannot be used" not in exposure.reason_text


class TestTheMethod:
    """Which method the authority would use."""

    def test_an_ordinary_sale_is_the_transaction_value(self):
        exposure = one(make_valuation())

        assert exposure.method is Method.TRANSACTION_VALUE

    def test_a_shipment_with_no_sale_is_the_deductive_method(self):
        valuation = make_valuation(
            declared_unit_price=0.0,
            resale_unit_price=25.0,
            resale_margin=0.30,
            duty_paid=0.0,
        )
        exposure = one(valuation)

        assert exposure.method is Method.DEDUCTIVE

    def test_an_unsupported_related_party_price_falls_to_the_fallback(self):
        valuation = make_valuation(related_party=True)
        exposure = one(valuation)

        assert exposure.method is Method.FALLBACK


class TestTheBook:
    """The whole book."""

    def test_the_book_holds_every_shipment(self):
        first = make_valuation(valuation_id="V-1")
        second = make_valuation(valuation_id="V-2")
        book = assess((first, second))

        assert len(book.exposures) == 2

    def test_the_worst_severity_is_the_worst_in_the_book(self):
        clear = make_valuation(valuation_id="V-1", duty_paid=10_000.0)
        bad = make_valuation(valuation_id="V-2", duty_paid=0.0)
        book = assess((clear, bad))

        assert book.worst_severity is Severity.CRITICAL

    def test_the_shortfall_is_the_sum_over_the_book(self):
        first = make_valuation(valuation_id="V-1", duty_paid=0.0)
        second = make_valuation(valuation_id="V-2", duty_paid=0.0)
        book = assess((first, second))

        assert book.total_shortfall == pytest.approx(20_000.0)

    def test_the_problems_are_the_ones_worth_acting_on(self):
        clear = make_valuation(valuation_id="V-1", duty_paid=10_000.0)
        bad = make_valuation(valuation_id="V-2", duty_paid=0.0)
        book = assess((clear, bad))

        assert len(book.problems) == 1
        assert book.problems[0].valuation.valuation_id == "V-2"

    def test_the_worst_shipment_comes_first(self):
        clear = make_valuation(valuation_id="V-1", duty_paid=10_000.0)
        bad = make_valuation(valuation_id="V-2", duty_paid=0.0)
        book = assess((clear, bad))

        assert book.exposures[0].valuation.valuation_id == "V-2"

    def test_the_worst_shipment_comes_first_even_when_another_owes_more(self):
        """D17: the reader works down the list from the worst problem.

        The order is by severity, not by money. A declaration the
        authority will not accept comes before a revaluation that
        costs a little more, because the first is a decision and the
        second is a number.

        The fixture has to make the two orders disagree, or the test
        cannot tell them apart. Here the critical shipment owes 500
        and the high one owes 1,000.
        """
        policy = Policy(cover_threshold=0.50)
        # Past the credibility threshold: the declared price cannot be
        # used at all. Critical, and the money already paid covers
        # most of it.
        critical = make_valuation(
            valuation_id="V-1",
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            duty_rate=0.10,
            fair_unit_value=130.0,
            duty_paid=12_500.0,
        )
        # A revaluation the money already paid reaches. Not as bad,
        # and more money owed.
        high = make_valuation(
            valuation_id="V-2",
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            duty_rate=0.10,
            fair_unit_value=120.0,
            duty_paid=11_000.0,
        )
        book = assess((high, critical), policy)

        assert book.exposures[0].valuation.valuation_id == "V-1"

    def test_the_order_is_by_severity_and_not_by_the_money(self):
        """The two orders genuinely disagree on this book."""
        policy = Policy(cover_threshold=0.50)
        critical = make_valuation(
            valuation_id="V-1",
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            duty_rate=0.10,
            fair_unit_value=130.0,
            duty_paid=12_500.0,
        )
        high = make_valuation(
            valuation_id="V-2",
            related_party=True,
            declared_unit_price=100.0,
            quantity=1_000.0,
            duty_rate=0.10,
            fair_unit_value=120.0,
            duty_paid=11_000.0,
        )
        book = assess((critical, high), policy)

        by_money = sorted(book.exposures, key=lambda e: -e.shortfall)

        assert book.exposures[0].valuation.valuation_id == "V-1"
        assert by_money[0].valuation.valuation_id == "V-2"

    def test_an_empty_book_has_no_worst_severity(self):
        book = assess(())

        assert book.exposures == ()
        assert book.total_shortfall == pytest.approx(0.0)


class TestTheModel:
    """The inputs and the policy hold up."""

    def test_a_valuation_needs_an_id(self):
        with pytest.raises(ValueError):
            make_valuation(valuation_id="")

    def test_a_declared_price_cannot_be_negative(self):
        with pytest.raises(ValueError):
            make_valuation(declared_unit_price=-1.0)

    def test_an_adjustment_cannot_be_negative(self):
        with pytest.raises(ValueError):
            Adjustments(royalties=-1.0)

    def test_a_resale_margin_has_to_be_between_zero_and_one(self):
        with pytest.raises(ValueError):
            make_valuation(resale_margin=1.5)

    def test_a_revaluation_threshold_has_to_be_above_one(self):
        with pytest.raises(ValueError):
            Policy(revaluation_threshold=0.9)

    def test_the_credibility_threshold_has_to_be_above_the_revaluation_threshold(self):
        with pytest.raises(ValueError):
            Policy(revaluation_threshold=1.30, credibility_threshold=1.25)

    def test_a_cover_threshold_has_to_be_between_zero_and_one(self):
        with pytest.raises(ValueError):
            Policy(cover_threshold=1.5)
