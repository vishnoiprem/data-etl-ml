"""What the reader sees.

The report is what the tool is for. These tests are about the things
that would mislead a reader: a total that does not say what it covers,
a change order labelled one way and told to do another, and a figure
that is not available on a change order where it cannot be.
"""

from __future__ import annotations

from datetime import date

import pytest

from cho import (
    Book,
    ChangeLine,
    ChangeOrder,
    CoStatus,
    Contract,
    ContractLine,
    CostCategory,
    Payment,
    Policy,
    Severity,
    assess,
    render_book,
    render_change_order,
    render_report,
)


def make_contract() -> Contract:
    """A contract the tests can vary."""
    return Contract(
        contract_id="CN-RPT-001",
        owner="Test Owner Ltd",
        contractor="Test Contractor Ltd",
        contract_sum=1_000_000.0,
        date=date(2025, 1, 6),
        markup_by_category={
            CostCategory.LABOUR: 0.08,
            CostCategory.MATERIAL: 0.12,
            CostCategory.SUBCONTRACT: 0.00,
            CostCategory.EQUIPMENT: 0.18,
        },
        markup_applies_to=(
            CostCategory.LABOUR,
            CostCategory.MATERIAL,
            CostCategory.EQUIPMENT,
        ),
        has_not_to_exceed=False,
        not_to_exceed_amount=None,
        completion_date=date(2025, 12, 19),
        lines=(
            ContractLine(
                scope_item="Reinforced concrete slab to podium level",
                quantity=1_000.0,
                unit="m2",
                unit_rate=100.0,
                category=CostCategory.MATERIAL,
            ),
        ),
    )


def make_change(
    co_id: str,
    description: str = "Additional drainage labour gang",
    lines: tuple[ChangeLine, ...] | None = None,
    authorised_by: str | None = "R. Ellery, Project Director",
    status: CoStatus = CoStatus.APPROVED,
    submitted_on: date = date(2025, 6, 4),
    is_lump_sum: bool = False,
    unit_rate: float | None = None,
    quantity: float | None = None,
) -> ChangeOrder:
    """A change order the tests can vary."""
    if lines is None:
        lines = (
            ChangeLine(
                co_id=co_id,
                description=description,
                quantity=100.0,
                unit_rate=50.0,
                category=CostCategory.LABOUR,
                markup_applied=0.0,
            ),
        )
    return ChangeOrder(
        co_id=co_id,
        contract_id="CN-RPT-001",
        description=description,
        category=CostCategory.LABOUR,
        status=status,
        submitted_on=submitted_on,
        authorised_by=authorised_by,
        is_lump_sum=is_lump_sum,
        unit_rate=unit_rate,
        quantity=quantity,
        lines=lines,
    )


def build_book() -> Book:
    """A book with one of everything."""
    clean = make_change("CO-RPT-0001")
    overcharged = make_change(
        "CO-RPT-0002",
        lines=(
            ChangeLine(
                co_id="CO-RPT-0002",
                description="Labour gang",
                quantity=1_000.0,
                unit_rate=500.0,
                category=CostCategory.LABOUR,
                markup_applied=0.30,
            ),
        ),
    )
    unauthorised = make_change("CO-RPT-0003", authorised_by=None)
    paid = make_change(
        "CO-RPT-0004",
        lines=(
            ChangeLine(
                co_id="CO-RPT-0004",
                description="Labour gang",
                quantity=100.0,
                unit_rate=50.0,
                category=CostCategory.LABOUR,
                markup_applied=0.30,
            ),
        ),
    )
    claim = make_change(
        "CO-RPT-0005",
        submitted_on=date(2026, 1, 16),
        status=CoStatus.DISPUTED,
    )
    return Book(
        contract=make_contract(),
        change_orders=(clean, overcharged, unauthorised, paid, claim),
        payments=(
            Payment(
                co_id="CO-RPT-0004",
                amount_paid=5_000.0,
                date=date(2025, 10, 17),
            ),
        ),
        policy=Policy(),
    )


class TestTheHeadline:
    """The top of the page."""

    def test_it_counts_the_change_orders(self):
        assessments = assess(build_book())
        text = render_book(assessments)
        assert f"{len(assessments)} change orders on the contract" in text

    def test_it_counts_the_change_orders_with_no_written_authorisation(self):
        assessments = assess(build_book())
        unauthorised = sum(
            1 for a in assessments if a.payability.value == "not_payable"
        )
        text = render_book(assessments)
        assert f"{unauthorised} of them have no written authorisation" in text

    def test_it_counts_the_change_orders_raised_after_completion(self):
        assessments = assess(build_book())
        claims = sum(1 for a in assessments if a.payability.value == "a_claim")
        text = render_book(assessments)
        assert f"{claims} of them were raised after completion" in text

    def test_it_counts_the_clean_change_orders(self):
        assessments = assess(build_book())
        clean = sum(1 for a in assessments if not a.findings)
        text = render_book(assessments)
        assert f"{clean} of them are clean" in text

    def test_the_totals_say_how_many_change_orders_they_cover(self):
        """A total without a population is a number the reader has to
        guess at.
        """
        assessments = assess(build_book())
        count = len(assessments)
        text = render_book(assessments)
        assert f"recover from the {count} change orders" in text
        assert f"paid on the {count} change orders" in text
        assert f"across the {count} change orders" in text

    def test_the_three_totals_reconcile_with_each_other(self):
        """The headline and the rows have to agree.

        A reader who adds up the three totals and compares the answer
        with the at-stake figure has to get the same number twice.
        """
        assessments = assess(build_book())
        text = render_book(assessments)
        figures = {}
        for line in text.splitlines():
            for marker in (
                "is what the owner can recover",
                "is what must not be paid",
                "is what has to be settled as a claim",
                "is what is at stake",
            ):
                if marker in line:
                    figures[marker] = float(
                        line.split(marker)[0].strip().replace(",", "")
                    )
        assert len(figures) == 4
        assert (
            figures["is what the owner can recover"]
            + figures["is what must not be paid"]
            + figures["is what has to be settled as a claim"]
        ) == pytest.approx(figures["is what is at stake"])

    def test_it_names_the_worst_severity(self):
        text = render_book(assess(build_book()))
        assert "the worst of them is critical" in text

    def test_it_lists_the_findings_it_found(self):
        text = render_book(assess(build_book()))
        assert "the findings on the book are:" in text


class TestTheAttentionList:
    """The change orders the reader should open."""

    def test_it_lists_the_change_orders_with_findings(self):
        text = render_book(assess(build_book()))
        assert "CO-RPT-0002" in text
        assert "CO-RPT-0003" in text

    def test_it_does_not_list_the_clean_change_orders(self):
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "CO-RPT-0001" not in attention

    def test_it_does_not_list_a_change_order_that_has_been_paid(self):
        """The money has gone and there is no decision left to make.

        Listing it with nothing at stake would put a row on the page
        with a figure of zero and no action against it.
        """
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "CO-RPT-0004" not in attention

    def test_the_figure_beside_a_change_order_is_the_money_at_stake(self):
        """One measure on every change order.

        The recoverable money and the money that must not be paid are
        two different things, and the reader weighs a change order by
        what is in question on it.
        """
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "110,000.00" in attention
        assert "5,000.00" in attention

    def test_it_says_what_to_do_about_each_change_order(self):
        text = render_book(assess(build_book()))
        assert "reject the excess markup" in text
        assert "get written authorisation" in text
        assert "settle as a claim" in text

    def test_the_change_orders_are_in_the_worst_first(self):
        """The worst first, and within a band the biggest money first.

        Two change orders with the same money at stake are in the same
        band, so they fall back on the order of their own references.
        """
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        positions = [
            attention.index("CO-RPT-0002"),
            attention.index("CO-RPT-0003"),
            attention.index("CO-RPT-0005"),
        ]
        assert positions == sorted(positions)


class TestWhatToDo:
    """The instructions."""

    def test_it_gives_the_reason_and_the_action(self):
        text = render_book(assess(build_book()))
        assert "WHAT TO DO" in text
        assert text.count("WHAT TO DO        ") >= 2

    def test_it_explains_why_an_unauthorised_change_is_not_payable(self):
        text = render_book(assess(build_book()))
        assert "not payable as it stands" in text

    def test_it_explains_that_a_late_change_is_a_claim(self):
        text = render_book(assess(build_book()))
        assert "a claim for extra money rather than a change order" in text

    def test_it_does_not_ask_the_reader_to_do_anything_about_a_paid_change(self):
        """There is no action left on money that has already gone."""
        text = render_book(assess(build_book()))
        what_to_do = text.split("WHAT TO DO")[1].split("WHAT THE FINDINGS MEAN")[0]
        assert "CO-RPT-0004" not in what_to_do


class TestTheChangeOrderBlock:
    """One change order's own block."""

    def _block(self, co_id: str) -> list[str]:
        assessments = assess(build_book())
        for assessment in assessments:
            if assessment.change_order.co_id == co_id:
                return render_change_order(assessment, Policy())
        raise AssertionError(f"no change order {co_id}")

    def test_it_shows_the_description_and_the_dates(self):
        block = self._block("CO-RPT-0001")
        text = "\n".join(block)
        assert "Additional drainage labour gang" in text
        assert "2025-06-04" in text

    def test_it_says_who_authorised_it(self):
        block = self._block("CO-RPT-0001")
        text = "\n".join(block)
        assert "R. Ellery, Project Director" in text

    def test_it_says_nobody_authorised_an_unauthorised_change(self):
        block = self._block("CO-RPT-0003")
        text = "\n".join(block)
        assert "authorised by    nobody" in text

    def test_it_says_what_to_do(self):
        block = self._block("CO-RPT-0002")
        text = "\n".join(block)
        assert "verdict          reject the excess markup" in text

    def test_a_clean_change_order_has_no_findings(self):
        block = self._block("CO-RPT-0001")
        text = "\n".join(block)
        assert "finding            none" in text

    def test_a_change_order_with_findings_lists_them(self):
        block = self._block("CO-RPT-0002")
        text = "\n".join(block)
        assert "finding            excess_markup" in text

    def test_a_paid_change_order_shows_what_was_paid(self):
        block = self._block("CO-RPT-0004")
        text = "\n".join(block)
        assert "already paid     5,000.00" in text

    def test_a_paid_change_order_shows_the_overcharge_separately(self):
        """The owner should know that the overcharge has already gone.

        It is not recoverable and it is not owed, so it is on its own
        line rather than inside the recoverable figure.
        """
        block = self._block("CO-RPT-0004")
        text = "\n".join(block)
        assert "overpaid         1,100.00" in text
        assert "recoverable      0.00" in text

    def test_a_lump_sum_is_priced_rather_than_rated(self):
        block = self._block("CO-RPT-0001")
        text = "\n".join(block)
        assert "priced as        rates" in text


class TestTheWholeReport:
    """The whole page."""

    def test_it_has_every_heading(self):
        text = render_report(assess(build_book()), Policy())
        for heading in (
            "CONSTRUCTION CHANGE ORDER VALIDATOR",
            "WHAT NEEDS ATTENTION",
            "WHAT TO DO",
            "WHAT THE FINDINGS MEAN",
            "WHAT THE SEVERITIES MEAN",
            "THE CHANGE ORDERS",
        ):
            assert heading in text

    def test_it_explains_every_finding_kind(self):
        text = render_report(assess(build_book()), Policy())
        for kind in (
            "excess_markup",
            "duplicate_scope",
            "not_authorised",
            "above_contract_rate",
            "above_ceiling",
            "saving_not_shared",
            "after_completion",
            "executed_unauthorised",
        ):
            assert kind in text

    def test_it_explains_every_severity(self):
        text = render_report(assess(build_book()), Policy())
        for severity in ("critical", "high", "medium", "low", "none"):
            assert severity in text

    def test_every_change_order_gets_a_block(self):
        text = render_report(assess(build_book()), Policy())
        for co_id in (
            "CO-RPT-0001",
            "CO-RPT-0002",
            "CO-RPT-0003",
            "CO-RPT-0004",
            "CO-RPT-0005",
        ):
            assert co_id in text

    def test_an_empty_book_does_not_crash(self):
        text = render_report(assess(Book(contract=make_contract())), Policy())
        assert "0 change orders on the contract" in text
