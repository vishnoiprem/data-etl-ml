"""The judgement.

What the records on file mean for each entry. These tests pin the
rules, and the rules are the ones the authority applies -- not the
ones that are convenient.
"""

from __future__ import annotations

from datetime import date

import pytest

from crw import (
    Book,
    DocumentKind,
    Entry,
    Policy,
    RiskKind,
    Severity,
    assess,
    risk_counts,
    total_exposure,
    total_reconstruction,
    worst_severity,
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


def kinds_of(assessment) -> set[RiskKind]:
    """The kinds of risk on an assessment."""
    return {risk.kind for risk in assessment.risks}


class TestTheMissingRecords:
    """What counts as missing."""

    def test_a_record_the_business_says_is_missing_is_missing(self):
        entry = an_entry(missing=frozenset({DocumentKind.PACKING_LIST}))
        book = a_book(entries=(entry,))
        assert RiskKind.RECORDS_MISSING in kinds_of(one(book))

    def test_a_record_the_business_declared_missing_counts_even_if_not_needed(self):
        # The defect: the tool only counted the records on its own list
        # of what an entry needs, so a record the business had said
        # was gone was silently ignored.
        entry = an_entry(
            missing=frozenset({DocumentKind.PACKING_LIST}),
            held=frozenset({DocumentKind.ENTRY, DocumentKind.INVOICE, DocumentKind.TRANSPORT}),
        )
        book = a_book(entries=(entry,))
        assert RiskKind.RECORDS_MISSING in kinds_of(one(book))

    def test_a_needed_record_that_was_never_held_is_missing(self):
        entry = an_entry(held=frozenset({DocumentKind.ENTRY}))
        book = a_book(entries=(entry,))
        assert RiskKind.RECORDS_MISSING in kinds_of(one(book))

    def test_an_entry_with_all_its_records_has_no_missing_risk(self):
        book = a_book()
        assert RiskKind.RECORDS_MISSING not in kinds_of(one(book))

    def test_a_missing_record_says_which_it_is(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,))
        risks = [r for r in one(book).risks if r.kind is RiskKind.RECORDS_MISSING]
        assert "invoice" in risks[0].reason_text

    def test_the_risk_says_how_long_the_authority_can_still_ask(self):
        entry = an_entry(
            entered_on=date(2024, 6, 1), missing=frozenset({DocumentKind.INVOICE})
        )
        book = a_book(entries=(entry,))
        risks = [r for r in one(book).risks if r.kind is RiskKind.RECORDS_MISSING]
        assert "days" in risks[0].reason_text


class TestTheRuling:
    """A ruling the business relied on and no longer holds."""

    def test_a_ruling_the_business_relied_on_is_needed(self):
        entry = an_entry(relied_on_ruling=True)
        assert DocumentKind.RULING in entry.records_needed()

    def test_an_entry_that_did_not_rely_on_a_ruling_does_not_need_one(self):
        entry = an_entry()
        assert DocumentKind.RULING not in entry.records_needed()

    def test_a_lost_ruling_is_a_risk(self):
        entry = an_entry(
            relied_on_ruling=True,
            held=frozenset(
                {DocumentKind.ENTRY, DocumentKind.INVOICE, DocumentKind.TRANSPORT}
            ),
        )
        book = a_book(entries=(entry,))
        assert RiskKind.RULING_NOT_HELD in kinds_of(one(book))

    def test_a_held_ruling_is_not_a_risk(self):
        entry = an_entry(
            relied_on_ruling=True,
            held=frozenset(
                {
                    DocumentKind.ENTRY,
                    DocumentKind.INVOICE,
                    DocumentKind.TRANSPORT,
                    DocumentKind.RULING,
                }
            ),
        )
        book = a_book(entries=(entry,))
        assert RiskKind.RULING_NOT_HELD not in kinds_of(one(book))

    def test_a_lost_ruling_cannot_be_reconstructed(self):
        # The defect: the action told the business to reconstruct the
        # missing records, but a ruling is issued by the authority. It
        # has to be found or replaced, not rebuilt.
        entry = an_entry(
            relied_on_ruling=True,
            held=frozenset(
                {DocumentKind.ENTRY, DocumentKind.INVOICE, DocumentKind.TRANSPORT}
            ),
        )
        book = a_book(entries=(entry,))
        risks = [r for r in one(book).risks if r.kind is RiskKind.RECORDS_MISSING]
        assert "Reconstruct" not in risks[0].action_text


class TestTheExpiry:
    """The clock on the records."""

    def test_an_old_entry_has_fallen_out_of_time(self):
        entry = an_entry(entered_on=date(2015, 1, 1))
        book = a_book(entries=(entry,))
        assert RiskKind.EXPIRED in kinds_of(one(book))

    def test_a_recent_entry_has_not_fallen_out_of_time(self):
        book = a_book()
        assert RiskKind.EXPIRED not in kinds_of(one(book))

    def test_an_expired_entry_says_how_long_ago(self):
        entry = an_entry(entered_on=date(2015, 1, 1))
        book = a_book(entries=(entry,))
        risks = [r for r in one(book).risks if r.kind is RiskKind.EXPIRED]
        assert "days ago" in risks[0].reason_text

    def test_an_entry_coming_out_of_time_is_flagged(self):
        entry = an_entry(entered_on=date(2021, 1, 1))
        book = a_book(entries=(entry,))
        assert RiskKind.NEAR_EXPIRY in kinds_of(one(book))

    def test_the_near_expiry_says_how_long_is_left(self):
        entry = an_entry(entered_on=date(2021, 1, 1))
        book = a_book(entries=(entry,))
        risks = [r for r in one(book).risks if r.kind is RiskKind.NEAR_EXPIRY]
        assert "days" in risks[0].reason_text

    def test_the_retention_window_is_the_businesss_to_set(self):
        entry = an_entry(entered_on=date(2024, 6, 1))
        short = a_book(entries=(entry,), policy=a_policy(retention_days=30))
        long = a_book(entries=(entry,), policy=a_policy(retention_days=10_000))
        assert RiskKind.EXPIRED in kinds_of(one(short))
        assert RiskKind.EXPIRED not in kinds_of(one(long))


class TestTheExposure:
    """What a challenge costs."""

    def test_an_entry_with_no_missing_records_has_no_exposure(self):
        book = a_book()
        assert one(book).exposure == 0.0

    def test_a_missing_record_costs_something(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,))
        assert one(book).exposure > 0.0

    def test_the_exposure_is_the_penalty_times_the_chance_of_being_asked(self):
        entry = an_entry(duty_paid=100_000.0, missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,), policy=a_policy(challenge_rate=0.10))
        # The invoice is the hardest of the business's own records to
        # replace, so it sets the whole penalty at 90% of the duty.
        expected = 100_000.0 * 0.25 * 0.90 * 0.10
        assert one(book).exposure == pytest.approx(expected)

    def test_the_chance_of_being_asked_is_the_businesss_to_set(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        never = a_book(entries=(entry,), policy=a_policy(challenge_rate=0.0))
        always = a_book(entries=(entry,), policy=a_policy(challenge_rate=1.0))
        assert one(never).exposure == 0.0
        assert one(always).exposure > one(never).exposure

    def test_a_harder_missing_record_costs_more(self):
        invoice = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        packing = an_entry(missing=frozenset({DocumentKind.PACKING_LIST}))
        assert one(a_book(entries=(invoice,))).exposure > one(
            a_book(entries=(packing,))
        ).exposure

    def test_the_hardest_missing_record_sets_the_penalty(self):
        # Two records are missing. The invoice is much harder to
        # replace than the packing list, so the penalty is set by the
        # invoice -- not averaged between the two, and not set by the
        # easier one.
        both = an_entry(
            missing=frozenset({DocumentKind.INVOICE, DocumentKind.PACKING_LIST})
        )
        invoice_only = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(both,))
        assert one(book).exposure == pytest.approx(
            one(a_book(entries=(invoice_only,))).exposure
        )

    def test_an_expired_entry_carries_no_exposure(self):
        # The defect: an entry that could no longer be challenged was
        # still reported as money at risk.
        entry = an_entry(entered_on=date(2015, 1, 1), missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,))
        assert one(book).exposure == 0.0

    def test_an_expired_entry_costs_nothing_to_put_right(self):
        entry = an_entry(entered_on=date(2015, 1, 1), missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,))
        assert one(book).reconstruction_cost == 0.0

    def test_the_exposure_and_the_reconstruction_are_kept_apart(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,))
        assessment = one(book)
        assert assessment.exposure != assessment.reconstruction_cost

    def test_the_reconstruction_cost_is_the_businesss_to_set(self):
        entry = an_entry(missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,), policy=a_policy(reconstruction_cost_rate=0.20))
        expected = 100_000.0 * 0.20 * 0.90
        assert one(book).reconstruction_cost == pytest.approx(expected)

    def test_a_penalty_is_not_charged_on_an_expired_entry(self):
        entry = an_entry(entered_on=date(2015, 1, 1), missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,))
        assert total_exposure(assess(book)) == 0.0


class TestTheOpenEntry:
    """An entry the authority has not finished with."""

    def test_an_open_entry_is_flagged(self):
        entry = an_entry(closed=False)
        book = a_book(entries=(entry,))
        assert RiskKind.ENTRY_OPEN in kinds_of(one(book))

    def test_a_closed_entry_is_not_flagged(self):
        book = a_book()
        assert RiskKind.ENTRY_OPEN not in kinds_of(one(book))

    def test_an_open_entry_says_the_clock_has_not_started(self):
        entry = an_entry(closed=False)
        book = a_book(entries=(entry,))
        risks = [r for r in one(book).risks if r.kind is RiskKind.ENTRY_OPEN]
        assert "clock" in risks[0].reason_text


class TestTheSeverity:
    """How much an entry is worth worrying about."""

    def test_the_severity_follows_the_money_at_stake(self):
        # The defect: the severity followed the duty on the entry, so
        # an entry with nothing at risk on it -- one that had expired,
        # or one merely coming out of time -- could outrank an entry
        # with a missing invoice.
        entry = an_entry(duty_paid=500_000.0, entered_on=date(2021, 1, 1))
        book = a_book(entries=(entry,))
        assert one(book).severity is Severity.LOW

    def test_an_entry_with_a_lot_at_stake_is_critical(self):
        entry = an_entry(duty_paid=1_000_000.0, missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(entry,))
        assert one(book).severity is Severity.CRITICAL

    def test_an_entry_with_no_risks_has_no_severity(self):
        book = a_book()
        assert one(book).severity is Severity.NONE

    def test_the_severity_bands_are_the_businesss_to_set(self):
        entry = an_entry(duty_paid=100_000.0, missing=frozenset({DocumentKind.INVOICE}))
        generous = a_book(entries=(entry,), policy=a_policy(critical_value=1.0))
        tight = a_book(entries=(entry,), policy=a_policy(critical_value=10_000_000.0))
        assert one(generous).severity is Severity.CRITICAL
        assert one(tight).severity is not Severity.CRITICAL


class TestTheBook:
    """The book as a whole."""

    def test_the_book_totals_the_exposure(self):
        first = an_entry(entry_number="A", missing=frozenset({DocumentKind.INVOICE}))
        second = an_entry(entry_number="B", missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(first, second))
        expected = sum(assessment.exposure for assessment in assess(book))
        assert total_exposure(assess(book)) == pytest.approx(expected)

    def test_the_book_totals_the_reconstruction(self):
        first = an_entry(entry_number="A", missing=frozenset({DocumentKind.INVOICE}))
        second = an_entry(entry_number="B", missing=frozenset({DocumentKind.INVOICE}))
        book = a_book(entries=(first, second))
        expected = sum(assessment.reconstruction_cost for assessment in assess(book))
        assert total_reconstruction(assess(book)) == pytest.approx(expected)

    def test_the_worst_severity_is_the_worst_in_the_book(self):
        small = an_entry(entry_number="A", duty_paid=10_000.0)
        big = an_entry(
            entry_number="B",
            duty_paid=1_000_000.0,
            missing=frozenset({DocumentKind.INVOICE}),
        )
        book = a_book(entries=(small, big))
        assert worst_severity(assess(book)) is Severity.CRITICAL

    def test_the_counts_add_up_to_the_entries(self):
        entries = (
            an_entry(entry_number="A", missing=frozenset({DocumentKind.INVOICE})),
            an_entry(entry_number="B", entered_on=date(2015, 1, 1)),
        )
        book = a_book(entries=entries)
        counts = risk_counts(assess(book))
        assert counts[RiskKind.RECORDS_MISSING] == 1
        assert counts[RiskKind.EXPIRED] == 1
