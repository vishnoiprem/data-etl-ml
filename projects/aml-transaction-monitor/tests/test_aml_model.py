"""The model: the dataclasses, the enums and the validation."""

import pytest

from aml_transaction_monitor import (
    Alert,
    AlertSeverity,
    BehaviourProfile,
    Channel,
    Direction,
    Disposition,
    MonitoringResult,
    Policy,
    Transaction,
    TransactionType,
    Typology,
)


class TestEnums:
    def test_direction_ranks(self):
        assert Disposition.CLOSE.rank < Disposition.MONITOR.rank
        assert Disposition.MONITOR.rank < Disposition.REVIEW.rank
        assert Disposition.REVIEW.rank < Disposition.ESCALATE.rank
        assert Disposition.ESCALATE.rank < Disposition.FILE_SAR.rank

    def test_severity_ranks(self):
        assert AlertSeverity.LOW.rank < AlertSeverity.MEDIUM.rank
        assert AlertSeverity.MEDIUM.rank < AlertSeverity.HIGH.rank
        assert AlertSeverity.HIGH.rank < AlertSeverity.CRITICAL.rank

    def test_typology_values_are_readable(self):
        assert Typology.STRUCTURING.value == "structuring"
        assert Typology.RAPID_MOVEMENT.value == "rapid_movement"


class TestTransaction:
    def test_accepts_the_string_type_and_channel(self):
        transaction = Transaction(
            transaction_id="T001",
            customer_id="AML-001",
            date="2026-01-01",
            amount=100.0,
            txn_type="deposit",
            channel="transfer",
        )
        assert transaction.txn_type is TransactionType.DEPOSIT
        assert transaction.channel is Channel.TRANSFER

    def test_rejects_a_non_positive_amount(self):
        with pytest.raises(ValueError, match="amount"):
            Transaction(
                transaction_id="T001",
                customer_id="AML-001",
                date="2026-01-01",
                amount=0.0,
                txn_type="deposit",
                channel="transfer",
            )

    def test_rejects_an_empty_id(self):
        with pytest.raises(ValueError, match="transaction_id"):
            Transaction(
                transaction_id="  ",
                customer_id="AML-001",
                date="2026-01-01",
                amount=100.0,
                txn_type="deposit",
                channel="transfer",
            )

    def test_rejects_an_empty_customer_id(self):
        with pytest.raises(ValueError, match="customer_id"):
            Transaction(
                transaction_id="T001",
                customer_id="",
                date="2026-01-01",
                amount=100.0,
                txn_type="deposit",
                channel="transfer",
            )

    def test_money_in_types_are_incoming(self):
        incoming = [
            TransactionType.DEPOSIT,
            TransactionType.TRANSFER_IN,
            TransactionType.CASH_DEPOSIT,
            TransactionType.CRYPTO_ONRAMP,
        ]
        for txn_type in incoming:
            transaction = Transaction(
                transaction_id="T001",
                customer_id="AML-001",
                date="2026-01-01",
                amount=100.0,
                txn_type=txn_type,
                channel=Channel.TRANSFER,
            )
            assert transaction.direction is Direction.IN

    def test_money_out_types_are_outgoing(self):
        outgoing = [
            TransactionType.WITHDRAWAL,
            TransactionType.TRANSFER_OUT,
            TransactionType.CASH_WITHDRAWAL,
            TransactionType.CARD_PAYMENT,
            TransactionType.CHEQUE,
            TransactionType.CRYPTO_OFFRAMP,
            TransactionType.WIRE,
        ]
        for txn_type in outgoing:
            transaction = Transaction(
                transaction_id="T001",
                customer_id="AML-001",
                date="2026-01-01",
                amount=100.0,
                txn_type=txn_type,
                channel=Channel.TRANSFER,
            )
            assert transaction.direction is Direction.OUT

    def test_only_the_cash_channel_is_cash(self):
        cash = Transaction(
            transaction_id="T001",
            customer_id="AML-001",
            date="2026-01-01",
            amount=100.0,
            txn_type=TransactionType.CASH_DEPOSIT,
            channel=Channel.CASH,
        )
        card = Transaction(
            transaction_id="T002",
            customer_id="AML-001",
            date="2026-01-01",
            amount=100.0,
            txn_type=TransactionType.CARD_PAYMENT,
            channel=Channel.CARD,
        )
        assert cash.is_cash
        assert not card.is_cash


class TestBehaviourProfile:
    def test_rejects_negative_expectations(self):
        with pytest.raises(ValueError, match="expected monthly transactions"):
            BehaviourProfile(customer_id="AML-001", expected_monthly_transactions=-1)

    def test_rejects_a_negative_volume(self):
        with pytest.raises(ValueError, match="expected monthly volume"):
            BehaviourProfile(customer_id="AML-001", expected_monthly_volume=-1)

    def test_rejects_a_cash_ratio_above_one(self):
        with pytest.raises(ValueError, match="cash ratio"):
            BehaviourProfile(customer_id="AML-001", average_cash_ratio=1.5)

    def test_rejects_a_negative_cash_ratio(self):
        with pytest.raises(ValueError, match="cash ratio"):
            BehaviourProfile(customer_id="AML-001", average_cash_ratio=-0.1)


class TestPolicy:
    def test_rejects_a_non_positive_threshold(self):
        with pytest.raises(ValueError, match="cash reporting threshold"):
            Policy(cash_reporting_threshold=0)

    def test_rejects_a_non_positive_window(self):
        with pytest.raises(ValueError, match="structuring window"):
            Policy(structuring_window_days=0)

    def test_rejects_a_single_deposit_as_a_pattern(self):
        with pytest.raises(ValueError, match="at least two deposits"):
            Policy(structuring_minimum_count=1)

    def test_rejects_thresholds_out_of_order(self):
        with pytest.raises(ValueError, match="close threshold"):
            Policy(close_threshold=80, escalation_threshold=60)

    def test_rejects_an_escalation_above_the_sar_threshold(self):
        with pytest.raises(ValueError, match="escalation threshold"):
            Policy(escalation_threshold=120, sar_threshold=100)

    def test_rejects_a_velocity_spike_of_one_times_normal(self):
        with pytest.raises(ValueError, match="velocity spike"):
            Policy(velocity_spike_multiple=1.0)

    def test_rejects_a_band_outside_zero_to_one(self):
        with pytest.raises(ValueError, match="structuring band"):
            Policy(structuring_band=1.5)

    def test_rejects_a_round_amount_multiple_of_one(self):
        with pytest.raises(ValueError, match="round amount"):
            Policy(round_amount_multiple=1.0)


class TestMonitoringResult:
    def test_typologies_are_collected(self):
        from aml_transaction_monitor import Alert

        result = MonitoringResult(
            customer_id="AML-001",
            alerts=[
                Alert(
                    code="A",
                    typology=Typology.STRUCTURING,
                    title="a",
                    detail="a",
                    points=10,
                ),
                Alert(
                    code="B",
                    typology=Typology.STRUCTURING,
                    title="b",
                    detail="b",
                    points=10,
                ),
            ],
        )
        assert result.typologies == {Typology.STRUCTURING}

    def test_the_highest_severity_is_the_maximum(self):
        from aml_transaction_monitor import Alert

        result = MonitoringResult(
            customer_id="AML-001",
            alerts=[
                Alert(
                    code="A",
                    typology=Typology.STRUCTURING,
                    title="a",
                    detail="a",
                    points=10,
                    severity=AlertSeverity.MEDIUM,
                ),
                Alert(
                    code="B",
                    typology=Typology.FUNNEL,
                    title="b",
                    detail="b",
                    points=10,
                    severity=AlertSeverity.CRITICAL,
                ),
            ],
        )
        assert result.highest_severity is AlertSeverity.CRITICAL

    def test_a_clean_result_has_the_lowest_severity(self):
        result = MonitoringResult(customer_id="AML-001")
        assert result.highest_severity is AlertSeverity.LOW
