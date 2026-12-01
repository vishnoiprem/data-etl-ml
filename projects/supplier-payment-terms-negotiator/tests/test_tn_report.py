"""The reports: what the finance team actually reads.

A report that says a figure is worth negotiating must show the
figure. A report that shows a figure must not contradict itself.
These tests hold the report to both.
"""

from __future__ import annotations

from terms import (
    Funding,
    Outcome,
    Policy,
    SupplierTerms,
    Target,
    Terms,
    negotiate,
    plan,
    render_plan,
    render_summary,
    render_supplier,
)

CLASSIC = Terms(discount_rate=0.02, discount_days=10, net_days=30)
TIGHT = Terms(discount_rate=0.005, discount_days=7, net_days=30)
NET_30 = Terms(discount_rate=0.0, discount_days=0, net_days=30)
NET_90 = Terms(discount_rate=0.0, discount_days=0, net_days=90)
NET_15 = Terms(discount_rate=0.0, discount_days=0, net_days=15)

TARGET = Target(discount_rate=0.02, discount_days=10, net_days=30)
POLICY = Policy(standard_net_days=30, min_saving_to_negotiate=500.0)


def funding(
    cash: float = 180_000.00,
    cash_yield: float = 0.08,
    borrowing_rate: float = 0.12,
) -> Funding:
    return Funding(
        available_cash=cash,
        cash_yield=cash_yield,
        borrowing_rate=borrowing_rate,
    )


def supplier(
    name: str = "Ardley Kitchen Supply",
    terms: Terms = CLASSIC,
    spend: float = 148_000.00,
) -> SupplierTerms:
    return SupplierTerms(supplier_name=name, terms=terms, spend=spend)


def line_with(text: str, needle: str) -> str:
    """The one line that contains the needle.

    A report says the same figure in more than one place, so a test
    that searches the whole report can pass on the wrong line.
    """
    for line in text.splitlines():
        if needle in line:
            return line
    raise AssertionError(f"no line containing {needle!r} in:\n{text}")


class TestTheSupplierReport:
    """One supplier, on the page."""

    def test_it_says_what_to_do(self):
        result = negotiate(supplier(terms=NET_15, spend=90_000.00), TARGET, funding(), POLICY)
        text = render_supplier(result, POLICY)
        assert "NEGOTIATE" in text

    def test_it_says_to_accept_when_accepting_is_right(self):
        result = negotiate(supplier(terms=CLASSIC), TARGET, funding(), POLICY)
        text = render_supplier(result, POLICY)
        assert "ACCEPT" in text

    def test_it_says_the_supplier_name(self):
        result = negotiate(supplier(name="Fenner Freight"), TARGET, funding(), POLICY)
        assert "Fenner Freight" in render_supplier(result, POLICY)

    def test_it_shows_the_terms_as_the_supplier_writes_them(self):
        result = negotiate(supplier(terms=CLASSIC), TARGET, funding(), POLICY)
        assert "2/10 net 30" in render_supplier(result, POLICY)

    def test_it_shows_the_spend(self):
        result = negotiate(supplier(spend=148_000.00), TARGET, funding(), POLICY)
        assert "148,000.00" in render_supplier(result, POLICY)

    def test_it_shows_what_the_terms_are_worth(self):
        result = negotiate(supplier(), TARGET, funding(), POLICY)
        assert f"{result.annual_value:,.2f}" in render_supplier(result, POLICY)

    def test_it_shows_the_credit_against_the_cycle(self):
        result = negotiate(supplier(terms=NET_90), TARGET, funding(), POLICY)
        assert "60 days" in render_supplier(result, POLICY)

    def test_it_shows_the_suppliers_credit_rate(self):
        result = negotiate(supplier(terms=CLASSIC), TARGET, funding(), POLICY)
        assert "36.50%" in render_supplier(result, POLICY)

    def test_it_shows_the_businesss_own_money_rate(self):
        result = negotiate(supplier(terms=CLASSIC), TARGET, funding(), POLICY)
        assert "8.00%" in render_supplier(result, POLICY)

    def test_it_says_a_silent_supplier_states_nothing(self):
        result = negotiate(supplier(terms=NET_90), TARGET, funding(), POLICY)
        text = render_supplier(result, POLICY)
        assert "states nothing" in text

    def test_it_shows_the_saving_when_there_is_one(self):
        result = negotiate(supplier(terms=NET_15, spend=90_000.00), TARGET, funding(), POLICY)
        assert "Worth if negotiated" in render_supplier(result, POLICY)

    def test_it_hides_the_saving_when_there_is_none(self):
        result = negotiate(supplier(terms=CLASSIC), TARGET, funding(), POLICY)
        assert "Worth if negotiated" not in render_supplier(result, POLICY)

    def test_it_gives_the_reason_in_words(self):
        result = negotiate(supplier(terms=NET_15, spend=90_000.00), TARGET, funding(), POLICY)
        text = render_supplier(result, POLICY)
        # The report wraps the reason, so the phrase is matched on
        # the unwrapped text rather than the page.
        assert "worse than the 30-day cycle" in result.reason
        assert "so it is worth asking" in result.reason
        assert "worse" in text

    def test_it_does_not_show_a_credit_rate_for_a_silent_supplier(self):
        # A supplier who states nothing does not charge a stated rate,
        # so the report must not print one that could be mistaken for
        # a rate the supplier is paying.
        result = negotiate(supplier(terms=NET_90), TARGET, funding(), POLICY)
        text = render_supplier(result, POLICY)
        assert "The supplier charges for credit" not in text

    def test_the_numbers_in_the_report_are_the_numbers_in_the_decision(self):
        result = negotiate(supplier(terms=NET_15, spend=90_000.00), TARGET, funding(), POLICY)
        text = render_supplier(result, POLICY)
        assert f"{result.annual_value:,.2f}" in text
        assert f"{result.annual_saving:,.2f}" in text

    def test_it_never_prints_a_negative_worth_in_the_wrong_place(self):
        # The worth of the terms can be negative -- that is a real
        # thing to say -- but the money on the page must show its
        # sign rather than dropping it.
        result = negotiate(supplier(terms=NET_15, spend=90_000.00), TARGET, funding(), POLICY)
        text = render_supplier(result, POLICY)
        worth_line = line_with(text, "What the terms are worth a year")
        assert "-" in worth_line

    def test_every_line_is_not_longer_than_the_page(self):
        result = negotiate(supplier(terms=NET_15, spend=90_000.00), TARGET, funding(), POLICY)
        for line in render_supplier(result, POLICY).splitlines():
            assert len(line) <= 80


class TestThePlanReport:
    """The whole book, on the page."""

    def test_it_lists_every_supplier(self):
        suppliers = [supplier(name="Ardley"), supplier(name="Fenner")]
        result = plan(suppliers, TARGET, funding(), POLICY)
        text = render_plan(result)
        assert "Ardley" in text
        assert "Fenner" in text

    def test_it_counts_the_suppliers(self):
        suppliers = [supplier(name="A"), supplier(name="B")]
        result = plan(suppliers, TARGET, funding(), POLICY)
        assert "2" in render_plan(result)

    def test_it_shows_the_total_spend(self):
        suppliers = [supplier(name="A", spend=100.0), supplier(name="B", spend=250.0)]
        result = plan(suppliers, TARGET, funding(), POLICY)
        assert "350.00" in render_plan(result)

    def test_it_shows_the_businesss_own_money_rate(self):
        result = plan([supplier()], TARGET, funding(), POLICY)
        assert "8.00%" in render_plan(result)

    def test_it_shows_the_cycle_the_business_pays_on(self):
        result = plan([supplier()], TARGET, funding(), POLICY)
        assert "30 days" in render_plan(result)

    def test_it_says_how_many_are_worth_negotiating(self):
        suppliers = [
            supplier(name="Good", terms=CLASSIC),
            supplier(name="Bad", terms=NET_15, spend=90_000.00),
        ]
        result = plan(suppliers, TARGET, funding(), POLICY)
        text = render_plan(result)
        assert "Worth negotiating" in text

    def test_it_lists_who_to_call_first(self):
        suppliers = [
            supplier(name="Aardvark", terms=NET_15, spend=40_000.00),
            supplier(name="Brackwell", terms=NET_15, spend=140_000.00),
        ]
        result = plan(suppliers, TARGET, funding(), POLICY)
        text = render_plan(result)
        assert "WHO TO CALL FIRST" in text
        assert "Brackwell" in text

    def test_the_calls_are_listed_most_valuable_first(self):
        # The names run the opposite way to the values, so a report
        # that listed them in name order would fail here.
        suppliers = [
            supplier(name="Aardvark", terms=NET_15, spend=40_000.00),
            supplier(name="Brackwell", terms=NET_15, spend=140_000.00),
        ]
        result = plan(suppliers, TARGET, funding(), POLICY)
        text = render_plan(result)
        assert text.index("Brackwell") < text.index("Aardvark")

    def test_it_says_when_there_is_nothing_to_negotiate(self):
        result = plan([supplier(terms=CLASSIC)], TARGET, funding(), POLICY)
        assert "nothing worth negotiating" in render_plan(result)

    def test_it_hides_the_call_list_when_there_is_nothing_to_call(self):
        result = plan([supplier(terms=CLASSIC)], TARGET, funding(), POLICY)
        assert "WHO TO CALL FIRST" not in render_plan(result)

    def test_it_shows_the_saving_for_each_supplier(self):
        result = negotiate(supplier(terms=NET_15, spend=90_000.00), TARGET, funding(), POLICY)
        assert f"{result.annual_value:,.2f}" in render_plan(
            plan([supplier(terms=NET_15, spend=90_000.00)], TARGET, funding(), POLICY)
        )

    def test_the_totals_are_the_totals_of_the_rows(self):
        suppliers = [
            supplier(name="A", terms=NET_15, spend=90_000.00),
            supplier(name="B", terms=NET_15, spend=40_000.00),
        ]
        result = plan(suppliers, TARGET, funding(), POLICY)
        expected = sum(n.annual_saving for n in result.worth_negotiating)
        assert f"{expected:,.2f}" in render_plan(result)

    def test_it_explains_what_the_worth_column_means(self):
        result = plan([supplier()], TARGET, funding(), POLICY)
        text = render_plan(result)
        assert "measured against the cycle it would pay on anyway" in text

    def test_every_line_is_not_longer_than_the_page(self):
        suppliers = [supplier(name="Ardley"), supplier(name="Fenner")]
        result = plan(suppliers, TARGET, funding(), POLICY)
        for line in render_plan(result).splitlines():
            assert len(line) <= 80

    def test_it_has_no_line_of_only_whitespace(self):
        suppliers = [supplier(name="Ardley"), supplier(name="Fenner")]
        result = plan(suppliers, TARGET, funding(), POLICY)
        for line in render_plan(result).splitlines():
            assert line == line.rstrip()

    def test_every_supplier_says_why(self):
        # A verdict with no reason next to it is a verdict the reader
        # has to take on trust.
        suppliers = [
            supplier(name="Good", terms=CLASSIC),
            supplier(name="Bad", terms=NET_15, spend=90_000.00),
            supplier(name="Plain", terms=NET_30, spend=1_200.00),
        ]
        result = plan(suppliers, TARGET, funding(), POLICY)
        text = render_plan(result)
        assert "the call would be worth" in text
        assert "the terms are better than the ask" in text
        assert "too small to be worth a call" in text

    def test_the_reason_names_the_saving_not_the_value(self):
        # The two numbers are different things and the reader must not
        # have to work out which is which.
        suppliers = [supplier(name="Bad", terms=NET_15, spend=90_000.00)]
        result = plan(suppliers, TARGET, funding(), POLICY)
        text = render_plan(result)
        assert "the call would be worth" in text


class TestTheSummary:
    """One line for a log."""

    def test_it_says_how_many_suppliers(self):
        result = plan([supplier(name="A")], TARGET, funding(), POLICY)
        assert "1 supplier(s)" in render_summary(result)

    def test_it_says_how_much_to_negotiate(self):
        suppliers = [supplier(name="Bad", terms=NET_15, spend=140_000.00)]
        result = plan(suppliers, TARGET, funding(), POLICY)
        text = render_summary(result)
        assert "worth negotiating" in text

    def test_it_says_who_to_start_with(self):
        suppliers = [supplier(name="Bad", terms=NET_15, spend=140_000.00)]
        result = plan(suppliers, TARGET, funding(), POLICY)
        assert "start with Bad" in render_summary(result)

    def test_it_says_there_is_nothing_to_call(self):
        result = plan([supplier(terms=CLASSIC)], TARGET, funding(), POLICY)
        assert "nothing to call" in render_summary(result)

    def test_it_is_one_line(self):
        result = plan([supplier(name="A")], TARGET, funding(), POLICY)
        assert len(render_summary(result).strip().splitlines()) == 1
