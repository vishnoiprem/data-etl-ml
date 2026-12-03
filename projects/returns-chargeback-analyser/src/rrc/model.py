"""The inputs and the policy: what the business has to tell the tool.

Everything in this module is a *fact about the business* or a *fact
about the returns and disputes*. The judgements live in `engine.py`; the
reading lives in `report.py`.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Case(str, Enum):
    """What kind of loss this is.

    A return and a chargeback look alike in a report and are nothing
    alike in money. A return brings the goods back. A chargeback takes
    the money and leaves the goods with the customer, so the business
    pays twice: once for the goods and once again in fees.
    """

    RETURN = "return"
    """The customer sent it back and the money went back to them."""

    CHARGEBACK = "chargeback"
    """The card scheme took the money back and the goods never came
    home."""


class Reason(str, Enum):
    """Why the customer sent it back, or disputed the payment.

    The reason decides *who can fix it*. Two returns of the same size
    cost the business different amounts and call for different
    actions, and a tool that adds them together has thrown away the
    only useful thing it knew.
    """

    WRONG_ITEM = "wrong_item"
    """The customer says they were sent the wrong thing. The business's
    problem, and fixable."""

    DAMAGED_IN_TRANSIT = "damaged_in_transit"
    """The goods arrived broken. The carrier's problem, and claimable."""

    NOT_AS_DESCRIBED = "not_as_described"
    """The goods did not match the listing. The business's problem, and
    fixable."""

    ARRIVED_LATE = "arrived_late"
    """The customer took the delivery as a reason. Usually the
    business's problem, and often fixable with a better date."""

    CHANGED_MIND = "changed_mind"
    """The customer simply changed their mind. Nobody's fault, and
    nothing to fix."""

    DUPLICATE = "duplicate"
    """The customer says they never got the first one. The business's
    problem, and fixable."""

    NOT_RECEIVED = "not_received"
    """The customer says it never arrived. Usually the carrier's
    problem, and claimable."""

    FRAUD = "fraud"
    """The customer says they did not authorise the payment. The
    card scheme's problem, and only partly the business's."""

    NO_REASON_GIVEN = "no_reason_given"
    """The customer gave no reason. Nothing can be concluded, and
    nothing can be fixed."""


class Responsibility(str, Enum):
    """Who is responsible for the loss.

    This is what the reason *means*, worked out rather than asked for,
    because the business can argue about reasons and cannot argue about
    arithmetic.
    """

    BUSINESS = "business"
    """The business caused it and can put it right."""

    CARRIER = "carrier"
    """The carrier caused it and it can be claimed."""

    CUSTOMER = "customer"
    """Nobody is at fault and there is nothing to fix."""

    CARD_SCHEME = "card_scheme"
    """The dispute was raised against the business with the card
    scheme, and the business can only fight it."""

    UNKNOWN = "unknown"
    """There is not enough said to say whose it is."""


class Verdict(str, Enum):
    """What to do about one reason."""

    FIX = "fix"
    """This reason is costing enough to be worth putting right."""

    ACCEPT = "accept"
    """It is costing money, but not enough to be worth the fix."""

    IGNORE = "ignore"
    """It costs money the business cannot do anything about, so the
    only sensible thing is to stop fighting it."""


@dataclass(frozen=True)
class Reason_:
    """A reason, and what the business knows about it.

    Named with a trailing underscore because `Reason` is the enum and
    this is one occurrence of it.
    """

    #: Which reason this is.
    reason: Reason

    #: How many of them there were in the period.
    count: int

    #: The money the business gave back for one of them, or had taken
    #: back by the scheme. What the customer paid.
    refund_amount: float

    #: What the goods cost the business to make or buy. For a return
    #: this comes back with the goods (if they can be sold again); for
    #: a chargeback it does not.
    goods_cost: float

    #: The handling cost of dealing with one of them: inspection,
    #: repackaging, putting it back on the shelf.
    handling_cost: float

    #: The postage paid to get it back, or to send it out. A business
    #: that pays the return postage bears this; one that asks the
    #: customer to pay it does not.
    postage_cost: float

    #: Whether the business pays the return postage.
    business_pays_postage: bool = True

    #: Whether the goods that come back can be sold again. A return of
    #: a hygiene item cannot; a return of an unopened box can.
    resaleable: bool = True

    #: The share of the price the business gets back when the goods go
    #: back on the shelf and sell again. A return often sells at less
    #: than it did the first time, and sometimes not at all.
    second_sale_share: float = 0.0

    #: What the business gets back from a third party: a carrier
    #: claim, a restocking fee, postage recovered. `None` means the
    #: business has not said, and the recovery cannot be counted.
    recoverable: float | None = None

    #: The money it would cost to put this reason right: better
    #: packaging, a better description, a better date, a fraud check.
    #: `None` means there is no fix, or none has been said.
    fix_cost: float | None = None

    #: The share of these the fix would stop. A better description
    #: stops most of the wrong-item returns; it does not stop them
    #: all. `None` means the fix has not been said.
    fix_effectiveness: float | None = None

    def __post_init__(self) -> None:
        if self.count < 0:
            raise ValueError("a count cannot be negative")
        if self.refund_amount < 0:
            raise ValueError("a refund cannot be negative")
        if self.goods_cost < 0:
            raise ValueError("the cost of goods cannot be negative")
        if self.handling_cost < 0:
            raise ValueError("a handling cost cannot be negative")
        if self.postage_cost < 0:
            raise ValueError("a postage cost cannot be negative")
        if not 0.0 <= self.second_sale_share <= 1.0:
            raise ValueError("a second sale share must be between 0 and 1")
        if self.recoverable is not None and self.recoverable < 0:
            raise ValueError("a recovery cannot be negative")
        if self.fix_cost is not None and self.fix_cost < 0:
            raise ValueError("a fix cannot cost less than nothing")
        if self.fix_effectiveness is not None:
            if not 0.0 <= self.fix_effectiveness <= 1.0:
                raise ValueError("a fix's effectiveness must be between 0 and 1")


@dataclass(frozen=True)
class Category:
    """A category of things the business sells and gets back."""

    #: What the category is called.
    name: str

    #: The kind of loss this category produces. Every reason in a
    #: category is the same kind, because a return and a chargeback
    #: cost different amounts and mixing them in one line would hide
    #: that.
    case: Case

    #: The reasons, and what is known about them.
    reasons: tuple[Reason_, ...]

    #: What one sale of this category makes the business, over and
    #: above the cost of the goods. This is the margin that is at risk
    #: when the sale does not happen.
    margin_per_sale: float = 0.0

    #: The share of these losses that are won back on average by the
    #: business appealing them: a successful chargeback appeal, a
    #: successful carrier claim.
    appeal_win_rate: float = 0.0

    def __post_init__(self) -> None:
        if self.margin_per_sale < 0:
            raise ValueError("a margin cannot be negative")
        if not 0.0 <= self.appeal_win_rate <= 1.0:
            raise ValueError("an appeal win rate must be between 0 and 1")


@dataclass(frozen=True)
class Policy:
    """What the business has told the tool.

    These are facts about the business that cannot be derived from a
    returns report.
    """

    #: The money by which a reason must differ before the difference is
    #: worth acting on. A difference below this is not a difference.
    material_amount: float = 500.0

    #: The number of months the business plans ahead. The fix is a
    #: one-off cost and the saving is a run rate, so they have to be
    #: compared over a period, not against each other.
    horizon_months: int = 12

    #: Whether the business is willing to spend money fighting a
    #: chargeback at all. Some businesses never do, because the cost of
    #: the fight exceeds the money and the fight upsets the customer.
    fights_chargebacks: bool = True

    def __post_init__(self) -> None:
        if self.material_amount < 0:
            raise ValueError("a material amount cannot be negative")
        if self.horizon_months <= 0:
            raise ValueError("a horizon must be at least one month")


@dataclass(frozen=True)
class ReasonCost:
    """What one reason costs, and what fixing it would be worth.

    **Every figure here is for one period unless its name says
    otherwise.** The horizon figures are named `_over`. The two are
    never mixed: a run rate is not compared against a one-off, and a
    period total is not labelled as a horizon total.
    """

    #: The reason, and what was known about it.
    reason: Reason_

    #: Which kind of loss this is.
    case: Case

    #: Who is responsible, worked out from the reason.
    responsibility: Responsibility

    #: The number of periods the horizon runs for.
    horizon_months: int

    #: The money the business gave back or had taken back.
    refund_total: float

    #: The cost of the goods that came back and can be sold again.
    goods_back: float

    #: The cost of the goods that never came back.
    goods_lost: float

    #: The handling cost.
    handling_total: float

    #: The postage the business paid.
    postage_total: float

    #: The margin on the sales that did not happen.
    margin_lost: float

    #: The margin earned by the second sale of goods that came back.
    second_sale: float

    #: What the business gets back: a carrier claim, a restocking fee,
    #: the second sale.
    recovered: float

    #: What the business gets back from a carrier claim or a restocking
    #: fee that has already been agreed.
    recovered_claimed: float

    #: What the business gets back by winning an appeal.
    recovered_appealed: float

    #: What this reason costs in total, before any recovery.
    gross_cost: float

    #: What this reason costs in one period, after the recovery.
    net_cost: float

    #: What the recovery was worth over and above the loss it
    #: recovered. A carrier that pays more than the goods cost is a
    #: gain, not a negative cost, and it is reported here rather than
    #: being allowed to make the costs go negative.
    recovery_surplus: float

    #: The cost of putting the reason right, once.
    fix_cost: float

    #: The net cost this reason would still cost after the fix, over
    #: the horizon.
    cost_after_fix: float

    #: What fixing it would save over the horizon.
    saving: float

    #: Whether the fix would pay for itself over the horizon.
    pays_back: bool

    #: Whether the business could put this reason right at all.
    #:
    #: A carrier's failure is claimed rather than put right, so there is
    #: nothing for the business to fix. A fraud dispute can be fought,
    #: but only by a business that fights chargebacks. This is the rule
    #: in one place, and it is the *only* place: the engine uses it to
    #: decide whether a fix may be priced at all, and the selector uses
    #: it to decide whether a priced fix may be chosen. Two copies of
    #: the rule would be two chances to get it wrong, and one of them
    #: would be untestable.
    can_be_fixed: bool

    #: The plain-language reason for the verdict.
    reason_text: str

    @property
    def net_cost_over(self) -> float:
        """What this reason costs over the horizon.

        The run rate times the number of periods. It is on the same
        basis as the saving, so the two can be compared.
        """
        return self.net_cost * self.horizon_months

    @property
    def per_unit_net_cost(self) -> float:
        """What one of these costs the business, on average."""
        if self.reason.count <= 0:
            return 0.0
        return self.net_cost / self.reason.count


@dataclass(frozen=True)
class CategoryVerdict:
    """What the tool worked out about one category."""

    category: Category
    policy: Policy

    #: The reasons, costed, most expensive first.
    costs: tuple[ReasonCost, ...]

    #: The money the category costs in one period.
    total_cost: float

    #: The plain-language reason for the verdict.
    reason_text: str

    #: The reason the tool says to fix, when there is one.
    to_fix: ReasonCost | None = None

    @property
    def total_cost_over(self) -> float:
        """What the category costs over the horizon."""
        return self.total_cost * self.policy.horizon_months

    @property
    def verdict(self) -> Verdict:
        """What to do about the category as a whole."""
        if self.to_fix is not None:
            return Verdict.FIX
        if any(c.net_cost > 0 for c in self.costs):
            return Verdict.ACCEPT
        return Verdict.IGNORE

    @property
    def total_saving(self) -> float:
        """What fixing the category's reasons would save over the
        horizon.

        Only the reasons the tool says to fix. A reason that costs
        money but is not worth fixing has no saving to book, and
        counting it would put money in the total that the business was
        never told it could have.
        """
        if self.to_fix is None:
            return 0.0
        return self.to_fix.saving

    @property
    def candidate_fixes(self) -> tuple[ReasonCost, ...]:
        """Every fix that is worth doing, best first.

        The tool names **one** reason to put right -- the one that saves
        the most -- because a business wants to be told what to do
        first. But a category can have more than one fix that pays for
        itself, and the business asked about all of them. Silently
        dropping the second one because it is not the *best* one would
        leave it with a price list and no way to know what the other
        one is worth.

        Only fixes that are worth doing are here. The ones that are
        not are in `rejected_fixes`, where the business is told what
        they would cost and why they were turned down.
        """
        material = self.policy.material_amount
        return tuple(
            c
            for c in self.costs
            if c.can_be_fixed
            and c.pays_back
            and c.saving >= material
        )

    @property
    def rejected_fixes(self) -> tuple[ReasonCost, ...]:
        """The reasons that could be put right but are not worth it.

        A fix the business can make and that is **not worth doing**. The
        business asked what it would cost, and the answer is not
        "nothing" -- it is a number, and a reason for turning it down.

        "Not worth doing" covers two kinds of fix, and both have to be
        here:

        - a fix that does **not pay for itself**: it costs more than it
          saves over the horizon.
        - a fix that pays for itself, but by so little that it is not a
          difference. A fix that saves 849 against a cost of 9,000
          comes out ahead on paper, but the business was told it has to
          matter by the material amount, and here it does not. Leaving
          it out would say the business had no other option, when in
          fact the tool has already priced it and found it wanting.

        A carrier's loss is not in here: there is no fix to turn down,
        there is a claim to make, and showing a rejected fix for it
        would be asking the business to spend money on something it
        does not control.
        """
        material = self.policy.material_amount
        return tuple(
            c
            for c in self.costs
            if c.fix_cost > 0
            and c.can_be_fixed
            and not (c.pays_back and c.saving >= material)
        )


@dataclass(frozen=True)
class Plan:
    """Every category in the book, and what to do about them."""

    #: The verdicts, most expensive first.
    verdicts: tuple[CategoryVerdict, ...]

    #: The policy the book was run under.
    policy: Policy

    @property
    def total_cost(self) -> float:
        """What the whole book costs in one period."""
        return sum(v.total_cost for v in self.verdicts)

    @property
    def total_cost_over(self) -> float:
        """What the whole book costs over the horizon."""
        return sum(v.total_cost_over for v in self.verdicts)

    @property
    def total_saving(self) -> float:
        """What fixing the book would save over the horizon.

        This is on the same basis as `total_cost_over`, so the two can
        be compared without the reader having to think about which is
        which.
        """
        return sum(v.total_saving for v in self.verdicts)

    @property
    def worth_fixing(self) -> tuple[CategoryVerdict, ...]:
        """The categories the tool says to put right, best first."""
        return tuple(v for v in self.verdicts if v.verdict is Verdict.FIX)
