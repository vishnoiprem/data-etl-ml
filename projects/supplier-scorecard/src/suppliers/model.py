"""Suppliers, and how they are actually performing.

A supplier is judged on four things, and they do not move together:

- **Delivery** — did the order arrive, and when
- **Quality** — did it arrive right
- **Price** — is it what was agreed, and is it competitive
- **Responsiveness** — do they answer, and do they fix things

A supplier can be excellent on three of those and terrible on the fourth.
That is the usual case, and it is why a single score is not enough. A
supplier that delivers on time, every time, at the right price, and cannot
be reached when something goes wrong is not a good supplier who needs
managing — it is a good supplier whose *problem* needs solving, and the
fix is a phone call rather than a replacement.

The other thing that matters is **what the bad parts are costing**. A
supplier who is 4% late on every order, on 200,000 pounds of spend, is
costing real money, and the cost is not the same as the cost of a supplier
who is 10% late on 2,000 pounds of spend.

The pieces:

- `DeliveryRecord`: one order's delivery
- `SupplierRecord`: one supplier and its history
- `ScorecardPolicy`: the buyer's own rules
- `SupplierScore`: the four scores and the verdict
- `SupplierBook`: every supplier
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class DeliveryRecord:
    """One order, and how it went."""

    reference: str
    #: What was ordered.
    description: str
    #: What it cost.
    value: Decimal
    #: When it was promised.
    promised_on: date
    #: When it arrived.
    delivered_on: date
    #: Whether it arrived right.
    correct: bool = True
    #: How many times the buyer had to chase about it.
    chases: int = 0

    @property
    def days_late(self) -> int:
        """How late it was. Negative means it was early."""
        return (self.delivered_on - self.promised_on).days

    @property
    def is_late(self) -> bool:
        """Whether it missed the promised date."""
        return self.days_late > 0

    @property
    def was_early(self) -> bool:
        """Whether it arrived before it was promised."""
        return self.days_late < 0


@dataclass(frozen=True)
class SupplierRecord:
    """One supplier, and everything the buyer knows about them."""

    name: str
    #: What they supply.
    category: str
    #: The orders they have had.
    deliveries: tuple[DeliveryRecord, ...] = ()
    #: How much was spent with them, over the year.
    annual_spend: Decimal = Decimal("0")
    #: What the same thing costs elsewhere.
    market_price: Decimal | None = None
    #: How easy they are to get hold of, out of 100.
    responsiveness_score: float = 100.0
    #: Whether anything else in the business depends on them.
    critical: bool = False
    #: How long they have been supplying, in years.
    years_supplying: int = 0
    notes: str = ""


@dataclass(frozen=True)
class ScorecardPolicy:
    """The buyer's own rules."""

    #: A score below this is a problem.
    target_score: float = 80.0
    #: A score below this is serious, and gets escalated rather than reviewed.
    critical_score: float = 60.0
    #: How late an order can be before it counts as late.
    late_grace_days: int = 1
    #: The spend below which a supplier is not worth a meeting.
    minimum_spend: Decimal = Decimal("10000.00")
    #: The number of deliveries needed before a score means anything.
    minimum_deliveries: int = 3
    #: How much a day of lateness costs, as a share of the order.
    cost_of_delay: Decimal = Decimal("0.005")
    #: The score below which a supplier is worth replacing.
    replace_below: float = 50.0

    def __post_init__(self) -> None:
        """Check the three thresholds are ordered.

        They are three points on one scale, and they are read in
        order, so a policy whose thresholds run the wrong way round
        describes a band that cannot exist. A ``target_score`` below
        the ``critical_score`` would mean "below target" and "serious"
        were the same thing, and the escalation band between them
        would be empty.
        """
        if self.replace_below > self.critical_score:
            raise ValueError(
                "replace_below must not be above critical_score: a score "
                f"of {self.critical_score} is serious, so it cannot also be "
                f"below the {self.replace_below} that says replace"
            )
        if self.critical_score > self.target_score:
            raise ValueError(
                "critical_score must not be above target_score: a score of "
                f"{self.target_score} is only a problem, so it cannot also "
                f"be below the {self.critical_score} that says serious"
            )


@dataclass
class Scorecard:
    """The four scores, and the verdict."""

    supplier: str
    category: str
    #: The buyer's rules, so the card can be read on its own.
    policy: ScorecardPolicy = field(default_factory=ScorecardPolicy)
    #: Delivery, out of 100.
    delivery: float = 0.0
    #: Quality, out of 100.
    quality: float = 0.0
    #: Price, out of 100.
    price: float = 0.0
    #: Responsiveness, out of 100.
    responsiveness: float = 0.0
    #: How much was spent.
    annual_spend: Decimal = Decimal("0")
    #: How many deliveries there were.
    delivery_count: int = 0
    #: The money lost to lateness.
    delay_cost: Decimal = Decimal("0")
    #: The money lost to the wrong thing arriving.
    defect_cost: Decimal = Decimal("0")
    #: The money paid above the market.
    price_gap: Decimal = Decimal("0")
    #: What to do about it.
    verdict: str = "watch"
    #: Why.
    reasons: list[str] = field(default_factory=list)
    #: Whether the business depends on this supplier.
    critical: bool = False

    @property
    def overall(self) -> float:
        """The single score.

        This is the weakest number on the card. It is there because
        people ask for one number, and it is only meaningful when the
        four parts are close together. When they are not, the
        weighted average hides the part that is wrong, and the parts
        have to be read instead.
        """
        return (self.delivery + self.quality + self.price + self.responsiveness) / 4

    @property
    def total_cost(self) -> Decimal:
        """What the supplier's performance is costing.

        This is the cost of the failures — the lateness and the wrong
        goods. It does **not** include the gap to the market price.

        The price gap is a different kind of thing and is reported
        separately. A supplier who is ten percent above the market is
        not performing badly, they are expensive, and the question
        that raises is whether to switch, not whether to manage them
        better. Adding the two together would bury the failures under
        the price, and the failures are the ones worth acting on.
        """
        return self.delay_cost + self.defect_cost

    @property
    def is_actionable(self) -> bool:
        """Whether this supplier is worth spending time on."""
        return self.annual_spend >= self.policy.minimum_spend

    @property
    def weakest(self) -> tuple[str, float]:
        """The weakest of the four parts, and what it scored."""
        parts = [
            ("delivery", self.delivery),
            ("quality", self.quality),
            ("price", self.price),
            ("responsiveness", self.responsiveness),
        ]
        return min(parts, key=lambda p: p[1])


@dataclass
class SupplierBook:
    """Every supplier, scored."""

    scores: list[Scorecard] = field(default_factory=list)
    policy: ScorecardPolicy = field(default_factory=ScorecardPolicy)

    @property
    def by_name(self) -> dict[str, Scorecard]:
        return {s.supplier: s for s in self.scores}

    @property
    def underperforming(self) -> list[Scorecard]:
        """The ones with a part of their performance below the target.

        This is the weak part, not the average. A supplier that is
        excellent on three things and late every time has a good
        average and a problem, and this is the list that finds it.

        The average is not checked as well, and it could not be
        checked usefully if it were. The overall is the *mean* of the
        four parts, so every part being at or above the target already
        puts the mean at or above the target. The average can only be
        below the target when a part already is, and the part is the
        thing that gets acted on.
        """
        return [s for s in self.scores if s.weakest[1] < self.policy.target_score]

    @property
    def to_replace(self) -> list[Scorecard]:
        """The ones worth replacing rather than managing."""
        return [s for s in self.scores if s.verdict == "replace"]

    @property
    def to_escalate(self) -> list[Scorecard]:
        """The ones serious enough to be escalated rather than reviewed.

        A supplier whose weakest part is below the critical score is
        not a supplier to have a chat with. It is one to put in front
        of somebody who can decide what happens next.
        """
        return [s for s in self.scores if s.verdict == "escalate"]

    @property
    def total_cost_of_poor_performance(self) -> Decimal:
        """What poor performance is costing across the book.

        The cost of the failures only. The money paid above the
        market is not a failure and is not in here.
        """
        return sum(s.total_cost for s in self.scores)

    @property
    def total_price_gap(self) -> Decimal:
        """What is being paid above the market, across the book."""
        return sum(s.price_gap for s in self.scores)

    @property
    def total_spend(self) -> Decimal:
        """Everything spent."""
        return sum(s.annual_spend for s in self.scores)

    @property
    def ranked_by_cost(self) -> list[Scorecard]:
        """The suppliers sorted by what their failures are costing.

        This is the order that matters. The supplier whose lateness is
        costing the most money is the one to deal with first, not the
        one with the lowest score. A supplier scoring badly on 2,000
        pounds of spend is not where the money is.
        """
        return sorted(self.scores, key=lambda s: (-s.total_cost, s.supplier))
