"""What the tool works out about a shipment.

The arithmetic in an anti-dumping assessment has to survive a customs
bill being checked against it. Each test here pins one number, and
each number is one the business will be held to.
"""

from __future__ import annotations

from datetime import date

import pytest

from add import Exposure, Order, Policy, Shipment, Status, assess

#: The period every order in these tests runs over.
START = date(2026, 1, 1)
END = date(2026, 12, 31)

#: The day the shipment is dated.
AS_OF = date(2026, 6, 30)


def make_order(**kwargs) -> Order:
    """An order, with the defaults the tests want."""
    settings = {
        "order_id": "AD-1",
        "description": "stainless butt weld fittings",
        "cash_deposit_rate": 0.10,
        "final_rate": 0.40,
        "authority_unit_value": 10.0,
        "period_start": START,
        "period_end": END,
    }
    settings.update(kwargs)
    return Order(**settings)


def make_shipment(order: Order, **kwargs) -> Shipment:
    """A shipment against an order."""
    settings = {
        "order": order,
        "quantity": 1_000.0,
        "declared_unit_value": 10.0,
        "shipped_on": AS_OF,
    }
    settings.update(kwargs)
    return Shipment(**settings)


def one(order: Order, shipment: Shipment, policy: Policy | None = None) -> Exposure:
    """The single exposure of a book with one shipment."""
    book = assess((shipment,), policy or Policy())
    assert len(book.exposures) == 1
    return book.exposures[0]


class TestTheFinalDuty:
    """The duty is a rate on a base."""

    def test_the_duty_is_the_final_rate_on_the_authority_value(self):
        order = make_order(final_rate=0.40, authority_unit_value=10.0)
        exposure = one(order, make_shipment(order, quantity=1_000.0))

        assert exposure.final_duty == pytest.approx(4_000.0)

    def test_the_duty_is_on_the_authority_value_not_the_declared_one(self):
        order = make_order(final_rate=0.40, authority_unit_value=10.0)
        shipment = make_shipment(order, quantity=1_000.0, declared_unit_value=8.0)
        exposure = one(order, shipment)

        # 1,000 units at 10.00 at 40% is 4,000, not 1,000 x 8.00 x 40%.
        assert exposure.final_duty == pytest.approx(4_000.0)

    def test_a_declaration_the_authority_has_not_valued_is_still_dutiable(self):
        """D13: no authority value means the declaration is the base.

        An order the authority has not priced yet is not an order with
        no duty. The declaration is the only base there is, and duty
        is due on it.
        """
        order = make_order(final_rate=0.40, authority_unit_value=0.0)
        exposure = one(order, make_shipment(order, quantity=1_000.0))

        assert exposure.authority_value == pytest.approx(10_000.0)
        assert exposure.final_duty == pytest.approx(4_000.0)

    def test_a_declaration_the_authority_has_not_valued_is_an_exposure(self):
        order = make_order(final_rate=0.40, authority_unit_value=0.0)
        exposure = one(order, make_shipment(order, quantity=1_000.0))

        assert exposure.status is Status.EXPOSURE


class TestTheCashDeposit:
    """The cash deposit is collected on the declared value."""

    def test_the_cash_deposit_is_the_rate_on_the_declared_value(self):
        order = make_order(cash_deposit_rate=0.10, authority_unit_value=20.0)
        exposure = one(
            order, make_shipment(order, quantity=1_000.0, declared_unit_value=10.0)
        )

        assert exposure.cash_deposit == pytest.approx(1_000.0)

    def test_the_cash_deposit_is_not_on_the_authority_value(self):
        order = make_order(cash_deposit_rate=0.10, authority_unit_value=20.0)
        exposure = one(
            order, make_shipment(order, quantity=1_000.0, declared_unit_value=10.0)
        )

        # The business declared 10.00 a unit and paid 10% on it.
        assert exposure.cash_deposit == pytest.approx(1_000.0)
        assert exposure.cash_deposit != pytest.approx(2_000.0)


class TestTheCap:
    """A capped measure is charged at two rates."""

    def test_the_units_under_the_cap_get_the_low_rate(self):
        order = make_order(
            final_rate=0.40,
            under_cap_rate=0.10,
            cap_quantity=10_000.0,
            authority_unit_value=10.0,
        )
        shipment = make_shipment(order, quantity=4_000.0, cap_used_before=8_000.0)
        exposure = one(order, shipment)

        assert exposure.units_under_cap == pytest.approx(2_000.0)
        assert exposure.units_over_cap == pytest.approx(2_000.0)

    def test_the_two_halves_are_charged_at_different_rates(self):
        """D1: the cap has to actually change the duty.

        Charging both halves at the full rate would double the duty on
        the units that are still inside the cap.
        """
        order = make_order(
            final_rate=0.40,
            under_cap_rate=0.10,
            cap_quantity=10_000.0,
            authority_unit_value=10.0,
        )
        shipment = make_shipment(order, quantity=4_000.0, cap_used_before=8_000.0)
        exposure = one(order, shipment)

        assert exposure.duty_under_cap == pytest.approx(2_000.0)
        assert exposure.duty_over_cap == pytest.approx(8_000.0)
        assert exposure.final_duty == pytest.approx(10_000.0)

    def test_the_two_halves_are_charged_at_the_same_rate_when_the_rates_match(self):
        order = make_order(
            final_rate=0.40,
            under_cap_rate=0.40,
            cap_quantity=10_000.0,
            authority_unit_value=10.0,
        )
        shipment = make_shipment(order, quantity=4_000.0, cap_used_before=8_000.0)
        exposure = one(order, shipment)

        assert exposure.duty_under_cap == pytest.approx(8_000.0)
        assert exposure.duty_over_cap == pytest.approx(8_000.0)

    def test_an_order_with_no_cap_is_charged_at_the_full_rate(self):
        """D8: a measure with no cap is not a measure with a rate of zero.

        The rate under the cap only exists when there is a cap. An
        order with no cap is charged at the full rate on everything.
        """
        order = make_order(final_rate=0.40, cap_quantity=0.0, authority_unit_value=10.0)
        exposure = one(order, make_shipment(order, quantity=1_000.0))

        assert exposure.final_duty == pytest.approx(4_000.0)

    def test_a_shipment_that_crosses_the_cap_carries_the_whole_difference(self):
        order = make_order(
            final_rate=0.40,
            under_cap_rate=0.10,
            cap_quantity=10_000.0,
            authority_unit_value=10.0,
        )
        shipment = make_shipment(order, quantity=6_000.0, cap_used_before=8_000.0)
        exposure = one(order, shipment)

        assert exposure.units_under_cap == pytest.approx(2_000.0)
        assert exposure.units_over_cap == pytest.approx(4_000.0)

    def test_the_cap_already_used_comes_off_first(self):
        order = make_order(
            final_rate=0.40,
            under_cap_rate=0.10,
            cap_quantity=10_000.0,
            authority_unit_value=10.0,
        )
        shipment = make_shipment(order, quantity=2_000.0, cap_used_before=10_000.0)
        exposure = one(order, shipment)

        assert exposure.units_under_cap == pytest.approx(0.0)
        assert exposure.units_over_cap == pytest.approx(2_000.0)

    def test_a_shipment_inside_the_cap_is_charged_at_the_low_rate_only(self):
        order = make_order(
            final_rate=0.40,
            under_cap_rate=0.10,
            cap_quantity=10_000.0,
            authority_unit_value=10.0,
        )
        shipment = make_shipment(order, quantity=2_000.0, cap_used_before=8_000.0)
        exposure = one(order, shipment)

        assert exposure.units_over_cap == pytest.approx(0.0)
        assert exposure.duty_over_cap == pytest.approx(0.0)
        assert exposure.final_duty == pytest.approx(2_000.0)


class TestWhatIsCovered:
    """The money already put up against the duty."""

    def test_the_covered_amount_is_the_cash_deposit_plus_what_was_paid(self):
        """D2: the deposit collected is money the business has put up.

        Measuring the cover against the cash deposit alone leaves the
        business looking exposed when it has already handed over the
        money.
        """
        order = make_order(cash_deposit_rate=0.10, final_rate=0.40)
        shipment = make_shipment(order, quantity=1_000.0, deposit_paid=500.0)
        exposure = one(order, shipment)

        assert exposure.covered == pytest.approx(1_500.0)

    def test_a_shipment_covered_by_the_cash_deposit_alone_is_clear(self):
        """D9: the cover is measured against everything paid.

        A properly deposited shipment is not an exposure.
        """
        order = make_order(cash_deposit_rate=0.10, final_rate=0.10)
        shipment = make_shipment(order, quantity=1_000.0)
        exposure = one(order, shipment)

        assert exposure.status is Status.CLEAR

    def test_a_shipment_covered_by_money_paid_earlier_is_clear(self):
        order = make_order(cash_deposit_rate=0.10, final_rate=0.40)
        shipment = make_shipment(order, quantity=1_000.0, deposit_paid=4_000.0)
        exposure = one(order, shipment)

        assert exposure.status is Status.CLEAR
        assert exposure.shortfall == pytest.approx(0.0)

    def test_the_cover_is_the_covered_amount_over_the_duty(self):
        order = make_order(cash_deposit_rate=0.10, final_rate=0.40)
        shipment = make_shipment(order, quantity=1_000.0, deposit_paid=500.0)
        exposure = one(order, shipment)

        # 1,500 covered against a 4,000 duty.
        assert exposure.cover == pytest.approx(0.375)


class TestTheShortfall:
    """What is still owed."""

    def test_the_shortfall_is_the_duty_less_what_is_covered(self):
        order = make_order(cash_deposit_rate=0.10, final_rate=0.40)
        shipment = make_shipment(order, quantity=1_000.0, deposit_paid=500.0)
        exposure = one(order, shipment)

        assert exposure.shortfall == pytest.approx(2_500.0)

    def test_a_shortfall_is_never_negative(self):
        order = make_order(cash_deposit_rate=0.10, final_rate=0.40)
        shipment = make_shipment(order, quantity=1_000.0, deposit_paid=9_000.0)
        exposure = one(order, shipment)

        assert exposure.shortfall == pytest.approx(0.0)


class TestTheDeMinimis:
    """A small shipment is not dutiable at all."""

    def test_a_shipment_below_the_de_minimis_has_no_duty(self):
        policy = Policy(de_minimis_value=1_000.0)
        order = make_order(cash_deposit_rate=0.10, final_rate=0.40)
        shipment = make_shipment(order, quantity=50.0, declared_unit_value=10.0)
        exposure = one(order, shipment, policy)

        assert exposure.declared_value == pytest.approx(500.0)
        assert exposure.final_duty == pytest.approx(0.0)
        assert exposure.shortfall == pytest.approx(0.0)

    def test_a_shipment_below_the_de_minimis_is_not_a_problem(self):
        policy = Policy(de_minimis_value=1_000.0)
        order = make_order(cash_deposit_rate=0.10, final_rate=0.40)
        shipment = make_shipment(order, quantity=50.0, declared_unit_value=10.0)
        exposure = one(order, shipment, policy)

        assert exposure.status is Status.CLEAR

    def test_a_shipment_below_the_de_minimis_collects_no_deposit(self):
        """D11: nothing is collected on a shipment that is not dutiable.

        The cash deposit goes with the duty. If there is no duty,
        there is no deposit, and a report that shows one is telling
        the business it has handed money in for a shipment that costs
        it nothing.
        """
        policy = Policy(de_minimis_value=1_000.0)
        order = make_order(cash_deposit_rate=0.10, final_rate=0.40)
        shipment = make_shipment(order, quantity=50.0, declared_unit_value=10.0)
        exposure = one(order, shipment, policy)

        assert exposure.cash_deposit == pytest.approx(0.0)

    def test_a_shipment_at_the_de_minimis_is_dutiable(self):
        policy = Policy(de_minimis_value=1_000.0)
        order = make_order(cash_deposit_rate=0.10, final_rate=0.40)
        shipment = make_shipment(order, quantity=100.0, declared_unit_value=10.0)
        exposure = one(order, shipment, policy)

        assert exposure.final_duty == pytest.approx(400.0)


class TestTheRepricing:
    """The declaration against the authority's value."""

    def test_the_ratio_is_the_authority_value_over_the_declared_one(self):
        order = make_order(authority_unit_value=12.0)
        shipment = make_shipment(order, quantity=1_000.0, declared_unit_value=10.0)
        exposure = one(order, shipment)

        assert exposure.repricing_ratio == pytest.approx(1.2)

    def test_a_ratio_past_the_credibility_threshold_is_a_repricing(self):
        """D3: the base being far wrong is a different kind of problem.

        It is not a duty calculation, it is a decision about the
        paperwork, and the goods cannot be let through.
        """
        policy = Policy(credibility_threshold=1.50)
        order = make_order(authority_unit_value=16.0)
        shipment = make_shipment(order, quantity=1_000.0, declared_unit_value=10.0)
        exposure = one(order, shipment, policy)

        assert exposure.status is Status.REPRICING

    def test_a_repricing_is_critical(self):
        policy = Policy(credibility_threshold=1.50)
        order = make_order(authority_unit_value=16.0)
        shipment = make_shipment(order, quantity=1_000.0, declared_unit_value=10.0)
        exposure = one(order, shipment, policy)

        assert exposure.severity.value == "critical"

    def test_a_repricing_says_the_declaration_cannot_be_used(self):
        policy = Policy(credibility_threshold=1.50)
        order = make_order(authority_unit_value=16.0)
        shipment = make_shipment(order, quantity=1_000.0, declared_unit_value=10.0)
        exposure = one(order, shipment, policy)

        assert "cannot be used" in exposure.reason_text

    def test_a_slightly_high_authority_value_is_not_a_repricing(self):
        policy = Policy(credibility_threshold=1.50)
        order = make_order(authority_unit_value=11.0)
        shipment = make_shipment(order, quantity=1_000.0, declared_unit_value=10.0)
        exposure = one(order, shipment, policy)

        assert exposure.status is not Status.REPRICING


class TestTheStatus:
    """Where the shipment stands."""

    def test_a_deposit_that_covers_the_duty_is_clear(self):
        order = make_order(cash_deposit_rate=0.40, final_rate=0.40)
        exposure = one(order, make_shipment(order, quantity=1_000.0))

        assert exposure.status is Status.CLEAR

    def test_a_deposit_that_does_not_cover_the_duty_is_an_exposure(self):
        order = make_order(cash_deposit_rate=0.10, final_rate=0.40)
        exposure = one(order, make_shipment(order, quantity=1_000.0))

        assert exposure.status is Status.EXPOSURE

    def test_a_covered_shipment_with_a_wrong_base_is_under_deposited(self):
        policy = Policy(repricing_threshold=1.10)
        order = make_order(cash_deposit_rate=0.40, final_rate=0.40, authority_unit_value=12.0)
        shipment = make_shipment(order, quantity=1_000.0, declared_unit_value=10.0)
        exposure = one(order, shipment, policy)

        assert exposure.status is Status.UNDER_DEPOSITED

    def test_the_cover_threshold_decides_between_exposure_and_clear(self):
        policy = Policy(cover_threshold=0.80)
        # 300 covered against a 400 duty is 75%, under the threshold.
        order = make_order(cash_deposit_rate=0.10, final_rate=0.40)
        shipment = make_shipment(order, quantity=1_000.0, deposit_paid=200.0)
        exposure = one(order, shipment, policy)

        assert exposure.covered == pytest.approx(1_200.0)
        assert exposure.status is Status.EXPOSURE

    def test_a_repricing_beats_the_cover(self):
        """A shipment the authority will not accept on the declaration is
        the more serious problem, whatever the deposit says."""
        policy = Policy(credibility_threshold=1.50, cover_threshold=0.80)
        order = make_order(cash_deposit_rate=0.90, final_rate=0.40, authority_unit_value=16.0)
        shipment = make_shipment(order, quantity=1_000.0, declared_unit_value=10.0)
        exposure = one(order, shipment, policy)

        assert exposure.status is Status.REPRICING


class TestTheSeverity:
    """How much it matters."""

    def test_an_exposure_with_a_shortfall_is_critical(self):
        order = make_order(cash_deposit_rate=0.10, final_rate=0.40)
        exposure = one(order, make_shipment(order, quantity=1_000.0))

        assert exposure.severity.value == "critical"

    def test_a_clear_shipment_is_nothing(self):
        order = make_order(cash_deposit_rate=0.40, final_rate=0.40)
        exposure = one(order, make_shipment(order, quantity=1_000.0))

        assert exposure.severity.value == "none"

    def test_an_under_deposited_shipment_is_high(self):
        policy = Policy(repricing_threshold=1.10)
        order = make_order(cash_deposit_rate=0.40, final_rate=0.40, authority_unit_value=12.0)
        shipment = make_shipment(order, quantity=1_000.0, declared_unit_value=10.0)
        exposure = one(order, shipment, policy)

        assert exposure.severity.value == "high"


class TestTheReason:
    """Why it is what it is, in a sentence."""

    def test_an_exposure_says_how_much_is_still_owed(self):
        order = make_order(cash_deposit_rate=0.10, final_rate=0.40)
        exposure = one(order, make_shipment(order, quantity=1_000.0))

        assert "still owed" in exposure.reason_text
        assert "3,000.00" in exposure.reason_text

    def test_a_capped_shipment_says_the_two_halves_are_charged_differently(self):
        """D4: the reason has to match the arithmetic.

        The units under the cap are charged at the low rate and the
        units over it at the full rate, and the sentence says so.
        """
        order = make_order(
            final_rate=0.40,
            under_cap_rate=0.10,
            cap_quantity=10_000.0,
            authority_unit_value=10.0,
        )
        shipment = make_shipment(order, quantity=4_000.0, cap_used_before=8_000.0)
        exposure = one(order, shipment)

        assert "under the cap" in exposure.reason_text
        assert "over it" in exposure.reason_text

    def test_an_under_deposited_shipment_says_what_is_still_owed(self):
        """D24: the reason cannot say the duty is covered and also that
        money is owed.

        The cover threshold is 80%, not 100%. A shipment at 83% covers
        most of the duty, and the reason has to say the rest is owed.
        """
        policy = Policy(repricing_threshold=1.10, cover_threshold=0.80)
        order = make_order(cash_deposit_rate=0.30, final_rate=0.40, authority_unit_value=12.0)
        shipment = make_shipment(order, quantity=1_000.0, declared_unit_value=10.0,
                                 deposit_paid=1_000.0)
        exposure = one(order, shipment, policy)

        assert exposure.status is Status.UNDER_DEPOSITED
        assert exposure.shortfall == pytest.approx(800.0)
        assert "800.00" in exposure.reason_text
        assert "covers it," not in exposure.reason_text

    def test_a_clear_shipment_says_the_duty_is_covered(self):
        order = make_order(cash_deposit_rate=0.40, final_rate=0.40)
        exposure = one(order, make_shipment(order, quantity=1_000.0))

        assert "covers it in full" in exposure.reason_text

    def test_the_reason_names_the_money_put_up_against_the_duty(self):
        """D5: the covered amount is what the sentence is about.

        Saying "the deposit" when the covered amount is the deposit
        plus the cash deposit collected is not the same claim.
        """
        order = make_order(cash_deposit_rate=0.10, final_rate=0.40)
        shipment = make_shipment(order, quantity=1_000.0, deposit_paid=500.0)
        exposure = one(order, shipment)

        assert "1,500.00" in exposure.reason_text


class TestTheAction:
    """What to do about it."""

    def test_an_exposure_says_to_set_the_money_aside(self):
        order = make_order(cash_deposit_rate=0.10, final_rate=0.40)
        exposure = one(order, make_shipment(order, quantity=1_000.0))

        assert "set aside" in exposure.action_text
        assert "3,000.00" in exposure.action_text

    def test_a_repricing_says_do_not_ship(self):
        policy = Policy(credibility_threshold=1.50)
        order = make_order(authority_unit_value=16.0)
        shipment = make_shipment(order, quantity=1_000.0, declared_unit_value=10.0)
        exposure = one(order, shipment, policy)

        assert "do not ship" in exposure.action_text

    def test_an_exposure_does_not_blame_the_deposit_for_the_difference(self):
        """D25: the money put up is not the deposit.

        It is the deposit paid plus the cash deposit collected, and an
        action that says "the difference between the deposit and the
        assessment" is describing a different sum.
        """
        order = make_order(cash_deposit_rate=0.10, final_rate=0.40)
        shipment = make_shipment(order, quantity=1_000.0, deposit_paid=500.0)
        exposure = one(order, shipment)

        assert "part of the assessment the deposit does not reach" in exposure.action_text
        assert "difference between the deposit" not in exposure.action_text

    def test_an_under_deposited_shipment_says_to_set_the_remainder_aside(self):
        """D25: the action has to agree with the reason.

        Saying "the deposit is enough" on a shipment with money still
        owed is a contradiction the reader has to resolve.
        """
        policy = Policy(repricing_threshold=1.10, cover_threshold=0.80)
        order = make_order(cash_deposit_rate=0.30, final_rate=0.40, authority_unit_value=12.0)
        shipment = make_shipment(order, quantity=1_000.0, declared_unit_value=10.0,
                                 deposit_paid=1_000.0)
        exposure = one(order, shipment, policy)

        assert "800.00" in exposure.action_text
        assert "the deposit is enough" not in exposure.action_text

    def test_a_clear_shipment_has_nothing_to_do(self):
        order = make_order(cash_deposit_rate=0.40, final_rate=0.40)
        exposure = one(order, make_shipment(order, quantity=1_000.0))

        assert exposure.action_text == "nothing to do"


class TestTheBook:
    """The whole book."""

    def test_the_book_holds_every_shipment(self):
        first = make_order(order_id="AD-1")
        second = make_order(order_id="AD-2")
        book = assess(
            (
                make_shipment(first),
                make_shipment(second),
            )
        )

        assert len(book.exposures) == 2

    def test_the_worst_severity_is_the_worst_in_the_book(self):
        clear = make_order(order_id="AD-1", cash_deposit_rate=0.40, final_rate=0.40)
        bad = make_order(order_id="AD-2", cash_deposit_rate=0.10, final_rate=0.40)
        book = assess(
            (
                make_shipment(clear),
                make_shipment(bad),
            )
        )

        assert book.worst_severity.value == "critical"

    def test_the_shortfall_is_the_sum_over_the_book(self):
        first = make_order(order_id="AD-1")
        second = make_order(order_id="AD-2")
        book = assess(
            (
                make_shipment(first),
                make_shipment(second),
            )
        )

        assert book.total_shortfall == pytest.approx(6_000.0)

    def test_the_problems_are_the_ones_worth_acting_on(self):
        clear = make_order(order_id="AD-1", cash_deposit_rate=0.40, final_rate=0.40)
        bad = make_order(order_id="AD-2", cash_deposit_rate=0.10, final_rate=0.40)
        book = assess(
            (
                make_shipment(clear),
                make_shipment(bad),
            )
        )

        assert len(book.problems) == 1
        assert book.problems[0].order.order_id == "AD-2"

    def test_the_worst_shipment_comes_first(self):
        clear = make_order(order_id="AD-1", cash_deposit_rate=0.40, final_rate=0.40)
        bad = make_order(order_id="AD-2", cash_deposit_rate=0.10, final_rate=0.40)
        book = assess(
            (
                make_shipment(clear),
                make_shipment(bad),
            )
        )

        assert book.exposures[0].order.order_id == "AD-2"

    def test_the_worst_shipment_comes_first_even_when_another_owes_more(self):
        """D22: the reader works down the list from the worst problem.

        A repricing that has to be settled before the goods move is
        worse than a shortfall that is larger. The order of the list
        is the order of the problems, not the order of the money.
        """
        policy = Policy(
            repricing_threshold=1.10,
            cover_threshold=0.80,
            credibility_threshold=1.50,
        )
        # Repricing: the declaration cannot be used. Nothing is owed
        # on it, because the number is not the point.
        repricing = make_order(
            order_id="AD-1",
            cash_deposit_rate=0.60,
            final_rate=0.60,
            authority_unit_value=1_600.0,
        )
        repricing_shipment = make_shipment(
            repricing,
            quantity=200.0,
            declared_unit_value=1_000.0,
            deposit_paid=100_000.0,
        )
        # Under-deposited: more money is owed, but the goods can move.
        under = make_order(
            order_id="AD-2",
            cash_deposit_rate=0.30,
            final_rate=0.40,
            authority_unit_value=12.0,
        )
        under_shipment = make_shipment(
            under,
            quantity=1_000.0,
            declared_unit_value=10.0,
            deposit_paid=1_000.0,
        )

        book = assess((under_shipment, repricing_shipment), policy)

        assert book.exposures[0].order.order_id == "AD-1"
        assert book.exposures[0].severity.value == "critical"
        assert book.exposures[1].shortfall > book.exposures[0].shortfall

    def test_an_empty_book_has_no_worst_severity(self):
        book = assess(())

        assert book.exposures == ()
        assert book.total_shortfall == pytest.approx(0.0)


class TestTheModel:
    """The inputs and the policy hold up."""

    def test_an_order_needs_an_id(self):
        with pytest.raises(ValueError):
            make_order(order_id="")

    def test_a_deposit_rate_cannot_be_negative(self):
        with pytest.raises(ValueError):
            make_order(cash_deposit_rate=-0.1)

    def test_the_rate_under_the_cap_cannot_be_above_the_rate_over_it(self):
        with pytest.raises(ValueError):
            make_order(
                cap_quantity=10_000.0,
                under_cap_rate=0.50,
                final_rate=0.40,
            )

    def test_a_period_has_to_end_after_it_starts(self):
        with pytest.raises(ValueError):
            make_order(period_start=date(2026, 12, 31), period_end=date(2026, 1, 1))

    def test_a_quantity_cannot_be_negative(self):
        order = make_order()
        with pytest.raises(ValueError):
            make_shipment(order, quantity=-1.0)

    def test_a_repricing_threshold_has_to_be_above_one(self):
        with pytest.raises(ValueError):
            Policy(repricing_threshold=0.9)

    def test_a_cover_threshold_has_to_be_between_zero_and_one(self):
        with pytest.raises(ValueError):
            Policy(cover_threshold=1.5)

    def test_a_credibility_threshold_has_to_be_above_one(self):
        with pytest.raises(ValueError):
            Policy(credibility_threshold=1.0)
