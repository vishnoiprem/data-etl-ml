"""The report: what the reader sees.

These tests check that the page says what the tool found, and that it
does not say two contradictory things at once. A report that
contradicts itself cannot be checked against the business's own books.
"""

from __future__ import annotations

from datetime import date

from crw import (
    Book,
    DocumentKind,
    Entry,
    Policy,
    RiskKind,
    Severity,
    assess,
    render_book,
    render_entries,
    render_entry,
    render_report,
)

TODAY = date(2025, 12, 1)

FULL = frozenset(
    {
        DocumentKind.ENTRY,
        DocumentKind.INVOICE,
        DocumentKind.PACKING_LIST,
        DocumentKind.TRANSPORT,
    }
)


def an_entry(**overrides) -> Entry:
    """An entry the business made."""
    settings = {
        "entry_number": "CE-2024-0001",
        "entered_on": date(2024, 6, 1),
        "duty_paid": 100_000.0,
        "entry_value": 1_000_000.0,
        "held": FULL,
        "missing": frozenset(),
    }
    settings.update(overrides)
    return Entry(**settings)


def a_policy(**overrides) -> Policy:
    """The business's own assumptions."""
    settings = {
        "retention_days": 1825,
        "challenge_rate": 0.10,
        "reconstruction_cost_rate": 0.05,
        "penalty_rate": 0.25,
        "critical_value": 1_000.0,
        "high_value": 250.0,
        "medium_value": 50.0,
        "as_at": TODAY,
    }
    settings.update(overrides)
    return Policy(**settings)


def a_book(**overrides) -> Book:
    """A book with one entry in it."""
    settings = {
        "entries": (an_entry(),),
        "policy": a_policy(),
    }
    settings.update(overrides)
    return Book(**settings)


def one(book: Book | None = None):
    """Judge the one entry in the book."""
    book = book if book is not None else a_book()
    return assess(book)[0]


def text_of(assessment) -> str:
    """The block for one entry, as a string."""
    return "\n".join(render_entry(assessment, a_policy()))


def _is_the_labelled_row(text: str, label: str) -> list[str]:
    """The rows on the page that carry the given label."""
    return [line for line in text.splitlines() if line.strip().startswith(label)]


def _figure_on(line: str) -> str:
    """The figure on a labelled row."""
    return line.split()[-1]


class TestTheEntryBlock:
    """What one entry's block says."""

    def test_the_block_names_the_entry(self):
        assert "CE-2024-0001" in text_of(one())

    def test_the_block_gives_the_date_it_was_made(self):
        assert "2024-06-01" in text_of(one())

    def test_the_block_gives_the_duty_paid(self):
        rows = _is_the_labelled_row(text_of(one()), "duty paid")
        assert rows
        assert _figure_on(rows[0]) == "100,000.00"

    def test_the_block_gives_the_days_remaining(self):
        rows = _is_the_labelled_row(text_of(one()), "days remaining")
        assert rows
        assert _figure_on(rows[0]) == "1277"

    def test_the_block_gives_the_money_at_risk(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        rows = _is_the_labelled_row(text_of(one(a_book(entries=(entry,)))), "at risk")
        assert rows
        assert _figure_on(rows[0]) == "2,250.00"

    def test_the_block_gives_the_cost_of_putting_it_right(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        rows = _is_the_labelled_row(
            text_of(one(a_book(entries=(entry,)))), "to put it right"
        )
        assert rows
        assert _figure_on(rows[0]) == "4,500.00"

    def test_the_block_says_no_risk_on_a_clean_entry(self):
        assert "risk                none" in text_of(one())


class TestTheRisks:
    """What the block says about each risk."""

    def test_the_block_names_the_risk(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        assert "records_missing" in text_of(one(a_book(entries=(entry,))))

    def test_the_block_gives_the_reason(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        text = text_of(one(a_book(entries=(entry,))))
        assert "not on file" in text

    def test_the_block_gives_the_action(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        text = text_of(one(a_book(entries=(entry,))))
        assert "Reconstruct" in text

    def test_the_block_shows_every_risk(self):
        entry = an_entry(
            relied_on_ruling=True,
            held=frozenset(
                {DocumentKind.ENTRY, DocumentKind.INVOICE, DocumentKind.TRANSPORT}
            ),
            missing=frozenset({DocumentKind.RULING}),
        )
        text = text_of(one(a_book(entries=(entry,))))
        assert "records_missing" in text
        assert "ruling_not_held" in text

    def test_an_expired_entry_does_not_carry_a_missing_record_risk(self):
        # The entry cannot be challenged, so there is nothing to
        # reconstruct and nothing to answer for.
        entry = an_entry(
            entered_on=date(2015, 1, 1),
            held=frozenset({DocumentKind.ENTRY}),
            missing=frozenset({DocumentKind.INVOICE}),
        )
        text = text_of(one(a_book(entries=(entry,))))
        assert "records_missing" not in text
        assert "expired" in text

    def test_an_expired_entry_does_not_carry_a_lost_ruling_risk(self):
        entry = an_entry(
            entered_on=date(2015, 1, 1),
            relied_on_ruling=True,
            held=frozenset({DocumentKind.ENTRY}),
            missing=frozenset({DocumentKind.RULING}),
        )
        text = text_of(one(a_book(entries=(entry,))))
        assert "ruling_not_held" not in text


class TestTheBook:
    """The book at the top of the page."""

    def test_the_book_says_how_many_entries_there_are(self):
        book = a_book()
        assert "1 entries in the book" in render_book(assess(book))

    def test_the_book_says_how_many_cannot_be_defended(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,))
        assert "1 of them cannot be defended as they stand" in render_book(assess(book))

    def test_a_clean_book_has_nothing_it_cannot_defend(self):
        book = a_book()
        assert "0 of them cannot be defended as they stand" in render_book(assess(book))

    def test_the_book_gives_the_worst_severity(self):
        book = a_book()
        assert "the worst of them is" in render_book(assess(book))

    def test_the_book_reports_the_money_at_risk(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,))
        assert "2,250.00 is at risk" in render_book(assess(book))

    def test_the_book_reports_the_cost_of_putting_it_right(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,))
        assert "4,500.00 is what it would cost" in render_book(assess(book))

    def test_the_book_leads_with_the_money_at_risk(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,))
        book_text = render_book(assess(book))
        assert book_text.index("is at risk") < book_text.index(
            "is what it would cost"
        )

    def test_the_book_lists_what_needs_attention(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,))
        assert "WHAT NEEDS ATTENTION" in render_book(assess(book))
        assert "CE-2024-0001" in render_book(assess(book))

    def test_the_attention_row_shows_the_money_at_stake(self):
        # The defect: the row showed the duty on the entry while the
        # severity followed the money at stake, so the reader could
        # not tell which figure the severity was about.
        entry = an_entry(duty_paid=500_000.0, missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,))
        book_text = render_book(assess(book))
        attention = book_text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "11,250.00" in attention
        assert "500,000.00" not in attention

    def test_the_book_says_what_to_do(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,))
        assert "WHAT TO DO" in render_book(assess(book))

    def test_the_book_shows_every_action(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,))
        book_text = render_book(assess(book))
        todo = book_text.split("WHAT TO DO")[1].split("WHAT THE RISKS MEAN")[0]
        assert "Reconstruct" in todo

    def test_a_book_with_no_risks_lists_nothing_under_the_heading(self):
        # A heading with nothing under it says there is work to do when
        # there is not.
        book = a_book()
        book_text = render_book(assess(book))
        attention = book_text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "CE-2024-0001" not in attention

    def test_an_expired_entry_is_still_listed(self):
        # An expired entry is worth knowing about: the records should
        # be disposed of deliberately. It has no money at stake on it,
        # so it would be dropped if the list were sorted by exposure.
        entry = an_entry(entered_on=date(2015, 1, 1))
        book = a_book(entries=(entry,))
        book_text = render_book(assess(book))
        attention = book_text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "CE-2024-0001" in attention

    def test_the_attention_list_carries_the_entry_number(self):
        entry = an_entry(entered_on=date(2015, 1, 1))
        book = a_book(entries=(entry,))
        book_text = render_book(assess(book))
        attention = book_text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "expired" in attention


class TestEveryEntryIsShown:
    """Nothing is dropped from the page."""

    def test_every_entry_appears_in_the_report(self):
        entries = (
            an_entry(entry_number="one"),
            an_entry(entry_number="two"),
            an_entry(entry_number="three"),
        )
        book = a_book(entries=entries)
        text = render_report(assess(book), book.policy)
        for entry in entries:
            assert entry.entry_number in text

    def test_the_report_ends_with_the_entries(self):
        book = a_book()
        assert "THE ENTRIES" in render_report(assess(book), book.policy)

    def test_the_entries_render_the_same_blocks(self):
        entries = (an_entry(entry_number="one"), an_entry(entry_number="two"))
        book = a_book(entries=entries)
        text = render_entries(assess(book), book.policy)
        assert "one" in text
        assert "two" in text


class TestTheMeanings:
    """The explanations on the page."""

    def test_the_risks_are_explained(self):
        book = a_book()
        book_text = render_book(assess(book))
        for kind in RiskKind:
            assert kind.value in book_text

    def test_the_severities_are_explained(self):
        book = a_book()
        book_text = render_book(assess(book))
        severities = book_text.split("WHAT THE SEVERITIES MEAN")[1]
        for severity in ("critical", "high", "medium", "low", "none"):
            assert severity in severities

    def test_the_severities_have_their_own_heading(self):
        book = a_book()
        assert "WHAT THE SEVERITIES MEAN" in render_book(assess(book))


class TestThePageDoesNotContradictItself:
    """A page that contradicts itself cannot be checked."""

    def test_the_money_on_the_page_adds_up_to_the_headline(self):
        entries = (
            an_entry(entry_number="A", missing=frozenset({DocumentKind.INVOICE})),
            an_entry(entry_number="B", missing=frozenset({DocumentKind.INVOICE})),
        )
        book = a_book(entries=entries)
        assessments = assess(book)
        expected = sum(assessment.exposure for assessment in assessments)
        assert f"{expected:,.2f} is at risk" in render_book(assessments)

    def test_an_expired_entry_is_not_reported_as_money_at_risk(self):
        # The defect: an entry that could no longer be challenged was
        # still reported as money at risk.
        entry = an_entry(entered_on=date(2015, 1, 1), missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,))
        assert "0.00 is at risk" in render_book(assess(book))

    def test_an_entry_with_nothing_at_risk_is_not_ranked_as_critical(self):
        # The defect: the severity followed the duty on the entry, so
        # an expired entry on a big shipment outranked an entry with
        # a missing invoice. The two entries are the same size on
        # purpose: the only thing that tells them apart is the money
        # actually at stake.
        expired = an_entry(entry_number="A", duty_paid=500_000.0, entered_on=date(2015, 1, 1))
        missing = an_entry(
            entry_number="B",
            duty_paid=500_000.0,
            missing=frozenset({DocumentKind.INVOICE}),
        )
        book = a_book(entries=(expired, missing))
        assessments = {a.entry.entry_number: a for a in assess(book)}
        assert assessments["A"].exposure == 0.0
        assert assessments["A"].severity is Severity.LOW
        assert assessments["B"].severity is Severity.CRITICAL

    def test_an_expired_entry_is_not_ranked_above_a_missing_record(self):
        # The two entries are the same size, so the order between them
        # is decided by the money at stake and nothing else.
        expired = an_entry(entry_number="A", duty_paid=500_000.0, entered_on=date(2015, 1, 1))
        missing = an_entry(
            entry_number="B",
            duty_paid=500_000.0,
            missing=frozenset({DocumentKind.INVOICE}),
        )
        book = a_book(entries=(expired, missing))
        book_text = render_book(assess(book))
        attention = book_text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert attention.index("B") < attention.index("A")

    def test_the_report_puts_the_risk_first_and_the_reconstruction_second(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,))
        block = text_of(one(book))
        assert block.index("at risk") < block.index("to put it right")
