"""The engine: matching the two files and classifying what is left over.

The matching has two passes, and the pairing of the leftovers has one
rule. These tests pin down each of them, because a matching rule that
is wrong does not fail loudly: it reports a break that is not there,
or hides one that is.
"""

from __future__ import annotations

from datetime import date

from settlement_recon import (
    BreakReason,
    LedgerEntry,
    ReconciliationPolicy,
    Resolution,
    SchemeRecord,
    TransactionType,
    reconcile,
)

TODAY = date(2026, 11, 30)


def scheme(
    record_id: str,
    amount: float,
    when: date,
    merchant_reference: str = "",
    kind: TransactionType = TransactionType.SALE,
) -> SchemeRecord:
    return SchemeRecord(
        record_id=record_id,
        transaction_type=kind,
        amount=amount,
        transaction_date=when,
        merchant_reference=merchant_reference,
    )


def ledger(
    entry_id: str,
    amount: float,
    when: date,
    merchant_reference: str = "",
    kind: TransactionType = TransactionType.SALE,
) -> LedgerEntry:
    return LedgerEntry(
        entry_id=entry_id,
        transaction_type=kind,
        amount=amount,
        posting_date=when,
        merchant_reference=merchant_reference,
    )


class TestMatchingOnReference:
    def test_the_same_reference_matches_the_two_sides(self):
        result = reconcile(
            [scheme("SCH-1", 142.50, date(2026, 11, 24), "ORD-1")],
            [ledger("LDG-1", 142.50, date(2026, 11, 24), "ORD-1")],
            as_of=TODAY,
        )
        assert len(result.matches) == 1
        assert result.breaks == []

    def test_different_references_still_match_on_the_amount_and_the_date(self):
        """The reference was lost on one side, but the amount and the
        date are enough to find the pair. A reconciliation that refused
        to match them would report two breaks where there is one."""
        result = reconcile(
            [scheme("SCH-1", 142.50, date(2026, 11, 24), "ORD-1")],
            [ledger("LDG-1", 142.50, date(2026, 11, 24), "ORD-2")],
            as_of=TODAY,
        )
        assert len(result.matches) == 1
        assert result.breaks == []

    def test_different_amounts_and_dates_do_not_match(self):
        result = reconcile(
            [scheme("SCH-1", 142.50, date(2026, 11, 24), "ORD-1")],
            [ledger("LDG-1", 61.00, date(2026, 12, 20), "ORD-2")],
            as_of=TODAY,
        )
        assert result.matches == []
        assert len(result.breaks) == 2

    def test_a_match_on_the_reference_survives_a_different_amount(self):
        """The reference is the only join key both sides agree on, so it
        wins over the amount."""
        result = reconcile(
            [scheme("SCH-1", 142.50, date(2026, 11, 24), "ORD-1")],
            [ledger("LDG-1", 99.99, date(2026, 11, 24), "ORD-1")],
            as_of=TODAY,
        )
        assert len(result.matches) == 1


class TestMatchingOnAmountAndDate:
    def test_the_same_amount_on_the_same_day_matches_without_a_reference(self):
        result = reconcile(
            [scheme("SCH-1", 64.20, date(2026, 10, 6))],
            [ledger("LDG-1", 64.20, date(2026, 10, 6))],
            as_of=TODAY,
        )
        assert len(result.matches) == 1

    def test_a_rounding_difference_still_matches(self):
        """A sale can differ by a rounding error or a currency
        conversion at a slightly different rate."""
        result = reconcile(
            [scheme("SCH-1", 64.20, date(2026, 10, 6))],
            [ledger("LDG-1", 64.19, date(2026, 10, 6))],
            as_of=TODAY,
        )
        assert len(result.matches) == 1

    def test_amounts_that_are_far_apart_do_not_match(self):
        result = reconcile(
            [scheme("SCH-1", 64.20, date(2026, 10, 6))],
            [ledger("LDG-1", 12.40, date(2026, 10, 6))],
            as_of=TODAY,
        )
        assert result.matches == []

    def test_different_transaction_types_do_not_match(self):
        result = reconcile(
            [scheme("SCH-1", 64.20, date(2026, 10, 6), kind=TransactionType.SALE)],
            [ledger("LDG-1", 64.20, date(2026, 10, 6), kind=TransactionType.FEE)],
            as_of=TODAY,
        )
        assert result.matches == []


class TestBreaks:
    def test_a_scheme_record_with_no_ledger_entry_is_missing_from_the_ledger(self):
        result = reconcile(
            [scheme("SCH-1", 2340.00, date(2026, 11, 27))],
            [],
            as_of=TODAY,
        )
        assert len(result.breaks) == 1
        assert result.breaks[0].reason is BreakReason.MISSING_FROM_LEDGER

    def test_a_ledger_entry_with_no_scheme_record_is_missing_from_the_scheme(self):
        result = reconcile(
            [],
            [ledger("LDG-1", 156.75, date(2026, 11, 27))],
            as_of=TODAY,
        )
        assert len(result.breaks) == 1
        assert result.breaks[0].reason is BreakReason.MISSING_FROM_SCHEME

    def test_a_break_is_dated_by_the_transaction_not_by_the_run_date(self):
        """A reconciliation against a file covering a fortnight produced
        breaks that were all zero days old, so every one of them was
        classified as timing and nothing needed a person to look at
        it."""
        result = reconcile(
            [scheme("SCH-1", 2340.00, date(2026, 9, 14))],
            [],
            as_of=TODAY,
        )
        assert result.breaks[0].detected_on == date(2026, 9, 14)

    def test_a_ledger_side_break_is_dated_by_the_posting_date(self):
        """The ledger side of the break is dated the same way as the
        scheme side: by the transaction, not by the run date."""
        result = reconcile(
            [],
            [ledger("LDG-1", 156.75, date(2026, 9, 14))],
            as_of=TODAY,
        )
        assert result.breaks[0].detected_on == date(2026, 9, 14)

    def test_a_matched_pair_on_the_same_day_is_not_a_date_break(self):
        result = reconcile(
            [scheme("SCH-1", 100.00, date(2026, 11, 24), "ORD-1")],
            [ledger("LDG-1", 100.00, date(2026, 11, 24), "ORD-1")],
            as_of=TODAY,
        )
        assert result.breaks == []

    def test_a_matched_pair_far_apart_in_date_is_a_date_break(self):
        """The merchant has the money on the wrong day, which is a
        reconciliation difference even though both sides were found."""
        result = reconcile(
            [scheme("SCH-1", 327.40, date(2026, 11, 19), "ORD-1")],
            [ledger("LDG-1", 327.40, date(2026, 11, 30), "ORD-1")],
            as_of=TODAY,
        )
        assert len(result.breaks) == 1
        assert result.breaks[0].reason is BreakReason.DATE_MISMATCH

    def test_a_date_break_says_how_far_apart_the_dates_are(self):
        result = reconcile(
            [scheme("SCH-1", 327.40, date(2026, 11, 19), "ORD-1")],
            [ledger("LDG-1", 327.40, date(2026, 11, 30), "ORD-1")],
            as_of=TODAY,
        )
        assert "11 days" in result.breaks[0].note


class TestAmountMismatchPairing:
    def test_a_mistyped_amount_is_one_break_not_two(self):
        """A scheme record of 64.20 and a ledger entry of 58.00 for the
        same order are not two missing records. Reporting them as two
        tells the reader nothing about what to do."""
        result = reconcile(
            [scheme("SCH-1", 64.20, date(2026, 10, 6))],
            [ledger("LDG-1", 58.00, date(2026, 10, 6))],
            as_of=TODAY,
        )
        assert len(result.breaks) == 1
        assert result.breaks[0].reason is BreakReason.AMOUNT_MISMATCH

    def test_the_paired_break_names_both_sides(self):
        result = reconcile(
            [scheme("SCH-1", 64.20, date(2026, 10, 6))],
            [ledger("LDG-1", 58.00, date(2026, 10, 6))],
            as_of=TODAY,
        )
        difference = result.breaks[0]
        assert difference.scheme_record is not None
        assert difference.ledger_entry is not None
        assert "64.20" in difference.note
        assert "58.00" in difference.note

    def test_two_different_transactions_are_not_paired(self):
        """Two sales on the same day for different amounts are two
        transactions, and the reconciliation that invents pairs is worse
        than one that leaves them apart."""
        result = reconcile(
            [scheme("SCH-1", 64.20, date(2026, 10, 6))],
            [ledger("LDG-1", 12.40, date(2026, 10, 6))],
            as_of=TODAY,
        )
        assert len(result.breaks) == 2

    def test_a_mismatch_further_down_the_list_is_still_found(self):
        """The pairing looked only at the front of each list and gave up
        at the first pair that did not match, so a real mismatch further
        down was reported as two missing records.

        The two records at the front are deliberately not the same
        transaction, because the head-only loop stopped as soon as it
        found a pair that did not match. That is the case where the
        defect bites."""
        result = reconcile(
            [
                scheme("SCH-1", 5000.00, date(2026, 11, 27)),
                scheme("SCH-2", 64.20, date(2026, 10, 6)),
            ],
            [
                ledger("LDG-1", 12.40, date(2026, 11, 27)),
                ledger("LDG-2", 58.00, date(2026, 10, 6)),
            ],
            as_of=TODAY,
        )
        reasons = [b.reason for b in result.breaks]
        assert BreakReason.AMOUNT_MISMATCH in reasons

    def test_a_mismatch_is_found_when_the_front_pairs_do_not_match(self):
        """The same defect, seen from the other side: the two records at
        the front are on the same day but are different transactions,
        and the real mismatch is behind them."""
        result = reconcile(
            [
                scheme("SCH-1", 5000.00, date(2026, 11, 27)),
                scheme("SCH-2", 64.20, date(2026, 10, 6)),
            ],
            [
                ledger("LDG-1", 4400.00, date(2026, 11, 27)),
                ledger("LDG-2", 58.00, date(2026, 10, 6)),
            ],
            as_of=TODAY,
        )
        reasons = [b.reason for b in result.breaks]
        assert BreakReason.AMOUNT_MISMATCH in reasons


class TestResolution:
    def test_an_old_missing_sale_needs_somebody_to_look_at_it(self):
        policy = ReconciliationPolicy(timing_tolerance_days=1)
        result = reconcile(
            [scheme("SCH-1", 2340.00, date(2026, 9, 14))],
            [],
            policy,
            as_of=TODAY,
        )
        assert result.resolution_for(result.breaks[0]) is Resolution.INVESTIGATE

    def test_a_young_missing_sale_is_timing(self):
        policy = ReconciliationPolicy(timing_tolerance_days=1)
        result = reconcile(
            [scheme("SCH-1", 2340.00, date(2026, 11, 30))],
            [],
            policy,
            as_of=TODAY,
        )
        assert result.resolution_for(result.breaks[0]) is Resolution.TIMING

    def test_a_late_posted_sale_is_a_break_not_timing(self):
        policy = ReconciliationPolicy(timing_tolerance_days=1, posting_lag_days=2)
        result = reconcile(
            [scheme("SCH-1", 327.40, date(2026, 11, 19), "ORD-1")],
            [ledger("LDG-1", 327.40, date(2026, 11, 30), "ORD-1")],
            policy,
            as_of=TODAY,
        )
        assert result.resolution_for(result.breaks[0]) is Resolution.INVESTIGATE


class TestResult:
    def test_the_match_rate_is_the_share_of_scheme_records_matched(self):
        result = reconcile(
            [
                scheme("SCH-1", 100.00, date(2026, 11, 24), "ORD-1"),
                scheme("SCH-2", 200.00, date(2026, 11, 24), "ORD-2"),
            ],
            [ledger("LDG-1", 100.00, date(2026, 11, 24), "ORD-1")],
            as_of=TODAY,
        )
        assert result.match_rate == pytest_approx(0.5)

    def test_the_total_value_at_risk_is_the_sum_over_the_breaks(self):
        result = reconcile(
            [
                scheme("SCH-1", 2340.00, date(2026, 11, 27)),
                scheme("SCH-2", 100.00, date(2026, 11, 27)),
            ],
            [],
            as_of=TODAY,
        )
        assert result.total_value_at_risk == pytest_approx(2440.00)

    def test_the_breaks_needing_action_excludes_timing_and_write_offs(self):
        result = reconcile(
            [
                scheme("SCH-1", 2340.00, date(2026, 9, 14)),
                scheme("SCH-2", 3.75, date(2026, 11, 28)),
            ],
            [],
            ReconciliationPolicy(write_off_threshold=25.0),
            as_of=TODAY,
        )
        needing = result.breaks_needing_action
        assert len(needing) == 1
        assert needing[0].identifier == "SCH-1"


class TestAgeing:
    def test_breaks_are_grouped_by_how_long_they_have_been_open(self):
        from settlement_recon import ageing

        result = reconcile(
            [
                scheme("SCH-1", 100.00, date(2026, 11, 28)),
                scheme("SCH-2", 100.00, date(2026, 11, 10)),
                scheme("SCH-3", 100.00, date(2026, 9, 1)),
            ],
            [],
            as_of=TODAY,
        )
        buckets = ageing(result, as_of=TODAY)
        # 28 Nov is two days old, 10 Nov is twenty, and 1 Sep is
        # exactly ninety, which belongs in the 31 to 90 bucket because
        # the boundary is inclusive.
        assert len(buckets[0]) == 1
        assert len(buckets[1]) == 1
        assert len(buckets[2]) == 1
        assert len(buckets[3]) == 0

    def test_the_bucket_labels_name_the_ranges(self):
        from settlement_recon import ageing_labels

        labels = ageing_labels()
        assert labels[0] == "up to 7 days"
        assert labels[3] == "over 90 days"


class TestTotals:
    def test_the_scheme_is_totalled_by_transaction_type(self):
        from settlement_recon import scheme_totals

        totals = scheme_totals(
            [
                scheme("SCH-1", 100.00, date(2026, 11, 24)),
                scheme("SCH-2", 50.00, date(2026, 11, 24), kind=TransactionType.FEE),
            ]
        )
        assert totals["sale"] == pytest_approx(100.00)
        assert totals["fee"] == pytest_approx(-50.00)

    def test_the_ledger_is_totalled_by_transaction_type(self):
        from settlement_recon import ledger_totals

        totals = ledger_totals([ledger("LDG-1", 100.00, date(2026, 11, 24))])
        assert totals["sale"] == pytest_approx(100.00)


class TestRecoverability:
    def test_a_sale_the_scheme_has_not_paid_will_arrive(self):
        from settlement_recon import recoverability

        result = reconcile(
            [],
            [ledger("LDG-1", 156.75, date(2026, 11, 27))],
            as_of=TODAY,
        )
        difference = result.breaks[0]
        assert recoverability(difference, ReconciliationPolicy()) == pytest_approx(156.75)

    def test_a_chargeback_is_not_recoverable(self):
        from settlement_recon import recoverability

        result = reconcile(
            [
                scheme(
                    "SCH-1",
                    89.99,
                    date(2026, 11, 20),
                    kind=TransactionType.CHARGEBACK,
                )
            ],
            [],
            as_of=TODAY,
        )
        difference = result.breaks[0]
        assert recoverability(difference, ReconciliationPolicy()) == 0.0


def pytest_approx(value: float):
    import pytest

    return pytest.approx(value)
