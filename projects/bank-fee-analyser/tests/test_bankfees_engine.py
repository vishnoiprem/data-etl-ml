"""The engine: reading the statement and charging the fees.

The fees follow the bank's own rules. These tests pin down each rule,
because a fee charged wrongly is a number the merchant acts on.
"""

from __future__ import annotations

from datetime import date

import pytest

from bankfees import (
    AccountTerms,
    Fee,
    FeeBasis,
    StatementTransaction,
    TransactionKind,
    analyse,
    cost_on_other_terms,
    saving_from,
)

START = date(2026, 9, 1)
END = date(2026, 11, 30)


def tx(
    days_in: int,
    amount: float,
    kind: TransactionKind = TransactionKind.PAYMENT,
    balance: float | None = None,
    description: str = "PAYMENT",
) -> StatementTransaction:
    return StatementTransaction(
        posted_on=START + __import__("datetime").timedelta(days=days_in),
        description=description,
        amount=amount,
        kind=kind,
        running_balance=balance,
    )


def run(transactions, terms, opening=0.0):
    return analyse(
        transactions, terms, opening_balance=opening, period_start=START, period_end=END
    )


class TestTotals:
    def test_money_in_and_money_out_are_counted_separately(self):
        result = run(
            [
                tx(0, 1000.0, TransactionKind.DEPOSIT),
                tx(1, -400.0, TransactionKind.PAYMENT),
            ],
            AccountTerms(),
        )
        assert result.total_in == pytest.approx(1000.0)
        assert result.total_out == pytest.approx(400.0)

    def test_a_transfer_is_not_turnover(self):
        """Money moving between the merchant's own accounts is not the
        business trading, and counting it would put the account in a
        tier it does not belong in."""
        result = run(
            [
                tx(0, 1000.0, TransactionKind.DEPOSIT),
                tx(1, -1000.0, TransactionKind.TRANSFER),
            ],
            AccountTerms(),
        )
        assert result.tier_transactions == 1

    def test_a_chargeback_is_not_turnover(self):
        result = run(
            [
                tx(0, 1000.0, TransactionKind.DEPOSIT),
                tx(1, -240.0, TransactionKind.CHARGEBACK),
            ],
            AccountTerms(),
        )
        assert result.tier_transactions == 1

    def test_a_transfer_is_not_counted_against_the_turnover(self):
        result = run(
            [
                tx(0, 1000.0, TransactionKind.DEPOSIT),
                tx(1, -1000.0, TransactionKind.TRANSFER),
            ],
            AccountTerms(
                fees=(Fee(name="turnover", basis=FeeBasis.PERCENTAGE, rate=0.01),)
            ),
        )
        assert result.fees_paid == pytest.approx(10.0)


class TestMonthlyFee:
    def test_a_monthly_fee_is_charged_once_a_month(self):
        """A statement from 1 September to 30 November covers three
        monthly fees, even though it is ninety days and not three of
        thirty."""
        terms = AccountTerms(fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=45.0),))
        result = run([], terms)
        assert result.fees_paid == pytest.approx(135.0)

    def test_a_monthly_fee_is_charged_once_for_one_month(self):
        terms = AccountTerms(fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=45.0),))
        result = analyse([], terms, period_start=START, period_end=date(2026, 9, 30))
        assert result.fees_paid == pytest.approx(45.0)


class TestPerTransactionFee:
    def test_the_fee_is_charged_once_per_turnover_transaction(self):
        terms = AccountTerms(
            fees=(Fee(name="per transaction", basis=FeeBasis.PER_TRANSACTION, amount=0.20),)
        )
        result = run(
            [
                tx(0, 1000.0, TransactionKind.DEPOSIT),
                tx(1, -500.0, TransactionKind.PAYMENT),
                tx(2, -500.0, TransactionKind.PAYMENT),
            ],
            terms,
        )
        assert result.fees_paid == pytest.approx(0.60)

    def test_a_transfer_is_not_charged_for(self):
        terms = AccountTerms(
            fees=(Fee(name="per transaction", basis=FeeBasis.PER_TRANSACTION, amount=0.20),)
        )
        result = run(
            [
                tx(0, 1000.0, TransactionKind.DEPOSIT),
                tx(1, -500.0, TransactionKind.TRANSFER),
            ],
            terms,
        )
        assert result.fees_paid == pytest.approx(0.20)


class TestPercentageFee:
    def test_the_fee_is_a_percentage_of_the_turnover(self):
        terms = AccountTerms(
            fees=(Fee(name="card turnover", basis=FeeBasis.PERCENTAGE, rate=0.01),)
        )
        result = run(
            [
                tx(0, 1000.0, TransactionKind.DEPOSIT),
                tx(1, -1000.0, TransactionKind.PAYMENT),
            ],
            terms,
        )
        assert result.fees_paid == pytest.approx(20.0)

    def test_the_cap_applies(self):
        terms = AccountTerms(
            fees=(
                Fee(
                    name="card turnover",
                    basis=FeeBasis.PERCENTAGE,
                    rate=0.01,
                    cap=350.0,
                ),
            )
        )
        result = run(
            [
                tx(0, 50_000.0, TransactionKind.DEPOSIT),
                tx(1, -50_000.0, TransactionKind.PAYMENT),
            ],
            terms,
        )
        assert result.fees_paid == pytest.approx(350.0)

    def test_the_floor_applies(self):
        terms = AccountTerms(
            fees=(
                Fee(
                    name="card turnover",
                    basis=FeeBasis.PERCENTAGE,
                    rate=0.01,
                    floor=25.0,
                ),
            )
        )
        result = run(
            [
                tx(0, 100.0, TransactionKind.DEPOSIT),
                tx(1, -100.0, TransactionKind.PAYMENT),
            ],
            terms,
        )
        assert result.fees_paid == pytest.approx(25.0)

    def test_a_transfer_is_not_part_of_the_percentage_base(self):
        terms = AccountTerms(
            fees=(Fee(name="card turnover", basis=FeeBasis.PERCENTAGE, rate=0.01),)
        )
        result = run(
            [
                tx(0, 1000.0, TransactionKind.DEPOSIT),
                tx(1, -1000.0, TransactionKind.TRANSFER),
            ],
            terms,
        )
        assert result.fees_paid == pytest.approx(10.0)


class TestBelowMinimumBalanceFee:
    def test_the_fee_is_not_charged_when_the_balance_stays_above_the_minimum(self):
        terms = AccountTerms(
            minimum_balance=2_500.0,
            below_minimum_fee=12.0,
        )
        result = run(
            [
                tx(0, 1000.0, TransactionKind.DEPOSIT, balance=30_000.0),
                tx(1, -1000.0, TransactionKind.PAYMENT, balance=29_000.0),
            ],
            terms,
            opening=30_000.0,
        )
        assert result.fees_paid == pytest.approx(0.0)

    def test_the_fee_is_charged_once_for_a_breach(self):
        """A bank charges for the breach, not for every transaction
        that happens while the balance is under the minimum. Twenty
        transactions below the minimum is one breach that lasted a
        while, and the merchant pays for it once."""
        terms = AccountTerms(
            minimum_balance=2_500.0,
            below_minimum_fee=12.0,
        )
        result = run(
            [
                tx(0, 1000.0, TransactionKind.DEPOSIT, balance=2_000.0),
                tx(1, -100.0, TransactionKind.PAYMENT, balance=1_900.0),
                tx(2, -100.0, TransactionKind.PAYMENT, balance=1_800.0),
                tx(3, 5000.0, TransactionKind.DEPOSIT, balance=6_800.0),
            ],
            terms,
            opening=2_000.0,
        )
        assert result.fees_paid == pytest.approx(12.0)

    def test_a_second_breach_is_charged_again(self):
        terms = AccountTerms(
            minimum_balance=2_500.0,
            below_minimum_fee=12.0,
        )
        result = run(
            [
                tx(0, 1000.0, TransactionKind.DEPOSIT, balance=2_000.0),
                tx(1, 5000.0, TransactionKind.DEPOSIT, balance=7_000.0),
                tx(2, -100.0, TransactionKind.PAYMENT, balance=1_000.0),
            ],
            terms,
            opening=2_000.0,
        )
        assert result.fees_paid == pytest.approx(24.0)


class TestTiers:
    def test_a_fee_that_does_not_apply_in_the_tier_is_not_charged(self):
        terms = AccountTerms(
            fees=(
                Fee(name="standard", basis=FeeBasis.MONTHLY, amount=45.0, tier=0),
                Fee(name="premium", basis=FeeBasis.MONTHLY, amount=120.0, tier=1),
            ),
            tier_transaction_threshold=400,
        )
        result = run([tx(0, 100.0, TransactionKind.DEPOSIT)], terms)
        assert result.tier == 0
        assert result.fees_paid == pytest.approx(135.0)

    def test_the_higher_tier_fee_is_charged_when_the_account_is_in_it(self):
        terms = AccountTerms(
            fees=(
                Fee(name="standard", basis=FeeBasis.MONTHLY, amount=45.0, tier=0),
                Fee(name="premium", basis=FeeBasis.MONTHLY, amount=120.0, tier=1),
            ),
            tier_transaction_threshold=2,
        )
        result = run(
            [
                tx(0, 100.0, TransactionKind.DEPOSIT),
                tx(1, 100.0, TransactionKind.DEPOSIT),
            ],
            terms,
        )
        assert result.tier == 1
        # Three months of both fees: 45 + 120 a month.
        assert result.fees_paid == pytest.approx(495.0)


class TestBalances:
    def test_the_running_balance_on_the_statement_is_used(self):
        """Where the statement gives a balance, that is the bank's own
        figure and it is what is used."""
        result = run(
            [
                tx(0, 1000.0, TransactionKind.DEPOSIT, balance=31_000.0),
                tx(1, -1000.0, TransactionKind.PAYMENT, balance=30_000.0),
            ],
            AccountTerms(),
            opening=30_000.0,
        )
        assert result.closing_balance == pytest.approx(30_000.0)

    def test_the_stated_balance_is_used_even_when_it_does_not_add_up(self):
        """The stated balance is the bank's figure. Reconstructing it
        from the transaction amounts would give a different answer,
        and the bank's answer is the right one: a statement can carry
        a transfer from another account that the merchant never sees
        on this one."""
        result = run(
            [
                tx(0, 1000.0, TransactionKind.DEPOSIT, balance=75_000.0),
                tx(1, -1000.0, TransactionKind.PAYMENT, balance=74_000.0),
            ],
            AccountTerms(),
            opening=30_000.0,
        )
        assert result.closing_balance == pytest.approx(74_000.0)
        assert result.minimum_balance == pytest.approx(30_000.0)

    def test_the_balance_is_reconstructed_when_the_statement_gives_none(self):
        result = run(
            [
                tx(0, 1000.0, TransactionKind.DEPOSIT),
                tx(1, -400.0, TransactionKind.PAYMENT),
            ],
            AccountTerms(),
            opening=10_000.0,
        )
        assert result.closing_balance == pytest.approx(10_600.0)

    def test_the_lowest_balance_is_the_lowest_the_account_reached(self):
        result = run(
            [
                tx(0, 1000.0, TransactionKind.DEPOSIT, balance=31_000.0),
                tx(1, -5000.0, TransactionKind.PAYMENT, balance=26_000.0),
                tx(2, -1000.0, TransactionKind.PAYMENT, balance=25_000.0),
            ],
            AccountTerms(),
            opening=30_000.0,
        )
        assert result.minimum_balance == pytest.approx(25_000.0)

    def test_a_reconstructed_balance_is_weighted_by_the_days_it_was_held(self):
        # Where the statement gives no balance, the balance is
        # reconstructed, and each reconstructed balance counts for the
        # number of days it was held. A balance held for one day and a
        # balance held for thirty days are not the same balance.
        #
        # Here the account sits at 10,000 for a day, and at 20,000 for
        # the twenty-nine days after a 10,000 deposit lands on the
        # second day. The plain average of the two balances is
        # 15,000; the day-weighted average is much closer to 20,000,
        # because that is where the money actually was.
        result = run(
            [
                tx(1, 10_000.0, TransactionKind.DEPOSIT),
                tx(2, 0.0, TransactionKind.PAYMENT),
            ],
            AccountTerms(),
            opening=10_000.0,
        )
        # 10,000 held for one day, 20,000 held for the rest of the
        # period: the average is far above the plain mean.
        assert result.average_balance > 19_000.0
        assert result.average_balance < 20_000.0


class TestAnnualisation:
    def test_the_cost_is_scaled_to_a_year(self):
        """A quarter's costs scaled up are what the account costs a
        year, which is the number a merchant compares against the
        alternative."""
        terms = AccountTerms(fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=45.0),))
        result = run([], terms)
        assert result.fees_paid == pytest.approx(135.0)
        assert result.annualised_cost == pytest.approx(135.0 * 365 / 90)

    def test_the_net_cost_is_the_fees_less_the_interest(self):
        terms = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=45.0),),
            interest_rate=0.02,
        )
        result = run(
            [tx(0, 1000.0, TransactionKind.INTEREST, balance=10_000.0)],
            terms,
            opening=10_000.0,
        )
        assert result.net_cost == pytest.approx(result.fees_paid - result.interest_earned)

    def test_the_net_cost_a_year_is_the_net_cost_scaled_to_a_year(self):
        # The number a merchant compares an account against is the
        # annual one, and it has to be the net cost -- the fees less
        # the interest -- scaled up, not the fees scaled up. Scaling
        # the fees alone would leave the interest out of the
        # comparison entirely.
        terms = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=45.0),),
            interest_rate=0.02,
        )
        result = run(
            [tx(0, 1_000.0, TransactionKind.INTEREST, balance=10_000.0)],
            terms,
            opening=10_000.0,
        )
        assert result.net_annualised_cost == pytest.approx(
            result.net_cost * 365 / 90
        )
        assert result.net_annualised_cost != pytest.approx(
            result.fees_paid * 365 / 90
        )

    def test_the_account_that_pays_for_itself_has_a_negative_annual_cost(self):
        terms = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=1.0),),
            interest_rate=0.05,
        )
        result = run(
            [tx(0, 500.0, TransactionKind.INTEREST, balance=10_000.0)],
            terms,
            opening=10_000.0,
        )
        assert result.net_annualised_cost < 0


class TestTheInterestOnOtherTerms:
    """The interest on the statement belongs to the account that paid it.

    Two accounts with different free allowances and different tier
    rates do not earn the same interest. If the analysis carries the
    statement's own interest credit across to the alternative terms,
    the two accounts report the same interest and the comparison
    between them is a comparison of the fees alone.
    """

    def _statement_with_interest(self) -> list[StatementTransaction]:
        """A quarter of trading, with the interest the bank paid on it."""
        return [
            tx(0, 0.0, TransactionKind.DEPOSIT, balance=40_000.0),
            tx(1, -500.0, TransactionKind.PAYMENT, balance=39_500.0),
            tx(2, 40.0, TransactionKind.INTEREST, balance=39_540.0),
        ]

    def test_the_same_activity_on_different_terms_earns_different_interest(self):
        # The two accounts have different free allowances and
        # different tier rates, so the interest they pay is not the
        # same. The statement's own credit was paid under the first
        # account's terms and cannot be carried over to the second.
        current = AccountTerms(
            account_name="Current",
            interest_rate=0.005,
            interest_free_allowance=5_000.0,
            tier_interest_rate=0.02,
            tier_interest_threshold=50_000.0,
        )
        alternative = AccountTerms(
            account_name="Premium",
            interest_rate=0.005,
            interest_free_allowance=10_000.0,
            tier_interest_rate=0.035,
            tier_interest_threshold=50_000.0,
        )

        transactions = self._statement_with_interest()
        on_current = run(transactions, current, opening=40_000.0)
        on_alternative = cost_on_other_terms(
            transactions, alternative, opening_balance=40_000.0, period_start=START, period_end=END
        )

        assert on_alternative.interest_earned != on_current.interest_earned

    def test_the_interest_on_the_other_terms_is_the_one_those_terms_pay(self):
        # Not merely different: it is the interest the new terms would
        # pay on the balance the account held.
        current = AccountTerms(
            account_name="Current",
            interest_rate=0.005,
            interest_free_allowance=5_000.0,
            tier_interest_rate=0.02,
            tier_interest_threshold=50_000.0,
        )
        alternative = AccountTerms(
            account_name="Premium",
            interest_rate=0.005,
            interest_free_allowance=10_000.0,
            tier_interest_rate=0.035,
            tier_interest_threshold=50_000.0,
        )

        transactions = self._statement_with_interest()
        on_alternative = cost_on_other_terms(
            transactions, alternative, opening_balance=40_000.0, period_start=START, period_end=END
        )

        assert on_alternative.interest_earned == pytest.approx(
            alternative.interest_paid(on_alternative.average_balance, 90)
        )

    def test_the_interest_on_the_accounts_own_terms_is_the_banks_own_figure(self):
        # On the account the statement came from, the credit on the
        # statement is the bank's own figure and it is used as it
        # stands. That is the difference between reading a statement
        # and modelling an alternative.
        terms = AccountTerms(
            account_name="Current",
            interest_rate=0.005,
            interest_free_allowance=5_000.0,
            tier_interest_rate=0.02,
            tier_interest_threshold=50_000.0,
        )
        transactions = self._statement_with_interest()
        result = run(transactions, terms, opening=40_000.0)

        assert result.interest_earned == pytest.approx(40.0)

    def test_a_bigger_allowance_earns_less_interest_on_the_same_money(self):
        # The premium account pays more interest above its allowance,
        # but it has a bigger allowance, so on the balance this
        # merchant holds the premium account earns *less*. That is the
        # whole point of the comparison: the terms that look better
        # are not always the terms that pay better.
        current = AccountTerms(
            account_name="Current",
            interest_rate=0.005,
            interest_free_allowance=5_000.0,
            tier_interest_rate=0.02,
            tier_interest_threshold=50_000.0,
        )
        alternative = AccountTerms(
            account_name="Premium",
            interest_rate=0.005,
            interest_free_allowance=10_000.0,
            tier_interest_rate=0.035,
            tier_interest_threshold=50_000.0,
        )

        transactions = self._statement_with_interest()
        on_current = run(transactions, current, opening=40_000.0)
        on_alternative = cost_on_other_terms(
            transactions, alternative, opening_balance=40_000.0, period_start=START, period_end=END
        )

        assert on_alternative.interest_earned < on_current.interest_earned


class TestBreakevenBalance:
    def test_there_is_no_breakeven_when_the_account_pays_no_interest(self):
        terms = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=45.0),),
            interest_rate=0.0,
        )
        result = run([], terms)
        assert result.breakeven_balance is None

    def test_the_breakeven_is_the_balance_that_covers_the_fees(self):
        """At the breakeven balance the interest earned over the period
        is exactly the fees charged."""
        terms = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=45.0),),
            interest_rate=0.05,
        )
        result = run([], terms)
        assert result.breakeven_balance is not None
        interest = result.breakeven_balance * 0.05 * (90 / 365)
        assert interest == pytest.approx(result.fees_paid)

    def test_the_breakeven_account_is_the_one_that_pays_for_itself(self):
        """The account has to hold more than the breakeven balance for
        the interest to cover the fees."""
        terms = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=45.0),),
            interest_rate=0.05,
        )
        result = run([], terms)
        assert result.breakeven_balance is not None
        assert result.breakeven_balance > result.average_balance

    def test_the_breakeven_accounts_for_the_tier_interest_rate(self):
        """The rate that applies depends on the balance, so the
        breakeven cannot be worked out by dividing the fees by the
        standard rate.

        Above the threshold the balance earns the tier rate on the
        part above it, so it takes less of a balance to cover the
        fees than a division by the standard rate would suggest. The
        answer has to be found by searching for it.
        """
        terms = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=45.0),),
            interest_rate=0.005,
            interest_free_allowance=0.0,
            tier_interest_rate=0.05,
            tier_interest_threshold=50_000.0,
        )
        result = run([], terms)
        assert result.breakeven_balance is not None

        # The breakeven balance is above the threshold, so the tier
        # rate is the one that applies there.
        assert result.breakeven_balance > 50_000.0

        # At the breakeven balance the interest earned is exactly the
        # fees charged. The interest is the bank's own figure, worked
        # out slice by slice.
        assert terms.interest_paid(result.breakeven_balance, 90) == pytest.approx(
            result.fees_paid
        )

        # Dividing the fees out at the standard rate would give a
        # different, and wrong, balance.
        naive = result.fees_paid / (0.005 * (90 / 365))
        assert result.breakeven_balance < naive

    def test_the_interest_is_paid_on_the_slice_above_the_allowance(self):
        """The free allowance earns nothing, and the standard rate is
        paid on the balance above it."""
        terms = AccountTerms(
            interest_rate=0.005,
            interest_free_allowance=5_000.0,
            tier_interest_rate=0.02,
            tier_interest_threshold=50_000.0,
        )
        # 20,000 held: 15,000 above the allowance at the standard rate.
        assert terms.interest_paid(20_000.0, 365) == pytest.approx(75.0)

    def test_the_interest_above_the_threshold_is_paid_on_the_slice_only(self):
        """The tier rate is paid on the part of the balance above the
        threshold, and the standard rate on the part below it.

        A balance a pound above the threshold earns very nearly what
        it earned a pound below, rather than ten times as much. That
        continuity is what lets the breakeven be found by a search.
        """
        terms = AccountTerms(
            interest_rate=0.005,
            interest_free_allowance=5_000.0,
            tier_interest_rate=0.02,
            tier_interest_threshold=50_000.0,
        )
        below = terms.interest_paid(50_000.0, 365)
        above = terms.interest_paid(50_001.0, 365)
        assert above == pytest.approx(below + 0.02, rel=0.01)


class TestAlternatives:
    def test_the_same_activity_on_other_terms_costs_what_those_terms_say(self):
        transactions = [
            tx(0, 1000.0, TransactionKind.DEPOSIT),
            tx(1, -1000.0, TransactionKind.PAYMENT),
        ]
        cheap = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=10.0),)
        )
        dear = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=100.0),)
        )
        current = run(transactions, cheap)
        alternative = cost_on_other_terms(transactions, dear, period_start=START, period_end=END)
        assert alternative.fees_paid > current.fees_paid

    def test_moving_to_a_dearer_account_costs_more(self):
        transactions = [tx(0, 1000.0, TransactionKind.DEPOSIT)]
        cheap = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=10.0),)
        )
        dear = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=100.0),)
        )
        current = run(transactions, cheap)
        alternative = cost_on_other_terms(transactions, dear, period_start=START, period_end=END)
        assert saving_from(current, alternative) < 0

    def test_moving_to_a_cheaper_account_saves_money(self):
        transactions = [tx(0, 1000.0, TransactionKind.DEPOSIT)]
        cheap = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=10.0),)
        )
        dear = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=100.0),)
        )
        current = run(transactions, dear)
        alternative = cost_on_other_terms(transactions, cheap, period_start=START, period_end=END)
        assert saving_from(current, alternative) > 0


class TestEffectiveRate:
    def test_the_effective_rate_is_the_cost_as_a_share_of_the_balance(self):
        """This is the number that lets a merchant compare two accounts
        that are structured differently."""
        terms = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=45.0),),
            interest_rate=0.0,
        )
        result = run(
            [tx(0, 0.0, TransactionKind.DEPOSIT, balance=10_000.0)],
            terms,
            opening=10_000.0,
        )
        assert result.effective_rate == pytest.approx(
            result.net_annualised_cost / result.average_balance
        )

    def test_the_effective_rate_is_zero_when_there_is_no_balance(self):
        result = run([], AccountTerms())
        assert result.effective_rate == 0.0


class TestTheFeeFreeInterest:
    """What the account would have earned with no fees at all.

    The fees are not a separate charge on top of a balance. They come
    out of the account. The money was in there, and then it was not,
    so a fee-free account held more money for longer and earned more
    interest.

    Reporting the interest that was actually paid as though it were
    the fee-free interest therefore understates it, and understates it
    by an amount that grows with the fees.
    """

    def test_it_is_not_the_interest_that_was_actually_paid(self):
        """The figure the report gives for a fee-free account has to
        be worked out, not restated.

        The old code put the interest actually paid in the "without the
        fees" section, which is a different claim: the account that
        paid no fees would have held more money and earned more.
        """
        terms = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=45.0),),
            interest_rate=0.05,
            interest_free_allowance=0.0,
        )
        result = run(
            [tx(0, 0.0, TransactionKind.DEPOSIT, balance=20_000.0)],
            terms,
            opening=20_000.0,
        )
        assert result.fees_paid > 0
        assert result.interest_without_fees != pytest.approx(result.interest_earned)
        assert result.interest_without_fees > result.interest_earned

    def test_it_is_the_interest_on_the_balance_with_the_fees_left_in(self):
        """The fees are added back to the balance the account held, and
        the interest is worked out again from that balance."""
        terms = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=45.0),),
            interest_rate=0.05,
            interest_free_allowance=0.0,
        )
        result = run(
            [tx(0, 0.0, TransactionKind.DEPOSIT, balance=20_000.0)],
            terms,
            opening=20_000.0,
        )
        expected = terms.interest_paid(
            result.average_balance + result.fees_paid, result.days
        )
        assert result.interest_without_fees == pytest.approx(expected)

    def test_it_is_never_less_than_the_interest_that_was_paid(self):
        """The correction is in the conservative direction.

        A fee-free account holds at least as much as a fee-paying one,
        so the fee-free interest is at least the interest actually
        paid. A figure that came out lower would mean the tool had
        worked the counterfactual backwards.
        """
        terms = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=45.0),),
            interest_rate=0.05,
            interest_free_allowance=0.0,
        )
        result = run(
            [tx(0, 0.0, TransactionKind.DEPOSIT, balance=20_000.0)],
            terms,
            opening=20_000.0,
        )
        assert result.interest_without_fees >= result.interest_earned

    def test_it_picks_up_the_rate_change_near_the_threshold(self):
        """The gap is bigger than a balance change when the balance
        sits near the tier threshold, because there the fees change
        the **rate** and not just the amount.

        A balance of 50,100 pays 2% on the slice above 50,000. The
        fees take it below the threshold, so the fee-free balance
        pays the tier rate and the fee-paying one does not.
        """
        terms = AccountTerms(
            fees=(Fee(name="maintenance", basis=FeeBasis.MONTHLY, amount=500.0),),
            interest_rate=0.005,
            interest_free_allowance=0.0,
            tier_interest_rate=0.05,
            tier_interest_threshold=50_000.0,
        )
        result = run(
            [tx(0, 0.0, TransactionKind.DEPOSIT, balance=50_100.0)],
            terms,
            opening=50_100.0,
        )
        assert result.fees_paid >= 100.0
        # The fee-free balance is above the threshold...
        assert result.average_balance + result.fees_paid > 50_000.0
        # ...and so it earns the tier rate on part of the money, which
        # is more than the interest actually paid.
        assert result.interest_without_fees > result.interest_earned

    def test_an_account_with_no_fees_earns_the_same_either_way(self):
        """With nothing charged, the two figures are the same number.

        There is no counterfactual to make when there were no fees.
        """
        terms = AccountTerms(interest_rate=0.05)
        result = run(
            [tx(0, 0.0, TransactionKind.DEPOSIT, balance=20_000.0)],
            terms,
            opening=20_000.0,
        )
        assert result.fees_paid == 0.0
        assert result.interest_without_fees == pytest.approx(result.interest_earned)
