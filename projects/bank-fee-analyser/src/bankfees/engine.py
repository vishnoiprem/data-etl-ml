"""The analysis: what the account cost, and what it would have cost.

Three things happen here:

- the statement is read: the balances are reconstructed, the turnover is
  counted and the tier is worked out
- the fees are charged against the terms, so what the account *would*
  have cost can be compared with what it *did* cost
- the alternatives are costed: the same activity on different terms,
  and the same account with the balance moved

The fee charging follows the bank's own rules, not a simplification.
A percentage fee has a floor and a cap, a monthly fee is charged once
per calendar month even when the statement covers two of them, and a
fee that does not apply in the account's tier is not charged at all.
"""

from __future__ import annotations

from datetime import date
from itertools import groupby

from .model import (
    AccountAnalysis,
    AccountTerms,
    Fee,
    FeeBasis,
    FeeCharge,
    StatementTransaction,
    TierBasis,
    TransactionKind,
)

#: How many days are in a year, for scaling a rate.
DAYS_IN_YEAR = 365

#: How many days are in a month, for working out how much of a month's
#: interest a statement covers.
DAYS_IN_MONTH = 30.4


def _months_in(period_start: date, period_end: date) -> int:
    """How many whole calendar months the period covers.

    A statement from 1 November to 31 December covers two monthly fees,
    even though it is sixty days and not two of thirty.
    """
    months = (period_end.year - period_start.year) * 12
    months += period_end.month - period_start.month
    if period_end.day >= period_start.day - 1:
        months += 1
    return max(months, 1)


def _charge_percentage(fee: Fee, base: float) -> float:
    """What a percentage fee comes to.

    The floor and the cap both apply. A fee that is a percentage of the
    turnover with a floor is a fee that cannot be smaller than the
    floor, and one with a cap cannot be larger than the cap.
    """
    amount = abs(base) * fee.rate
    if fee.floor:
        amount = max(amount, fee.floor)
    if fee.cap:
        amount = min(amount, fee.cap)
    return amount


def _tier_of(terms: AccountTerms, transaction_count: int, balance: float) -> int:
    """Which tier the account is in, given the terms and the use."""
    return terms.tier_for(transaction_count, balance)


def _fees_for_tier(terms: AccountTerms, tier: int) -> list[Fee]:
    """The fees that apply on an account in this tier."""
    return [fee for fee in terms.fees if fee.applies_in_tier(tier)]


def _charge_fees(
    terms: AccountTerms,
    transactions: list[StatementTransaction],
    tier: int,
    months: int,
    turnover: float,
    average_balance: float,
) -> list[FeeCharge]:
    """Charge the fees that apply.

    The fees that can apply are the ones in the account's tier. Each
    is charged the way its basis says: a monthly fee once per month, a
    per-transaction fee once per transaction, a percentage fee on the
    turnover, and a minimum balance fee when the balance went below the
    minimum.
    """
    charges: list[FeeCharge] = []

    for fee in _fees_for_tier(terms, tier):
        if fee.basis is FeeBasis.MONTHLY:
            charges.append(
                FeeCharge(name=fee.name, amount=fee.amount * months)
            )

        elif fee.basis is FeeBasis.PER_TRANSACTION:
            # Only the transactions that count as turnover attract the
            # fee. The bank's own charges and the interest it paid are
            # not turnover and are not charged for.
            chargeable = [t for t in transactions if t.kind.counts_as_turnover]
            charges.append(
                FeeCharge(
                    name=fee.name,
                    amount=fee.amount * len(chargeable),
                    transactions=chargeable,
                )
            )

        elif fee.basis is FeeBasis.PERCENTAGE:
            charges.append(
                FeeCharge(name=fee.name, amount=_charge_percentage(fee, turnover))
            )

        elif fee.basis is FeeBasis.MINIMUM_BALANCE:
            below = average_balance < terms.minimum_balance
            if below:
                charges.append(FeeCharge(name=fee.name, amount=fee.amount))

    if terms.minimum_balance and terms.below_minimum_fee:
        breaches = _minimum_breaches(transactions, terms.minimum_balance)
        if breaches:
            charges.append(
                FeeCharge(
                    name="below minimum balance",
                    amount=terms.below_minimum_fee * len(breaches),
                    transactions=[t for run in breaches for t in run],
                )
            )

    return charges


def _minimum_breaches(
    transactions: list[StatementTransaction], minimum: float
) -> list[list[StatementTransaction]]:
    """The runs of consecutive transactions that left the balance below
    the minimum.

    A bank charges for the breach, not for every transaction that
    happens while the balance is under the minimum. Twenty-seven
    transactions below the minimum is one breach that lasted a while,
    and the merchant pays for it once.

    A transaction that brings the balance back above the minimum ends
    the breach, and the next one starts a new one.
    """
    runs: list[list[StatementTransaction]] = []
    current: list[StatementTransaction] = []

    for transaction in transactions:
        balance = transaction.running_balance
        if balance is None:
            continue
        if balance < minimum:
            current.append(transaction)
        else:
            if current:
                runs.append(current)
                current = []
    if current:
        runs.append(current)

    return runs


def _average_balance(
    transactions: list[StatementTransaction],
    opening_balance: float,
    period_start: date,
    period_end: date,
) -> tuple[float, float, float]:
    """The average, lowest and closing balance over the period.

    Where the statement gives a running balance, that is what is used,
    because it is the bank's own figure. Where it does not, the
    balance is reconstructed from the opening balance and the
    transactions, and the average is taken over the days each balance
    was held.
    """
    if not transactions:
        return opening_balance, opening_balance, opening_balance

    has_balances = any(t.running_balance is not None for t in transactions)

    if has_balances:
        balances = [t.running_balance for t in transactions if t.running_balance is not None]
        # The opening balance counts too: the money was there on day
        # one, before the first transaction.
        balances = [opening_balance] + balances
        return sum(balances) / len(balances), min(balances), balances[-1]

    # Reconstruct the balance from the transactions, and weight each
    # balance by the number of days it was actually held.
    #
    # A balance is held from the day its transaction lands until the
    # day the next one lands, and the last balance is held until the
    # end of the period. Weighting by the days *since the first
    # transaction* instead would count the early days again for every
    # transaction and leave the whole tail of the period out of the
    # average entirely: a merchant whose money landed in the first
    # week of a quarter would be told their average balance was the
    # balance they held that week and nothing else.
    running = opening_balance
    balances: list[float] = [opening_balance]
    for transaction in transactions:
        running += transaction.amount
        balances.append(running)

    # The days each balance was held, worked out from the date the
    # next transaction lands.
    held: list[int] = []
    for index, transaction in enumerate(transactions):
        if index + 1 < len(transactions):
            days_held = (transactions[index + 1].posted_on - transaction.posted_on).days
        else:
            days_held = (period_end - transaction.posted_on).days
        held.append(max(days_held, 0))

    # The opening balance was held from the start of the period until
    # the first transaction landed.
    held.insert(0, max((transactions[0].posted_on - period_start).days, 0))

    weighted_balances = list(zip(balances, held))

    total_days = sum(days for _, days in weighted_balances)
    if total_days <= 0:
        # Everything landed on the same day, so there is nothing to
        # weight by. The plain average is the best that can be said.
        total_days = len(weighted_balances)
        weighted_balances = [(balance, 1) for balance, _ in weighted_balances]

    weighted = sum(balance * days for balance, days in weighted_balances) / total_days
    lowest = min(balance for balance, _ in weighted_balances)
    return weighted, lowest, running


def _turnover(transactions: list[StatementTransaction]) -> tuple[float, int]:
    """The turnover of the account, and how many transactions count.

    Turnover is the money that moved in and out, counting only the
    transactions that represent the business trading. A transfer
    between the merchant's own accounts is not turnover, and neither
    is a fee or the interest the bank paid.
    """
    turnover = 0.0
    count = 0
    for transaction in transactions:
        if not transaction.kind.counts_as_turnover:
            continue
        turnover += abs(transaction.amount)
        count += 1
    return turnover, count


def _interest_without_fees(
    terms: AccountTerms, average_balance: float, fees_paid: float, days: int
) -> float:
    """What the account would have earned with no fees at all.

    The fees are not a separate charge on top of a balance. They come
    out of the account. The money was in there, and then it was not,
    so a fee-free account held more money for longer -- and more money
    earns more interest.

    Reporting the interest that was actually paid as though it were the
    fee-free interest therefore understates it, and understates it by
    an amount that grows with the fees. It is worse than that when the
    balance sits near the tier threshold, because there the fees can
    change the **rate**, not just the amount.

    So the counterfactual is worked out rather than restated: the fees
    are added back to the balance the account held, and the interest is
    worked out again from that balance.

    The fees are added to the **average** balance rather than to each
    day's balance, because the tool does not know on which day each
    fee was taken. A monthly fee is charged as an amount times the
    number of months, and a percentage fee is charged on the turnover,
    and neither carries a date. The average balance is the one figure
    the tool can honestly work from.

    This is the conservative direction. A fee-free account holds at
    least as much as a fee-paying one, so the fee-free interest is at
    least the interest actually paid.
    """
    if fees_paid <= 0:
        return terms.interest_paid(average_balance, days)
    return terms.interest_paid(average_balance + fees_paid, days)


def analyse(
    transactions: list[StatementTransaction],
    terms: AccountTerms,
    opening_balance: float = 0.0,
    period_start: date | None = None,
    period_end: date | None = None,
    *,
    statement_interest_belongs_to_these_terms: bool = True,
) -> AccountAnalysis:
    """Work out what the account cost.

    The transactions are the statement. The terms are what the bank
    charges. What comes back is the cost, the tier the account was in,
    and the balance at which the account would break even.

    The interest on the statement was paid by the bank under the
    account's *own* terms, so it is the bank's own figure and it is
    used as it stands. When the same activity is being costed on
    *different* terms -- a better allowance, a better tier rate --
    that credit is no longer the interest those terms would pay, and
    the interest has to be worked out again from the new terms.
    Otherwise two accounts with different interest terms report the
    same interest, and the comparison between them is between the
    fees alone.
    """
    ordered = sorted(transactions, key=lambda t: t.posted_on)

    if period_start is None:
        period_start = ordered[0].posted_on if ordered else date.today()
    if period_end is None:
        period_end = ordered[-1].posted_on if ordered else period_start

    days = max((period_end - period_start).days, 1)
    months = _months_in(period_start, period_end)

    total_in = sum(t.amount for t in ordered if t.amount > 0)
    total_out = sum(-t.amount for t in ordered if t.amount < 0)
    turnover, tier_transactions = _turnover(ordered)

    average_balance, lowest, closing = _average_balance(
        ordered, opening_balance, period_start, period_end
    )

    tier = _tier_of(terms, tier_transactions, average_balance)

    charges = _charge_fees(
        terms, ordered, tier, months, turnover, average_balance
    )
    fees_paid = sum(charge.amount for charge in charges)

    if statement_interest_belongs_to_these_terms:
        interest = sum(
            t.amount for t in ordered if t.kind is TransactionKind.INTEREST
        )
        if not interest:
            interest = terms.interest_paid(average_balance, days)
    else:
        # The credit on the statement was paid under the old terms, so
        # it is the old terms' interest and not this one's. The new
        # interest is worked out from the balance the account would
        # have held and the rates of the new terms.
        interest = terms.interest_paid(average_balance, days)

    # What the account would have cost with no fees at all, so the
    # fees can be seen on their own.
    annualised = fees_paid * (DAYS_IN_YEAR / days) - interest * (DAYS_IN_YEAR / days)

    interest_without_fees = _interest_without_fees(terms, average_balance, fees_paid, days)

    transaction_count = len([t for t in ordered if t.kind.counts_as_turnover])
    cost_per_transaction = 0.0
    if transaction_count:
        cost_per_transaction = fees_paid / transaction_count

    analysis = AccountAnalysis(
        account_name=terms.account_name,
        period_start=period_start,
        period_end=period_end,
        days=days,
        transactions=ordered,
        fees=charges,
        total_in=total_in,
        total_out=total_out,
        interest_earned=interest,
        fees_paid=fees_paid,
        average_balance=average_balance,
        minimum_balance=lowest,
        closing_balance=closing,
        tier_transactions=tier_transactions,
        tier=tier,
        annualised_cost=annualised,
        cost_per_transaction=cost_per_transaction,
        interest_without_fees=interest_without_fees,
    )

    analysis.breakeven_balance = _breakeven_balance(terms, analysis)

    return analysis


def _breakeven_balance(
    terms: AccountTerms, analysis: AccountAnalysis
) -> float | None:
    """The balance at which the account costs nothing.

    The bank pays interest on the balance and charges fees. At some
    balance the two are equal, and above it the account pays for
    itself. Below that balance the merchant is paying to hold the
    money.

    The balance cannot simply be divided out, because both the rate
    that applies and the amount that earns it depend on the balance.
    The free allowance earns nothing, the balance between the
    allowance and the threshold earns the standard rate, and the
    balance above the threshold earns the tier rate, so the interest
    is the sum over three slices rather than one rate times one
    amount. The balance is searched for instead, and the answer is
    the one where the interest exactly covers the fees.

    There is no such balance when the account pays no interest at
    all, because then no balance makes the fees disappear.
    """
    fixed = sum(fee.amount for fee in analysis.fees)
    if fixed <= 0:
        return None

    period_fraction = analysis.days / DAYS_IN_YEAR
    if period_fraction <= 0:
        return None

    def interest_at(balance: float) -> float:
        # The interest is worked out slice by slice, the same way the
        # bank's own calculation works it out, so that the balance
        # found here is the balance at which the account really does
        # pay for itself.
        return terms.interest_paid(balance, analysis.days)

    def crossing_in(low: float, high: float) -> float | None:
        """The balance at which the interest exactly covers the fees.

        The interest grows with the balance and the fees do not, so
        the crossing point is found by bisection.
        """
        if interest_at(high) < fixed:
            return None
        if interest_at(low) >= fixed:
            return low
        for _ in range(200):
            middle = (low + high) / 2
            if interest_at(middle) < fixed:
                low = middle
            else:
                high = middle
        return high

    # The search starts above the free allowance, because a balance
    # below it earns nothing at all.
    allowance = terms.interest_free_allowance
    high = max(fixed * 100, allowance + 1.0)
    while interest_at(high) < fixed and high < 1e12:
        high *= 2

    if interest_at(high) < fixed:
        return None

    return crossing_in(allowance, high)


def cost_on_other_terms(
    transactions: list[StatementTransaction],
    terms: AccountTerms,
    opening_balance: float = 0.0,
    period_start: date | None = None,
    period_end: date | None = None,
) -> AccountAnalysis:
    """What the same activity would cost on these terms.

    The transactions are the same. Only the bank's terms change, which
    is what a merchant does when they move their account.

    The interest the bank paid on the statement was paid under the
    *old* terms, so it is worked out again here under the new ones.
    An account with a bigger free allowance and a better tier rate
    earns more interest than the one it came from, and a comparison
    that leaves the statement's interest credit in place shows the two
    accounts earning exactly the same, which is the one thing they do
    not do.
    """
    return analyse(
        transactions,
        terms,
        opening_balance,
        period_start,
        period_end,
        statement_interest_belongs_to_these_terms=False,
    )


def saving_from(
    current: AccountAnalysis, alternative: AccountAnalysis
) -> float:
    """How much a year the merchant saves by moving.

    A negative number means the alternative is worse, and the report
    says so rather than hiding it.
    """
    return current.net_annualised_cost - alternative.net_annualised_cost
