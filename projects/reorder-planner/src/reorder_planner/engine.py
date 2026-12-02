"""
engine.py -- decide what to reorder, how much, and when.

The arithmetic is straightforward. The judgement is where the mistakes
live, and there are five of them, each producing a plan that looks
sensible and loses money.

**One. Average demand includes the sales that were lost.** A stockout
is not a period with no demand; it is a period where demand was turned
away. If those lost sales are left out of the average, the forecast
drops every time the product runs out, and the plan orders less each
time, and the product runs out more. The forecast walks itself into the
ground. This is the single most expensive bug in inventory planning and
it is invisible, because the numbers keep going down smoothly.

**Two. Safety stock covers the lead time, not the whole period.** The
stock has to survive the time between ordering and receiving, plus the
variation in demand during that time. Stock to cover a whole period is
stock you do not need.

**Three. A stockout costs the lost margin, not the lost revenue.** The
customer still buys the product somewhere else, or not at all; either
way the business has lost the margin it would have made, not the whole
sale price. Counting the full price makes a stockout look twice as
expensive as it is and pushes the plan to hold far more stock.

**Four. An order has to be executable.** If units come in packs of 40
and the minimum order is 20, the plan says 60 or it says 80 — never 37.
A plan nobody can place is not a plan.

**Five. Buying more is not free.** The units that arrive are paid for
and they sit there. The holding cost of the stock the plan leaves on
the shelf is a real cost of the decision, and it is the reason a plan
that chases zero stockouts is usually the wrong plan.

**Six. Stock that cannot be sold in time is written off, and the
write-off is a cost.** A product with a shelf life cannot be planned
on its average. The average says the stock will sell; the shelf life
says whether it will sell *before it goes bad*. Stock on hand that
outruns the demand has to be cleared, and the money spent on it is
gone whether or not the plan mentions it.

**Seven. A limit that only complains is not a limit.** A stock value
cap that cuts the target and a holding cost cap that merely notes the
breach are not the same kind of rule. One of them changes the plan
and the other only adds a sentence, and a business that sets a limit
and gets a sentence instead of a plan has no limit at all.

Everything returned carries the numbers it was built from, so the
decision can be checked rather than trusted.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal

from .model import Demand, Plan, Product, ReorderDecision, ServiceLevel

#: How many days in a period. Demand periods are treated as days.
DAYS_PER_PERIOD = 30

#: The service target for each level, as the share of demand the plan
#: aims to have stock for.
#:
#: These are the usual textbook numbers, and they are here because
#: they are the ones a reader will recognise. What matters is that
#: the number is *stated*, so the plan can be argued with.
SERVICE_TARGETS: dict[ServiceLevel, Decimal] = {
    ServiceLevel.LOW: Decimal("0.80"),
    ServiceLevel.STANDARD: Decimal("0.95"),
    ServiceLevel.HIGH: Decimal("0.99"),
}

#: The multiple of the standard deviation of demand that safety stock
#: covers, for each service level.
#:
#: This is the usual approximation: the safety stock needed grows with
#: the service target, and the growth is roughly linear in the number
#: of standard deviations.
SAFETY_MULTIPLIERS: dict[ServiceLevel, Decimal] = {
    ServiceLevel.LOW: Decimal("0.84"),
    ServiceLevel.STANDARD: Decimal("1.65"),
    ServiceLevel.HIGH: Decimal("2.33"),
}


@dataclass(frozen=True)
class DemandStats:
    """What the demand history says, and what it does not say."""

    periods: int
    #: Average demand per period, lost sales included.
    average_demand: Decimal
    #: Average demand per period, counting only what was sold.
    average_sold: Decimal
    #: The standard deviation of demand per period.
    standard_deviation: Decimal
    #: The biggest demand seen in one period.
    peak_demand: int
    #: How many periods had lost sales.
    stockout_periods: int

    @property
    def had_stockouts(self) -> bool:
        return self.stockout_periods > 0


def demand_stats(demand: list[Demand]) -> DemandStats:
    """Work out what the demand history says.

    The two averages are both here because the difference between them
    is the whole point. `average_sold` is what the product actually
    managed to sell. `average_demand` is what it would have sold if
    there had been stock. Planning on the first one and calling it the
    second is the bug this project is built around.
    """
    if not demand:
        return DemandStats(
            periods=0,
            average_demand=Decimal("0"),
            average_sold=Decimal("0"),
            standard_deviation=Decimal("0"),
            peak_demand=0,
            stockout_periods=0,
        )

    periods = len(demand)
    totals = [d.total for d in demand]
    sold = [d.sold for d in demand]

    average_demand = Decimal(sum(totals)) / Decimal(periods)
    average_sold = Decimal(sum(sold)) / Decimal(periods)

    # The standard deviation of the *demand*, not of the sales. Using
    # the sales would flatten the variation that safety stock exists
    # to cover.
    if periods > 1:
        variance = sum((Decimal(t) - average_demand) ** 2 for t in totals) / Decimal(periods - 1)
        standard_deviation = Decimal(variance).sqrt()
    else:
        standard_deviation = Decimal("0")

    return DemandStats(
        periods=periods,
        average_demand=average_demand,
        average_sold=average_sold,
        standard_deviation=standard_deviation,
        peak_demand=max(totals),
        stockout_periods=sum(1 for d in demand if d.was_stockout),
    )


def _round_up_to_pack(quantity: int, pack_size: int, minimum: int) -> int:
    """Make an order quantity executable.

    Two rules, in this order:

    1. It has to be a whole number of packs. A supplier who sells in
       packs of 40 does not take 37.
    2. It has to be at least the minimum order. A supplier who will
       not take less than 20 will not take 10, no matter how round the
       number is.

    The minimum is applied *after* the rounding, because rounding down
    to satisfy a minimum would break the pack rule.
    """
    if pack_size > 1:
        packs = math.ceil(quantity / pack_size)
        quantity = packs * pack_size
    if quantity < minimum:
        # Round the minimum up to a whole number of packs as well.
        if pack_size > 1:
            packs = math.ceil(minimum / pack_size)
            quantity = packs * pack_size
        else:
            quantity = minimum
    return quantity


def _shelf_life_days(product: Product) -> int:
    """How long this product's own stock keeps before it is written off.

    This is the product's own shelf life and nothing else. A cable
    keeps forever and a ream of paper does not, and a policy that
    says "clear slow stock after 180 days" does not make a cable go
    bad: it says the cable has to be moved.

    The two limits do different jobs, so they are kept apart:

    - the **shelf life** decides what is *written off*, and the money
      is gone;
    - the **policy ceiling** decides what has to be *cleared*, and the
      stock is still worth something until it is moved.

    Conflating them charges a cable the price of spoiled paper.
    """
    return product.shelf_life_days


def _units_to_clear(
    product: Product, plan: Plan, planning_demand: Decimal, order_up_to: int
) -> int:
    """How much stock is past the policy's age limit and has to go.

    The policy says no unit may sit longer than this. The stock that
    will still be there when the limit arrives is the excess above the
    target, less the part of it that sells before then.

    The working stock is not counted: it turns over, so no individual
    unit of it is sitting there for the whole limit.
    """
    if plan.max_age_days <= 0:
        return 0

    excess = Decimal(product.on_hand) - Decimal(order_up_to)
    if excess <= 0:
        return 0

    periods_in_limit = Decimal(plan.max_age_days) / Decimal(DAYS_PER_PERIOD)
    sellable = planning_demand * periods_in_limit

    remaining = excess - sellable
    if remaining <= 0:
        return 0
    return int(remaining.to_integral_value(rounding="ROUND_CEILING"))


def _units_to_write_off(
    product: Product,
    planning_demand: Decimal,
    order_up_to: int,
    shelf_life_days: int,
) -> int:
    """How many units on hand will not sell before the shelf life ends.

    Stock is sold at the rate the plan expects. The shelf life says
    how long a unit may wait. Anything still on the shelf when the
    shelf life runs out is written off, and it is gone.

    The basis matters, and getting it wrong condemns every product
    that is merely well stocked. There are two things on the shelf:

    - the **working stock**, up to the target level. It is sold and
      replaced continuously, so each unit is there for a short time
      and no individual unit ages out.
    - the **excess**, above the target level. The plan is not going
      to buy any more while it sits there, and it is the excess that
      is competing for the space the working stock needs.

    So the excess is what ages. But the excess only ages if it cannot
    sell before the shelf life ends, and it sells at the planned rate.
    The units that do sell in time are gone; the ones that are still
    there when the shelf life runs out are written off.

    The demand used here is the *planned* demand, not the average: a
    product whose demand comes in a burst is planned on its peak, and
    planning its shelf life on the average would say the burst does
    not happen.
    """
    if shelf_life_days <= 0:
        return 0

    # How many whole demand periods fit inside the shelf life.
    periods_in_shelf_life = Decimal(shelf_life_days) / Decimal(DAYS_PER_PERIOD)

    # What can sell in that time.
    sellable = planning_demand * periods_in_shelf_life

    # The excess is what is above the target. Anything at or below the
    # target is working stock and turns over.
    excess = Decimal(product.on_hand) - Decimal(order_up_to)
    if excess <= 0:
        return 0

    # Of the excess, the part that does not sell in time is written
    # off. The part that does sell is simply slow-moving stock that
    # will find a home before it goes bad.
    aged = excess - sellable
    if aged <= 0:
        return 0
    return int(aged.to_integral_value(rounding="ROUND_CEILING"))


def _cap_to_holding_limit(
    product: Product, plan: Plan, order_up_to: int
) -> int:
    """The largest target whose holding cost stays inside the limit.

    The holding cost is charged on the average of what is on hand now
    and what the target is. So the target that fits inside the limit
    can be worked out directly, rather than by trying smaller numbers
    until one fits.
    """
    if plan.max_holding_cost <= 0 or product.holding_cost_per_unit <= 0:
        return order_up_to

    # average stock = (available + target) / 2
    # holding cost = average stock * holding cost per unit
    # so: (available + target) / 2 * hcpu <= limit
    #   target <= 2 * limit / hcpu - available
    allowed = (
        Decimal("2") * plan.max_holding_cost / product.holding_cost_per_unit
        - Decimal(product.available)
    )
    if allowed < 0:
        return 0
    return min(order_up_to, int(allowed.to_integral_value(rounding="ROUND_FLOOR")))


def plan_product(product: Product, plan: Plan) -> ReorderDecision:
    """Decide what to do about one product."""
    stats = demand_stats(product.demand)

    reasons: list[str] = []

    if stats.periods == 0:
        return ReorderDecision(
            sku=product.sku,
            name=product.name,
            order_quantity=0,
            should_order=False,
            average_demand=Decimal("0"),
            average_sold=Decimal("0"),
            expected_demand=Decimal("0"),
            available=product.available,
            reorder_point=0,
            order_up_to=0,
            stock_value=Decimal("0"),
            holding_cost=Decimal("0"),
            ordering_cost=Decimal("0"),
            purchase_cost=Decimal("0"),
            expected_stockout_cost=Decimal("0"),
            expected_write_off_cost=Decimal("0"),
            total_cost=Decimal("0"),
            reasons=["there is no demand history for this product"],
        )

    # The demand the plan works from. Lost sales are part of the
    # demand; a stockout does not mean the demand stopped.
    expected_demand = stats.average_demand

    if stats.had_stockouts:
        reasons.append(
            f"{stats.stockout_periods} of {stats.periods} periods ran out of stock, "
            "so the plan is built on demand that includes the sales that were lost"
        )

    # Is the demand lumpy? This has to be worked out *before* the
    # target, because it changes what the target should be.
    #
    # A product whose biggest period is several times its average
    # cannot be planned on the average. The average describes neither
    # the quiet months nor the busy one, and a plan built on it will
    # be wrong in the one month that mattered. For these products the
    # target is set from the peak instead.
    is_bursty = stats.peak_demand >= expected_demand * Decimal("2")

    # The demand one period of stock has to cover. For a steady
    # product that is the average. For a lumpy one it is the peak,
    # because the peak is the period the stock has to survive.
    planning_demand = Decimal(stats.peak_demand) if is_bursty else expected_demand

    if is_bursty:
        reasons.append(
            f"the demand is lumpy: the biggest period was {stats.peak_demand} units "
            f"against an average of {expected_demand:.2f}, so the target is set from "
            "the peak rather than the average"
        )

    # How many periods of demand the lead time covers.
    lead_periods = Decimal(product.lead_time_days) / Decimal(DAYS_PER_PERIOD)
    if lead_periods < 1:
        # A lead time shorter than a period still has to cover at
        # least part of one.
        lead_periods = Decimal("1")

    # The demand expected over the lead time.
    lead_demand = planning_demand * lead_periods

    # Safety stock: the variation in demand over the lead time.
    multiplier = SAFETY_MULTIPLIERS[plan.service_level]
    safety_stock = int(
        (multiplier * stats.standard_deviation * lead_periods.sqrt()).to_integral_value(
            rounding="ROUND_CEILING"
        )
    )

    reorder_point = int(lead_demand.to_integral_value(rounding="ROUND_CEILING")) + safety_stock

    # The target level: enough to cover the lead time plus one more
    # period of demand, plus the safety stock.
    order_up_to = (
        int(
            (lead_demand + planning_demand).to_integral_value(rounding="ROUND_CEILING")
        )
        + safety_stock
    )

    constrained = False

    # The stock value cap. When the plan wants more stock than the
    # business is willing to tie up, the plan is cut back and says so.
    if plan.max_stock_value > 0:
        if product.unit_cost > 0:
            max_units = int(plan.max_stock_value / product.unit_cost)
        else:
            max_units = order_up_to
        if order_up_to > max_units:
            order_up_to = max_units
            constrained = True
            reasons.append(
                f"the order-up-to level was cut to {max_units} units to stay "
                f"under the {plan.max_stock_value:.2f} stock value limit"
            )

    # The holding cost cap. A limit that only complains is not a
    # limit: the business set a ceiling on what it will spend holding
    # stock, so the plan has to come back inside it. The target is cut
    # to the level whose holding cost fits.
    if plan.max_holding_cost > 0 and product.holding_cost_per_unit > 0:
        allowed = _cap_to_holding_limit(product, plan, order_up_to)
        if order_up_to > allowed:
            order_up_to = allowed
            constrained = True
            reasons.append(
                f"the order-up-to level was cut to {allowed} units to stay under the "
                f"{plan.max_holding_cost:.2f} holding cost limit"
            )

    # How many units to actually order.
    quantity = order_up_to - product.available
    if quantity <= 0:
        quantity = 0

    should_order = quantity > 0
    if should_order:
        quantity = _round_up_to_pack(quantity, product.pack_size, product.minimum_order)
        if quantity > order_up_to and (
            plan.max_stock_value > 0 or plan.max_holding_cost > 0
        ):
            # The pack size pushed it over the cap. The plan has to
            # respect the cap, so the quantity comes back down.
            capped = _round_up_to_pack(order_up_to, product.pack_size, product.minimum_order)
            if capped <= order_up_to:
                quantity = capped
                constrained = True
                reasons.append(
                    "the order was reduced to the pack size that fits under the stock limit"
                )

    if not should_order:
        reasons.append(
            f"{product.available} units are available and the target is {order_up_to}, "
            "so there is nothing to order"
        )

    # The stock that will be left sitting. It is the average of what
    # is on hand now and what the target is, because stock is drawn
    # down continuously.
    if should_order:
        ending_stock = order_up_to
    else:
        ending_stock = product.available

    average_stock = (Decimal(product.available) + Decimal(ending_stock)) / Decimal("2")
    holding_cost = average_stock * product.holding_cost_per_unit

    ordering_cost = product.order_cost if should_order else Decimal("0")
    purchase_cost = Decimal(quantity) * product.unit_cost if should_order else Decimal("0")

    # What a stockout costs: the margin that would have been made.
    # The full sale price is not lost, because the customer buys the
    # product somewhere else or not at all, and either way the
    # business has lost the margin and not the revenue.
    margin_per_unit = product.unit_price - product.unit_cost
    expected_stockout_cost = Decimal("0")

    # The risk is priced whether or not the product has run out
    # before. A product that has never been short still carries the
    # risk of being short, and a plan that only charges for stockouts
    # that have already happened makes a new product look risk-free
    # and a proven one look dangerous.
    target = SERVICE_TARGETS[plan.service_level]
    shortfall = planning_demand * lead_periods * (Decimal("1") - target)
    expected_stockout_cost = shortfall * margin_per_unit

    if expected_stockout_cost > 0:
        reasons.append(
            f"a stockout is expected to cost {expected_stockout_cost:.2f} in lost margin"
        )

    # The write-off. Stock on hand that cannot be sold before the
    # product's own shelf life runs out is written off, and the money
    # spent on it is gone. This is a cost of the decision like any
    # other: a plan that ignores it says a slow-moving product is cheap
    # when it is quietly losing the value of everything sitting on the
    # shelf.
    shelf_life_days = _shelf_life_days(product)
    units_to_write_off = _units_to_write_off(
        product, planning_demand, order_up_to, shelf_life_days
    )
    expected_write_off_cost = Decimal(units_to_write_off) * product.unit_cost

    has_excess_stock = units_to_write_off > 0

    if has_excess_stock:
        reasons.append(
            f"{units_to_write_off} units on hand will not sell within "
            f"{shelf_life_days} days and will be written off, costing "
            f"{expected_write_off_cost:.2f}; clear them or stop ordering them"
        )

    # The policy's age limit. This is not a write-off: the stock is
    # still good, but the business has said it will not sit there for
    # ever, so it has to be moved. It is a warning, not a cost.
    units_to_clear = _units_to_clear(product, plan, planning_demand, order_up_to)

    if units_to_clear > 0 and units_to_clear != units_to_write_off:
        reasons.append(
            f"{units_to_clear} units on hand will still be there in "
            f"{plan.max_age_days} days and have to be cleared before then"
        )

    total_cost = (
        holding_cost + ordering_cost + expected_stockout_cost + expected_write_off_cost
    )

    stock_value = Decimal(product.available) * product.unit_cost

    covers_peak = order_up_to >= stats.peak_demand

    if not covers_peak:
        reasons.append(
            f"the target of {order_up_to} units does not cover the biggest period "
            f"of {stats.peak_demand} units"
        )

    return ReorderDecision(
        sku=product.sku,
        name=product.name,
        order_quantity=quantity,
        should_order=should_order,
        average_demand=stats.average_demand,
        average_sold=stats.average_sold,
        expected_demand=expected_demand,
        available=product.available,
        reorder_point=reorder_point,
        order_up_to=order_up_to,
        stock_value=stock_value,
        holding_cost=holding_cost,
        ordering_cost=ordering_cost,
        purchase_cost=purchase_cost,
        expected_stockout_cost=expected_stockout_cost,
        expected_write_off_cost=expected_write_off_cost,
        total_cost=total_cost,
        reasons=reasons,
        constrained=constrained,
        is_bursty=is_bursty,
        peak_demand=stats.peak_demand,
        covers_peak=covers_peak,
        units_to_write_off=units_to_write_off,
        units_to_clear=units_to_clear,
        has_excess_stock=has_excess_stock,
    )


def plan_all(products: list[Product], plan: Plan) -> list[ReorderDecision]:
    """Plan every product, most urgent first.

    The order is by how soon the product runs out: the ones that will
    be short soonest come first, and the ones that need nothing come
    last. A list where the products that need no action sit at the
    top is a list nobody reads.
    """
    decisions = [plan_product(product, plan) for product in products]

    def urgency(decision: ReorderDecision) -> tuple[int, int, str]:
        # How many units short the product is, against the target.
        # More short is more urgent.
        short = decision.order_up_to - decision.available
        # A product that needs an order comes before one that does not.
        needs_order = 0 if decision.should_order else 1
        return (-short, needs_order, decision.name)

    return sorted(decisions, key=urgency)


def total_cost(decisions: list[ReorderDecision]) -> Decimal:
    """The cost of the whole plan."""
    return sum((d.total_cost for d in decisions), Decimal("0"))


def total_purchase(decisions: list[ReorderDecision]) -> Decimal:
    """What the plan spends buying stock."""
    return sum((d.purchase_cost for d in decisions), Decimal("0"))
