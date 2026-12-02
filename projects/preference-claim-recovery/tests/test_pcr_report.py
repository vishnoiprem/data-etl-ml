"""What the reader sees.

The report is where a set of numbers becomes advice, and the tests
here are about the reader being able to trust it: every figure says
which duty it is, every shipment the tool judges is shown, and nothing
on the page contradicts anything else on the page.

The tests that matter most are the ones about figures that look like
the wrong quantity -- the money still to be won against the money
already asked for, and the money owed against the money recoverable.
"""

from __future__ import annotations

from datetime import date

import pytest

from pcr import (
    Agreement,
    ClaimKind,
    Policy,
    Qualification,
    Shipment,
    Status,
    assess,
    render_book,
    render_exposures,
    render_report,
)

EVFTA = Agreement(
    agreement_id="EVFTA",
    description="the free trade agreement between the EU and Vietnam",
    standard_rate=0.08,
    preferential_rate=0.00,
    expires_on=date(2030, 12, 31),
    effective_from=date(2020, 8, 1),
)

POLICY = Policy(
    default_standard_rate=0.05,
    minimum_recovery_value=1_000.0,
    recovery_cost=500.0,
    recovery_rate=0.80,
    critical_recovery_value=10_000.0,
    high_recovery_value=5_000.0,
    medium_recovery_value=2_000.0,
)


def make_shipment(
    shipment_id: str = "PCR-1",
    tariff_code: str = "2009.12",
    origin: str = "Vietnam",
    value: float = 100_000.0,
    duty_paid: float = 8_000.0,
    claim_kind: ClaimKind = ClaimKind.NOT_CLAIMED,
    qualifies: bool = True,
    established_on: date | None = date(2026, 1, 1),
    agreement: Agreement | None = EVFTA,
    declared_on: date | None = date(2026, 1, 15),
    claim_submitted: bool = False,
    note: str = "",
) -> Shipment:
    """A shipment with the facts that matter."""
    return Shipment(
        shipment_id=shipment_id,
        description="a thing",
        tariff_code=tariff_code,
        origin=origin,
        value=value,
        duty_paid=duty_paid,
        claim_kind=claim_kind,
        qualification=Qualification(
            qualifies=qualifies,
            reason="meets the value tolerance in the agreement",
            established_on=established_on,
        ),
        agreement=agreement,
        declared_on=declared_on,
        claim_submitted=claim_submitted,
        note=note,
    )


def _is_the_labelled_row(line: str, label: str) -> bool:
    """Whether a line is the report's row for this label.

    The label is followed by padding and then the figure. Anything
    else is prose that happens to mention the label.
    """
    stripped = line.strip()
    if not stripped.startswith(label):
        return False
    return stripped[len(label) :].startswith(" ")


def _row_for(text: str, label: str) -> str:
    """The report's row for this label."""
    for line in text.splitlines():
        if _is_the_labelled_row(line, label):
            return line
    raise AssertionError(f"the report has no row for {label!r}")


def _figure_on(text: str, label: str) -> str:
    """The figure on the report's row for this label."""
    return _row_for(text, label).split()[-1]


def _figures_on(text: str, label: str) -> list[str]:
    """Every figure on a row for this label."""
    return [
        line.split()[-1]
        for line in text.splitlines()
        if _is_the_labelled_row(line, label)
    ]


class TestTheShipmentBlock:
    """One shipment, as the reader sees it."""

    def test_the_block_says_which_shipment_it_is(self) -> None:
        book = assess((make_shipment(shipment_id="PCR-1"),), POLICY)
        text = render_exposures(book)
        assert "PCR-1" in text

    def test_the_block_shows_the_status(self) -> None:
        book = assess((make_shipment(),), POLICY)
        text = render_exposures(book)
        assert _figure_on(text, "status") == "recoverable"

    def test_the_block_shows_the_severity(self) -> None:
        book = assess((make_shipment(),), POLICY)
        text = render_exposures(book)
        assert _figure_on(text, "severity") == "high"

    def test_the_block_shows_where_the_goods_came_from(self) -> None:
        book = assess((make_shipment(origin="Vietnam"),), POLICY)
        text = render_exposures(book)
        assert _figure_on(text, "origin") == "Vietnam"

    def test_the_block_shows_the_value(self) -> None:
        book = assess((make_shipment(value=100_000.0),), POLICY)
        text = render_exposures(book)
        assert _figure_on(text, "value") == "100,000.00"

    def test_the_block_shows_what_was_claimed(self) -> None:
        book = assess((make_shipment(claim_kind=ClaimKind.NOT_CLAIMED),), POLICY)
        text = render_exposures(book)
        assert _figure_on(text, "what was claimed") == "not_claimed"

    def test_the_block_shows_the_note(self) -> None:
        book = assess((make_shipment(note="our orange juice programme"),), POLICY)
        text = render_exposures(book)
        assert "our orange juice programme" in text

    def test_the_block_says_what_to_do(self) -> None:
        book = assess((make_shipment(),), POLICY)
        text = render_exposures(book)
        assert "WHAT TO DO" in text


class TestTheDuties:
    """The duties are separate figures, and each is named."""

    def test_the_duty_at_the_preferential_rate_is_on_a_row_of_its_own(self) -> None:
        book = assess((make_shipment(value=100_000.0),), POLICY)
        text = render_exposures(book)
        row = _row_for(text, "duty at 0.0% preferential")
        assert row.strip().endswith("0.00")

    def test_the_duty_at_the_standard_rate_is_on_a_row_of_its_own(self) -> None:
        book = assess((make_shipment(value=100_000.0),), POLICY)
        text = render_exposures(book)
        row = _row_for(text, "duty at 8.0% standard")
        assert row.strip().endswith("8,000.00")

    def test_the_duty_already_paid_is_on_a_row_of_its_own(self) -> None:
        book = assess((make_shipment(duty_paid=1_234.56),), POLICY)
        text = render_exposures(book)
        row = _row_for(text, "duty already paid")
        assert row.strip().endswith("1,234.56")

    def test_the_three_duties_are_not_merged_into_one_row(self) -> None:
        book = assess((make_shipment(value=100_000.0, duty_paid=1_234.56),), POLICY)
        text = render_exposures(book)
        labels = [
            "duty at 0.0% preferential",
            "duty at 8.0% standard",
            "duty already paid",
        ]
        rows = [
            row
            for row in text.splitlines()
            if any(_is_the_labelled_row(row, label) for label in labels)
        ]
        assert len(rows) == 3

    def test_the_overpaid_figure_is_on_a_row_of_its_own(self) -> None:
        book = assess((make_shipment(value=100_000.0, duty_paid=8_000.0),), POLICY)
        text = render_exposures(book)
        row = _row_for(text, "overpaid")
        assert row.strip().endswith("8,000.00")

    def test_the_recoverable_figure_is_on_a_row_of_its_own(self) -> None:
        book = assess((make_shipment(value=100_000.0, duty_paid=8_000.0),), POLICY)
        text = render_exposures(book)
        row = _row_for(text, "recoverable")
        assert row.strip().endswith("6,000.00")

    def test_the_overpaid_and_recoverable_figures_are_different(self) -> None:
        # 8,000 gross, 6,000 net. Merging them would lose the cost.
        book = assess((make_shipment(value=100_000.0, duty_paid=8_000.0),), POLICY)
        text = render_exposures(book)
        assert _figure_on(text, "overpaid") == "8,000.00"
        assert _figure_on(text, "recoverable") == "6,000.00"

    def test_a_shipment_that_paid_nothing_shows_no_overpaid_row(self) -> None:
        book = assess((make_shipment(duty_paid=0.0),), POLICY)
        text = render_exposures(book)
        rows = [line for line in text.splitlines() if _is_the_labelled_row(line, "overpaid")]
        assert rows == []

    def test_a_shipment_with_no_agreement_shows_the_policy_default_rate(self) -> None:
        book = assess((make_shipment(agreement=None, value=100_000.0),), POLICY)
        text = render_exposures(book)
        assert _figure_on(text, "duty at 5.0% standard") == "5,000.00"


class TestTheDebts:
    """Money the business owes is shown as money owed."""

    def test_an_over_declared_shipment_shows_the_debt(self) -> None:
        book = assess((make_shipment(duty_paid=16_000.0),), POLICY)
        text = render_exposures(book)
        row = _row_for(text, "duty over-declared")
        assert row.strip().endswith("8,000.00")

    def test_an_under_declared_shipment_shows_the_debt(self) -> None:
        book = assess((make_shipment(duty_paid=2_000.0),), POLICY)
        text = render_exposures(book)
        row = _row_for(text, "duty under-declared")
        assert row.strip().endswith("6,000.00")

    def test_a_shipment_with_no_debt_shows_no_debt_row(self) -> None:
        book = assess((make_shipment(duty_paid=8_000.0),), POLICY)
        text = render_exposures(book)
        assert "duty over-declared" not in text
        assert "duty under-declared" not in text

    def test_the_book_totals_the_over_declaration(self) -> None:
        book = assess((make_shipment(duty_paid=16_000.0),), POLICY)
        assert "8,000.00 of duty was paid above the standard rate" in render_book(book)

    def test_the_book_totals_the_under_declaration(self) -> None:
        book = assess((make_shipment(duty_paid=2_000.0),), POLICY)
        assert "6,000.00 of duty was never paid" in render_book(book)

    def test_the_book_does_not_claim_a_debt_when_there_is_none(self) -> None:
        book = assess((make_shipment(duty_paid=8_000.0),), POLICY)
        text = render_book(book)
        assert "above the standard rate" not in text
        assert "was never paid" not in text


class TestTheBook:
    """The whole book, as the reader sees it."""

    def test_the_book_says_how_many_shipments_there_are(self) -> None:
        shipments = (make_shipment(shipment_id="A"), make_shipment(shipment_id="B"))
        book = assess(shipments, POLICY)
        assert "2 shipments in the book" in render_book(book)

    def test_the_book_says_how_many_are_worth_acting_on(self) -> None:
        shipments = (
            make_shipment(shipment_id="A", value=100_000.0, duty_paid=8_000.0),
            make_shipment(shipment_id="B", value=1_000.0, duty_paid=80.0),
        )
        book = assess(shipments, POLICY)
        assert "1 of them worth acting on" in render_book(book)

    def test_the_book_says_the_worst_severity(self) -> None:
        shipments = (
            make_shipment(shipment_id="A", value=20_000.0, duty_paid=1_600.0),
            make_shipment(shipment_id="B", value=200_000.0, duty_paid=16_000.0),
        )
        book = assess(shipments, POLICY)
        assert "the worst of them is critical" in render_book(book)

    def test_the_book_says_the_money_that_can_still_be_recovered(self) -> None:
        book = assess((make_shipment(value=100_000.0, duty_paid=8_000.0),), POLICY)
        assert "6,000.00 of duty can still be recovered" in render_book(book)

    def test_the_book_says_the_money_already_asked_for_separately(self) -> None:
        shipments = (
            make_shipment(shipment_id="A", value=100_000.0, duty_paid=8_000.0),
            make_shipment(
                shipment_id="B", value=100_000.0, duty_paid=8_000.0, claim_submitted=True
            ),
        )
        book = assess(shipments, POLICY)
        text = render_book(book)
        assert "6,000.00 of duty can still be recovered" in text
        assert "6,000.00 has been asked for and is in flight" in text

    def test_the_book_does_not_count_in_flight_money_as_still_to_be_recovered(self) -> None:
        # Only one shipment, and its recovery is already asked for.
        shipments = (
            make_shipment(shipment_id="A", value=100_000.0, duty_paid=8_000.0,
                          claim_submitted=True),
        )
        book = assess(shipments, POLICY)
        text = render_book(book)
        assert "0.00 of duty can still be recovered" in text
        assert "6,000.00 has been asked for and is in flight" in text

    def test_the_book_lists_the_shipments_that_need_attention(self) -> None:
        shipments = (
            make_shipment(shipment_id="A", value=100_000.0, duty_paid=8_000.0),
            make_shipment(shipment_id="B", value=10_000.0, duty_paid=800.0),
        )
        book = assess(shipments, POLICY)
        text = render_book(book)
        assert "WHAT NEEDS ATTENTION" in text
        assert "A" in text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]

    def test_the_book_does_not_list_a_shipment_that_is_not_worth_acting_on(self) -> None:
        shipments = (
            make_shipment(shipment_id="A", value=100_000.0, duty_paid=8_000.0),
            make_shipment(shipment_id="B", value=10_000.0, duty_paid=800.0),
        )
        book = assess(shipments, POLICY)
        section = render_book(book).split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "B" not in section

    def test_the_book_says_what_to_do_about_each_problem(self) -> None:
        book = assess((make_shipment(value=100_000.0, duty_paid=8_000.0),), POLICY)
        text = render_book(book)
        assert "WHAT TO DO" in text
        assert "set aside 6,000.00" in text

    def test_the_book_says_there_is_nothing_to_do_when_there_is_nothing_to_do(self) -> None:
        book = assess((make_shipment(value=1_000.0, duty_paid=80.0),), POLICY)
        assert "nothing here is worth acting on" in render_book(book)

    def test_the_book_says_it_has_no_shipments_to_look_at(self) -> None:
        book = assess((), POLICY)
        assert "there are no shipments to look at" in render_book(book)

    def test_the_book_explains_every_status(self) -> None:
        text = render_book(assess((make_shipment(),), POLICY))
        for status in Status:
            assert status.value in text

    def test_the_book_explains_every_severity(self) -> None:
        text = render_book(assess((make_shipment(),), POLICY))
        for name in ("critical", "high", "medium", "low", "none"):
            assert name in text

    def test_the_book_explains_every_kind_of_claim(self) -> None:
        text = render_book(assess((make_shipment(),), POLICY))
        for kind in ClaimKind:
            assert kind.value in text


class TestEveryShipmentIsShown:
    """Every shipment the tool judges is shown somewhere."""

    def test_every_shipment_appears_in_the_full_report(self) -> None:
        shipments = (
            make_shipment(shipment_id="A"),
            make_shipment(shipment_id="B", qualifies=False),
            make_shipment(shipment_id="C", agreement=None),
            make_shipment(shipment_id="D", claim_submitted=True),
        )
        book = assess(shipments, POLICY)
        text = render_report(book)
        for shipment_id in ("A", "B", "C", "D"):
            assert shipment_id in text

    def test_every_shipment_appears_in_the_exposures(self) -> None:
        shipments = (make_shipment(shipment_id="A"), make_shipment(shipment_id="B"))
        book = assess(shipments, POLICY)
        assert render_exposures(book).count("status") == 2

    def test_a_shipment_that_is_fine_is_still_shown(self) -> None:
        book = assess((make_shipment(shipment_id="A"),), POLICY)
        assert "A" in render_exposures(book)


class TestTheReasonsOnThePage:
    """The reason on the page is the reason from the engine."""

    def test_the_page_shows_the_reason(self) -> None:
        recoveries = assess((make_shipment(qualifies=False),), POLICY)
        text = render_exposures(recoveries)
        assert recoveries[0].reason_text in text

    def test_the_page_shows_the_action(self) -> None:
        recoveries = assess((make_shipment(qualifies=False),), POLICY)
        text = render_exposures(recoveries)
        assert recoveries[0].action_text in text


class TestThePageDoesNotContradictItself:
    """Nothing on the page says two things at once."""

    def test_a_shipment_that_paid_too_much_does_not_say_it_paid_the_rate_in_full(self) -> None:
        book = assess((make_shipment(duty_paid=16_000.0),), POLICY)
        text = render_exposures(book)
        assert "standard rate was paid in full" not in text

    def test_a_shipment_that_paid_too_little_does_not_say_it_paid_the_rate_in_full(self) -> None:
        book = assess((make_shipment(duty_paid=2_000.0),), POLICY)
        text = render_exposures(book)
        assert "standard rate was paid in full" not in text

    def test_a_shipment_that_paid_the_standard_rate_says_it_did(self) -> None:
        book = assess((make_shipment(duty_paid=8_000.0),), POLICY)
        text = render_exposures(book)
        assert "standard rate was paid in full" in text

    def test_a_recovery_below_the_threshold_does_not_say_to_set_money_aside(self) -> None:
        book = assess((make_shipment(value=10_000.0, duty_paid=800.0),), POLICY)
        text = render_exposures(book)
        assert "set aside" not in text

    def test_a_debt_is_not_described_as_money_to_set_aside(self) -> None:
        book = assess((make_shipment(duty_paid=16_000.0),), POLICY)
        text = render_exposures(book)
        assert "owed, not recoverable" in text

    def test_the_money_at_stake_on_the_page_adds_up_to_the_headline(self) -> None:
        shipments = (
            make_shipment(shipment_id="A", value=100_000.0, duty_paid=8_000.0),
            make_shipment(shipment_id="B", value=200_000.0, duty_paid=16_000.0),
        )
        book = assess(shipments, POLICY)
        text = render_exposures(book)
        figures = _figures_on(text, "recoverable")
        assert figures == ["6,000.00", "12,400.00"]
        assert "18,400.00 of duty can still be recovered" in render_book(book)


@pytest.mark.parametrize(
    "value,expected",
    [(100_000.0, "8,000.00"), (1_234.56, "98.76"), (0.0, "0.00")],
)
def test_the_money_is_written_the_way_a_business_writes_it(value: float, expected: str) -> None:
    """Money has thousands separators and two decimal places."""
    book = assess((make_shipment(value=value, duty_paid=value * 0.08),), POLICY)
    text = render_exposures(book)
    assert _figure_on(text, "duty at 8.0% standard") == expected
