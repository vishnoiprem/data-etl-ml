"""What a bank statement says, and what it costs.

The statement is a list of transactions and a list of fees. The
analyser turns those into the number a merchant actually cares about:
what the account costs them a year, and what it would cost them if
they did something different.

The pieces:

- `StatementTransaction`: one line on the statement, with a running
  balance where the statement gives one
- `Fee`: a periodic or per-transaction charge, with the tier it sits in
- `AccountTerms`: the fees, the interest rates and the balances that
  decide which tier the account is in
- `AccountAnalysis`: what the account cost, and what it would have cost
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum

#: How many days are in a year, for turning a rate into an amount.
DAYS_IN_YEAR = 365


class TransactionKind(str, Enum):
    """What kind of movement a transaction is.

    The kind decides whether it counts towards turnover, and whether it
    should have attracted a fee.
    """

    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    PAYMENT = "payment"
    TRANSFER = "transfer"
    FEE = "fee"
    INTEREST = "interest"
    CHARGEBACK = "chargeback"

    @property
    def is_credit(self) -> bool:
        """Whether this kind of movement brings money in."""
        return self in (TransactionKind.DEPOSIT, TransactionKind.INTEREST)

    @property
    def counts_as_turnover(self) -> bool:
        """Whether this kind of movement counts towards the turnover that
        decides which fee tier the account is in.

        A transfer between the merchant's own accounts is money moving
        inside the business, not the business trading. Counting it
        would put the account in a tier it does not belong in, and the
        analysis would then be about the wrong fee.
        """
        # A chargeback is a reversal of a sale the merchant already
        # made, not new trade. Counting it would put the account in a
        # tier it does not belong in and charge a per-transaction fee
        # on money that came back.
        return self not in (TransactionKind.TRANSFER, TransactionKind.FEE,
                            TransactionKind.INTEREST, TransactionKind.CHARGEBACK)


class FeeBasis(str, Enum):
    """How a fee is charged."""

    MONTHLY = "monthly"
    PER_TRANSACTION = "per_transaction"
    PERCENTAGE = "percentage"
    MINIMUM_BALANCE = "minimum_balance"

    @property
    def is_periodic(self) -> bool:
        """Whether this fee is charged on a schedule rather than per
        transaction."""
        return self is FeeBasis.MONTHLY or self is FeeBasis.MINIMUM_BALANCE


class TierBasis(str, Enum):
    """What decides which tier an account is in."""

    TRANSACTION_VOLUME = "transaction_volume"
    BALANCE = "balance"


@dataclass(frozen=True)
class StatementTransaction:
    """One line on the statement."""

    posted_on: date
    description: str
    amount: float
    #: The amount is negative for money leaving the account and
    #: positive for money arriving.
    kind: TransactionKind = TransactionKind.PAYMENT
    #: The balance after this transaction, where the statement gives one.
    running_balance: float | None = None
    #: The account the money went to or came from.
    counterparty: str = ""

    @property
    def is_credit(self) -> bool:
        return self.amount > 0

    @property
    def is_debit(self) -> bool:
        return self.amount < 0


@dataclass(frozen=True)
class Fee:
    """One charge, and the rule that produces it."""

    name: str
    basis: FeeBasis
    #: The fixed amount of the fee. A percentage fee has none, and
    #: this is zero.
    amount: float = 0.0
    #: The fee only applies when the account is in this tier.
    tier: int = 0
    #: How the tier is worked out.
    tier_basis: TierBasis = TierBasis.TRANSACTION_VOLUME
    #: The transaction count or balance the tier starts at.
    tier_threshold: float = 0.0
    #: The percentage this fee is of the amount it applies to, for a
    #: percentage fee.
    rate: float = 0.0
    #: The smallest this fee can be, for a percentage fee.
    floor: float = 0.0
    #: The largest this fee can be, for a percentage fee.
    cap: float = 0.0

    def applies_in_tier(self, tier: int) -> bool:
        """Whether this fee is charged on an account in this tier."""
        return tier >= self.tier


@dataclass(frozen=True)
class AccountTerms:
    """The bank's terms: the fees, the interest and the tiers."""

    account_name: str = ""
    #: The fees that could apply.
    fees: tuple[Fee, ...] = ()
    #: The interest paid on the balance, as a rate over the year.
    interest_rate: float = 0.0
    #: The balance below which no interest is paid.
    interest_free_allowance: float = 0.0
    #: The interest paid above the allowance, as a rate over the year.
    tier_interest_rate: float = 0.0
    #: The balance above which the higher rate applies.
    tier_interest_threshold: float = 0.0
    #: The lowest balance the account will not go below without a fee.
    minimum_balance: float = 0.0
    #: The fee for going below the minimum balance.
    below_minimum_fee: float = 0.0
    #: How much of the statement's transactions count towards the tier.
    tier_transaction_threshold: float = 0.0

    def tier_for(self, transaction_count: int, balance: float) -> int:
        """Which tier this account is in.

        The tiers are numbered from zero. A fee with tier zero applies
        in every tier, a fee with tier one applies from the second tier
        upwards, and so on.
        """
        if self.tier_interest_threshold and balance >= self.tier_interest_threshold:
            return 1
        if self.tier_transaction_threshold and transaction_count >= self.tier_transaction_threshold:
            return 1
        return 0

    def tier_rate(self) -> float | None:
        """The rate the top slice of the balance pays.

        This is the rate that applies above the tier threshold, and it
        is named on its own because a merchant asks exactly this
        question: *what does the extra money above the threshold pay?*

        It says nothing about the rest of the balance. The slice
        between the allowance and the threshold pays the standard
        rate, and the slice below the allowance pays nothing at all,
        so this rate is not the rate the account as a whole is on.
        `interest_rate_for` is that rate.
        """
        if not self.tier_interest_threshold:
            return None
        return self.tier_interest_rate

    def interest_rate_for(self, balance: float) -> float:
        """The rate this balance actually earns.

        This is the **effective** rate: the rate that, applied to the
        whole balance, gives the interest the account really earns. It
        is the only rate that can be multiplied by a balance and come
        out right.

        An account earns its interest slice by slice. The allowance
        earns nothing, the slice between the allowance and the tier
        threshold earns the standard rate, and only the slice above
        the threshold earns the tier rate. Naming one rate for the
        whole balance and calling it the rate the account is on
        overstates the interest badly:

        ============  ==========  ===========  ==========
        balance       named rate  interest     interest
                     applied     earned        if the rate
                     to it       actually      were applied
                                paid          to all of it
        ============  ==========  ===========  ==========
             5,001      0.50%         0.01        25.00
            20,000      0.50%        75.00       100.00
            50,001      2.00%       225.02     1,000.02
        ============  ==========  ===========  ==========

        At a balance just over the threshold the named rate is more
        than **four times** what the bank pays, because the whole
        balance is priced at the rate that only the top slice earns.
        That is the number a merchant would take and multiply, so it
        has to be the number that is right.

        The effective rate is continuous. A balance a pound above the
        threshold earns very nearly what it earned a pound below,
        because the only slice that changed is the top one.
        """
        if balance <= 0:
            return 0.0
        return self.interest_paid(balance, DAYS_IN_YEAR) / balance

    def interest_paid(self, balance: float, days: int) -> float:
        """The interest earned on a balance over a number of days.

        The rate is a rate over the year, so it is scaled by the number
        of days and the year is taken to be 365.

        The rates apply to slices of the balance, not to the balance as
        a whole. The free allowance earns nothing, the balance between
        the allowance and the tier threshold earns the standard rate,
        and the balance above the threshold earns the tier rate. A
        merchant with 20,000 above a 5,000 allowance and a 50,000
        threshold earns the standard rate on 15,000 and nothing on
        the rest.

        Working it out slice by slice rather than picking one rate
        for the whole balance is what keeps the interest continuous.
        A balance a pound above the threshold earns very nearly what
        it earned a pound below, instead of ten times as much.
        """
        if balance <= 0:
            return 0.0

        year_fraction = days / DAYS_IN_YEAR
        interest = 0.0

        # The slice above the free allowance that earns the standard
        # rate, up to the tier threshold.
        standard_slice = balance - self.interest_free_allowance
        if self.tier_interest_threshold and balance > self.tier_interest_threshold:
            standard_slice = self.tier_interest_threshold - self.interest_free_allowance

        if standard_slice > 0:
            interest += standard_slice * self.interest_rate

        # The slice above the tier threshold that earns the tier rate.
        if self.tier_interest_threshold and balance > self.tier_interest_threshold:
            interest += (balance - self.tier_interest_threshold) * self.tier_interest_rate

        return interest * year_fraction


@dataclass
class FeeCharge:
    """One fee that was actually charged."""

    name: str
    amount: float
    #: The transactions the fee was charged on, where it was charged on
    #: any.
    transactions: list[StatementTransaction] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.transactions)


@dataclass
class AccountAnalysis:
    """What the account cost, and what it would have cost."""

    account_name: str
    period_start: date
    period_end: date
    days: int

    transactions: list[StatementTransaction]
    fees: list[FeeCharge]

    #: The money that came in.
    total_in: float
    #: The money that went out.
    total_out: float
    #: The interest the bank paid.
    interest_earned: float
    #: The fees the bank charged.
    fees_paid: float
    #: The average balance over the period.
    average_balance: float
    #: The lowest balance reached.
    minimum_balance: float
    #: The closing balance.
    closing_balance: float
    #: The transactions that count towards the tier.
    tier_transactions: int
    #: Which tier the account was in.
    tier: int

    #: The cost of the account over the year, at this level of use.
    annualised_cost: float
    #: The cost per transaction.
    cost_per_transaction: float
    #: The balance at which the account breaks even.
    breakeven_balance: float | None = None
    #: The interest the account would have earned with no fees at all.
    #:
    #: The fees were taken out of the account, so a fee-free account
    #: held more money for longer, and more money earns more interest.
    #: This is that interest, worked out again from the balance the
    #: money would have stayed in. It is never less than the interest
    #: actually paid.
    interest_without_fees: float = 0.0

    @property
    def net_cost(self) -> float:
        """What the account cost over the period, net of interest."""
        return self.fees_paid - self.interest_earned

    @property
    def net_annualised_cost(self) -> float:
        """The net cost scaled to a year."""
        if self.days <= 0:
            return 0.0
        return self.net_cost * (365.0 / self.days)

    @property
    def effective_rate(self) -> float:
        """The cost of the account as a rate on the average balance.

        This is the number that lets a merchant compare two accounts
        that are structured differently: one charges a flat monthly fee
        and the other charges interest on a balance. The rate says what
        the first costs as a percentage of the second.
        """
        if self.average_balance <= 0:
            return 0.0
        return self.net_annualised_cost / self.average_balance
