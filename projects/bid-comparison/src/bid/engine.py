"""Putting the quotes on a common basis, and working out which to take.

The comparison runs in four steps.

1. **The quotes are put on a common basis.** The same quantity, tax
   handled the same way, delivered to the same place, and the money
   that the payment terms cost added on.

2. **Each thing is scored.** The price, the lead time, the quality,
   the reliability and the sustainability. Each is scored out of 100,
   so that the weights can be applied to them together. The payment
   terms are not scored: they are money, and the money is already in
   the price.

3. **The scores are weighted** with the buyer's own weights, to give
   one number out of 100 per quote.

4. **The quotes are ranked** by that number, and the recommendation
   says what it is worth against the supplier currently in use.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from .model import (
    BidComparison,
    NormalisedQuote,
    PurchasePolicy,
    Quote,
    Requirement,
)


def _as_money(value: Decimal) -> Decimal:
    """A money amount, rounded to the penny."""
    return value.quantize(Decimal("0.01"))


def normalise(
    quote: Quote,
    requirement: Requirement,
    policy: PurchasePolicy,
    as_of: date | None = None,
) -> NormalisedQuote:
    """Put one quote on the common basis.

    The steps, in order:

    - The supplier's price is scaled to the quantity the buyer needs,
      so that a quote for 500 units is comparable with a quote for 200.
    - Tax is added if the supplier left it out, so that every quote
      is tax included.
    - Delivery is added, so that every quote is delivered.
    - The cost of the payment terms is added, so that every quote is
      worth what it costs with the money in it.
    """
    issues: list[str] = []

    # --- the quantity ------------------------------------------------
    quantity = Decimal(requirement.quantity)
    if quote.quantity != quantity:
        issues.append(
            f"quoted for {quote.quantity:,.0f} {requirement.unit}, "
            f"not {quantity:,.0f}"
        )

    # --- the price, scaled and tax included --------------------------
    unit_price = quote.unit_price
    if not quote.tax_included:
        unit_price = unit_price * (Decimal("1") + quote.tax_rate)
        issues.append("quoted without tax")
    unit_price = _as_money(unit_price)

    # --- delivery ----------------------------------------------------
    # The delivery is spread over the quantity the buyer is taking,
    # not over the quantity the supplier quoted. A supplier who quotes
    # a pallet of 500 and charges 1,000.00 to deliver it has delivered
    # 500 units; the buyer is taking 200 of them, and pays for 200.
    delivery_per_unit = (
        _as_money(quote.delivery_cost / quantity)
        if quantity > 0
        else Decimal("0")
    )
    if quote.delivery_cost > 0:
        issues.append(f"delivery of {quote.delivery_cost:,.2f} to be paid for")

    landed_unit = _as_money(unit_price + delivery_per_unit)

    # --- the cost of the payment terms --------------------------------
    # The buyer has the cash for the length of the payment terms and
    # cannot do anything else with it, so the cash has a value. It is
    # measured against the buyer's target terms: terms better than
    # the target earn a credit, because the buyer keeps the cash for
    # longer, and terms worse than the target cost, because the
    # buyer gives the cash up early.
    #
    # The sign matters more than anything else here. A buyer who pays
    # later keeps the cash for longer and is better off, so the extra
    # days are a credit and the landed cost comes down. A buyer who
    # pays on delivery gives the cash up early and is worse off, so
    # the landed cost goes up. Getting this backwards makes the tool
    # pay the buyer to take cash early, which is the opposite of what
    # the buyer wants, and the number still looks like money.
    #
    # Measuring against the target rather than against day zero
    # matters. Charging for the whole payment term would make every
    # quote with payment terms look worse than a cash-on-delivery
    # one, when in fact terms are a benefit to the buyer and only a
    # cost when they are worse than what the buyer expects.
    credit = (
        landed_unit * quantity
        * Decimal(str(policy.cost_of_cash))
        * Decimal(quote.payment_days - policy.target_payment_days)
        / Decimal(365)
    )
    # The credit can never be worth more than the purchase itself, or
    # a long enough term would make the landed cost negative and the
    # buyer would be paid twice for the same goods.
    financing_cost = _as_money(-min(credit, landed_unit * quantity))

    total_landed = _as_money(landed_unit * quantity + financing_cost)
    total_cost = _as_money(landed_unit * quantity)

    # --- the lead time, against what is needed -----------------------
    if requirement.needed_by is not None and as_of is not None:
        arrives = as_of + _days(quote.lead_time_days)
        if arrives > requirement.needed_by:
            issues.append(
                f"arrives {quote.lead_time_days} days out, "
                f"{(arrives - requirement.needed_by).days} days late"
            )

    normalised = NormalisedQuote(
        quote=quote,
        requirement=requirement,
        quantity=quantity,
        unit_cost=landed_unit,
        total_cost=total_cost,
        financing_cost=financing_cost,
        total_landed_cost=total_landed,
        issues=issues,
    )

    normalised.scores = _score(quote, requirement, policy, normalised, as_of)
    normalised.total_score = _weighted(normalised.scores, policy)
    return normalised


def _days(count: int) -> "object":
    from datetime import timedelta

    return timedelta(days=count)


def _score(
    quote: Quote,
    requirement: Requirement,
    policy: PurchasePolicy,
    normalised: NormalisedQuote,
    as_of: date | None,
) -> dict[str, float]:
    """Score each thing out of 100.

    The price is scored against the cheapest quote on the common
    basis, so that the scores say something about the spread between
    the quotes rather than about an absolute number that only means
    something for this purchase.

    The payment terms are not scored here. They are measured in money,
    in the financing cost, and the money is already in the landed cost
    that the price is scored against. Scoring them as well counted the
    same effect twice, and it did it badly: the terms score was a flat
    curve, so thirty days and ninety days scored the same while
    differing by real money, and the ten points it carried did nothing
    to the answer that the money had not already made.
    """
    scores: dict[str, float] = {}

    # The price is scored against the cheapest, which is worked out
    # by the caller and passed in through the comparison. It is left
    # to the caller because the cheapest is not known until every
    # quote has been normalised.
    scores["lead time"] = _lead_time_score(quote, policy)
    scores["quality"] = quote.quality_score
    scores["reliability"] = quote.reliability_score
    scores["sustainability"] = quote.sustainability_score
    return scores


def _lead_time_score(quote: Quote, policy: PurchasePolicy) -> float:
    """How good the lead time is, out of 100.

    The target is the longest the buyer is prepared to wait, so a
    quote that arrives before it scores full marks. A faster quote
    does not score more than 100, because the benefit of arriving
    early is the stock-out it avoids, and the buyer is the one who
    knows what a stock-out costs.
    """
    target = policy.target_lead_time_days
    if target <= 0:
        return 100.0
    if quote.lead_time_days <= 0:
        return 100.0
    if quote.lead_time_days <= target:
        return 100.0
    # Every day over the target takes points off, down to nothing
    # when it is twice as long as the target.
    over = quote.lead_time_days - target
    return max(0.0, 100.0 - (over / target) * 100.0)


def _weighted(scores: dict[str, float], policy: PurchasePolicy) -> float:
    """Apply the buyer's weights to the scores.

    The price carries the payment terms weight as well, because the
    payment terms are part of the price: they are the price of the
    money in the deal, and they are already in the landed cost that
    the price score is measured against.
    """
    weights = {
        "price": policy.effective_price_weight,
        "lead time": policy.lead_time_weight,
        "quality": policy.quality_weight,
        "reliability": policy.reliability_weight,
        "sustainability": policy.sustainability_weight,
    }
    total = 0.0
    weight_used = 0.0
    for key, weight in weights.items():
        if key not in scores:
            continue
        total += scores[key] * weight
        weight_used += weight
    if weight_used == 0:
        return 0.0
    return total / weight_used


def compare(
    requirement: Requirement,
    quotes: list[Quote],
    policy: PurchasePolicy | None = None,
    as_of: date | None = None,
) -> BidComparison:
    """Compare the quotes and work out which to take."""
    policy = policy or PurchasePolicy()
    if as_of is None:
        as_of = date.today()

    comparison = BidComparison(requirement=requirement, policy=policy, as_of=as_of)

    normalised = [normalise(q, requirement, policy, as_of) for q in quotes]

    # The price is scored against the cheapest quote on the common
    # basis. The cheapest is worked out first, and then every quote
    # is scored against it, so that the scores describe the spread
    # between these quotes.
    if normalised:
        cheapest = min(q.total_landed_cost for q in normalised)
        for quote in normalised:
            quote.scores["price"] = _price_score(quote.total_landed_cost, cheapest)
            quote.total_score = _weighted(quote.scores, policy)

    comparison.quotes = normalised
    return comparison


def _price_score(cost: Decimal, cheapest: Decimal) -> float:
    """How good the price is, out of 100.

    The cheapest quote scores 100, and the score falls away with the
    distance from it. A quote ten percent over the cheapest scores
    90, because the gap is a share of the cheapest rather than an
    absolute number that would mean nothing on another purchase.
    """
    if cheapest <= 0:
        return 100.0
    if cost <= cheapest:
        return 100.0
    ratio = cost / cheapest
    return max(0.0, float((Decimal("1") - (ratio - Decimal("1"))) * Decimal("100")))
