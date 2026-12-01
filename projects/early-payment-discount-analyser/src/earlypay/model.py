"""What an early payment discount is made of.

Early payment discounts are the small discount a supplier offers for
being paid sooner: "2/10 net 30" means two percent off if the invoice
is paid within ten days, otherwise the full amount is due in thirty.

The discount looks free. It is not. Taking a 2% discount ten days
early means having the cash ten days earlier than you would otherwise,
and the question is what that cash was going to do in the meantime. A
business sitting on a pile of cash, or a business whose alternative
use of the cash earns more than the discount, takes the discount. A
business that has to borrow to make the early payment does not, unless
the borrowing costs less than the discount.

The pieces:

- `PaymentTerms`: what the supplier offers, and when
- `Funding`: what the business has, and what it costs to get more
- `Invoice`: what is owed, and how long it has been outstanding
- `Choice`: the two ways of paying, and what each is worth
- `Outcome`: what to do about an invoice
- `Decision`: which way to go, and why

The model holds what the business knows. The engine decides.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum


class Outcome(str, Enum):
    """What to do about an invoice with a discount on it."""

    #: Take the discount: pay early, for less.
    TAKE_DISCOUNT = "take_discount"
    #: Wait and pay the full amount on the normal terms.
    PAY_FULL = "pay_full"
    #: The discount has already expired.
    EXPIRED = "expired"
    #: There is no discount on this invoice.
    NO_DISCOUNT = "no_discount"


@dataclass(frozen=True)
class PaymentTerms:
    """What a supplier offers for paying sooner.

    The classic terms are "2/10 net 30": two percent off if the
    invoice is paid within ten days of the invoice date, otherwise
    the full amount is due in thirty days.
    """

    #: The discount, as a share of the invoice. 0.02 is two percent.
    discount_rate: float = 0.0
    #: The days within which the discount can be taken.
    discount_days: int = 0
    #: The days within which the full amount is due.
    net_days: int = 30
    #: The name of the terms, for the report.
    name: str = "net"

    def __post_init__(self) -> None:
        if not 0.0 <= self.discount_rate <= 1.0:
            raise ValueError(
                f"a discount is a share of the invoice, got {self.discount_rate}"
            )
        if self.discount_days < 0:
            raise ValueError(
                f"a discount window cannot be negative, got {self.discount_days}"
            )
        if self.net_days < 0:
            raise ValueError(f"the net term cannot be negative, got {self.net_days}")
        if self.discount_rate > 0 and self.discount_days > self.net_days:
            raise ValueError(
                "the discount window cannot run past the day the invoice is due: "
                f"got {self.discount_days} discount days and {self.net_days} net days"
            )

    @property
    def has_discount(self) -> bool:
        """Whether these terms offer a discount at all."""
        return self.discount_rate > 0 and self.discount_days > 0

    @property
    def extra_days(self) -> int:
        """The days the discount buys, beyond paying on time.

        Paying in ten days instead of thirty is twenty days earlier.
        Those twenty days are what the discount has to pay for.
        """
        return max(0, self.net_days - self.discount_days)

    def as_text(self) -> str:
        """The terms the way a supplier writes them."""
        if not self.has_discount:
            return f"net {self.net_days}"
        percent = self.discount_rate * 100
        whole = int(percent)
        fraction = percent - whole
        if abs(fraction) < 1e-9:
            return f"{whole}/{self.discount_days} net {self.net_days}"
        return f"{percent:.4f}".rstrip("0").rstrip(".") + (
            f"/{self.discount_days} net {self.net_days}"
        )


@dataclass(frozen=True)
class Funding:
    """What the business has, and what it costs to get more.

    This is the whole question. The discount is a return on the cash
    you spend early, and the cost of that cash is what decides
    whether the discount is worth taking.
    """

    #: The cash the business has on hand that it could put to work.
    #: The cash that pays the invoice early comes out of here, and
    #: whatever this cash would otherwise have earned, it no longer
    #: earns.
    available_cash: float = 0.0
    #: The return the business earns on the cash it holds, as a
    #: share per year. This is the opportunity cost of paying early:
    #: the money the discount frees up would have earned this.
    cash_yield: float = 0.0
    #: The cost of borrowing, as a share per year. If the business has
    #: to borrow to pay early, this is what the borrowing costs.
    borrowing_rate: float = 0.0
    #: The fee the business pays to borrow, per invoice, on top of
    #: the interest.
    borrowing_fee: float = 0.0
    #: Whether the business may borrow to take a discount.
    can_borrow: bool = True
    #: How much the business may have borrowed at any one time.
    #:
    #: Zero means no limit is set, because a business with no known
    #: facility has not told us about one. A limit that is set is
    #: enforced: the business will not borrow past it to take a
    #: discount, because a discount is not worth a breach of covenant.
    borrowing_limit: float = 0.0
    #: How much of the facility is already committed.
    #:
    #: This is the running total across a batch of decisions, and it
    #: is why the limit is enforceable at all: a business that has
    #: already borrowed 40,000 of a 50,000 facility has 10,000 left,
    #: whatever the limit says on its own.
    borrowed_so_far: float = 0.0

    @property
    def borrowing_headroom(self) -> float:
        """How much more the business may borrow.

        A limit of zero means no limit has been set, so the headroom
        is unlimited. Reporting it as zero would be read as "cannot
        borrow at all", which is a different thing entirely.
        """
        if self.borrowing_limit <= 0:
            return float("inf")
        return max(0.0, self.borrowing_limit - self.borrowed_so_far)

    def __post_init__(self) -> None:
        if self.available_cash < 0:
            raise ValueError(
                f"available cash cannot be negative, got {self.available_cash}"
            )
        if self.cash_yield < 0:
            raise ValueError(f"a cash yield cannot be negative, got {self.cash_yield}")
        if self.borrowing_rate < 0:
            raise ValueError(
                f"a borrowing rate cannot be negative, got {self.borrowing_rate}"
            )
        if self.borrowing_fee < 0:
            raise ValueError(
                f"a borrowing fee cannot be negative, got {self.borrowing_fee}"
            )
        if self.borrowing_limit < 0:
            raise ValueError(
                f"a borrowing limit cannot be negative, got {self.borrowing_limit}"
            )


@dataclass(frozen=True)
class Invoice:
    """An invoice from a supplier, with a discount on it."""

    invoice_id: str
    supplier_name: str
    #: What is owed before the discount.
    amount: float = 0.0
    #: When the invoice was dated. The discount window runs from here.
    invoice_date: date = date(2026, 1, 1)
    #: The terms the supplier offered on this invoice.
    terms: PaymentTerms = PaymentTerms()
    #: Whether the invoice has already been paid.
    paid: bool = False
    #: When it was paid, if it was.
    paid_on: date | None = None

    def __post_init__(self) -> None:
        if self.amount < 0:
            raise ValueError(f"an invoice cannot be for negative money, got {self.amount}")

    @property
    def discount_amount(self) -> float:
        """What the discount is worth in money."""
        return self.amount * self.terms.discount_rate

    @property
    def discounted_amount(self) -> float:
        """What the invoice costs if the discount is taken."""
        return self.amount - self.discount_amount

    def discount_deadline(self) -> date:
        """The last day the discount can be taken."""
        from datetime import timedelta

        return self.invoice_date + timedelta(days=self.terms.discount_days)

    def net_due_date(self) -> date:
        """The day the full amount is due."""
        from datetime import timedelta

        return self.invoice_date + timedelta(days=self.terms.net_days)


@dataclass(frozen=True)
class Choice:
    """One way of paying, and what it is worth."""

    #: The name of the choice.
    name: str
    #: What the business pays.
    cash_out: float = 0.0
    #: The day the money goes out.
    paid_on: date = date(2026, 1, 1)
    #: What the choice is worth: what it brings in, less what it
    #: costs, over the whole period.
    value: float = 0.0
    #: Why the choice is worth what it is worth.
    reason: str = ""


@dataclass
class Decision:
    """What to do about an invoice, and why."""

    invoice: Invoice
    funding: Funding
    #: The outcome.
    decision: Outcome = Outcome.PAY_FULL
    #: The two ways of paying, for the report.
    take_discount: Choice | None = None
    pay_full: Choice | None = None
    #: The number of days the discount buys.
    days_early: int = 0
    #: What the discount is worth, in money.
    discount_amount: float = 0.0
    #: What it costs to pay early, counting the cash given up and any
    #: borrowing.
    cost_of_paying_early: float = 0.0
    #: What the borrowed money earns while it sits in the balance.
    #:
    #: This is kept apart from `cost_of_paying_early` on purpose. When
    #: the business borrows at 3% and its own cash earns 8%, paying
    #: early from cash would cost the full yield; borrowing costs the
    #: interest but earns the difference while it sits in the balance.
    #: Netting the two gives a "cost" of minus 27.40, which reads as a
    #: mistake in a report and hides which part is which.
    gain_on_borrowed: float = 0.0
    #: What the decision is worth: the discount, less the cost of
    #: paying early.
    net_benefit: float = 0.0
    #: What taking the discount is worth in total: the discount, less
    #: the cost, plus the return on the borrowed money.
    #:
    #: This is the figure a reader wants, and it is not the same as
    #: `net_benefit`. The gain on borrowed money does not decide
    #: whether to take the discount -- it comes with it -- but it is
    #: real money, and leaving it out of the headline understates what
    #: the decision is worth.
    total_value: float = 0.0
    #: The cash the business had when this invoice was decided.
    #:
    #: This matters in a book. An invoice decided third sees a smaller
    #: balance than the same invoice decided first, because the cash
    #: went on the ones whose deadlines came first. Without this, the
    #: report says "the business has no cash of its own" for an
    #: invoice the business could easily have paid, and the reader
    #: cannot tell that the cash was already spent.
    cash_available: float = 0.0
    #: How much of the payment was made from the balance.
    #:
    #: The rest was borrowed. When the whole payment was borrowed,
    #: the business's own cash never left the balance, so the next
    #: invoice in the book still has it to spend.
    paid_from_cash: float = 0.0
    #: How much of the payment was borrowed.
    borrowed: float = 0.0
    #: The annualised return of taking the discount, as a share.
    effective_return: float = 0.0
    #: The annualised cost of not taking it, as a share.
    effective_cost: float = 0.0
    #: Why the decision is what it is.
    reason: str = ""
