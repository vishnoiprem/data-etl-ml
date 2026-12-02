"""
run_demo.py -- show the project working on four cohorts.

The four are chosen because they fail in four different ways:

- **2024-01** is old, healthy, and profitable. The baseline.
- **2024-04** looks good on revenue and is a loss on margin, because
  the cost of serving those customers went up.
- **2024-07** is the discount trap: a real margin, wiped out by the
  discount that acquired the customers.
- **2024-10** is too new to judge, and is reported as exactly that
  rather than as a failure.

Run it:

    python scripts/run_demo.py
"""

from __future__ import annotations

import datetime as dt
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from lifetime_value import (  # noqa: E402
    AcquisitionSpend,
    Cohort,
    Customer,
    Discount,
    Payment,
    Plan,
    Status,
    cohort_value,
    compare_cohorts,
    judge_acquisition,
)
from lifetime_value.report import (  # noqa: E402
    render_cohort_table,
    render_comparison,
    render_verdict,
)

#: The end of the measurement window. Every cohort is judged as at
#: this date, so a customer who is still active is worth their months
#: up to here and no further.
WINDOW_END = dt.date(2025, 1, 1)

#: The plan the acquisition spend is measured against.
#:
#: The floor is $1,000, which a $120-a-month margin clears in nine
#: months of staying. The ceiling is $400, the payback limit is six
#: months.
PLAN = Plan(
    max_cac=Decimal("400"),
    max_payback_months=6,
    min_ltv=Decimal("1000"),
)


def _cohort_2024_01() -> Cohort:
    """An old, healthy, profitable cohort.

    Twelve customers, all still paying, $150 a month each with $30 of
    cost to serve. They cost $300 to acquire, so they pay back in two
    months.
    """
    cohort = Cohort(name="2024-01")
    for index in range(12):
        customer_id = f"c1-{index:02d}"
        cohort.customers.append(
            Customer(
                customer_id=customer_id,
                cohort="2024-01",
                started_on=dt.date(2024, 1, 8),
                status=Status.ACTIVE,
            )
        )
    return cohort


def _payments_2024_01() -> list[Payment]:
    payments = []
    for index in range(12):
        customer_id = f"c1-{index:02d}"
        for month in range(1, 13):
            payments.append(
                Payment(
                    customer_id=customer_id,
                    month=f"2024-{month:02d}",
                    revenue=Decimal("150"),
                    cost_to_serve=Decimal("30"),
                )
            )
    return payments


def _acquisitions_2024_01() -> list[AcquisitionSpend]:
    return [
        AcquisitionSpend(customer_id=f"c1-{index:02d}", cohort="2024-01", spend=Decimal("300"))
        for index in range(12)
    ]


def _cohort_2024_04() -> Cohort:
    """A cohort that looks good on revenue and is a loss on margin.

    The cost to serve these customers went up — support hours, higher
    plan costs. Revenue is higher than the healthy cohort. Margin is
    near zero.
    """
    cohort = Cohort(name="2024-04")
    for index in range(10):
        customer_id = f"c2-{index:02d}"
        cohort.customers.append(
            Customer(
                customer_id=customer_id,
                cohort="2024-04",
                started_on=dt.date(2024, 4, 10),
                status=Status.ACTIVE,
            )
        )
    return cohort


def _payments_2024_04() -> list[Payment]:
    payments = []
    for index in range(10):
        customer_id = f"c2-{index:02d}"
        for month in range(4, 13):
            payments.append(
                Payment(
                    customer_id=customer_id,
                    month=f"2024-{month:02d}",
                    revenue=Decimal("180"),
                    cost_to_serve=Decimal("160"),
                )
            )
    return payments


def _acquisitions_2024_04() -> list[AcquisitionSpend]:
    return [
        AcquisitionSpend(customer_id=f"c2-{index:02d}", cohort="2024-04", spend=Decimal("350"))
        for index in range(10)
    ]


def _cohort_2024_07() -> Cohort:
    """The discount trap.

    Real margin, wiped out by the discount. Eight of ten churned,
    because a discount attracts the customers who were always going
    to leave.
    """
    cohort = Cohort(name="2024-07")
    for index in range(10):
        customer_id = f"c3-{index:02d}"
        churned = index < 8
        cohort.customers.append(
            Customer(
                customer_id=customer_id,
                cohort="2024-07",
                started_on=dt.date(2024, 7, 5),
                status=Status.CHURNED if churned else Status.ACTIVE,
                churned_on=dt.date(2024, 9, 30) if churned else None,
            )
        )
    return cohort


def _payments_2024_07() -> list[Payment]:
    payments = []
    for index in range(10):
        customer_id = f"c3-{index:02d}"
        churned = index < 8
        last = 9 if churned else 12
        for month in range(7, last + 1):
            payments.append(
                Payment(
                    customer_id=customer_id,
                    month=f"2024-{month:02d}",
                    revenue=Decimal("140"),
                    cost_to_serve=Decimal("25"),
                )
            )
    return payments


def _acquisitions_2024_07() -> list[AcquisitionSpend]:
    return [
        AcquisitionSpend(customer_id=f"c3-{index:02d}", cohort="2024-07", spend=Decimal("500"))
        for index in range(10)
    ]


def _discounts_2024_07() -> list[Discount]:
    return [
        Discount(
            customer_id=f"c3-{index:02d}",
            cohort="2024-07",
            amount=Decimal("120"),
            month="2024-07",
        )
        for index in range(10)
    ]


def _cohort_2024_10() -> Cohort:
    """Too new to judge.

    Three months of data, so it is reported as immature rather than
    as a failure. It looks good so far; that is not yet a fact.
    """
    cohort = Cohort(name="2024-10")
    for index in range(14):
        customer_id = f"c4-{index:02d}"
        cohort.customers.append(
            Customer(
                customer_id=customer_id,
                cohort="2024-10",
                started_on=dt.date(2024, 10, 3),
                status=Status.ACTIVE,
            )
        )
    return cohort


def _payments_2024_10() -> list[Payment]:
    payments = []
    for index in range(14):
        customer_id = f"c4-{index:02d}"
        for month in (10, 11, 12):
            payments.append(
                Payment(
                    customer_id=customer_id,
                    month=f"2024-{month:02d}",
                    revenue=Decimal("160"),
                    cost_to_serve=Decimal("35"),
                )
            )
    return payments


def _acquisitions_2024_10() -> list[AcquisitionSpend]:
    return [
        AcquisitionSpend(customer_id=f"c4-{index:02d}", cohort="2024-10", spend=Decimal("280"))
        for index in range(14)
    ]


def main() -> int:
    cohorts = [
        _cohort_2024_01(),
        _cohort_2024_04(),
        _cohort_2024_07(),
        _cohort_2024_10(),
    ]
    payments = (
        _payments_2024_01()
        + _payments_2024_04()
        + _payments_2024_07()
        + _payments_2024_10()
    )
    acquisitions = (
        _acquisitions_2024_01()
        + _acquisitions_2024_04()
        + _acquisitions_2024_07()
        + _acquisitions_2024_10()
    )
    discounts = _discounts_2024_07()

    values = [
        cohort_value(
            cohort,
            payments,
            acquisitions,
            discounts,
            WINDOW_END,
            comparison_months=6,
        )
        for cohort in cohorts
    ]

    print(render_cohort_table(values))
    print()

    for value in values:
        print(render_verdict(judge_acquisition(value, PLAN, values)))
        print()

    print(render_comparison(compare_cohorts(values)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
