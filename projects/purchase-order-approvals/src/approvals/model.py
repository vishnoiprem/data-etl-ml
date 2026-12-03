"""Purchase orders, and who has to approve them.

Every business buys things through purchase orders, and every business
has rules about who signs them off. A small order goes to the budget
holder. A big one goes to the budget holder and then to finance. A
purchase from a supplier that has been a problem goes to somebody
higher up, whatever it costs.

The trouble is that the rules are spread across a policy document, a
delegation of authority, and what people happen to know about which
supplier is trouble. So an order gets raised, and it sits. Nobody is
sure who has to approve it, so nobody does. Meanwhile the supplier is
waiting and the goods are late.

The job here is to work out, for each order:

- **the approval chain** — who has to approve it, in what order
- **where it is** — what stage it has reached, and what it is waiting for
- **how long it has been waiting** — and therefore which orders are stuck
- **what it is worth** — the value at risk in the ones that are stuck

The pieces:

- `PurchaseOrder`: one order
- `ApprovalPolicy`: the buyer's own rules
- `ApprovalStep`: one approver and what they have to do
- `OrderAssessment`: the chain, where it is, and what it is worth
- `ApprovalQueue`: the whole book
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Supplier:
    """Somebody the business buys from."""

    name: str
    #: How much the business depends on this supplier. A supplier
    #: that supplies something nobody else does is hard to say no to.
    criticality: int = 1
    #: Whether this supplier has been a problem — late, wrong, or
    #: difficult. A problem supplier needs somebody senior to look at
    #: the order, because the alternative to approving it is not
    #: switching supplier.
    risky: bool = False
    #: Whether the supplier is already on the approved list. An order
    #: for a supplier nobody has vetted needs a different route.
    approved: bool = True


@dataclass(frozen=True)
class PurchaseOrder:
    """One order, waiting to be signed off."""

    reference: str
    #: What is being bought.
    description: str
    #: The department the money is coming from.
    department: str
    #: What it costs.
    amount: Decimal
    #: Who raised it.
    raised_by: str
    #: When it was raised.
    raised_on: date
    #: The supplier it is for.
    supplier: str
    #: Whether this order breaks the buyer's own policies — split
    #: purchases, a single quote over the limit, a rush order.
    policy_breaches: tuple[str, ...] = ()

    @property
    def is_split_purchase(self) -> bool:
        """Whether this order is one of several for the same thing."""
        return "split purchase" in self.policy_breaches

    @property
    def is_single_quote(self) -> bool:
        """Whether this order was priced from one quote only."""
        return "single quote" in self.policy_breaches

    @property
    def is_rush(self) -> bool:
        """Whether this order has to be bought now."""
        return "rush order" in self.policy_breaches


@dataclass(frozen=True)
class ApprovalPolicy:
    """The buyer's own rules."""

    #: Orders up to this go to the budget holder alone.
    department_limit: Decimal = Decimal("5000.00")
    #: Orders above this also need finance.
    finance_limit: Decimal = Decimal("50000.00")
    #: Orders above this need the director.
    director_limit: Decimal = Decimal("200000.00")
    #: How long an approval may sit before it is worth chasing.
    chase_after_days: int = 3
    #: The smallest order worth a chase. An order below this is not
    #: worth anybody's attention however long it has been waiting.
    chase_value: Decimal = Decimal("5000.00")
    #: The number of quotes an order above this needs.
    quote_threshold: Decimal = Decimal("10000.00")


@dataclass(frozen=True)
class ApprovalStep:
    """One approver, and what they have to do."""

    role: str
    #: The person who currently holds the role, if it is known.
    person: str = ""
    #: What the approver has to do.
    required: bool = True

    @property
    def is_done(self) -> bool:
        """Whether this step has been signed off."""
        return False


@dataclass
class OrderAssessment:
    """What has to happen to one order, and what it is worth."""

    order: PurchaseOrder
    policy: ApprovalPolicy
    #: The day the question was asked. The age of an order is measured
    #: from the day it was raised to this day, and nowhere else.
    as_of: date = field(default_factory=date.today)
    #: The chain, in the order it has to happen.
    chain: list[ApprovalStep] = field(default_factory=list)
    #: Which step the order is waiting at.
    current_step: int = 0
    #: Whether the order has been approved all the way through.
    approved: bool = False
    #: Whether the order has been turned down.
    rejected: bool = False
    #: Why it needs the approvers it needs.
    reasons: list[str] = field(default_factory=list)

    @property
    def reference(self) -> str:
        return self.order.reference

    @property
    def amount(self) -> Decimal:
        return self.order.amount

    @property
    def department(self) -> str:
        return self.order.department

    @property
    def supplier(self) -> str:
        return self.order.supplier

    @property
    def waiting_on(self) -> str:
        """Who the order is sitting with."""
        if self.approved or self.rejected:
            return "nobody"
        if self.current_step >= len(self.chain):
            return "nobody"
        step = self.chain[self.current_step]
        return step.person or step.role

    @property
    def waiting_on_role(self) -> str:
        """Which role the order is sitting with."""
        if self.approved or self.rejected:
            return ""
        if self.current_step >= len(self.chain):
            return ""
        return self.chain[self.current_step].role

    @property
    def steps_done(self) -> int:
        """How many approvers have signed off."""
        return self.current_step

    @property
    def days_waiting(self) -> int:
        """How long the order has been waiting."""
        return max((self.as_of - self.order.raised_on).days, 0)

    @property
    def is_pending(self) -> bool:
        """Whether the order has not been decided."""
        return not self.approved and not self.rejected

    @property
    def is_stuck(self) -> bool:
        """Whether the order has been waiting too long.

        Waiting too long is a fact about the clock. Whether it is
        worth anybody's attention is a separate question, and a small
        order waiting a fortnight is not worth a chase.
        """
        return self.is_pending and self.days_waiting > self.policy.chase_after_days

    @property
    def is_actionable(self) -> bool:
        """Whether this order is worth somebody's time.

        This is a separate question from whether it has been waiting
        too long. A four-thousand-pound order that has been waiting a
        fortnight is late, and is not worth a chase.
        """
        return self.order.amount >= self.policy.chase_value

    @property
    def is_worth_chasing(self) -> bool:
        """Whether the order is both stuck and worth chasing.

        This is the list somebody actually works down. An order that
        has been waiting a long time but is worth nothing is not on it,
        and neither is one that was raised today.
        """
        return self.is_stuck and self.is_actionable


@dataclass
class ApprovalQueue:
    """The whole book of orders waiting to be approved."""

    orders: list[OrderAssessment] = field(default_factory=list)
    policy: ApprovalPolicy = field(default_factory=ApprovalPolicy)
    as_of: date = field(default_factory=date.today)

    @property
    def pending(self) -> list[OrderAssessment]:
        """The orders that have not been decided."""
        return [a for a in self.orders if not a.approved and not a.rejected]

    @property
    def approved(self) -> list[OrderAssessment]:
        return [a for a in self.orders if a.approved]

    @property
    def stuck(self) -> list[OrderAssessment]:
        """The ones that have been waiting too long."""
        return [a for a in self.pending if a.is_stuck]

    @property
    def urgent(self) -> list[OrderAssessment]:
        """The ones that are both stuck and worth chasing."""
        return [a for a in self.orders if a.is_worth_chasing]

    @property
    def total_pending_value(self) -> Decimal:
        """What the pending orders are worth."""
        return sum(a.amount for a in self.pending)

    @property
    def total_stuck_value(self) -> Decimal:
        """What the stuck orders are worth."""
        return sum(a.amount for a in self.stuck)

    @property
    def total_urgent_value(self) -> Decimal:
        """What the orders worth chasing are worth."""
        return sum(a.amount for a in self.urgent)

    @property
    def by_role(self) -> dict[str, list[OrderAssessment]]:
        """The pending orders, grouped by who is holding them."""
        groups: dict[str, list[OrderAssessment]] = {}
        for assessment in self.pending:
            groups.setdefault(assessment.waiting_on_role, []).append(assessment)
        return groups

    @property
    def by_department(self) -> dict[str, list[OrderAssessment]]:
        """The pending orders, grouped by department."""
        groups: dict[str, list[OrderAssessment]] = {}
        for assessment in self.pending:
            groups.setdefault(assessment.department, []).append(assessment)
        return groups
