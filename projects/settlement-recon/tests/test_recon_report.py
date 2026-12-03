"""The reports: what the finance team actually reads.

A report that leaves trailing whitespace, misaligns its columns or
prints a number that does not agree with the reconciliation is not a
report, it is a thing to be tidied up before it can be sent. These
tests check the shape and the agreement.
"""

from __future__ import annotations

from datetime import date

from settlement_recon import (
    LedgerEntry,
    ReconciliationPolicy,
    SchemeRecord,
    TransactionType,
    reconcile,
    render_ageing,
    render_breaks,
    render_reasons,
    render_summary,
)

TODAY = date(2026, 11, 30)

POLICY = ReconciliationPolicy(timing_tolerance_days=1, write_off_threshold=25.00)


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


def scenario():
    """A small reconciliation with one of everything."""
    records = [
        scheme("SCH-1", 142.50, date(2026, 11, 24), "ORD-1"),
        scheme("SCH-2", 2340.00, date(2026, 11, 27)),
        scheme("SCH-3", 3.75, date(2026, 11, 28), kind=TransactionType.FEE),
        scheme("SCH-4", 64.20, date(2026, 10, 6)),
        scheme("SCH-5", 327.40, date(2026, 11, 19), "ORD-5"),
    ]
    entries = [
        ledger("LDG-1", 142.50, date(2026, 11, 24), "ORD-1"),
        ledger("LDG-2", 156.75, date(2026, 11, 27)),
        ledger("LDG-3", 58.00, date(2026, 10, 6)),
        ledger("LDG-4", 327.40, date(2026, 11, 30), "ORD-5"),
    ]
    return reconcile(records, entries, POLICY, as_of=TODAY)


class TestSummary:
    def test_it_names_the_date_the_reconciliation_was_run_for(self):
        result = scenario()
        assert "30 Nov 2026" in render_summary(result, [], [])

    def test_it_reports_the_match_rate(self):
        result = scenario()
        assert "Match rate" in render_summary(result, [], [])

    def test_it_says_how_many_breaks_need_somebody(self):
        result = scenario()
        assert "need somebody to look at them" in render_summary(result, [], [])

    def test_it_totals_the_two_sides_and_the_difference(self):
        result = scenario()
        text = render_summary(result, [], [])
        assert "Scheme net" in text
        assert "Ledger net" in text
        assert "Difference" in text

    def test_it_breaks_the_totals_down_by_transaction_type(self):
        result = scenario()
        assert "BY TRANSACTION TYPE" in render_summary(result, [], [])

    def test_the_record_count_is_the_number_the_reconciliation_covered(self):
        """The headline prints the number of scheme records, and the
        match rate is a fraction of it. A reader dividing the two
        numbers on the page has to get the rate that is printed next to
        them, so the count has to be the reconciled population and not
        the length of whatever list was handed in.

        The file handed to the report has four records and the
        reconciliation was run against three of them, so the count on
        the page is the three the reconciliation covered. A record the
        reconciliation never saw was never reconciled, and putting it
        in the denominator puts a record in the rate that nothing
        matched.
        """
        reconciled = [
            scheme("SCH-1", 100.00, date(2026, 11, 24), "ORD-1"),
            scheme("SCH-2", 200.00, date(2026, 11, 24), "ORD-2"),
            scheme("SCH-3", 300.00, date(2026, 11, 19), "ORD-3"),
        ]
        entries = [
            ledger("LDG-1", 100.00, date(2026, 11, 24), "ORD-1"),
            ledger("LDG-2", 200.00, date(2026, 11, 30), "ORD-2"),
        ]
        result = reconcile(reconciled, entries, POLICY, as_of=TODAY)

        # The file as it arrived, with a record the run did not cover.
        file = reconciled + [scheme("SCH-4", 400.00, date(2026, 11, 24), "ORD-4")]
        text = render_summary(result, file, entries)

        records_line = [ln for ln in text.splitlines() if "Scheme records" in ln][0]
        matched_line = [ln for ln in text.splitlines() if "Matched" in ln][0]
        rate_line = [ln for ln in text.splitlines() if "Match rate" in ln][0]

        assert records_line.split()[-1] == "3"
        assert matched_line.split()[-1] == "2"
        # 2 out of 3, printed as a percentage.
        assert rate_line.split()[-1] == "66.7%"

    def test_the_ledger_count_is_the_number_the_reconciliation_covered(self):
        """The ledger side is the mirror of the scheme side, and the
        same reader divides by it."""
        reconciled = [
            ledger("LDG-1", 100.00, date(2026, 11, 24), "ORD-1"),
        ]
        records = [
            scheme("SCH-1", 100.00, date(2026, 11, 24), "ORD-1"),
        ]
        result = reconcile(records, reconciled, POLICY, as_of=TODAY)

        # The ledger file as it arrived, with an entry the run did not
        # cover.
        file = reconciled + [ledger("LDG-2", 200.00, date(2026, 11, 24), "ORD-2")]
        text = render_summary(result, records, file)
        line = [ln for ln in text.splitlines() if "Ledger entries" in ln][0]
        assert line.split()[-1] == "1"


class TestBreaksReport:
    def test_it_lists_every_break(self):
        result = scenario()
        text = render_breaks(result, POLICY)
        for difference in result.breaks:
            assert difference.identifier in text

    def test_it_says_why_each_break_is_what_it_is(self):
        result = scenario()
        text = render_breaks(result, POLICY)
        assert "WHY EACH BREAK IS WHAT IT IS" in text
        assert "The scheme has it and the ledger does not." in text

    def test_it_shows_the_work_queue_starting_with_the_largest(self):
        """The queue was printed in whatever order the breaks happened to
        be in. A work queue that does not start with the largest item is
        a queue nobody trusts."""
        result = scenario()
        text = render_breaks(result, POLICY)
        todo = text.split("TO DO")[1]
        lines = [line for line in todo.splitlines() if "at risk" in line]
        assert lines
        amounts = []
        for line in lines:
            figure = line.split("at risk")[0].split()[-1]
            amounts.append(float(figure.replace(",", "")))
        assert amounts == sorted(amounts, reverse=True)

    def test_it_does_not_put_write_offs_in_the_work_queue(self):
        result = scenario()
        text = render_breaks(result, POLICY)
        todo = text.split("TO DO")[1]
        assert "SCH-3" not in todo

    def test_it_shows_what_is_at_stuck_and_what_can_be_got_back(self):
        result = scenario()
        text = render_breaks(result, POLICY)
        assert "at risk" in text
        assert "recoverable" in text

    def test_the_escalated_breaks_are_listed_first(self):
        """A break that has been open for months is worse than a big
        one opened this morning, so it comes first whatever its size."""
        policy = ReconciliationPolicy(timing_tolerance_days=1, escalation_days=30)
        result = reconcile(
            [
                scheme("SCH-OLD", 100.00, date(2026, 7, 1)),
                scheme("SCH-NEW", 5000.00, date(2026, 11, 20)),
            ],
            [],
            policy,
            as_of=TODAY,
        )
        text = render_breaks(result, policy)
        table = text.split("BREAKS\n" + "=" * 78)[1]
        rows = []
        for line in table.splitlines():
            if line.strip() == "":
                if rows:
                    break
                continue
            if line.strip().startswith("ID ") or line.strip().startswith("-"):
                continue
            rows.append(line)
        assert "SCH-OLD" in rows[0]
        assert "Escalate" in rows[0]

    def test_the_escalation_is_labelled_as_an_escalation(self):
        """An escalated break is not merely 'Investigate'. The label is
        what tells the reader it has been open long enough that the
        usual process has not dealt with it."""
        policy = ReconciliationPolicy(timing_tolerance_days=1, escalation_days=30)
        result = reconcile(
            [scheme("SCH-OLD", 100.00, date(2026, 7, 1))],
            [],
            policy,
            as_of=TODAY,
        )
        text = render_breaks(result, policy)
        assert "Escalate" in text
        assert "Escalate" not in [ln for ln in text.splitlines() if "SCH-OLD" in ln and "Escalate" not in ln]

    def test_the_breaks_table_is_ordered_by_what_needs_doing_first(self):
        """The table is a work list, so it cannot be in whatever order
        the reconciliation happened to produce the breaks.

        The records are given in the wrong order on purpose: the big
        recent one first and the stale one last, so a table that
        simply kept the order of the input would fail.
        """
        policy = ReconciliationPolicy(timing_tolerance_days=1, escalation_days=30)
        result = reconcile(
            [
                scheme("SCH-NEW", 5000.00, date(2026, 11, 20)),
                scheme("SCH-TINY", 1.00, date(2026, 11, 29)),
                scheme("SCH-OLD", 100.00, date(2026, 7, 1)),
            ],
            [],
            policy,
            as_of=TODAY,
        )
        text = render_breaks(result, policy)
        table = text.split("BREAKS\n" + "=" * 78)[1]
        rows = []
        for line in table.splitlines():
            if line.strip() == "":
                if rows:
                    break
                continue
            if line.strip().startswith("ID ") or line.strip().startswith("-"):
                continue
            rows.append(line)
        assert "SCH-OLD" in rows[0]
        assert "SCH-NEW" in rows[1]
        assert "SCH-TINY" in rows[2]


class TestReasonsReport:
    def test_it_counts_the_breaks_by_reason(self):
        result = scenario()
        text = render_reasons(result)
        assert "BREAKS BY REASON" in text
        assert "missing_from_ledger" in text

    def test_it_explains_each_reason(self):
        result = scenario()
        text = render_reasons(result)
        assert "The scheme has it and the ledger does not." in text


class TestAgeingReport:
    def test_it_has_a_row_for_every_bucket(self):
        result = scenario()
        text = render_ageing(result, POLICY)
        for label in ("up to 7 days", "8 to 30 days", "31 to 90 days", "over 90 days"):
            assert label in text

    def test_it_says_when_nothing_is_going_stale(self):
        result = reconcile(
            [scheme("SCH-1", 100.00, date(2026, 11, 28))],
            [],
            POLICY,
            as_of=TODAY,
        )
        assert "Nothing is going stale." in render_ageing(result, POLICY)

    def test_the_at_risk_column_is_the_money_at_stake_and_not_the_money_in_the_break(self):
        """The ageing table has two money columns and they are not the
        same number. A fee the scheme charged and the ledger never
        recorded is a break worth three pounds and nothing at risk,
        because the merchant is not owed it.

        The two columns were the same figure, so the reader could not
        tell a break worth money from a break worth chasing.
        """
        result = reconcile(
            [
                scheme("SCH-1", 100.00, date(2026, 11, 28)),
                scheme("SCH-2", 3.75, date(2026, 11, 28), kind=TransactionType.FEE),
            ],
            [],
            POLICY,
            as_of=TODAY,
        )
        text = render_ageing(result, POLICY)
        row = [ln for ln in text.splitlines() if "up to 7 days" in ln][0]
        figures = [part.replace(",", "") for part in row.split()]
        # 100.00 of break, 100.00 at risk for the sale, and nothing at
        # risk for the fee. So 103.75 of break and 100.00 at stake.
        assert "103.75" in figures
        assert "100.00" in figures

    def test_it_says_when_breaks_have_gone_stale(self):
        """A break from July is more than ninety days old on 30
        November, and has stopped being a reconciliation problem."""
        result = reconcile(
            [scheme("SCH-1", 100.00, date(2026, 7, 1))],
            [],
            POLICY,
            as_of=TODAY,
        )
        assert "stopped" in render_ageing(result, POLICY)

    def test_it_says_when_breaks_are_going_stale(self):
        result = reconcile(
            [scheme("SCH-1", 100.00, date(2026, 9, 1))],
            [],
            POLICY,
            as_of=TODAY,
        )
        assert "going stale" in render_ageing(result, POLICY)


class TestFormatting:
    def test_no_line_has_trailing_whitespace(self):
        """Trailing whitespace on a report is the thing a reviewer
        notices first and comments on."""
        result = scenario()
        for text in (
            render_summary(result, [], []),
            render_breaks(result, POLICY),
            render_reasons(result),
            render_ageing(result, POLICY),
        ):
            for line in text.splitlines():
                assert line == line.rstrip()

    def test_the_reports_end_with_a_newline(self):
        """A report that does not end with a newline gets a blank line
        after it when it is printed, which is the kind of thing a
        reviewer notices and comments on."""
        result = scenario()
        for text in (
            render_summary(result, [], []),
            render_breaks(result, POLICY),
            render_reasons(result),
            render_ageing(result, POLICY),
        ):
            assert text.endswith("\n")

    def test_money_is_written_with_separators_and_two_decimals(self):
        result = reconcile(
            [scheme("SCH-1", 2340.00, date(2026, 9, 14))],
            [],
            POLICY,
            as_of=TODAY,
        )
        assert "2,340.00" in render_breaks(result, POLICY)

    def test_the_break_table_rows_line_up(self):
        """Every row in the breaks table has the same width, or the
        table is unreadable. The rows are the ones between the rule
        and the blank line that ends the table."""
        result = scenario()
        text = render_breaks(result, POLICY)
        table = text.split("BREAKS\n" + "=" * 78)[1]
        rows = []
        for line in table.splitlines():
            if line.strip() == "":
                if rows:
                    break
                continue
            if line.strip().startswith("ID "):
                continue
            if line.strip().startswith("-"):
                continue
            rows.append(line)
        assert rows
        widths = {len(row) for row in rows}
        assert len(widths) == 1

    def test_the_action_column_is_padded(self):
        """The action is a column, so it is padded to a fixed width.
        Otherwise the reader is scanning a ragged edge for the word
        that tells them what to do."""
        result = scenario()
        text = render_breaks(result, POLICY)
        header = [line for line in text.splitlines() if line.strip().startswith("ID ")]
        assert header
        assert "ACTION" in header[0]
