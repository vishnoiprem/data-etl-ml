"""What the reader sees.

The report is where numbers become advice. The rules it has to obey
are about the reader: every figure says which value it is, the duty
paid and the duty owed are two separate numbers, and a value the
authority rebuilds is not the same claim as one the authority accepts.
"""

from __future__ import annotations

import pytest

from cvl import Adjustments, Method, Policy, Severity, Status, Valuation, assess
from cvl.report import render_book, render_exposure, render_exposures, render_report


def make_valuation(**kwargs) -> Valuation:
    settings = {
        "valuation_id": "V-1",
        "description": "aluminium sheet coils",
        "related_party": False,
        "declared_unit_price": 100.0,
        "quantity": 1_000.0,
        "duty_rate": 0.10,
        "duty_paid": 10_000.0,
    }
    settings.update(kwargs)
    return Valuation(**settings)


def one(valuation: Valuation, policy: Policy | None = None) -> str:
    """The report of a book with one shipment."""
    book = assess((valuation,), policy or Policy())
    return "\n".join(render_exposure(book.exposures[0]))


def text_of(book) -> str:
    return render_book(book)


def _is_the_labelled_row(line: str, label: str) -> bool:
    """Whether a line is the report's row for this label.

    The report prints each figure on its own row, with the label
    padded out to a fixed width. The prose above the figures also
    names some of them, so a test that searches for a word can match
    the prose rather than the row. A row starts with the label
    itself, indented, and the label is followed by the padding.
    """
    stripped = line.strip()
    if not stripped.startswith(label):
        return False
    # The label is followed by padding, then the figure. Anything
    # else is prose that happens to mention the label.
    return stripped[len(label) :].startswith(" ")


class TestTheHeadline:
    """The figures at the top have to reconcile."""

    def test_the_headline_says_how_many_shipments_there_are(self):
        book = assess((make_valuation(),))

        assert "1 shipments" in text_of(book)

    def test_the_headline_says_how_many_are_worth_acting_on(self):
        book = assess((make_valuation(duty_paid=0.0),))

        assert "1 of them worth acting on" in text_of(book)

    def test_the_headline_carries_the_money_still_owed(self):
        book = assess((make_valuation(duty_paid=0.0),))

        assert "10,000.00 is still owed" in text_of(book)

    def test_the_headline_names_the_worst_severity(self):
        book = assess((make_valuation(duty_paid=0.0),))

        assert "the worst of them is critical" in text_of(book)

    def test_an_empty_book_says_so(self):
        assert "no shipments to look at" in text_of(assess(()))

    def test_the_count_of_shipments_and_the_count_of_problems_agree(self):
        clear = make_valuation(valuation_id="V-1", duty_paid=10_000.0)
        bad = make_valuation(valuation_id="V-2", duty_paid=0.0)
        book = assess((clear, bad))

        assert "2 shipments, 1 of them worth acting on" in text_of(book)


class TestTheValues:
    """Every figure says which value it is."""

    def test_the_declared_price_is_shown(self):
        report = one(make_valuation(declared_unit_price=100.0, quantity=1_000.0))

        assert "declared price" in report
        assert "100,000.00" in report

    def test_the_customs_value_is_shown(self):
        report = one(make_valuation())

        assert "customs value" in report

    def test_the_authority_value_is_shown(self):
        valuation = make_valuation(
            related_party=True, fair_unit_value=120.0, duty_paid=10_000.0
        )
        report = one(valuation)

        assert "the authority values it at" in report
        assert "120,000.00" in report

    def test_the_adjustments_are_shown_as_their_own_line(self):
        """A reader who cannot see the adjustments cannot check the
        customs value."""
        valuation = make_valuation(adjustments=Adjustments(royalties=50.0))
        report = one(valuation)

        assert "the authority adds" in report
        assert "50,000.00" in report

    def test_the_adjustments_are_on_a_line_of_their_own(self):
        """D13: the adjustments get a line to themselves.

        The reason text mentions the adjustments too, so a test that
        only looks for the figure cannot tell the line from the
        prose. The reader has to be able to point at the line and add
        it to the declared price.
        """
        valuation = make_valuation(adjustments=Adjustments(royalties=50.0))
        report = one(valuation)

        adjustments_line = [
            line for line in report.splitlines() if _is_the_labelled_row(line, "the authority adds")
        ]

        assert len(adjustments_line) == 1
        assert "50,000.00" in adjustments_line[0]

    def test_the_adjustments_line_sits_next_to_the_customs_value(self):
        """The reader checks the customs value by adding the two."""
        valuation = make_valuation(adjustments=Adjustments(royalties=50.0))
        report = one(valuation)

        lines = report.splitlines()
        adds = next(
            i for i, line in enumerate(lines) if _is_the_labelled_row(line, "the authority adds")
        )
        customs = next(
            i for i, line in enumerate(lines) if _is_the_labelled_row(line, "customs value")
        )

        assert customs == adds + 1

    def test_the_adjustments_are_hidden_when_there_are_none(self):
        report = one(make_valuation())

        assert "the authority adds" not in report

    def test_the_ratio_of_the_two_values_is_shown(self):
        valuation = make_valuation(
            related_party=True, fair_unit_value=120.0, duty_paid=10_000.0
        )
        report = one(valuation)

        assert "the authority over the customs value" in report
        assert "1.20x" in report

    def test_a_shipment_with_no_customs_value_has_no_ratio(self):
        """D8: there is no ratio against a value of nothing.

        Saying 1.00x would claim the two values are the same, and one
        of them is nothing.
        """
        valuation = make_valuation(
            declared_unit_price=0.0,
            resale_unit_price=25.0,
            resale_margin=0.30,
            duty_paid=0.0,
        )
        report = one(valuation)

        assert "no customs value" in report
        assert "1.00x" not in report


class TestTheMoney:
    """The duty paid and the duty owed are two numbers."""

    def test_the_duty_on_the_customs_value_is_shown(self):
        report = one(make_valuation(duty_rate=0.10))

        assert "duty at 10.0% on the customs value" in report
        assert "10,000.00" in report

    def test_the_duty_on_the_authority_value_is_shown(self):
        valuation = make_valuation(
            related_party=True, fair_unit_value=120.0, duty_paid=10_000.0
        )
        report = one(valuation)

        assert "duty at 10.0% on the authority value" in report
        assert "12,000.00" in report

    def test_the_duty_already_paid_is_shown(self):
        report = one(make_valuation(duty_paid=4_000.0))

        assert "duty already paid" in report
        assert "4,000.00" in report

    def test_what_is_still_owed_is_shown(self):
        report = one(make_valuation(duty_paid=4_000.0))

        assert "still owed" in report
        assert "6,000.00" in report

    def test_the_cover_is_shown_as_a_percentage(self):
        report = one(make_valuation(duty_paid=5_000.0))

        assert "the duty is covered by" in report
        assert "50.0%" in report

    def test_the_cover_is_shown_even_when_nothing_has_been_paid(self):
        """D9: the reader has to see that nothing has been paid."""
        report = one(make_valuation(duty_paid=0.0))

        assert "the duty is covered by" in report
        assert "0.0%" in report

    def test_the_reason_calls_it_the_duty_already_paid(self):
        """D19: the money is not a deposit.

        There is no deposit in a customs valuation. Calling the duty
        already paid a deposit tells the reader the money is held
        somewhere and will come back, which is a different thing from
        a duty that has been paid and will not.
        """
        report = one(make_valuation(duty_paid=10_000.0))

        assert "deposit" not in report

    def test_the_reason_with_adjustments_calls_it_the_duty_already_paid(self):
        """The other wording, on a shipment that has adjustments.

        The reason is built differently when the authority adds
        something to the declared price, so the wording has to be
        checked on both.
        """
        valuation = make_valuation(
            duty_paid=10_000.0,
            adjustments=Adjustments(royalties=50.0),
        )
        report = one(valuation)

        assert "deposit" not in report
        assert "duty already paid" in report

    def test_the_status_legend_does_not_call_the_duty_a_deposit(self):
        """D19: the legend has to use the same words as the report."""
        report = render_book(assess((make_valuation(duty_paid=10_000.0),)))

        assert "deposit" not in report

    def test_the_reason_does_not_claim_the_money_covers_a_duty_it_does_not(self):
        """D20: the reason has to agree with the figures.

        A part-paid duty is still owed, so the reason cannot say the
        money already paid covers the duty.
        """
        report = one(make_valuation(duty_paid=6_000.0))

        assert "4,000.00 is still owed" in report
        assert "covers the" not in report

    def test_the_reason_says_the_duty_already_paid_covers_the_duty(self):
        """The other side of the same rule."""
        report = one(make_valuation(duty_paid=10_000.0))

        assert "duty already paid" in report
        assert "covers the" in report


class TestTheAdvice:
    """What the report tells the reader to do."""

    def test_the_action_is_shown(self):
        report = one(make_valuation(duty_paid=0.0))

        assert "WHAT TO DO" in report

    def test_the_status_and_severity_are_shown(self):
        report = one(make_valuation(duty_paid=0.0))

        assert "status" in report
        assert "under_paid" in report
        assert "severity" in report
        assert "critical" in report

    def test_the_method_is_shown(self):
        """A value arrived at by the deductive method is a different
        claim from one arrived at by the transaction value."""
        report = one(make_valuation())

        assert "method used" in report
        assert "transaction_value" in report

    def test_a_related_shipment_says_so(self):
        report = one(make_valuation(related_party=True))

        assert "seller and buyer" in report
        assert "related" in report

    def test_an_unrelated_shipment_does_not_say_so(self):
        report = one(make_valuation(related_party=False))

        assert "seller and buyer" not in report

    def test_the_problems_are_listed_with_their_reason(self):
        book = assess((make_valuation(duty_paid=0.0),))

        assert "WHAT NEEDS ATTENTION" in render_book(book)
        assert "V-1" in render_book(book)

    def test_the_actions_are_listed_against_each_shipment(self):
        book = assess((make_valuation(duty_paid=0.0),))

        assert "WHAT TO DO" in render_book(book)
        assert "V-1" in render_book(book)

    def test_a_book_with_no_problems_says_nothing_needs_doing(self):
        book = assess((make_valuation(duty_paid=10_000.0),))

        assert "nothing here is worth acting on" in render_book(book)


class TestEveryShipment:
    """Every shipment the tool judges is shown somewhere."""

    def test_every_shipment_appears_in_the_full_report(self):
        first = make_valuation(valuation_id="V-1")
        second = make_valuation(valuation_id="V-2")
        book = assess((first, second))

        report = render_report(book)

        assert "V-1" in report
        assert "V-2" in report

    def test_every_shipment_appears_even_when_there_are_no_problems(self):
        book = assess((make_valuation(duty_paid=10_000.0),))

        assert "V-1" in render_exposures(book)

    def test_the_business_note_is_shown(self):
        report = one(make_valuation(note="our roofing line"))

        assert "our roofing line" in report


class TestTheLegends:
    """The reader is told what the words mean."""

    def test_every_status_is_explained(self):
        from cvl.report import STATUS_MEANINGS

        report = render_book(assess(()))
        for status, meaning in STATUS_MEANINGS:
            assert status.value in report
            assert meaning in report

    def test_every_severity_is_explained(self):
        from cvl.report import SEVERITY_MEANINGS

        report = render_book(assess(()))
        for severity, meaning in SEVERITY_MEANINGS:
            assert severity.value in report
            assert meaning in report

    def test_every_method_is_explained(self):
        from cvl.report import METHOD_MEANINGS

        report = render_book(assess(()))
        for method, meaning in METHOD_MEANINGS:
            assert method.value in report
            assert meaning in report

    def test_the_legends_are_told_to_the_reader(self):
        report = render_book(assess(()))

        assert "WHAT THE STATUSES MEAN" in report
        assert "WHAT THE SEVERITIES MEAN" in report
        assert "WHAT THE METHODS MEAN" in report


class TestTheFormatting:
    """The figures are written the way a business writes them."""

    def test_money_has_two_decimals(self):
        from cvl.report import money

        assert money(1234.5) == "1,234.50"

    def test_money_has_thousands_separators(self):
        from cvl.report import money

        assert money(1_234_567.0) == "1,234,567.00"

    def test_a_rate_is_shown_as_a_percentage(self):
        from cvl.report import _rate

        assert _rate(0.125) == "12.5%"


class TestTheConsistency:
    """The report and the engine have to agree."""

    def test_the_money_in_the_report_is_the_money_in_the_engine(self):
        valuation = make_valuation(related_party=True, fair_unit_value=120.0, duty_paid=1_000.0)
        book = assess((valuation,))
        exposure = book.exposures[0]
        report = "\n".join(render_exposure(exposure))

        assert f"{exposure.shortfall:,.2f}" in report
        assert f"{exposure.customs_value:,.2f}" in report
        assert f"{exposure.fair_value:,.2f}" in report

    def test_the_headline_shortfall_is_the_sum_of_the_shipments(self):
        first = make_valuation(valuation_id="V-1", duty_paid=0.0)
        second = make_valuation(valuation_id="V-2", duty_paid=0.0)
        book = assess((first, second))

        assert f"{book.total_shortfall:,.2f} is still owed" in render_book(book)
