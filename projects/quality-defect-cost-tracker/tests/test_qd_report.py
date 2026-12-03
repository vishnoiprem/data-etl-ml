"""What the report says.

A report is only useful if the reader can check the working. These
tests pin the things a reader must be told:

- which rate decided the verdict
- what the money splits into, and who each part belongs to
- which suppliers are worth a conversation, and which are not
- the cost of the defects that reached the customer, kept apart
"""

from __future__ import annotations

from datetime import date

import pytest

from qdef import (
    Cause,
    Defect,
    Disposition,
    Outcome,
    Policy,
    Shipment,
    Supplier,
    plan,
    render_plan,
    render_quality,
)

DAY = date(2026, 3, 1)


def _defect(
    quantity: int = 10,
    value: float = 100.0,
    disposition: Disposition = Disposition.SCRAP,
    cause: Cause = Cause.SUPPLIER,
    found_at: str = "incoming",
) -> Defect:
    return Defect(
        defect_id="D-1",
        supplier_name="Ardley",
        quantity=quantity,
        defective_value=value,
        disposition=disposition,
        cause=cause,
        found_at=found_at,
        found_date=DAY,
    )


def _supplier(
    defects: tuple[Defect, ...] = (),
    units: int = 1000,
    value: float = 10_000.0,
    inspection_rate: float = 0.0,
    inspection_cost: float = 0.0,
    name: str = "Ardley",
) -> Supplier:
    return Supplier(
        supplier_name=name,
        shipments=(
            Shipment(
                shipment_id="S-1",
                supplier_name=name,
                units_received=units,
                goods_value=value,
                defects=defects,
                received_date=date(2026, 2, 1),
            ),
        ),
        inspection_rate=inspection_rate,
        inspection_cost=inspection_cost,
    )


POLICY = Policy(
    rework_cost=18.0,
    return_freight=6.0,
    callout_cost=140.0,
    margin=0.30,
    cost_of_money=0.08,
    return_days=45,
)


class TestTheSupplierReport:
    """One supplier's record."""

    def test_it_names_the_supplier(self):
        text = render_quality(plan([_supplier()], POLICY).qualities[0])
        assert "Ardley" in text

    def test_it_states_the_verdict(self):
        text = render_quality(plan([_supplier()], POLICY).qualities[0])
        assert "GOOD" in text

    def test_it_says_why(self):
        text = render_quality(plan([_supplier()], POLICY).qualities[0])
        assert "WHY" in text

    def test_it_shows_the_cost_of_the_defects_the_business_found(self):
        defects = (_defect(quantity=10, value=1000.0),)
        text = render_quality(plan([_supplier(defects=defects)], POLICY).qualities[0])
        assert "the defects the business found" in text
        assert "1,000.00" in text

    def test_it_shows_the_cost_of_the_defects_that_reached_a_customer(self):
        defects = (_defect(quantity=2, value=200.0, disposition=Disposition.CLAIM,
                           found_at="customer"),)
        text = render_quality(plan([_supplier(defects=defects)], POLICY).qualities[0])
        assert "the defects that reached customers" in text
        assert "480.00" in text

    def test_it_shows_the_inspection_cost(self):
        supplier = _supplier(inspection_rate=1.0, inspection_cost=2.0)
        text = render_quality(plan([supplier], POLICY).qualities[0])
        assert "looking for the defects" in text
        assert "2,000.00" in text

    def test_it_shows_the_cost_of_money_on_unsold_goods(self):
        defects = (_defect(quantity=10, value=1000.0),)
        text = render_quality(plan([_supplier(defects=defects)], POLICY).qualities[0])
        assert "the cost of money on unsold goods" in text
        assert "80.00" in text

    def test_it_says_which_rate_decided_it(self):
        defects = (
            _defect(quantity=90, value=900.0, cause=Cause.SPECIFICATION),
            _defect(quantity=10, value=100.0, cause=Cause.SUPPLIER),
        )
        text = render_quality(plan([_supplier(defects=defects)], POLICY).qualities[0])
        assert "what decided it" in text

    def test_it_shows_whose_fault_the_cost_is(self):
        text = render_quality(plan([_supplier()], POLICY).qualities[0])
        assert "WHOSE FAULT" in text
        assert "the supplier should be held to" in text
        assert "the business's own doing" in text

    def test_it_shows_the_inspection_as_nobodys_fault_and_the_right_amount(self):
        supplier = _supplier(inspection_rate=1.0, inspection_cost=2.0)
        text = render_quality(plan([supplier], POLICY).qualities[0])
        line = next(
            line for line in text.splitlines() if "nobody's: the cost of looking" in line
        )
        # 1,000 units inspected at 2.00 each.
        assert "2,000.00" in line

    def test_it_says_the_figure_is_understated_when_the_margin_is_not_known(self):
        defects = (_defect(quantity=10, value=1000.0, disposition=Disposition.REWORK),)
        policy = Policy(rework_cost=18.0, margin=None)
        text = render_quality(plan([_supplier(defects=defects)], policy).qualities[0])
        assert "THE MARGIN IS NOT KNOWN" in text
        assert "understated" in text

    def test_it_does_not_say_the_figure_is_understated_when_the_margin_is_known(self):
        defects = (_defect(quantity=10, value=1000.0, disposition=Disposition.REWORK),)
        text = render_quality(plan([_supplier(defects=defects)], POLICY).qualities[0])
        assert "THE MARGIN IS NOT KNOWN" not in text

    def test_it_shows_the_escapes_in_units(self):
        defects = (_defect(quantity=4, found_at="customer"),)
        text = render_quality(plan([_supplier(defects=defects)], POLICY).qualities[0])
        assert "4 units reached a customer" in text

    def test_it_says_when_nothing_escaped(self):
        text = render_quality(plan([_supplier()], POLICY).qualities[0])
        assert "none: every defect was caught" in text


class TestTheBookReport:
    """The whole book."""

    def _book(self):
        good = _supplier(name="Good Co")
        bad = _supplier(
            defects=(_defect(quantity=100, value=5000.0),),
            name="Bad Co",
        )
        return plan([good, bad], POLICY)

    def test_it_states_the_books_total_cost(self):
        text = render_plan(self._book())
        assert "of quality cost across the book" in text

    def test_it_says_how_many_units_reached_customers(self):
        text = render_plan(self._book())
        assert "units reached customers" in text

    def test_it_has_a_worth_a_conversation_section(self):
        text = render_plan(self._book())
        assert "WORTH A CONVERSATION" in text

    def test_it_has_a_not_worth_a_conversation_section(self):
        text = render_plan(self._book())
        assert "NOT WORTH A CONVERSATION YET" in text

    def test_the_bad_supplier_is_on_the_list_and_the_good_one_is_not(self):
        text = render_plan(self._book())
        on_list = text.split("WORTH A CONVERSATION")[1].split("NOT WORTH")[0]
        off_list = text.split("NOT WORTH A CONVERSATION YET")[1]
        assert "Bad Co" in on_list
        assert "Good Co" not in on_list
        assert "Good Co" in off_list

    def test_the_table_is_ranked_by_cost(self):
        text = render_plan(self._book())
        table = text.split("EVERY SUPPLIER")[1]
        assert table.index("Bad Co") < table.index("Good Co")

    def test_it_says_who_each_part_of_the_money_belongs_to(self):
        text = render_plan(self._book())
        assert "the suppliers should be held to" in text
        assert "the business's own doing" in text
        assert "nobody's: the cost of looking" in text

    def test_it_has_a_section_for_the_businesss_own_doing(self):
        supplier = _supplier(
            defects=(_defect(quantity=100, value=5000.0, cause=Cause.SPECIFICATION),),
            name="Own Fault Co",
        )
        text = render_plan(plan([supplier], POLICY))
        assert "THE BUSINESS'S OWN DOING" in text
        assert "Own Fault Co" in text.split("THE BUSINESS'S OWN DOING")[1]

    def test_it_has_a_section_for_the_cost_that_belongs_to_nobody(self):
        supplier = _supplier(inspection_rate=1.0, inspection_cost=2.0)
        text = render_plan(plan([supplier], POLICY))
        assert "NOBODY'S FAULT" in text

    def test_an_empty_book_says_there_is_nothing_to_judge(self):
        text = render_plan(plan([], POLICY))
        assert "nothing in the book to judge" in text

    def test_it_explains_what_the_numbers_are(self):
        text = render_plan(self._book())
        assert "WHAT THE NUMBERS ARE" in text
        assert "a bill for what happened" in text
        assert "a standing cost, paid every time" in text
