"""
engine.py -- work out what a customer is worth, and say whether the
money spent getting them was justified.

The arithmetic is simple. The judgement is not, and the judgement is
where the mistakes live. Six of them are handled here, explicitly,
because each of them produces a number that looks right and means
something else.

**One. Revenue is not profit.** A customer paying $120 a month who
costs $100 to serve made $20. Lifetime value is built from margin,
not revenue, or the number says a bad customer is a good one.

**Two. A churned customer's lifetime stops when they churned.** Their
history is real, but their future is not. Lifetime is measured to the
churn, or to the end of the window for a customer still active.

**Three. A cohort that has not matured is not a bad cohort.** A cohort
three months old has had three months to earn. Comparing its lifetime
value to a cohort that has had eighteen is comparing two different
questions. Cohorts are compared only when they have had the same time
to earn, and the ones that have not are reported as *immature* rather
than as failures. An immature cohort gets **no verdict at all**: a
verdict on three months of data is a claim the data cannot support.

**Four. Discounts and acquisition spend are subtracted.** A cohort that
looks good on gross margin can be a loss once the discount that
acquired it and the spend that acquired it are counted.

**Five. Payback is counted in months, and a customer who never pays
back has no payback.** If the cost is never recovered, the answer is
"never", not a large number of months. And the month it is paid back
is the month the *cumulative margin* first covers the cost — not the
month the customer churned, and not a flat guess.

**Six. A plan that no cohort can meet is a plan problem, not a cohort
problem.** If every cohort fails the lifetime floor, then the floor
is wrong, and saying "not worth it" about each of them sends someone
to cut acquisition spend when the real answer is to fix the target.

Everything returned carries the numbers it was built from, so the
verdict can be checked rather than trusted.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from decimal import Decimal

from .model import (
    AcquisitionSpend,
    Cohort,
    Customer,
    Discount,
    Payment,
    Plan,
    Status,
)

#: The number of months a year has.
MONTHS_PER_YEAR = 12


@dataclass(frozen=True)
class CustomerValue:
    """What one customer is worth, and why."""

    customer_id: str
    cohort: str
    #: Months of payment the customer actually made. For an active
    #: customer this is the window length; for a churned one it is
    #: the months up to the churn.
    lifetime_months: int
    #: Total margin across the customer's lifetime.
    margin: Decimal
    #: What acquiring and discounting the customer cost.
    acquisition_cost: Decimal
    discount_cost: Decimal
    #: What the customer paid before costs. Kept so the margin can be
    #: checked against the revenue.
    revenue: Decimal
    cost_to_serve: Decimal
    status: Status
    #: The month the customer churned, if they have.
    churned_on: dt.date | None = None
    #: The month cumulative margin first covered the acquisition cost.
    #: None when it never did.
    paid_back_in_month: int | None = None

    @property
    def net(self) -> Decimal:
        """What the customer is worth after everything that cost money."""
        return self.margin - self.acquisition_cost - self.discount_cost

    @property
    def payback_months(self) -> int | None:
        """The month the acquisition cost was paid back, or None.

        None means it was never paid back. That is a different fact
        from a long payback, and the caller must be able to tell them
        apart: one is a number, the other is an absence.
        """
        return self.paid_back_in_month

    @property
    def payback_ratio(self) -> Decimal | None:
        """How many times the acquisition cost the customer paid back.

        None when there was no acquisition spend, because a ratio with
        no denominator is not a number.
        """
        if self.acquisition_cost <= 0:
            return None
        return self.margin / self.acquisition_cost


@dataclass
class CohortValue:
    """What one cohort is worth.

    The monthly figures and the lifetime figures are both here, and
    they are different quantities. Monthly margin is what a customer
    pays per month. Lifetime value is what they paid over their whole
    life, minus what they cost. Mixing them in one column produces a
    number that is neither.
    """

    name: str
    size: int
    customers: list[CustomerValue] = field(default_factory=list)
    #: The average lifetime in months. Zero for a cohort with no
    #: customers.
    average_lifetime_months: Decimal = Decimal("0")
    #: Average margin per customer per month.
    monthly_margin_per_customer: Decimal = Decimal("0")
    #: Average revenue per customer per month.
    monthly_revenue_per_customer: Decimal = Decimal("0")
    #: Average cost to serve per customer per month.
    monthly_cost_per_customer: Decimal = Decimal("0")
    #: Average acquisition cost per customer.
    cac: Decimal = Decimal("0")
    #: The average month the acquisition cost was paid back, over the
    #: customers who did pay back. None when none of them did.
    payback_months: Decimal | None = None
    #: How many months of data this cohort has had. A cohort younger
    #: than the comparison window is immature.
    age_months: int = 0
    #: Whether the cohort is old enough to compare against others.
    mature: bool = True
    discount_per_customer: Decimal = Decimal("0")
    #: How many of the cohort's customers have churned.
    churned: int = 0

    @property
    def ltv(self) -> Decimal:
        """Lifetime value per customer: margin, not revenue.

        This is what a customer *earned*. It is margin per customer
        because margin is what pays for the acquisition, and it is
        the number the marketing team quotes.

        It is not what the customer was *worth*, because nothing here
        has subtracted what it cost to acquire them or to discount
        them. That is `net_ltv`, and it is the number the plan is
        checked against.
        """
        if self.size == 0:
            return Decimal("0")
        return sum((c.margin for c in self.customers), Decimal("0")) / Decimal(self.size)

    @property
    def net_ltv(self) -> Decimal:
        """What a customer was worth after everything that cost money.

        This is the number that says whether the customer was worth
        what it cost to get them. The plain `ltv` is what they
        earned; this is what was left over once the acquisition spend
        and the discount that acquired them are paid for.

        It is the number the verdict is judged on, because the plan
        asks what a customer must be *worth*, and a customer who
        earned $414 and cost $620 was worth minus $206.
        """
        if self.size == 0:
            return Decimal("0")
        total = sum((c.net for c in self.customers), Decimal("0"))
        return total / Decimal(self.size)

    @property
    def net_ltv_to_cac(self) -> Decimal | None:
        """How many times the acquisition cost the cohort paid back.

        This is the *net* return multiple: what was left after the
        acquisition spend and the discount, divided by the
        acquisition spend. The gross ratio -- margin over acquisition
        cost -- is the other number, and it is the one that flatters a
        cohort bought with a discount: the margin it earned is
        counted, and the discount that bought it is not.

        None when there was no acquisition spend, because a ratio with
        no denominator is not a number.
        """
        if self.cac <= 0:
            return None
        return self.net_ltv / self.cac

    @property
    def ltv_to_cac(self) -> Decimal | None:
        """How many times the acquisition cost the cohort paid back.

        None when there was no acquisition spend, because a ratio with
        no denominator is not a number.
        """
        if self.cac <= 0:
            return None
        return self.ltv / self.cac

    @property
    def churn_rate(self) -> Decimal:
        """The share of the cohort that has churned."""
        if self.size == 0:
            return Decimal("0")
        return Decimal(self.churned) / Decimal(self.size)


@dataclass
class AcquisitionVerdict:
    """Whether the money spent acquiring customers was justified."""

    cohort: str
    ltv: Decimal
    cac: Decimal
    ltv_to_cac: Decimal | None
    payback_months: Decimal | None
    verdict: str
    #: The reasons, in the order they matter.
    reasons: list[str] = field(default_factory=list)
    #: True when the cohort had too little time to earn a fair verdict.
    immature: bool = False
    #: True when no cohort can meet the plan, so the plan is the
    #: problem rather than the cohort.
    plan_is_unreachable: bool = False
    #: What the customer was worth after the acquisition spend and the
    #: discount. This is the figure the floor is judged against.
    net_ltv: Decimal = Decimal("0")
    #: The net return multiple: what was left over, per unit of
    #: acquisition spend.
    net_ltv_to_cac: Decimal | None = None

    @property
    def is_ok(self) -> bool:
        return self.verdict == "worth it"


def _months_between(start: dt.date, end: dt.date) -> int:
    """Whole months from `start` to `end`, never negative."""
    if end < start:
        return 0
    return (end.year - start.year) * MONTHS_PER_YEAR + (end.month - start.month)


def _payback_month(payments: list[Payment], acquisition_cost: Decimal) -> int | None:
    """The month cumulative margin first covered the acquisition cost.

    The months are counted from the first month the customer paid for.
    Month 1 is their first month of payment, month 2 their second, and
    so on — so a customer who paid back on their third payment has a
    payback of 3 months, which is the number a finance team means.

    A customer with no acquisition cost has a payback of 0: they cost
    nothing, so there was nothing to pay back.
    """
    if acquisition_cost <= 0:
        return 0

    by_month: dict[str, Decimal] = {}
    for payment in payments:
        by_month[payment.month] = by_month.get(payment.month, Decimal("0")) + payment.margin

    running = Decimal("0")
    for index, month in enumerate(sorted(by_month), start=1):
        running += by_month[month]
        if running >= acquisition_cost:
            return index
    return None


def customer_value(
    customer: Customer,
    payments: list[Payment],
    acquisition: AcquisitionSpend | None,
    discounts: list[Discount],
    window_end: dt.date,
) -> CustomerValue:
    """Work out what one customer is worth.

    The lifetime is the number of months the customer was actually
    paying for: from their start month to the month they churned, or
    to the end of the window if they have not.

    Payments after the churn month are dropped. They are not the
    customer's revenue — a payment after they left is either a data
    error or a refund, and counting it says a customer who left in
    January went on paying all year.
    """
    own = [p for p in payments if p.customer_id == customer.customer_id]

    # The last month the customer was paying for. A churned customer
    # stops there; an active one runs to the end of the window.
    if customer.is_churned and customer.churned_on is not None:
        last_month = customer.churned_on
        churn_month = last_month.strftime("%Y-%m")
        own = [p for p in own if p.month <= churn_month]
    else:
        last_month = window_end

    revenue = sum((p.revenue for p in own), Decimal("0"))
    cost_to_serve = sum((p.cost_to_serve for p in own), Decimal("0"))
    margin = revenue - cost_to_serve

    lifetime_months = _months_between(customer.started_on, last_month)
    if customer.is_churned:
        # A churn in the customer's first month means one month of
        # life, not zero: they arrived, and that is the whole of it.
        lifetime_months = max(lifetime_months, 1)

    acquisition_cost = acquisition.spend if acquisition else Decimal("0")
    discount_cost = sum(
        (d.amount for d in discounts if d.customer_id == customer.customer_id),
        Decimal("0"),
    )

    return CustomerValue(
        customer_id=customer.customer_id,
        cohort=customer.cohort,
        lifetime_months=lifetime_months,
        margin=margin,
        acquisition_cost=acquisition_cost,
        discount_cost=discount_cost,
        revenue=revenue,
        cost_to_serve=cost_to_serve,
        status=customer.status,
        churned_on=customer.churned_on,
        paid_back_in_month=_payback_month(own, acquisition_cost),
    )


def cohort_value(
    cohort: Cohort,
    payments: list[Payment],
    acquisitions: list[AcquisitionSpend],
    discounts: list[Discount],
    window_end: dt.date,
    comparison_months: int,
) -> CohortValue:
    """Work out what one cohort is worth.

    A cohort younger than `comparison_months` is marked immature. It
    is still measured — the numbers are real, they are just early —
    but it is not compared against a cohort that has had longer.
    """
    values: list[CustomerValue] = []
    for customer in cohort.customers:
        acquisition = next(
            (a for a in acquisitions if a.customer_id == customer.customer_id),
            None,
        )
        own_discounts = [d for d in discounts if d.customer_id == customer.customer_id]
        values.append(
            customer_value(customer, payments, acquisition, own_discounts, window_end)
        )

    size = len(values)
    if size == 0:
        return CohortValue(name=cohort.name, size=0, mature=True)

    revenue_total = sum((v.revenue for v in values), Decimal("0"))
    cost_total = sum((v.cost_to_serve for v in values), Decimal("0"))
    acquisition_total = sum((v.acquisition_cost for v in values), Decimal("0"))
    discount_total = sum((v.discount_cost for v in values), Decimal("0"))
    lifetime_total = sum(v.lifetime_months for v in values)

    paybacks = [
        Decimal(v.paid_back_in_month)
        for v in values
        if v.paid_back_in_month is not None and v.acquisition_cost > 0
    ]

    age_months = _months_between(
        min(c.started_on for c in cohort.customers),
        window_end,
    )

    # The monthly figures are per customer per month, so they are
    # divided by the months each customer was actually paying for,
    # not by the window length. A customer who churned in month two
    # did not dilute the average for the other twelve.
    paying_months = sum(v.lifetime_months for v in values)

    value = CohortValue(
        name=cohort.name,
        size=size,
        customers=values,
        average_lifetime_months=Decimal(lifetime_total) / Decimal(size),
        cac=acquisition_total / Decimal(size),
        payback_months=(sum(paybacks, Decimal("0")) / Decimal(len(paybacks))) if paybacks else None,
        age_months=age_months,
        mature=age_months >= comparison_months,
        discount_per_customer=discount_total / Decimal(size),
        churned=sum(1 for v in values if v.status is Status.CHURNED),
    )

    if paying_months > 0:
        value.monthly_revenue_per_customer = revenue_total / Decimal(paying_months)
        value.monthly_cost_per_customer = cost_total / Decimal(paying_months)
        value.monthly_margin_per_customer = (revenue_total - cost_total) / Decimal(paying_months)

    return value


def judge_acquisition(
    cohort: CohortValue,
    plan: Plan,
    all_cohorts: list[CohortValue] | None = None,
) -> AcquisitionVerdict:
    """Decide whether the acquisition spend was justified.

    The verdict is the weakest test, not the average of them. A
    cohort that clears the lifetime target but never pays back is
    still a cohort that ties up cash, and a cohort that pays back in
    three months but is worth less than the target is not a business.

    The floor is judged against the **net** lifetime value: what a
    customer was worth once the acquisition spend and the discount
    that acquired them are paid for. The gross figure is what they
    earned, and a customer who earned $414 and cost $620 was worth
    minus $206 -- judging the floor on the gross figure lets a
    cohort that lost money on every customer pass a floor it never
    cleared.
    """
    reasons: list[str] = []
    verdict = "worth it"

    ltv = cohort.ltv
    net_ltv = cohort.net_ltv
    cac = cohort.cac
    ratio = cohort.ltv_to_cac
    net_ratio = cohort.net_ltv_to_cac
    payback = cohort.payback_months

    if cohort.size == 0:
        return AcquisitionVerdict(
            cohort=cohort.name,
            ltv=ltv,
            cac=cac,
            ltv_to_cac=ratio,
            payback_months=payback,
            verdict="no customers",
            reasons=["this cohort has no customers"],
            net_ltv=net_ltv,
            net_ltv_to_cac=net_ratio,
        )

    # An immature cohort has not had the chance to earn. It gets no
    # verdict, because a verdict is a claim and three months of data
    # cannot support one.
    if not cohort.mature:
        return AcquisitionVerdict(
            cohort=cohort.name,
            ltv=ltv,
            cac=cac,
            ltv_to_cac=ratio,
            payback_months=payback,
            verdict="not judged yet",
            reasons=[
                f"this cohort has {cohort.age_months} months of data, "
                "which is not enough to judge it",
            ],
            immature=True,
            net_ltv=net_ltv,
            net_ltv_to_cac=net_ratio,
        )

    if net_ltv < plan.min_ltv:
        verdict = "not worth it"
        reasons.append(
            f"a customer is worth {net_ltv:.2f} after what it cost to get "
            f"them, which is under the {plan.min_ltv:.2f} floor"
        )

    if cac > plan.max_cac:
        verdict = "not worth it"
        reasons.append(
            f"acquisition cost {cac:.2f} is over the {plan.max_cac:.2f} ceiling"
        )

    if payback is None and cac > 0:
        verdict = "not worth it"
        reasons.append("the acquisition cost was never paid back")
    elif payback is not None and payback > plan.max_payback_months:
        verdict = "not worth it"
        reasons.append(
            f"payback took {payback:.1f} months, over the "
            f"{plan.max_payback_months} month limit"
        )

    if net_ratio is not None and net_ratio < 1:
        verdict = "not worth it"
        reasons.append(
            f"the cohort returned {net_ratio:.2f} times its acquisition cost, "
            "after the discount that bought it"
        )

    if not reasons:
        reasons.append(
            f"a customer is worth {net_ltv:.2f} after what it cost to get "
            f"them, which clears the {plan.min_ltv:.2f} floor"
        )

    # If no cohort in the set clears the lifetime floor, then the
    # floor is the problem. Saying "not worth it" about every cohort
    # sends someone to cut spend when the real answer is to fix the
    # target or fix the product.
    unreachable = False
    if all_cohorts:
        others = [c for c in all_cohorts if c.mature and c.size > 0]
        if others and all(c.net_ltv < plan.min_ltv for c in others):
            unreachable = True

    return AcquisitionVerdict(
        cohort=cohort.name,
        ltv=ltv,
        cac=cac,
        ltv_to_cac=ratio,
        payback_months=payback,
        verdict=verdict,
        reasons=reasons,
        immature=False,
        plan_is_unreachable=unreachable,
        net_ltv=net_ltv,
        net_ltv_to_cac=net_ratio,
    )


def compare_cohorts(cohorts: list[CohortValue]) -> list[str]:
    """Say what changed between the cohorts, in plain words.

    Only mature cohorts are compared, and only ones that have had a
    comparable amount of time to earn. Comparing a three-month-old
    cohort to an eighteen-month-old one produces a confident
    comparison of two different questions, and the number that comes
    out of it is wrong in a way nobody can see.

    The comparison is between the **earliest** and the **latest**
    cohort by name, because the name is the month the cohort arrived
    and that is the order a reader means when they ask "is it getting
    better or worse". Ordering by how long the cohort has been
    running instead puts the newest cohort at one end and the oldest
    at the other, and says the opposite of what happened.
    """
    mature = [c for c in cohorts if c.mature and c.size > 0]
    if len(mature) < 2:
        return []

    ordered = sorted(mature, key=lambda c: c.name)
    first = ordered[0]
    last = ordered[-1]
    if first.name == last.name:
        return []

    lines: list[str] = []
    ltv_delta = last.ltv - first.ltv
    direction = "up" if ltv_delta > 0 else "down"
    lines.append(
        f"lifetime value went {direction} from {first.name} to {last.name} "
        f"({first.ltv:.2f} to {last.ltv:.2f})"
    )

    payback_first = first.payback_months
    payback_last = last.payback_months
    if payback_first is not None and payback_last is not None:
        if payback_last > payback_first:
            lines.append(
                f"payback got slower, from {payback_first:.1f} to {payback_last:.1f} months"
            )
        else:
            lines.append(
                f"payback got faster, from {payback_first:.1f} to {payback_last:.1f} months"
            )

    churn_first = first.churn_rate
    churn_last = last.churn_rate
    if churn_last > churn_first:
        lines.append(
            f"churn went up, from {churn_first * 100:.0f}% to {churn_last * 100:.0f}%"
        )

    return lines
