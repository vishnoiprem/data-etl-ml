"""
model.py — the pricing and unit-economics model.

Everything here is pure arithmetic on dataclasses. No I/O, no framework.
The point is that the numbers can be checked by hand, and tested without
spinning anything up.

The vocabulary:

- **MRR** (monthly recurring revenue): what customers pay each month.
- **ARPU** (average revenue per user): MRR divided by active customers.
- **Gross margin**: revenue minus the cost of serving one customer,
  as a fraction. Hosting, support, payment fees.
- **Churn**: the fraction of customers who leave each month.
- **CAC** (customer acquisition cost): what you spend to win one customer.
- **LTV** (lifetime value): the total gross profit one customer generates
  before they leave.

The central question the model answers is: **what monthly price do you need
to charge to make this business work, and how much can you afford to spend
acquiring a customer?**
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class PricingModel(str, Enum):
    """How the price scales with the number of customers."""

    FLAT = "flat"
    """One price for everyone, regardless of how much they use."""

    PER_SEAT = "per_seat"
    """Price per user/seat, capped at a maximum number of paid seats."""

    USAGE = "usage"
    """Price per unit of usage, with a monthly base fee."""


@dataclass(frozen=True)
class Tier:
    """One pricing tier.

    Attributes:
        name: The tier's display name.
        monthly_price: Price per month for a customer on this tier.
        included_units: Units included in the base price (seats, or usage
            units for a usage-based tier).
        per_unit_price: Price per unit beyond ``included_units``.
        max_units: Cap on billable units. ``None`` means uncapped.
        cost_per_unit: What serving one extra unit costs you per month.
            This is what drives the gross margin down as usage grows.
        target_segment: Free-text description of who this tier is for.
    """

    name: str
    monthly_price: float
    included_units: int = 1
    per_unit_price: float = 0.0
    max_units: int | None = None
    cost_per_unit: float = 0.0
    target_segment: str = ""

    def bill(self, units_used: int) -> float:
        """What one customer on this tier pays for a month.

        Args:
            units_used: How many units (seats, API calls, GB) the customer
                used this month.

        Returns:
            The amount to charge, in dollars.
        """
        if units_used < 0:
            raise ValueError("units_used cannot be negative")

        billable = max(0, units_used - self.included_units)

        if self.max_units is not None:
            billable = min(billable, max(0, self.max_units - self.included_units))

        return self.monthly_price + billable * self.per_unit_price

    def service_cost(self, units_used: int) -> float:
        """What serving this customer costs you for a month."""
        if units_used < 0:
            raise ValueError("units_used cannot be negative")
        return units_used * self.cost_per_unit

    def gross_margin(self, units_used: int, sales_tax_rate: float = 0.0) -> float:
        """Gross margin for this customer, as a fraction (0..1).

        The margin is measured on the revenue the business *keeps*, so
        ``sales_tax_rate`` is taken out first. A tax is collected from
        the customer and handed to the government, so it is never the
        seller's revenue, and a margin measured on the gross billings
        would be a better number than the business actually earns.

        Returns 0.0 when revenue is zero, to avoid dividing by zero.
        """
        if not 0.0 <= sales_tax_rate < 1.0:
            raise ValueError("sales_tax_rate must be in [0, 1)")
        revenue = self.bill(units_used) * (1.0 - sales_tax_rate)
        if revenue <= 0:
            return 0.0
        return (revenue - self.service_cost(units_used)) / revenue


@dataclass(frozen=True)
class PriceTarget:
    """The outcome of a price search.

    Attributes:
        multiplier: The price multiplier that meets the targets, or the
            search ceiling if no price could.
        achievable: False when even the highest price in the search range
            fails the targets. This is not a pricing problem -- it is a
            cost or churn problem, and the caller should say so rather than
            recommend an impossible price.
    """

    multiplier: float
    achievable: bool

    def __float__(self) -> float:
        return self.multiplier

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "multiplier": round(self.multiplier, 4),
            "achievable": self.achievable,
        }


@dataclass(frozen=True)
class BusinessInputs:
    """The inputs that describe a SaaS business at a point in time.

    Attributes:
        tiers: The pricing tiers on offer.
        customers_per_tier: How many customers are on each tier.
        units_per_customer: Average units used per customer per month,
            per tier.
        monthly_churn_rate: Fraction of customers who leave each month.
        acquisition_cost: CAC -- what you spend to win one customer.
        fixed_monthly_costs: Costs you pay regardless of customers
            (salaries, tools, hosting minimums).
        sales_tax_rate: Fraction of revenue lost to sales tax or VAT.
            Use 0.0 if you are tax-registered and pass it on.
        months: Horizon for projections.
        new_customers_per_month: Gross new customers added each month.
            This is the growth plan, and it belongs on the business
            rather than being passed to each function separately: the
            advice needs it to say how long the loss lasts, and if the
            plan lives only in the forecast call then the two disagree
            about the same business.
    """

    tiers: tuple[Tier, ...]
    customers_per_tier: dict[str, int]
    units_per_customer: dict[str, int]
    monthly_churn_rate: float
    acquisition_cost: float
    fixed_monthly_costs: float = 0.0
    sales_tax_rate: float = 0.0
    months: int = 12
    new_customers_per_month: int = 0

    def __post_init__(self) -> None:
        if not 0.0 <= self.monthly_churn_rate < 1.0:
            raise ValueError("monthly_churn_rate must be in [0, 1)")
        if self.months < 1:
            raise ValueError("months must be at least 1")
        if not 0.0 <= self.sales_tax_rate < 1.0:
            raise ValueError("sales_tax_rate must be in [0, 1)")
        if self.acquisition_cost < 0:
            raise ValueError("acquisition_cost cannot be negative")
        if self.fixed_monthly_costs < 0:
            raise ValueError("fixed_monthly_costs cannot be negative")
        if self.new_customers_per_month < 0:
            raise ValueError("new_customers_per_month cannot be negative")

        known = {t.name for t in self.tiers}
        for mapping, label in (
            (self.customers_per_tier, "customers_per_tier"),
            (self.units_per_customer, "units_per_customer"),
        ):
            unknown = set(mapping) - known
            if unknown:
                raise ValueError(f"{label} references unknown tiers: {sorted(unknown)}")

    def tier(self, name: str) -> Tier:
        """Look up a tier by name."""
        for t in self.tiers:
            if t.name == name:
                return t
        raise KeyError(f"no such tier: {name!r}")

    @property
    def total_customers(self) -> int:
        """Total customers across all tiers."""
        return sum(self.customers_per_tier.values())


@dataclass(frozen=True)
class TierEconomics:
    """The economics of a single tier.

    The revenue and the margin here are on the *net* basis the rest of
    the report uses: sales tax has been taken out. A tax is collected
    from the customer and handed to the government, so it is never the
    seller's revenue, and a tier's share of MRR has to be net of it if
    the tier MRR column is to add up to the headline MRR.

    Attributes:
        gross_revenue_per_customer: What the customer is billed, before
            sales tax.
        revenue_per_customer: What the customer is billed, net of sales
            tax. This is the revenue the business keeps.
    """

    tier: str
    customers: int
    avg_units: int
    gross_revenue_per_customer: float
    revenue_per_customer: float
    service_cost_per_customer: float
    gross_margin: float
    monthly_revenue: float
    monthly_gross_profit: float

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "tier": self.tier,
            "customers": self.customers,
            "avg_units": self.avg_units,
            "gross_revenue_per_customer": round(self.gross_revenue_per_customer, 2),
            "revenue_per_customer": round(self.revenue_per_customer, 2),
            "service_cost_per_customer": round(self.service_cost_per_customer, 2),
            "gross_margin": round(self.gross_margin, 4),
            "monthly_revenue": round(self.monthly_revenue, 2),
            "monthly_gross_profit": round(self.monthly_gross_profit, 2),
        }


@dataclass(frozen=True)
class BusinessSnapshot:
    """A point-in-time view of the whole business."""

    total_customers: int
    mrr: float
    total_service_cost: float
    fixed_costs: float
    gross_profit: float
    gross_margin: float
    net_profit: float
    arpu: float
    ltv: float
    ltv_cac_ratio: float
    cac_payback_months: float
    burn_rate: float
    runway_months: float
    breakeven_customers: int
    tier_economics: tuple[TierEconomics, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "total_customers": self.total_customers,
            "mrr": round(self.mrr, 2),
            "total_service_cost": round(self.total_service_cost, 2),
            "fixed_costs": round(self.fixed_costs, 2),
            "gross_profit": round(self.gross_profit, 2),
            "gross_margin": round(self.gross_margin, 4),
            "net_profit": round(self.net_profit, 2),
            "arpu": round(self.arpu, 2),
            "ltv": round(self.ltv, 2),
            "ltv_cac_ratio": round(self.ltv_cac_ratio, 2),
            "cac_payback_months": round(self.cac_payback_months, 2),
            "burn_rate": round(self.burn_rate, 2),
            "runway_months": round(self.runway_months, 2),
            "breakeven_customers": self.breakeven_customers,
            "tier_economics": [t.as_dict() for t in self.tier_economics],
        }


def tier_economics(inputs: BusinessInputs) -> list[TierEconomics]:
    """Compute the economics of every tier.

    The figures are net of sales tax, on the same basis as the
    headline. The tax is a business-wide deduction, so it is charged
    on each tier's billings in the same proportion as it is charged on
    the whole. That way the tier MRR column adds up to the headline MRR
    and the tier margins blend to the headline margin.

    Before this, the tier figures were gross billings while the
    headline was net, so a reader adding up the column got a number
    larger than the MRR printed above it -- by exactly the tax.
    """
    tax_rate = inputs.sales_tax_rate
    results = []
    for tier in inputs.tiers:
        customers = inputs.customers_per_tier.get(tier.name, 0)
        avg_units = inputs.units_per_customer.get(tier.name, tier.included_units)

        gross_per_customer = tier.bill(avg_units)
        revenue_per_customer = gross_per_customer * (1.0 - tax_rate)
        cost_per_customer = tier.service_cost(avg_units)

        if revenue_per_customer <= 0:
            margin = 0.0
        else:
            margin = (revenue_per_customer - cost_per_customer) / revenue_per_customer

        results.append(
            TierEconomics(
                tier=tier.name,
                customers=customers,
                avg_units=avg_units,
                gross_revenue_per_customer=gross_per_customer,
                revenue_per_customer=revenue_per_customer,
                service_cost_per_customer=cost_per_customer,
                gross_margin=margin,
                monthly_revenue=revenue_per_customer * customers,
                monthly_gross_profit=(revenue_per_customer - cost_per_customer) * customers,
            )
        )
    return results


def _expected_lifetime_months(monthly_churn_rate: float) -> float:
    """How long a customer is expected to stay, in months.

    With monthly churn ``c``, the expected lifetime is ``1 / c`` months.
    Zero churn means a customer never leaves, so the lifetime is capped at
    a practical horizon rather than being infinite.
    """
    if monthly_churn_rate <= 0.0:
        return 120.0  # 10 years -- long enough for any realistic model
    return 1.0 / monthly_churn_rate


def ltv(inputs: BusinessInputs, arpu: float, gross_margin: float) -> float:
    """Lifetime value of a customer: gross profit over their lifetime."""
    lifetime_months = _expected_lifetime_months(inputs.monthly_churn_rate)
    return arpu * gross_margin * lifetime_months


def cac_payback_months(inputs: BusinessInputs, arpu: float, gross_margin: float) -> float:
    """How many months of gross profit it takes to earn back a CAC.

    Returns ``inf`` when the business earns no gross profit per customer,
    because payback never happens in that case.
    """
    monthly_gross_profit = arpu * gross_margin
    if monthly_gross_profit <= 0:
        return float("inf")
    return inputs.acquisition_cost / monthly_gross_profit


def breakeven_customers(inputs: BusinessInputs, arpu: float, gross_margin: float) -> int:
    """How many customers you need to cover fixed costs.

    This assumes new customers arrive at the existing ARPU and gross
    margin, which is the standard simplification.
    """
    monthly_gross_profit_per_customer = arpu * gross_margin
    if monthly_gross_profit_per_customer <= 0:
        return 0
    return int(-(-inputs.fixed_monthly_costs // monthly_gross_profit_per_customer))


def gross_profit_now(inputs: BusinessInputs) -> float:
    """The month's gross profit at today's customer counts.

    Net of sales tax, on the same basis as the headline. This is the
    per-month gross profit of the business as it stands, before any
    churn or growth.
    """
    total = 0.0
    for tier in inputs.tiers:
        customers = inputs.customers_per_tier.get(tier.name, 0)
        avg_units = inputs.units_per_customer.get(tier.name, tier.included_units)
        gross_per_customer = tier.bill(avg_units) * (1.0 - inputs.sales_tax_rate)
        total += (gross_per_customer - tier.service_cost(avg_units)) * customers
    return total


def months_to_breakeven(
    inputs: BusinessInputs,
    new_customers_per_month: int = 0,
    horizon_months: int = 60,
) -> float | None:
    """How many months until the business stops losing money.

    This is a forward projection, not a division. Each month the
    customer base is churned, new customers arrive, the gross profit
    moves with it, and the month is compared against the fixed costs.
    The answer is the first month where net profit is not negative.

    The old formula was ``gap / total_customers * 12``. It divided the
    *whole* customer base rather than the gap, which meant a bigger
    business got a *shorter* time to break even -- exactly backwards --
    and it ignored the churn rate and the growth rate entirely, so the
    same business reported 16.5 months whether customers left at 0% or
    20% a month. A number that cannot change when the thing it depends
    on changes is not measuring anything.

    Returns ``None`` when the business is already profitable, or when it
    does not reach break-even within ``horizon_months``. A business that
    is losing money and shrinking never breaks even, and saying "never"
    is more useful than a number that is a guess.
    """
    if new_customers_per_month < 0:
        raise ValueError("new_customers_per_month cannot be negative")
    if horizon_months < 1:
        raise ValueError("horizon_months must be at least 1")

    # A business that is already profitable has no time to break even --
    # it has already arrived. Returning month 1 would be a true-looking
    # number that answers a question nobody asked.
    if gross_profit_now(inputs) - inputs.fixed_monthly_costs >= 0:
        return None

    customers = {
        t.name: float(inputs.customers_per_tier.get(t.name, 0)) for t in inputs.tiers
    }

    for month in range(1, horizon_months + 1):
        # Churn first, then arrivals -- the same order the forecast uses.
        for name in customers:
            customers[name] *= 1.0 - inputs.monthly_churn_rate

        if new_customers_per_month:
            total_current = sum(customers.values())
            if total_current > 0:
                for name in customers:
                    customers[name] += new_customers_per_month * (
                        customers[name] / total_current
                    )
            elif inputs.tiers:
                customers[inputs.tiers[0].name] += new_customers_per_month

        gross_profit = 0.0
        for tier in inputs.tiers:
            count = customers[tier.name]
            avg_units = inputs.units_per_customer.get(tier.name, tier.included_units)
            gross_per_customer = tier.bill(avg_units) * (1.0 - inputs.sales_tax_rate)
            gross_profit += (gross_per_customer - tier.service_cost(avg_units)) * count

        if gross_profit - inputs.fixed_monthly_costs >= 0:
            return float(month)

    return None


def project(
    inputs: BusinessInputs,
    new_customers_per_month: int = 0,
    price_change: float = 1.0,
) -> list[dict]:
    """Project the business forward month by month.

    Args:
        inputs: The business as it stands.
        new_customers_per_month: Gross new customers added each month.
            Churn is applied on top of this.
        price_change: Multiplier applied to every tier's price. Use this
            to test "what if I raise prices by 10%?".

    Returns:
        One dict per month with the month's numbers.
    """
    if new_customers_per_month < 0:
        raise ValueError("new_customers_per_month cannot be negative")
    if price_change <= 0:
        raise ValueError("price_change must be positive")

    tiers = []
    for tier in inputs.tiers:
        tiers.append(
            Tier(
                name=tier.name,
                monthly_price=tier.monthly_price * price_change,
                included_units=tier.included_units,
                per_unit_price=tier.per_unit_price * price_change,
                max_units=tier.max_units,
                cost_per_unit=tier.cost_per_unit,
                target_segment=tier.target_segment,
            )
        )

    customers = {t.name: inputs.customers_per_tier.get(t.name, 0) for t in tiers}
    cash = 0.0
    history = []

    for month in range(1, inputs.months + 1):
        churned = {}
        for name, count in customers.items():
            churned[name] = count * (1.0 - inputs.monthly_churn_rate)
        new_total = new_customers_per_month
        for name in customers:
            customers[name] = churned[name]
        if new_total:
            total_current = sum(customers.values())
            if total_current > 0:
                for name in customers:
                    share = customers[name] / total_current
                    customers[name] += new_total * share
            else:
                customers[tiers[0].name] += new_total

        month_revenue = 0.0
        month_service_cost = 0.0
        for tier in tiers:
            count = customers[tier.name]
            avg_units = inputs.units_per_customer.get(tier.name, tier.included_units)
            month_revenue += tier.bill(avg_units) * count
            month_service_cost += tier.service_cost(avg_units) * count

        tax = month_revenue * inputs.sales_tax_rate
        net_revenue = month_revenue - tax
        gross_profit = net_revenue - month_service_cost
        net_profit = gross_profit - inputs.fixed_monthly_costs

        cash += net_profit - new_total * inputs.acquisition_cost

        history.append(
            {
                "month": month,
                "customers": round(sum(customers.values()), 2),
                "revenue": round(net_revenue, 2),
                "service_cost": round(month_service_cost, 2),
                "gross_profit": round(gross_profit, 2),
                "net_profit": round(net_profit, 2),
                "cash": round(cash, 2),
                "customers_by_tier": {k: round(v, 2) for k, v in customers.items()},
            }
        )

    return history


def scale_inputs(inputs: BusinessInputs, multiplier: float) -> BusinessInputs:
    """Return a copy of ``inputs`` with every price scaled.

    This is how "what if I charged 20% more?" is asked. The copy is
    the whole business, not just its prices: the growth plan, the churn
    rate and the tax rate all carry over. A copy that quietly dropped
    the growth plan would be a different business, and every number
    computed from it would be about the wrong thing.
    """
    tiers = tuple(
        Tier(
            name=t.name,
            monthly_price=t.monthly_price * multiplier,
            included_units=t.included_units,
            per_unit_price=t.per_unit_price * multiplier,
            max_units=t.max_units,
            cost_per_unit=t.cost_per_unit,
            target_segment=t.target_segment,
        )
        for t in inputs.tiers
    )
    return BusinessInputs(
        tiers=tiers,
        customers_per_tier=dict(inputs.customers_per_tier),
        units_per_customer=dict(inputs.units_per_customer),
        monthly_churn_rate=inputs.monthly_churn_rate,
        acquisition_cost=inputs.acquisition_cost,
        fixed_monthly_costs=inputs.fixed_monthly_costs,
        sales_tax_rate=inputs.sales_tax_rate,
        months=inputs.months,
        new_customers_per_month=inputs.new_customers_per_month,
    )


def snapshot(inputs: BusinessInputs) -> BusinessSnapshot:
    """Compute a point-in-time view of the business."""
    economics = tier_economics(inputs)

    # The tier economics are already net of sales tax, so the headline
    # is the sum of them. Taking the tax off again here would charge
    # it twice, and taking it off the gross billings would make the
    # headline disagree with the tier table.
    net_revenue = sum(e.monthly_revenue for e in economics)
    total_service_cost = sum(e.service_cost_per_customer * e.customers for e in economics)
    total_customers = sum(e.customers for e in economics)

    gross_profit = net_revenue - total_service_cost
    net_profit = gross_profit - inputs.fixed_monthly_costs

    gross_margin = (net_revenue - total_service_cost) / net_revenue if net_revenue > 0 else 0.0
    arpu = net_revenue / total_customers if total_customers > 0 else 0.0

    ltv_value = ltv(inputs, arpu, gross_margin)
    payback = cac_payback_months(inputs, arpu, gross_margin)
    ratio = ltv_value / inputs.acquisition_cost if inputs.acquisition_cost > 0 else float("inf")

    breakeven = breakeven_customers(inputs, arpu, gross_margin)
    burn_rate = max(0.0, -net_profit)

    if burn_rate > 0:
        runway_months = inputs.fixed_monthly_costs / burn_rate
    else:
        runway_months = float("inf")

    return BusinessSnapshot(
        total_customers=total_customers,
        mrr=net_revenue,
        total_service_cost=total_service_cost,
        fixed_costs=inputs.fixed_monthly_costs,
        gross_profit=gross_profit,
        gross_margin=gross_margin,
        net_profit=net_profit,
        arpu=arpu,
        ltv=ltv_value,
        ltv_cac_ratio=ratio,
        cac_payback_months=payback,
        burn_rate=burn_rate,
        runway_months=runway_months,
        breakeven_customers=breakeven,
        tier_economics=tuple(economics),
    )


def find_price_for_target(
    inputs: BusinessInputs,
    target_ltv_cac: float = 3.0,
    target_payback_months: float = 12.0,
    bounds: tuple[float, float] = (0.25, 4.0),
    tolerance: float = 0.001,
) -> PriceTarget:
    """Find the price multiplier that hits a target LTV:CAC and payback.

    Both targets must be satisfied at the same price, so this searches for
    the smallest multiplier that satisfies the *stricter* of the two.

    Args:
        inputs: The business as it stands.
        target_ltv_cac: The LTV:CAC ratio you want to hit. 3.0 is the
            common rule of thumb.
        target_payback_months: The CAC payback you want to hit.
        bounds: The multiplier range to search within.
        tolerance: How close to the target counts as a hit.

    Returns:
        A ``PriceTarget``. If ``achievable`` is False, no price in the
        search range met the targets -- the business has a cost or churn
        problem, not a pricing one.
    """
    lo, hi = bounds

    def satisfies(multiplier: float) -> bool:
        scaled = scale_inputs(inputs, multiplier)
        snap = snapshot(scaled)
        ratio_ok = snap.ltv_cac_ratio >= target_ltv_cac - tolerance
        payback_ok = snap.cac_payback_months <= target_payback_months + tolerance
        return ratio_ok and payback_ok

    # If the current price already meets the targets, no change is needed.
    # This must be checked before the search: a price CUT also satisfies
    # the targets, so searching for "the smallest satisfying multiplier"
    # would happily recommend giving away money.
    if satisfies(1.0):
        return PriceTarget(multiplier=1.0, achievable=True)

    if not satisfies(hi):
        return PriceTarget(multiplier=hi, achievable=False)

    # Now search for the smallest multiplier ABOVE 1.0 that satisfies the
    # targets. The metrics improve monotonically with price, so a binary
    # search is valid here.
    if lo > 1.0:
        lo = 1.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if satisfies(mid):
            hi = mid
        else:
            lo = mid
    return PriceTarget(multiplier=hi, achievable=True)
