"""The engine: what it decides about each entry."""

from __future__ import annotations

from datetime import date

import pytest

from euv.engine import (
    assess,
    assess_entry,
    entries_needing_action,
    total_duty_shortfall,
    total_penalty,
    total_recoverable,
    total_remedy_cost,
    total_value_over_declared,
    worst_severity,
)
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
    charges: tuple[Charge, ...] | None = None,
    declared: tuple[EntryLine, ...] | None = None,
    **kwargs,
) -> Entry:
    """One import entry.

    A single line is accepted as well as a tuple of them, because a
    parenthesised line is not a tuple and the mistake is easy to make.
    """
    if charges is None:
        charges = (charge(),)
    elif isinstance(charges, Charge):
        charges = (charges,)
    if declared is None:
        declared = (line(),)
    elif isinstance(declared, EntryLine):
        declared = (declared,)
    return Entry(
        entry_number=kwargs.pop("entry_number", "IMP-001"),
        lodged_on=kwargs.pop("lodged_on", date(2026, 3, 10)),
        basis=kwargs.pop("basis", ValuationBasis.CIF),
        charges=charges,
        declared=declared,
        **kwargs,
    )


def make_policy(**kwargs) -> Policy:
    """The policy under test."""
    return Policy(as_at=AS_AT, **kwargs)


class TestTheValueComparison:
    """What the entry says against what the invoice says."""

    def test_an_entry_declared_at_the_invoice_value_is_correct(self) -> None:
        entry = make_entry()
        assessment = assess_entry(entry, make_policy())
        assert assessment.discrepancy is Discrepancy.NONE
        assert assessment.resolution is Resolution.CORRECTED
        assert assessment.severity is Severity.NONE

    def test_an_entry_declared_below_the_invoice_is_under_declared(self) -> None:
        entry = make_entry(declared=(line(value=60_000.0),))
        assessment = assess_entry(entry, make_policy())
        assert assessment.discrepancy is Discrepancy.UNDER_DECLARED
        assert assessment.value_gap == pytest.approx(40_000.0)

    def test_an_entry_declared_above_the_invoice_is_over_declared(self) -> None:
        entry = make_entry(declared=(line(value=140_000.0),))
        assessment = assess_entry(entry, make_policy())
        assert assessment.discrepancy is Discrepancy.OVER_DECLARED
        assert assessment.value_gap == pytest.approx(-40_000.0)

    def test_a_gap_inside_the_tolerance_is_not_a_gap(self) -> None:
        # A gap of one per cent is rounding in the invoice, not a
        # misdeclaration.
        entry = make_entry(declared=(line(value=99_000.0),))
        assessment = assess_entry(entry, make_policy())
        assert assessment.discrepancy is Discrepancy.NONE

    def test_a_gap_outside_the_tolerance_is_a_gap(self) -> None:
        entry = make_entry(declared=(line(value=97_000.0),))
        assessment = assess_entry(entry, make_policy())
        assert assessment.discrepancy is Discrepancy.UNDER_DECLARED


class TestTheBasis:
    """Comparing an invoice and an entry on the same basis."""

    def test_a_fob_invoice_is_grossed_up_to_cif(self) -> None:
        # The invoice is FOB 100,000 with 5,000 freight and 1,000
        # insurance. On a CIF basis it is 106,000.
        entry = make_entry(
            charges=(charge(quantity=1_000.0, unit_price=100.0),),
            declared=(line(value=106_000.0),),
            invoice_basis=ValuationBasis.FOB,
            freight=5_000.0,
            insurance=1_000.0,
        )
        assessment = assess_entry(entry, make_policy())
        assert assessment.invoice_value == pytest.approx(106_000.0)

    def test_a_cif_invoice_is_not_grossed_up_again(self) -> None:
        # The freight and insurance are already inside the line prices
        # on a CIF invoice, so adding them would count them twice.
        entry = make_entry(
            charges=(charge(quantity=1_000.0, unit_price=100.0),),
            declared=(line(value=100_000.0),),
            invoice_basis=ValuationBasis.CIF,
            freight=5_000.0,
            insurance=1_000.0,
        )
        assessment = assess_entry(entry, make_policy())
        assert assessment.invoice_value == pytest.approx(100_000.0)
        assert assessment.discrepancy is Discrepancy.NONE

    def test_a_fob_entry_is_grossed_up_to_cif(self) -> None:
        # The entry declared FOB 100,000, so on a CIF basis it is
        # 106,000 and it matches the CIF invoice.
        entry = make_entry(
            charges=(charge(quantity=1_000.0, unit_price=100.0),),
            declared=(line(value=100_000.0),),
            basis=ValuationBasis.FOB,
            invoice_basis=ValuationBasis.FOB,
            freight=5_000.0,
            insurance=1_000.0,
        )
        assessment = assess_entry(entry, make_policy())
        assert assessment.declared_value == pytest.approx(106_000.0)
        assert assessment.discrepancy is Discrepancy.NONE

    def test_a_fob_entry_against_a_cif_invoice_is_a_gap(self) -> None:
        # The invoice is CIF 100,000, freight and insurance included.
        # The entry declared the goods on their own without them, so
        # on a like-for-like basis it is short by exactly that much.
        entry = make_entry(
            charges=(charge(quantity=1_000.0, unit_price=100.0),),
            declared=(line(value=94_000.0),),
            basis=ValuationBasis.CIF,
            invoice_basis=ValuationBasis.CIF,
            freight=5_000.0,
            insurance=1_000.0,
        )
        assessment = assess_entry(entry, make_policy())
        assert assessment.value_gap == pytest.approx(6_000.0)

    def test_both_sides_are_put_on_the_same_basis(self) -> None:
        # The defect this pins: the invoice was put on CIF and the
        # declared value was not, so the two sides were compared on
        # different bases and the gap came out wrong.
        entry = make_entry(
            charges=(charge(quantity=1_000.0, unit_price=100.0),),
            declared=(line(value=100_000.0),),
            basis=ValuationBasis.FOB,
            invoice_basis=ValuationBasis.FOB,
            freight=5_000.0,
            insurance=1_000.0,
        )
        assessment = assess_entry(entry, make_policy())
        assert assessment.invoice_value == pytest.approx(106_000.0)
        assert assessment.declared_value == pytest.approx(106_000.0)


class TestTheDuty:
    """What duty should have been paid and what was."""

    def test_the_duty_is_worked_out_on_the_invoice_value(self) -> None:
        entry = make_entry()
        assessment = assess_entry(entry, make_policy())
        assert assessment.duty_assessed == pytest.approx(10_000.0)

    def test_the_duty_paid_is_at_the_code_that_was_declared(self) -> None:
        # The entry declared under a code with no duty on it, so
        # nothing was paid even though the invoice's code carries
        # ten per cent.
        entry = make_entry(
            charges=(charge(duty_rate=0.10),),
            declared=(line(duty_rate=0.0),),
        )
        assessment = assess_entry(entry, make_policy())
        assert assessment.duty_paid == pytest.approx(0.0)
        assert assessment.duty_shortfall == pytest.approx(10_000.0)

    def test_an_expired_rate_does_not_apply_to_a_declared_code(self) -> None:
        entry = make_entry(
            charges=(charge(duty_rate=0.10),),
            declared=(line(duty_rate=0.03),),
        )
        assessment = assess_entry(entry, make_policy())
        assert assessment.duty_paid == pytest.approx(3_000.0)

    def test_the_penalty_is_on_the_duty_that_was_not_paid(self) -> None:
        entry = make_entry(declared=(line(value=60_000.0),))
        assessment = assess_entry(entry, make_policy(penalty_rate=0.10))
        assert assessment.duty_shortfall == pytest.approx(4_000.0)
        assert assessment.penalty == pytest.approx(400.0)

    def test_the_penalty_is_not_charged_on_an_over_declared_entry(self) -> None:
        # An over-declaration means too much duty was paid, not too
        # little, so no penalty is due. The duty paid here is well
        # above the duty assessed, so a penalty computed on the
        # difference would be plainly wrong.
        entry = make_entry(declared=(line(value=140_000.0),))
        assessment = assess_entry(entry, make_policy())
        assert assessment.duty_assessed == pytest.approx(10_000.0)
        assert assessment.duty_paid == pytest.approx(14_000.0)
        assert assessment.duty_shortfall == pytest.approx(0.0)
        assert assessment.penalty == pytest.approx(0.0)


class TestTheTariffCode:
    """An entry declared under the wrong tariff code."""

    def test_the_mismatch_is_reported(self) -> None:
        entry = make_entry(declared=(line(tariff_code="6109.10"),))
        assessment = assess_entry(entry, make_policy())
        assert assessment.tariff_mismatch is True
        assert assessment.discrepancy is Discrepancy.BASIS_MISMATCH

    def test_the_duty_is_assessed_at_the_declared_code(self) -> None:
        # The whole point of the case: the duty came out at the rate
        # of the code that was declared, not the invoice's code.
        entry = make_entry(
            charges=(charge(duty_rate=0.10),),
            declared=(line(duty_rate=0.0, tariff_code="6109.10"),),
        )
        assessment = assess_entry(entry, make_policy())
        assert assessment.duty_at_declared_codes == pytest.approx(0.0)
        assert assessment.duty_assessed == pytest.approx(10_000.0)

    def test_the_matching_code_is_not_a_mismatch(self) -> None:
        entry = make_entry()
        assessment = assess_entry(entry, make_policy())
        assert assessment.tariff_mismatch is False


class TestTheQuantity:
    """A declared quantity that does not match the invoice."""

    def test_a_mismatched_quantity_is_reported(self) -> None:
        # The declared total is right, but the quantity is not, so the
        # entry does not describe the goods.
        entry = make_entry(
            charges=(charge(quantity=1_000.0, unit_price=100.0),),
            declared=(line(quantity=900.0, value=100_000.0),),
        )
        assessment = assess_entry(entry, make_policy())
        assert assessment.discrepancy is Discrepancy.QUANTITY_MISMATCH
        assert assessment.quantity_gap == pytest.approx(100.0)

    def test_a_quantity_inside_the_tolerance_is_not_a_mismatch(self) -> None:
        entry = make_entry(
            charges=(charge(quantity=1_000.0, unit_price=100.0),),
            declared=(line(quantity=995.0, value=100_000.0),),
        )
        assessment = assess_entry(entry, make_policy())
        assert assessment.discrepancy is Discrepancy.NONE

    def test_the_goods_left_out_are_worth_something(self) -> None:
        entry = make_entry(
            charges=(charge(quantity=1_000.0, unit_price=100.0, duty_rate=0.10),),
            declared=(line(quantity=900.0, value=100_000.0),),
        )
        assessment = assess_entry(entry, make_policy())
        # 100 units at 100 is 10,000 of goods, with 1,000 of duty.
        assert assessment.quantity_value_gap == pytest.approx(11_000.0)

    def test_the_risk_is_the_value_of_the_goods_left_out(self) -> None:
        entry = make_entry(
            charges=(charge(quantity=1_000.0, unit_price=100.0, duty_rate=0.10),),
            declared=(line(quantity=900.0, value=100_000.0),),
        )
        assessment = assess_entry(entry, make_policy())
        assert assessment.risk_amount == pytest.approx(11_000.0)


class TestTheOverDeclaration:
    """An entry declared above what the invoice says."""

    def test_the_duty_overpaid_can_be_claimed_back(self) -> None:
        entry = make_entry(declared=(line(value=140_000.0),))
        assessment = assess_entry(entry, make_policy())
        assert assessment.recoverable == pytest.approx(4_000.0)

    def test_the_value_over_declared_is_reported(self) -> None:
        entry = make_entry(declared=(line(value=140_000.0),))
        assessment = assess_entry(entry, make_policy())
        assert assessment.value_over_declared == pytest.approx(40_000.0)

    def test_a_duty_free_line_recovers_nothing_but_still_costs(self) -> None:
        # Nothing to claim back, but the business has tied up value it
        # does not owe.
        entry = make_entry(
            charges=(charge(duty_rate=0.0),),
            declared=(line(value=140_000.0, duty_rate=0.0),),
        )
        assessment = assess_entry(entry, make_policy())
        assert assessment.recoverable == pytest.approx(0.0)
        assert assessment.value_over_declared == pytest.approx(40_000.0)
        assert assessment.risk_amount == pytest.approx(40_000.0)

    def test_it_is_told_to_reassess(self) -> None:
        entry = make_entry(declared=(line(value=140_000.0),))
        assessment = assess_entry(entry, make_policy())
        assert assessment.resolution is Resolution.REASSESS


class TestTheRisk:
    """How much money is behind each problem."""

    def test_an_under_declaration_risks_the_duty_and_the_penalty(self) -> None:
        entry = make_entry(declared=(line(value=60_000.0),))
        assessment = assess_entry(entry, make_policy(penalty_rate=0.10))
        assert assessment.risk_amount == pytest.approx(4_400.0)

    def test_a_correct_entry_risks_nothing(self) -> None:
        entry = make_entry()
        assessment = assess_entry(entry, make_policy())
        assert assessment.risk_amount == pytest.approx(0.0)

    def test_a_value_gap_with_no_duty_consequence_still_risks_the_gap(self) -> None:
        # Duty falls on the goods value, so a gap in the freight
        # attracts no duty. The declared value is still wrong, and that
        # is what gets an entry queried.
        entry = make_entry(
            charges=(charge(quantity=1_000.0, unit_price=100.0, duty_rate=0.0),),
            declared=(line(value=60_000.0, duty_rate=0.0),),
        )
        assessment = assess_entry(entry, make_policy())
        assert assessment.duty_shortfall == pytest.approx(0.0)
        assert assessment.risk_amount == pytest.approx(40_000.0)


class TestTheSeverity:
    """How serious each problem is."""

    def test_the_band_is_cut_on_the_money_at_risk(self) -> None:
        entry = make_entry(declared=(line(value=60_000.0),))
        assessment = assess_entry(entry, make_policy())
        # 4,000 of duty and 400 of penalty.
        assert assessment.risk_amount == pytest.approx(4_400.0)
        assert assessment.severity is Severity.MEDIUM

    def test_a_big_gap_is_critical(self) -> None:
        entry = make_entry(
            charges=(charge(quantity=1_000.0, unit_price=1_000.0, duty_rate=0.10),),
            declared=(line(quantity=1_000.0, value=100_000.0),),
        )
        assessment = assess_entry(entry, make_policy())
        assert assessment.severity is Severity.CRITICAL

    def test_a_correct_entry_is_not_a_severity(self) -> None:
        entry = make_entry()
        assessment = assess_entry(entry, make_policy())
        assert assessment.severity is Severity.NONE


class TestTheLateness:
    """Entries that were lodged late, or not at all."""

    def test_an_entry_that_was_not_lodged_is_late(self) -> None:
        entry = make_entry(lodged=False, lodged_on=None, due_on=date(2026, 3, 20))
        assessment = assess_entry(entry, make_policy())
        assert assessment.overdue is True
        assert assessment.days_overdue == 11
        assert assessment.discrepancy is Discrepancy.LATE
        assert assessment.resolution is Resolution.LODGE_THE_ENTRY

    def test_an_entry_lodged_on_time_is_not_late(self) -> None:
        # The due date is in the past, but the entry was lodged on
        # time. That is not a late entry.
        entry = make_entry(lodged=True, lodged_on=date(2026, 3, 10), due_on=date(2026, 3, 20))
        assessment = assess_entry(entry, make_policy())
        assert assessment.overdue is False
        assert assessment.discrepancy is Discrepancy.NONE
        assert assessment.resolution is Resolution.CORRECTED

    def test_an_entry_lodged_after_the_due_date_is_late(self) -> None:
        entry = make_entry(
            lodged=True,
            lodged_on=date(2026, 3, 29),
            due_on=date(2026, 3, 25),
        )
        assessment = assess_entry(entry, make_policy())
        assert assessment.overdue is True
        assert assessment.days_overdue == 4
        assert assessment.resolution is Resolution.LATE_LODGEMENT

    def test_the_cost_of_the_delay_accrues_by_the_day(self) -> None:
        entry = make_entry(lodged=False, lodged_on=None, due_on=date(2026, 3, 20))
        assessment = assess_entry(entry, make_policy(daily_cost=45.0))
        assert assessment.remedy_cost == pytest.approx(495.0)

    def test_a_late_entry_that_is_otherwise_wrong_costs_both(self) -> None:
        entry = make_entry(
            declared=(line(value=60_000.0),),
            lodged=False,
            lodged_on=None,
            due_on=date(2026, 3, 20),
        )
        assessment = assess_entry(entry, make_policy(daily_cost=45.0))
        assert assessment.discrepancy is Discrepancy.UNDER_DECLARED
        assert assessment.remedy_cost == pytest.approx(250.0 + 495.0)


class TestTheAcceptedEntry:
    """An entry customs has already accepted."""

    def test_it_cannot_be_amended_so_an_amendment_is_asked_for(self) -> None:
        entry = make_entry(declared=(line(value=60_000.0),), accepted=True)
        assessment = assess_entry(entry, make_policy())
        assert assessment.resolution is Resolution.REQUEST_AMENDMENT

    def test_an_entry_that_is_not_accepted_can_be_amended(self) -> None:
        entry = make_entry(declared=(line(value=60_000.0),), accepted=False)
        assessment = assess_entry(entry, make_policy())
        assert assessment.resolution is Resolution.AMEND_THE_ENTRY


class TestTheBook:
    """The book of entries."""

    def test_every_entry_is_assessed(self) -> None:
        entries = (
            make_entry(entry_number="IMP-001"),
            make_entry(entry_number="IMP-002", declared=(line(value=60_000.0),)),
        )
        assessments = assess(entries, make_policy())
        assert len(assessments) == 2
        assert [a.entry.entry_number for a in assessments] == ["IMP-001", "IMP-002"]

    def test_the_duty_shortfall_is_added_up(self) -> None:
        entries = (
            make_entry(entry_number="IMP-001", declared=(line(value=60_000.0),)),
            make_entry(entry_number="IMP-002", declared=(line(value=80_000.0),)),
        )
        assessments = assess(entries, make_policy())
        # 4,000 short on the first entry and 2,000 on the second.
        assert total_duty_shortfall(assessments) == pytest.approx(6_000.0)

    def test_the_penalty_is_added_up(self) -> None:
        entries = (
            make_entry(entry_number="IMP-001", declared=(line(value=60_000.0),)),
        )
        assessments = assess(entries, make_policy(penalty_rate=0.10))
        assert total_penalty(assessments) == pytest.approx(400.0)

    def test_the_recoverable_is_added_up(self) -> None:
        entries = (
            make_entry(entry_number="IMP-001", declared=(line(value=140_000.0),)),
        )
        assessments = assess(entries, make_policy())
        assert total_recoverable(assessments) == pytest.approx(4_000.0)

    def test_the_value_over_declared_is_added_up(self) -> None:
        entries = (
            make_entry(entry_number="IMP-001", declared=(line(value=140_000.0),)),
        )
        assessments = assess(entries, make_policy())
        assert total_value_over_declared(assessments) == pytest.approx(40_000.0)

    def test_the_remedy_cost_is_added_up(self) -> None:
        entries = (
            make_entry(entry_number="IMP-001", declared=(line(value=60_000.0),)),
            make_entry(entry_number="IMP-002", declared=(line(value=80_000.0),)),
        )
        assessments = assess(entries, make_policy(amendment_cost=250.0))
        assert total_remedy_cost(assessments) == pytest.approx(500.0)

    def test_the_entries_needing_action_are_the_wrong_ones(self) -> None:
        entries = (
            make_entry(entry_number="IMP-001"),
            make_entry(entry_number="IMP-002", declared=(line(value=60_000.0),)),
        )
        assessments = assess(entries, make_policy())
        action = entries_needing_action(assessments)
        assert [a.entry.entry_number for a in action] == ["IMP-002"]

    def test_the_worst_severity_is_among_the_entries_needing_action(self) -> None:
        # A correct entry has a severity of none, so it can never be
        # the book-wide worst. The fixture only holds if the correct
        # entry is the bigger shipment: a big entry that is right and a
        # small entry that is wrong would give the same answer under
        # either rule, and the test would guard nothing.
        entries = (
            make_entry(
                entry_number="IMP-001",
                charges=(charge(quantity=1_000.0, unit_price=1_000.0, duty_rate=0.10),),
                declared=(line(quantity=1_000.0, value=1_000_000.0),),
            ),
            make_entry(
                entry_number="IMP-002",
                charges=(charge(quantity=100.0, unit_price=1_000.0, duty_rate=0.10),),
                declared=(line(quantity=100.0, value=50_000.0),),
            ),
        )
        assessments = assess(entries, make_policy())
        by_number = {a.entry.entry_number: a for a in assessments}
        assert by_number["IMP-001"].severity is Severity.NONE
        assert by_number["IMP-002"].severity is Severity.HIGH
        assert worst_severity(assessments) is Severity.HIGH

    def test_a_book_with_nothing_wrong_has_no_worst_severity(self) -> None:
        entries = (make_entry(entry_number="IMP-001"),)
        assessments = assess(entries, make_policy())
        assert worst_severity(assessments) is Severity.NONE
