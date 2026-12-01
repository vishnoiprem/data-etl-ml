"""Choosing between quotes for the same thing.

A buyer asks three suppliers to quote for the same purchase, and gets
three prices back. The obvious thing is to pick the lowest one. It is
also usually wrong, and the reason is worth stating plainly:

**The three numbers are not the same thing.**

One supplier quotes a unit price for 200 boxes and delivers them to
the door. Another quotes a total for the same 200 boxes, ex-works, so
the buyer has to arrange the transport. A third quotes a lower price
again but wants 90 days to pay. Comparing 8,400 with 9,100 with 7,950
compares three different things, and the lowest of them is not
necessarily the cheapest purchase.

So a quote has to be **put on a common basis** before anything can be
said about it: the same quantity, delivered the same way, paid on the
same terms, with the tax handled the same way. Once that is done,
the quotes can be compared, and the comparison has to include the
things that are not the price.

The pieces:

- `Requirement`: what is being bought, and how much
- `Quote`: one supplier's offer, as they wrote it
- `PurchasePolicy`: the buyer's own rules and weights
- `NormalisedQuote`: a quote put on a common basis
- `BidComparison`: the comparison and what it recommends
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Requirement:
    """What is being bought."""

    name: str
    #: How many units are needed.
    quantity: int
    #: The unit the quantity is counted in, for the report.
    unit: str = "units"
    #: The date the goods are needed by. A quote that arrives after
    #: this date is not a quote, it is a history.
    needed_by: date | None = None

    @property
    def description(self) -> str:
        return f"{self.quantity:,} {self.unit} of {self.name}"


@dataclass(frozen=True)
class Quote:
    """One supplier's offer, as they wrote it.

    A quote is kept as it was received. The comparison works out what
    it costs; it does not change what the supplier said.
    """

    supplier: str
    #: The price per unit, before any of the adjustments.
    unit_price: Decimal
    #: The number of units the supplier is quoting for. This can be
    #: different from the quantity needed, which is itself a finding.
    quantity: Decimal
    #: Whether tax is already in the price.
    tax_included: bool = True
    #: The tax rate, as a share, used when tax is not included.
    tax_rate: Decimal = Decimal("0.20")
    #: The cost of delivery. Zero means delivered free.
    delivery_cost: Decimal = Decimal("0")
    #: How many days the supplier allows before payment is due.
    payment_days: int = 0
    #: How long the supplier says the goods will take to arrive.
    lead_time_days: int = 0
    #: Whether the supplier is the one currently used. The incumbent
    #: is not penalised for being the incumbent, but the comparison
    #: has to say who is currently in use, because that is a reason
    #: to change that a buyer should be able to see.
    is_incumbent: bool = False
    #: The supplier's score on quality, out of 100.
    quality_score: float = 100.0
    #: The supplier's score on reliability, out of 100. A supplier
    #: who has missed deliveries before is a risk.
    reliability_score: float = 100.0
    #: The supplier's score on sustainability, out of 100.
    sustainability_score: float = 100.0
    #: Anything else the supplier offered or the buyer noticed.
    notes: str = ""


@dataclass(frozen=True)
class PurchasePolicy:
    """The buyer's own rules and weights.

    The weights say how much each thing matters, and they sum to
    100. They are the buyer's judgement, made explicit, so that the
    recommendation can be argued with.
    """

    #: How much the price matters, out of 100.
    price_weight: float = 50.0
    #: How much the lead time matters, out of 100.
    lead_time_weight: float = 20.0
    #: How much the payment terms matter, out of 100.
    payment_terms_weight: float = 10.0
    #: How much quality matters, out of 100.
    quality_weight: float = 10.0
    #: How much reliability matters, out of 100.
    reliability_weight: float = 10.0
    #: How much sustainability matters, out of 100.
    sustainability_weight: float = 0.0
    #: The cost of holding the cash for a year, as a share. Used to
    #: turn a longer payment term into money.
    cost_of_cash: float = 0.10
    #: The number of days that count as a good lead time. A quote
    #: faster than this scores full marks, and one slower is scored
    #: against this.
    target_lead_time_days: int = 14
    #: The number of days of payment terms that count as good.
    target_payment_days: int = 30

    @property
    def effective_price_weight(self) -> float:
        """The weight the price carries, payment terms included.

        Payment terms are the price of the money in the deal, so they
        are not a separate criterion. They are measured in money, in
        the financing cost, and they are weighted here with the price
        rather than on their own.

        Keeping them separate is what let them be counted twice: once
        in the landed cost and once as a score. The score was a flat
        curve, so thirty days and ninety days scored the same while
        differing by real money, and the ten points it carried were
        dead weight on top of a number that had already moved.
        """
        return self.price_weight + self.payment_terms_weight

    def total_weight(self) -> float:
        """The weights, added up.

        The weights have to come to 100, or the scores are not
        comparable to anything. The payment terms weight is counted
        inside the price weight, because that is where it is applied.
        """
        return (
            self.effective_price_weight
            + self.lead_time_weight
            + self.quality_weight
            + self.reliability_weight
            + self.sustainability_weight
        )


@dataclass
class NormalisedQuote:
    """A quote put on a common basis.

    Everything in here is comparable with everything else in here:
    the same quantity, delivered to the same place, on the same
    payment terms, with the tax handled the same way.
    """

    quote: Quote
    #: The requirement this quote was put on a common basis against.
    requirement: Requirement
    #: The quantity being priced, after the supplier's quantity has
    #: been scaled to what the buyer needs.
    quantity: Decimal
    #: The price per unit, tax included, delivered, on the buyer's
    #: payment terms.
    unit_cost: Decimal
    #: The total cost of the purchase, on the common basis.
    total_cost: Decimal
    #: The money the buyer is giving up by not paying on day zero,
    #: because the supplier wants payment later.
    financing_cost: Decimal
    #: The cost of the purchase including the financing.
    total_landed_cost: Decimal
    #: The score for each thing, out of 100.
    scores: dict[str, float] = field(default_factory=dict)
    #: The weighted total, out of 100.
    total_score: float = 0.0
    #: The things that are wrong with this quote, if any.
    issues: list[str] = field(default_factory=list)

    @property
    def supplier(self) -> str:
        return self.quote.supplier

    @property
    def requirement_label(self) -> str:
        """What the money is for, in words."""
        return self.requirement.description

    @property
    def is_incumbent(self) -> bool:
        return self.quote.is_incumbent


@dataclass
class BidComparison:
    """The comparison, and what it recommends."""

    requirement: Requirement
    policy: PurchasePolicy
    quotes: list[NormalisedQuote] = field(default_factory=list)
    as_of: date = field(default_factory=date.today)

    @property
    def ranked(self) -> list[NormalisedQuote]:
        """The quotes, best first.

        The ranking is by score, and the score says how good the
        quote is overall, not how low the price is.
        """
        return sorted(
            self.quotes,
            key=lambda q: (-q.total_score, q.total_landed_cost, q.supplier),
        )

    @property
    def best(self) -> NormalisedQuote | None:
        """The quote to buy from."""
        ranked = self.ranked
        return ranked[0] if ranked else None

    @property
    def cheapest(self) -> NormalisedQuote | None:
        """The quote with the lowest landed cost.

        This is not the recommendation. It is shown so that the
        buyer can see what the low price would have been worth, and
        why it was not chosen.
        """
        if not self.quotes:
            return None
        return min(self.quotes, key=lambda q: (q.total_landed_cost, q.supplier))

    @property
    def incumbent(self) -> NormalisedQuote | None:
        """The quote from the supplier currently in use."""
        for quote in self.quotes:
            if quote.is_incumbent:
                return quote
        return None

    @property
    def saving(self) -> Decimal:
        """What the recommendation saves against the incumbent.

        Zero when the recommendation is the incumbent, and zero when
        there is no incumbent to compare against.
        """
        best = self.best
        current = self.incumbent
        if best is None or current is None or best is current:
            return Decimal("0")
        return current.total_landed_cost - best.total_landed_cost
