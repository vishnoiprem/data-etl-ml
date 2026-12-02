"""The report: what the reader sees."""

from __future__ import annotations

from datetime import date

from euv.engine import assess
from euv.model import (
    Charge,
    Discrepancy,
    Entry,
    EntryLine,
    Policy,
    Resolution,
    Severity,
    ValuationBasis,
)
from euv.report import render_book, render_entries, render_entry, render_report

AS_AT = date(2026, 3, 31)


def charge(
    reference: str = "A-1",
    *,
    quantity: float = 1_000.0,
    unit_price: float = 100.0,
    tariff_code: str = "6205.20",
    duty_rate: float = 0.10,
) -> Charge:
    """One line on an invoice."""
    return Charge(
        reference=reference,
        description="Test goods",
        quantity=quantity,
        unit_price=unit_price,
        tariff_code=tariff_code,
        duty_rate=duty_rate,
    )


def line(
    reference: str = "A-1",
    *,
    quantity: float = 1_000.0,
    value: float = 100_000.0,
    tariff_code: str = "6205.20",
    duty_rate: float = 0.10,
) -> EntryLine:
    """One line as it was declared."""
    return EntryLine(
        reference=reference,
        quantity=quantity,
        declared_value=value,
        tariff_code=tariff_code,
        declared_duty_rate=duty_rate,
    )


def make_entry(
    entry_number: str = "IMP-001",
    charges: tuple[Charge, ...] | None = None,
    declared: tuple[EntryLine, ...] | None = None,
    **kwargs,
) -> Entry:
    """One import entry."""
    if charges is None:
        charges = (charge(),)
    if declared is None:
        declared = (line(),)
    return Entry(
        entry_number=entry_number,
        lodged_on=kwargs.pop("lodged_on", date(2026, 3, 10)),
        basis=kwargs.pop("basis", ValuationBasis.CIF),
        charges=charges,
        declared=declared,
        **kwargs,
    )


def make_policy(**kwargs) -> Policy:
    """The policy under test."""
    return Policy(as_at=AS_AT, **kwargs)


def build_book() -> tuple[Entry, ...]:
    """A book with one of every case."""
    return (
        make_entry("IMP-001"),
        make_entry(
            "IMP-002",
            declared=(line(value=60_000.0),),
        ),
        make_entry(
            "IMP-003",
            charges=(charge(duty_rate=0.0),),
            declared=(line(value=140_000.0, duty_rate=0.0),),
        ),
        make_entry(
            "IMP-004",
            charges=(charge(duty_rate=0.10),),
            declared=(line(duty_rate=0.0, tariff_code="6109.10"),),
        ),
        make_entry(
            "IMP-005",
            charges=(charge(duty_rate=0.10),),
            declared=(line(quantity=900.0),),
        ),
        make_entry(
            "IMP-006",
            lodged=False,
            lodged_on=None,
            due_on=date(2026, 3, 20),
        ),
        make_entry(
            "IMP-007",
            lodged=True,
            lodged_on=date(2026, 3, 29),
            due_on=date(2026, 3, 25),
        ),
        make_entry(
            "IMP-008",
            declared=(line(value=60_000.0),),
            accepted=True,
        ),
    )


def section(text: str, heading: str, until: str) -> str:
    """One section of the report, from its heading to the next one."""
    start = text.index(heading)
    end = text.index(until, start)
    return text[start:end]


class TestTheHeadline:
    """The book at the top of the page."""

    def test_it_counts_the_entries(self) -> None:
        book = build_book()
        text = render_book(assess(book, make_policy()), make_policy())
        assert "8 import entries" in text

    def test_it_counts_the_correct_and_the_wrong(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        correct = sum(1 for a in assessments if a.discrepancy is Discrepancy.NONE)
        text = render_book(assessments, make_policy())
        assert f"{correct} of them were declared correctly" in text
        assert f"{len(assessments) - correct} of them need something done" in text

    def test_the_worst_severity_is_among_the_entries_needing_action(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        action = [a for a in assessments if a.discrepancy is not Discrepancy.NONE]
        worst = max(action, key=lambda a: a.risk_amount)
        assert f"the worst of them is {worst.severity.value}" in text

    def test_it_states_the_duty_declared_short(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        expected = sum(a.duty_shortfall for a in assessments)
        assert f"{expected:,.2f} of duty was declared short" in text

    def test_it_states_the_penalty_separately(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        expected = sum(a.penalty for a in assessments)
        assert f"{expected:,.2f} is the penalty that goes with it" in text

    def test_it_states_the_value_over_declared(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        expected = sum(a.value_over_declared for a in assessments)
        assert f"{expected:,.2f} of value was declared above" in text

    def test_it_says_the_invoice_value_is_on_a_cif_basis(self) -> None:
        book = build_book()
        text = render_book(assess(book, make_policy()), make_policy())
        assert "of value came in across the book, on a cif basis" in text


class TestTheAttentionList:
    """The entries that need something done."""

    def test_it_lists_the_entries_needing_action(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = section(
            render_book(assessments, make_policy()),
            "WHAT NEEDS ATTENTION",
            "WHAT TO DO",
        )
        for assessment in assessments:
            if assessment.discrepancy is Discrepancy.NONE:
                assert assessment.entry.entry_number not in text
            else:
                assert assessment.entry.entry_number in text

    def test_the_figure_beside_an_entry_is_the_money_at_risk(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = section(
            render_book(assessments, make_policy()),
            "WHAT NEEDS ATTENTION",
            "WHAT TO DO",
        )
        for assessment in assessments:
            if assessment.discrepancy is Discrepancy.NONE:
                continue
            assert f"{assessment.risk_amount:,.2f}" in text

    def test_it_says_what_the_figures_are(self) -> None:
        book = build_book()
        text = render_book(assess(book, make_policy()), make_policy())
        assert "the figures are the money at risk on each entry" in text

    def test_it_names_the_resolution(self) -> None:
        book = build_book()
        text = render_book(assess(book, make_policy()), make_policy())
        assert "amend the entry" in text
        assert "request an amendment" in text
        assert "reassess the entry" in text
        assert "lodge the entry" in text


class TestWhatToDo:
    """The advice."""

    def test_an_under_declared_entry_is_told_to_amend(self) -> None:
        book = build_book()
        text = render_book(assess(book, make_policy()), make_policy())
        assert "Amend the entry before it is accepted" in text

    def test_it_names_the_duty_that_was_not_paid(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        entry = next(a for a in assessments if a.entry.entry_number == "IMP-002")
        assert f"{entry.duty_shortfall:,.2f} of duty was not" in text

    def test_a_value_gap_with_no_duty_says_so(self) -> None:
        # The declared value is wrong but no duty turned on it. The
        # report has to say that, rather than implying duty is unpaid.
        book = (
            make_entry(
                "IMP-001",
                charges=(charge(duty_rate=0.0),),
                declared=(line(value=60_000.0, duty_rate=0.0),),
            ),
        )
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        assert "The duty came out the same" in text
        assert "there is no duty unpaid on this one" in text

    def test_an_over_declaration_says_it_can_be_reassessed(self) -> None:
        book = (
            make_entry("IMP-001", declared=(line(value=140_000.0),)),
        )
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        assert "ask for a reassessment of the entry" in text

    def test_an_over_declaration_with_no_duty_says_the_cash_is_tied_up(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        entry = next(a for a in assessments if a.entry.entry_number == "IMP-003")
        assert "No duty can be claimed back" in text
        assert f"{entry.value_over_declared:,.2f} of value was overstated" in text
        # The reader has to be told the money is tied up at the border,
        # and what to ask for, or the advice stops short of a next
        # step.
        assert "tied up at the border that it does not owe" in text
        assert "Ask for a reassessment so the entry comes down" in text

    def test_a_tariff_mismatch_says_which_rate_was_used(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        entry = next(a for a in assessments if a.entry.entry_number == "IMP-004")
        assert f"{entry.duty_at_declared_codes:,.2f} was assessed" in text
        assert f"where {entry.duty_assessed:,.2f} should have been" in text

    def test_a_quantity_mismatch_says_what_the_goods_are_worth(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        entry = next(a for a in assessments if a.entry.entry_number == "IMP-005")
        assert "declares a quantity that does not match the invoice" in text
        assert f"{entry.quantity_value_gap:,.2f}" in text

    def test_a_quantity_gap_is_counted_in_units_and_not_in_money(self) -> None:
        # A quantity is a number of goods. Rendered as a currency
        # amount, a hundred units read as a hundred dollars.
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        entry = next(a for a in assessments if a.entry.entry_number == "IMP-005")
        assert f"{entry.quantity_gap:,.0f} units" in text
        assert f"{entry.quantity_gap:,.2f}" not in text

    def test_an_unlodged_entry_is_told_to_lodge_it(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        entry = next(a for a in assessments if a.entry.entry_number == "IMP-006")
        assert "has not been lodged" in text
        assert f"{entry.days_overdue} days after it was due" in text

    def test_a_late_lodgement_is_told_it_was_lodged_late(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        entry = next(a for a in assessments if a.entry.entry_number == "IMP-007")
        assert "was lodged on 2026-03-29" in text
        assert f"{entry.days_overdue} days late" in text

    def test_a_late_lodgement_does_not_say_the_goods_are_held(self) -> None:
        # It was lodged. The goods are not being held without a
        # declaration, and saying so would be wrong.
        book = build_book()
        assessments = assess(book, make_policy())
        text = section(
            render_book(assessments, make_policy()),
            "WHAT TO DO",
            "WHAT CAN BE CLAIMED BACK",
        )
        entry = next(a for a in assessments if a.entry.entry_number == "IMP-007")
        block = text[text.index("IMP-007") :]
        block = block[: block.index("IMP-006") + 200] if "IMP-006" in block else block
        assert "goods are being held without a declaration" not in block

    def test_an_accepted_entry_is_told_to_ask_for_an_amendment(self) -> None:
        book = build_book()
        text = render_book(assess(book, make_policy()), make_policy())
        assert "The entry has already been accepted" in text


class TestWhatCanBeClaimedBack:
    """The duty that was overpaid."""

    def test_it_says_when_there_is_nothing_to_claim(self) -> None:
        book = build_book()
        text = render_book(assess(book, make_policy()), make_policy())
        assert "nothing: no entry was over-declared on a line that carries duty" in text

    def test_it_lists_the_duty_that_can_be_claimed_back(self) -> None:
        book = (
            make_entry("IMP-001", declared=(line(value=140_000.0),)),
        )
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        assert "IMP-001" in text
        assert "4,000.00 of duty was overpaid" in text


class TestTheEntryBlock:
    """One entry's block."""

    def test_it_shows_both_bases(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        entry = next(a for a in assessments if a.entry.entry_number == "IMP-001")
        text = "\n".join(render_entry(entry, make_policy()))
        assert "invoice basis   cif" in text
        assert "declared basis  cif" in text

    def test_it_shows_the_duty_at_the_declared_codes(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        entry = next(a for a in assessments if a.entry.entry_number == "IMP-004")
        text = "\n".join(render_entry(entry, make_policy()))
        assert "duty at codes   0.00" in text
        assert "duty assessed   10,000.00" in text

    def test_it_shows_the_quantity_gap(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        entry = next(a for a in assessments if a.entry.entry_number == "IMP-005")
        text = "\n".join(render_entry(entry, make_policy()))
        assert "quantity gap    100 units" in text

    def test_it_says_not_lodged_for_an_entry_that_was_not(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        entry = next(a for a in assessments if a.entry.entry_number == "IMP-006")
        text = "\n".join(render_entry(entry, make_policy()))
        assert "lodged          not lodged" in text


class TestTheWholeReport:
    """The whole page."""

    def test_it_has_the_sections(self) -> None:
        book = build_book()
        text = render_report(assess(book, make_policy()), make_policy())
        for heading in (
            "IMPORT ENTRY VALUE ACCURACY",
            "WHAT NEEDS ATTENTION",
            "WHAT TO DO",
            "WHAT CAN BE CLAIMED BACK",
            "WHAT THE RESOLUTIONS MEAN",
            "WHAT THE SEVERITIES MEAN",
            "THE ENTRIES",
        ):
            assert heading in text

    def test_it_explains_every_resolution(self) -> None:
        book = build_book()
        text = render_report(assess(book, make_policy()), make_policy())
        for resolution in Resolution:
            assert resolution.value in text

    def test_it_explains_every_severity(self) -> None:
        book = build_book()
        text = render_report(assess(book, make_policy()), make_policy())
        for severity in Severity:
            assert severity.value in text

    def test_it_explains_every_discrepancy(self) -> None:
        book = build_book()
        text = render_report(assess(book, make_policy()), make_policy())
        for discrepancy in Discrepancy:
            assert discrepancy.value in text

    def test_every_entry_has_a_block(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_entries(assessments, make_policy())
        for assessment in assessments:
            assert f"  {assessment.entry.entry_number}" in text
