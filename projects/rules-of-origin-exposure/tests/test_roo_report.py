"""What the reader sees.

The report is where a set of numbers becomes advice, and the tests
here are about the reader being able to trust it: every figure says
which duty it is, every shipment the tool judges is shown, and nothing
on the page contradicts anything else on the page.
"""

from __future__ import annotations

from datetime import date

import pytest

from roo import Agreement, Policy, Rule, RuleKind, Shipment, Status, assess
from roo.report import render_book, render_exposure, render_exposures, render_report

AGREEMENT = Agreement(
    agreement_id="EVFTA",
    description="the free trade agreement between the EU and Vietnam",
    standard_rate=0.08,
    preferential_rate=0.00,
    expires_on=date(2030, 12, 31),
    rules=(
        Rule(
            rule_id="R-VALUE",
            description="frozen concentrated orange juice",
            kind=RuleKind.VALUE_TOLERANCE,
            domestic_value_share=0.40,
            required_tariff_code="2009.12",
        ),
        Rule(
            rule_id="R-CHANGE",
            description="stainless steel butt weld fittings",
            kind=RuleKind.TARIFF_CHANGE,
            required_tariff_code="7307.29",
        ),
        Rule(
            rule_id="R-WHOLLY",
            description="woven polyester filtration cloth",
            kind=RuleKind.WHOLLY_OBTAINED,
            required_tariff_code="5602.11",
        ),
        Rule(
            rule_id="R-DIRECT",
            description="aluminium sheet coils",
            kind=RuleKind.DIRECT_TRANSPORT,
            required_tariff_code="7606.11",
        ),
    ),
)

POLICY = Policy(
    domestic_value_tolerance=0.40,
    de_minimis_value=1_000.0,
    direct_transport_required=True,
    value_threshold=5_000.0,
)


def make_shipment(
    shipment_id: str = "RO-1",
    tariff_code: str = "2009.12",
    claimed_origin: str = "Vietnam",
    shipped_from: str = "Vietnam",
    value: float = 100_000.0,
    duty_paid: float = 0.0,
    domestic_value_share: float = 0.60,
    origin_tariff_code: str = "",
    evidence_on_file: bool = True,
    claim_made: bool = True,
    agreement: Agreement | None = AGREEMENT,
    claimed_on: date | None = date(2026, 3, 14),
    note: str = "",
) -> Shipment:
    """A shipment with the facts that matter."""
    return Shipment(
        shipment_id=shipment_id,
        description="a thing",
        tariff_code=tariff_code,
        claimed_origin=claimed_origin,
        shipped_from=shipped_from,
        value=value,
        duty_paid=duty_paid,
        domestic_value_share=domestic_value_share,
        origin_tariff_code=origin_tariff_code,
        evidence_on_file=evidence_on_file,
        claim_made=claim_made,
        agreement=agreement,
        claimed_on=claimed_on,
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
    row = _row_for(text, label)
    return row.split()[-1]


class TestTheShipmentBlock:
    """One shipment, as the reader sees it."""

    def test_the_block_says_which_shipment_it_is(self) -> None:
        book = assess((make_shipment(shipment_id="RO-1"),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert "RO-1" in text

    def test_the_block_shows_the_status(self) -> None:
        book = assess((make_shipment(),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert _figure_on(text, "status") == "qualified"

    def test_the_block_shows_the_severity(self) -> None:
        book = assess((make_shipment(),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert _figure_on(text, "severity") == "none"

    def test_the_block_names_the_rule_that_was_applied(self) -> None:
        book = assess((make_shipment(),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert _figure_on(text, "rule applied") == "R-VALUE"

    def test_the_block_says_what_the_rule_needs(self) -> None:
        book = assess((make_shipment(),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert _figure_on(text, "what the rule needs") == "value_tolerance"

    def test_the_block_shows_where_the_goods_were_claimed_from(self) -> None:
        book = assess((make_shipment(),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert _figure_on(text, "origin claimed") == "Vietnam"

    def test_the_block_shows_where_the_goods_were_shipped_from(self) -> None:
        book = assess((make_shipment(shipped_from="Malaysia"),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert _figure_on(text, "shipped from") == "Malaysia"

    def test_the_block_shows_the_value_added_in_the_country(self) -> None:
        book = assess((make_shipment(domestic_value_share=0.62),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert _figure_on(text, "value added in Vietnam") == "62.0%"

    def test_the_block_says_whether_the_evidence_is_on_file(self) -> None:
        book = assess((make_shipment(evidence_on_file=False),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert _figure_on(text, "evidence on file") == "no"

    def test_the_block_shows_the_note(self) -> None:
        shipment = make_shipment(note="our orange juice programme")
        book = assess((shipment,), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert "our orange juice programme" in text

    def test_the_block_says_what_to_do(self) -> None:
        book = assess((make_shipment(),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert "WHAT TO DO" in text


class TestTheDuties:
    """The three duties are three different numbers, and each is named."""

    def test_the_duty_at_the_preferential_rate_is_on_a_row_of_its_own(self) -> None:
        book = assess((make_shipment(value=100_000.0),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        row = _row_for(text, "duty at 0.0% preferential")
        assert row.strip().endswith("0.00")

    def test_the_duty_at_the_standard_rate_is_on_a_row_of_its_own(self) -> None:
        book = assess((make_shipment(value=100_000.0),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        row = _row_for(text, "duty at 8.0% standard")
        assert row.strip().endswith("8,000.00")

    def test_the_duty_already_paid_is_on_a_row_of_its_own(self) -> None:
        book = assess((make_shipment(value=100_000.0, duty_paid=1_234.56),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        row = _row_for(text, "duty already paid")
        assert row.strip().endswith("1,234.56")

    def test_the_three_duties_are_not_merged_into_one_row(self) -> None:
        book = assess((make_shipment(value=100_000.0, duty_paid=1_234.56),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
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

    def test_the_preference_worth_is_on_a_row_of_its_own(self) -> None:
        book = assess((make_shipment(value=100_000.0),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        row = _row_for(text, "the preference is worth")
        assert row.strip().endswith("8,000.00")

    def test_what_is_at_stake_is_on_a_row_of_its_own(self) -> None:
        book = assess((make_shipment(value=100_000.0),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        row = _row_for(text, "at stake if the claim fails")
        assert row.strip().endswith("0.00")

    def test_a_claim_that_holds_shows_nothing_at_stake(self) -> None:
        # A claim that qualifies has nothing in question, and the
        # page must not say 8,000.00 is at stake next to it.
        book = assess((make_shipment(value=1_000_000.0),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert _figure_on(text, "at stake if the claim fails") == "0.00"

    def test_a_claim_that_is_not_met_shows_the_money_at_stake(self) -> None:
        book = assess((make_shipment(domestic_value_share=0.10, value=100_000.0),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert _figure_on(text, "at stake if the claim fails") == "8,000.00"

    def test_a_shipment_where_nothing_was_claimed_shows_nothing_at_stake(self) -> None:
        book = assess((make_shipment(claim_made=False, value=1_000_000.0),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert _figure_on(text, "at stake if the claim fails") == "0.00"

    def test_a_shipment_with_no_rule_shows_no_preference_worth(self) -> None:
        # There is no preference to be worth anything.
        book = assess((make_shipment(tariff_code="3926.90", value=1_000_000.0),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert _figure_on(text, "the preference is worth") == "0.00"

    def test_the_duties_are_not_shown_when_there_is_no_agreement(self) -> None:
        book = assess((make_shipment(agreement=None),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert "duty at " not in text


class TestTheBook:
    """The whole book, as the reader sees it."""

    def test_the_book_says_how_many_shipments_there_are(self) -> None:
        shipments = (make_shipment(shipment_id="RO-1"), make_shipment(shipment_id="RO-2"))
        book = assess(shipments, POLICY)
        text = render_book(book)
        assert "2 shipments" in text

    def test_the_book_says_how_many_are_worth_acting_on(self) -> None:
        shipments = (
            make_shipment(shipment_id="RO-1"),
            make_shipment(shipment_id="RO-2", domestic_value_share=0.10),
        )
        book = assess(shipments, POLICY)
        text = render_book(book)
        assert "1 of them worth acting on" in text

    def test_the_book_says_the_worst_severity(self) -> None:
        shipments = (
            make_shipment(shipment_id="RO-1"),
            make_shipment(shipment_id="RO-2", tariff_code="7606.11", shipped_from="Malaysia"),
        )
        book = assess(shipments, POLICY)
        assert "the worst of them is critical" in render_book(book)

    def test_the_book_says_the_money_at_stake(self) -> None:
        shipments = (make_shipment(shipment_id="RO-1", domestic_value_share=0.10),)
        book = assess(shipments, POLICY)
        assert "8,000.00 of preference is at stake" in render_book(book)

    def test_the_book_lists_the_shipments_that_need_attention(self) -> None:
        shipments = (
            make_shipment(shipment_id="RO-1"),
            make_shipment(shipment_id="RO-2", domestic_value_share=0.10),
        )
        book = assess(shipments, POLICY)
        text = render_book(book)
        assert "WHAT NEEDS ATTENTION" in text
        assert "RO-2" in text

    def test_the_book_does_not_list_a_shipment_that_is_fine(self) -> None:
        shipments = (
            make_shipment(shipment_id="RO-1"),
            make_shipment(shipment_id="RO-2", domestic_value_share=0.10),
        )
        book = assess(shipments, POLICY)
        section = render_book(book).split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "RO-1" not in section

    def test_the_book_says_what_to_do_about_each_problem(self) -> None:
        shipments = (make_shipment(shipment_id="RO-2", domestic_value_share=0.10),)
        book = assess(shipments, POLICY)
        text = render_book(book)
        assert "WHAT TO DO" in text
        assert "set aside 8,000.00" in text

    def test_the_book_says_there_is_nothing_to_do_when_there_is_nothing_to_do(self) -> None:
        book = assess((make_shipment(),), POLICY)
        text = render_book(book)
        assert "nothing here is worth acting on" in text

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

    def test_the_book_explains_every_kind_of_rule(self) -> None:
        text = render_book(assess((make_shipment(),), POLICY))
        for kind in RuleKind:
            assert kind.value in text


class TestEveryShipmentIsShown:
    """Every shipment the tool judges is shown somewhere."""

    def test_every_shipment_appears_in_the_full_report(self) -> None:
        shipments = (
            make_shipment(shipment_id="RO-1"),
            make_shipment(shipment_id="RO-2", evidence_on_file=False),
            make_shipment(shipment_id="RO-3", tariff_code="3926.90"),
            make_shipment(shipment_id="RO-4", claim_made=False),
        )
        book = assess(shipments, POLICY)
        text = render_report(book)
        for shipment_id in ("RO-1", "RO-2", "RO-3", "RO-4"):
            assert shipment_id in text

    def test_every_shipment_appears_in_the_exposures(self) -> None:
        shipments = (
            make_shipment(shipment_id="RO-1"),
            make_shipment(shipment_id="RO-2", evidence_on_file=False),
        )
        book = assess(shipments, POLICY)
        text = render_exposures(book)
        assert text.count("THE SHIPMENT") == 2

    def test_a_shipment_that_is_fine_is_still_shown(self) -> None:
        # It is not a problem, but the reader is entitled to see it.
        shipments = (make_shipment(shipment_id="RO-1"),)
        book = assess(shipments, POLICY)
        assert "RO-1" in render_exposures(book)


class TestTheReasonsOnThePage:
    """The reason on the page is the reason from the engine."""

    def test_the_page_shows_the_reason(self) -> None:
        book = assess((make_shipment(evidence_on_file=False),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert book.exposures[0].reason_text in text

    def test_the_page_shows_the_action(self) -> None:
        book = assess((make_shipment(evidence_on_file=False),), POLICY)
        text = "\n".join(render_exposure(book.exposures[0]))
        assert book.exposures[0].action_text in text


class TestThePageDoesNotContradictItself:
    """Nothing on the page says two things at once."""

    def test_a_qualified_shipment_does_not_say_money_is_at_stake(self) -> None:
        shipments = (make_shipment(value=1_000_000.0),)
        book = assess(shipments, POLICY)
        text = render_exposures(book)
        at_stake = _figure_on(text, "at stake if the claim fails")
        severity = _figure_on(text, "severity")
        assert at_stake == "0.00"
        assert severity == "none"

    def test_a_shipment_with_nothing_at_stake_does_not_say_to_set_money_aside(self) -> None:
        shipments = (make_shipment(claim_made=False, value=1_000_000.0),)
        book = assess(shipments, POLICY)
        text = render_exposures(book)
        assert "set aside" not in text

    def test_the_money_at_stake_on_the_page_adds_up_to_the_headline(self) -> None:
        shipments = (
            make_shipment(shipment_id="RO-1", domestic_value_share=0.10, value=100_000.0),
            make_shipment(shipment_id="RO-2", tariff_code="7606.11", shipped_from="Malaysia"),
        )
        book = assess(shipments, POLICY)
        text = render_exposures(book)
        # Each shipment has its own row. The reader adds them up and
        # has to arrive at the headline.
        figures = [
            row.split()[-1]
            for row in text.splitlines()
            if _is_the_labelled_row(row, "at stake if the claim fails")
        ]
        assert figures == ["8,000.00", "8,000.00"]
        assert "16,000.00 of preference is at stake" in render_book(book)

    def test_the_headline_does_not_count_what_is_not_in_question(self) -> None:
        shipments = (
            make_shipment(shipment_id="RO-1", value=1_000_000.0),
            make_shipment(shipment_id="RO-2", claim_made=False, value=1_000_000.0),
            make_shipment(shipment_id="RO-3", tariff_code="3926.90", value=1_000_000.0),
        )
        book = assess(shipments, POLICY)
        assert "0.00 of preference is at stake" in render_book(book)


@pytest.mark.parametrize(
    "value,expected",
    [(100_000.0, "8,000.00"), (1_234.56, "98.76"), (0.0, "0.00")],
)
def test_the_money_is_written_the_way_a_business_writes_it(value: float, expected: str) -> None:
    """Money has thousands separators and two decimal places."""
    book = assess((make_shipment(value=value),), POLICY)
    text = "\n".join(render_exposure(book.exposures[0]))
    assert _figure_on(text, "duty at 8.0% standard") == expected
