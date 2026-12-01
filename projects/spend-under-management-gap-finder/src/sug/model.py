"""The inputs and the policy: what the business has to tell the tool.

Everything in this module is a *fact about the business* or a *fact
about its spending*. The judgements live in `engine.py`; the reading
lives in `report.py`.

The vocabulary matters here more than in most tools, because the whole
subject is a distinction that businesses routinely blur:

- **spend** is money out;
- a **contract** is an agreement with a supplier about what will be
  bought, at what price, for how long;
- **off-contract** spend is spending that happened without one;
- a **benchmark** is what the same thing costs somebody else, or what
  it cost the business last time;
- the **gap** is the difference between what was paid and what could
  have been paid;
- and **addressable** means there is somewhere to go: another supplier,
  another product, another way of buying it.

A gap that is not addressable is not a saving. It is a number.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Gap(str, Enum):
    """Why a category of spend is not managed.

    The gap decides what has to be done about it, and each kind has a
    different fix. They are listed in the order a business usually
    gets round to them.
    """

    NO_CONTRACT = "no_contract"
    """The business buys this without an agreement, so nobody has
    ever negotiated the price."""

    NO_QUOTE = "no_quote"
    """There is no contract, but the business at least asked around.
    The price was set by whoever answered first."""

    NO_APPROVAL = "no_approval"
    """Anyone can buy this. There is no check on whether the business
    needed it, so the business buys more of it than it should."""

    ABOVE_BENCHMARK = "above_benchmark"
    """The price is known to be higher than it should be -- above the
    business's own benchmark, or above a supplier's -- and it has been
    left alone."""

    TOO_MANY_SUPPLIERS = "too_many_suppliers"
    """The category is spread across so many suppliers that nobody has
    the volume to get a good price out of anybody."""

    NOT_CATEGORISED = "not_categorised"
    """Nobody knows what this spend is. It has never been named, so it
    has never been looked at, so it has never been managed."""


class Verdict(str, Enum):
    """What to do about one category of spend."""

    FIX = "fix"
    """This category is worth bringing under management, and the money
    is there to do it."""

    ACCEPT = "accept"
    """It costs money to manage and the saving does not pay for it."""

    IGNORE = "ignore"
    """Nothing can be done about it, or nothing needs to be."""


@dataclass(frozen=True)
class Benchmark:
    """What the same thing ought to cost.

    A benchmark is only useful if it is the *same thing*. A benchmark
    price from a supplier selling a different product is not a saving
    the business can take -- it is a different purchase.

    The business says which of these it is offering, and the tool
    refuses to treat the weak ones as savings.

    Some spend has no unit price at all. Marketing, rent, a retainer,
    a licence: money that goes out as a lump and is not a number of
    somethings bought. For those the business says what **share** it
    believes is addressable, and the tool works from that share rather
    than inventing a unit price of 1.00 and pretending the lump sum is
    a price per unit. A made-up price produces a made-up gap, and a
    made-up gap on the biggest line in the book is the most expensive
    kind of wrong.
    """

    #: What the thing ought to cost, per the benchmark. Used when the
    #: category has a unit price.
    price: float = 0.0

    #: How good the benchmark is.
    quality: str = "same_product"

    #: How many alternative suppliers could actually supply it. Zero
    #: means there is nowhere to go, and a gap with nowhere to go is
    #: not addressable.
    alternatives: int = 1

    #: The share of the spend the business believes is addressable.
    #: Used when the category has no unit price. `None` means the
    #: business has not said, and the spend cannot be claimed.
    addressable_share: float | None = None

    def __post_init__(self) -> None:
        if self.price < 0:
            raise ValueError("a benchmark price cannot be negative")
        if self.alternatives < 0:
            raise ValueError("there cannot be a negative number of alternatives")
        if self.addressable_share is not None:
            if not 0.0 <= self.addressable_share <= 1.0:
                raise ValueError("an addressable share must be between 0 and 1")


@dataclass(frozen=True)
class Category:
    """A category of things the business buys."""

    #: What the category is called.
    name: str

    #: What the business spends on it in a period.
    annual_spend: float

    #: The price the business actually pays, per unit.
    actual_price: float

    #: The benchmark: what it ought to cost.
    benchmark: Benchmark

    #: Why this category is not managed.
    gap: Gap

    #: How many suppliers the business buys it from.
    supplier_count: int = 1

    #: The share of the spend that happens off-contract. The rest is
    #: under an agreement and is not a gap.
    off_contract_share: float = 1.0

    #: What it would cost to bring this category under management:
    #: the contract, the system, the review. A one-off.
    remediation_cost: float = 0.0

    #: Whether this category is a **lump sum** -- money that goes out in
    #: one piece and is not a number of things bought. Marketing, rent,
    #: a retainer. A lump sum has no unit price, so it cannot have a
    #: price gap; the business says what share of it it believes is
    #: addressable instead.
    lump_sum: bool = False

    def __post_init__(self) -> None:
        if self.annual_spend < 0:
            raise ValueError("spend cannot be negative")
        if self.actual_price < 0:
            raise ValueError("a price cannot be negative")
        if self.supplier_count < 0:
            raise ValueError("there cannot be a negative number of suppliers")
        if not 0.0 <= self.off_contract_share <= 1.0:
            raise ValueError("an off-contract share must be between 0 and 1")
        if self.remediation_cost < 0:
            raise ValueError("remediation cannot cost less than nothing")
        if self.lump_sum and self.actual_price > 0:
            raise ValueError("a lump sum has no unit price")

    @property
    def units(self) -> float:
        """How many of them the business buys in a period."""
        if self.actual_price <= 0:
            return 0.0
        return self.annual_spend / self.actual_price

    @property
    def off_contract_spend(self) -> float:
        """The spend that happened without an agreement."""
        return self.annual_spend * self.off_contract_share

    @property
    def managed_spend(self) -> float:
        """The spend that is already under an agreement."""
        return self.annual_spend - self.off_contract_spend


@dataclass(frozen=True)
class Policy:
    """What the business has told the tool.

    These are facts about the business that cannot be derived from a
    spend report.
    """

    #: The money by which a category must differ before the difference
    #: is worth acting on. A difference below this is not a difference.
    material_amount: float = 5_000.0

    #: The number of periods the business plans ahead. The remediation
    #: is a one-off cost and the saving is a run rate, so they have to
    #: be compared over a period, not against each other.
    horizon_months: int = 12

    #: The share of the price gap the business believes it can
    #: actually take. A benchmark is a reference point, not a promise:
    #: the business will not necessarily get the whole difference, and
    #: a tool that assumes it will is a tool that overstates.
    capture_rate: float = 0.5

    #: The number of suppliers above which a category is spread too
    #: thinly to get a good price out of anybody.
    max_suppliers: int = 3

    def __post_init__(self) -> None:
        if self.material_amount < 0:
            raise ValueError("a material amount cannot be negative")
        if self.horizon_months <= 0:
            raise ValueError("a horizon must be at least one month")
        if not 0.0 <= self.capture_rate <= 1.0:
            raise ValueError("a capture rate must be between 0 and 1")
        if self.max_suppliers < 1:
            raise ValueError("there must be at least one supplier")


@dataclass(frozen=True)
class CategoryVerdict:
    """What the tool worked out about one category."""

    category: Category
    policy: Policy

    #: The money a year the business is paying above the benchmark,
    #: on the spend that is off contract. Zero when the benchmark is
    #: not of the same thing, because then there is no difference
    #: that means anything -- and a number that is then disowned by
    #: the sentence under it is worse than no number at all.
    price_gap: float

    #: The money a year it could save if it managed this category.
    #: Zero when the gap is not addressable.
    addressable_saving: float

    #: Whether the gap can be closed at all -- there is somewhere to
    #: go, and the thing is the same thing.
    addressable: bool

    #: What it would cost to bring the category under management.
    remediation_cost: float

    #: What it would save over the horizon, after the cost of doing
    #: it. Negative when the remediation costs more than it saves.
    saving: float

    #: Whether doing it would pay for itself over the horizon.
    pays_back: bool

    #: The plain-language reason for the verdict.
    reason_text: str

    #: Why the gap cannot be closed, when it cannot. Empty when it
    #: can.
    blocked_reason: str = ""

    @property
    def verdict(self) -> Verdict:
        """What to do about the category as a whole."""
        if self.pays_back and self.saving >= self.policy.material_amount:
            return Verdict.FIX
        if self.addressable_saving > 0:
            return Verdict.ACCEPT
        return Verdict.IGNORE


@dataclass(frozen=True)
class Plan:
    """Every category in the book, and what to do about them."""

    #: The verdicts, most expensive first.
    verdicts: tuple[CategoryVerdict, ...]

    #: The policy the book was run under.
    policy: Policy

    @property
    def total_spend(self) -> float:
        """What the whole book spends in a period."""
        return sum(v.category.annual_spend for v in self.verdicts)

    @property
    def total_off_contract(self) -> float:
        """How much of it happened without an agreement."""
        return sum(v.category.off_contract_spend for v in self.verdicts)

    @property
    def total_addressable(self) -> float:
        """What managing the whole book would save a period."""
        return sum(v.addressable_saving for v in self.verdicts)

    @property
    def total_saving(self) -> float:
        """What managing the whole book would save over the horizon,
        after what it costs to do it.

        This is on the same basis as the per-category savings, so the
        two can be compared without the reader having to think about
        which is which.
        """
        return sum(v.saving for v in self.verdicts)

    @property
    def worth_fixing(self) -> tuple[CategoryVerdict, ...]:
        """The categories the tool says to bring under management."""
        return tuple(v for v in self.verdicts if v.verdict is Verdict.FIX)

    @property
    def worth_fixing_saving(self) -> float:
        """What the categories worth fixing would save, over the horizon.

        This is **not** the same as `total_saving`, and the difference
        matters. `total_saving` is the net over the whole book, so a
        category that costs more to fix than it saves comes off it. The
        list of categories worth fixing is a list of categories worth
        fixing, and a headline that introduces that list must quote the
        sum of the list. A headline that quotes the whole book's net
        beside a list of only the fixing categories tells the reader
        that one of them saves less than the headline says, and the
        reader has no way to tell which one.
        """
        return sum(v.saving for v in self.worth_fixing)
