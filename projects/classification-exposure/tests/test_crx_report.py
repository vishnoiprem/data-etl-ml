"""The report: what the reader sees.

These tests check that the page says what the tool found, and that it
does not say two contradictory things at once. A report that
contradicts itself cannot be checked against the business's own books.
"""

from __future__ import annotations

from datetime import date

import pytest

from crx import (
    Book,
    Classification,
    Policy,
    Product,
    RiskKind,
    Ruling,
    Severity,
    assess,
    render_book,
    render_product,
    render_products,
    render_report,
)

TODAY = date(2025, 12, 1)


def a_product(**overrides) -> Product:
    """A product the business imports."""
    settings = {
        "name": "cotton jersey knit",
        "classification": "6109.10.00",
        "description": "cotton t-shirts, knitted",
        "classified_description": "cotton t-shirts, knitted",
        "classified_on": date(2024, 6, 1),
    }
    settings.update(overrides)
    return Product(**settings)


def a_classification(**overrides) -> Classification:
    """A code and the duty on it."""
    settings = {
        "code": "6109.10.00",
        "rate": 0.164,
        "alternative_rate": 0.088,
        "alternative_code": "6109.90.40",
    }
    settings.update(overrides)
    return Classification(**settings)


def a_policy(**overrides) -> Policy:
    """The business's own assumptions."""
    settings = {
        "classification_horizon_days": 1095,
        "ruling_worth_minimum_spread": 0.01,
        "ruling_cost": 1_500.0,
        "challenge_success_rate": 0.60,
        "audit_detection_rate": 0.04,
        "critical_value": 500_000.0,
        "high_value": 200_000.0,
        "medium_value": 50_000.0,
        "as_at": TODAY,
    }
    settings.update(overrides)
    return Policy(**settings)


def a_book(**overrides) -> Book:
    """A book with one product in it."""
    settings = {
        "products": (a_product(),),
        "classifications": (a_classification(),),
        "rulings": (),
        "value_by_product": {"cotton jersey knit": 780_000.0},
        "policy": a_policy(),
    }
    settings.update(overrides)
    return Book(**settings)


def one(book: Book | None = None):
    """Judge the one product in the book."""
    book = book if book is not None else a_book()
    return assess(book)[0]


def text_of(assessment) -> str:
    """The block for one product, as a string."""
    return "\n".join(render_product(assessment, a_policy()))


def _is_the_labelled_row(text: str, label: str) -> list[str]:
    """The rows on the page that carry the given label."""
    return [line for line in text.splitlines() if line.strip().startswith(label)]


def _figure_on(line: str) -> str:
    """The figure on a labelled row."""
    parts = line.split()
    return parts[-1]


class TestTheProductBlock:
    """What one product's block says."""

    def test_the_block_names_the_product(self):
        assert "cotton jersey knit" in text_of(one())

    def test_the_block_gives_the_classification(self):
        assert "6109.10.00" in text_of(one())

    def test_the_block_gives_the_description(self):
        assert "cotton t-shirts, knitted" in text_of(one())

    def test_the_block_gives_the_date_it_was_classified(self):
        assert "2024-06-01" in text_of(one())

    def test_the_block_gives_the_annual_value(self):
        rows = _is_the_labelled_row(text_of(one()), "annual value")
        assert rows
        assert _figure_on(rows[0]) == "780,000.00"

    def test_the_block_gives_the_duty_paid(self):
        rows = _is_the_labelled_row(text_of(one()), "duty paid")
        assert rows
        assert _figure_on(rows[0]) == "127,920.00"

    def test_the_block_gives_the_duty_at_the_right_rate(self):
        rows = _is_the_labelled_row(text_of(one()), "duty at the right rate")
        assert rows
        assert _figure_on(rows[0]) == "68,640.00"

    def test_the_block_says_how_much_was_overpaid(self):
        rows = _is_the_labelled_row(text_of(one()), "overpaid by")
        assert rows
        assert _figure_on(rows[0]) == "59,280.00"

    def test_the_block_says_how_much_was_underpaid(self):
        classification = a_classification(rate=0.088, alternative_rate=0.164)
        book = a_book(classifications=(classification,))
        rows = _is_the_labelled_row(text_of(one(book)), "underpaid by")
        assert rows
        assert _figure_on(rows[0]) == "59,280.00"

    def test_the_block_says_no_risk_on_a_clean_product(self):
        classification = a_classification(rate=0.164, alternative_rate=0.164)
        book = a_book(
            classifications=(classification,),
            policy=a_policy(classification_horizon_days=5000),
        )
        assert "risk                none" in text_of(one(book))


class TestTheRisks:
    """What the block says about each risk."""

    def test_the_block_names_the_risk(self):
        product = a_product(changed_since_classification=True)
        book = a_book(products=(product,))
        assert "product_changed" in text_of(one(book))

    def test_the_block_gives_the_reason(self):
        product = a_product(changed_since_classification=True)
        book = a_book(products=(product,))
        assert "no longer the goods being imported" in text_of(one(book))

    def test_the_block_gives_the_action(self):
        product = a_product(changed_since_classification=True)
        book = a_book(products=(product,))
        assert "Reclassify the product" in text_of(one(book))

    def test_the_block_shows_every_risk(self):
        product = a_product(
            classified_on=date(2015, 1, 1),
            changed_since_classification=True,
            other_uses=("household",),
        )
        book = a_book(products=(product,))
        text = text_of(one(book))
        assert "product_changed" in text
        assert "stale_classification" in text
        assert "multiple_use" in text

    def test_the_block_asks_for_the_overpayment_to_be_claimed(self):
        book = a_book()
        text = text_of(one(book))
        assert "Claim back" in text

    def test_a_ruling_about_another_product_is_not_reported(self):
        ruling = Ruling(
            reference="N300918",
            classification="8483.30.00",
            description="tapered roller bearing assemblies",
            issued_on=date(2021, 3, 9),
            subject="tapered roller bearing assemblies",
        )
        book = a_book(rulings=(ruling,))
        assert "N300918" not in text_of(one(book))


class TestTheBook:
    """The book at the top of the page."""

    def test_the_book_says_how_many_products_there_are(self):
        book = a_book()
        assert "1 products in the book" in render_book(assess(book))

    def test_the_book_says_how_many_are_worth_questioning(self):
        book = a_book()
        assert "1 of them with a classification worth questioning" in render_book(assess(book))

    def test_the_book_gives_the_worst_severity(self):
        book = a_book()
        assert "the worst of them is" in render_book(assess(book))

    def test_the_book_reports_the_money_underpaid(self):
        classification = a_classification(rate=0.088, alternative_rate=0.164)
        book = a_book(classifications=(classification,))
        assert "59,280.00 of duty was paid below what was owed" in render_book(assess(book))

    def test_the_book_reports_the_money_at_risk(self):
        classification = a_classification(rate=0.088, alternative_rate=0.164)
        book = a_book(classifications=(classification,))
        assert "35,568.00 of that is at risk" in render_book(assess(book))

    def test_the_book_reports_the_money_overpaid(self):
        book = a_book()
        assert "59,280.00 of duty was paid above what was owed" in render_book(assess(book))

    def test_the_book_leads_with_the_money_that_is_owed(self):
        # The defect: the headline led with the money at risk, so a
        # business that had overpaid was told it had nothing at risk
        # and could not see the money it was owed.
        classification = a_classification(rate=0.088, alternative_rate=0.164)
        book = a_book(classifications=(classification,))
        book_text = render_book(assess(book))
        assert "59,280.00 of duty was paid below what was owed" in book_text
        assert "of that is at risk" in book_text
        assert book_text.index("paid below what was owed") < book_text.index(
            "of that is at risk"
        )

    def test_the_book_does_not_call_overpaid_money_at_risk(self):
        # The defect: money the business had overpaid was reported as
        # money at risk, so the page told it to defend a position it
        # should be reclaiming.
        book = a_book()
        book_text = render_book(assess(book))
        assert "59,280.00 of duty was paid above what was owed" in book_text
        assert "59,280.00 of that is at risk" not in book_text

    def test_the_book_lists_what_needs_attention(self):
        book = a_book()
        assert "WHAT NEEDS ATTENTION" in render_book(assess(book))
        assert "cotton jersey knit" in render_book(assess(book))

    def test_the_book_lists_a_product_once(self):
        product = a_product(
            classified_on=date(2015, 1, 1),
            changed_since_classification=True,
            other_uses=("household",),
        )
        book = a_book(products=(product,))
        book_text = render_book(assess(book))
        attention = book_text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert attention.count("cotton jersey knit") == 1

    def test_the_book_says_what_to_do(self):
        book = a_book()
        assert "WHAT TO DO" in render_book(assess(book))

    def test_the_book_shows_every_action(self):
        product = a_product(
            classified_on=date(2015, 1, 1),
            changed_since_classification=True,
            other_uses=("household",),
        )
        book = a_book(products=(product,))
        book_text = render_book(assess(book))
        todo = book_text.split("WHAT TO DO")[1].split("WHAT THE RISKS MEAN")[0]
        assert "Reclassify the product" in todo
        assert "Review the classification" in todo
        assert "Get a ruling for each use" in todo

    def test_the_book_does_not_ask_for_a_ruling_twice(self):
        # The defect: the page told the business to get a ruling it
        # already had, on top of the action that already said so.
        book = a_book()
        book_text = render_book(assess(book))
        todo = book_text.split("WHAT TO DO")[1].split("WHAT THE RISKS MEAN")[0]
        assert todo.count("Get a binding ruling on this product") == 1

    def test_a_book_with_no_risks_does_not_list_what_needs_attention(self):
        classification = a_classification(rate=0.164, alternative_rate=0.164)
        book = a_book(
            classifications=(classification,),
            policy=a_policy(classification_horizon_days=5000),
        )
        assert "WHAT NEEDS ATTENTION" not in render_book(assess(book))


class TestEveryProductIsShown:
    """Nothing is dropped from the page."""

    def test_every_product_appears_in_the_report(self):
        products = (
            a_product(name="one"),
            a_product(name="two"),
            a_product(name="three"),
        )
        book = a_book(
            products=products,
            value_by_product={"one": 100.0, "two": 200.0, "three": 300.0},
        )
        text = render_report(assess(book), book.policy)
        for product in products:
            assert product.name in text

    def test_the_report_ends_with_the_products(self):
        book = a_book()
        assert "THE PRODUCTS" in render_report(assess(book), book.policy)

    def test_the_products_render_the_same_blocks(self):
        products = (a_product(name="one"), a_product(name="two"))
        book = a_book(
            products=products,
            value_by_product={"one": 100.0, "two": 200.0},
        )
        text = render_products(assess(book), book.policy)
        assert "one" in text
        assert "two" in text


class TestTheMeanings:
    """The explanations on the page."""

    def test_the_risks_are_explained(self):
        book = a_book()
        book_text = render_book(assess(book))
        for kind in RiskKind:
            assert kind.value in book_text

    def test_the_severities_are_explained(self):
        book = a_book()
        book_text = render_book(assess(book))
        for severity in ("critical", "high", "medium", "low", "none"):
            assert severity in book_text


class TestThePageDoesNotContradictItself:
    """A page that contradicts itself cannot be checked."""

    def test_the_money_on_the_page_adds_up_to_the_headline(self):
        classification = a_classification(rate=0.088, alternative_rate=0.164)
        book = a_book(classifications=(classification,))
        assessments = assess(book)
        expected = sum(
            assessment.duty_at_correct_rate - assessment.duty_paid
            for assessment in assessments
            if assessment.duty_at_correct_rate > assessment.duty_paid
        )
        assert f"{expected:,.2f} of duty was paid below what was owed" in render_book(assessments)

    def test_the_at_risk_figure_is_the_shortfall_at_the_chance_of_a_challenge(self):
        classification = a_classification(rate=0.088, alternative_rate=0.164)
        book = a_book(
            classifications=(classification,),
            policy=a_policy(challenge_success_rate=0.5),
        )
        assessments = assess(book)
        expected = sum(assessment.exposure for assessment in assessments)
        assert f"{expected:,.2f} of that is at risk" in render_book(assessments)

    def test_a_product_with_no_spread_is_not_reported_as_at_risk(self):
        classification = a_classification(rate=0.164, alternative_rate=0.164)
        book = a_book(classifications=(classification,))
        assessments = assess(book)
        assert "0.00 of that is at risk" in render_book(assessments)
