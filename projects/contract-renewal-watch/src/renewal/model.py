"""The contracts coming up for renewal, and what to do about them.

Every business buys things on a contract: a supplier, a landlord, a
software house, a telecoms provider. Almost every one of those
contracts renews automatically unless somebody says otherwise, and
almost every one of them gets more expensive at renewal.

The money leaks out quietly:

- The **notice deadline** passes and the contract renews itself at a
  higher price. Nobody decided to pay more; nobody decided anything.
- The supplier's **increase at renewal** is larger than the increase
  in the market, so accepting it means paying above what the same
  thing costs elsewhere.
- The contract renews **early**, before the buyer had a chance to
  look at it, and the notice window is shorter than the amount of
  time it takes to get a decision made.

So the job is to work out, for each contract: **when has to be decided,
by when, what will it cost if nothing is done, and what should the
buyer be arguing for.**

The pieces:

- `Contract`: one contract and what it costs
- `RenewalPolicy`: the buyer's own rules
- `RenewalAssessment`: what has to happen, and when
- `RenewalWatch`: the whole book
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Contract:
    """One contract the business is on."""

    supplier: str
    #: What the contract is for.
    service: str
    #: What it costs now, over the year.
    current_annual_cost: Decimal
    #: The date the current contract runs out and the renewal starts.
    renews_on: date
    #: How many days before the renewal the buyer has to say whether
    #: they are going to renew or not. Zero means there is no notice
    #: period and the contract renews whatever happens.
    notice_days: int = 30
    #: The increase the supplier will ask for at renewal, as a share.
    #: This is what happens if the buyer does nothing.
    expected_increase: Decimal = Decimal("0.05")
    #: The price the same service costs elsewhere, over the year. The
    #: buyer's own benchmark, from a quote or from a competitor's
    #: price list. None when the buyer does not know.
    market_price: Decimal | None = None
    #: Whether the contract can be left at the end of the term.
    can_exit: bool = True
    #: The cost of leaving. Switching suppliers costs money, and
    #: sometimes a great deal of it.
    exit_cost: Decimal = Decimal("0")
    #: How many days it takes to move to another supplier. A contract
    #: that renews before this is done is a contract that cannot be
    #: left in time.
    switching_days: int = 0
    #: The supplier's score on service, out of 100.
    service_score: float = 100.0
    notes: str = ""


@dataclass(frozen=True)
class RenewalPolicy:
    """The buyer's own rules."""

    #: The number of days before the renewal that the buyer wants to
    #: have decided. A decision made later than this is a decision
    #: made under pressure.
    target_decision_days: int = 60
    #: The increase above the market that the buyer is willing to
    #: accept without arguing. Anything above this is worth a
    #: conversation.
    acceptable_over_market: Decimal = Decimal("0.05")
    #: The increase at renewal that is worth walking away over, if
    #: the supplier will not move.
    walk_away_increase: Decimal = Decimal("0.15")
    #: The smallest annual cost worth spending time on. A contract
    #: that renews for 300.00 is not worth a meeting.
    minimum_value: Decimal = Decimal("5000.00")


@dataclass(frozen=True)
class Urgency:
    """How soon the decision has to be made."""

    #: The date the notice has to be given by.
    notice_deadline: date
    #: How many days there are until it.
    days_to_deadline: int
    #: Whether the deadline has already passed.
    overdue: bool
    #: The date the buyer wanted to have decided by.
    target_date: date

    @property
    def label(self) -> str:
        """How urgent it is, in words."""
        if self.overdue:
            return "overdue"
        if self.days_to_deadline <= 14:
            return "urgent"
        if self.days_to_deadline <= 30:
            return "soon"
        return "not yet"

    @property
    def days_late(self) -> int:
        """How many days the deadline has passed by."""
        return max(-self.days_to_deadline, 0)

    @property
    def has_passed_but_not_renewed(self) -> bool:
        """Whether the notice has closed but the contract has not yet
        started again.

        The notice window closing is not the same as the contract
        renewing. The renewal is the date the new term starts. A
        contract whose notice closed a fortnight ago has not renewed
        yet, but the price has already been committed.
        """
        return self.overdue


@dataclass
class RenewalAssessment:
    """What has to happen for one contract, and what it is worth."""

    contract: Contract
    policy: RenewalPolicy
    urgency: Urgency
    #: What the contract will cost if nothing is done.
    renewal_cost: Decimal = Decimal("0")
    #: The increase as a share, if nothing is done.
    increase: Decimal = Decimal("0")
    #: What the buyer should be arguing for.
    target_cost: Decimal = Decimal("0")
    #: The money at stake, against the market.
    market_gap: Decimal = Decimal("0")
    #: What to do.
    action: str = "review"
    #: Why.
    reasons: list[str] = field(default_factory=list)

    @property
    def supplier(self) -> str:
        return self.contract.supplier

    @property
    def service(self) -> str:
        return self.contract.service

    @property
    def current_cost(self) -> Decimal:
        return self.contract.current_annual_cost

    @property
    def annual_increase(self) -> Decimal:
        """The extra money a year, if nothing is done."""
        return self.renewal_cost - self.contract.current_annual_cost

    @property
    def is_actionable(self) -> bool:
        """Whether this contract is worth spending time on."""
        return self.contract.current_annual_cost >= self.policy.minimum_value


@dataclass
class RenewalWatch:
    """The whole book of contracts coming up for renewal."""

    contracts: list[RenewalAssessment] = field(default_factory=list)
    policy: RenewalPolicy = field(default_factory=RenewalPolicy)
    as_of: date = field(default_factory=date.today)

    @property
    def urgent(self) -> list[RenewalAssessment]:
        """The ones where the deadline is close or has passed."""
        return [
            a for a in self.contracts if a.urgency.overdue or a.urgency.days_to_deadline <= 30
        ]

    @property
    def total_at_stake(self) -> Decimal:
        """The money at stake across every contract.

        The increase each contract would take if nothing were done.
        These are the same thing for every contract, so adding them
        up says something.
        """
        return sum(a.annual_increase for a in self.contracts)

    @property
    def total_market_gap(self) -> Decimal:
        """What the buyer is paying above the market, across the book."""
        return sum(a.market_gap for a in self.contracts)

    @property
    def recoverable_gap(self) -> Decimal:
        """The gap above the market that the buyer can still argue about.

        The contracts whose notice window has closed are not in here,
        because the price on those is already committed and arguing
        about it now only changes the next term. This is the money
        that a phone call to the supplier could still take back.
        """
        return sum(
            a.market_gap
            for a in self.contracts
            if not a.urgency.overdue and a.market_gap > 0
        )

    @property
    def committed_gap(self) -> Decimal:
        """The gap above the market on the contracts that have already
        committed to a price.

        This money is gone. It is shown so that the next term can be
        negotiated from a known starting point, and not so that it can
        be added to the money that can still be saved.
        """
        return sum(
            a.market_gap for a in self.contracts if a.urgency.overdue and a.market_gap > 0
        )

    @property
    def by_action(self) -> dict[str, list[RenewalAssessment]]:
        """The contracts, grouped by what to do about them."""
        groups: dict[str, list[RenewalAssessment]] = {}
        for assessment in self.contracts:
            groups.setdefault(assessment.action, []).append(assessment)
        return groups
