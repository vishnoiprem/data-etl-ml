"""The demo: a merchant paying more for banking than they think.

Run it with `make demo`.

The scenario is a small e-commerce business with a high-volume
current account that charges a monthly fee, a fee per transaction and
a percentage on card turnover, plus a rate of interest that only pays
on the balance above the allowance. They are also being offered a
premium account that charges more monthly but gives a better rate.

The reports:

1. what the account actually cost
2. where the money went, fee by fee
3. what the same activity would cost on the other terms
4. what the balance would have to be for the account to pay for itself
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from bankfees import (  # noqa: E402
    AccountTerms,
    Fee,
    FeeBasis,
    StatementTransaction,
    TierBasis,
    TransactionKind,
    analyse,
    cost_on_other_terms,
    render_alternatives,
    render_balance,
    render_fees,
    render_summary,
    saving_from,
)

PERIOD_START = date(2026, 9, 1)
PERIOD_END = date(2026, 11, 30)

#: The balance the account started the period with.
OPENING_BALANCE = 32_000.0

CURRENT_TERMS = AccountTerms(
    account_name="Business Current",
    fees=(
        Fee(
            name="account maintenance",
            basis=FeeBasis.MONTHLY,
            amount=45.00,
        ),
        Fee(
            name="per transaction",
            basis=FeeBasis.PER_TRANSACTION,
            amount=0.20,
        ),
        Fee(
            name="card turnover",
            basis=FeeBasis.PERCENTAGE,
            rate=0.008,
            floor=0.0,
            cap=350.00,
        ),
        Fee(
            name="below minimum balance",
            basis=FeeBasis.MINIMUM_BALANCE,
            amount=0.0,
        ),
    ),
    interest_rate=0.005,
    interest_free_allowance=5_000.0,
    tier_interest_rate=0.02,
    tier_interest_threshold=50_000.0,
    minimum_balance=2_500.0,
    below_minimum_fee=12.00,
    tier_transaction_threshold=400,
)

#: The account the bank is offering: more monthly, better rate, and
#: no charge for a transaction.
ALTERNATIVE_TERMS = AccountTerms(
    account_name="Business Premium",
    fees=(
        Fee(
            name="account maintenance",
            basis=FeeBasis.MONTHLY,
            amount=120.00,
        ),
        Fee(
            name="card turnover",
            basis=FeeBasis.PERCENTAGE,
            rate=0.006,
            floor=0.0,
            cap=250.00,
        ),
    ),
    interest_rate=0.005,
    interest_free_allowance=10_000.0,
    tier_interest_rate=0.035,
    tier_interest_threshold=50_000.0,
    minimum_balance=10_000.0,
    below_minimum_fee=0.0,
    tier_transaction_threshold=1_500,
)


def statement() -> list[StatementTransaction]:
    """Three months of a merchant's current account.

    The balance is given on every line, which is what a statement
    does. The money coming in and the money going out roughly balance
    each week, so the account sits in the range a business actually
    operates in rather than running away.

    Two large bills in the quarter take the balance below the minimum,
    which is what the below-minimum fee is for.
    """
    transactions: list[StatementTransaction] = []
    balance = OPENING_BALANCE

    def add(
        days_in: int,
        description: str,
        amount: float,
        kind: TransactionKind,
        counterparty: str = "",
    ) -> None:
        nonlocal balance
        balance += amount
        transactions.append(
            StatementTransaction(
                posted_on=PERIOD_START + timedelta(days=days_in),
                description=description,
                amount=amount,
                kind=kind,
                running_balance=round(balance, 2),
                counterparty=counterparty,
            )
        )

    # Thirteen weeks of trading.
    #
    # Each week the receipts come in, the standing payments go out, the
    # bill falls due if it is that week, and whatever is left over is
    # the closing payment. The week balances exactly, and the account
    # holds its balance instead of climbing or drifting.
    #
    # In a bill week the closing payment is smaller by the bill, so the
    # balance dips by the bill during the week and is back where it
    # started once the closing payment lands. The dip is what takes the
    # balance below the minimum.
    bills = {7: ("VAT PAYMENT", 66_000.00, "HMRC"),
             10: ("INSURANCE", 27_800.00, "Broker")}

    for week in range(13):
        day = 1 + week * 7
        receipts = 80_500.00
        standing = 19_400.00 + 16_600.00 + 6_250.00 + 3_100.00

        add(day, "CARD SETTLEMENT", 42_000.00, TransactionKind.DEPOSIT, "Card scheme")
        add(day + 1, "SUPPLIER PAYMENT", -19_400.00, TransactionKind.PAYMENT, "Supplier Ltd")
        add(day + 2, "SUPPLIER PAYMENT", -16_600.00, TransactionKind.PAYMENT, "Supplier Ltd")
        add(day + 3, "MARKETPLACE PAYOUT", -6_250.00, TransactionKind.PAYMENT, "Marketplace")
        add(day + 4, "INTERNATIONAL TRANSFER", -3_100.00, TransactionKind.TRANSFER, "Own account")
        add(day + 5, "CARD SETTLEMENT", 38_500.00, TransactionKind.DEPOSIT, "Card scheme")

        bill = 0.0
        if week in bills:
            name, bill, who = bills[week]
            # The bill is paid on the first day of the week, before
            # anything has arrived. A quarterly VAT bill is due on a
            # date the bank chooses, not a date the card money
            # happens to have landed, so the account has to already
            # have the money in it.
            #
            # The VAT is paid in two parts on consecutive days, with
            # nothing arriving in between, so the balance sits below
            # the minimum for a day and comes back the next. That is
            # one breach, and it is what the below-minimum fee is for.
            if name == "VAT PAYMENT":
                add(day, name, -(bill - 1_400.00), TransactionKind.PAYMENT, who)
                add(day + 1, name, -1_400.00, TransactionKind.PAYMENT, who)
            else:
                add(day, name, -bill, TransactionKind.PAYMENT, who)

        # The closing payment of the week is whatever is left once the
        # standing payments and the bill have gone out.
        add(
            day + 6,
            "SUPPLIER PAYMENT",
            -(receipts - standing - bill),
            TransactionKind.PAYMENT,
            "Supplier Ltd",
        )
    # The interest the bank paid, at the end of each month. It is
    # worked out from the balance actually held, so it does not have
    # to be kept in step with the rest of the statement by hand.
    for day in (30, 61, 91):
        held = _balance_on(transactions, day)
        earned = CURRENT_TERMS.interest_paid(held, 30)
        add(day, "CREDIT INTEREST", round(earned, 2), TransactionKind.INTEREST, "Bank")

    # A chargeback, which cost them a sale and is not turnover.
    add(45, "CHARGEBACK", -1_240.00, TransactionKind.CHARGEBACK, "Card scheme")

    # A bank charge, which is not turnover either.
    add(89, "ACCOUNT CHARGE", -45.00, TransactionKind.FEE, "Bank")

    return transactions


def _balance_on(transactions: list[StatementTransaction], day: int) -> float:
    """The balance the account held on a given day of the period."""
    target = PERIOD_START + timedelta(days=day)
    balance = OPENING_BALANCE
    for transaction in transactions:
        if transaction.posted_on > target:
            break
        balance += transaction.amount
    return balance


def main() -> None:
    transactions = statement()

    current = analyse(
        transactions,
        CURRENT_TERMS,
        opening_balance=OPENING_BALANCE,
        period_start=PERIOD_START,
        period_end=PERIOD_END,
    )

    alternative = cost_on_other_terms(
        transactions,
        ALTERNATIVE_TERMS,
        opening_balance=OPENING_BALANCE,
        period_start=PERIOD_START,
        period_end=PERIOD_END,
    )

    print(render_summary(current))
    print()
    print(render_fees(current))
    print()
    print(render_alternatives(current, alternative, saving_from(current, alternative)))
    print()
    print(render_balance(current))


if __name__ == "__main__":
    main()
