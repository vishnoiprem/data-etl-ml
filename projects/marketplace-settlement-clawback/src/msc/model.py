"""The inputs: the sellers, the orders, the settlement lines, and the policy.

A marketplace earns commission on every sale, holds seller funds until a
payout window opens, and collects payment-processing fees from the buyer.
Every settlement period produces a set of settlement lines -- one per
order, per fee, per payout, per refund. Some of those lines do not add
up.

The money is already in the platform's hands. That is what makes this a
different problem from chasing a debtor: the platform is not asking
somebody else for money, it is working out what it already has and
never collected -- or took and should not have.

This package works out which settlement lines leak money, what the best
recovery route is for each leak, and files it.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class OrderStatus(str, Enum):
    """What happened to an order.

    These are not all the same thing and the difference is the whole
    point of the tool. An order that settled normally is what the
    platform earns commission on. An order that was refunded is money
    that has to go back, and a commission charged on it is money the
    platform took on a sale it gave back. A partially refunded order is
    the awkward one: the commission base has to be net of the refund,
    and a platform that charges on the gross has over-charged the
    seller.
    """

    #: The order settled normally.
    SETTLED = "settled"

    #: The order was refunded in full.
    REFUNDED = "refunded"

    #: The order was part-refunded. It settled, but not for the whole
    #: gross amount.
    PARTIALLY_REFUNDED = "partially_refunded"

    #: The order is in dispute. The platform will have to answer for
    #: the charge, which is a different cost from raising a clawback.
    DISPUTED = "disputed"

    #: The order was cancelled. Nothing settled, so nothing is owed.
    CANCELLED = "cancelled"

    @property
    def name(self) -> str:
        """The status as a reader would say it."""
        return _STATUS_NAMES[self]


class LineKind(str, Enum):
    """What a settlement line is.

    The kind decides what the line is judged against. A commission is
    judged against the commission schedule, a processing fee against
    the fee rule, a payout against the payout SLA.
    """

    #: Commission the platform charged the seller.
    COMMISSION = "commission"

    #: A payment-processing fee the platform charged.
    PROCESSING_FEE = "processing_fee"

    #: Money paid out to the seller.
    SELLER_PAYOUT = "seller_payout"

    #: Money taken back off the seller -- a refund clawback.
    REFUND_CLAWBACK = "refund_clawback"

    #: A fee charged for a late payout.
    LATE_PAYOUT_FEE = "late_payout_fee"

    #: A debit with no order behind it.
    ORPHAN_DEBIT = "orphan_debit"


class LeakKind(str, Enum):
    """The kind of money that has gone missing.

    This is what the reader sees first, because "what kind of mistake is
    this" is the first question anybody asks about a settlement
    difference.
    """

    #: Commission charged at the wrong tier.
    COMMISSION_TIER = "commission_tier"

    #: Commission charged on the gross rather than net of a refund.
    COMMISSION_BASE = "commission_base"

    #: Commission charged on an order that was refunded in full.
    COMMISSION_ON_REFUND = "commission_on_refund"

    #: Commission the platform earned and never charged at all.
    COMMISSION_MISSING = "commission_missing"

    #: A processing fee charged on an order that was refunded in full.
    PROCESSING_FEE_REFUNDED = "processing_fee_refunded"

    #: The same processing fee charged twice on one order.
    PROCESSING_FEE_DUPLICATE = "processing_fee_duplicate"

    #: A processing fee charged on the gross rather than net.
    PROCESSING_FEE_BASE = "processing_fee_base"

    #: A refund the platform issued and did not claw back.
    REFUND_CLAWBACK_MISSING = "refund_clawback_missing"

    #: A clawback the platform raised that it had no fee to back.
    REFUND_CLAWBACK_UNBACKED = "refund_clawback_unbacked"

    #: A late-payout fee the platform earned and never charged.
    LATE_PAYOUT_FEE_MISSING = "late_payout_fee_missing"

    #: A late-payout fee the platform had no right to charge.
    LATE_PAYOUT_FEE_UNWORTHY = "late_payout_fee_unworthy"

    #: A debit with no matching order.
    ORPHAN_DEBIT = "orphan_debit"

    @property
    def name(self) -> str:
        """The kind as a reader would say it."""
        return _LEAK_NAMES[self]


class Route(str, Enum):
    """The best way to recover one leak.

    The route decides what it costs to recover the money. A clawback
    against a seller costs money to raise and the money may not come
    back. A credit to a seller costs nothing at all. And some leaks
    must not be touched until somebody has looked at them.
    """

    #: Take the money off the seller's next payout.
    CLAWBACK = "clawback"

    #: Credit the money back to the seller. Free, and it is the right
    #: answer whenever the platform is the one that is wrong.
    CREDIT = "credit"

    #: The platform over-charged and the seller has disputed it. The
    #: platform has to answer for the charge.
    DISPUTE = "dispute"

    #: Look at it before touching a seller. An orphan debit may be the
    #: platform's own error.
    INVESTIGATE = "investigate"

    #: Real money, but not worth the cost of getting it.
    LEAVE_ALONE = "leave_alone"

    #: The window has shut. It cannot be recovered at all.
    WRITE_OFF = "write_off"


class Direction(str, Enum):
    """Who the money belongs to.

    The sign of the leak is not the sign of the money. A tier mistake
    can leave the platform out of pocket (it under-charged) or the
    seller out of pocket (it over-charged), and the two want opposite
    treatments: one is a clawback, the other is a credit.
    """

    #: The platform is owed this money -- it earned it and never took it.
    PLATFORM_OWED = "platform_owed"

    #: The seller is owed this money -- the platform took it by mistake.
    SELLER_OWED = "seller_owed"

    #: Nobody knows yet. An orphan debit might be either.
    UNKNOWN = "unknown"


class Severity(str, Enum):
    """How much a leak is worth worrying about."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


class TierReassessment(str, Enum):
    """When a seller's commission tier is re-checked.

    The schedule is a set of revenue bands. The question is when the
    platform works out which band a seller is in, and that changes what
    a settlement line is judged against.
    """

    #: The band is worked out once, at the end of the period, and
    #: applies to every order in it.
    PERIOD_END = "period_end"

    #: The band is re-checked at each order, on the revenue to date.
    ORDER_BY_ORDER = "order_by_order"


@dataclass(frozen=True, slots=True)
class Seller:
    """One seller on the marketplace.

    The platform's own notes live here. The tool does not trust the
    seller's stated band for anything that matters -- the band is
    worked out from the orders in the period, because that is the same
    place the commission charge is measured from.
    """

    #: The marketplace's own reference for the seller.
    seller_id: str

    #: The seller's name, as the platform shows it.
    name: str

    #: The band the seller is on, per the platform's own records.
    stated_tier: str = ""

    #: When the seller joined the marketplace.
    joined_on: date | None = None

    #: How the seller is paid.
    payout_method: str = "bank_transfer"

    #: Notes the platform keeps about the seller.
    relationship_notes: str = ""

    #: Whether the seller has already been credited back a refund.
    #: A clawback against this seller for that refund would be taking
    #: the money back twice.
    refund_already_credited: bool = False

    #: Whether the seller has raised a dispute.
    has_open_dispute: bool = False


@dataclass(frozen=True, slots=True)
class Order:
    """One order on the marketplace.

    The order is the source of truth for everything the settlement
    lines are judged against. A settlement line says what the platform
    *did*; the order says what it *should have done*. Where they
    disagree, the order wins, and the difference is the leak.
    """

    #: The marketplace's own reference for the order.
    order_id: str

    #: The seller the order belongs to.
    seller_id: str

    #: The buyer who placed the order.
    buyer_id: str

    #: When the order was placed.
    order_date: date

    #: The order's gross amount, before any refund.
    gross_amount: float

    #: What happened to it.
    status: OrderStatus

    #: The settlement period the order settles in. One tool run reviews
    #: one period.
    period: str = ""

    #: How much was refunded. Zero unless the status says so.
    refunded_amount: float = 0.0

    #: Whether the platform itself put a hold on this seller's payout.
    #: A payout that is late because of a platform risk hold is the
    #: platform's own fault, and the platform may not charge the
    #: seller for it.
    platform_hold: bool = False

    #: Why the platform held it. Purely so the report can say so.
    hold_reason: str = ""


@dataclass(frozen=True, slots=True)
class SettlementLine:
    """One line in a settlement period.

    A line says what the platform *did*. The order it points at says
    what it *should have done*. Every line carries the detail its kind
    needs to be judged: the tier a commission was charged at, the basis
    a processing fee was charged on, how many days a payout was late.
    """

    #: The marketplace's own reference for the settlement line.
    line_id: str

    #: What the line is.
    kind: LineKind

    #: The seller the line belongs to.
    seller_id: str

    #: The amount, signed the way the platform's books sign it:
    #: positive is money the platform holds, negative is money the
    #: platform owes the seller.
    amount: float

    #: When the line posted.
    posted_on: date

    #: The settlement period the line belongs to. One tool run reviews
    #: one period.
    period: str

    #: The order the line is about, if any. An orphan debit has none.
    order_id: str | None = None

    #: The commission tier the platform charged, for a commission line.
    tier_applied: float | None = None

    #: The amount the platform charged the commission on, for a
    #: commission line. Compared against the order's net amount.
    commission_base: float | None = None

    #: The amount the processing fee was charged on, for a fee line.
    fee_basis: float | None = None

    #: How many days the payout was late, for a payout line.
    days_late: int | None = None

    #: How many days a late fee was charged for, for a fee line.
    fee_days: int | None = None


@dataclass(frozen=True, slots=True)
class Policy:
    """The marketplace's own assumptions.

    These are the numbers the platform sets, not the numbers anybody
    else sets, and every one of them has to be read by the engine. A
    setting that changes nothing is a setting that lies to the reader.
    """

    #: The commission schedule. A list of ``(revenue_floor, rate)``
    #: pairs, cheapest rate last. The band a seller is in is the one
    #: whose floor the seller's revenue reaches or passes.
    commission_tiers: tuple[tuple[float, float], ...] = (
        (0.0, 0.15),
        (10_000.0, 0.12),
        (50_000.0, 0.09),
    )

    #: When the tier is re-checked.
    tier_reassessment: TierReassessment = TierReassessment.PERIOD_END

    #: How many days the platform holds a seller's money before the
    #: payout is due.
    payout_delay_days: int = 7

    #: How many days of lateness the platform lets go before it may
    #: charge a late-payout fee at all.
    late_payout_grace_days: int = 2

    #: The share of a late payout charged as a late-payout fee, for
    #: each day the payout is late.
    late_payout_fee_pct: float = 0.005

    #: The payment-processing fee, as a share of the order amount.
    processing_fee_pct: float = 0.03

    #: The payment-processing fee's flat part, on top of the share.
    processing_fee_flat: float = 0.30

    #: How long a seller has to dispute a settlement line. Past this
    #: the platform cannot claw anything back, so the money is gone.
    dispute_window_days: int = 30

    #: What it costs to assemble the evidence for a dispute.
    evidence_pack_cost: float = 35.0

    #: What it costs to raise a clawback against a seller.
    clawback_cost: float = 60.0

    #: The floor under which a clawback is not worth raising.
    smallest_clawback_worth_raising: float = 25.0

    #: The value bands the severity is cut at.
    critical_value: float = 500.0
    high_value: float = 200.0
    medium_value: float = 75.0

    #: The date the review is done as at.
    as_at: date | None = None


@dataclass(frozen=True, slots=True)
class Book:
    """The marketplace's settlement book for one period.

    One book is one settlement period. The platform's whole history is
    not in here on purpose: a leak from a period that closed three
    months ago is not something the platform can claw back, and
    counting it would put the same money in the report twice.
    """

    #: The settlement period being reviewed.
    period: str

    #: The sellers the period's lines belong to.
    sellers: tuple[Seller, ...] = ()

    #: The orders that settled in the period.
    orders: tuple[Order, ...] = ()

    #: The settlement lines posted in the period.
    lines: tuple[SettlementLine, ...] = ()

    #: The marketplace's own assumptions.
    policy: Policy = field(default_factory=Policy)

    def seller(self, seller_id: str) -> Seller | None:
        """The seller with this id, if the marketplace has one."""
        for seller in self.sellers:
            if seller.seller_id == seller_id:
                return seller
        return None

    def order(self, order_id: str) -> Order | None:
        """The order with this id, if the book has one."""
        for order in self.orders:
            if order.order_id == order_id:
                return order
        return None

    def lines_for_order(self, order_id: str) -> tuple[SettlementLine, ...]:
        """The settlement lines posted against one order."""
        return tuple(line for line in self.lines if line.order_id == order_id)

    def lines_of_kind(self, kind: LineKind) -> tuple[SettlementLine, ...]:
        """The settlement lines of one kind."""
        return tuple(line for line in self.lines if line.kind is kind)


@dataclass(frozen=True, slots=True)
class Leak:
    """One leak: what it is, what it is worth, and what to do about it.

    The gross leak is the money that is wrong. The cost is what it
    costs to get it back. The net is what is left. The row prints the
    gross leak, and the severity is cut on the gross leak, because the
    reader's question is "how much money is this".
    """

    #: The settlement line the leak is about.
    line_id: str

    #: What kind of leak it is.
    kind: LeakKind

    #: The order the leak is about, if any.
    order_id: str | None

    #: The seller the leak is against.
    seller_id: str

    #: The settlement period the leak belongs to.
    period: str

    #: The money that is wrong.
    gross_leak: float

    #: What it costs to recover it.
    cost: float

    #: The best recovery route.
    route: Route

    #: Who the money belongs to.
    direction: Direction

    #: How much the leak is worth worrying about. The engine cuts this
    #: once, at the end, on the gross leak.
    severity: Severity = Severity.NONE

    #: Why this is a leak.
    reason_text: str = ""

    #: What to do about it.
    action_text: str = ""

    #: The status of the order the leak is about.
    status: OrderStatus | None = None

    #: Extra figures the block prints, in the order they print.
    detail: tuple[tuple[str, float], ...] = ()

    @property
    def money_at_stake(self) -> float:
        """What the reader weighs this leak by.

        This is the gross leak, and it is the same figure the row
        prints, the same figure the severity is cut on, and the same
        figure the totals add up. It is never the net: the net is what
        is left after the cost of recovering it, and a leak is worth
        worrying about whether or not it is cheap to fix.
        """
        return self.gross_leak

    @property
    def net_recoverable(self) -> float:
        """What is left after the cost of recovering it."""
        return self.gross_leak - self.cost

    @property
    def what_is_wrong(self) -> str:
        """What this leak is, in words.

        Two kinds of leak can sit on either a refunded order or a
        cancelled one, and for those the label has to follow the
        order's status. "Commission charged on a refunded order" is
        not what happened to a cancelled order: the sale never
        happened at all, and a reader who is told otherwise cannot
        tell from the block whether the platform is charging the
        seller for something real.

        The kind's own name is the wording for the refunded case,
        which is the commoner of the two, and the cancelled case is
        spelled out here.
        """
        if self.status is OrderStatus.CANCELLED:
            if self.kind is LeakKind.COMMISSION_ON_REFUND:
                return "commission charged on a cancelled order"
            if self.kind is LeakKind.PROCESSING_FEE_REFUNDED:
                return "processing fee charged on a cancelled order"
        return self.kind.name


#: What each order status is called, in words.
_STATUS_NAMES = {
    OrderStatus.SETTLED: "settled",
    OrderStatus.REFUNDED: "refunded",
    OrderStatus.PARTIALLY_REFUNDED: "partially refunded",
    OrderStatus.DISPUTED: "disputed",
    OrderStatus.CANCELLED: "cancelled",
}

#: What each kind of leak is called, in words.
#:
#: Two of these kinds sit on either a refunded order or a cancelled
#: one. The wording here is the refunded case, which is the commoner
#: of the two; ``Leak.what_is_wrong`` spells out the cancelled case
#: once the order's status is known.
_LEAK_NAMES = {
    LeakKind.COMMISSION_TIER: "commission charged at the wrong tier",
    LeakKind.COMMISSION_BASE: "commission charged on the gross, not the net",
    LeakKind.COMMISSION_ON_REFUND: "commission charged on a refunded order",
    LeakKind.COMMISSION_MISSING: "commission earned and never charged",
    LeakKind.PROCESSING_FEE_REFUNDED: "processing fee charged on a refunded order",
    LeakKind.PROCESSING_FEE_DUPLICATE: "the same processing fee charged twice",
    LeakKind.PROCESSING_FEE_BASE: "processing fee charged on the gross, not the net",
    LeakKind.REFUND_CLAWBACK_MISSING: "refund issued and never clawed back",
    LeakKind.REFUND_CLAWBACK_UNBACKED: "clawback raised with no fee behind it",
    LeakKind.LATE_PAYOUT_FEE_MISSING: "late-payout fee earned and never charged",
    LeakKind.LATE_PAYOUT_FEE_UNWORTHY: "late-payout fee with no right behind it",
    LeakKind.ORPHAN_DEBIT: "debit with no order behind it",
}
