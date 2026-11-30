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
        terms = AccountTerms(
            interest_rate=0.005,
            interest_free_allowance=5_000.0,
            tier_interest_rate=0.02,
            tier_interest_threshold=50_000.0,
        )
        assert terms.interest_rate_for(20_000.0) == pytest.approx(0.005)

    def test_the_tier_rate_applies_above_the_threshold(self):
        terms = AccountTerms(
            interest_rate=0.005,
            interest_free_allowance=5_000.0,
            tier_interest_rate=0.02,
            tier_interest_threshold=50_000.0,
        )
        assert terms.interest_rate_for(60_000.0) == pytest.approx(0.02)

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
