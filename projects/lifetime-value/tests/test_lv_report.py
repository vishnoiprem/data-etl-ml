"""The report: what the reader actually sees.

A number that is right in the model and unreadable in the output is
still a failure. These check the output, not the model.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

from lifetime_value import (
    AcquisitionSpend,
    Cohort,
    Customer,
    Discount,
    Payment,
    Plan,
    Status,
    cohort_value,
    judge_acquisition,
)
from lifetime_value.report import (
    render_cohort_table,
    render_comparison,
    render_customer,
    render_verdict,
)

WINDOW_END = dt.date(2025, 1, 1)


def a_plan(min_ltv: str = "1000") -> Plan:
    return Plan(
        max_cac=Decimal("400"),
        max_payback_months=6,
        min_ltv=Decimal(min_ltv),
    )


def a_healthy_cohort(name: str = "2024-01") -> Cohort:
    cohort = Cohort(name=name)
    for index in range(4):
        cohort.customers.append(
            Customer(
                customer_id=f"{name}-{index}",
                cohort=name,
                started_on=dt.date(2024, 1, 1),
                status=Status.ACTIVE,
            )
        )
    return cohort


def healthy_payments(name: str = "2024-01") -> list[Payment]:
    return [
        Payment(
            customer_id=f"{name}-{index}",
            month=f"2024-{month:02d}",
            revenue=Decimal("150"),
            cost_to_serve=Decimal("30"),
        )
        for index in range(4)
        for month in range(1, 13)
    ]


def a_healthy_value(name: str = "2024-01"):
    return cohort_value(
        a_healthy_cohort(name),
        healthy_payments(name),
        [
            AcquisitionSpend(
                customer_id=f"{name}-{index}", cohort=name, spend=Decimal("300")
            )
            for index in range(4)
        ],
        [],
        WINDOW_END,
        6,
    )


def a_young_value(name: str = "2024-10"):
    cohort = Cohort(name=name)
    for index in range(4):
        cohort.customers.append(
            Customer(
                customer_id=f"{name}-{index}",
                cohort=name,
                started_on=dt.date(2024, 10, 1),
                status=Status.ACTIVE,
            )
        )
    payments = [
        Payment(
            customer_id=f"{name}-{index}",
            month=f"2024-{month:02d}",
            revenue=Decimal("160"),
            cost_to_serve=Decimal("35"),
        )
        for index in range(4)
        for month in (10, 11, 12)
    ]
    return cohort_value(cohort, payments, [], [], WINDOW_END, 6)


class TestTheCohortTable:
    def test_it_lists_every_cohort(self):
        out = render_cohort_table([a_healthy_value("2024-01"), a_young_value("2024-10")])
        assert "2024-01" in out
        assert "2024-10" in out

    def test_the_monthly_and_lifetime_columns_are_labelled_separately(self):
        # A monthly figure in a column headed "ltv" makes a cohort
        # look twelve times better than it is. The two must be told
        # apart on the page.
        out = render_cohort_table([a_healthy_value()])
        assert "margin/mo" in out
        assert "ltv" in out
        assert "per month" in out
        assert "lifetime" in out

    def test_a_money_amount_has_no_space_after_the_dollar_sign(self):
        out = render_cohort_table([a_healthy_value()])
        for line in out.splitlines():
            if "$" in line:
                assert "$ " not in line, f"space after the dollar: {line!r}"

    def test_a_negative_amount_puts_the_sign_inside_the_dollar_sign(self):
        # "-$50" reads as negative money. "$-50" reads as a typo.
        cohort = Cohort(name="2024-01")
        cohort.customers.append(
            Customer(
                customer_id="c1",
                cohort="2024-01",
                started_on=dt.date(2024, 1, 1),
                status=Status.ACTIVE,
            )
        )
        payments = [
            Payment(
                customer_id="c1",
                month="2024-01",
                revenue=Decimal("10"),
                cost_to_serve=Decimal("50"),
            )
        ]
        value = cohort_value(cohort, payments, [], [], WINDOW_END, 6)
        out = render_cohort_table([value])
        assert "-$40.00" in out
        assert "$-40" not in out

    def test_the_cohort_size_is_shown(self):
        out = render_cohort_table([a_healthy_value()])
        assert "4" in out


class TestTheVerdict:
    def test_a_good_cohort_says_worth_it(self):
        out = render_verdict(judge_acquisition(a_healthy_value(), a_plan()))
        assert "WORTH IT" in out
        assert "NOT WORTH IT" not in out

    def test_a_bad_cohort_says_not_worth_it(self):
        out = render_verdict(judge_acquisition(a_healthy_value(), a_plan(min_ltv="99999")))
        assert "NOT WORTH IT" in out

    def test_an_immature_cohort_says_not_judged_yet(self):
        out = render_verdict(judge_acquisition(a_young_value(), a_plan()))
        assert "NOT JUDGED YET" in out
        assert "NOT WORTH IT" not in out

    def test_an_immature_cohort_is_told_not_to_act_on_it(self):
        out = render_verdict(judge_acquisition(a_young_value(), a_plan()))
        assert "not been running long enough" in out

    def test_the_reasons_are_shown(self):
        out = render_verdict(judge_acquisition(a_healthy_value(), a_plan(min_ltv="99999")))
        assert "WHY" in out
        assert "under the" in out

    def test_the_ltv_and_the_cac_are_shown(self):
        out = render_verdict(judge_acquisition(a_healthy_value(), a_plan()))
        assert "ltv" in out
        assert "cac" in out
        assert "1,440.00" in out

    def test_a_ratio_with_no_denominator_is_a_dash_not_a_zero(self):
        # A ratio with no denominator is not a number. Printing zero
        # would be a different claim, and a false one.
        cohort = Cohort(name="2024-01")
        cohort.customers.append(
            Customer(
                customer_id="c1",
                cohort="2024-01",
                started_on=dt.date(2024, 1, 1),
                status=Status.ACTIVE,
            )
        )
        value = cohort_value(
            cohort,
            [Payment("c1", "2024-01", Decimal("150"), Decimal("30"))],
            [],
            [],
            WINDOW_END,
            6,
        )
        out = render_verdict(judge_acquisition(value, a_plan()))
        assert "0.00x" not in out

    def test_a_customer_that_never_pays_back_says_never(self):
        cohort = Cohort(name="2024-01")
        cohort.customers.append(
            Customer(
                customer_id="c1",
                cohort="2024-01",
                started_on=dt.date(2024, 1, 1),
                status=Status.ACTIVE,
            )
        )
        value = cohort_value(
            cohort,
            [Payment("c1", "2024-01", Decimal("150"), Decimal("30"))],
            [AcquisitionSpend("c1", "2024-01", Decimal("500"))],
            [],
            WINDOW_END,
            6,
        )
        out = render_verdict(judge_acquisition(value, a_plan()))
        # The payback *field* has to say never. Checking that the word
        # "never" appears anywhere is not enough, because the reasons
        # also say "never paid back" — that would pass either way.
        payback_line = next(line for line in out.splitlines() if "payback" in line)
        assert "never" in payback_line

    def test_the_payback_field_does_not_say_a_number_when_it_never_came_back(self):
        cohort = Cohort(name="2024-01")
        cohort.customers.append(
            Customer(
                customer_id="c1",
                cohort="2024-01",
                started_on=dt.date(2024, 1, 1),
                status=Status.ACTIVE,
            )
        )
        value = cohort_value(
            cohort,
            [Payment("c1", "2024-01", Decimal("150"), Decimal("30"))],
            [AcquisitionSpend("c1", "2024-01", Decimal("500"))],
            [],
            WINDOW_END,
            6,
        )
        out = render_verdict(judge_acquisition(value, a_plan()))
        payback_line = next(line for line in out.splitlines() if "payback" in line)
        assert "0.0mo" not in payback_line

    def test_an_unreachable_plan_is_called_out_as_a_plan_problem(self):
        value = a_healthy_value()
        out = render_verdict(judge_acquisition(value, a_plan(min_ltv="99999"), [value]))
        assert "plan" in out.lower()
        assert "floor" in out.lower()


class TestTheCustomer:
    def _value(self):
        cohort = Cohort(name="2024-01")
        cohort.customers.append(
            Customer(
                customer_id="c1",
                cohort="2024-01",
                started_on=dt.date(2024, 1, 1),
                status=Status.ACTIVE,
            )
        )
        payments = [
            Payment("c1", "2024-01", Decimal("150"), Decimal("30")),
            Payment("c1", "2024-02", Decimal("150"), Decimal("30")),
        ]
        return cohort_value(
            cohort,
            payments,
            [AcquisitionSpend("c1", "2024-01", Decimal("300"))],
            [Discount("c1", "2024-01", Decimal("50"), "2024-01")],
            WINDOW_END,
            6,
        )

    def test_it_names_the_customer(self):
        out = render_customer(self._value().customers[0], [
            Payment("c1", "2024-01", Decimal("150"), Decimal("30")),
            Payment("c1", "2024-02", Decimal("150"), Decimal("30")),
        ])
        assert "c1" in out

    def test_it_shows_every_month(self):
        out = render_customer(self._value().customers[0], [
            Payment("c1", "2024-01", Decimal("150"), Decimal("30")),
            Payment("c1", "2024-02", Decimal("150"), Decimal("30")),
        ])
        assert "2024-01" in out
        assert "2024-02" in out

    def test_it_shows_the_discount(self):
        out = render_customer(self._value().customers[0], [
            Payment("c1", "2024-01", Decimal("150"), Decimal("30")),
            Payment("c1", "2024-02", Decimal("150"), Decimal("30")),
        ])
        assert "discount" in out
        assert "50.00" in out

    def test_a_churned_customer_shows_the_date_they_left(self):
        cohort = Cohort(name="2024-01")
        cohort.customers.append(
            Customer(
                customer_id="c1",
                cohort="2024-01",
                started_on=dt.date(2024, 1, 1),
                status=Status.CHURNED,
                churned_on=dt.date(2024, 3, 15),
            )
        )
        value = cohort_value(
            cohort,
            [Payment("c1", "2024-01", Decimal("150"), Decimal("30"))],
            [],
            [],
            WINDOW_END,
            6,
        )
        out = render_customer(value.customers[0], [])
        assert "2024-03-15" in out


class TestTheComparison:
    def test_no_comparison_says_so(self):
        out = render_comparison([])
        assert "not enough mature cohorts" in out

    def test_each_line_is_shown(self):
        out = render_comparison(["lifetime value went down"])
        assert "lifetime value went down" in out
