"""What the reader sees.

The report is where the tool meets a person, and a number that is
presented wrongly is worse than a number that is missing. These tests
pin the rules the report applies, and each one of them pins a rule
that was once broken -- there is a revert for every rule in
`check_pov_regressions.py` that puts the old presentation back and
checks the suite goes red.
"""

import pytest

from pov import (
    ContractLine,
    Policy,
    PurchaseOrder,
    Verdict,
    book,
)
from pov.report import render_book, render_order, render_report

POLICY = Policy(
    material_amount=250.0,
    recovery_rate=0.85,
    unpriced_tolerance=0.10,
)

BOLTS = ContractLine(
    part="M12 bolt",
    quantity=1_200.0,
    unit_price=2.40,
    supplier="fastenworks",
)

HOUSING = ContractLine(
    part="bearing housing",
    quantity=500.0,
    unit_price=48.00,
    supplier="castworks",
)


def an_order(**overrides) -> PurchaseOrder:
    """An order that was overcharged, unless overridden."""
    fields = {
        "reference": "PO-4417",
        "part": "M12 bolt",
        "supplier": "fastenworks",
        "quantity": 2_000.0,
        "charged_unit_price": 2.75,
        "contract": BOLTS,
    }
    fields.update(overrides)
    return PurchaseOrder(**fields)


class TestTheOrder:
    """What was ordered and what it was charged."""

    def test_the_order_is_named(self):
        from pov import analyse

        lines = render_order(analyse(an_order(), POLICY))
        assert any("PO-4417" in line for line in lines)
        assert any("fastenworks" in line for line in lines)

    def test_the_verdict_is_shown(self):
        from pov import analyse

        lines = render_order(analyse(an_order(), POLICY))
        assert any("VERDICT      CLAIM" in line for line in lines)

    def test_the_reason_is_shown(self):
        from pov import analyse

        lines = render_order(analyse(an_order(), POLICY))
        assert any("WHY" in line for line in lines)

    def test_the_quantity_and_the_charged_price_are_shown(self):
        from pov import analyse

        lines = render_order(analyse(an_order(), POLICY))
        joined = "\n".join(lines)
        assert "2,000" in joined
        assert "2.75 a unit" in joined

    def test_the_agreed_price_is_shown(self):
        from pov import analyse

        lines = render_order(analyse(an_order(), POLICY))
        assert any("2.40 a unit" in line for line in lines)

    def test_an_order_with_no_contract_says_so_rather_than_showing_a_price(self):
        from pov import analyse

        lines = render_order(analyse(an_order(contract=None), POLICY))
        joined = "\n".join(lines)
        assert "there is no agreed price" in joined
        assert "2.40 a unit" not in joined


class TestTheVariance:
    """The difference, as the reader sees it."""

    def test_the_unit_variance_is_shown(self):
        from pov import analyse

        lines = render_order(analyse(an_order(), POLICY))
        assert any("0.35" in line and "over" in line for line in lines)

    def test_the_total_variance_is_shown(self):
        from pov import analyse

        lines = render_order(analyse(an_order(), POLICY))
        assert any("700.00" in line for line in lines)

    def test_the_agreed_price_is_reported_as_no_variance(self):
        from pov import analyse

        lines = render_order(analyse(an_order(charged_unit_price=2.40), POLICY))
        joined = "\n".join(lines)
        assert "the price charged is the price agreed" in joined

    def test_an_unpriced_order_says_there_is_nothing_to_compare(self):
        from pov import analyse

        lines = render_order(analyse(an_order(contract=None), POLICY))
        assert any("nothing to compare against" in line for line in lines)


class TestTheUndelivered:
    """Goods that never arrived."""

    def test_the_undelivered_units_are_shown(self):
        from pov import analyse

        lines = render_order(
            analyse(an_order(charged_unit_price=2.40, delivered_quantity=1_950.0), POLICY)
        )
        joined = "\n".join(lines)
        assert "never delivered" in joined
        assert "120.00" in joined

    def test_a_complete_delivery_shows_no_undelivered_units(self):
        from pov import analyse

        lines = render_order(analyse(an_order(), POLICY))
        assert not any("never delivered" in line for line in lines)


class TestTheRecovery:
    """What the business expects to get back."""

    def test_the_recovery_rate_is_stated(self):
        from pov import analyse

        lines = render_order(analyse(an_order(), POLICY))
        assert any("85% recovery rate" in line for line in lines)

    def test_the_article_before_the_rate_is_right(self):
        # "at a 85% recovery rate". The article is wrong for the
        # number.
        from pov import analyse

        lines = render_order(analyse(an_order(), POLICY))
        joined = "\n".join(lines)
        assert "at 85% recovery rate" in joined
        assert "at a 85%" not in joined

    def test_an_undercharge_is_not_shown_as_money_to_get_back(self):
        from pov import analyse

        lines = render_order(analyse(an_order(charged_unit_price=2.30), POLICY))
        joined = "\n".join(lines)
        assert "invoice that is wrong" in joined


class TestTheAction:
    """What the reader is told to do."""

    def test_a_claim_asks_the_supplier_to_credit_the_recoverable_amount(self):
        from pov import analyse

        lines = render_order(analyse(an_order(), POLICY))
        assert any("so ask" in line and "595.00" in line for line in lines)

    def test_a_small_overpayment_is_raised_but_not_credited(self):
        from pov import analyse

        lines = render_order(
            analyse(an_order(quantity=300.0, charged_unit_price=2.50), POLICY)
        )
        assert any("not worth a credit note on its own" in line for line in lines)

    def test_an_unpriced_order_is_told_to_be_priced_next_time(self):
        from pov import analyse

        lines = render_order(analyse(an_order(contract=None), POLICY))
        assert any("should be priced before it is placed again" in line for line in lines)

    def test_an_undercharge_is_told_to_check_the_invoice(self):
        from pov import analyse

        lines = render_order(analyse(an_order(charged_unit_price=2.30), POLICY))
        assert any("check the invoice" in line for line in lines)

    def test_an_agreed_price_is_told_there_is_nothing_to_do(self):
        from pov import analyse

        lines = render_order(analyse(an_order(charged_unit_price=2.40), POLICY))
        assert any("nothing to do" in line for line in lines)


class TestTheBook:
    """The whole book."""

    def test_the_order_count_is_shown(self):
        b = book((an_order(),), POLICY)
        assert "1 orders" in render_book(b)

    def test_the_overpaid_total_is_shown(self):
        b = book((an_order(),), POLICY)
        assert "700.00 was overcharged in all" in render_book(b)

    def test_the_undercharged_total_is_shown_as_an_invoice_that_is_wrong(self):
        b = book((an_order(charged_unit_price=2.30),), POLICY)
        joined = render_book(b)
        assert "200.00 was undercharged" in joined
        assert "invoice that is wrong rather than money" in joined

    def test_the_recoverable_total_does_not_claim_to_be_part_of_the_overpayment(self):
        # "6,230.50 of that is expected back" said the second number
        # was a part of the first. It is not: the undelivered units
        # were never overcharged, so the second can be bigger than the
        # first.
        b = book(
            (an_order(charged_unit_price=2.40, delivered_quantity=1_500.0),),
            POLICY,
        )
        joined = render_book(b)
        assert "of that is expected back" not in joined
        assert "is expected back in all" in joined

    def test_the_undelivered_money_is_shown_on_its_own_line(self):
        b = book(
            (an_order(charged_unit_price=2.40, delivered_quantity=1_500.0),),
            POLICY,
        )
        joined = render_book(b)
        assert "1,200.00 was paid for goods that were never delivered" in joined

    def test_the_unpriced_share_is_shown_at_a_readable_precision(self):
        # It was rendered to six significant figures: "1.87127% of the
        # book". A share is not a measurement.
        b = book(
            (
                an_order(contract=None),
                an_order(),
            ),
            POLICY,
        )
        joined = render_book(b)
        assert "50.0% of the book" in joined
        assert "50.0" in joined

    def test_the_worth_claiming_headline_matches_the_list(self):
        # The headline quoted the recoverable total and the list
        # underneath quoted the gross overpayment. Two different numbers
        # for the same list.
        b = book((an_order(),), POLICY)
        joined = render_book(b)
        assert "595.00 would be claimed by:" in joined
        # The list item itself, not just anything after the headline.
        assert "-> 595.00" in joined
        assert "-> 700.00" not in joined

    def test_the_every_order_list_names_every_order(self):
        b = book(
            (
                an_order(),
                an_order(reference="PO-4421", part="cable gland", supplier="electroworks",
                         charged_unit_price=3.10, contract=None),
            ),
            POLICY,
        )
        joined = render_book(b)
        assert "PO-4417 - fastenworks" in joined
        assert "PO-4421 - electroworks" in joined

    def test_the_verdicts_are_explained(self):
        b = book((an_order(),), POLICY)
        joined = render_book(b)
        assert "WHAT THE VERDICTS MEAN" in joined
        for verdict in Verdict:
            assert verdict.value in joined

    def test_an_empty_book_says_so(self):
        b = book((), POLICY)
        assert "no orders" in render_book(b)

    def test_the_report_contains_every_order_in_full(self):
        b = book((an_order(),), POLICY)
        joined = render_report(b)
        assert "THE ORDER" in joined
        assert "THE VARIANCE" in joined
        assert "WHAT IT CAN GET BACK" in joined
        assert "WHAT TO DO" in joined


class TestTheMoney:
    """The money formatting."""

    def test_money_has_thousands_separators(self):
        from pov.report import money

        assert money(1234567.891) == "1,234,567.89"

    def test_money_is_always_two_decimal_places(self):
        from pov.report import money

        assert money(1000.0) == "1,000.00"
        assert money(1000.5) == "1,000.50"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__]))
