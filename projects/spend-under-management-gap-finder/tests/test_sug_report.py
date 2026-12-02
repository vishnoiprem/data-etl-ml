"""What the reader sees.

The report is where a wrong number becomes a decision, so these tests
are about the sentences as much as the figures. Every one of them
pins a way the report used to mislead.
"""

import pytest

from sug import (
    Benchmark,
    Category,
    Gap,
    Policy,
    plan,
    render_category,
    render_plan,
    render_report,
)

POLICY = Policy(
    material_amount=5_000.0,
    horizon_months=12,
    capture_rate=0.50,
    max_suppliers=3,
)


def a_category(**overrides) -> Category:
    """A category that is worth fixing, unless overridden."""
    fields = {
        "name": "print",
        "annual_spend": 240_000.0,
        "actual_price": 120.0,
        "benchmark": Benchmark(price=96.00, quality="same_product", alternatives=4),
        "gap": Gap.NO_CONTRACT,
        "supplier_count": 4,
        "off_contract_share": 0.5,
        "remediation_cost": 8_000.0,
    }
    fields.update(overrides)
    return Category(**fields)


def a_blocked_category(**overrides) -> Category:
    """A category whose gap cannot be closed."""
    return a_category(off_contract_share=0.0, **overrides)


def lines_of(*categories: Category) -> list[str]:
    book = plan(tuple(categories), POLICY)
    return render_report(book).splitlines()


class TestTheGapBlock:
    """The gap, and what can be done about it."""

    def test_the_gap_is_named(self):
        text = "\n".join(lines_of(a_category()))
        assert "no contract" in text

    def test_the_price_is_shown_against_the_benchmark(self):
        text = "\n".join(lines_of(a_category()))
        assert "120.00 a unit, against a benchmark of 96.00" in text

    def test_the_difference_is_shown(self):
        text = "\n".join(lines_of(a_category()))
        assert "the difference" in text
        assert "24,000.00 a period" in text

    def test_a_lump_sum_does_not_get_a_price_difference(self):
        category = a_category(
            name="marketing",
            annual_spend=1_400_000.0,
            actual_price=0.0,
            benchmark=Benchmark(
                quality="same_category",
                alternatives=2,
                addressable_share=0.20,
            ),
            gap=Gap.NOT_CATEGORISED,
            lump_sum=True,
        )
        text = "\n".join(lines_of(category))
        assert "a lump sum" in text
        assert "20% of it is addressable" in text
        # The share of a lump is not a price difference, and must not
        # be printed on the line that a price difference goes on.
        assert "the difference" not in text

    def test_a_lump_sum_says_what_share_is_addressable(self):
        category = a_category(
            name="marketing",
            annual_spend=1_400_000.0,
            actual_price=0.0,
            benchmark=Benchmark(
                quality="same_category",
                alternatives=2,
                addressable_share=0.20,
            ),
            gap=Gap.NOT_CATEGORISED,
            off_contract_share=1.0,
            lump_sum=True,
        )
        text = "\n".join(lines_of(category))
        assert "of which is addressable" in text
        assert "280,000.00 a period" in text


class TestTheGapThatCannotBeClosed:
    """A gap the business cannot close is reported as such."""

    def test_a_gap_that_cannot_be_closed_says_so(self):
        text = "\n".join(lines_of(a_blocked_category()))
        assert "there is no gap to close" in text

    def test_a_gap_that_cannot_be_closed_gives_the_reason(self):
        text = "\n".join(lines_of(a_blocked_category()))
        assert "the spend is already under an agreement" in text

    def test_a_gap_that_cannot_be_closed_shows_no_difference(self):
        # Showing the difference and then saying it saves nothing puts
        # a number in the reader's head and then takes it away.
        text = "\n".join(lines_of(a_blocked_category()))
        assert "the difference" not in text

    def test_a_gap_that_cannot_be_closed_shows_no_saving(self):
        text = "\n".join(lines_of(a_blocked_category()))
        assert "it would save" not in text

    def test_the_businesss_own_label_is_shown_as_a_claim_and_not_a_finding(self):
        # The business labelled this "no contract". The tool has just
        # found the spend is under an agreement, so the label is a
        # claim, and printing it on the "the gap" line would print it
        # as a confirmed finding.
        text = "\n".join(lines_of(a_blocked_category()))
        assert "it was put on the list as     no contract" in text

    def test_a_blocked_category_is_not_priced_for_a_remediation(self):
        # There is no action to weigh, so there is nothing to price.
        text = "\n".join(lines_of(a_blocked_category(remediation_cost=5_000.0)))
        assert "nothing, because there is nothing to do about it" in text
        assert "bringing it under management 5,000.00" not in text

    def test_a_blocked_category_never_reports_a_negative_saving(self):
        text = "\n".join(lines_of(a_blocked_category(remediation_cost=5_000.0)))
        assert "-5,000.00" not in text


class TestTheCostBlock:
    """What it would cost, against what it would save."""

    def test_the_remediation_cost_is_shown(self):
        text = "\n".join(lines_of(a_category()))
        assert "bringing it under management 8,000.00" in text

    def test_the_saving_is_shown(self):
        text = "\n".join(lines_of(a_category()))
        assert "it would save" in text
        assert "over 12 periods" in text

    def test_the_cost_and_the_saving_are_never_compared_directly(self):
        # The remediation is a one-off and the saving is a run rate.
        # They are compared over the horizon and never against each
        # other.
        text = "\n".join(lines_of(a_category()))
        assert "and it would save" in text


class TestWhatToDo:
    """The instruction at the bottom of each category."""

    def test_a_category_worth_fixing_is_told_to_bring_it_under_management(self):
        text = "\n".join(lines_of(a_category()))
        assert "so bring print under management" in text

    def test_a_blocked_category_is_told_there_is_nothing_to_do(self):
        text = "\n".join(lines_of(a_blocked_category()))
        assert "so there is nothing to do about print" in text

    def test_a_category_that_does_not_pay_for_itself_is_left_alone(self):
        category = a_category(
            name="cleaning",
            annual_spend=100_000.0,
            actual_price=100.0,
            benchmark=Benchmark(price=99.80, quality="same_product", alternatives=2),
            remediation_cost=0.0,
        )
        text = "\n".join(lines_of(category))
        assert "so leave cleaning alone for now" in text


class TestTheBookSummary:
    """The whole book, at the top of the report."""

    def test_the_book_says_how_much_it_spends(self):
        text = render_plan(plan((a_category(),), POLICY))
        assert "240,000.00 a period of spending on all of them" in text

    def test_the_book_says_how_much_is_off_contract(self):
        text = render_plan(plan((a_category(),), POLICY))
        assert "of it off contract" in text

    def test_the_book_lists_every_category(self):
        text = render_plan(plan((a_category(), a_category(name="cleaning")), POLICY))
        assert "2 categories" in text
        assert "print" in text
        assert "cleaning" in text

    def test_an_empty_book_says_so(self):
        text = render_plan(plan((), POLICY))
        assert "no categories" in text

    def test_the_headline_above_the_list_quotes_the_list(self):
        # The headline introduces the list of categories worth fixing,
        # so it has to quote the sum of that list. Quoting the whole
        # book's net instead tells the reader that one of the listed
        # categories saves less than the headline says, and the reader
        # has no way to tell which one.
        good = a_category(name="print")
        bad = a_category(
            name="office plant",
            annual_spend=10_000.0,
            actual_price=100.0,
            benchmark=Benchmark(price=99.00, quality="same_product", alternatives=2),
            remediation_cost=60_000.0,
        )
        book = plan((good, bad), POLICY)
        text = render_plan(book)
        assert f"{book.worth_fixing_saving:,.2f} would be saved by:" in text

    def test_the_headline_does_not_quote_the_whole_book(self):
        good = a_category(name="print")
        bad = a_category(
            name="office plant",
            annual_spend=10_000.0,
            actual_price=100.0,
            benchmark=Benchmark(price=99.00, quality="same_product", alternatives=2),
            remediation_cost=60_000.0,
        )
        book = plan((good, bad), POLICY)
        text = render_plan(book)
        assert f"{book.total_saving:,.2f} would be saved by:" not in text

    def test_the_verdicts_are_explained(self):
        text = render_plan(plan((a_category(),), POLICY))
        assert "WHAT THE VERDICTS MEAN" in text
        assert "fix" in text
        assert "accept" in text
        assert "ignore" in text


class TestTheWholeReport:
    """The whole thing, as the reader gets it."""

    def test_the_report_has_the_summary_and_every_category(self):
        text = render_report(plan((a_category(), a_category(name="cleaning")), POLICY))
        assert "THE CATEGORIES" in text
        assert "EVERY CATEGORY" in text

    def test_the_report_says_what_the_verdicts_mean(self):
        text = render_report(plan((a_category(),), POLICY))
        assert "WHAT THE VERDICTS MEAN" in text

    def test_the_report_never_prints_a_negative_saving(self):
        categories = (
            a_category(name="print"),
            a_blocked_category(name="freight"),
        )
        text = render_report(plan(categories, POLICY))
        assert "-8,000.00" not in text
        assert "-5,000.00" not in text

    def test_every_category_is_rendered(self):
        categories = (
            a_category(name="print"),
            a_category(name="cleaning"),
            a_category(name="freight"),
        )
        text = render_report(plan(categories, POLICY))
        for name in ("print", "cleaning", "freight"):
            assert text.count(name) >= 1


class TestTheRenderedCategory:
    """One category on its own."""

    def test_a_category_renders_its_verdict(self):
        book = plan((a_category(),), POLICY)
        text = "\n".join(render_category(book.verdicts[0]))
        assert "VERDICT" in text
        assert "FIX" in text

    def test_a_category_renders_its_spend(self):
        book = plan((a_category(),), POLICY)
        text = "\n".join(render_category(book.verdicts[0]))
        assert "THE SPEND" in text
        assert "120,000.00 of it off contract" in text
        assert "120,000.00 under an agreement" in text
