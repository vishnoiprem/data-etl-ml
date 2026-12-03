"""What the reader sees.

The report is what the tool is for. These tests are about the things
that would mislead a reader: a total that does not say what it covers,
a credit labelled one way and told to do another, and a figure that is
not available on a credit where it cannot be.
"""

from __future__ import annotations

from datetime import date

from dlc import (
    Book,
    Credit,
    DocumentKind,
    Policy,
    Presentation,
    PresentedDocument,
    Resolution,
    assess,
    render_book,
    render_credit,
    render_report,
)


def make_credit(
    credit_number: str,
    amount: float,
    expiry: date = date(2026, 6, 30),
    latest_shipment: date = date(2026, 4, 1),
    required_documents: tuple[DocumentKind, ...] = (
        DocumentKind.INVOICE,
        DocumentKind.BILL_OF_LADING,
    ),
) -> Credit:
    """A credit the tests can vary."""
    return Credit(
        credit_number=credit_number,
        amount=amount,
        expiry=expiry,
        latest_shipment=latest_shipment,
        required_documents=required_documents,
        required_wording={},
        required_port=None,
        goods_description="Test goods",
    )


def make_presentation(
    credit: Credit,
    documents: tuple[PresentedDocument, ...],
    presented_on: date = date(2026, 4, 15),
    shipped_on: date | None = date(2026, 4, 1),
) -> Presentation:
    """A presentation the tests can vary."""
    return Presentation(
        credit=credit,
        documents=documents,
        presented_on=presented_on,
        shipped_on=shipped_on,
    )


def clean_documents(amount: float) -> tuple[PresentedDocument, ...]:
    """The documents a clean presentation carries."""
    return (
        PresentedDocument(
            kind=DocumentKind.INVOICE, dated_on=date(2026, 4, 2), amount=amount
        ),
        PresentedDocument(
            kind=DocumentKind.BILL_OF_LADING, dated_on=date(2026, 4, 1)
        ),
    )


def discrepant_documents(amount: float) -> tuple[PresentedDocument, ...]:
    """The documents a presentation with a wrong invoice carries."""
    return (
        PresentedDocument(
            kind=DocumentKind.INVOICE,
            dated_on=date(2026, 4, 2),
            amount=amount + 2_500.0,
        ),
        PresentedDocument(
            kind=DocumentKind.BILL_OF_LADING, dated_on=date(2026, 4, 1)
        ),
    )


def build_book() -> Book:
    """A book with one of everything."""
    clean = make_presentation(
        make_credit("LC-RPT-0001", 180_000.0), clean_documents(180_000.0)
    )
    waived = make_presentation(
        make_credit("LC-RPT-0002", 320_000.0), discrepant_documents(320_000.0)
    )
    dead = make_presentation(
        make_credit("LC-RPT-0003", 265_000.0, expiry=date(2026, 3, 31)),
        clean_documents(265_000.0),
        presented_on=date(2026, 4, 15),
    )
    small = make_presentation(
        make_credit("LC-RPT-0004", 12_000.0), discrepant_documents(12_000.0)
    )
    late = make_presentation(
        make_credit("LC-RPT-0005", 95_000.0, latest_shipment=date(2026, 4, 1)),
        clean_documents(95_000.0),
        shipped_on=date(2026, 4, 12),
    )
    return Book(
        presentations=(clean, waived, dead, small, late), policy=Policy()
    )


class TestTheHeadline:
    """The top of the page."""

    def test_it_counts_the_credits(self):
        assessments = assess(build_book())
        text = render_book(assessments)
        assert f"{len(assessments)} credits presented" in text

    def test_it_counts_the_credits_that_cannot_be_presented(self):
        assessments = assess(build_book())
        dead = sum(1 for a in assessments if not a.presentable)
        text = render_book(assessments)
        assert f"{dead} of them cannot be presented at all" in text

    def test_it_counts_the_clean_credits(self):
        assessments = assess(build_book())
        clean = sum(1 for a in assessments if a.resolution is Resolution.PROCEED)
        text = render_book(assessments)
        assert f"{clean} of them are clean" in text

    def test_the_totals_say_how_many_credits_they_cover(self):
        """A total without a population is a number the reader has to
        guess at.

        The two totals are two answers to the same question, so they
        are about the same credits, and the report says how many those
        are.
        """
        assessments = assess(build_book())
        open_count = sum(
            1 for a in assessments if a.presentable and a.discrepancies
        )
        text = render_book(assessments)
        assert f"is what it costs to pay the {open_count} discrepant credits" in text
        assert f"is what it costs to get the same {open_count} credits" in text

    def test_the_two_totals_are_about_the_same_credits(self):
        """The smaller one must not be smaller because it left credits
        out.
        """
        assessments = assess(build_book())
        open_count = sum(
            1 for a in assessments if a.presentable and a.discrepancies
        )
        text = render_book(assessments)
        lines = [line for line in text.splitlines() if "is what it costs" in line]
        assert len(lines) == 2
        for line in lines:
            assert f"{open_count} discrepant credits" in line or (
                f"same {open_count} credits" in line
            )

    def test_it_does_not_count_a_credit_that_cannot_be_presented_in_the_totals(
        self,
    ):
        """There is nothing to pay and nothing to waive on it, so it
        cannot be in either figure.
        """
        assessments = assess(build_book())
        dead = [a for a in assessments if not a.presentable]
        assert len(dead) == 1
        assert dead[0].pay_now_cost > 0.0
        open_count = sum(
            1 for a in assessments if a.presentable and a.discrepancies
        )
        text = render_book(assessments)
        assert f"the {open_count} discrepant credits" in text

    def test_it_names_the_worst_severity(self):
        text = render_book(assess(build_book()))
        assert "the worst of them is high" in text

    def test_it_lists_the_discrepancies_it_found(self):
        text = render_book(assess(build_book()))
        assert "the discrepancies on the book are:" in text


class TestTheAttentionList:
    """The credits the reader should open."""

    def test_it_lists_the_discrepant_credits(self):
        text = render_book(assess(build_book()))
        assert "LC-RPT-0002" in text
        assert "LC-RPT-0004" in text

    def test_it_does_not_list_the_clean_credits(self):
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "LC-RPT-0001" not in attention

    def test_the_figure_beside_a_credit_is_the_face_value_of_the_credit(self):
        """One measure on every credit.

        The cost of paying early is a small percentage of the credit
        by construction, and it is not available at all on a credit
        the bank will refuse, so it cannot be the number the reader
        weighs a credit by.
        """
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "320,000.00" in attention
        assert "265,000.00" in attention

    def test_it_says_what_to_do_about_each_credit(self):
        text = render_book(assess(build_book()))
        assert "get it waived" in text
        assert "pay now" in text
        assert "do not present it" in text

    def test_the_credits_are_in_the_worst_first(self):
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        positions = [
            attention.index("LC-RPT-0002"),
            attention.index("LC-RPT-0003"),
            attention.index("LC-RPT-0004"),
        ]
        assert positions == sorted(positions)


class TestWhatToDo:
    """The instructions."""

    def test_it_gives_the_reason_and_the_action(self):
        text = render_book(assess(build_book()))
        assert "WHAT TO DO" in text
        assert text.count("WHAT TO DO        ") >= 2

    def test_it_explains_why_the_credit_cannot_be_presented(self):
        text = render_book(assess(build_book()))
        assert "nothing left to waive this against" in text

    def test_it_explains_the_waiver_deadline(self):
        text = render_book(assess(build_book()))
        assert "do it before" in text


class TestTheCreditBlock:
    """One credit's own block."""

    def _block(self, credit_number: str) -> list[str]:
        assessments = assess(build_book())
        for assessment in assessments:
            if assessment.presentation.credit.credit_number == credit_number:
                return render_credit(assessment, Policy())
        raise AssertionError(f"no credit {credit_number}")

    def test_it_shows_the_amount_and_the_dates(self):
        block = self._block("LC-RPT-0001")
        text = "\n".join(block)
        assert "180,000.00" in text
        assert "2026-06-30" in text
        assert "2026-04-15" in text

    def test_it_says_what_to_do(self):
        block = self._block("LC-RPT-0002")
        text = "\n".join(block)
        assert "verdict          get it waived" in text

    def test_a_clean_credit_costs_nothing_either_way(self):
        """Nothing pulled forward, nothing waived.

        A clean credit is paid on the credit's own terms, so putting a
        pull-forward cost on it would be a cost the business cannot
        incur.
        """
        block = self._block("LC-RPT-0001")
        text = "\n".join(block)
        assert "pay now          0.00" in text
        assert "get it waived    0.00" in text

    def test_a_credit_that_cannot_be_presented_does_not_show_a_cost(self):
        """Neither of the two ways out is available on it.

        Printing the two costs anyway would put two figures on a
        credit where neither of the two things they price is
        available.
        """
        block = self._block("LC-RPT-0003")
        text = "\n".join(block)
        assert "pay now          not available" in text
        assert "get it waived    not available" in text

    def test_a_credit_that_cannot_be_presented_says_so(self):
        block = self._block("LC-RPT-0003")
        text = "\n".join(block)
        assert "verdict          do not present it" in text

    def test_a_clean_credit_says_it_has_no_discrepancies(self):
        block = self._block("LC-RPT-0001")
        text = "\n".join(block)
        assert "discrepancy         none" in text

    def test_a_discrepant_credit_lists_its_discrepancies(self):
        block = self._block("LC-RPT-0002")
        text = "\n".join(block)
        assert "discrepancy         mismatch" in text


class TestTheWholeReport:
    """The whole page."""

    def test_it_has_every_heading(self):
        text = render_report(assess(build_book()), Policy())
        for heading in (
            "LETTER OF CREDIT DISCREPANCY EXPOSURE",
            "WHAT NEEDS ATTENTION",
            "WHAT TO DO",
            "WHAT THE DISCREPANCIES MEAN",
            "WHAT THE SEVERITIES MEAN",
            "THE CREDITS",
        ):
            assert heading in text

    def test_it_explains_every_discrepancy_kind(self):
        text = render_report(assess(build_book()), Policy())
        for kind in ("missing_document", "mismatch", "expired", "late_shipment"):
            assert kind in text

    def test_it_explains_every_severity(self):
        text = render_report(assess(build_book()), Policy())
        for severity in ("critical", "high", "medium", "low", "none"):
            assert severity in text

    def test_every_credit_gets_a_block(self):
        text = render_report(assess(build_book()), Policy())
        for number in ("LC-RPT-0001", "LC-RPT-0002", "LC-RPT-0003", "LC-RPT-0004"):
            assert number in text

    def test_an_empty_book_does_not_crash(self):
        text = render_report(assess(Book(presentations=(), policy=Policy())), Policy())
        assert "0 credits presented" in text
