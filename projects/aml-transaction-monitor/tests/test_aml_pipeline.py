"""The pipeline and the report.

The pipeline is where the score becomes a disposition, and the report
is what the analyst actually works from.
"""

from datetime import date, timedelta

import pytest

from aml_transaction_monitor import (
    Alert,
    AlertSeverity,
    BehaviourProfile,
    Channel,
    Disposition,
    Policy,
    Transaction,
    TransactionType,
    Typology,
    disposition_for,
    monitor,
    monitor_batch,
    render,
    render_queue,
    render_summary,
    required_actions,
    score_alerts,
    transactions_by_customer,
    transactions_needing_reporting,
)

BASE = date(2026, 3, 31)


def txn(
    txn_id: str,
    days_ago: int,
    amount: float,
    txn_type=TransactionType.TRANSFER_IN,
    channel=Channel.TRANSFER,
    customer_id="AML-001",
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


def make_alert(code="A", points=10, typology=Typology.STRUCTURING, severity="medium"):
    return Alert(
        code=code,
        typology=typology,
        title="a title",
        detail="a detail",
        points=points,
        severity=severity,
    )


class TestScoreAlerts:
    def test_the_score_is_the_sum_of_the_points(self):
        alerts = [make_alert(points=20), make_alert(points=35)]
        assert score_alerts(alerts) == 55

    def test_the_score_is_not_capped(self):
        """A customer who triggered every typology is materially
        different from one who triggered two, and a score that stops
        at a ceiling cannot say so."""
        alerts = [make_alert(points=100) for _ in range(5)]
        assert score_alerts(alerts) == 500

    def test_no_alerts_is_zero(self):
        assert score_alerts([]) == 0


class TestDispositionFor:
    def test_a_clean_customer_is_closed(self):
        assert disposition_for(0, [], Policy()) is Disposition.CLOSE

    def test_a_low_score_is_reviewed(self):
        assert disposition_for(30, [make_alert()], Policy()) is Disposition.REVIEW

    def test_a_high_score_is_escalated(self):
        assert disposition_for(70, [make_alert()], Policy()) is Disposition.ESCALATE

    def test_a_very_high_score_files_a_sar(self):
        assert disposition_for(120, [make_alert()], Policy()) is Disposition.FILE_SAR

    def test_a_sanctions_touch_always_files_a_sar(self):
        """Whatever the score says. A transaction touching a
        sanctioned jurisdiction is not a matter of degree."""
        alerts = [make_alert(points=1, typology=Typology.SANCTIONS_TOUCH)]
        assert disposition_for(1, alerts, Policy()) is Disposition.FILE_SAR


class TestMonitor:
    def test_a_clean_customer_produces_nothing(self):
        transactions = [
            txn(f"T{i}", i * 3, 2_450.0, counterparty="Payroll")
            for i in range(1, 8)
        ]
        result = monitor("AML-001", transactions, profile(), Policy())
        assert result.alerts == []
        assert result.disposition is Disposition.CLOSE

    def test_the_result_carries_the_reviewed_counts(self):
        transactions = [
            txn(f"T{i}", i * 3, 2_450.0, counterparty="Payroll")
            for i in range(1, 8)
        ]
        result = monitor("AML-001", transactions, profile(), Policy())
        assert result.transactions_reviewed == 7
        assert result.total_volume == 7 * 2_450.0

    def test_transactions_outside_the_lookback_are_not_reviewed(self):
        """The window is the bank's calendar, not the data's.

        The monitor used to anchor the window to the most recent
        transaction in the set, so a customer whose only activity was
        seven months old had that activity treated as recent.
        """
        transactions = [
            txn(f"T{i}", 200 + i, 5_000.0, counterparty=f"Sender {i}")
            for i in range(1, 9)
        ]
        result = monitor("AML-001", transactions, profile(), Policy(), as_of=BASE)
        assert result.transactions_reviewed == 0

    def test_the_run_date_anchors_the_window(self):
        transactions = [
            txn(f"T{i}", i, 5_000.0, counterparty=f"Sender {i}")
            for i in range(1, 9)
        ]
        result = monitor("AML-001", transactions, profile(), Policy(), as_of=BASE)
        assert result.transactions_reviewed == 8

    def test_a_profile_for_another_customer_is_rejected(self):
        with pytest.raises(ValueError, match="profile is for"):
            monitor("AML-002", [], profile(customer_id="AML-001"), Policy())

    def test_the_alerts_are_ordered_by_severity(self):
        transactions = [
            txn(f"S{i}", 10 - i, 9_500.0, TransactionType.CASH_DEPOSIT, Channel.CASH)
            for i in range(1, 4)
        ] + [
            txn("X1", 5, 45_000.0, counterparty_country="IR")
        ]
        result = monitor("AML-001", transactions, profile(), Policy())
        severities = [a.severity.rank for a in result.alerts]
        assert severities == sorted(severities, reverse=True)

    def test_the_summary_says_what_was_found(self):
        transactions = [
            txn(f"T{i}", i * 3, 2_450.0, counterparty="Payroll")
            for i in range(1, 8)
        ]
        result = monitor("AML-001", transactions, profile(), Policy())
        assert "7 transactions reviewed" in result.summary

    def test_the_summary_names_the_typologies(self):
        transactions = [
            txn("X1", 5, 45_000.0, counterparty_country="IR")
        ]
        result = monitor("AML-001", transactions, profile(), Policy())
        assert "sanctions touch" in result.summary

    def test_an_empty_transaction_list_is_handled(self):
        result = monitor("AML-001", [], profile(), Policy())
        assert result.alerts == []
        assert result.transactions_reviewed == 0

    def test_the_policy_defaults_when_none_is_given(self):
        result = monitor("AML-001", [], profile())
        assert result.disposition is Disposition.CLOSE


class TestMonitorBatch:
    def test_it_monitors_each_account(self):
        accounts = [
            ("AML-001", [], profile(customer_id="AML-001")),
            ("AML-002", [], profile(customer_id="AML-002")),
        ]
        results = monitor_batch(accounts, Policy())
        assert len(results) == 2
        assert [r.customer_id for r in results] == ["AML-001", "AML-002"]


class TestTransactionsByCustomer:
    def test_it_groups_and_sorts(self):
        transactions = [
            txn("T1", 5, 100.0, customer_id="A"),
            txn("T2", 1, 100.0, customer_id="B"),
            txn("T3", 9, 100.0, customer_id="A"),
        ]
        grouped = transactions_by_customer(transactions)
        assert set(grouped) == {"A", "B"}
        assert [t.transaction_id for t in grouped["A"]] == ["T3", "T1"]


class TestTransactionsNeedingReporting:
    def test_a_large_cash_deposit_is_reportable(self):
        transactions = [
            txn("C1", 1, 12_000.0, TransactionType.CASH_DEPOSIT, Channel.CASH)
        ]
        reportable = transactions_needing_reporting(transactions, Policy())
        assert len(reportable) == 1

    def test_a_small_cash_deposit_is_not(self):
        transactions = [
            txn("C1", 1, 500.0, TransactionType.CASH_DEPOSIT, Channel.CASH)
        ]
        assert transactions_needing_reporting(transactions, Policy()) == []

    def test_a_large_transfer_is_not(self):
        """A transfer of 12,000 is not a cash deposit, so the cash
        reporting threshold does not apply to it."""
        transactions = [
            txn("T1", 1, 12_000.0, TransactionType.TRANSFER_IN, Channel.TRANSFER)
        ]
        assert transactions_needing_reporting(transactions, Policy()) == []

    def test_a_cash_withdrawal_is_not(self):
        transactions = [
            txn("C1", 1, 12_000.0, TransactionType.CASH_WITHDRAWAL, Channel.CASH)
        ]
        assert transactions_needing_reporting(transactions, Policy()) == []


class TestRequiredActions:
    def test_a_clean_result_is_closed(self):
        result = monitor("AML-001", [], profile(), Policy())
        actions = required_actions(result, Policy())
        assert len(actions) == 1
        assert "Close" in actions[0]

    def test_a_sar_says_to_file_one(self):
        transactions = [txn("X1", 5, 45_000.0, counterparty_country="IR")]
        result = monitor("AML-001", transactions, profile(), Policy())
        actions = required_actions(result, Policy())
        assert any("suspicious activity report" in a for a in actions)

    def test_a_sar_says_not_to_tell_the_customer(self):
        transactions = [txn("X1", 5, 45_000.0, counterparty_country="IR")]
        result = monitor("AML-001", transactions, profile(), Policy())
        actions = required_actions(result, Policy())
        assert any("Do not tell the customer" in a for a in actions)

    def test_a_sanctions_touch_says_to_hold_the_transactions(self):
        transactions = [txn("X1", 5, 45_000.0, counterparty_country="IR")]
        result = monitor("AML-001", transactions, profile(), Policy())
        actions = required_actions(result, Policy())
        assert any("Hold any further transactions" in a for a in actions)

    def test_the_actions_are_unique(self):
        transactions = [
            txn(f"S{i}", 10 - i, 9_500.0, TransactionType.CASH_DEPOSIT, Channel.CASH)
            for i in range(1, 6)
        ]
        result = monitor("AML-001", transactions, profile(), Policy())
        actions = required_actions(result, Policy())
        assert len(actions) == len(set(actions))


class TestReport:
    def test_the_report_names_the_customer(self):
        result = monitor("AML-001", [], profile(), Policy())
        report = render(result, Policy())
        assert "AML-001" in report

    def test_the_report_shows_the_score_and_disposition(self):
        result = monitor("AML-001", [], profile(), Policy())
        report = render(result, Policy())
        assert "Score" in report
        assert "CLOSE" in report

    def test_the_report_lists_the_alerts(self):
        transactions = [txn("X1", 5, 45_000.0, counterparty_country="IR")]
        result = monitor("AML-001", transactions, profile(), Policy())
        report = render(result, Policy())
        assert "sanctioned jurisdiction" in report
        assert "Typology: sanctions_touch" in report

    def test_a_clean_report_says_nothing_was_found(self):
        result = monitor("AML-001", [], profile(), Policy())
        report = render(result, Policy())
        assert "Nothing found" in report

    def test_the_queue_orders_by_seriousness(self):
        clean = monitor("AML-001", [], profile(), Policy())
        bad = monitor(
            "AML-002",
            [txn("X1", 5, 45_000.0, counterparty_country="IR", customer_id="AML-002")],
            profile(customer_id="AML-002"),
            Policy(),
        )
        queue = render_queue([clean, bad])
        assert queue.index("AML-002") < queue.index("AML-001")

    def test_an_empty_queue_says_so(self):
        assert "Nothing to review" in render_queue([])

    def test_the_summary_is_one_line(self):
        result = monitor("AML-001", [], profile(), Policy())
        summary = render_summary(result)
        assert "\n" not in summary
        assert "AML-001" in summary

    def test_the_summary_marker_matches_the_disposition(self):
        cases = [
            (Disposition.CLOSE, "[CLOSE]"),
            (Disposition.MONITOR, "[MONITOR]"),
            (Disposition.REVIEW, "[REVIEW]"),
            (Disposition.ESCALATE, "[ESCALATE]"),
            (Disposition.FILE_SAR, "[SAR]"),
        ]
        from aml_transaction_monitor import MonitoringResult

        for disposition, marker in cases:
            result = MonitoringResult(customer_id="AML-001", disposition=disposition)
            assert marker in render_summary(result)
