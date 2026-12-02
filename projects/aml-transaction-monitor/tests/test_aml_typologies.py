"""The typologies.

Each detector is tested in isolation: what it fires on, what it
ignores, and the boundaries it sits on. Several of these are
regression tests for defects found by running the demo.
"""

from datetime import date, timedelta

import pytest

from aml_transaction_monitor import (
    BehaviourProfile,
    Channel,
    Policy,
    Transaction,
    TransactionType,
    Typology,
)
from aml_transaction_monitor.typologies import (
    detect_cash_heavy,
    detect_cross_border,
    detect_dormant_burst,
    detect_funnel,
    detect_high_risk_counterparty,
    detect_rapid_movement,
    detect_round_amounts,
    detect_sanctions_touch,
    detect_structuring,
    detect_velocity_spike,
)

BASE = date(2026, 3, 31)


def txn(
    txn_id: str,
    days_ago: int,
    amount: float,
    txn_type=TransactionType.TRANSFER_IN,
    channel=Channel.TRANSFER,
    **kwargs,
) -> Transaction:
    return Transaction(
        transaction_id=txn_id,
        customer_id="AML-001",
        date=BASE - timedelta(days=days_ago),
        amount=amount,
        txn_type=txn_type,
        channel=channel,
        **kwargs,
    )


def profile(**overrides) -> BehaviourProfile:
    defaults = {
        "customer_id": "AML-001",
        "expected_monthly_transactions": 4,
        "expected_monthly_volume": 3_000,
        "average_cash_ratio": 0.0,
        "months_active": 24,
        "usual_counterparty_countries": ("GB",),
    }
    defaults.update(overrides)
    return BehaviourProfile(**defaults)


def codes(alerts) -> set[str]:
    return {a.code for a in alerts}


class TestStructuring:
    def test_deposits_just_under_the_threshold_fire(self):
        transactions = [
            txn(f"S{i}", 10 - i, 9_500.0, TransactionType.CASH_DEPOSIT, Channel.CASH)
            for i in range(1, 4)
        ]
        alerts = detect_structuring(transactions, profile(), Policy())
        assert "STRUCTURING" in codes(alerts)

    def test_deposits_well_below_the_threshold_do_not_fire(self):
        """This was a defect.

        The rule was "three or more cash deposits below 10,000 in a
        week". That flagged a cafe banking 8,500 a day, which is a
        cafe and not a structurer. Structuring is about the
        threshold, so the deposit has to be near it.
        """
        transactions = [
            txn(f"C{i}", 10 - i, 5_400.0, TransactionType.CASH_DEPOSIT, Channel.CASH)
            for i in range(1, 8)
        ]
        alerts = detect_structuring(transactions, profile(), Policy())
        assert "STRUCTURING" not in codes(alerts)

    def test_two_deposits_are_not_a_pattern(self):
        transactions = [
            txn(f"S{i}", 10 - i, 9_500.0, TransactionType.CASH_DEPOSIT, Channel.CASH)
            for i in range(1, 3)
        ]
        alerts = detect_structuring(transactions, profile(), Policy())
        assert "STRUCTURING" not in codes(alerts)

    def test_transfers_do_not_count_as_structuring(self):
        """A transfer of 9,500 is not structuring. It is a transfer."""
        transactions = [
            txn(f"S{i}", 10 - i, 9_500.0) for i in range(1, 6)
        ]
        alerts = detect_structuring(transactions, profile(), Policy())
        assert "STRUCTURING" not in codes(alerts)

    def test_deposits_outside_the_window_do_not_count(self):
        transactions = [
            txn(f"S{i}", 30 - i * 5, 9_500.0, TransactionType.CASH_DEPOSIT, Channel.CASH)
            for i in range(1, 4)
        ]
        alerts = detect_structuring(transactions, profile(), Policy())
        assert "STRUCTURING" not in codes(alerts)

    def test_a_reportable_deposit_disqualifies_the_pattern(self):
        """If one deposit was large enough to report on its own, the
        customer was not hiding the money."""
        transactions = [
            txn(f"S{i}", 10 - i, 9_500.0, TransactionType.CASH_DEPOSIT, Channel.CASH)
            for i in range(1, 4)
        ] + [
            txn("BIG", 8, 15_000.0, TransactionType.CASH_DEPOSIT, Channel.CASH)
        ]
        alerts = detect_structuring(transactions, profile(), Policy())
        assert "STRUCTURING" not in codes(alerts)

    def test_the_alert_names_the_band(self):
        transactions = [
            txn(f"S{i}", 10 - i, 9_500.0, TransactionType.CASH_DEPOSIT, Channel.CASH)
            for i in range(1, 4)
        ]
        alerts = detect_structuring(transactions, profile(), Policy())
        alert = next(a for a in alerts if a.code == "STRUCTURING")
        assert "8,500" in alert.detail
        assert "10,000" in alert.detail

    def test_the_alert_lists_the_transactions(self):
        transactions = [
            txn(f"S{i}", 10 - i, 9_500.0, TransactionType.CASH_DEPOSIT, Channel.CASH)
            for i in range(1, 4)
        ]
        alerts = detect_structuring(transactions, profile(), Policy())
        alert = next(a for a in alerts if a.code == "STRUCTURING")
        assert alert.transaction_ids == ("S1", "S2", "S3")


class TestRapidMovement:
    def test_money_that_leaves_at_once_fires(self):
        transactions = [
            txn("P1", 5, 18_000.0),
            txn("O1", 4, 17_600.0, TransactionType.TRANSFER_OUT, Channel.WIRE),
        ]
        alerts = detect_rapid_movement(transactions, profile(), Policy())
        assert "RAPID_MOVEMENT" in codes(alerts)

    def test_money_that_stays_fires_nothing(self):
        transactions = [
            txn("P1", 20, 18_000.0),
            txn("O1", 4, 17_600.0, TransactionType.TRANSFER_OUT, Channel.WIRE),
        ]
        alerts = detect_rapid_movement(transactions, profile(), Policy())
        assert "RAPID_MOVEMENT" not in codes(alerts)

    def test_the_ratio_is_measured_over_all_the_money_that_arrived(self):
        """This was a defect.

        The detector only counted the money that arrived inside the
        three day window, so it reported "98% of the 36,000 received
        in the last 3 days" when the account had received 356,000. The
        window belongs in the pairing, not in the denominator.
        """
        transactions = []
        for i in range(1, 11):
            transactions.append(txn(f"P{i}", 40 - i * 2, 18_000.0))
            transactions.append(
                txn(f"O{i}", 40 - i * 2 + 1, 17_600.0, TransactionType.TRANSFER_OUT, Channel.WIRE)
            )
        alerts = detect_rapid_movement(transactions, profile(), Policy())
        alert = next(a for a in alerts if a.code == "RAPID_MOVEMENT")
        assert "180,000" in alert.detail
        assert "36,000" not in alert.detail

    def test_no_incoming_money_fires_nothing(self):
        transactions = [
            txn("O1", 4, 17_600.0, TransactionType.TRANSFER_OUT, Channel.WIRE),
        ]
        alerts = detect_rapid_movement(transactions, profile(), Policy())
        assert "RAPID_MOVEMENT" not in codes(alerts)


class TestVelocitySpike:
    def test_activity_above_the_baseline_fires(self):
        transactions = [
            txn(f"T{i}", i, 1_000.0) for i in range(1, 31)
        ]
        alerts = detect_velocity_spike(
            transactions, profile(expected_monthly_transactions=2), Policy()
        )
        assert "VELOCITY_SPIKE" in codes(alerts)

    def test_normal_activity_fires_nothing(self):
        transactions = [txn(f"T{i}", i * 3, 1_000.0) for i in range(1, 8)]
        alerts = detect_velocity_spike(
            transactions, profile(expected_monthly_transactions=4), Policy()
        )
        assert "VELOCITY_SPIKE" not in codes(alerts)

    def test_too_few_transactions_to_measure_fires_nothing(self):
        """The baseline is monthly, so a handful of transactions says
        nothing about a month's activity."""
        transactions = [txn(f"T{i}", i, 1_000.0) for i in range(1, 4)]
        alerts = detect_velocity_spike(
            transactions, profile(expected_monthly_transactions=2), Policy()
        )
        assert "VELOCITY_SPIKE" not in codes(alerts)

    def test_the_expectation_is_scaled_to_the_lookback_window(self):
        """A 90 day window is compared against three months of the
        customer's normal activity, not against one month."""
        transactions = [txn(f"T{i}", i, 1_000.0) for i in range(1, 31)]
        alerts = detect_velocity_spike(
            transactions,
            profile(expected_monthly_transactions=2, expected_monthly_volume=3_000),
            Policy(),
        )
        alert = next(a for a in alerts if a.code == "VELOCITY_SPIKE")
        assert "90 days" in alert.detail

    def test_the_alert_says_which_signal_fired(self):
        transactions = [txn(f"T{i}", i, 1_000.0) for i in range(1, 31)]
        alerts = detect_velocity_spike(
            transactions, profile(expected_monthly_transactions=2), Policy()
        )
        alert = next(a for a in alerts if a.code == "VELOCITY_SPIKE")
        assert "normal" in alert.detail


class TestRoundAmounts:
    def test_large_round_amounts_fire(self):
        transactions = [
            txn(f"R{i}", i, 9_000.0) for i in range(1, 6)
        ] + [
            txn(f"S{i}", 6 + i, 120.0) for i in range(1, 4)
        ]
        alerts = detect_round_amounts(transactions, profile(), Policy())
        assert "ROUND_AMOUNTS" in codes(alerts)

    def test_a_payroll_does_not_fire(self):
        """This was a defect.

        The rule fired on roundness alone, so it flagged a salary of
        2,450 -- and five of the six demo scenarios. What makes round
        amounts interesting is that they are also large relative to
        what the customer normally transacts.
        """
        transactions = [txn(f"R{i}", i * 3, 2_450.0) for i in range(1, 13)]
        alerts = detect_round_amounts(transactions, profile(), Policy())
        assert "ROUND_AMOUNTS" not in codes(alerts)

    def test_small_round_amounts_do_not_fire(self):
        transactions = [txn(f"R{i}", i, 50.0) for i in range(1, 6)]
        alerts = detect_round_amounts(transactions, profile(), Policy())
        assert "ROUND_AMOUNTS" not in codes(alerts)

    def test_the_alert_compares_against_the_typical_transaction(self):
        transactions = [
            txn(f"R{i}", i, 9_000.0) for i in range(1, 6)
        ] + [
            txn(f"S{i}", 6 + i, 120.0) for i in range(1, 4)
        ]
        alerts = detect_round_amounts(transactions, profile(), Policy())
        alert = next(a for a in alerts if a.code == "ROUND_AMOUNTS")
        assert "typical transaction" in alert.detail


class TestFunnel:
    def test_many_senders_fire(self):
        transactions = [
            txn(f"F{i}", i, 5_000.0, counterparty=f"Sender {i}")
            for i in range(1, 8)
        ]
        alerts = detect_funnel(transactions, profile(), Policy())
        assert "FUNNEL" in codes(alerts)

    def test_one_sender_does_not_fire(self):
        """A customer with a single counterparty is not a funnel
        however much money moves."""
        transactions = [
            txn(f"F{i}", i, 5_000.0, counterparty="Payroll")
            for i in range(1, 8)
        ]
        alerts = detect_funnel(transactions, profile(), Policy())
        assert "FUNNEL" not in codes(alerts)

    def test_outgoing_transactions_do_not_count_as_sources(self):
        """Seven different payees is not seven different sources."""
        transactions = [
            txn("F1", 5, 5_000.0, counterparty="Payroll")
        ] + [
            txn(f"O{i}", 20 + i, 5_000.0, TransactionType.TRANSFER_OUT, Channel.WIRE,
                counterparty=f"Payee {i}")
            for i in range(1, 8)
        ]
        alerts = detect_funnel(transactions, profile(), Policy())
        assert "FUNNEL" not in codes(alerts)

    def test_the_alert_counts_the_sources(self):
        transactions = [
            txn(f"F{i}", i, 5_000.0, counterparty=f"Sender {i}")
            for i in range(1, 8)
        ]
        alerts = detect_funnel(transactions, profile(), Policy())
        alert = next(a for a in alerts if a.code == "FUNNEL")
        assert "7 distinct counterparties" in alert.detail


class TestDormantBurst:
    def test_activity_after_a_quiet_period_fires(self):
        transactions = [txn(f"B{i}", i, 26_000.0) for i in range(1, 6)]
        alerts = detect_dormant_burst(
            transactions, profile(last_activity_months_ago=24), Policy()
        )
        assert "DORMANT_BURST" in codes(alerts)

    def test_an_active_account_does_not_fire(self):
        transactions = [txn(f"B{i}", i, 26_000.0) for i in range(1, 6)]
        alerts = detect_dormant_burst(transactions, profile(), Policy())
        assert "DORMANT_BURST" not in codes(alerts)

    def test_the_alert_says_how_long_the_account_was_quiet(self):
        transactions = [txn(f"B{i}", i, 26_000.0) for i in range(1, 6)]
        alerts = detect_dormant_burst(
            transactions, profile(last_activity_months_ago=24), Policy()
        )
        alert = next(a for a in alerts if a.code == "DORMANT_BURST")
        assert "24 months" in alert.detail


class TestCashHeavy:
    def test_cash_that_is_new_fires(self):
        transactions = [
            txn(f"C{i}", i, 8_000.0, TransactionType.CASH_DEPOSIT, Channel.CASH)
            for i in range(1, 6)
        ] + [
            txn(f"O{i}", 6 + i, 1_000.0, TransactionType.TRANSFER_OUT, Channel.TRANSFER)
            for i in range(1, 4)
        ]
        alerts = detect_cash_heavy(transactions, profile(average_cash_ratio=0.1), Policy())
        assert "CASH_HEAVY" in codes(alerts)

    def test_a_customer_who_has_always_been_cash_heavy_does_not_fire(self):
        """A cash-heavy business is legitimate. The signal is the
        change, not the level."""
        transactions = [
            txn(f"C{i}", i, 8_000.0, TransactionType.CASH_DEPOSIT, Channel.CASH)
            for i in range(1, 6)
        ] + [
            txn(f"O{i}", 6 + i, 1_000.0, TransactionType.TRANSFER_OUT, Channel.TRANSFER)
            for i in range(1, 4)
        ]
        alerts = detect_cash_heavy(
            transactions, profile(average_cash_ratio=0.9), Policy()
        )
        assert "CASH_HEAVY" not in codes(alerts)

    def test_an_expected_cash_business_does_not_fire(self):
        transactions = [
            txn(f"C{i}", i, 8_000.0, TransactionType.CASH_DEPOSIT, Channel.CASH)
            for i in range(1, 6)
        ] + [
            txn(f"O{i}", 6 + i, 1_000.0, TransactionType.TRANSFER_OUT, Channel.TRANSFER)
            for i in range(1, 4)
        ]
        alerts = detect_cash_heavy(
            transactions,
            profile(average_cash_ratio=0.1, is_expected_to_be_cash_business=True),
            Policy(),
        )
        assert "CASH_HEAVY" not in codes(alerts)

    def test_small_volumes_do_not_fire(self):
        transactions = [
            txn(f"C{i}", i, 200.0, TransactionType.CASH_DEPOSIT, Channel.CASH)
            for i in range(1, 6)
        ]
        alerts = detect_cash_heavy(transactions, profile(), Policy())
        assert "CASH_HEAVY" not in codes(alerts)


class TestHighRiskCounterparty:
    def test_a_flagged_counterparty_fires(self):
        transactions = [
            txn("H1", 5, 5_000.0, counterparty_is_high_risk=True)
        ]
        alerts = detect_high_risk_counterparty(transactions, profile(), Policy())
        assert "HIGH_RISK_COUNTERPARTY" in codes(alerts)

    def test_an_ordinary_counterparty_does_not_fire(self):
        transactions = [txn("H1", 5, 5_000.0)]
        alerts = detect_high_risk_counterparty(transactions, profile(), Policy())
        assert "HIGH_RISK_COUNTERPARTY" not in codes(alerts)


class TestCrossBorder:
    def test_a_new_country_fires(self):
        transactions = [
            txn("X1", 5, 5_000.0, counterparty_country="AE")
        ]
        alerts = detect_cross_border(transactions, profile(), Policy())
        assert "CROSS_BORDER" in codes(alerts)

    def test_a_usual_country_does_not_fire(self):
        transactions = [
            txn("X1", 5, 5_000.0, counterparty_country="GB")
        ]
        alerts = detect_cross_border(transactions, profile(), Policy())
        assert "CROSS_BORDER" not in codes(alerts)

    def test_an_account_with_no_usual_countries_does_not_fire(self):
        """Without a baseline of what the account normally does,
        there is nothing to compare a new country against."""
        transactions = [
            txn("X1", 5, 5_000.0, counterparty_country="AE")
        ]
        alerts = detect_cross_border(
            transactions, profile(usual_counterparty_countries=()), Policy()
        )
        assert "CROSS_BORDER" not in codes(alerts)


class TestSanctionsTouch:
    def test_a_sanctioned_jurisdiction_fires(self):
        transactions = [
            txn("S1", 5, 45_000.0, counterparty_country="IR")
        ]
        alerts = detect_sanctions_touch(transactions, profile(), Policy())
        assert "SANCTIONS_TOUCH" in codes(alerts)

    def test_it_is_critical(self):
        transactions = [
            txn("S1", 5, 45_000.0, counterparty_country="IR")
        ]
        alerts = detect_sanctions_touch(transactions, profile(), Policy())
        alert = next(a for a in alerts if a.code == "SANCTIONS_TOUCH")
        assert alert.severity.value == "critical"
        assert alert.points == 100

    def test_an_ordinary_country_does_not_fire(self):
        transactions = [
            txn("S1", 5, 45_000.0, counterparty_country="GB")
        ]
        alerts = detect_sanctions_touch(transactions, profile(), Policy())
        assert "SANCTIONS_TOUCH" not in codes(alerts)
