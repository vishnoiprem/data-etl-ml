"""
model.py -- the things a reorder decision is made of.

The types here are deliberately plain. A product, its demand history,
its costs, what is on hand. The judgement lives in the engine; this
file only holds the data and the rules that are true whatever the
question.

Three rules that are true regardless of the question:

1. **A lead time is not a number, it is a distribution.** Suppliers
   are late. A plan that assumes the median lead time and ignores the
   tail is a plan that runs out of stock on the days it matters, and
   the days it matters are exactly the days nobody planned for.

2. **A holding cost is a cost of having stock, not a cost of buying
   it.** It is charged per unit per period, whether or not the unit
   sells. A plan that ignores it recommends ordering far more than it
   should.

3. **Demand that never happened is not demand.** A stockout is not a
   zero-sale day. The demand that was lost because there was nothing
   on the shelf is the demand that matters most, and it has to be
   recovered from somewhere, or the plan will keep under-ordering
   forever.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum


class ServiceLevel(Enum):
    """How much of the demand the plan aims to cover."""

    #: Cover most of it. The usual choice.
    STANDARD = "standard"
    #: Cover nearly all of it, at the cost of more stock.
    HIGH = "high"
    #: Cover less of it, at the cost of less stock.
    LOW = "low"


@dataclass(frozen=True)
class Demand:
    """One period of demand for one product.

    `sold` is what was actually sold. `lost` is what customers wanted
    and could not have. The two together are the demand the product
    really had.
    """

    period: str
    sold: int
    #: Sales that were lost because there was no stock.
    lost: int = 0

    @property
    def total(self) -> int:
        """The demand the product really had."""
        return self.sold + self.lost

    @property
    def was_stockout(self) -> bool:
        """Whether anything was lost in this period."""
        return self.lost > 0


@dataclass(frozen=True)
class Product:
    """One product, and everything needed to reorder it."""

    sku: str
    name: str
    #: What one unit costs to buy.
    unit_cost: Decimal
    #: What one unit sells for.
    unit_price: Decimal
    #: How many units are on the shelf right now.
    on_hand: int
    #: How many units are already on the way.
    on_order: int = 0
    #: How long the supplier takes, in days. This is the *typical*
    #: time; the actual time varies and the plan has to survive that.
    lead_time_days: int = 7
    #: What it costs to hold one unit for one period.
    holding_cost_per_unit: Decimal = Decimal("0")
    #: The cost of placing an order, whatever the size of it.
    order_cost: Decimal = Decimal("0")
    #: The smallest number of units that can be ordered.
    minimum_order: int = 1
    #: How many units come in a pack.
    pack_size: int = 1
    #: The demand history, oldest first.
    demand: list[Demand] = field(default_factory=list)
    #: The largest daily demand seen. Used to work out the worst case
    #: the plan has to survive.
    peak_daily_demand: int = 0
    #: How many days this product's stock keeps on the shelf before it
    #: is written off. Zero means it does not go bad.
    #:
    #: This belongs to the product and not to the plan, because a cable
    #: and a ream of paper do not have the same shelf life. A plan that
    #: assumed one number for everything would write off stock that was
    #: never going to be written off, and the number it reported would
    #: be a fiction.
    shelf_life_days: int = 0

    @property
    def available(self) -> int:
        """What can be sold before anything new arrives.

        Stock on hand plus stock already on the way. A plan that
        forgets the stock on the way orders it twice.
        """
        return self.on_hand + self.on_order

    @property
    def total_sold(self) -> int:
        return sum(d.sold for d in self.demand)

    @property
    def total_lost(self) -> int:
        return sum(d.lost for d in self.demand)

    @property
    def total_demand(self) -> int:
        """The demand the product really had, sold or lost."""
        return sum(d.total for d in self.demand)


@dataclass(frozen=True)
class Plan:
    """The service target and the cost rules the plan is measured against."""

    service_level: ServiceLevel = ServiceLevel.STANDARD
    #: The most the business will tie up in stock for one product.
    max_stock_value: Decimal = Decimal("0")
    #: The most a unit may be left sitting before it has to be cleared.
    #:
    #: This is a policy ceiling, not the product's own shelf life, and
    #: the two are not the same thing. The product's shelf life says
    #: when the stock goes bad and has to be written off. This says how
    #: long the business is willing to have stock sitting there, and
    #: stock past it has to be cleared — discounted, returned, or
    #: pushed out — before it turns into a write-off.
    #:
    #: Zero means the policy does not impose a ceiling.
    max_age_days: int = 0
    #: The most the business will spend holding one product's stock.
    #:
    #: This is a ceiling, not a note. A plan that goes over it is a
    #: plan the business will not fund, so the target has to come back
    #: inside it. It is measured per product, the same way
    #: `max_stock_value` is.
    max_holding_cost: Decimal = Decimal("0")

    def __post_init__(self) -> None:
        if self.service_level is ServiceLevel.LOW and self.max_stock_value > 0:
            # Not an error on its own, but worth saying out loud.
            pass


@dataclass
class ReorderDecision:
    """What to do about one product."""

    sku: str
    name: str
    #: How many units to order. Zero means do not order.
    order_quantity: int
    #: Whether an order should be placed at all.
    should_order: bool
    #: The average demand per period, lost sales included.
    average_demand: Decimal
    #: The average demand per period, counting only what was sold.
    average_sold: Decimal
    #: The demand the plan assumes for one period.
    expected_demand: Decimal
    #: How many units are available to sell now, stock on the way
    #: included.
    available: int
    #: The stock level at which an order is triggered.
    reorder_point: int
    #: The most units that will ever be on hand.
    order_up_to: int
    #: How much the stock on hand is worth.
    stock_value: Decimal
    #: The expected cost of holding the stock the plan leaves on hand.
    holding_cost: Decimal
    #: The cost of the order being placed.
    ordering_cost: Decimal
    #: The cost of the units being ordered.
    purchase_cost: Decimal
    #: What the plan expects to lose to a stockout over the period.
    expected_stockout_cost: Decimal
    #: What the plan expects to write off because the stock will not
    #: sell before it goes past its shelf life.
    expected_write_off_cost: Decimal
    #: The total cost of this decision.
    total_cost: Decimal
    #: Why the decision is what it is.
    reasons: list[str] = field(default_factory=list)
    #: Whether the plan was capped or changed by a limit.
    constrained: bool = False
    #: Whether the demand is lumpy rather than steady. A product that
    #: sells almost nothing all year and a great deal in one month
    #: cannot be planned on an average, because the average describes
    #: neither the quiet months nor the busy one.
    is_bursty: bool = False
    #: The biggest demand seen in one period.
    peak_demand: int = 0
    #: Whether the plan can cover the peak period. When it cannot,
    #: the plan has to say so, because a target of 16 units for a
    #: product that sells 28 in a month is a target that will be
    #: missed.
    covers_peak: bool = True
    #: How many units of the stock on hand will not sell before the
    #: shelf life runs out and will be written off.
    units_to_write_off: int = 0
    #: How many units are past the policy's age limit and have to be
    #: cleared. These units are not spoiled, but the business has said
    #: it will not have stock sitting there for longer than this.
    units_to_clear: int = 0
    #: Whether the plan holds more stock than can be sold in time.
    #: When it does, the excess has to be cleared: discounted, returned
    #: or written off. The plan says so rather than pretending the
    #: stock is an asset.
    has_excess_stock: bool = False

    @property
    def total_relevant_cost(self) -> Decimal:
        """The cost that the decision is judged on.

        The purchase cost of the units is *not* in it: those units
        will be sold, so buying them is not a cost of the decision,
        it is the thing the decision enables. What counts is the
        holding, the ordering, what a stockout loses, and what is
        written off.
        """
        return (
            self.holding_cost
            + self.ordering_cost
            + self.expected_stockout_cost
            + self.expected_write_off_cost
        )
