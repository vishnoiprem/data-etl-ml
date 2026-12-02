"""The engine of the quality-defect cost tracker.

The tests here are about the arithmetic and the judgement. They are
written to fail if the engine goes back to any of the mistakes it
has already had:

- a defect cost that does not depend on the disposition
- a margin charged on a defect that was never reworked
- a return counted as a loss when the money comes back
- an escape counted as one record rather than as units
- a supplier judged on defects the business caused itself
- an inspection put on the supplier's bill
- a share diluted by a denominator it should not be in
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
    average_days_to_detect,
    defect_cost_of,
    escape_cost_of,
    holding_cost_of,
    outcome_for,
    plan,
    quality_for,
    reason_for,
    supplier_fault_cost_of,
    unsellable_value_of,
)

DAY = date(2026, 3, 1)


def _defect(
    quantity: int = 10,
    value: float = 100.0,
    disposition: Disposition = Disposition.SCRAP,
    cause: Cause = Cause.SUPPLIER,
    found_at: str = "incoming",
    found_date: date = DAY,
) -> Defect:
    return Defect(
        defect_id="D-1",
        supplier_name="Ardley",
        quantity=quantity,
        defective_value=value,
        disposition=disposition,
        cause=cause,
        found_at=found_at,
        found_date=found_date,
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


class TestTheCostOfADefect:
    """What one defect costs, decided by what happened to it."""

    def test_a_scrapped_unit_costs_what_it_was_worth(self):
        defect = _defect(quantity=10, value=1000.0, disposition=Disposition.SCRAP)
        assert defect_cost_of(defect, POLICY) == pytest.approx(1000.0)

    def test_a_reworked_unit_costs_the_rework(self):
        defect = _defect(quantity=10, value=1000.0, disposition=Disposition.REWORK)
        # 10 units at 18.00 each, plus the margin on 1,000.00 of goods.
        assert defect_cost_of(defect, POLICY) == pytest.approx(180.0 + 300.0)

    def test_a_reworked_unit_without_a_known_margin_costs_only_the_rework(self):
        defect = _defect(quantity=10, value=1000.0, disposition=Disposition.REWORK)
        # No margin has been given. The rework still costs what it
        # costs, and no margin is charged on top of it.
        policy = Policy(rework_cost=18.0)
        assert policy.knows_margin is False
        assert defect_cost_of(defect, policy) == pytest.approx(180.0)

    def test_a_reworked_unit_with_a_known_margin_carries_the_lost_margin(self):
        defect = _defect(quantity=10, value=1000.0, disposition=Disposition.REWORK)
        policy = Policy(rework_cost=18.0, margin=0.30)
        # The rework, plus the margin on the 1,000.00 of goods that
        # were reworked and will never earn their keep.
        assert defect_cost_of(defect, policy) == pytest.approx(180.0 + 300.0)

    def test_a_known_margin_of_zero_is_still_a_known_margin(self):
        # A business that sells at cost has a margin of zero. That is
        # an answer, not an absence of one.
        policy = Policy(rework_cost=18.0, margin=0.0)
        assert policy.knows_margin is True

    def test_a_scrap_does_not_carry_the_margin(self):
        # The margin is only lost on a unit that was reworked and sold.
        # A scrapped unit never earned anything and never will, but
        # the loss is the value of the goods, not a margin on top.
        defect = _defect(quantity=10, value=1000.0, disposition=Disposition.SCRAP)
        policy = Policy(rework_cost=18.0, margin=0.30)
        assert defect_cost_of(defect, policy) == pytest.approx(1000.0)

    def test_a_returned_unit_costs_the_freight_and_the_waiting(self):
        defect = _defect(quantity=10, value=1000.0, disposition=Disposition.RETURN)
        expected = 10 * 6.0 + 1000.0 * 0.08 * (45 / 365)
        assert defect_cost_of(defect, POLICY) == pytest.approx(expected)

    def test_a_returned_unit_does_not_lose_the_value_of_the_goods(self):
        # The money comes back. Only the freight and the waiting are lost.
        defect = _defect(quantity=10, value=1000.0, disposition=Disposition.RETURN)
        assert defect_cost_of(defect, POLICY) < 1000.0

    def test_a_claim_costs_the_replacement_and_the_call_out(self):
        defect = _defect(quantity=3, value=300.0, disposition=Disposition.CLAIM)
        assert defect_cost_of(defect, POLICY) == pytest.approx(300.0 + 3 * 140.0)

    def test_the_same_units_cost_different_amounts_by_disposition(self):
        scrap = _defect(disposition=Disposition.SCRAP)
        rework = _defect(disposition=Disposition.REWORK)
        returned = _defect(disposition=Disposition.RETURN)
        claim = _defect(disposition=Disposition.CLAIM)
        costs = [
            defect_cost_of(scrap, POLICY),
            defect_cost_of(rework, POLICY),
            defect_cost_of(returned, POLICY),
            defect_cost_of(claim, POLICY),
        ]
        assert len(set(costs)) == 4

    def test_a_claim_is_the_most_expensive_disposition(self):
        scrap = defect_cost_of(_defect(disposition=Disposition.SCRAP), POLICY)
        rework = defect_cost_of(_defect(disposition=Disposition.REWORK), POLICY)
        returned = defect_cost_of(_defect(disposition=Disposition.RETURN), POLICY)
        claim = defect_cost_of(_defect(disposition=Disposition.CLAIM), POLICY)
        assert claim > rework
        assert claim > scrap
        assert claim > returned


class TestTheCostOfOwningUnsellableGoods:
    """The money tied up in goods nobody can sell."""

    def test_scrapped_and_claimed_goods_are_unsellable(self):
        defects = [
            _defect(value=100.0, disposition=Disposition.SCRAP),
            _defect(value=200.0, disposition=Disposition.CLAIM),
        ]
        assert unsellable_value_of(defects) == pytest.approx(300.0)

    def test_reworked_and_returned_goods_are_not_tied_up(self):
        defects = [
            _defect(value=100.0, disposition=Disposition.REWORK),
            _defect(value=200.0, disposition=Disposition.RETURN),
        ]
        assert unsellable_value_of(defects) == pytest.approx(0.0)

    def test_the_holding_cost_is_the_cost_of_money_on_those_goods(self):
        defects = [_defect(value=1000.0, disposition=Disposition.SCRAP)]
        assert holding_cost_of(defects, POLICY) == pytest.approx(80.0)


class TestTheEscapeCount:
    """A defect that reaches the customer is counted in units."""

    def test_an_escape_is_counted_in_units_not_in_records(self):
        defects = [_defect(quantity=3, found_at="customer")]
        assert sum(d.quantity for d in defects if d.is_customer_fault) == 3

    def test_a_defect_found_at_the_door_is_not_an_escape(self):
        defects = [_defect(quantity=3, found_at="incoming")]
        assert sum(d.quantity for d in defects if d.is_customer_fault) == 0

    def test_the_escape_cost_covers_only_the_defects_that_reached_a_customer(self):
        own = _defect(quantity=5, value=500.0, disposition=Disposition.SCRAP)
        escaped = _defect(quantity=2, value=200.0, disposition=Disposition.CLAIM,
                          found_at="customer")
        cost = escape_cost_of([own, escaped], POLICY)
        assert cost == pytest.approx(200.0 + 2 * 140.0)

    def test_the_escape_cost_of_nothing_is_nothing(self):
        assert escape_cost_of([], POLICY) == pytest.approx(0.0)


class TestWhoseFaultItIs:
    """The fault split: the supplier, the business, or nobody."""

    def test_a_supplier_is_not_held_to_the_businesss_own_mistakes(self):
        defects = [_defect(quantity=100, value=5000.0, cause=Cause.SPECIFICATION)]
        assert supplier_fault_cost_of(defects, POLICY) == pytest.approx(0.0)

    def test_the_supplier_is_held_to_its_own_defects(self):
        defects = [_defect(quantity=100, value=5000.0, cause=Cause.SUPPLIER)]
        assert supplier_fault_cost_of(defects, POLICY) > 0

    def test_transit_damage_is_not_the_suppliers_fault_by_default(self):
        defects = [_defect(quantity=100, value=5000.0, cause=Cause.TRANSIT)]
        assert supplier_fault_cost_of(defects, POLICY) == pytest.approx(0.0)

    def test_the_businesss_own_handling_is_not_the_suppliers_fault(self):
        defects = [_defect(quantity=100, value=5000.0, cause=Cause.HANDLING)]
        assert supplier_fault_cost_of(defects, POLICY) == pytest.approx(0.0)

    def test_the_money_tied_up_in_the_businesss_own_scrap_is_its_own(self):
        defects = [_defect(quantity=100, value=5000.0, cause=Cause.SPECIFICATION)]
        supplier = _supplier(defects=tuple(defects))
        quality = quality_for(supplier, POLICY)
        assert quality.own_fault_cost > quality.supplier_fault_cost

    def test_the_inspection_is_not_the_suppliers_bill(self):
        supplier = _supplier(
            defects=(_defect(quantity=1, value=10.0),),
            inspection_rate=1.0,
            inspection_cost=5.0,
        )
        quality = quality_for(supplier, POLICY)
        assert quality.supplier_fault_cost < quality.inspection_cost
        assert quality.unattributed_cost == pytest.approx(quality.inspection_cost)

    def test_the_three_ways_of_the_money_add_up_to_the_whole(self):
        supplier = _supplier(
            defects=(
                _defect(quantity=10, value=1000.0, cause=Cause.SUPPLIER),
                _defect(quantity=5, value=500.0, cause=Cause.SPECIFICATION),
            ),
            inspection_rate=0.5,
            inspection_cost=2.0,
        )
        quality = quality_for(supplier, POLICY)
        total = (
            quality.supplier_fault_cost
            + quality.own_fault_cost
            + quality.unattributed_cost
        )
        assert total == pytest.approx(quality.total_cost)

    def test_the_share_of_the_fault_is_of_the_attributable_bill_not_the_total(self):
        # A small defect bill and a big inspection. The share of the
        # attributable bill is the whole of it; the share of the
        # total is much less, because the inspection is nobody's
        # fault and must not dilute the answer.
        supplier = _supplier(
            defects=(_defect(quantity=10, value=100.0),),
            units=100,
            value=1000.0,
            inspection_rate=1.0,
            inspection_cost=5.0,
        )
        quality = quality_for(supplier, POLICY)
        assert quality.defect_bill == pytest.approx(100.0)
        assert quality.total_cost > quality.attributable_bill
        # The whole of the blame is the supplier's.
        assert quality.supplier_fault_share == pytest.approx(1.0)
        # Were the total the denominator, the inspection would drag
        # it far below 1.
        assert quality.supplier_fault_cost / quality.total_cost < 0.5

    def test_a_share_can_never_be_more_than_the_whole(self):
        supplier = _supplier(
            defects=(_defect(quantity=10, value=100.0),),
            units=100,
            value=1000.0,
            inspection_rate=1.0,
            inspection_cost=5.0,
        )
        quality = quality_for(supplier, POLICY)
        assert quality.supplier_fault_share <= 1.0
        assert quality.own_fault_share <= 1.0
        assert (
            quality.supplier_fault_share + quality.own_fault_share
            == pytest.approx(1.0)
        )

    def test_the_books_share_of_the_fault_is_of_the_attributable_bill(self):
        # The defects are the business's own doing, so the whole of the
        # attributable bill is theirs. Were the total cost the
        # denominator, the inspection would drag the share right down.
        supplier = _supplier(
            defects=(_defect(quantity=10, value=100.0, cause=Cause.SPECIFICATION),),
            units=100,
            value=1000.0,
            inspection_rate=1.0,
            inspection_cost=5.0,
        )
        book = plan([supplier], POLICY)
        assert book.own_fault_cost > 0
        assert book.total_cost > book.total_attributable_bill
        assert book.own_fault_share == pytest.approx(1.0)
        assert book.own_fault_cost / book.total_cost < 0.5


class TestTheVerdict:
    """The outcome on one supplier."""

    def test_a_clean_supplier_is_good(self):
        quality = quality_for(_supplier(), POLICY)
        assert quality.outcome is Outcome.GOOD

    def test_a_supplier_whose_defects_reached_a_customer_is_fixed(self):
        defects = (_defect(quantity=2, value=200.0, disposition=Disposition.CLAIM,
                           found_at="customer"),)
        quality = quality_for(_supplier(defects=defects), POLICY)
        assert quality.outcome is Outcome.FIX

    def test_a_bad_rate_is_fixed(self):
        defects = (_defect(quantity=100, value=5000.0),)
        quality = quality_for(_supplier(defects=defects), POLICY)
        assert quality.outcome is Outcome.FIX

    def test_a_small_bad_rate_is_watched(self):
        defects = (_defect(quantity=20, value=200.0),)
        quality = quality_for(_supplier(defects=defects), POLICY)
        assert quality.outcome is Outcome.WATCH

    def test_a_supplier_judged_only_on_the_businesss_own_mistakes_is_not_fixed(self):
        defects = (_defect(quantity=100, value=5000.0, cause=Cause.SPECIFICATION),)
        quality = quality_for(_supplier(defects=defects), POLICY)
        assert quality.outcome is not Outcome.FIX
        assert quality.outcome is not Outcome.REPLACE

    def test_a_very_expensive_escape_is_replace(self):
        defects = (_defect(quantity=50, value=5000.0, disposition=Disposition.CLAIM,
                           found_at="customer"),)
        quality = quality_for(_supplier(defects=defects), POLICY)
        assert quality.outcome is Outcome.REPLACE

    def test_the_verdict_is_judged_on_the_suppliers_fault_rate(self):
        # 100 defective units out of 1000, but only 10 are the
        # supplier's fault: 1%, which is a watch, not a fix.
        defects = (
            _defect(quantity=90, value=900.0, cause=Cause.SPECIFICATION),
            _defect(quantity=10, value=100.0, cause=Cause.SUPPLIER),
        )
        quality = quality_for(_supplier(defects=defects), POLICY)
        assert quality.supplier_fault_value_rate == pytest.approx(0.01)
        assert quality.defect_value_rate == pytest.approx(0.10)
        assert quality.outcome is Outcome.WATCH

    def test_the_outcome_function_judges_on_the_fault_rate(self):
        assert outcome_for(0.10, 5000.0, 0, 5000.0) is Outcome.FIX
        assert outcome_for(0.01, 100.0, 0, 100.0) is Outcome.WATCH
        assert outcome_for(0.0, 0.0, 0, 0.0) is Outcome.GOOD

    def test_the_outcome_function_ignores_the_rate_when_something_escaped(self):
        assert outcome_for(0.0, 0.0, 1, 100.0) is Outcome.FIX


class TestTheReason:
    """Why the verdict is what it is."""

    def test_the_reason_says_the_supplier_was_to_blame(self):
        reason = reason_for(0.10, 0.10, 0.10, 1000.0, 0, 1000.0, Outcome.FIX)
        assert "supplier's fault" in reason

    def test_the_reason_says_when_it_is_the_businesss_own_fault(self):
        reason = reason_for(0.10, 0.10, 0.0, 0.0, 0, 1000.0, Outcome.WATCH)
        assert "business's own doing" in reason

    def test_the_reason_says_how_many_units_escaped(self):
        reason = reason_for(0.0, 0.0, 0.0, 0.0, 7, 100.0, Outcome.FIX)
        assert "7" in reason


class TestTheInspectionCost:
    """Looking for the defects is a standing cost."""

    def test_the_inspection_costs_what_was_inspected(self):
        supplier = _supplier(
            units=1000, inspection_rate=0.2, inspection_cost=3.0
        )
        quality = quality_for(supplier, POLICY)
        assert quality.inspection_cost == pytest.approx(600.0)

    def test_not_inspecting_costs_nothing(self):
        supplier = _supplier(units=1000, inspection_rate=0.0, inspection_cost=3.0)
        quality = quality_for(supplier, POLICY)
        assert quality.inspection_cost == pytest.approx(0.0)


class TestTheBook:
    """The whole book of suppliers."""

    def _book(self):
        good = _supplier(name="Good")
        bad = _supplier(
            defects=(_defect(quantity=100, value=5000.0),),
            name="Bad",
        )
        return plan([good, bad], POLICY)

    def test_the_book_has_a_verdict_for_every_supplier(self):
        book = self._book()
        assert len(book.qualities) == 2

    def test_the_books_cost_is_the_sum_of_the_suppliers(self):
        book = self._book()
        assert book.total_cost == pytest.approx(
            sum(q.total_cost for q in book.qualities)
        )

    def test_the_worth_fixing_list_ranks_the_expensive_one_first(self):
        book = self._book()
        worth = book.worth_fixing
        assert worth[0].supplier.supplier_name == "Bad"

    def test_a_supplier_with_escapes_comes_first_whatever_the_money(self):
        cheap_escape = _supplier(
            defects=(_defect(quantity=1, value=10.0, disposition=Disposition.CLAIM,
                             found_at="customer"),),
            name="CheapEscape",
        )
        expensive = _supplier(
            defects=(_defect(quantity=100, value=5000.0),),
            name="Expensive",
        )
        book = plan([cheap_escape, expensive], POLICY)
        worth = book.worth_fixing
        assert worth[0].supplier.supplier_name == "CheapEscape"

    def test_a_supplier_who_is_not_at_fault_is_not_on_the_list(self):
        # The escape makes the verdict FIX, so the outcome filter would
        # put it on the list. What keeps it off is that the escape was
        # the business's own specification, so there is nobody to
        # negotiate with.
        not_at_fault = _supplier(
            defects=(
                _defect(
                    quantity=3,
                    value=300.0,
                    disposition=Disposition.CLAIM,
                    cause=Cause.SPECIFICATION,
                    found_at="customer",
                ),
            ),
            name="NotAtFault",
        )
        book = plan([not_at_fault], POLICY)
        assert book.qualities[0].outcome is Outcome.FIX
        assert book.worth_fixing == []

    def test_the_books_escapes_are_counted_in_units(self):
        supplier = _supplier(
            defects=(_defect(quantity=4, found_at="customer"),),
        )
        book = plan([supplier], POLICY)
        assert book.total_escapes == 4

    def test_the_books_own_fault_cost_is_the_sum_of_the_suppliers(self):
        book = self._book()
        assert book.own_fault_cost == pytest.approx(
            sum(q.own_fault_cost for q in book.qualities)
        )

    def test_the_books_three_ways_add_up_to_the_total(self):
        book = self._book()
        total = (
            book.total_supplier_fault_cost
            + book.own_fault_cost
            + book.unattributed_cost
        )
        assert total == pytest.approx(book.total_cost)

    def test_an_empty_book_says_so(self):
        book = plan([], POLICY)
        assert book.qualities == []
        assert "no book" in book.reason


class TestTheDaysToDetect:
    """How long a defect took to be found."""

    def test_a_defect_found_on_arrival_takes_no_time(self):
        defects = (_defect(found_date=date(2026, 2, 1)),)
        supplier = _supplier(defects=defects)
        assert average_days_to_detect(supplier.shipments) == pytest.approx(0.0)

    def test_a_defect_found_later_takes_the_days(self):
        defects = (_defect(found_date=date(2026, 2, 11)),)
        supplier = _supplier(defects=defects)
        assert average_days_to_detect(supplier.shipments) == pytest.approx(10.0)

    def test_a_defect_found_before_the_goods_arrived_takes_no_time(self):
        defects = (_defect(found_date=date(2026, 1, 1)),)
        supplier = _supplier(defects=defects)
        assert average_days_to_detect(supplier.shipments) == pytest.approx(0.0)

    def test_the_average_is_over_the_defects(self):
        defects = (
            _defect(found_date=date(2026, 2, 11)),
            _defect(found_date=date(2026, 2, 21)),
        )
        supplier = _supplier(defects=defects)
        assert average_days_to_detect(supplier.shipments) == pytest.approx(15.0)


class TestTheModel:
    """The inputs refuse nonsense."""

    def test_a_negative_quantity_is_refused(self):
        with pytest.raises(ValueError):
            _defect(quantity=-1)

    def test_a_negative_value_is_refused(self):
        with pytest.raises(ValueError):
            _defect(value=-1.0)

    def test_a_negative_inspection_rate_is_refused(self):
        with pytest.raises(ValueError):
            _supplier(inspection_rate=-0.1)

    def test_an_inspection_rate_over_one_is_refused(self):
        with pytest.raises(ValueError):
            _supplier(inspection_rate=1.5)

    def test_a_negative_cost_is_refused(self):
        with pytest.raises(ValueError):
            Policy(rework_cost=-1.0)
