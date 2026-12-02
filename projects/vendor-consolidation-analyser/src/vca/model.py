"""The inputs and the policy: what the business has to tell the tool.

A business buys the same thing from more than one supplier. Office
supplies from three, logistics from two, cloud hosting from four. Each
supplier has its own price per unit, and each supplier offers a lower
price once the business buys enough volume to reach the next tier.

The instinct is "put it all with one and get the tier price". But that is
not free, and it is not always right:

- The **tier price is a cliff**. Buying 100 units at the tier price when
  99 units would have cost less at the old price is a *loss*, and the
  business has paid it without noticing, because the tier price is
  cheaper *per unit*.
- The **saving is not the whole difference**. Moving volume onto a
  supplier usually costs money to move: onboarding, contract, a
  one-off setup fee, and the time the business spends on it.
- The **service levels differ**. The cheapest tier price may come with
  the worst delivery, and the consolidation has to say so.
- The **contract may not allow it**. A minimum spend, a notice period, a
  committed volume.
- And **the supplier being consolidated away may have been cheaper at low
  volume** and dearer at high volume, or the reverse. Which means the
  answer is not one number but a curve.

So the tool answers, for one category: **what does it cost each way, and
which is cheapest.**
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class TierBasis(str, Enum):
    """What the tier threshold is measured in.

    A supplier can discount on the number of units bought in a month, or
    on the money spent with them in a month. They are not the same
    threshold and they are not the same cliff.
    """

    UNITS = "units"
    SPEND = "spend"


class Commitment(str, Enum):
    """What the business is bound by on a supplier."""

    NONE = "none"
    """Nothing: the business can move away freely."""

    MINIMUM_SPEND = "minimum_spend"
    """A minimum spend every month, whether or not it buys anything."""

    COMMITTED_VOLUME = "committed_volume"
    """A volume the business has already paid for."""

    NOTICE = "notice"
    """Notice before the business may leave."""


class Outcome(str, Enum):
    """What the tool says about a category."""

    CONSOLIDATE = "consolidate"
    """One supplier is cheaper, and the way of doing it is open."""

    BLOCKED = "blocked"
    """One supplier would be cheaper, but the business is not allowed to
    do it. The saving is reported anyway, because the price of the rule
    is worth knowing."""

    KEEP = "keep"
    """No way of buying it is cheaper."""


@dataclass(frozen=True)
class Tier:
    """One price band a supplier offers.

    The band starts at `from_units` (or `from_spend`) and runs until the
    next band starts. The band that applies is the last one whose
    threshold the purchase has reached.

    A band with `threshold` of `None` is the band every purchase falls
    into when it has not reached any threshold.
    """

    #: The band this price applies from. `None` means "from the very
    #: first unit", i.e. the band a purchase falls into before it has
    #: reached any threshold.
    threshold: float | None = None

    #: The unit price inside this band.
    unit_price: float = 0.0

    #: The money the business must spend before this band applies, when
    #: the basis is spend. `None` when the basis is units.
    from_spend: float | None = None

    def reached(self, quantity: float, spend: float, basis: TierBasis) -> bool:
        """Whether a purchase has reached this band's threshold."""
        if self.threshold is None:
            return True
        if basis is TierBasis.UNITS:
            return quantity >= self.threshold
        return spend >= self.threshold


@dataclass(frozen=True)
class Supplier:
    """A supplier the business buys a category from.

    The business tells the tool what each supplier charges, what it
    charges at volume, and what it costs to move the volume across.
    """

    name: str

    #: The unit price before any volume discount.
    unit_price: float

    #: The volume bands this supplier offers, cheapest threshold first.
    tiers: tuple[Tier, ...] = ()

    #: What the tier thresholds are measured in.
    tier_basis: TierBasis = TierBasis.UNITS

    #: The one-off cost of moving volume to this supplier: setup,
    #: onboarding, contract, and the business's own time.
    switching_cost: float = 0.0

    #: The smallest quantity the business can buy from this supplier.
    #: A supplier that sells whole cases cannot supply half a case,
    #: and a move that leaves a fraction of a job behind is not a move
    #: anybody can make.
    minimum_order_units: float = 0.0

    #: The money the business must spend with this supplier every month
    #: whether or not it buys anything.
    minimum_spend: float = 0.0

    #: The units the business has already paid for and must keep buying.
    committed_volume: float = 0.0

    #: The days of notice before the business may leave this supplier.
    #: Reported, and it decides whether a move can be made in time.
    notice_days: int = 0

    #: Whether the supplier can be reduced to nothing.
    can_be_removed: bool = True

    #: The delivery performance of this supplier, 0 to 100. Used only to
    #: report the trade-off; never used in the arithmetic.
    service_score: float | None = None

    def band_for(self, quantity: float) -> Tier:
        """The price band a purchase of `quantity` falls into.

        The bands are walked in order and the last one whose threshold
        the purchase has reached is the band it gets. The supplier's own
        price is the band for anything that has reached no threshold.

        When the bands are measured in **spend** rather than units, the
        spend is computed at the supplier's *base* price -- the price
        before any discount. The threshold is a measure of how much the
        business buys, not of how much it pays after the discount, so
        measuring it at the discounted price would make the band
        self-fulfilling: a deeper discount would pull the purchase into
        a band it did not reach.
        """
        spend = quantity * self.unit_price
        chosen = Tier(unit_price=self.unit_price)
        for tier in self.tiers:
            if tier.reached(quantity, spend, self.tier_basis):
                chosen = tier
        return chosen

    def price_at(self, quantity: float) -> float:
        """The unit price this supplier charges for `quantity` units."""
        return self.band_for(quantity).unit_price

    def cost_at(self, quantity: float) -> float:
        """What this supplier charges for `quantity` units."""
        return self.price_at(quantity) * quantity


@dataclass(frozen=True)
class Category:
    """One thing the business buys, from one or more suppliers."""

    name: str

    #: The units the business buys in the period.
    monthly_units: float

    #: The supplier the business buys from, and the units it buys.
    #: A supplier with zero units is not in play.
    suppliers: tuple[tuple[Supplier, float], ...] = ()

    #: Whether the whole category has to be with one supplier. Some
    #: contracts require a single source.
    single_source_required: bool = False

    def total_units(self) -> float:
        """The units the business buys in the period."""
        return sum(units for _, units in self.suppliers)

    def movable_units(self) -> float:
        """The units the business may move between suppliers.

        A supplier's committed volume cannot be moved: it has been paid
        for. So the movable volume is the total less what is committed.
        """
        return sum(
            max(0.0, units - supplier.committed_volume)
            for supplier, units in self.suppliers
        )


@dataclass(frozen=True)
class Policy:
    """What the business has told the tool about how it decides."""

    #: The money by which two ways must differ before the difference is
    #: worth acting on.
    material_amount: float = 0.0

    #: The largest share of a category that may be put with one
    #: supplier. `None` means there is no such rule.
    #: A business that does not want all of its eggs in one basket says
    #: so here, and the tool will price the option and then say it is
    #: not allowed.
    max_single_supplier_share: float | None = None

    #: The days the business needs to move volume across before the
    #: old supplier stops supplying. A move that takes longer than the
    #: notice period leaves a gap, and a gap is not a move.
    move_lead_days: int = 0

    #: The number of periods the business is thinking ahead. A move
    #: that pays for itself in year three has not paid for itself by
    #: the end of year one, and the tool has to compare over the same
    #: period the business is thinking about.
    horizon_months: int = 12


@dataclass(frozen=True)
class Option:
    """One way of buying the category, costed."""

    label: str

    #: What it costs per period, before any switching cost.
    period_cost: float

    #: The one-off cost of getting there.
    switching_cost: float = 0.0

    #: The suppliers this option uses, and the units each supplies.
    allocation: tuple[tuple[Supplier, float], ...] = ()

    #: The units bought with no supplier at all. A gap in service.
    unserved_units: float = 0.0

    #: Why this option is not allowed, when it is not.
    blocked_reason: str | None = None

    #: The supplier this option points at -- the one the business
    #: should be buying from. `None` for the baseline, which points at
    #: nobody because it is what happens already.
    target_supplier: str | None = None

    @property
    def is_allowed(self) -> bool:
        """Whether this option may be used."""
        return self.blocked_reason is None

    def cost_over(self, months: int) -> float:
        """What this option costs over `months` periods.

        The per-period cost for every period, plus the one-off cost of
        the move, which is paid once. Rounded to the penny: money is
        counted in pennies, and a difference of three millionths of a
        penny is not a difference.
        """
        return round(self.period_cost * months + self.switching_cost, 2)

    def saving_over(self, baseline: "Option", months: int) -> float:
        """What this option saves against the baseline over `months`.

        Negative means it costs more.
        """
        return round(baseline.cost_over(months) - self.cost_over(months), 2)

    def payback_months(self, baseline: "Option") -> float | None:
        """How many periods it takes for this option to pay for itself.

        `None` when it never does -- the option costs more every period
        and there is no payback.

        This is the number that decides whether a move is worth making.
        A consolidation that saves 75 a period but costs 5,000 to make
        takes sixty-seven months to pay back, and a business that
        changes supplier every year is not better off.
        """
        per_period = baseline.period_cost - self.period_cost
        if per_period <= 0:
            return None
        if self.switching_cost <= 0:
            return 0.0
        return self.switching_cost / per_period


@dataclass(frozen=True)
class Consolidation:
    """The verdict for one category."""

    category: Category

    #: The way the business buys it today.
    baseline: Option

    #: The ways it could buy it instead, cheapest first.
    options: tuple[Option, ...] = ()

    #: The cheapest allowed option. `None` when nothing is allowed.
    best: Option | None = None

    #: The cheapest option the business is **not** allowed to take.
    #: `None` when nothing was blocked.
    blocked_best: Option | None = None

    #: What the tool says.
    outcome: Outcome = Outcome.KEEP

    #: The saving against the baseline over the horizon. `None` when
    #: nothing is allowed.
    saving: float | None = None

    #: The saving per period, before the one-off cost of the move.
    #: This is the number that says whether the move is worth making,
    #: and it is reported next to the payback.
    saving_per_period: float | None = None

    #: How many periods the move takes to pay for itself. `None` when
    #: it never does.
    payback_months: float | None = None

    #: The supplier the money should go to, when there is one answer.
    recommended_supplier: str | None = None

    #: The service trade-off in the move, when there is one to report.
    #: The money says one supplier and the service scores say another,
    #: and the business has to decide which matters. The tool prices the
    #: money and reports the scores; it does not net them off.
    service_tradeoff: str | None = None

    #: The things the tool could not do, and why.
    caveats: tuple[str, ...] = ()

    #: The number of periods the category was compared over.
    horizon_months: int = 12

    @property
    def has_a_saving(self) -> bool:
        """Whether the best way is cheaper than today."""
        return self.saving is not None and self.saving > 0

    @property
    def blocked_saving(self) -> float | None:
        """What the business would save if the rule were not there.

        `None` when nothing was blocked, or when the blocked option
        would not have saved anything anyway.
        """
        if self.blocked_best is None:
            return None
        return self.blocked_best.saving_over(self.baseline, self.horizon_months)


@dataclass(frozen=True)
class Plan:
    """Every category, costed."""

    consolidations: tuple[Consolidation, ...] = ()

    #: The number of periods the categories were compared over.
    horizon_months: int = 12

    @property
    def total_baseline_cost(self) -> float:
        """What the business spends on the categories today."""
        return sum(c.baseline.period_cost for c in self.consolidations)

    @property
    def total_saving(self) -> float:
        """What the recommended way of buying would save.

        Over the whole horizon, and only the categories the business is
        **allowed** to act on. A category that is blocked is reported
        separately: its saving is real money the business is not going
        to get, and adding it to the total would promise money that
        will not arrive.
        """
        return sum(
            c.saving
            for c in self.consolidations
            if c.outcome is Outcome.CONSOLIDATE and c.saving is not None
        )

    @property
    def total_blocked_saving(self) -> float:
        """What the business would save if it were allowed to.

        The price of the rules that stop it. Useful, and not the same
        number as the saving.
        """
        return sum(
            c.blocked_saving
            for c in self.consolidations
            if c.outcome is Outcome.BLOCKED and c.blocked_saving is not None
        )
