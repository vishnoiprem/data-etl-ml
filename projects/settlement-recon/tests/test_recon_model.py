"""The model: what a break is, what it is worth, and how it is classified.

These tests pin down the rules that decide whether a difference needs
somebody to look at it, because those are the rules the whole
reconciliation hangs on.
"""

from __future__ import annotations

from datetime import date

import pytest

from settlement_recon import (
    Break,
    BreakReason,
    LedgerEntry,
    ReconciliationPolicy,
    Resolution,
    SchemeRecord,
    TransactionType,
)

TODAY = date(2026, 11, 30)


def sale(amount: float, when: date = date(2026, 11, 28)) -> SchemeRecord:
    return SchemeRecord(
        record_id="SCH-1",
        transaction_type=TransactionType.SALE,
        amount=amount,
        transaction_date=when,
    )


def entry(amount: float, when: date = date(2026, 11, 28)) -> LedgerEntry:
    return LedgerEntry(
        entry_id="LDG-1",
        transaction_type=TransactionType.SALE,
        amount=amount,
        posting_date=when,
    )


class TestTransactionType:
    def test_a_sale_is_a_credit(self):
        assert TransactionType.SALE.is_credit
        assert not TransactionType.SALE.is_debit

    def test_a_fee_is_a_debit(self):
        assert TransactionType.FEE.is_debit
        assert not TransactionType.FEE.is_credit

    def test_a_chargeback_is_a_debit(self):
        assert TransactionType.CHARGEBACK.is_debit


class TestSignedAmount:
    def test_a_sale_is_positive(self):
        assert sale(100.0).signed_amount == 100.0

    def test_a_fee_is_negative(self):
        record = SchemeRecord(
            record_id="SCH-2",
            transaction_type=TransactionType.FEE,
            amount=12.40,
            transaction_date=date(2026, 11, 28),
        )
        assert record.signed_amount == -12.40


class TestBreakAmount:
    def test_a_missing_record_is_worth_the_other_side(self):
        difference = Break(reason=BreakReason.MISSING_FROM_LEDGER, scheme_record=sale(500.0))
        assert difference.amount == 500.0

    def test_a_missing_ledger_entry_is_worth_the_entry(self):
        difference = Break(reason=BreakReason.MISSING_FROM_SCHEME, ledger_entry=entry(200.0))
        assert difference.amount == 200.0

    def test_an_amount_mismatch_is_the_difference_between_the_two(self):
        difference = Break(
            reason=BreakReason.AMOUNT_MISMATCH,
            scheme_record=sale(64.20),
            ledger_entry=entry(58.00),
        )
        assert difference.amount == pytest.approx(6.20)

    def test_a_date_mismatch_is_worth_the_money_that_moved_on_the_wrong_day(self):
        """The two sides agree on the money and differ on the day. The
        amount at stake is the money, not zero."""
        difference = Break(
            reason=BreakReason.DATE_MISMATCH,
            scheme_record=sale(327.40, date(2026, 11, 19)),
            ledger_entry=entry(327.40, date(2026, 11, 30)),
        )
        assert difference.amount == pytest.approx(327.40)

    def test_a_break_with_nothing_on_either_side_is_worth_nothing(self):
        difference = Break(reason=BreakReason.MISSING_FROM_LEDGER)
        assert difference.amount == 0.0


class TestValueAtRisk:
    def test_a_sale_the_scheme_has_not_paid_is_money_owed_to_the_merchant(self):
        """The ledger has the sale and the scheme has not settled it. The
        merchant is owed the money and has not been paid."""
        difference = Break(reason=BreakReason.MISSING_FROM_SCHEME, ledger_entry=entry(156.75))
        assert difference.value_at_risk == pytest.approx(156.75)

    def test_a_fee_the_scheme_charged_and_the_ledger_did_not_record_is_not_money_owed(self):
        """A fee is money the scheme took. The merchant is not owed it."""
        record = SchemeRecord(
            record_id="SCH-3",
            transaction_type=TransactionType.FEE,
            amount=3.75,
            transaction_date=date(2026, 11, 28),
        )
        difference = Break(reason=BreakReason.MISSING_FROM_LEDGER, scheme_record=record)
        assert difference.value_at_risk == 0.0

    def test_a_fee_the_ledger_recorded_and_the_scheme_never_charged_is_money_gone(self):
        ledger = LedgerEntry(
            entry_id="LDG-2",
            transaction_type=TransactionType.FEE,
            amount=8.50,
            posting_date=date(2026, 11, 28),
        )
        difference = Break(reason=BreakReason.MISSING_FROM_SCHEME, ledger_entry=ledger)
        assert difference.value_at_risk == pytest.approx(8.50)

    def test_a_sale_the_scheme_has_and_the_ledger_does_not_is_money_owed(self):
        difference = Break(reason=BreakReason.MISSING_FROM_LEDGER, scheme_record=sale(2340.0))
        assert difference.value_at_risk == pytest.approx(2340.0)

    def test_a_chargeback_the_ledger_forgot_is_not_money_owed(self):
        """A chargeback is money the scheme has taken back. The
        merchant is unlikely to win it, so it is not a receivable."""
        record = SchemeRecord(
            record_id="SCH-9",
            transaction_type=TransactionType.CHARGEBACK,
            amount=89.99,
            transaction_date=date(2026, 11, 20),
        )
        difference = Break(reason=BreakReason.MISSING_FROM_LEDGER, scheme_record=record)
        assert difference.value_at_risk == 0.0
        assert difference.amount == pytest.approx(89.99)


class TestIdentifier:
    def test_a_break_names_the_scheme_record_it_came_from(self):
        difference = Break(reason=BreakReason.MISSING_FROM_LEDGER, scheme_record=sale(1.0))
        assert difference.identifier == "SCH-1"

    def test_a_break_names_the_ledger_entry_it_came_from(self):
        difference = Break(reason=BreakReason.MISSING_FROM_SCHEME, ledger_entry=entry(1.0))
        assert difference.identifier == "LDG-1"


class TestClassify:
    def test_a_young_break_is_timing(self):
        policy = ReconciliationPolicy(timing_tolerance_days=1)
        difference = Break(
            reason=BreakReason.MISSING_FROM_LEDGER,
            scheme_record=sale(500.0),
            detected_on=date(2026, 11, 30),
        )
        assert policy.classify(difference, TODAY) is Resolution.TIMING

    def test_an_old_break_is_not_timing_however_small_it_is(self):
        """A break eleven days old was classified as timing because the
        tolerance was applied to the age of the break, which was
        measured from the transaction and not from the run date."""
        policy = ReconciliationPolicy(timing_tolerance_days=1)
        difference = Break(
            reason=BreakReason.MISSING_FROM_LEDGER,
            scheme_record=sale(500.0),
            detected_on=date(2026, 11, 19),
        )
        assert policy.classify(difference, TODAY) is Resolution.INVESTIGATE

    def test_a_small_old_break_is_written_off(self):
        policy = ReconciliationPolicy(timing_tolerance_days=1, write_off_threshold=25.0)
        difference = Break(
            reason=BreakReason.MISSING_FROM_LEDGER,
            scheme_record=sale(3.75),
            detected_on=date(2026, 11, 28),
        )
        assert policy.classify(difference, TODAY) is Resolution.WRITE_OFF

    def test_a_break_larger_than_the_chase_limit_is_written_off(self):
        policy = ReconciliationPolicy(timing_tolerance_days=1, maximum_break_to_chase=1000.0)
        difference = Break(
            reason=BreakReason.MISSING_FROM_LEDGER,
            scheme_record=sale(5000.0),
            detected_on=date(2026, 11, 28),
        )
        assert policy.classify(difference, TODAY) is Resolution.WRITE_OFF

    def test_a_date_mismatch_inside_the_posting_lag_is_timing(self):
        """Both sides have it, the days differ by one, and the break is
        young. The two sides have simply not met yet."""
        policy = ReconciliationPolicy(timing_tolerance_days=1, posting_lag_days=2)
        difference = Break(
            reason=BreakReason.DATE_MISMATCH,
            scheme_record=sale(100.0, date(2026, 11, 29)),
            ledger_entry=entry(100.0, date(2026, 11, 30)),
            detected_on=date(2026, 11, 30),
        )
        assert policy.classify(difference, TODAY) is Resolution.TIMING

    def test_a_date_mismatch_outside_the_posting_lag_is_a_break_not_timing(self):
        """The sale settled on the 19th and posted on the 30th. That is
        a late posting, and it is the finding."""
        policy = ReconciliationPolicy(timing_tolerance_days=1, posting_lag_days=2)
        difference = Break(
            reason=BreakReason.DATE_MISMATCH,
            scheme_record=sale(327.40, date(2026, 11, 19)),
            ledger_entry=entry(327.40, date(2026, 11, 30)),
            detected_on=date(2026, 11, 30),
        )
        assert policy.classify(difference, TODAY) is Resolution.INVESTIGATE

    def test_a_date_mismatch_is_not_timing_however_young_the_break_is(self):
        """The gap between the two sides is the problem, not how long
        ago the break was noticed."""
        policy = ReconciliationPolicy(timing_tolerance_days=30, posting_lag_days=2)
        difference = Break(
            reason=BreakReason.DATE_MISMATCH,
            scheme_record=sale(327.40, date(2026, 11, 19)),
            ledger_entry=entry(327.40, date(2026, 11, 30)),
            detected_on=date(2026, 11, 30),
        )
        assert policy.classify(difference, TODAY) is Resolution.INVESTIGATE


class TestResolution:
    def test_a_timing_difference_needs_nobody(self):
        assert not Resolution.TIMING.needs_action

    def test_a_write_off_needs_nobody(self):
        assert not Resolution.WRITE_OFF.needs_action

    def test_an_investigation_needs_somebody(self):
        assert Resolution.INVESTIGATE.needs_action

    def test_a_dispute_needs_somebody(self):
        assert Resolution.DISPUTE.needs_action


class TestBreakReason:
    def test_every_reason_explains_itself(self):
        for reason in BreakReason:
            assert reason.description
            assert reason.description[0].isupper()
            assert reason.description.endswith(".")
