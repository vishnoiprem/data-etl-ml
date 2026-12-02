"""What the terms the business is on are worth.

Every supplier sets its own payment terms. Some offer a discount for
paying early; some do not. Some pay in thirty days; some in ninety.
The terms are the price of credit, and like any price they are worth
comparing against each other.

The interesting comparison is not "which supplier offers the biggest
discount" -- it is "which supplier is the business actually paying the
most to be allowed to wait". A supplier on net 60 who never offers a
discount is charging more for credit than a supplier on net 30 who
offers 2/10, and the second supplier says so on its invoice while the
first one is silent.

**The baseline is the business's own payment cycle.** "Net 60" is not
expensive or cheap in itself; it is expensive relative to what the
business would have done anyway. A business that pays at thirty days
is better off with a supplier who gives it sixty, and worse off with
one who makes it pay at fifteen. So every supplier's terms are priced
against the cycle the business would have used with no terms at all.

That gives each supplier two numbers:

- **What the supplier charges for credit.** The rate per year. A
  supplier offering "2/10 net 30" charges 36.50% a year for the twenty
  days of cash it takes early. A supplier offering nothing states
  nothing, and puts the price of its credit into the invoice price
  instead of onto the invoice.
- **What the terms are worth the business.** Money per year, measured
  against the business's own cycle. Zero means the supplier's terms
  are exactly as good as paying on time. Positive means they are
  better, and negative means the supplier is making the business
  worse off than it would be on its own.

The pieces:

- `Terms`: what one supplier offers -- a discount, a window, a net term
- `SupplierTerms`: a supplier's terms, and what the business has bought
- `Funding`: what the business has, and what it costs to get more
- `Policy`: how the business pays, and what a phone call is worth
- `Target`: what the business is asking for
- `Negotiation`: one supplier, and what it would be worth to improve
- `Outcome`: what to do about a supplier
- `NegotiationPlan`: the whole book of suppliers, and where to push

The model holds what the business knows. The engine decides.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Outcome(str, Enum):
    """What to do about one supplier's terms."""

    #: The terms are good; take them as they are.
    ACCEPT = "accept"
    #: The terms are poor and worth negotiating. The business should
    #: ask for better.
    NEGOTIATE = "negotiate"
    #: The terms are so poor that the business should look elsewhere.
    #: This is a last resort: it costs the relationship, and the tool
    #: says so.
    REPLACE = "replace"
    #: There is nothing to negotiate: no discount, no credit, nothing
    #: to improve.
    NOTHING_TO_DO = "nothing_to_do"


@dataclass(frozen=True)
class Terms:
    """What a supplier offers for paying sooner or later.

    The classic terms are "2/10 net 30": two percent off if the invoice
    is paid within ten days, otherwise the full amount is due in thirty
    days. A supplier with no discount is simply "net 30".

    The two parts matter separately, because they are priced
    separately:

    - the **discount** is the price of paying early
    - the **net term** is how long the business is allowed to keep the
      money, which is credit whether or not the supplier calls it that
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
        """The days of cash the discount demands early.

        Paying in ten days instead of thirty is twenty days earlier.
        Those twenty days are what the discount has to pay for, and
        they are the cost of taking it.
        """
        return max(0, self.net_days - self.discount_days)

    @property
    def credit_days(self) -> int:
        """The days of credit the terms actually give.

        When there is no discount, the whole net term is credit. When
        there is one, the credit is the gap between the two dates --
        the same number as `extra_days`, but named for what it is.
        """
        if self.has_discount:
            return self.extra_days
        return self.net_days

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
class SupplierTerms:
    """One supplier's terms, and what the business has bought from it.

    The spend matters as much as the terms. A supplier offering
    brilliant terms that the business buys 200 a month from is not
    worth a phone call, and a supplier with awful terms that the
    business buys 200,000 a month from is the first call to make.
    """

    #: Who the supplier is.
    supplier_name: str
    #: What they offer.
    terms: Terms = Terms()
    #: How much the business buys from them over a year.
    #:
    #: This is the **annual** spend, not the spend over whatever
    #: period the data happened to cover. The whole tool prices
    #: things "per year", so a spend figure that meant "last quarter"
    #: would quietly price the negotiation at a quarter of its real
    #: worth. The caller scales it; the model states it.
    spend: float = 0.0
    #: How many invoices the business had from them over the year.
    invoice_count: int = 0

    def __post_init__(self) -> None:
        if self.spend < 0:
            raise ValueError(f"spend cannot be negative, got {self.spend}")
        if self.invoice_count < 0:
            raise ValueError(
                f"an invoice count cannot be negative, got {self.invoice_count}"
            )

    @property
    def average_invoice(self) -> float:
        """What an average invoice from this supplier is worth."""
        if self.invoice_count <= 0:
            return 0.0
        return self.spend / self.invoice_count


@dataclass(frozen=True)
class Funding:
    """What the business has, and what it costs to get more.

    The same shape the early-payment analyser uses, because it is the
    same question: what does the business's money cost it to hold?
    """

    #: The cash the business has on hand that it could put to work.
    available_cash: float = 0.0
    #: The return the business earns on the cash it holds, as a share
    #: per year.
    cash_yield: float = 0.0
    #: The cost of borrowing, as a share per year.
    borrowing_rate: float = 0.0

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


@dataclass(frozen=True)
class Policy:
    """How the business pays, and what a phone call is worth.

    The standard cycle is the payment cycle the business would use if
    no supplier had terms at all: the days it holds an invoice before
    paying it. Every supplier's terms are measured against it, because
    that is the only way to say a supplier's terms are good or bad.
    A business that pays at thirty days is better off with a supplier
    who gives it sixty, and worse off with one who makes it pay at
    fifteen.

    The threshold is what a negotiation has to be worth before it is
    worth the business's time. The number is a judgement, and it is a
    judgement about a call and a follow-up, not about the arithmetic.
    """

    #: The days the business holds an invoice before paying it.
    standard_net_days: int = 30
    #: Below this annual saving, a negotiation is not worth the call.
    min_saving_to_negotiate: float = 500.0

    def __post_init__(self) -> None:
        if self.standard_net_days < 0:
            raise ValueError(
                f"the standard cycle cannot be negative, got {self.standard_net_days}"
            )
        if self.min_saving_to_negotiate < 0:
            raise ValueError(
                "the threshold cannot be negative, "
                f"got {self.min_saving_to_negotiate}"
            )


@dataclass(frozen=True)
class Target:
    """What the business is asking for.

    A negotiation needs something to ask for. "Better terms" is not an
    ask; "2/10 net 30" is. This is the target the engine measures
    every supplier against.
    """

    #: The discount being asked for, as a share of the invoice.
    discount_rate: float = 0.0
    #: The days within which the discount should be payable.
    discount_days: int = 10
    #: The days within which the full amount should be due.
    net_days: int = 30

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

    @property
    def as_terms(self) -> Terms:
        """The target written as terms."""
        return Terms(
            discount_rate=self.discount_rate,
            discount_days=self.discount_days,
            net_days=self.net_days,
        )


@dataclass
class Negotiation:
    """One supplier, and what it would be worth to improve."""

    supplier: SupplierTerms
    #: The outcome.
    outcome: Outcome = Outcome.NOTHING_TO_DO
    #: The rate the supplier charges for credit, as a share per year.
    #:
    #: This is the supplier's price for the cash it takes early. A
    #: supplier offering a discount states it: "2/10 net 30" charges
    #: 36.50% a year for twenty days. A supplier offering nothing
    #: states nothing, and puts the price into the invoice instead.
    credit_rate: float = 0.0
    #: The annualised cost of the business's own money. The discount
    #: the supplier offers is worth taking when it beats this.
    benchmark: float = 0.0
    #: What the terms are worth the business over a year, measured
    #: against its own payment cycle. Zero means no better and no
    #: worse than paying on time.
    annual_value: float = 0.0
    #: The rate the target terms would charge for credit.
    target_credit_rate: float = 0.0
    #: What the target terms would be worth over a year.
    target_value: float = 0.0
    #: What negotiating would be worth over the year, in money.
    annual_saving: float = 0.0
    #: Whether the business would actually capture the discount the
    #: target offers. A discount worth less than the business's own
    #: money is not worth having, so negotiating for it is pointless.
    can_take_discount: bool = False
    #: Whether the discount the supplier is offering now is worth
    #: taking. When it is not, the business is being offered a
    #: discount it would be wrong to capture, and the terms are
    #: better than they look.
    discount_on_offer_is_worth_taking: bool = False
    #: The days of credit the terms give beyond the business's own
    #: cycle. Negative when the supplier makes the business pay
    #: sooner than it wants to.
    credit_vs_cycle: int = 0
    #: Why the outcome is what it is.
    reason: str = ""

    @property
    def is_worth_negotiating(self) -> bool:
        """Whether there is money in asking."""
        return self.outcome in (Outcome.NEGOTIATE, Outcome.REPLACE)


@dataclass
class NegotiationPlan:
    """The whole book of suppliers, and where to push.

    The order matters. A negotiation costs the business time, and
    attention is the scarce resource. The plan says who to talk to
    first, and it says so by money, not by how badly the terms feel.
    """

    #: What the business is asking for.
    target: Target = Target()
    #: Each supplier, and what it would be worth to improve.
    negotiations: list[Negotiation] = field(default_factory=list)
    #: What the business has, and what it costs to get more.
    funding: Funding = Funding()
    #: How the business pays, and what a call is worth.
    policy: Policy = Policy()
    #: The business's own cost of money, as a share per year. The
    #: benchmark every supplier's terms are measured against.
    benchmark: float = 0.0
    #: Why the plan is what it is.
    reason: str = ""

    @property
    def worth_negotiating(self) -> list[Negotiation]:
        """The suppliers worth a phone call, most valuable first."""
        return sorted(
            (n for n in self.negotiations if n.is_worth_negotiating),
            key=lambda n: n.annual_saving,
            reverse=True,
        )

    @property
    def total_annual_saving(self) -> float:
        """What negotiating with all of them would be worth a year."""
        return sum(n.annual_saving for n in self.worth_negotiating)
