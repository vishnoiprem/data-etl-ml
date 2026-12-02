"""Run the AML monitor over a handful of accounts.

Each scenario is a different typology: the ordinary account, the
structurer, the pass-through, the account that woke up after two
years of silence, the cash-heavy business, and the one that touched a
sanctioned jurisdiction.
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from aml_transaction_monitor import (  # noqa: E402
    BehaviourProfile,
    Channel,
    Policy,
    Transaction,
    TransactionType,
    monitor,
    render,
    render_queue,
    render_summary,
)


BASE = date(2026, 3, 31)


def _txn(
    txn_id: str,
    customer_id: str,
    days_ago: int,
    amount: float,
    txn_type: TransactionType,
    channel: Channel,
    **kwargs,
) -> Transaction:
    return Transaction(
        transaction_id=txn_id,
        customer_id=customer_id,
        date=BASE - timedelta(days=days_ago),
        amount=amount,
        txn_type=txn_type,
        channel=channel,
        **kwargs,
    )


def ordinary_account() -> tuple[str, list[Transaction], BehaviourProfile]:
    """A salary account that does exactly what it says."""
    customer_id = "AML-001"
    transactions = [
        _txn(f"T{idx:03d}", customer_id, idx * 4, 2_450.0,
             TransactionType.TRANSFER_IN, Channel.TRANSFER,
             counterparty="Northwind Payroll", counterparty_country="GB")
        for idx in range(1, 13)
    ]
    transactions += [
        _txn(f"R{idx:03d}", customer_id, idx * 4 + 1, 1_180.0,
             TransactionType.CARD_PAYMENT, Channel.CARD,
             counterparty="Various merchants", counterparty_country="GB")
        for idx in range(1, 13)
    ]
    profile = BehaviourProfile(
        customer_id=customer_id,
        expected_monthly_transactions=8,
        expected_monthly_volume=6_000,
        average_cash_ratio=0.0,
        months_active=36,
        usual_counterparty_countries=("GB",),
    )
    return customer_id, transactions, profile


def structurer() -> tuple[str, list[Transaction], BehaviourProfile]:
    """Nine cash deposits just under the reporting threshold."""
    customer_id = "AML-002"
    transactions = [
        _txn(f"S{idx:03d}", customer_id, 20 - idx, 9_400.0,
             TransactionType.CASH_DEPOSIT, Channel.CASH,
             counterparty="Cash deposit", counterparty_country="GB")
        for idx in range(1, 10)
    ]
    transactions += [
        _txn(f"SB{idx:03d}", customer_id, 60 - idx * 5, 1_200.0,
             TransactionType.CARD_PAYMENT, Channel.CARD,
             counterparty="Various merchants", counterparty_country="GB")
        for idx in range(1, 8)
    ]
    profile = BehaviourProfile(
        customer_id=customer_id,
        expected_monthly_transactions=6,
        expected_monthly_volume=4_000,
        average_cash_ratio=0.15,
        months_active=24,
        usual_counterparty_countries=("GB",),
    )
    return customer_id, transactions, profile


def pass_through() -> tuple[str, list[Transaction], BehaviourProfile]:
    """Money in from many places and straight back out again.

    A funnel account is the middle of a laundering chain: money from
    many senders arrives, and it goes to one place. This is both
    typologies at once, which is what a real one looks like.
    """
    customer_id = "AML-003"
    transactions = []
    for idx in range(1, 11):
        transactions.append(
            _txn(f"P{idx:03d}", customer_id, 40 - idx * 2, 18_000.0,
                 TransactionType.TRANSFER_IN, Channel.TRANSFER,
                 counterparty=f"Remitter {idx:02d}", counterparty_country="GB")
        )
        transactions.append(
            _txn(f"O{idx:03d}", customer_id, 40 - idx * 2 + 1, 17_600.0,
                 TransactionType.TRANSFER_OUT, Channel.WIRE,
                 counterparty="Forward Trading SA", counterparty_country="AE")
        )
    profile = BehaviourProfile(
        customer_id=customer_id,
        expected_monthly_transactions=4,
        expected_monthly_volume=20_000,
        average_cash_ratio=0.0,
        months_active=18,
        usual_counterparty_countries=("GB",),
    )
    return customer_id, transactions, profile


def dormant_account() -> tuple[str, list[Transaction], BehaviourProfile]:
    """Quiet for two years, then a burst."""
    customer_id = "AML-004"
    transactions = [
        _txn(f"D{idx:03d}", customer_id, 60 - idx * 2, 4_000.0,
             TransactionType.TRANSFER_IN, Channel.TRANSFER,
             counterparty="Northwind Payroll", counterparty_country="GB")
        for idx in range(1, 13)
    ]
    transactions += [
        _txn(f"DB{idx:03d}", customer_id, idx, 26_000.0,
             TransactionType.TRANSFER_IN, Channel.TRANSFER,
             counterparty="Unknown Beneficiary", counterparty_country="GB")
        for idx in range(1, 6)
    ]
    profile = BehaviourProfile(
        customer_id=customer_id,
        expected_monthly_transactions=2,
        expected_monthly_volume=4_000,
        average_cash_ratio=0.0,
        months_active=60,
        last_activity_months_ago=24,
        usual_counterparty_countries=("GB",),
    )
    return customer_id, transactions, profile


def cash_business() -> tuple[str, list[Transaction], BehaviourProfile]:
    """A cafe whose takings are mostly cash."""
    customer_id = "AML-005"
    # The takings are an ordinary business amount, well below the
    # band that counts as "just under the threshold". A cafe that
    # banks 5,000 a day is a cafe. One that banks 9,900 a day, five
    # days running, is something else.
    transactions = [
        _txn(f"C{idx:03d}", customer_id, 45 - idx * 2, 5_400.0,
             TransactionType.CASH_DEPOSIT, Channel.CASH,
             counterparty="Cash deposit", counterparty_country="GB")
        for idx in range(1, 14)
    ]
    transactions += [
        _txn(f"CO{idx:03d}", customer_id, 44 - idx * 2, 1_800.0,
             TransactionType.TRANSFER_OUT, Channel.TRANSFER,
             counterparty="Metro Foods Wholesale", counterparty_country="GB")
        for idx in range(1, 14)
    ]
    profile = BehaviourProfile(
        customer_id=customer_id,
        expected_monthly_transactions=14,
        expected_monthly_volume=30_000,
        average_cash_ratio=0.35,
        months_active=30,
        usual_counterparty_countries=("GB",),
    )
    return customer_id, transactions, profile


def sanctioned_touch() -> tuple[str, list[Transaction], BehaviourProfile]:
    """A payment to a jurisdiction the bank cannot deal with."""
    customer_id = "AML-006"
    transactions = [
        _txn(f"X{idx:03d}", customer_id, 30 - idx, 3_200.0,
             TransactionType.TRANSFER_IN, Channel.TRANSFER,
             counterparty="Northwind Payroll", counterparty_country="GB")
        for idx in range(1, 11)
    ]
    transactions.append(
        _txn("X999", customer_id, 2, 45_000.0,
             TransactionType.WIRE, Channel.WIRE,
             counterparty="Tejarat Trading", counterparty_country="IR",
             counterparty_is_high_risk=True)
    )
    profile = BehaviourProfile(
        customer_id=customer_id,
        expected_monthly_transactions=10,
        expected_monthly_volume=32_000,
        average_cash_ratio=0.0,
        months_active=12,
        usual_counterparty_countries=("GB",),
    )
    return customer_id, transactions, profile


def main() -> None:
    policy = Policy()
    accounts = [
        ordinary_account(),
        structurer(),
        pass_through(),
        dormant_account(),
        cash_business(),
        sanctioned_touch(),
    ]

    # The run date. Every account is measured against the same
    # window, the way an overnight batch run works.
    results = []
    for customer_id, transactions, profile in accounts:
        result = monitor(customer_id, transactions, profile, policy, as_of=BASE)
        results.append(result)
        print(render(result, policy))
        print()

    print(render_queue(results))
    print()
    print("=" * 76)
    print("  SUMMARY")
    print("=" * 76)
    for result in results:
        print(f"  {render_summary(result)}")
    print("=" * 76)


if __name__ == "__main__":
    main()
