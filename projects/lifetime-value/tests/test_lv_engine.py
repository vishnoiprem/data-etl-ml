"""The engine: what a customer is worth, and what to do about it.

Every test here locks in one judgement. Each of them fails on the
code that gets the judgement wrong, which is checked by
`check_lv_regressions.py`.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

import pytest

from lifetime_value import (
    AcquisitionSpend,
    Cohort,
    Customer,
    Discount,
    Payment,
    Plan,
    Status,
    cohort_value,
    compare_cohorts,
    customer_value,
    judge_acquisition,
)

WINDOW_END = dt.date(2025, 1, 1)


def a_customer(
    customer_id: str = "c1",
    cohort: str = "2024-01",
    started_on: dt.date = dt.date(2024, 1, 1),
    status: Status = Status.ACTIVE,
    churned_on: dt.date | None = None,
) -> Customer:
    return Customer(
        customer_id=customer_id,
        cohort=cohort,
        started_on=started_on,
        status=status,
        churned_on=churned_on,
    )


def a_payment(
    customer_id: str = "c1",
    month: str = "2024-01",
    revenue: str = "150",
    cost: str = "30",
) -> Payment:
    return Payment(
        customer_id=customer_id,
        month=month,
        revenue=Decimal(revenue),
        cost_to_serve=Decimal(cost),
    )


def a_cohort(customers: list[Customer], name: str = "2024-01") -> Cohort:
    return Cohort(name=name, customers=customers)


def a_plan(
    max_cac: str = "400",
    max_payback_months: int = 6,
    min_ltv: str = "1000",
) -> Plan:
    return Plan(
        max_cac=Decimal(max_cac),
        max_payback_months=max_payback_months,
        min_ltv=Decimal(min_ltv),
    )


def a_value(**kwargs):
    """A CohortValue with sensible defaults, for testing the judge."""
    from lifetime_value.engine import CohortValue

    defaults = {
        "name": "2024-01",
        "size": 10,
        "customers": [],
    }
    defaults.update(kwargs)
    return CohortValue(**defaults)


class TestTheMoney:
    """Revenue is not profit, and a customer is worth their margin."""

    def test_the_value_is_the_margin_not_the_revenue(self):
        value = customer_value(
            a_customer(),
            [a_payment(revenue="150", cost="30")],
            None,
            [],
            WINDOW_END,
        )
        assert value.margin == Decimal("120")

    def test_a_customer_who_costs_more_to_serve_than_they_pay_is_a_loss(self):
        value = customer_value(
            a_customer(),
            [a_payment(revenue="100", cost="120")],
            None,
            [],
            WINDOW_END,
        )
        assert value.margin == Decimal("-20")
        assert value.net < 0

    def test_the_revenue_and_the_cost_are_kept_so_the_margin_can_be_checked(self):
        value = customer_value(
            a_customer(),
            [a_payment(revenue="150", cost="30")],
            None,
            [],
            WINDOW_END,
        )
        assert value.revenue == Decimal("150")
        assert value.cost_to_serve == Decimal("30")
        assert value.margin == value.revenue - value.cost_to_serve

    def test_the_net_is_the_margin_less_what_it_cost_to_get_them(self):
        value = customer_value(
            a_customer(),
            [a_payment(revenue="150", cost="30")],
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("300")),
            [Discount(customer_id="c1", cohort="2024-01", amount=Decimal("50"), month="2024-01")],
            WINDOW_END,
        )
        assert value.net == Decimal("120") - Decimal("300") - Decimal("50")

    def test_a_customer_with_no_acquisition_spend_has_no_payback_ratio(self):
        value = customer_value(
            a_customer(),
            [a_payment()],
            None,
            [],
            WINDOW_END,
        )
        assert value.payback_ratio is None


class TestTheLifetime:
    """A churned customer's life stops when they churned."""

    def test_a_churned_customer_lives_until_they_left(self):
        value = customer_value(
            a_customer(
                started_on=dt.date(2024, 1, 1),
                status=Status.CHURNED,
                churned_on=dt.date(2024, 4, 1),
            ),
            [],
            None,
            [],
            WINDOW_END,
        )
        assert value.lifetime_months == 3

    def test_an_active_customer_lives_to_the_end_of_the_window(self):
        value = customer_value(
            a_customer(started_on=dt.date(2024, 1, 1)),
            [],
            None,
            [],
            dt.date(2024, 12, 1),
        )
        assert value.lifetime_months == 11

    def test_a_customer_who_churned_in_their_first_month_has_one_month_not_zero(self):
        # They arrived. That is a month of life, even if it was a
        # short one. Zero would say they were never a customer.
        value = customer_value(
            a_customer(
                started_on=dt.date(2024, 1, 1),
                status=Status.CHURNED,
                churned_on=dt.date(2024, 1, 20),
            ),
            [],
            None,
            [],
            WINDOW_END,
        )
        assert value.lifetime_months == 1

    def test_a_customer_who_has_not_started_has_no_lifetime(self):
        value = customer_value(
            a_customer(started_on=dt.date(2025, 6, 1)),
            [],
            None,
            [],
            dt.date(2024, 1, 1),
        )
        assert value.lifetime_months == 0

    def test_a_churned_customer_does_not_earn_after_they_left(self):
        # Payments after the churn month are not the customer's. If
        # they count, the lifetime grows after they are gone.
        #
        # The churn month itself does count: a customer who cancels
        # effective the 1st of February paid for January, and the
        # February payment is the one they made before they left.
        value = customer_value(
            a_customer(
                started_on=dt.date(2024, 1, 1),
                status=Status.CHURNED,
                churned_on=dt.date(2024, 2, 1),
            ),
            [
                a_payment(month="2024-01"),
                a_payment(month="2024-02"),
                a_payment(month="2024-06", revenue="999"),
            ],
            None,
            [],
            WINDOW_END,
        )
        assert value.lifetime_months == 1
        assert value.margin == Decimal("240")
        assert value.revenue == Decimal("300")


class TestThePayback:
    """Payback is the month the money came back."""

    def test_the_payback_is_the_month_cumulative_margin_covers_the_cost(self):
        # $120 of margin a month against a $300 cost: month 1 is
        # $120, month 2 is $240, month 3 is $360 and covers $300.
        value = customer_value(
            a_customer(),
            [
                a_payment(month="2024-01"),
                a_payment(month="2024-02"),
                a_payment(month="2024-03"),
            ],
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("300")),
            [],
            WINDOW_END,
        )
        assert value.paid_back_in_month == 3

    def test_a_customer_who_never_pays_back_has_no_payback(self):
        # This is the difference between "never" and "a long time".
        # Reporting a big number here would be a lie: the money never
        # came back.
        value = customer_value(
            a_customer(),
            [a_payment(month="2024-01")],
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("500")),
            [],
            WINDOW_END,
        )
        assert value.paid_back_in_month is None
        assert value.payback_months is None

    def test_a_customer_with_no_acquisition_cost_pays_back_immediately(self):
        value = customer_value(
            a_customer(),
            [a_payment()],
            None,
            [],
            WINDOW_END,
        )
        assert value.paid_back_in_month == 0

    def test_the_payback_is_counted_in_payment_months_not_calendar_months(self):
        # Two payments, three calendar months apart, and the cost is
        # covered by the second. The payback is month 2, not month 4.
        value = customer_value(
            a_customer(),
            [
                a_payment(month="2024-01"),
                a_payment(month="2024-03"),
            ],
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("200")),
            [],
            WINDOW_END,
        )
        assert value.paid_back_in_month == 2


class TestTheCohort:
    """A cohort is measured together, and its parts are added up."""

    def test_the_cohort_size_is_the_number_of_customers(self):
        cohort = a_cohort([a_customer(f"c{i}") for i in range(7)])
        value = cohort_value(cohort, [], [], [], WINDOW_END, 6)
        assert value.size == 7

    def test_the_ltv_is_the_lifetime_margin_per_customer(self):
        cohort = a_cohort([a_customer(f"c{i}") for i in range(4)])
        payments = [a_payment(customer_id=f"c{i}") for i in range(4)]
        value = cohort_value(cohort, payments, [], [], WINDOW_END, 6)
        assert value.ltv == Decimal("120")

    def test_the_cac_is_the_acquisition_spend_per_customer(self):
        cohort = a_cohort([a_customer(f"c{i}") for i in range(4)])
        acquisitions = [
            AcquisitionSpend(customer_id=f"c{i}", cohort="2024-01", spend=Decimal("300"))
            for i in range(4)
        ]
        value = cohort_value(cohort, [], acquisitions, [], WINDOW_END, 6)
        assert value.cac == Decimal("300")

    def test_a_cohort_with_no_customers_has_no_ltv(self):
        value = cohort_value(a_cohort([]), [], [], [], WINDOW_END, 6)
        assert value.size == 0
        assert value.ltv == 0

    def test_the_monthly_figure_is_per_month_not_lifetime(self):
        # The whole point of splitting the two: a monthly figure
        # labelled as a lifetime one makes a cohort look twelve times
        # better than it is.
        cohort = a_cohort([a_customer("c1")])
        payments = [a_payment(customer_id="c1", month=f"2024-{m:02d}") for m in range(1, 13)]
        value = cohort_value(cohort, payments, [], [], WINDOW_END, 6)
        assert value.monthly_margin_per_customer == Decimal("120")
        assert value.ltv == Decimal("1440")

    def test_the_monthly_figure_divides_by_the_months_actually_paid_for(self):
        # A customer who churned in month 2 paid twice, so they count
        # twice, not twelve times.
        cohort = a_cohort(
            [
                a_customer(
                    "c1",
                    started_on=dt.date(2024, 1, 1),
                    status=Status.CHURNED,
                    churned_on=dt.date(2024, 3, 1),
                )
            ]
        )
        payments = [
            a_payment(customer_id="c1", month="2024-01"),
            a_payment(customer_id="c1", month="2024-02"),
        ]
        value = cohort_value(cohort, payments, [], [], WINDOW_END, 6)
        assert value.monthly_margin_per_customer == Decimal("120")

    def test_the_discount_is_counted_against_the_cohort(self):
        cohort = a_cohort([a_customer("c1")])
        discounts = [
            Discount(customer_id="c1", cohort="2024-01", amount=Decimal("120"), month="2024-01")
        ]
        value = cohort_value(cohort, [a_payment("c1")], [], discounts, WINDOW_END, 6)
        assert value.discount_per_customer == Decimal("120")
        assert value.net_ltv == Decimal("120") - Decimal("120")

    def test_the_churn_rate_is_the_share_that_left(self):
        cohort = a_cohort(
            [
                a_customer("c1"),
                a_customer("c2"),
                a_customer("c3", status=Status.CHURNED, churned_on=dt.date(2024, 3, 1)),
                a_customer("c4", status=Status.CHURNED, churned_on=dt.date(2024, 3, 1)),
            ]
        )
        value = cohort_value(cohort, [], [], [], WINDOW_END, 6)
        assert value.churn_rate == Decimal("0.5")

    def test_the_ratio_is_not_defined_when_there_was_no_acquisition_spend(self):
        cohort = a_cohort([a_customer("c1")])
        value = cohort_value(cohort, [a_payment("c1")], [], [], WINDOW_END, 6)
        assert value.ltv_to_cac is None

    def test_the_net_ratio_is_not_defined_when_there_was_no_acquisition_spend(self):
        cohort = a_cohort([a_customer("c1")])
        value = cohort_value(cohort, [a_payment("c1")], [], [], WINDOW_END, 6)
        assert value.net_ltv_to_cac is None

    def test_the_net_ltv_is_the_ltv_less_the_acquisition_and_the_discount(self):
        # The trap. A customer who earned $120 and was given a $120
        # discount and cost nothing to acquire is worth nothing, and a
        # cohort that shows only the gross figure says they are worth
        # $120.
        cohort = a_cohort([a_customer("c1")])
        discounts = [
            Discount(customer_id="c1", cohort="2024-01", amount=Decimal("120"), month="2024-01")
        ]
        value = cohort_value(cohort, [a_payment("c1")], [], discounts, WINDOW_END, 6)
        assert value.ltv == Decimal("120")
        assert value.net_ltv == Decimal("0")

    def test_the_net_ltv_is_less_than_the_ltv_when_there_was_acquisition_spend(self):
        cohort = a_cohort([a_customer("c1")])
        acquisitions = [
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("300"))
        ]
        value = cohort_value(cohort, [a_payment("c1")], acquisitions, [], WINDOW_END, 6)
        assert value.net_ltv == value.ltv - Decimal("300")

    def test_the_net_ratio_is_what_was_left_over_per_unit_of_acquisition_cost(self):
        cohort = a_cohort([a_customer("c1")])
        acquisitions = [
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("400"))
        ]
        value = cohort_value(cohort, [a_payment("c1")], acquisitions, [], WINDOW_END, 6)
        # $120 earned, $400 spent: minus $280 left, over $400 spent.
        assert value.net_ltv_to_cac == (Decimal("120") - Decimal("400")) / Decimal("400")


class TestMaturity:
    """A cohort that has not had time is not a failing cohort."""

    def test_a_young_cohort_is_not_mature(self):
        cohort = a_cohort([a_customer("c1", started_on=dt.date(2024, 10, 1))])
        value = cohort_value(cohort, [], [], [], dt.date(2025, 1, 1), 6)
        assert value.age_months == 3
        assert value.mature is False

    def test_an_old_cohort_is_mature(self):
        cohort = a_cohort([a_customer("c1", started_on=dt.date(2024, 1, 1))])
        value = cohort_value(cohort, [], [], [], dt.date(2025, 1, 1), 6)
        assert value.mature is True

    def test_an_immature_cohort_gets_no_verdict(self):
        # A verdict is a claim. Three months of data cannot support
        # one, so the verdict says it has not been judged.
        cohort = a_cohort([a_customer("c1", started_on=dt.date(2024, 10, 1))])
        value = cohort_value(cohort, [], [], [], dt.date(2025, 1, 1), 6)
        verdict = judge_acquisition(value, a_plan())
        assert verdict.verdict == "not judged yet"
        assert verdict.immature is True
        assert verdict.is_ok is False

    def test_an_immature_cohort_is_not_told_it_is_not_worth_it(self):
        cohort = a_cohort([a_customer("c1", started_on=dt.date(2024, 10, 1))])
        value = cohort_value(cohort, [], [], [], dt.date(2025, 1, 1), 6)
        verdict = judge_acquisition(value, a_plan(min_ltv="999999"))
        assert verdict.verdict != "not worth it"

    def test_an_immature_cohort_is_not_compared(self):
        old = cohort_value(
            a_cohort([a_customer("c1", started_on=dt.date(2024, 1, 1))], "2024-01"),
            [],
            [],
            [],
            dt.date(2025, 1, 1),
            6,
        )
        young = cohort_value(
            a_cohort([a_customer("c2", started_on=dt.date(2024, 11, 1))], "2024-11"),
            [],
            [],
            [],
            dt.date(2025, 1, 1),
            6,
        )
        assert compare_cohorts([old, young]) == []


class TestTheVerdict:
    """The verdict is the weakest test, not the average."""

    def test_a_cohort_that_clears_everything_is_worth_it(self):
        cohort = a_cohort([a_customer("c1")])
        payments = [a_payment("c1", month=f"2024-{m:02d}") for m in range(1, 13)]
        acquisitions = [
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("300"))
        ]
        value = cohort_value(cohort, payments, acquisitions, [], WINDOW_END, 6)
        verdict = judge_acquisition(value, a_plan())
        assert verdict.verdict == "worth it"
        assert verdict.is_ok is True

    def test_a_cohort_under_the_floor_is_not_worth_it(self):
        cohort = a_cohort([a_customer("c1")])
        payments = [a_payment("c1", month=f"2024-{m:02d}") for m in range(1, 13)]
        acquisitions = [
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("300"))
        ]
        value = cohort_value(cohort, payments, acquisitions, [], WINDOW_END, 6)
        verdict = judge_acquisition(value, a_plan(min_ltv="99999"))
        assert verdict.verdict == "not worth it"

    def test_the_floor_is_judged_on_what_the_customer_worth_not_what_they_earned(self):
        # The trap. This cohort earns $1,440 a customer, which is well
        # over a $1,000 floor, and it is still not worth it: the
        # acquisition cost and the discount took $1,260 of it, so each
        # customer was worth $180. Judging the floor on the gross
        # figure says "worth it" about a cohort that lost money on
        # every customer it bought.
        cohort = a_cohort([a_customer("c1")])
        payments = [a_payment("c1", month=f"2024-{m:02d}") for m in range(1, 13)]
        acquisitions = [
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("900"))
        ]
        discounts = [
            Discount(customer_id="c1", cohort="2024-01", amount=Decimal("360"), month="2024-01")
        ]
        value = cohort_value(cohort, payments, acquisitions, discounts, WINDOW_END, 6)

        assert value.ltv == Decimal("1440")
        assert value.net_ltv == Decimal("180")

        verdict = judge_acquisition(value, a_plan(min_ltv="1000"))
        assert verdict.verdict == "not worth it"
        assert any("under the" in r for r in verdict.reasons)

    def test_the_reason_names_the_net_figure_not_the_gross_one(self):
        # A reason that quotes the gross figure while the verdict was
        # reached on the net one is a reason that says something else
        # from what happened.
        cohort = a_cohort([a_customer("c1")])
        payments = [a_payment("c1", month=f"2024-{m:02d}") for m in range(1, 13)]
        acquisitions = [
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("900"))
        ]
        discounts = [
            Discount(customer_id="c1", cohort="2024-01", amount=Decimal("360"), month="2024-01")
        ]
        value = cohort_value(cohort, payments, acquisitions, discounts, WINDOW_END, 6)
        verdict = judge_acquisition(value, a_plan(min_ltv="1000"))

        assert any("180.00" in r for r in verdict.reasons)
        assert not any("1440.00" in r for r in verdict.reasons)

    def test_a_cohort_that_clears_the_floor_on_the_net_figure_is_worth_it(self):
        # The other side of it: a cohort whose margin is not much
        # bigger than its floor can still be worth it, because the
        # net figure clears it. Judging on the gross figure would
        # pass this one for the wrong reason.
        cohort = a_cohort([a_customer("c1")])
        payments = [a_payment("c1", month=f"2024-{m:02d}") for m in range(1, 13)]
        acquisitions = [
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("400"))
        ]
        value = cohort_value(cohort, payments, acquisitions, [], WINDOW_END, 6)

        assert value.net_ltv == Decimal("1040")
        verdict = judge_acquisition(value, a_plan(min_ltv="1000"))
        assert verdict.verdict == "worth it"

    def test_a_cohort_over_the_cac_ceiling_is_not_worth_it(self):
        cohort = a_cohort([a_customer("c1")])
        payments = [a_payment("c1", month=f"2024-{m:02d}") for m in range(1, 13)]
        acquisitions = [
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("9999"))
        ]
        value = cohort_value(cohort, payments, acquisitions, [], WINDOW_END, 6)
        verdict = judge_acquisition(value, a_plan())
        assert verdict.verdict == "not worth it"

    def test_a_cohort_that_never_pays_back_is_not_worth_it(self):
        cohort = a_cohort([a_customer("c1")])
        payments = [a_payment("c1", month="2024-01")]
        acquisitions = [
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("500"))
        ]
        value = cohort_value(cohort, payments, acquisitions, [], WINDOW_END, 6)
        verdict = judge_acquisition(value, a_plan())
        assert verdict.verdict == "not worth it"
        assert any("never paid back" in r for r in verdict.reasons)

    def test_a_cohort_that_never_pays_back_is_not_worth_it_even_when_it_clears_the_other_tests(self):
        # This one is here to isolate the rule. The cohort stays under
        # the ceiling and clears the floor, so the only thing wrong
        # with it is that the money never came back. If the test
        # above ever passes for the wrong reason, this one still says
        # the right thing.
        #
        # The floor has to be below the *net* figure for this to
        # isolate anything. A customer who never pays back earned less
        # than they cost, so they are worth a negative amount, and any
        # positive floor catches them before the payback rule is even
        # reached. Setting the floor below that negative number is
        # what lets the payback rule be the only thing that fires.
        cohort = a_cohort(
            [
                a_customer(
                    "c1",
                    started_on=dt.date(2024, 1, 1),
                    status=Status.CHURNED,
                    churned_on=dt.date(2024, 2, 1),
                )
            ]
        )
        payments = [a_payment("c1", month="2024-01")]
        acquisitions = [
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("400"))
        ]
        value = cohort_value(cohort, payments, acquisitions, [], WINDOW_END, 6)
        # Clears the ceiling exactly, and clears a floor that sits
        # below what the customer is worth once they are paid for.
        assert value.cac == Decimal("400")
        assert value.ltv == Decimal("120")
        assert value.net_ltv == Decimal("-280")
        verdict = judge_acquisition(value, a_plan(min_ltv="-300"))
        assert verdict.verdict == "not worth it"
        assert any("never paid back" in r for r in verdict.reasons)
        assert not any("over the" in r for r in verdict.reasons)
        assert not any("under the" in r for r in verdict.reasons)

    def test_a_mixed_cohort_that_returns_less_than_it_cost_is_not_worth_it(self):
        # One customer pays back and one does not. The cohort has a
        # payback month — the average of the ones that did — and still
        # returns less than it cost overall. Both facts are true and
        # the verdict has to be not worth it.
        cohort = a_cohort(
            [
                a_customer("good", started_on=dt.date(2024, 1, 1)),
                a_customer(
                    "bad",
                    started_on=dt.date(2024, 1, 1),
                    status=Status.CHURNED,
                    churned_on=dt.date(2024, 2, 1),
                ),
            ]
        )
        payments = [
            a_payment("good", month=f"2024-{m:02d}") for m in range(1, 13)
        ] + [a_payment("bad", month="2024-01")]
        acquisitions = [
            AcquisitionSpend(customer_id="good", cohort="2024-01", spend=Decimal("1400")),
            AcquisitionSpend(customer_id="bad", cohort="2024-01", spend=Decimal("1400")),
        ]
        value = cohort_value(cohort, payments, acquisitions, [], WINDOW_END, 6)
        # The cohort has a payback month and still returns less than
        # it cost. This is the only case where the two can disagree.
        assert value.payback_months is not None
        assert value.ltv_to_cac < 1
        verdict = judge_acquisition(value, a_plan(min_ltv="100", max_cac="5000"))
        assert verdict.verdict == "not worth it"
        assert any("returned" in r for r in verdict.reasons)

    def test_a_discounted_cohort_is_judged_on_the_net_ratio_not_the_gross_one(self):
        # The fixture has to make the gross and the net ratio disagree,
        # or it isolates nothing. A customer who earned $1,440, cost
        # $300 to acquire and was given a $1,200 discount returns 4.80
        # times the acquisition cost on the gross figure and minus 0.20
        # on the net one. Judged on the gross ratio the cohort looks
        # like a 4.8x return and clears a floor it never cleared.
        cohort = a_cohort([a_customer("c1")])
        payments = [a_payment("c1", month=f"2024-{m:02d}") for m in range(1, 13)]
        acquisitions = [
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("300"))
        ]
        discounts = [
            Discount(customer_id="c1", cohort="2024-01", amount=Decimal("1200"), month="2024-01")
        ]
        value = cohort_value(cohort, payments, acquisitions, discounts, WINDOW_END, 6)
        # The two ratios must point in opposite directions, or this
        # test cannot tell which one was used.
        assert value.ltv_to_cac > 1
        assert value.net_ltv_to_cac < 1
        # The floor sits below the net figure so the floor rule does
        # not fire, and the payback limit is loose so the payback rule
        # does not fire. The ratio is the only thing left.
        verdict = judge_acquisition(value, a_plan(min_ltv="-100", max_cac="400", max_payback_months=6))
        assert verdict.verdict == "not worth it"
        assert any("returned" in r for r in verdict.reasons)

    def test_a_cohort_that_returns_nothing_is_not_worth_it(self):
        # The ratio rule fires on anything under 1, including a cohort
        # that came back with nothing at all. A rule that only caught
        # the negative case would let a cohort that broke even be
        # called worth it.
        cohort = a_cohort([a_customer("c1")])
        payments = [a_payment("c1", month=f"2024-{m:02d}") for m in range(1, 13)]
        acquisitions = [
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("1440"))
        ]
        value = cohort_value(cohort, payments, acquisitions, [], WINDOW_END, 6)
        # Exactly 1.00 times: the gross ratio clears, the net does not.
        assert value.ltv_to_cac == 1
        assert value.net_ltv_to_cac == 0
        verdict = judge_acquisition(value, a_plan(min_ltv="-100", max_cac="400", max_payback_months=6))
        assert verdict.verdict == "not worth it"
        assert any("returned" in r for r in verdict.reasons)

    def test_a_slow_payback_is_not_worth_it(self):
        cohort = a_cohort([a_customer("c1")])
        payments = [a_payment("c1", month=f"2024-{m:02d}") for m in range(1, 13)]
        acquisitions = [
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("1400"))
        ]
        value = cohort_value(cohort, payments, acquisitions, [], WINDOW_END, 6)
        verdict = judge_acquisition(value, a_plan())
        assert verdict.verdict == "not worth it"
        assert any("payback took" in r for r in verdict.reasons)

    def test_the_reasons_say_which_test_failed(self):
        cohort = a_cohort([a_customer("c1")])
        payments = [a_payment("c1", month="2024-01")]
        acquisitions = [
            AcquisitionSpend(customer_id="c1", cohort="2024-01", spend=Decimal("500"))
        ]
        value = cohort_value(cohort, payments, acquisitions, [], WINDOW_END, 6)
        verdict = judge_acquisition(value, a_plan())
        assert verdict.reasons
        assert all(isinstance(r, str) and r for r in verdict.reasons)

    def test_a_cohort_with_no_customers_is_not_judged_on_its_numbers(self):
        value = a_value(size=0, customers=[])
        verdict = judge_acquisition(value, a_plan())
        assert verdict.verdict == "no customers"

    def test_a_plan_no_cohort_can_meet_is_reported_as_a_plan_problem(self):
        # If every cohort fails the floor, the floor is wrong. Saying
        # "not worth it" about each of them sends someone to cut spend
        # when the answer is to fix the target.
        cohort = a_cohort([a_customer("c1")])
        payments = [a_payment("c1", month=f"2024-{m:02d}") for m in range(1, 13)]
        value = cohort_value(cohort, payments, [], [], WINDOW_END, 6)
        verdict = judge_acquisition(value, a_plan(min_ltv="99999"), [value])
        assert verdict.plan_is_unreachable is True

    def test_a_plan_one_cohort_can_meet_is_not_a_plan_problem(self):
        good = cohort_value(
            a_cohort([a_customer("c1", started_on=dt.date(2024, 1, 1))], "2024-01"),
            [a_payment("c1", month=f"2024-{m:02d}") for m in range(1, 13)],
            [],
            [],
            WINDOW_END,
            6,
        )
        bad = cohort_value(
            a_cohort([a_customer("c2", started_on=dt.date(2024, 2, 1))], "2024-02"),
            [a_payment("c2", month=f"2024-{m:02d}", revenue="10") for m in range(2, 13)],
            [],
            [],
            WINDOW_END,
            6,
        )
        verdict = judge_acquisition(bad, a_plan(min_ltv="1000"), [good, bad])
        assert verdict.plan_is_unreachable is False


class TestTheComparison:
    """Cohorts are compared in the order they arrived."""

    def _mature(self, name: str, ltv: str, churned: int = 0, size: int = 4) -> Cohort:
        customers = []
        for index in range(size):
            is_churned = index < churned
            customers.append(
                a_customer(
                    f"{name}-{index}",
                    cohort=name,
                    started_on=dt.date(2024, 1, 1),
                    status=Status.CHURNED if is_churned else Status.ACTIVE,
                    churned_on=dt.date(2024, 6, 1) if is_churned else None,
                )
            )
        return cohort_value(
            a_cohort(customers, name),
            [a_payment(f"{name}-{index}", revenue=ltv) for index in range(size)],
            [],
            [],
            dt.date(2025, 1, 1),
            6,
        )

    def test_the_comparison_runs_from_the_earliest_to_the_latest_cohort(self):
        first = self._mature("2024-01", "150")
        last = self._mature("2024-09", "80")
        lines = compare_cohorts([first, last])
        assert lines
        assert "2024-01" in lines[0]
        assert "2024-09" in lines[0]

    def test_the_comparison_does_not_run_backwards(self):
        # The first cohort has the higher number, so the value went
        # DOWN. Comparing by how long each cohort has been running
        # instead of by when it arrived says the opposite.
        first = self._mature("2024-01", "150")
        last = self._mature("2024-09", "80")
        lines = compare_cohorts([first, last])
        assert "went down" in lines[0]
        assert "from 2024-01 to 2024-09" in lines[0]

    def test_the_comparison_is_in_cohort_order_not_argument_order(self):
        first = self._mature("2024-01", "150")
        last = self._mature("2024-09", "80")
        lines = compare_cohorts([last, first])
        assert "from 2024-01 to 2024-09" in lines[0]

    def test_a_rising_churn_is_reported(self):
        first = self._mature("2024-01", "150", churned=0)
        last = self._mature("2024-09", "80", churned=3)
        lines = compare_cohorts([first, last])
        assert any("churn went up" in line for line in lines)

    def test_one_cohort_is_not_compared_with_itself(self):
        only = self._mature("2024-01", "150")
        assert compare_cohorts([only]) == []


class TestThePlan:
    """A plan with impossible numbers is a broken plan."""

    def test_a_zero_cac_ceiling_is_rejected(self):
        with pytest.raises(ValueError):
            Plan(max_cac=Decimal("0"), max_payback_months=6, min_ltv=Decimal("100"))

    def test_a_zero_payback_limit_is_rejected(self):
        with pytest.raises(ValueError):
            Plan(max_cac=Decimal("100"), max_payback_months=0, min_ltv=Decimal("100"))
