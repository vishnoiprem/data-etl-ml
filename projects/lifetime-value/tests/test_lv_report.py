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

    def test_the_net_ltv_is_shown_beside_the_gross_one(self):
        # A table that shows only the gross figure says a cohort that
        # lost money on every customer is worth $414. The net figure
        # has to be on the page next to it.
        #
        # The heading has to carry the label, not just the footnote
        # under the table. Checking that "net ltv" appears *anywhere*
        # is not enough: the footnote names it too, so the column
        # could be gone and the test would still pass.
        out = render_cohort_table([a_healthy_value()])
        header = next(line for line in out.splitlines() if "cohort" in line and "size" in line)
        assert "net ltv" in header

    def test_the_net_ltv_column_carries_the_net_number(self):
        # The column has to carry the number, not just the heading.
        # The healthy cohort earns $1,440 and cost $300 to acquire, so
        # the gross column reads $1,440 and the net column reads
        # $1,140. A fixture where the two figures are equal cannot
        # tell the columns apart.
        out = render_cohort_table([a_healthy_value()])
        row = next(line for line in out.splitlines() if line.strip().startswith("2024-01"))
        columns = self._columns(row)
        assert columns["ltv"] == "$1,440.00"
        assert columns["net ltv"] == "$1,140.00"

    def _columns(self, row: str) -> dict[str, str]:
        """The cells of a table row, read by the header's own widths.

        Splitting on whitespace would break on the column names, and
        counting characters by hand would break the moment a width
        changed. The header says where each column is, so the header
        is what says where each number is.
        """
        header = self._header()
        widths = self._widths(header)
        cells: dict[str, str] = {}
        for name, start, width in widths:
            cells[name] = row[start : start + width].strip()
        return cells

    def _header(self) -> str:
        out = render_cohort_table([a_healthy_value()])
        return next(line for line in out.splitlines() if "cohort" in line and "size" in line)

    def _widths(self, header: str) -> list[tuple[str, int, int]]:
        """Where each column sits, taken from the header itself.

        The column names are known — they are the ones the table is
        supposed to have — so each one is located by searching for it
        rather than by splitting on spaces, which would break on a
        name that has a space in it.
        """
        names = [
            "cohort",
            "size",
            "mrr",
            "cost/mo",
            "margin/mo",
            "cac",
            "ltv",
            "net ltv",
            "ltv/cac",
            "payback",
        ]
        starts: list[tuple[str, int]] = []
        for name in names:
            index = header.find(name)
            assert index >= 0, f"the header has no {name} column: {header!r}"
            starts.append((name, index))
        widths: list[tuple[str, int, int]] = []
        for position, (name, start) in enumerate(starts):
            if position + 1 < len(starts):
                width = starts[position + 1][1] - start
            else:
                width = len(header) - start
            widths.append((name, start, width))
        return widths

    def test_the_net_ltv_is_less_than_the_ltv_for_a_discounted_cohort(self):
        cohort = Cohort(name="2024-07")
        cohort.customers.append(
            Customer(
                customer_id="c1",
                cohort="2024-07",
                started_on=dt.date(2024, 7, 1),
                status=Status.ACTIVE,
            )
        )
        payments = [
            Payment(
                customer_id="c1",
                month="2024-07",
                revenue=Decimal("120"),
                cost_to_serve=Decimal("0"),
            )
        ]
        discounts = [
            Discount(customer_id="c1", cohort="2024-07", amount=Decimal("50"), month="2024-07")
        ]
        value = cohort_value(cohort, payments, [], discounts, WINDOW_END, 6)
        out = render_cohort_table([value])
        row = next(line for line in out.splitlines() if line.strip().startswith("2024-07"))
        columns = self._columns(row)
        assert columns["ltv"] == "$120.00"
        assert columns["net ltv"] == "$70.00"

    def test_the_net_ltv_is_explained_on_the_table(self):
        # The column has to say what it is, because "net ltv" beside
        # "ltv" reads as two labels for one number until someone
        # looks it up.
        out = render_cohort_table([a_healthy_value()])
        assert "net ltv is ltv less the acquisition cost and the discount" in out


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

    def test_the_verdict_shows_the_net_ltv_and_the_net_ratio(self):
        # The verdict page has to carry the figure the verdict was
        # reached on. A page that shows the gross ltv and says "not
        # worth it" leaves the reader with a number that does not
        # explain the verdict.
        #
        # The fixture has to make the gross and the net figures
        # different, or the test cannot tell which line carries which.
        # The healthy cohort earns $1,440 and cost $300 to acquire, so
        # the two lines read $1,440 and $1,140.
        out = render_verdict(judge_acquisition(a_healthy_value(), a_plan()))
        assert "net ltv" in out
        assert "net/cac" in out
        net_line = next(line for line in out.splitlines() if "net ltv" in line)
        assert "$1,140.00" in net_line
        assert "$1,440.00" not in net_line
        gross_line = next(
            line
            for line in out.splitlines()
            if "ltv" in line and "net ltv" not in line and "net/cac" not in line
        )
        assert "$1,440.00" in gross_line

    def test_the_verdict_shows_the_net_ratio_as_a_number(self):
        # The net ratio of the healthy cohort is $1,140 over $300, or
        # 3.80x — a number, not a dash. A dash here would mean the
        # verdict page was showing the gross ratio twice.
        out = render_verdict(judge_acquisition(a_healthy_value(), a_plan()))
        net_ratio_line = next(line for line in out.splitlines() if "net/cac" in line)
        assert "3.80x" in net_ratio_line

    def test_the_verdict_shows_a_negative_net_ltv(self):
        cohort = Cohort(name="2024-07")
        cohort.customers.append(
            Customer(
                customer_id="c1",
                cohort="2024-07",
                started_on=dt.date(2024, 7, 1),
                status=Status.ACTIVE,
            )
        )
        value = cohort_value(
            cohort,
            [Payment("c1", "2024-07", Decimal("120"), Decimal("0"))],
            [AcquisitionSpend("c1", "2024-07", Decimal("300"))],
            [Discount("c1", "2024-07", Decimal("50"), "2024-07")],
            WINDOW_END,
            6,
        )
        out = render_verdict(judge_acquisition(value, a_plan()))
        assert "-$230.00" in out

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
