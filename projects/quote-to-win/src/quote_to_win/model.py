"""
model.py -- the data behind a quote.

A quote is one deal, as it stands on the table: the price the client
is being asked to pay, the work that has to be done to earn it, and
the rules the seller works by.

This module holds the data and the policy. It holds no judgement --
what to do about a quote is the engine's job. The rules that belong
here are the ones that are true regardless of the question being
asked:

* a line item costs what it costs, and is priced at what it is
  priced;
* a quote has a price, and that price has to be able to be paid;
* the seller's policy is the seller's policy, and it has to be
  internally consistent before anybody relies on it.

Money is `Decimal`, always built from a string, never from a float.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum


class ClientSegment(str, Enum):
    """Who the client is.

    The segment changes two things: how much a discount moves the
    chance of the deal closing, and how much the risk inside the
    quote is allowed to matter.
    """

    #: Price sensitive, will not pay much, signs on price alone.
    BUDGET = "budget"
    #: The usual case. Compares on price and capability.
    MID_MARKET = "mid-market"
    #: Values delivery risk and reliability more than price.
    ENTERPRISE = "enterprise"


#: How much a discount moves the chance of the deal closing, by
#: segment. A budget client changes their mind about a price much
#: more readily than an enterprise one.
SEGMENT_PRICE_SENSITIVITY: dict[ClientSegment, Decimal] = {
    ClientSegment.BUDGET: Decimal("1.40"),
    ClientSegment.MID_MARKET: Decimal("1.00"),
    ClientSegment.ENTERPRISE: Decimal("0.65"),
}

#: How much the risk inside a quote is allowed to matter, by
#: segment. An enterprise client is more likely to cause a change
#: request, but a price is worth more to them, so the risk weighs
#: less in the decision.
SEGMENT_RISK_WEIGHT: dict[ClientSegment, Decimal] = {
    ClientSegment.BUDGET: Decimal("1.20"),
    ClientSegment.MID_MARKET: Decimal("1.00"),
    ClientSegment.ENTERPRISE: Decimal("0.75"),
}


@dataclass(frozen=True)
class LineItem:
    """One piece of work or material on a quote.

    A line has two prices and they are not the same. The `price` is
    what the client is charged for the line. The `cost` is what it
    costs to deliver. The margin on a line is the difference, and a
    quote that does not know the difference is not a quote.
    """

    name: str
    #: What the client is charged for this line.
    price: Decimal
    #: What this line costs to deliver. Money, from a string.
    cost: Decimal
    #: The hours this line takes. Zero for a pure materials line.
    hours: Decimal = Decimal("0")
    #: What an hour of this work costs *directly* -- the salary and
    #: the tools, and nothing else. The overhead of running the
    #: business is applied on top of this by the cost basis, so
    #: putting a blended or billable rate in here counts the
    #: overhead twice and prices every quote out of the market.
    hourly_cost: Decimal = Decimal("0")
    #: Whether this line is fixed-price or time-and-materials.
    #: A fixed-price line's overrun is the seller's problem; a
    #: time-and-materials line's overrun is invoiced.
    fixed_price: bool = True
    #: The share of this line expected to be overrun, as a decimal.
    #: 0.20 means twenty percent more than estimated.
    overrun_risk: Decimal = Decimal("0")
    #: Whether the client is likely to ask for this to change, and
    #: how likely that is. 0.40 means a forty percent chance, and 1
    #: means the client always changes the scope of this line.
    change_request_risk: Decimal = Decimal("0")

    def __post_init__(self) -> None:
        if self.price < 0:
            raise ValueError("price cannot be negative")
        if self.cost < 0:
            raise ValueError("cost cannot be negative")
        if self.hours < 0:
            raise ValueError("hours cannot be negative")
        if self.hourly_cost < 0:
            raise ValueError("hourly_cost cannot be negative")
        if not Decimal("0") <= self.overrun_risk < Decimal("1"):
            raise ValueError("overrun_risk must be between 0 and 1")
        if not Decimal("0") <= self.change_request_risk <= Decimal("1"):
            raise ValueError("change_request_risk must be between 0 and 1")


@dataclass(frozen=True)
class Quote:
    """One quoted deal, as it stands on the table.

    The line items are the *evidence*, not the source of truth. The
    `quoted_price` is the total the client is being asked to pay, and
    a quote with a breakdown has to add up to it. A quote whose lines
    total $39,000 under a $42,000 headline has $3,000 nobody has
    costed, and a floor price worked out from that quote is $3,000
    too low.
    """

    reference: str
    client: str
    #: What the client is paying, total, for the whole scope.
    quoted_price: Decimal
    #: The breakdown, when there is one. An empty tuple is a single
    #: lump-sum quote with no breakdown.
    line_items: tuple[LineItem, ...] = ()
    #: Who the client is.
    segment: ClientSegment = ClientSegment.MID_MARKET
    #: How likely this deal is to close if the quote is accepted as
    #: written, as a share between 0 and 1.
    win_probability: Decimal = Decimal("0.50")
    #: What the seller believes the work is worth, from the buyer's
    #: point of view. The strongest signal of where a counter lands.
    estimated_client_budget: Decimal | None = None
    #: The price the seller quoted last time for this client, if any.
    previous_quote_price: Decimal | None = None
    #: What has already been spent on this deal whether it closes or
    #: not: the estimate, the demo, the pilot.
    sunk_cost: Decimal = Decimal("0")
    notes: str = ""

    def __post_init__(self) -> None:
        if self.quoted_price <= 0:
            raise ValueError("quoted_price must be positive")
        if not Decimal("0") < self.win_probability <= Decimal("1"):
            raise ValueError("win_probability must be above 0 and at most 1")
        if self.sunk_cost < 0:
            raise ValueError("sunk_cost cannot be negative")
        if self.estimated_client_budget is not None and self.estimated_client_budget < 0:
            raise ValueError("estimated_client_budget cannot be negative")
        if self.previous_quote_price is not None and self.previous_quote_price <= 0:
            raise ValueError("previous_quote_price must be positive")

    @property
    def lines_total(self) -> Decimal:
        """What the line items add up to.

        Zero for a quote with no breakdown, because there is nothing
        to add up and no claim to make about consistency.
        """
        return sum((line.price for line in self.line_items), Decimal("0"))

    @property
    def has_breakdown(self) -> bool:
        """Whether this quote has a breakdown to check against."""
        return len(self.line_items) > 0


@dataclass(frozen=True)
class CostBasis:
    """How the business turns work into cost.

    Held separately from the quote so it can be shared across quotes
    and asserted in tests without being repeated.
    """

    #: What one hour of each kind of work costs *directly*, by role.
    hourly_cost_by_role: dict[str, Decimal] = field(default_factory=dict)
    #: The default direct hourly cost for a role not on the card.
    default_hourly_cost: Decimal = Decimal("55")
    #: Multiplies direct cost to cover the overhead of running the
    #: business: sales, admin, tools, rent.
    overhead_multiplier: Decimal = Decimal("1.35")
    #: The share of direct cost held back for the things nobody
    #: thought of.
    contingency_rate: Decimal = Decimal("0.10")

    def __post_init__(self) -> None:
        if self.overhead_multiplier < 1:
            raise ValueError("overhead_multiplier cannot be below 1")
        if self.contingency_rate < 0:
            raise ValueError("contingency_rate cannot be negative")
        if self.default_hourly_cost < 0:
            raise ValueError("default_hourly_cost cannot be negative")


@dataclass(frozen=True)
class PricingPolicy:
    """The seller's own rules.

    The policy exists so the verdict is not a free-floating opinion.
    A margin of 15% means something against a stated floor; it means
    nothing on its own.
    """

    #: The margin the business wants on a deal, as a share of price.
    target_margin: Decimal = Decimal("0.35")
    #: The lowest margin the business will accept on a single deal.
    #: Below this the deal is refused no matter how likely it is to
    #: close.
    floor_margin: Decimal = Decimal("0.15")
    #: The largest discount the business will give off list price.
    max_discount: Decimal = Decimal("0.15")
    #: How much of the quoted price a change request is expected to
    #: eat, as a share of the quoted price, before the seller's own
    #: margin is touched. Scaled by how changeable the work actually
    #: is.
    change_request_allowance: Decimal = Decimal("0.05")
    #: The share of a lost deal's cost that is genuinely sunk: time
    #: spent quoting, demos, and the hours already worked on a pilot.
    sunk_cost_share: Decimal = Decimal("0.30")
    #: The minimum win probability a deal needs to be worth taking.
    minimum_win_probability: Decimal = Decimal("0.20")
    #: How much of the headroom between the floor price and the
    #: client's budget to claim in the counter. The rest is room to
    #: concede.
    counter_aggression: Decimal = Decimal("0.35")
    #: Whether to account for the cost of winning the *next* deal from
    #: this client: a reference, a case study, a referral.
    include_referral_value: bool = False

    def __post_init__(self) -> None:
        if not Decimal("0") <= self.floor_margin <= self.target_margin:
            raise ValueError("floor_margin must be between 0 and target_margin")
        if self.target_margin >= 1:
            raise ValueError("target_margin must be below 1")
        if not Decimal("0") <= self.max_discount < Decimal("1"):
            raise ValueError("max_discount must be between 0 and 1")
        if self.change_request_allowance < 0:
            raise ValueError("change_request_allowance cannot be negative")
        if not Decimal("0") <= self.sunk_cost_share <= Decimal("1"):
            raise ValueError("sunk_cost_share must be between 0 and 1")
        if not Decimal("0") <= self.minimum_win_probability <= Decimal("1"):
            raise ValueError("minimum_win_probability must be between 0 and 1")
        if not Decimal("0") <= self.counter_aggression <= Decimal("1"):
            raise ValueError("counter_aggression must be between 0 and 1")
