"""What the reader sees.

The report is where the tool meets a person, and a number that is
presented wrongly is worse than a number that is missing. These tests
pin the rules the report applies, and each one of them pins a rule
that was once broken -- there is a revert for every rule in
`check_lcc_regressions.py` that puts the old presentation back and
checks the suite goes red.
"""

import pytest

from lcc import (
    Policy,
    Shipment,
    Tariff,
    Verdict,
    analyse,
    book,
)
from lcc.report import money, render_book, render_order, render_report

POLICY = Policy(
    material_amount=250.0,
    recovery_rate=0.70,
    rate_tolerance=0.15,
)

STEEL = Tariff(origin="CN", classification="steel brackets", rate=0.05)


def a_shipment(**overrides) -> Shipment:
    """A shipment whose quote is exactly what the parts come to."""
    fields = {
        "reference": "LC-001",
        "description": "steel brackets",
        "quantity": 100,
        "goods_value": 4_000.0,
        "freight": 350.0,
        "tariff": STEEL,
        "quoted_landed_cost": 4_550.0,
    }
    fields.update(overrides)
    return Shipment(**fields)


class TestTheShipment:
    """What was shipped."""

    def test_the_shipment_is_named(self):
        lines = render_order(analyse(a_shipment(), POLICY))
        assert any("LC-001" in line for line in lines)

    def test_the_description_is_shown(self):
        lines = render_order(analyse(a_shipment(), POLICY))
        assert any("steel brackets" in line for line in lines)

    def test_the_quantity_is_shown(self):
        lines = render_order(analyse(a_shipment(), POLICY))
        assert any("100 units" in line for line in lines)

    def test_one_unit_is_not_a_plural(self):
        # It said "1 units".
        lines = render_order(analyse(a_shipment(quantity=1), POLICY))
        joined = "\n".join(lines)
        assert "1 unit" in joined
        assert "1 units" not in joined

    def test_the_origin_and_the_duty_rate_are_shown(self):
        lines = render_order(analyse(a_shipment(), POLICY))
        assert any("from CN" in line and "5.0%" in line for line in lines)


class TestTheDeMinimis:
    """The threshold below which no duty is charged."""

    def test_the_header_says_that_no_duty_is_charged(self):
        tariff = Tariff(origin="HK", classification="watches", rate=0.08,
                        de_minimis=400.0)
        lines = render_order(
            analyse(a_shipment(goods_value=380.0, freight=0.0, tariff=tariff,
                               quoted_landed_cost=380.0), POLICY)
        )
        assert any("no duty is charged" in line for line in lines)

    def test_the_header_names_the_threshold_as_an_amount(self):
        # It said "the goods are under the 105.3% de minimis
        # threshold". The threshold is an amount, not a share.
        tariff = Tariff(origin="HK", classification="watches", rate=0.08,
                        de_minimis=400.0)
        lines = render_order(
            analyse(a_shipment(goods_value=380.0, freight=0.0, tariff=tariff,
                               quoted_landed_cost=380.0), POLICY)
        )
        joined = "\n".join(lines)
        assert "400.00 de minimis" in joined
        assert "% de minimis" not in joined


class TestTheParts:
    """The landed cost, part by part."""

    def test_every_part_is_shown(self):
        lines = render_order(
            analyse(a_shipment(insurance=40.0, handling=90.0), POLICY)
        )
        joined = "\n".join(lines)
        assert "the goods" in joined
        assert "freight" in joined
        assert "duty" in joined
        assert "insurance" in joined
        assert "handling" in joined

    def test_the_parts_add_up_to_the_landed_cost(self):
        lines = render_order(analyse(a_shipment(), POLICY))
        joined = "\n".join(lines)
        assert "4,550.00" in joined

    def test_the_goods_and_the_duty_are_both_shown(self):
        lines = render_order(analyse(a_shipment(), POLICY))
        joined = "\n".join(lines)
        assert "4,000.00" in joined
        assert "200.00" in joined


class TestTheVerdict:
    """The verdict and its reason."""

    def test_the_verdict_is_shown(self):
        lines = render_order(analyse(a_shipment(), POLICY))
        assert any("VERDICT      accept" in line for line in lines)

    def test_the_reason_is_shown(self):
        lines = render_order(analyse(a_shipment(), POLICY))
        assert any("WHY" in line for line in lines)

    def test_nothing_quoted_says_nothing_quoted(self):
        lines = render_order(analyse(a_shipment(quoted_landed_cost=None), POLICY))
        joined = "\n".join(lines)
        assert "nothing has been quoted" in joined
        assert "VERDICT      none" in joined

    def test_the_no_quote_verdict_is_not_in_a_different_case(self):
        # It printed "VERDICT      NONE" while every other verdict was
        # lower case.
        lines = render_order(analyse(a_shipment(quoted_landed_cost=None), POLICY))
        joined = "\n".join(lines)
        assert "VERDICT      NONE" not in joined


class TestTheUnderquote:
    """A quote that is below the parts."""

    def test_an_underquote_is_not_reported_as_the_businesss_favour(self):
        lines = render_order(analyse(a_shipment(quoted_landed_cost=3_550.0), POLICY))
        joined = "\n".join(lines)
        assert "in the business's favour" not in joined
        assert "underquoted" in joined

    def test_an_underquote_is_not_reported_as_money_to_get_back(self):
        lines = render_order(analyse(a_shipment(quoted_landed_cost=3_550.0), POLICY))
        joined = "\n".join(lines)
        assert "no money" in joined

    def test_an_underquote_asks_why(self):
        lines = render_order(analyse(a_shipment(quoted_landed_cost=3_550.0), POLICY))
        joined = "\n".join(lines)
        assert "ask why the quote is 1,000.00 below the parts" in joined


class TestTheRecovery:
    """What the business expects to get back."""

    def test_the_recovery_rate_is_stated(self):
        lines = render_order(analyse(a_shipment(quoted_landed_cost=5_550.0), POLICY))
        assert any("70.0% recovery rate" in line for line in lines)

    def test_a_challenge_says_it_is_in_the_books_figure(self):
        lines = render_order(analyse(a_shipment(quoted_landed_cost=5_550.0), POLICY))
        assert any("in the book's expected-back figure" in line for line in lines)

    def test_a_small_gap_says_it_is_not_in_the_books_figure(self):
        # The money is there, and the reader must be told where it is
        # counted, or they will add it to the wrong total.
        lines = render_order(analyse(a_shipment(quoted_landed_cost=4_600.0), POLICY))
        joined = "\n".join(lines)
        assert "not in the book's expected-back figure" in joined


class TestTheRate:
    """The freight rate against the rest of the book."""

    def test_the_rate_is_shown_on_a_shipment_with_one(self):
        b = book((a_shipment(reference="LC-A"), a_shipment(reference="LC-B")), POLICY)
        lines = render_order(b.verdicts[0])
        joined = "\n".join(lines)
        assert "the freight rate here is" in joined
        assert "the rest of the book is at" in joined

    def test_the_rate_is_shown_even_when_the_quote_is_wrong(self):
        # The rate was worked out and then never printed, because only
        # the `review` verdict showed it. A finding that is never
        # printed is not a finding.
        b = book(
            (
                a_shipment(reference="LC-A"),
                a_shipment(reference="LC-B"),
                a_shipment(reference="LC-C", freight=2_000.0,
                           quoted_landed_cost=6_200.0),
            ),
            POLICY,
        )
        lines = render_order(b.verdicts[2])
        joined = "\n".join(lines)
        assert "the freight rate here is" in joined
        assert "out of step" in joined

    def test_the_rate_says_whether_it_is_in_step(self):
        b = book((a_shipment(reference="LC-A"), a_shipment(reference="LC-B")), POLICY)
        lines = render_order(b.verdicts[0])
        joined = "\n".join(lines)
        assert "in step" in joined

    def test_a_shipment_with_no_freight_says_so(self):
        b = book(
            (
                a_shipment(reference="LC-A", freight=0.0),
                a_shipment(reference="LC-B"),
            ),
            POLICY,
        )
        lines = render_order(b.verdicts[0])
        joined = "\n".join(lines)
        assert "no freight rate to compare" in joined


class TestTheAction:
    """What the reader is told to do."""

    def test_a_challenge_asks_for_the_recoverable_amount(self):
        lines = render_order(analyse(a_shipment(quoted_landed_cost=5_550.0), POLICY))
        assert any("so ask" in line or "ask for 700.00" in line for line in lines)

    def test_a_small_overpayment_is_raised_but_not_claimed(self):
        lines = render_order(analyse(a_shipment(quoted_landed_cost=4_600.0), POLICY))
        assert any("not worth a credit note on its own" in line for line in lines)

    def test_an_agreed_price_is_told_there_is_nothing_to_do(self):
        lines = render_order(analyse(a_shipment(), POLICY))
        assert any("nothing to do" in line for line in lines)

    def test_nothing_quoted_is_told_to_get_a_quote(self):
        lines = render_order(analyse(a_shipment(quoted_landed_cost=None), POLICY))
        assert any("get a quote" in line for line in lines)


class TestTheBook:
    """The whole book."""

    def test_the_shipment_count_is_shown(self):
        b = book((a_shipment(),), POLICY)
        assert "1 shipments" in render_book(b)

    def test_the_landed_cost_total_is_shown(self):
        b = book((a_shipment(),), POLICY)
        assert "4,550.00 of landed cost in all" in render_book(b)

    def test_the_duty_rate_is_shown_at_a_readable_precision(self):
        # It was rendered to six significant figures: "4.72892% of the
        # landed cost". A share is not a measurement.
        b = book((a_shipment(),), POLICY)
        joined = render_book(b)
        assert "4.4% of the landed cost" in joined
        assert "4.39" not in joined

    def test_the_gross_overquote_is_shown(self):
        b = book((a_shipment(quoted_landed_cost=5_550.0),), POLICY)
        assert "1,000.00 more was quoted than the parts come to" in render_book(b)

    def test_the_two_overquote_shares_add_up_to_the_gross(self):
        b = book(
            (
                a_shipment(reference="LC-A", quoted_landed_cost=5_550.0),
                a_shipment(reference="LC-B", quoted_landed_cost=4_600.0),
            ),
            POLICY,
        )
        joined = render_book(b)
        assert "1,050.00 more was quoted" in joined
        assert "1,000.00 of that is on shipments worth challenging" in joined
        assert "50.00 of that is on shipments whose gap is too small" in joined

    def test_the_expected_back_figure_is_a_share_of_the_worthwhile_one(self):
        # It said "794.50 is expected back in all" beside "1,255.00
        # more was quoted", and the two could not be reconciled.
        b = book(
            (
                a_shipment(reference="LC-A", quoted_landed_cost=5_550.0),
                a_shipment(reference="LC-B", quoted_landed_cost=4_600.0),
            ),
            POLICY,
        )
        joined = render_book(b)
        assert "700.00 of the 1,000.00 is expected back" in joined

    def test_the_worth_challenging_headline_matches_the_list(self):
        b = book((a_shipment(quoted_landed_cost=5_550.0),), POLICY)
        joined = render_book(b)
        assert "700.00 would be claimed by:" in joined
        assert "-> 700.00" in joined
        assert "-> 1,000.00" not in joined

    def test_the_underquote_figure_is_split_the_same_way(self):
        b = book(
            (
                a_shipment(reference="LC-A", quoted_landed_cost=3_550.0),
                a_shipment(reference="LC-B", quoted_landed_cost=4_500.0),
            ),
            POLICY,
        )
        joined = render_book(b)
        assert "1,050.00 of quotes are below the parts" in joined
        assert "1,000.00 of that is far enough below to ask about" in joined
        assert "50.00 of that is too small to chase" in joined

    def test_the_underquote_headline_matches_the_list(self):
        b = book(
            (
                a_shipment(reference="LC-A", quoted_landed_cost=3_550.0),
                a_shipment(reference="LC-B", quoted_landed_cost=4_500.0),
            ),
            POLICY,
        )
        joined = render_book(b)
        assert "1,000.00 in total:" in joined
        assert "-> 1,000.00 below the parts" in joined
        assert "-> 50.00 below the parts" not in joined

    def test_a_book_with_no_overquote_says_so(self):
        b = book((a_shipment(),), POLICY)
        assert "no quote is above the parts" in render_book(b)

    def test_the_verdicts_are_explained(self):
        b = book((a_shipment(),), POLICY)
        joined = render_book(b)
        assert "WHAT THE VERDICTS MEAN" in joined
        for verdict in Verdict:
            assert verdict.value in joined

    def test_an_empty_book_says_so(self):
        b = book((), POLICY)
        joined = render_book(b)
        assert "0 shipments" in joined

    def test_the_report_contains_every_shipment_in_full(self):
        b = book((a_shipment(),), POLICY)
        joined = render_report(b)
        assert "THE SHIPMENT" in joined
        assert "THE LANDED COST, PART BY PART" in joined
        assert "THE QUOTE" in joined
        assert "WHAT IT CAN GET BACK" in joined
        assert "WHAT TO LOOK AT" in joined
        assert "WHAT TO DO" in joined


class TestTheMoney:
    """The money formatting."""

    def test_money_has_thousands_separators(self):
        assert money(1234567.891) == "1,234,567.89"

    def test_money_is_always_two_decimal_places(self):
        assert money(1000.0) == "1,000.00"
        assert money(1000.5) == "1,000.50"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__]))
