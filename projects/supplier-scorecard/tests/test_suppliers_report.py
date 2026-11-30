"""The reports: what the buyer reads, and what it has to say."""

from datetime import date
from decimal import Decimal

from suppliers import (
    DeliveryRecord,
    ScorecardPolicy,
    SupplierRecord,
    book,
    render_detail,
    render_problems,
    render_ranking,
    render_summary,
)

POLICY = ScorecardPolicy(
    target_score=80.0,
    critical_score=60.0,
    late_grace_days=1,
    minimum_spend=Decimal("10000.00"),
    minimum_deliveries=3,
    cost_of_delay=Decimal("0.005"),
    replace_below=50.0,
)

WIDTH = 78


def delivery(
    value: str = "10000.00",
    promised: date = date(2026, 5, 1),
    delivered: date = date(2026, 5, 1),
    correct: bool = True,
) -> DeliveryRecord:
    return DeliveryRecord(
        reference="DN-1",
        description="something",
        value=Decimal(value),
        promised_on=promised,
        delivered_on=delivered,
        correct=correct,
    )


def supplier(**kwargs) -> SupplierRecord:
    defaults = {
        "name": "Marchmont Contracts",
        "category": "delivery and haulage",
        "annual_spend": Decimal("50000.00"),
        "market_price": None,
        "responsiveness_score": 90.0,
        "critical": False,
        "deliveries": (delivery(), delivery(), delivery()),
    }
    defaults.update(kwargs)
    return SupplierRecord(**defaults)


def flat(text: str) -> str:
    """A report as one line, so a sentence can be looked for in it."""
    return " ".join(text.split())


class TestThePage:
    def test_no_line_is_wider_than_the_page(self):
        the_book = book(
            [
                supplier(name="A very long supplier name indeed"),
                supplier(
                    name="B",
                    annual_spend=Decimal("55000.00"),
                    market_price=Decimal("50000.00"),
                    deliveries=(delivery(delivered=date(2026, 5, 11)),) * 3,
                ),
                supplier(
                    name="C",
                    annual_spend=Decimal("8000.00"),
                    deliveries=(delivery(correct=False),) * 3,
                ),
            ],
            POLICY,
        )
        for text in (
            render_summary(the_book),
            render_ranking(the_book),
            render_problems(the_book),
            render_detail(the_book.scores[0]),
        ):
            for line in text.splitlines():
                assert len(line) <= WIDTH, f"{len(line)} characters: {line!r}"


class TestTheSummary:
    def test_the_counts_are_shown(self):
        the_book = book([supplier(name="A"), supplier(name="B")], POLICY)
        summary = render_summary(the_book)
        assert "Suppliers" in summary
        assert "2" in summary

    def test_the_total_spend_is_shown(self):
        the_book = book([supplier(annual_spend=Decimal("50000.00"))], POLICY)
        assert "50,000.00" in render_summary(the_book)

    def test_the_failure_cost_and_the_price_gap_are_kept_apart(self):
        # An expensive supplier that performs well. The price gap is
        # money, but it is not a failure and must not be added to the
        # cost of the failures.
        the_book = book(
            [
                supplier(
                    annual_spend=Decimal("55000.00"),
                    market_price=Decimal("50000.00"),
                )
            ],
            POLICY,
        )
        summary = render_summary(the_book)
        assert "Cost of the failures" in summary
        assert "Paid above the market" in summary
        assert "5,000.00" in summary

    def test_the_verdict_names_the_costliest_supplier(self):
        the_book = book(
            [
                supplier(
                    name="Costly",
                    deliveries=(delivery(delivered=date(2026, 5, 11)),) * 3,
                ),
                supplier(name="Fine"),
            ],
            POLICY,
        )
        verdict = flat(render_summary(the_book))
        assert "Costly" in verdict
        assert "costing the most" in verdict

    def test_the_verdict_says_the_price_is_a_different_problem(self):
        the_book = book(
            [
                supplier(
                    annual_spend=Decimal("55000.00"),
                    market_price=Decimal("50000.00"),
                )
            ],
            POLICY,
        )
        assert "different problem" in flat(render_summary(the_book))

    def test_an_empty_book_says_so(self):
        assert "no suppliers" in render_summary(book([], POLICY))


class TestTheScorecard:
    def test_the_four_scores_are_shown(self):
        the_book = book([supplier()], POLICY)
        ranking = render_ranking(the_book)
        assert "DELIVERY" in ranking
        assert "QUALITY" in ranking
        assert "PRICE" in ranking
        assert "RESPONSE" in ranking

    def test_the_suppliers_are_listed(self):
        the_book = book([supplier(name="Marchmont Contracts")], POLICY)
        assert "Marchmont Contracts" in render_ranking(the_book)

    def test_the_failure_cost_is_shown(self):
        the_book = book(
            [
                supplier(
                    deliveries=(delivery(value="10000.00", delivered=date(2026, 5, 6)),)
                    + (delivery(), delivery())
                )
            ],
            POLICY,
        )
        assert "200.00" in render_ranking(the_book)

    def test_the_cost_of_the_failures_is_totalled(self):
        the_book = book(
            [
                supplier(
                    deliveries=(delivery(value="10000.00", delivered=date(2026, 5, 6)),)
                    + (delivery(), delivery())
                )
            ],
            POLICY,
        )
        assert "COST OF THE FAILURES" in render_ranking(the_book)

    def test_the_price_gap_is_totalled_separately(self):
        the_book = book(
            [
                supplier(
                    annual_spend=Decimal("55000.00"),
                    market_price=Decimal("50000.00"),
                )
            ],
            POLICY,
        )
        assert "PAID ABOVE THE MARKET" in render_ranking(the_book)

    def test_an_empty_book_says_so(self):
        assert "no suppliers" in render_ranking(book([], POLICY))


class TestTheProblems:
    def test_a_supplier_that_needs_something_is_listed(self):
        the_book = book(
            [
                supplier(
                    name="Late",
                    deliveries=(delivery(delivered=date(2026, 5, 11)),) * 3,
                )
            ],
            POLICY,
        )
        problems = render_problems(the_book)
        assert "Late -" in problems
        assert "-> " in problems

    def test_a_small_supplier_is_said_to_be_too_small_to_chase(self):
        the_book = book(
            [
                supplier(
                    name="Small",
                    annual_spend=Decimal("8000.00"),
                    deliveries=(delivery(delivered=date(2026, 5, 11)),) * 3,
                )
            ],
            POLICY,
        )
        problems = flat(render_problems(the_book))
        assert "Small" in problems
        assert "too small to be worth a meeting" in problems

    def test_a_small_supplier_is_not_given_a_place_in_the_problems(self):
        # It is named, so the buyer knows it was left out, but it does
        # not get a full entry. A meeting with a supplier whose spend
        # is under the threshold is a wasted meeting.
        the_book = book(
            [
                supplier(
                    name="Small",
                    annual_spend=Decimal("8000.00"),
                    deliveries=(delivery(delivered=date(2026, 5, 11)),) * 3,
                )
            ],
            POLICY,
        )
        problems = render_problems(the_book)
        assert "Small - delivery and haulage" not in problems
        assert "-> " not in problems

    def test_a_good_supplier_is_not_in_the_list(self):
        the_book = book([supplier(name="Fine")], POLICY)
        problems = render_problems(the_book)
        assert "Fine -" not in problems
        assert "Nothing to do" in problems

    def test_the_reasons_are_given(self):
        the_book = book(
            [
                supplier(
                    name="Late",
                    deliveries=(delivery(delivered=date(2026, 5, 11)),) * 3,
                )
            ],
            POLICY,
        )
        assert "arrived late" in flat(render_problems(the_book))


class TestTheDetail:
    def test_the_scores_are_shown(self):
        the_book = book([supplier()], POLICY)
        detail = render_detail(the_book.scores[0])
        assert "Delivery" in detail
        assert "Quality" in detail
        assert "Price" in detail
        assert "Responsiveness" in detail
        assert "Overall" in detail

    def test_the_costs_are_shown(self):
        the_book = book(
            [
                supplier(
                    annual_spend=Decimal("55000.00"),
                    market_price=Decimal("50000.00"),
                    deliveries=(delivery(value="10000.00", correct=False),) * 3,
                )
            ],
            POLICY,
        )
        detail = render_detail(the_book.scores[0])
        assert "Cost of being late" in detail
        assert "Cost of the wrong goods" in detail
        assert "Total cost of the failures" in detail
        assert "Paid above the market" in detail

    def test_the_verdict_is_shown(self):
        the_book = book([supplier()], POLICY)
        detail = render_detail(the_book.scores[0])
        assert "keep" in detail

    def test_the_reasons_are_given(self):
        the_book = book(
            [
                supplier(
                    deliveries=(delivery(delivered=date(2026, 5, 11)),) * 3,
                )
            ],
            POLICY,
        )
        detail = render_detail(the_book.scores[0])
        assert "arrived late" in flat(detail)
