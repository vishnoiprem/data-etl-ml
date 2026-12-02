"""The demo.

A book of imported products, each classified once and filed under that
code ever since. Some of those classifications no longer hold.

Run it: `python3 scripts/run_demo.py`
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from crx import (  # noqa: E402
    Book,
    Classification,
    Policy,
    Product,
    Ruling,
    assess,
    render_report,
)

TODAY = date(2025, 12, 1)


def build_products() -> tuple[Product, ...]:
    """The products the business imports."""
    return (
        Product(
            name="stainless steel fasteners",
            classification="7318.15.80",
            description="stainless steel screws and bolts",
            classified_description="stainless steel screws and bolts",
            classified_on=date(2022, 6, 14),
        ),
        Product(
            name="cotton jersey knit",
            classification="6109.10.00",
            description="cotton t-shirts, knitted",
            classified_description="cotton t-shirts, knitted",
            classified_on=date(2019, 3, 2),
            changed_since_classification=True,
        ),
        Product(
            name="office chair frames",
            classification="9403.60.80",
            description="wooden furniture parts",
            classified_description="office chair frames",
            classified_on=date(2021, 9, 30),
        ),
        Product(
            name="aluminium extrusions",
            classification="7604.21.00",
            description="aluminium alloy profiles",
            classified_description="aluminium alloy profiles",
            classified_on=date(2018, 4, 11),
        ),
        Product(
            name="cordless power tools",
            classification="8467.29.50",
            description="cordless electric drills",
            classified_description="cordless electric drills",
            classified_on=date(2023, 1, 19),
            primary_use="construction",
            other_uses=("household", "automotive repair"),
        ),
        Product(
            name="polyester filling fibre",
            classification="5402.43.00",
            description="polyester staple fibre",
            classified_description="polyester staple fibre",
            classified_on=date(2022, 11, 8),
        ),
        Product(
            name="industrial bearings",
            classification="8483.30.00",
            description="tapered roller bearing assemblies",
            classified_description="tapered roller bearing assemblies",
            classified_on=date(2020, 7, 22),
            has_binding_ruling=True,
        ),
        Product(
            name="solar panel glass",
            classification="7007.11.00",
            description="sheets of toughened glass",
            classified_description="sheets of toughened glass",
            classified_on=date(2024, 2, 5),
        ),
        Product(
            name="cotton shirting",
            classification="5208.32.00",
            description="cotton woven fabric, bleached",
            classified_description="cotton woven fabric, bleached",
            classified_on=date(2017, 5, 30),
        ),
        Product(
            name="residential air conditioners",
            classification="8415.81.60",
            description="air conditioning machines",
            classified_description="air conditioning machines",
            classified_on=date(2021, 12, 1),
        ),
    )


def build_classifications() -> tuple[Classification, ...]:
    """The codes, and what the duty on them is."""
    return (
        Classification(code="7318.15.80", rate=0.0, alternative_rate=0.0),
        Classification(
            code="6109.10.00",
            rate=0.164,
            alternative_rate=0.088,
            alternative_code="6109.90.40",
        ),
        Classification(code="9403.60.80", rate=0.0, alternative_rate=0.037),
        Classification(
            code="7604.21.00",
            rate=0.051,
            alternative_rate=0.051,
            alternative_code="7604.29.90",
        ),
        Classification(code="8467.29.50", rate=0.0, alternative_rate=0.024),
        Classification(code="5402.43.00", rate=0.044, alternative_rate=0.044),
        Classification(code="8483.30.00", rate=0.0, alternative_rate=0.0),
        Classification(code="7007.11.00", rate=0.031, alternative_rate=0.031),
        Classification(code="5208.32.00", rate=0.081, alternative_rate=0.081),
        Classification(code="8415.81.60", rate=0.0, alternative_rate=0.0),
    )


def build_rulings() -> tuple[Ruling, ...]:
    """The rulings the tool knows about."""
    return (
        Ruling(
            reference="N326220",
            classification="6109.90.40",
            description="cotton t-shirts, knitted",
            issued_on=date(2024, 6, 12),
            subject="cotton t-shirts, knitted",
        ),
        Ruling(
            reference="N300918",
            classification="8483.30.00",
            description="tapered roller bearing assemblies",
            issued_on=date(2021, 3, 9),
            held_by_business=True,
            subject="tapered roller bearing assemblies",
        ),
    )


def build_values() -> dict[str, float]:
    """What each product is worth in a year."""
    return {
        "stainless steel fasteners": 1_240_000.0,
        "cotton jersey knit": 780_000.0,
        "office chair frames": 412_000.0,
        "aluminium extrusions": 265_000.0,
        "cordless power tools": 198_000.0,
        "polyester filling fibre": 94_000.0,
        "industrial bearings": 61_000.0,
        "solar panel glass": 38_000.0,
        "cotton shirting": 27_000.0,
        "residential air conditioners": 9_500.0,
    }


def build_policy() -> Policy:
    """The business's own assumptions."""
    return Policy(
        classification_horizon_days=1095,
        ruling_worth_minimum_spread=0.01,
        ruling_cost=1_500.0,
        challenge_success_rate=0.60,
        audit_detection_rate=0.04,
        critical_value=500_000.0,
        high_value=200_000.0,
        medium_value=50_000.0,
        as_at=TODAY,
    )


def main() -> int:
    """Print the report."""
    book = Book(
        products=build_products(),
        classifications=build_classifications(),
        rulings=build_rulings(),
        value_by_product=build_values(),
        policy=build_policy(),
    )
    assessments = assess(book)
    print(render_report(assessments, book.policy))
    return 0


if __name__ == "__main__":
    sys.exit(main())
