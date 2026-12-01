"""The model: what a transaction is, what a fee is, and what the terms say.

These pin down the rules that decide which fees apply and which tier
the account is in, because those are the rules the whole analysis hangs
on.
"""

from __future__ import annotations

from datetime import date

import pytest

from bankfees import (
    AccountTerms,
    Fee,
    FeeBasis,
    StatementTransaction,
    TierBasis,
    TransactionKind,
)


class TestTransactionKind:
    def test_a_deposit_is_a_credit(self):
        assert TransactionKind.DEPOSIT.is_credit

    def test_interest_is_a_credit(self):
        assert TransactionKind.INTEREST.is_credit

    def test_a_payment_is_not_a_credit(self):
        assert not TransactionKind.PAYMENT.is_credit

    def test_a_payment_counts_as_turnover(self):
        assert TransactionKind.PAYMENT.counts_as_turnover

    def test_a_transfer_is_not_turnover(self):
        """Money moving between the merchant's own accounts is not the
        business trading, and counting it puts the account in a tier it
        does not belong in."""
        assert not TransactionKind.TRANSFER.counts_as_turnover

    def test_a_fee_is_not_turnover(self):
        assert not TransactionKind.FEE.counts_as_turnover

    def test_interest_is_not_turnover(self):
        assert not TransactionKind.INTEREST.counts_as_turnover


class TestStatementTransaction:
    def test_a_positive_amount_is_a_credit(self):
        transaction = StatementTransaction(
            posted_on=date(2026, 9, 1),
            description="CARD SETTLEMENT",
            amount=100.0,
        )
        assert transaction.is_credit
        assert not transaction.is_debit

    def test_a_negative_amount_is_a_debit(self):
        transaction = StatementTransaction(
            posted_on=date(2026, 9, 1),
            description="SUPPLIER PAYMENT",
            amount=-100.0,
        )
        assert transaction.is_debit
        assert not transaction.is_credit


class TestFee:
    def test_a_fee_in_tier_zero_applies_in_every_tier(self):
        fee = Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=45.0, tier=0)
        assert fee.applies_in_tier(0)
        assert fee.applies_in_tier(1)
        assert fee.applies_in_tier(5)

    def test_a_fee_in_tier_one_does_not_apply_in_tier_zero(self):
        fee = Fee(name="premium", basis=FeeBasis.MONTHLY, amount=45.0, tier=1)
        assert not fee.applies_in_tier(0)
        assert fee.applies_in_tier(1)

    def test_a_monthly_fee_is_periodic(self):
        fee = Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=45.0)
        assert fee.basis.is_periodic

    def test_a_per_transaction_fee_is_not_periodic(self):
        fee = Fee(name="per item", basis=FeeBasis.PER_TRANSACTION, amount=0.2)
        assert not fee.basis.is_periodic

    def test_a_minimum_balance_fee_is_periodic(self):
        fee = Fee(name="below minimum", basis=FeeBasis.MINIMUM_BALANCE, amount=12.0)
        assert fee.basis.is_periodic


class TestTier:
    def test_a_small_account_is_in_tier_zero(self):
        terms = AccountTerms(tier_transaction_threshold=400)
        assert terms.tier_for(10, 0.0) == 0

    def test_a_busy_account_is_in_tier_one(self):
        terms = AccountTerms(tier_transaction_threshold=400)
        assert terms.tier_for(500, 0.0) == 1

    def test_a_large_balance_puts_the_account_in_tier_one(self):
        terms = AccountTerms(tier_interest_threshold=50_000.0)
        assert terms.tier_for(0, 60_000.0) == 1


class TestInterest:
    def test_no_interest_is_paid_below_the_allowance(self):
        terms = AccountTerms(interest_rate=0.02, interest_free_allowance=5_000.0)
        assert terms.interest_rate_for(4_000.0) == 0.0

    def test_the_standard_rate_applies_above_the_allowance(self):
        """The named rate is the effective rate, so it is a little
        under the standard rate.

        The standard rate is paid on the slice above the allowance,
        not on the whole balance, so 20,000 with a 5,000 allowance
        earns 15,000 of interest at 0.5% and nothing at all on the
        rest. Naming 0.5% for that balance would say the account
        earned 100.00 when it earned 75.00.
        """
        terms = AccountTerms(
            interest_rate=0.005,
            interest_free_allowance=5_000.0,
            tier_interest_rate=0.02,
            tier_interest_threshold=50_000.0,
        )
        assert terms.interest_rate_for(20_000.0) == pytest.approx(0.00375)

    def test_the_tier_rate_applies_above_the_threshold(self):
        """The named rate is the effective rate, and it is nowhere
        near the tier rate.

        Only the slice above 50,000 pays 2%. The slice below it pays
        0.5%, and the 5,000 allowance pays nothing. So a balance of
        60,000 earns 225.00 on the 45,000 above the allowance and
        200.00 on the 10,000 above the threshold, which is 425.00
        and an effective rate of 0.7083%.

        The old code named the tier rate here, which said the account
        earned 1,200.00 when it earned 425.00 -- nearly **three
        times** the interest the bank pays.
        """
        terms = AccountTerms(
            interest_rate=0.005,
            interest_free_allowance=5_000.0,
            tier_interest_rate=0.02,
            tier_interest_threshold=50_000.0,
        )
        assert terms.interest_rate_for(60_000.0) == pytest.approx(425.0 / 60_000.0)
        # And that is nowhere near the tier rate.
        assert terms.interest_rate_for(60_000.0) < terms.tier_rate() / 2

    def test_the_tier_rate_is_named_on_its_own(self):
        """The rate the top slice pays is a real thing to ask for, so
        it has a name of its own.

        It is not the rate the account as a whole is on, and nothing
        implies that it is.
        """
        terms = AccountTerms(
            interest_rate=0.005,
            interest_free_allowance=5_000.0,
            tier_interest_rate=0.02,
            tier_interest_threshold=50_000.0,
        )
        assert terms.tier_rate() == pytest.approx(0.02)

    def test_an_account_with_no_tier_rate_has_none(self):
        terms = AccountTerms(interest_rate=0.005)
        assert terms.tier_rate() is None

    def test_the_rate_named_is_the_rate_the_money_is_paid_at(self):
        """The named rate, applied to the balance, gives the interest
        the account really earns.

        This is the test that makes the overstatement unfixable
        without being noticed. Any rate that is not the effective one
        breaks it, whether it is the tier rate named for the whole
        balance or the standard rate named for a balance that includes
        the free allowance.
        """
        terms = AccountTerms(
            interest_rate=0.005,
            interest_free_allowance=5_000.0,
            tier_interest_rate=0.02,
            tier_interest_threshold=50_000.0,
        )
        for balance in (
            0.0, 1.0, 4_999.0, 5_000.0, 5_001.0, 20_000.0, 49_999.0,
            50_000.0, 50_001.0, 51_000.0, 60_000.0, 100_000.0,
        ):
            named = terms.interest_rate_for(balance)
            assert named * balance == pytest.approx(terms.interest_paid(balance, 365))

    def test_the_rate_named_never_overstates_the_interest(self):
        """The named rate applied to the balance is never more than
        the interest earned.

        The old code broke this by more than four times at a balance
        just over the tier threshold.
        """
        terms = AccountTerms(
            interest_rate=0.005,
            interest_free_allowance=5_000.0,
            tier_interest_rate=0.02,
            tier_interest_threshold=50_000.0,
        )
        for balance in (
            1.0, 5_000.0, 5_001.0, 20_000.0, 49_999.0, 50_000.0,
            50_001.0, 51_000.0, 60_000.0, 100_000.0,
        ):
            assert terms.interest_rate_for(balance) * balance <= (
                terms.interest_paid(balance, 365) + 1e-9
            )

    def test_the_rate_named_is_continuous_at_the_threshold(self):
        """A balance a pound above the threshold earns very nearly
        what a pound below earns.

        The old code jumped from 0.5% to 2% there, which is a jump in
        the named rate but not in the money.
        """
        terms = AccountTerms(
            interest_rate=0.005,
            interest_free_allowance=5_000.0,
            tier_interest_rate=0.02,
            tier_interest_threshold=50_000.0,
        )
        below = terms.interest_rate_for(49_999.0)
        above = terms.interest_rate_for(50_001.0)
        assert abs(above - below) < 0.0001

    def test_the_interest_is_scaled_by_the_days(self):
        terms = AccountTerms(interest_rate=0.365)
        # A rate of 36.5 per cent a year is a tenth of a per cent a
        # day, so thirty days of a ten thousand balance is three
        # hundred.
        assert terms.interest_paid(10_000.0, 30) == pytest.approx(300.0)

    def test_the_interest_for_a_year_is_the_whole_rate(self):
        terms = AccountTerms(interest_rate=0.05)
        assert terms.interest_paid(10_000.0, 365) == pytest.approx(500.0)

    def test_no_interest_is_paid_on_a_negative_balance(self):
        terms = AccountTerms(interest_rate=0.02)
        assert terms.interest_paid(-5_000.0, 90) == 0.0
