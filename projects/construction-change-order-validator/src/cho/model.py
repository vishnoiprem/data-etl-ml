"""The inputs: the contract, the change orders, and what the business knows.

A construction contract is a fixed price for a fixed piece of work. When
the owner decides it wants something different, the contractor raises a
change order and the money moves. That is normal, and it is where money
leaks.

The leaks are few and they repeat. The contractor applies a markup higher
than the contract allows, or applies it to a category the contract does
not cover. The change covers work the original contract already paid
for, so the owner is paying twice. The change was never authorised in
writing, so it is not payable at all. A lump sum hides a rate that is
materially above the contract's own rates. A change built from a
supplier quote below the contract rate takes the saving off the owner
rather than sharing it.

This module holds the shapes those things come in: the contract, the
lines of the original scope, the change orders and their lines, the
payments, and the business's own assumptions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class CostCategory(str, Enum):
    """The kind of cost a line of work falls into.

    The contract says what markup may be added to each of these, and
    they are not the same. Labour is usually marked up least, because
    the contractor's own people cost what they cost. Equipment is
    marked up most, because the contractor is taking the risk on the
    plant. A contract with one flat markup for everything is telling
    the reader something the contract does not say.
    """

    #: The contractor's own labour.
    LABOUR = "labour"

    #: Materials bought in for the work.
    MATERIAL = "material"

    #: Work the contractor buys in from another trade.
    SUBCONTRACT = "subcontract"

    #: Plant and equipment hired or owned for the work.
    EQUIPMENT = "equipment"

    @property
    def name(self) -> str:
        """The category's name, as a reader would say it."""
        return _CATEGORY_NAMES[self]


#: What each cost category is called in a construction contract. The
#: enum value is a machine name; this is the name a person would use.
_CATEGORY_NAMES = {
    CostCategory.LABOUR: "labour",
    CostCategory.MATERIAL: "material",
    CostCategory.SUBCONTRACT: "subcontract",
    CostCategory.EQUIPMENT: "equipment",
}


class CoStatus(str, Enum):
    """Where a change order has got to.

    The status decides what the tool can say about it. A proposed change
    has not moved money, so anything wrong with it can still be fixed on
    paper. An executed change has already been done and may have been
    paid, and an unauthorised executed change is the expensive kind.
    """

    #: Raised by the contractor, not yet decided.
    PROPOSED = "proposed"

    #: The work has been done, whether or not it was authorised.
    EXECUTED = "executed"

    #: The owner has agreed to pay it.
    APPROVED = "approved"

    #: It has been paid.
    PAID = "paid"

    #: The contractor and the owner disagree about it.
    DISPUTED = "disputed"


class FindingKind(str, Enum):
    """What is wrong with a change order.

    These are the ways a change order leaks money. They are not all
    the same kind of thing: one is money the owner has paid that it
    need not have, one is work the owner is being asked to pay for
    twice, one is a change that cannot be paid at all because nobody
    authorised it, and one is a rate that is simply out of line.
    """

    #: The markup on the change is higher than the contract allows.
    EXCESS_MARKUP = "excess_markup"

    #: The change covers scope the original contract already paid for.
    DUPLICATE_SCOPE = "duplicate_scope"

    #: The change was never authorised in writing, so it is not payable.
    NOT_AUTHORISED = "not_authorised"

    #: The change is priced materially above the contract's own rates.
    ABOVE_CONTRACT_RATE = "above_contract_rate"

    #: The negotiated rate is above the ceiling the contract allows.
    ABOVE_CEILING = "above_ceiling"

    #: A saving below the contract's rate was not shared with the owner.
    SAVING_NOT_SHARED = "saving_not_shared"

    #: The change was submitted after the contract was complete.
    AFTER_COMPLETION = "after_completion"

    #: The change was executed before it was authorised in writing.
    EXECUTED_UNAUTHORISED = "executed_unauthorised"

    #: The change order names a different contract from the one it is
    #: being read against.
    WRONG_CONTRACT = "wrong_contract"

    @property
    def name(self) -> str:
        """The finding's name, as a reader would say it."""
        return _FINDING_NAMES[self]


#: What each finding is called in the report. The enum value is a
#: machine name; this is the name a person would use.
_FINDING_NAMES = {
    FindingKind.EXCESS_MARKUP: "excess markup",
    FindingKind.DUPLICATE_SCOPE: "duplicate scope",
    FindingKind.NOT_AUTHORISED: "not authorised",
    FindingKind.ABOVE_CONTRACT_RATE: "above contract rate",
    FindingKind.ABOVE_CEILING: "above the negotiated ceiling",
    FindingKind.SAVING_NOT_SHARED: "saving not shared",
    FindingKind.AFTER_COMPLETION: "after completion",
    FindingKind.EXECUTED_UNAUTHORISED: "executed without authorisation",
    FindingKind.WRONG_CONTRACT: "raised on another contract",
}


class Payability(str, Enum):
    """Whether a change order can be paid at all.

    This is a different question from whether it is priced correctly.
    A change can be perfectly priced and still not be payable, because
    nobody authorised it.
    """

    #: It is authorised in writing and may be paid.
    PAYABLE = "payable"

    #: It is not authorised in writing, so it cannot be paid.
    NOT_PAYABLE = "not_payable"

    #: It has already been paid.
    ALREADY_PAID = "already_paid"

    #: The contractor and the owner disagree about it.
    DISPUTED = "disputed"

    #: It was raised after the contract was complete, so it is a claim
    #: rather than a change order.
    A_CLAIM = "a_claim"


class Verdict(str, Enum):
    """What the business should do about a change order."""

    #: Approve it as the contractor has priced it.
    APPROVE_AS_PRICED = "approve as priced"

    #: Approve it, but at the contract's own rate rather than the
    #: contractor's.
    APPROVE_AT_CONTRACT_RATE = "approve at the contract rate"

    #: Approve the scope but strike the excess markup off.
    REJECT_EXCESS_MARKUP = "reject the excess markup"

    #: Get the written authorisation before any money moves.
    GET_AUTHORISATION = "get written authorisation"

    #: Challenge the part of it that repeats work already paid for.
    CHALLENGE_DUPLICATION = "challenge the duplication"

    #: It cannot be paid. Do not pay it.
    DO_NOT_PAY = "do not pay"

    #: Settle it as a claim rather than as a change order.
    SETTLE_AS_CLAIM = "settle as a claim"

    #: It has been paid. There is nothing left to approve.
    ALREADY_SETTLED = "already settled"

    #: It was filed against another contract. Put it on the right book.
    FILE_ON_THE_RIGHT_CONTRACT = "file it on the right contract"

    #: Nothing is wrong with it.
    NO_ACTION = "no action"


class Severity(str, Enum):
    """How much a change order is worth worrying about."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class ContractLine:
    """One item of the scope the original contract pays for.

    These lines are the yardstick. A change order that repeats one of
    them is asking the owner to pay twice for the same work.
    """

    #: What the scope item is.
    scope_item: str

    #: How much of it there is.
    quantity: float

    #: What it is measured in.
    unit: str

    #: What the contract pays for one unit.
    unit_rate: float

    #: What kind of cost this item falls into.
    category: CostCategory


@dataclass(frozen=True, slots=True)
class Contract:
    """The construction contract the change orders are read against."""

    #: The business's own reference for the contract.
    contract_id: str

    #: Who owns the work.
    owner: str

    #: Who is doing the work.
    contractor: str

    #: What the whole contract is worth.
    contract_sum: float

    #: When the contract was signed.
    date: date

    #: The markup the contract allows on each kind of cost.
    #:
    #: This is a table and not one number because the contract says a
    #: different thing about each kind of cost. A contract with a
    #: lower labour markup and a higher equipment markup has to be read
    #: that way, and a tool that applies one rate to everything is
    #: telling the owner something the contract does not say.
    markup_by_category: dict[CostCategory, float] = field(default_factory=dict)

    #: The categories the markup applies to at all.
    #:
    #: A contract may mark up labour and material and say nothing
    #: about subcontract, in which case a subcontract change cannot
    #: carry any markup on it. This is the list of categories the
    #: markup is allowed on.
    markup_applies_to: tuple[CostCategory, ...] = ()

    #: Whether there is a not-to-exceed amount on the contract.
    has_not_to_exceed: bool = False

    #: The not-to-exceed amount, where there is one.
    not_to_exceed_amount: float | None = None

    #: When the work was completed.
    completion_date: date | None = None

    #: The original scope, line by line.
    lines: tuple[ContractLine, ...] = ()

    def markup_for(self, category: CostCategory) -> float | None:
        """The markup the contract allows on a category.

        ``None`` where the contract does not allow any markup on that
        category at all. That is different from allowing no markup:
        a category the contract does not cover cannot carry a markup
        at all, and a category it covers at zero per cent carries a
        markup of nothing.
        """
        if category not in self.markup_applies_to:
            return None
        return self.markup_by_category.get(category, 0.0)


@dataclass(frozen=True, slots=True)
class ChangeLine:
    """One line of work inside a change order."""

    #: Which change order this line belongs to.
    co_id: str

    #: What the line is.
    description: str

    #: How much of it there is.
    quantity: float

    #: What the contractor charges for one unit.
    unit_rate: float

    #: What kind of cost this line falls into.
    category: CostCategory

    #: The markup the contractor actually applied to this line.
    #:
    #: This is what the contractor put on the paperwork. It may be
    #: higher than the contract allows, and it may be applied to a
    #: category the contract does not cover.
    markup_applied: float = 0.0

    @property
    def cost_base(self) -> float:
        """The work's own cost, before any markup.

        This is what the markup is a percentage of. It is the
        quantity times the unit rate, and it is what the contract's
        own unit rates are compared against.
        """
        return self.quantity * self.unit_rate


@dataclass(frozen=True, slots=True)
class ChangeOrder:
    """One change order raised on the contract."""

    #: The business's own reference for the change order.
    co_id: str

    #: The contract it is raised on.
    contract_id: str

    #: What the change is.
    description: str

    #: The kind of change it is.
    category: CostCategory

    #: Where the change has got to.
    status: CoStatus

    #: When the contractor raised it.
    submitted_on: date

    #: Who authorised it in writing, where it was authorised.
    authorised_by: str | None = None

    #: Whether this change is priced as one lump sum.
    #:
    #: A lump sum is a lump sum. There is no rate to compare with the
    #: contract's rates and no markup to test against the contract's
    #: markup, and pretending otherwise would either invent a rate or
    #: flag every lump sum as badly priced.
    is_lump_sum: bool = False

    #: The rate for one unit, where the change has one.
    unit_rate: float | None = None

    #: How many units, where the change has them.
    quantity: float | None = None

    #: The lines of work inside the change.
    lines: tuple[ChangeLine, ...] = ()

    @property
    def is_authorised(self) -> bool:
        """Whether the change was authorised in writing.

        A change with nobody's name against it is not payable. The
        contractor's letter asking for the change is not an
        authorisation: the owner has to have said yes.
        """
        return bool(self.authorised_by and self.authorised_by.strip())


@dataclass(frozen=True, slots=True)
class Payment:
    """A payment made against a change order."""

    #: Which change order it was paid on.
    co_id: str

    #: How much was paid.
    amount_paid: float

    #: When it was paid.
    date: date


@dataclass(frozen=True, slots=True)
class Policy:
    """The business's own assumptions.

    These are the numbers the business sets, not the numbers the
    contract sets, and they are the numbers the report is written
    against.
    """

    #: The value bands the severity is cut at.
    critical_value: float = 100_000.0
    high_value: float = 40_000.0
    medium_value: float = 10_000.0

    #: The materiality threshold above which a rate difference is worth
    #: querying.
    #:
    #: A rate a little above the contract's is not worth an argument.
    #: This is the size of the difference that makes it worth asking
    #: about, and it is a difference of money, not a difference of
    #: rate: a percentage would say the same thing about every change
    #: on the book.
    rate_query_threshold: float = 2_500.0

    #: The rate the contract says is the ceiling for a negotiated change.
    #:
    #: Where a change has been negotiated rather than priced from the
    #: contract's rates, this is the highest rate the contract allows
    #: to be agreed.
    negotiated_rate_ceiling: float = 1_10

    #: The date the review is done as at.
    as_at: date | None = None


@dataclass(frozen=True, slots=True)
class Book:
    """The change orders and the policy they are judged against."""

    #: The contract the change orders sit on.
    contract: Contract

    #: The change orders.
    change_orders: tuple[ChangeOrder, ...] = ()

    #: The payments made against them.
    payments: tuple[Payment, ...] = ()

    #: The business's own assumptions.
    policy: Policy = field(default_factory=Policy)

    def payment_for(self, co_id: str) -> float:
        """What has been paid on a change order."""
        return sum(
            payment.amount_paid
            for payment in self.payments
            if payment.co_id == co_id
        )


@dataclass(frozen=True, slots=True)
class Finding:
    """One thing wrong with a change order."""

    #: What is wrong.
    kind: FindingKind

    #: Why it is wrong, in a sentence a reader can act on.
    reason_text: str

    #: What the business should do about it.
    action_text: str

    #: The money in this finding.
    #:
    #: This is the money the owner can recover, or the money it must
    #: not pay. It is never the whole of the change order, and it is
    #: never the whole of a markup: it is the excess, or the
    #: duplicated part, or the amount that should not have been paid.
    amount: float = 0.0

    #: The money this finding is part of, for the reader who wants to
    #: see the size of the thing the finding sits on.
    subject_amount: float = 0.0


@dataclass(frozen=True, slots=True)
class ChangeAssessment:
    """What the tool worked out about one change order."""

    #: The change order.
    change_order: ChangeOrder

    #: Everything wrong with it.
    findings: tuple[Finding, ...]

    #: Whether it can be paid at all.
    payability: Payability

    #: What the business should do about it.
    verdict: Verdict

    #: The money the owner can recover from this change order.
    #:
    #: This is the excess markup and the duplicated scope, and
    #: nothing else. Money that must not be paid is not money that
    #: has been wrongly paid, so it is not in here.
    recoverable: float

    #: The money that must not be paid on this change order.
    #:
    #: This is the money on a change that was never authorised. It is
    #: not a recovery: the owner has not paid it and must not, so
    #: there is nothing to get back. It is a different number from the
    #: contested money below, and the two are kept apart so that one
    #: change never appears twice on the book.
    not_payable: float

    #: The money on a change order that is a claim rather than a change
    #: order.
    #:
    #: A change raised after the contract was complete is a claim. The
    #: owner may well owe some or all of it, so it is not money that
    #: must not be paid and it is not money that can be recovered. It
    #: is money the owner has to settle one way or the other, and it
    #: is shown on its own so the reader is not told it is being
    #: withheld.
    contested: float

    #: What has already been paid on this change order.
    paid_amount: float

    #: The money on this change order that was over-charged and has
    #: already been paid.
    #:
    #: This is not recoverable and it is not owed. It is the overcharge
    #: on a change that has been settled, and it is shown because the
    #: owner should know that it has already been paid. It is never
    #: added to the recoverable total: the money is gone, and a
    #: recovery is money the owner can still get back.
    overpaid: float

    #: How much a change order is worth worrying about.
    severity: Severity

    @property
    def priced_value(self) -> float | None:
        """What this change order is worth as priced, where it can be
        worked out.

        A change with lines is priced from those lines. A lump sum
        with no lines is priced from its quantity and rate. A change
        with neither has **no priced value at all**, and that is
        different from a change that happens to cost nothing.

        Reporting zero for a change nobody has priced would tell the
        reader that a change is free, which is a different and wrong
        statement. So this returns ``None`` where the figure is not
        available, and the report says so rather than printing a
        number.
        """
        if self.change_order.lines:
            total = 0.0
            for line in self.change_order.lines:
                total += line.quantity * line.unit_rate * (1.0 + line.markup_applied)
            return total
        if (
            self.change_order.quantity is not None
            and self.change_order.unit_rate is not None
        ):
            return self.change_order.quantity * self.change_order.unit_rate
        return None

    @property
    def subject_amount_is_priced(self) -> bool:
        """Whether this change order has a priced value at all.

        A lump sum with no lines and no rate has not been priced, and
        the report must not print a figure for it.
        """
        return self.priced_value is not None

    @property
    def amount_at_stake(self) -> float:
        """What the reader should weigh this change order by.

        This is the money in question on the change order: what the
        owner can recover, what it must not pay, and what it has to
        settle as a claim. All three are money that moves, and they
        are the same thing on every change order on the book, so the
        severity can be cut on it and the reader can compare two
        change orders by it.

        A change order with nothing wrong with it has nothing at
        stake, so it weighs nothing. That is the point: the number
        has to mean the same thing everywhere it is printed.
        """
        return self.recoverable + self.not_payable + self.contested
