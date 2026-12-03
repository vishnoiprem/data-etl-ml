"""Tests for the judgement: what a true-up is worth, and what to do with it.

Each test breaks exactly one rule. The fixtures are built so that the
other rules have nothing to fire on -- a test that fails for two
reasons is a test that stops guarding the thing it was written for
the moment that thing is fixed.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from license_trueup import (
    Account,
    BillingBasis,
    Commitment,
    Policy,
    PriceBand,
    Usage,
    UsageSource,
    analyse_usage,
    judge_account,
    judge_portfolio,
    overage_share,
)

#: A policy with every limit wide open, so a test that is not about a
#: limit is not stopped by one.
WIDE = Policy(
    true_up_kind="invoice",
    overage_multiplier=Decimal("1.5"),
    discount_multiplier=Decimal("1"),
    minimum_churn_worth=Decimal("500"),
    max_overage_share=Decimal("0.25"),
    dispute_threshold=Decimal("20000"),
    max_confidence=Decimal("0.90"),
)


def a_policy(**kwargs) -> Policy:
    """A policy with the wide defaults."""
    return Policy(**{**{
        "true_up_kind": "invoice",
        "overage_multiplier": Decimal("1.5"),
        "discount_multiplier": Decimal("1"),
        "minimum_churn_worth": Decimal("500"),
        "max_overage_share": Decimal("0.25"),
        "dispute_threshold": Decimal("20000"),
        "max_confidence": Decimal("0.90"),
    }, **kwargs})


def an_account(**kwargs) -> Account:
    """A per-seat account with a hundred seats on a twelve month term."""
    return Account(**{**{
        "account_id": "A-1",
        "name": "Test Co",
        "billing_basis": BillingBasis.PER_SEAT,
        "commitment": Commitment(
            seats=100,
            price_per_seat=Decimal("50"),
            term_months=12,
            term_value=Decimal("60000"),
            committed_from="2026-01-01",
            true_up_window_days=30,
            grace_seats=0,
        ),
        "churn_probability": Decimal("0"),
    }, **kwargs})


def a_usage(**kwargs) -> Usage:
    """An activity count of a hundred and ten seats."""
    return Usage(**{**{
        "period_end": "2026-12-31",
        "active_seats": 110,
        "peak_seats": 0,
        "source": UsageSource.ACTIVITY,
        "confidence": Decimal("0.95"),
    }, **kwargs})


def judge(account: Account, usage: Usage, policy: Policy = WIDE, as_of: str = "2026-12-31"):
    """Judge an account on the defaults."""
    return judge_account(account, usage, policy, as_of)


class TestTheSeatCount:
    """The count is a measurement, and where it came from matters."""

    def test_an_activity_count_is_not_discounted(self):
        analysis = analyse_usage(a_usage(active_seats=110), WIDE)
        assert analysis.adjusted_seats == 110
        assert analysis.discount == Decimal("0")

    def test_a_login_count_is_discounted(self):
        analysis = analyse_usage(
            a_usage(active_seats=110, source=UsageSource.LOGIN), WIDE
        )
        # 110 * 0.55 = 60.5 -> 61
        assert analysis.adjusted_seats == 61
        assert analysis.discount == Decimal("0.45")

    def test_a_customer_reported_count_is_discounted_less_than_a_login_count(self):
        login = analyse_usage(
            a_usage(active_seats=110, source=UsageSource.LOGIN), WIDE
        )
        reported = analyse_usage(
            a_usage(active_seats=110, source=UsageSource.CUSTOMER_REPORTED), WIDE
        )
        assert reported.adjusted_seats > login.adjusted_seats

    def test_an_estimated_count_is_discounted_most_of_all(self):
        estimated = analyse_usage(
            a_usage(active_seats=110, source=UsageSource.ESTIMATED), WIDE
        )
        reported = analyse_usage(
            a_usage(active_seats=110, source=UsageSource.CUSTOMER_REPORTED), WIDE
        )
        assert estimated.adjusted_seats < reported.adjusted_seats

    def test_the_discount_is_rounded_to_a_whole_seat(self):
        analysis = analyse_usage(
            a_usage(active_seats=101, source=UsageSource.LOGIN), WIDE
        )
        # 101 * 0.55 = 55.55 -> 56
        assert analysis.adjusted_seats == 56
        assert isinstance(analysis.adjusted_seats, int)

    def test_the_peak_count_is_kept_but_is_not_a_reason(self):
        analysis = analyse_usage(a_usage(active_seats=110, peak_seats=90), WIDE)
        assert analysis.peak_seats == 90
        assert not any("peak" in reason for reason in analysis.reasons)

    def test_the_lower_of_the_counted_and_the_reported_number_is_used(self):
        analysis = analyse_usage(
            a_usage(active_seats=110, reported_seats=95), WIDE
        )
        assert analysis.adjusted_seats == 95
        assert any("reports 95 seats" in reason for reason in analysis.reasons)

    def test_a_higher_reported_number_does_not_raise_the_count(self):
        analysis = analyse_usage(
            a_usage(active_seats=110, reported_seats=130), WIDE
        )
        assert analysis.adjusted_seats == 110

    def test_the_source_is_explained(self):
        analysis = analyse_usage(
            a_usage(active_seats=110, source=UsageSource.LOGIN), WIDE
        )
        assert any("login count" in reason for reason in analysis.reasons)


class TestTheGrace:
    """The grace is a hedge, and it comes off the count once."""

    def test_the_grace_comes_off_the_count(self):
        account = an_account(
            commitment=Commitment(
                seats=100, price_per_seat=Decimal("50"), term_value=Decimal("60000"),
                grace_seats=5,
            )
        )
        position = judge(account, a_usage(active_seats=110))
        assert position.grace_seats == 5
        assert position.billable_seats == 105

    def test_the_grace_does_not_take_the_count_below_zero(self):
        account = an_account(
            commitment=Commitment(
                seats=100, price_per_seat=Decimal("50"), term_value=Decimal("60000"),
                grace_seats=500,
            )
        )
        position = judge(account, a_usage(active_seats=110))
        assert position.billable_seats == 0
        assert position.overage_seats == 0

    def test_the_grace_is_not_taken_twice(self):
        """The grace comes off the count, so the money is priced on the
        seats that are left."""
        account = an_account(
            commitment=Commitment(
                seats=100, price_per_seat=Decimal("50"), term_value=Decimal("60000"),
                grace_seats=5,
            )
        )
        position = judge(account, a_usage(active_seats=110))
        # 5 overage seats at 50 * 1.5 = 75 -> 375
        assert position.gross_overage == Decimal("375.00")

    def test_the_grace_is_not_taken_off_the_money_as_well(self):
        account = an_account(
            commitment=Commitment(
                seats=100, price_per_seat=Decimal("50"), term_value=Decimal("60000"),
                grace_seats=5,
            )
        )
        position = judge(account, a_usage(active_seats=110))
        assert position.overage_seats == 5
        assert position.gross_overage != Decimal("0.00")

    def test_the_grace_does_not_change_the_price_of_a_seat(self):
        with_grace = judge(
            an_account(
                commitment=Commitment(
                    seats=100, price_per_seat=Decimal("50"),
                    term_value=Decimal("60000"), grace_seats=5,
                )
            ),
            a_usage(active_seats=110),
        )
        without_grace = judge(
            an_account(
                commitment=Commitment(
                    seats=100, price_per_seat=Decimal("50"),
                    term_value=Decimal("60000"), grace_seats=0,
                )
            ),
            a_usage(active_seats=110),
        )
        assert with_grace.overage_seats == without_grace.overage_seats - 5
        assert with_grace.gross_overage < without_grace.gross_overage


class TestTheOverageRate:
    """The multiplier is a multiplier."""

    def test_the_overage_seat_costs_the_price_times_the_multiplier(self):
        position = judge(an_account(), a_usage(active_seats=110))
        # 10 seats at 50 * 1.5 = 75 -> 750
        assert position.gross_overage == Decimal("750.00")

    def test_the_overage_seat_does_not_cost_the_price_plus_the_multiplier(self):
        position = judge(an_account(), a_usage(active_seats=110))
        assert position.gross_overage != Decimal("1250.00")

    def test_a_multiplier_of_one_charges_the_committed_price(self):
        policy = a_policy(overage_multiplier=Decimal("1"))
        position = judge(an_account(), a_usage(active_seats=110), policy)
        assert position.gross_overage == Decimal("500.00")

    def test_the_rate_is_rounded_to_the_cent_before_it_is_multiplied(self):
        account = an_account(
            commitment=Commitment(
                seats=100, price_per_seat=Decimal("33.33"), term_value=Decimal("39996"),
            )
        )
        position = judge(account, a_usage(active_seats=110))
        # 33.33 * 1.5 = 49.995 -> 50.00
        assert position.lines[0].rate == Decimal("50.00")
        assert position.gross_overage == Decimal("500.00")


class TestTheBandedLicence:
    """A band is an absolute range on the licence."""

    def _banded(self, **kwargs) -> Account:
        return an_account(
            billing_basis=BillingBasis.BANDED,
            price_bands=(
                PriceBand(upto=100, price_per_seat=Decimal("40")),
                PriceBand(upto=200, price_per_seat=Decimal("60")),
                PriceBand(upto=400, price_per_seat=Decimal("90")),
            ),
            commitment=Commitment(
                seats=150, price_per_seat=Decimal("60"),
                term_value=Decimal("108000"), grace_seats=0,
            ),
            **kwargs,
        )

    def test_each_band_charges_the_seats_that_fall_inside_it(self):
        position = judge(self._banded(), a_usage(active_seats=252))
        # seats 151-200 are 50 at 60 = 3000, seats 201-252 are 52 at 90 = 4680
        assert position.gross_overage == Decimal("7680.00")

    def test_the_lines_are_numbered_against_the_licence(self):
        position = judge(self._banded(), a_usage(active_seats=252))
        assert position.lines[0].description == "seats 151-200"
        assert position.lines[1].description == "seats 201-252"

    def test_the_overage_does_not_charge_the_first_band(self):
        """The seats the customer already bought are not billed again."""
        position = judge(self._banded(), a_usage(active_seats=252))
        assert all(line.rate != Decimal("40") for line in position.lines)

    def test_a_seat_above_the_last_band_is_charged_at_the_last_band(self):
        account = self._banded()
        position = judge(account, a_usage(active_seats=420))
        assert position.gross_overage > Decimal("7680.00")

    def test_the_seats_in_the_overage_are_the_ones_above_the_commitment(self):
        position = judge(self._banded(), a_usage(active_seats=252))
        assert position.overage_seats == 102
        assert sum(line.seats for line in position.lines) == 102


class TestTheFlatLicence:
    """A flat licence has no overage."""

    def test_a_flat_licence_is_not_billed_for_seats(self):
        account = an_account(
            billing_basis=BillingBasis.FLAT,
            commitment=Commitment(
                seats=0, price_per_seat=Decimal("0"), term_value=Decimal("24000"),
            ),
        )
        position = judge(account, a_usage(active_seats=45))
        assert position.gross_overage == Decimal("0.00")
        assert position.payable == Decimal("0.00")
        assert position.action == "none"

    def test_the_flat_licence_says_why(self):
        account = an_account(
            billing_basis=BillingBasis.FLAT,
            commitment=Commitment(
                seats=0, price_per_seat=Decimal("0"), term_value=Decimal("24000"),
            ),
        )
        position = judge(account, a_usage(active_seats=45))
        assert any("flat licence" in reason for reason in position.reasons)

    def test_a_flat_licence_has_no_overage_lines(self):
        account = an_account(
            billing_basis=BillingBasis.FLAT,
            commitment=Commitment(
                seats=0, price_per_seat=Decimal("0"), term_value=Decimal("24000"),
            ),
        )
        position = judge(account, a_usage(active_seats=45))
        assert position.lines == ()


class TestTheChurnDiscount:
    """The churn at risk is the renewal, and only the churn the
    overage causes."""

    def test_the_churn_is_measured_against_the_renewal(self):
        """The renewal is valued at the seats the customer is now
        using, and the churn caused by a small overage is a small
        fraction of the churn the customer was going to suffer
        anyway."""
        account = an_account(churn_probability=Decimal("0.5"))
        position = judge(account, a_usage(active_seats=110))
        # the renewal is 60000 for the committed seats plus 10 more at
        # 50 for the year, the overage is 750 which is 1.25% of the
        # contract, and the churn caused is the square of that
        assert position.churn_discount == Decimal("5.16")

    def test_a_huge_overage_costs_more_than_the_overage(self):
        """A customer who has tripled their usage is worth much more
        at the renewal, and losing them costs more than the bill."""
        account = an_account(
            churn_probability=Decimal("1"),
            commitment=Commitment(
                seats=100, price_per_seat=Decimal("50"), term_value=Decimal("60000"),
            ),
        )
        position = judge(account, a_usage(active_seats=400))
        assert position.churn_discount > position.gross_overage
        assert position.net_value < 0
        assert position.action == "absorb"

    def test_a_tiny_overage_costs_almost_no_churn(self):
        account = an_account(
            churn_probability=Decimal("1"),
            commitment=Commitment(
                seats=100, price_per_seat=Decimal("50"), term_value=Decimal("60000"),
            ),
        )
        position = judge(account, a_usage(active_seats=101))
        assert position.churn_discount < position.gross_overage / 10

    def test_the_churn_is_not_measured_against_the_paid_term(self):
        """A twelve month term and an annual renewal are the same here,
        but the discount must not be the whole term at full
        probability."""
        account = an_account(churn_probability=Decimal("1"))
        position = judge(account, a_usage(active_seats=110))
        assert position.churn_discount != Decimal("60000.00")

    def test_a_tiny_overage_causes_less_churn_than_a_large_one(self):
        small = judge(
            an_account(churn_probability=Decimal("1")),
            a_usage(active_seats=101),
        )
        large = judge(
            an_account(churn_probability=Decimal("1")),
            a_usage(active_seats=200),
        )
        assert small.churn_discount < large.churn_discount

    def test_no_churn_probability_means_no_discount(self):
        position = judge(
            an_account(churn_probability=Decimal("0")),
            a_usage(active_seats=110),
        )
        assert position.churn_discount == Decimal("0.00")
        assert position.net_value == position.gross_overage

    def test_the_discount_multiplier_scales_the_discount(self):
        account = an_account(churn_probability=Decimal("1"))
        plain = judge(account, a_usage(active_seats=110))
        doubled = judge(
            account, a_usage(active_seats=110), a_policy(discount_multiplier=Decimal("2"))
        )
        assert doubled.churn_discount == plain.churn_discount * 2


class TestTheDecision:
    """What happens to the overage."""

    def test_an_overage_under_the_minimum_is_absorbed(self):
        position = judge(an_account(), a_usage(active_seats=101))
        assert position.action == "absorb"
        assert position.payable == Decimal("0.00")

    def test_an_overage_over_the_minimum_is_invoiced(self):
        position = judge(an_account(), a_usage(active_seats=110))
        assert position.action == "invoice"
        assert position.payable == Decimal("750.00")

    def test_an_overage_worth_less_than_the_churn_is_absorbed(self):
        """A contract small enough that the churn it risks outweighs
        the overage it caused."""
        account = an_account(
            churn_probability=Decimal("1"),
            commitment=Commitment(
                seats=100, price_per_seat=Decimal("50"), term_value=Decimal("1000"),
            ),
        )
        position = judge(account, a_usage(active_seats=110))
        assert position.net_value < 0
        assert position.action == "absorb"

    def test_an_overage_over_the_share_limit_is_renegotiated(self):
        account = an_account(
            commitment=Commitment(
                seats=100, price_per_seat=Decimal("50"), term_value=Decimal("1000"),
            )
        )
        position = judge(account, a_usage(active_seats=110))
        assert position.overage_share > Decimal("0.25")
        assert position.action == "renegotiate"
        assert position.payable == Decimal("0.00")

    def test_an_overage_over_the_dispute_threshold_is_escalated(self):
        account = an_account(
            commitment=Commitment(
                seats=100, price_per_seat=Decimal("500"), term_value=Decimal("600000"),
            )
        )
        position = judge(account, a_usage(active_seats=200))
        assert position.gross_overage >= Decimal("20000")
        assert position.action == "escalate"
        assert position.payable == position.gross_overage

    def test_a_low_confidence_count_is_verified_first(self):
        position = judge(
            an_account(), a_usage(active_seats=110, confidence=Decimal("0.5"))
        )
        assert position.action == "verify"
        assert position.payable == Decimal("0.00")

    def test_a_customer_under_the_commitment_is_not_billed(self):
        position = judge(an_account(), a_usage(active_seats=80))
        assert position.action == "none"
        assert position.payable == Decimal("0.00")

    def test_the_customer_is_never_billed_a_negative_amount(self):
        position = judge(an_account(), a_usage(active_seats=80))
        assert position.payable >= 0


class TestTheWindow:
    """A true-up outside the window is not revenue."""

    def test_a_true_up_inside_the_window_is_billed(self):
        position = judge(an_account(), a_usage(), WIDE, as_of="2026-12-31")
        assert position.within_window
        assert position.days_to_close == 30

    def test_a_true_up_outside_the_window_is_written_off(self):
        position = judge(an_account(), a_usage(), WIDE, as_of="2027-02-01")
        assert not position.within_window
        assert position.action == "write-off"
        assert position.payable == Decimal("0.00")

    def test_a_true_up_outside_the_window_is_still_priced(self):
        """The overage is worth knowing about even when it cannot be
        billed."""
        position = judge(an_account(), a_usage(), WIDE, as_of="2027-02-01")
        assert position.gross_overage == Decimal("750.00")

    def test_the_window_runs_from_the_end_of_the_period(self):
        position = judge(
            an_account(), a_usage(period_end="2026-12-01"), WIDE, as_of="2026-12-15"
        )
        assert position.days_to_close == 16

    def test_each_account_has_its_own_window(self):
        """Two accounts whose periods ended on different days have
        different windows."""
        early = judge(
            an_account(account_id="A-1"),
            a_usage(period_end="2026-12-01"),
            WIDE,
            as_of="2026-12-31",
        )
        late = judge(
            an_account(account_id="A-2"),
            a_usage(period_end="2026-12-31"),
            WIDE,
            as_of="2026-12-31",
        )
        assert early.days_to_close != late.days_to_close


class TestTheOverageShare:
    """The share of the contract the overage is."""

    def test_the_share_is_the_overage_over_the_term_value(self):
        account = an_account(
            commitment=Commitment(
                seats=100, price_per_seat=Decimal("50"), term_value=Decimal("60000"),
            )
        )
        assert overage_share(account, Decimal("15000")) == Decimal("0.25")

    def test_a_contract_with_no_value_has_no_share(self):
        account = an_account(
            commitment=Commitment(seats=100, price_per_seat=Decimal("50"))
        )
        assert overage_share(account, Decimal("15000")) == Decimal("0")


class TestThePortfolio:
    """The whole book."""

    def test_every_account_with_a_usage_gets_a_position(self):
        portfolio = judge_portfolio(
            [an_account(account_id="A-1"), an_account(account_id="A-2")],
            {"A-1": a_usage(), "A-2": a_usage()},
            WIDE,
        )
        assert len(portfolio.positions) == 2

    def test_an_account_with_no_usage_is_skipped(self):
        portfolio = judge_portfolio(
            [an_account(account_id="A-1"), an_account(account_id="A-2")],
            {"A-1": a_usage()},
            WIDE,
        )
        assert len(portfolio.positions) == 1

    def test_the_totals_add_up_to_the_gross(self):
        portfolio = judge_portfolio(
            [an_account(account_id="A-1"), an_account(account_id="A-2")],
            {"A-1": a_usage(active_seats=110), "A-2": a_usage(active_seats=101)},
            WIDE,
        )
        assert (
            portfolio.total_payable
            + portfolio.total_absorbed
            + portfolio.total_written_off
            == portfolio.total_gross
        )

    def test_a_written_off_overage_is_counted_as_not_billable(self):
        portfolio = judge_portfolio(
            [an_account(account_id="A-1")],
            {"A-1": a_usage()},
            WIDE,
            as_of="2027-02-01",
        )
        assert portfolio.total_written_off == Decimal("750.00")
        assert portfolio.total_payable == Decimal("0.00")

    def test_the_net_value_counts_only_what_is_billed(self):
        portfolio = judge_portfolio(
            [an_account(account_id="A-1")],
            {"A-1": a_usage()},
            WIDE,
            as_of="2027-02-01",
        )
        assert portfolio.total_net_value == Decimal("0.00")

    def test_the_churn_total_counts_only_what_is_billed(self):
        portfolio = judge_portfolio(
            [an_account(account_id="A-1", churn_probability=Decimal("0.5"))],
            {"A-1": a_usage()},
            WIDE,
        )
        assert portfolio.total_churn_discount > 0

    def test_an_absorbed_overage_costs_no_churn_in_the_total(self):
        portfolio = judge_portfolio(
            [an_account(account_id="A-1", churn_probability=Decimal("1"))],
            {"A-1": a_usage(active_seats=101)},
            WIDE,
        )
        assert portfolio.total_churn_discount == Decimal("0.00")

    def test_the_accounts_needing_a_decision_are_named(self):
        portfolio = judge_portfolio(
            [an_account(account_id="A-1", name="Bad Co")],
            {"A-1": a_usage(confidence=Decimal("0.5"))},
            WIDE,
        )
        assert any("Bad Co" in reason for reason in portfolio.reasons)


class TestTheModel:
    """The inputs hold still."""

    def test_a_negative_seat_count_is_refused(self):
        with pytest.raises(ValueError):
            an_account(commitment=Commitment(seats=-1))

    def test_a_negative_price_is_refused(self):
        with pytest.raises(ValueError):
            an_account(commitment=Commitment(price_per_seat=Decimal("-1")))

    def test_a_confidence_above_one_is_refused(self):
        with pytest.raises(ValueError):
            a_usage(confidence=Decimal("1.5"))

    def test_the_bands_must_be_in_order(self):
        with pytest.raises(ValueError):
            an_account(
                price_bands=(
                    PriceBand(upto=200, price_per_seat=Decimal("60")),
                    PriceBand(upto=100, price_per_seat=Decimal("40")),
                )
            )

    def test_a_multiplier_below_one_is_refused(self):
        with pytest.raises(ValueError):
            a_policy(overage_multiplier=Decimal("0.5"))

    def test_an_empty_account_id_is_refused(self):
        with pytest.raises(ValueError):
            an_account(account_id="  ")

    def test_a_churn_probability_above_one_is_refused(self):
        with pytest.raises(ValueError):
            an_account(churn_probability=Decimal("1.5"))
