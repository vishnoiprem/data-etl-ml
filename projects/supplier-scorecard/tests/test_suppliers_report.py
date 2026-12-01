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
        assert "RESP" in ranking

    def test_the_verdict_is_shown_on_the_scorecard(self):
        # The reader should not have to work down to the problems list
        # to find out that a supplier has been escalated.
        the_book = book(
            [
                supplier(
                    name="Late",
                    deliveries=(delivery(delivered=date(2026, 5, 5)),) * 3,
                )
            ],
            POLICY,
        )
        ranking = render_ranking(the_book)
        assert "VERDICT" in ranking
        assert "review" in ranking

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


class TestTheEscalation:
    """The summary counts the escalated suppliers, and the problems
    list puts the serious ones first.

    A supplier that has to be escalated is a different piece of work
    from one that needs a phone call, whatever it costs. The list used
    to be ordered purely by the cost of the failures, so a supplier
    that was failing badly on a small spend could sit below one that
    was barely below target on a large one.
    """

    def _a_book(self):
        return book(
            [
                supplier(
                    name="Serious but cheap",
                    annual_spend=Decimal("50000.00"),
                    responsiveness_score=59.0,
                    deliveries=(
                        delivery(value="10000.00", delivered=date(2026, 5, 6)),
                        delivery(),
                        delivery(),
                    ),
                ),
                supplier(
                    name="Mild but costly",
                    annual_spend=Decimal("50000.00"),
                    responsiveness_score=70.0,
                    deliveries=(
                        delivery(value="10000.00", delivered=date(2026, 5, 11)),
                        delivery(),
                        delivery(),
                    ),
                ),
            ],
            POLICY,
        )

    def _the_escalation_line(self, summary: str) -> str:
        """The line of the summary that counts the escalated suppliers.

        The whole summary is not searched for a "1". There are "1"s
        in the spend, in the costs and in the scores, and a test that
        looks for a digit somewhere on the page guards nothing at all.
        """
        for line in summary.splitlines():
            if "Serious, needs escalating" in line:
                return line
        raise AssertionError("the summary does not count the escalated suppliers")

    def test_the_summary_counts_the_escalated_suppliers(self):
        line = self._the_escalation_line(render_summary(self._a_book()))
        assert line.split()[-1] == "1"

    def test_the_summary_says_zero_when_nothing_is_escalated(self):
        the_book = book([supplier(name="Fine")], POLICY)
        line = self._the_escalation_line(render_summary(the_book))
        assert line.split()[-1] == "0"

    def _the_order_of_the_entries(self, problems: str) -> list[str]:
        """The suppliers, in the order they appear as entries.

        The name of a supplier also appears in its reasons and in the
        line beneath it, so the position of the name in the whole
        text is not the position of the entry. An entry is a line of
        exactly four leading spaces followed by a name and a dash;
        the reasons beneath it are indented further and start with a
        dash themselves.
        """
        names = []
        for line in problems.splitlines():
            if not line.startswith("    ") or line.startswith("     "):
                continue
            if " - " not in line:
                continue
            names.append(line.strip().split(" - ")[0])
        return names

    def test_the_serious_supplier_comes_first_in_the_problems(self):
        # Escalating a supplier is the urgent work, whatever it
        # costs, so the serious one has to come first.
        # The serious one costs LESS in failures than the mild one,
        # so a list ordered by cost alone would put it second. The
        # two orders disagree, and the severity has to win.
        order = self._the_order_of_the_entries(render_problems(self._a_book()))
        assert order == ["Serious but cheap", "Mild but costly"]

    def test_the_ordering_does_not_lose_the_cost_ordering(self):
        # Within the same severity, the one costing more comes first.
        the_book = book(
            [
                supplier(
                    name="Cheap",
                    annual_spend=Decimal("50000.00"),
                    responsiveness_score=59.0,
                    deliveries=(
                        delivery(value="10000.00", delivered=date(2026, 5, 6)),
                        delivery(),
                        delivery(),
                    ),
                ),
                supplier(
                    name="Dear",
                    annual_spend=Decimal("50000.00"),
                    responsiveness_score=59.0,
                    deliveries=(
                        delivery(value="10000.00", delivered=date(2026, 5, 11)),
                        delivery(),
                        delivery(),
                    ),
                ),
            ],
            POLICY,
        )
        order = self._the_order_of_the_entries(render_problems(the_book))
        assert order == ["Dear", "Cheap"]

    def test_the_detail_says_what_the_thresholds_were(self):
        # The reader has to be able to see the thresholds the verdict
        # was measured against, or the verdict cannot be checked.
        the_book = book([supplier(name="Fine")], POLICY)
        detail = render_detail(the_book.scores[0])
        assert "Under this, it is a problem" in detail
        assert "Under this, it is serious" in detail
        assert "Under this, it is worth replacing" in detail

    def test_the_detail_shows_the_policy_own_thresholds(self):
        the_book = book([supplier(name="Fine")], POLICY)
        detail = render_detail(the_book.scores[0])
        assert "80.0" in detail
        assert "60.0" in detail
        assert "50.0" in detail

    def test_the_short_verdicts_are_used_in_the_table(self):
        # The table has a column for the verdict and the long form
        # does not fit in it, so the short form is used there.
        the_book = book([supplier(name="Fine", deliveries=())], POLICY)
        ranking = render_ranking(the_book)
        assert "unknown" in ranking
        assert "not enough history" not in ranking

    def test_the_summary_says_where_the_critical_suppliers_went(self):
        # The three counts do not add up to the number below the
        # target, because a critical supplier is counted as serious
        # but its verdict says "manage". The summary has to say so,
        # or the reader is left to work it out.
        the_book = book(
            [
                supplier(
                    name="Needed",
                    critical=True,
                    responsiveness_score=59.0,
                ),
            ],
            POLICY,
        )
        summary = flat(render_summary(the_book))
        assert "Needed" in summary
        assert "managed rather than replaced" in summary

    def test_the_summary_says_nothing_about_critical_when_there_are_none(self):
        the_book = book([supplier(name="Fine")], POLICY)
        summary = render_summary(the_book)
        assert "managed rather than replaced" not in summary
