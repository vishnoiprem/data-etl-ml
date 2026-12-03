"""
engine.py -- decide whether a quoted price is worth accepting.

The arithmetic is straightforward. The judgement is where the
mistakes live, and there are six of them, each producing a plan that
looks sensible and loses money.

**One. A discount is not free money -- it is a bet on the win
probability.** The obvious implementation compares the quoted price
against the cost, computes a margin, and accepts it if the margin
beats the target. But the quoted price is what the client pays *if
you win*, and a discount is what you gave away to raise the chance
of that. A deeper discount sometimes *lowers* expected value, and the
tool has to say so, because the seller's instinct is exactly wrong
here: discounting feels like progress and it is a bet.

**Two. The risk lives in the price, so it is subtracted before the
margin is measured.** A quote that leaves twenty percent on paper and
lands at six percent after an overrun and a change request is not a
good deal. The paper margin is the number on the proposal; the risk
is the number that decides whether taking it was worth it. The floor
price has to clear the cost *and* the risk.

**Three. A change request eats scope, and scope is priced.** The
allowance is the expected cost of the changes, weighted by how
changeable the work actually is. A flat percentage charges the same
amount for a stable hardware delivery and a bespoke build, which is
wrong in both directions at once.

**Four. Walking away is not free.** The estimate is written, the
demo is built, the pilot is done. That money is gone unless the deal
closes. A quote that clears the floor on margin can still be the
better deal, because walking away means spending the rest of the
sunk cost for nothing. This is the judgement that most often loses
money, because the walk-away is always felt and the sunk cost is
always forgotten.

**Five. The counter is bounded by the client's budget, not just the
floor.** A counter above what the client will pay is not a counter,
it is a refusal with extra steps. The counter has to be reachable,
and it has to be above the floor.

**Six. A quote that is not executable is not a quote.** The line
items have to add up to the headline. A price under the cost is a
loss, not a low-margin deal. A discount past the policy maximum and
a win probability under the minimum both need a person, not a margin
calculation.

Everything returned carries the numbers it was built from, so the
decision can be checked rather than trusted.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from .model import (
    SEGMENT_PRICE_SENSITIVITY,
    SEGMENT_RISK_WEIGHT,
    ClientSegment,
    CostBasis,
    LineItem,
    PricingPolicy,
    Quote,
)

#: How close two money amounts have to be to count as the same.
#: Money is rounded to the penny before it is compared, so a quote
#: whose lines add up to $39,999.995 is still a quote that adds up.
MONEY_TOLERANCE = Decimal("0.01")

#: The smallest win probability the model will work with. A price
#: nobody will pay is worth nothing, however good the margin looks.
MINIMUM_WIN_PROBABILITY = Decimal("0.01")

#: What one change request costs, as a share of the direct cost of
#: the line it lands on. A change request is work: the change, the
#: rework, the delay, and the capacity it takes away from the next
#: thing. It always costs more than the change itself.
CHANGE_REQUEST_COST_SHARE = Decimal("0.15")


def _money(amount: Decimal) -> Decimal:
    """A money amount, rounded to the penny."""
    return amount.quantize(Decimal("0.01"))


@dataclass(frozen=True)
class LineCost:
    """One line item, costed."""

    line_item: LineItem
    #: Materials plus hours times the rate.
    direct_cost: Decimal
    #: Direct cost times the overhead multiplier.
    overhead: Decimal
    #: Direct cost times the contingency rate.
    contingency: Decimal
    #: What an overrun on this line would cost. Fixed-price lines
    #: only: a time-and-materials overrun is invoiced.
    overrun_allowance: Decimal
    #: What a change request on this line would cost.
    change_allowance: Decimal
    #: Everything above, added up.
    total_cost: Decimal


@dataclass(frozen=True)
class QuoteCost:
    """The whole quote, costed."""

    lines: tuple[LineCost, ...]
    direct_cost: Decimal
    overhead: Decimal
    contingency: Decimal
    overrun_allowance: Decimal
    change_allowance: Decimal
    #: Everything above, added up. This is what the work really costs.
    total_cost: Decimal
    #: The margin the quoted price leaves, as a share of the price.
    margin_at_quoted_price: Decimal
    #: The margin that is left if the risk in the quote happens.
    margin_if_risk: Decimal


@dataclass(frozen=True)
class PriceVerdict:
    """What to do about one quote."""

    quote: Quote
    policy: PricingPolicy
    cost: QuoteCost
    #: "accept", "counter", or "walk away".
    decision: str
    #: The lowest price the deal can be sold at and still clear the
    #: floor margin, with the risk already taken off the top.
    floor_price: Decimal
    #: The price to counter with: above the floor, inside the
    #: client's budget, and below what was quoted.
    counter_price: Decimal
    #: What the seller keeps if the deal closes, in money.
    margin_amount: Decimal
    #: The margin the quoted price leaves, as a share of the price.
    margin_rate: Decimal
    #: What the seller keeps in expectation, weighting the margin by
    #: the chance of closing.
    risk_adjusted_value: Decimal
    #: How much better this deal is than walking away from it, once
    #: the sunk cost that cannot be recovered is counted.
    better_than_walking: Decimal
    #: The price the work is worth before any discount, from the
    #: target margin.
    list_price: Decimal
    #: The discount off the list price, as a share.
    discount: Decimal
    #: The chance the deal closes at the quoted price.
    win_probability: Decimal
    #: Whether the discount bought more expected value than it cost.
    discount_justified: bool
    #: The single reason the quote was refused, in one line. The
    #: warning at the bottom of the summary quotes this, because a
    #: warning that says "quoted $7,400 against a floor of $7,133"
    #: for a quote that is *above* the floor tells the reader
    #: nothing about why the quote is on the list at all.
    refusal_reason: str
    reasons: list[str]


def cost_line(item: LineItem, basis: CostBasis) -> LineCost:
    """Cost one line item.

    A line's direct cost is its materials plus the hours it takes
    times what an hour costs. The overhead covers running the
    business, the contingency covers the things nobody thought of,
    and the two allowances cover the risk that sits inside the quote.

    Only a fixed-price line carries overrun risk. A time-and-
    materials line's overrun is invoiced, so charging for it would
    price the safest lines on a quote as though they were the
    riskiest.
    """
    labour = item.hours * item.hourly_cost
    direct_cost = item.cost + labour
    overhead = direct_cost * basis.overhead_multiplier
    contingency = direct_cost * basis.contingency_rate

    overrun_allowance = Decimal("0")
    if item.fixed_price:
        overrun_allowance = direct_cost * item.overrun_risk

    change_allowance = Decimal("0")
    if item.change_request_risk > 0:
        change_allowance = (
            direct_cost * item.change_request_risk * CHANGE_REQUEST_COST_SHARE
        )

    total_cost = direct_cost + overhead + contingency + overrun_allowance + change_allowance

    return LineCost(
        line_item=item,
        direct_cost=direct_cost,
        overhead=overhead,
        contingency=contingency,
        overrun_allowance=overrun_allowance,
        change_allowance=change_allowance,
        total_cost=total_cost,
    )


def _change_risk_factor(lines: list[LineCost]) -> Decimal:
    """How changeable the work on this quote is.

    The weighted average of the change-request risk across the
    lines, weighted by each line's share of the direct cost. A quote
    where no line is marked changeable gets a factor of zero and so
    gets no change allowance at all -- which is the point. Charging
    a flat allowance on every quote prices a stable hardware
    delivery exactly like a bespoke build.
    """
    total_direct = sum((line.direct_cost for line in lines), Decimal("0"))
    if total_direct <= 0:
        return Decimal("0")
    weighted = sum(
        (
            line.line_item.change_request_risk * line.direct_cost
            for line in lines
        ),
        Decimal("0"),
    )
    return weighted / total_direct


def cost_quote(quote: Quote, basis: CostBasis, policy: PricingPolicy) -> QuoteCost:
    """Cost the whole quote.

    The change-request allowance is the one piece that is not simply
    the sum of the lines. It is a share of the *quoted price*,
    because a change request eats into what the client pays, and it
    is scaled by how changeable the work actually is.

    The policy's allowance is the ceiling: the most of the price a
    change request can be expected to eat when the work is as
    changeable as it can be. The weighted change risk scales it
    down for the work that is not. A quote where no line is marked
    changeable gets nothing at all, which is the point -- a flat
    allowance on every quote prices a stable hardware delivery
    exactly like a bespoke build.

    The line-level change costs are kept too, so the report can show
    what the risk was worth in money rather than as a percentage
    nobody can argue with.
    """
    lines = [cost_line(item, basis) for item in quote.line_items]

    direct_cost = sum((line.direct_cost for line in lines), Decimal("0"))
    overhead = sum((line.overhead for line in lines), Decimal("0"))
    contingency = sum((line.contingency for line in lines), Decimal("0"))
    overrun_allowance = sum((line.overrun_allowance for line in lines), Decimal("0"))

    change_factor = _change_risk_factor(lines)
    change_allowance = (
        quote.quoted_price * policy.change_request_allowance * change_factor
    )

    total_cost = direct_cost + overhead + contingency + overrun_allowance + change_allowance

    # Two margins, and the difference between them is the whole point.
    #
    # `margin_at_quoted_price` is the margin *before* the risk is
    # charged -- it is what the naive tool sees, and it is the number
    # on the proposal.
    #
    # `margin_if_risk` is the margin *after* the risk, which is the
    # margin the business actually keeps. The risk is already inside
    # `total_cost`, so it is not subtracted a second time here: the
    # two figures differ by exactly the allowances, which is the
    # amount the risk is worth.
    margin_at_quoted_price = Decimal("0")
    margin_if_risk = Decimal("0")
    if quote.quoted_price > 0:
        cost_before_risk = total_cost - overrun_allowance - change_allowance
        margin_at_quoted_price = (quote.quoted_price - cost_before_risk) / quote.quoted_price
        margin_if_risk = (quote.quoted_price - total_cost) / quote.quoted_price

    return QuoteCost(
        lines=tuple(lines),
        direct_cost=direct_cost,
        overhead=overhead,
        contingency=contingency,
        overrun_allowance=overrun_allowance,
        change_allowance=change_allowance,
        total_cost=total_cost,
        margin_at_quoted_price=margin_at_quoted_price,
        margin_if_risk=margin_if_risk,
    )


def list_price_for(quote: Quote, cost: QuoteCost, policy: PricingPolicy) -> Decimal:
    """The reference price a discount is measured against.

    For a client the seller has quoted before, it is the price they
    quoted last time -- that is a price the client has already seen,
    so coming off it is a discount the client can see.

    For a new client there is no such price. What there is instead is
    what the seller's own target margin says the work is worth, and
    that is *not* a discount to be measured: a quote that lands
    exactly on the target margin would then read as a 35% discount
    from itself, and the discount check would fire on every healthy
    deal.

    So the discount is only measured against a real reference price.
    For a new client the reference is the price the work is worth,
    and the discount is zero -- because nothing was discounted. The
    quote is simply priced below what the seller would have liked.
    That is what the margin is for.
    """
    if quote.previous_quote_price is not None:
        return quote.previous_quote_price
    if policy.target_margin >= 1:
        return cost.total_cost
    return cost.total_cost / (Decimal("1") - policy.target_margin)


def discount_for(quote: Quote, list_price: Decimal) -> Decimal:
    """How far below the reference price this quote is.

    Zero unless the seller has quoted this client before. A quote to
    a new client has not been discounted off anything the client
    knows about, so there is no discount to police.
    """
    if quote.previous_quote_price is None:
        return Decimal("0")
    if list_price <= 0:
        return Decimal("0")
    discount = (list_price - quote.quoted_price) / list_price
    if discount < 0:
        return Decimal("0")
    return discount


def win_probability_at(
    quote: Quote, price: Decimal, list_price: Decimal
) -> Decimal:
    """How likely the deal is to close at a given price.

    The chance of closing is not a constant the seller typed in. A
    lower price closes more often, and how much more depends on the
    segment: a budget client changes their mind about a price far
    more readily than an enterprise one.

    So a discount is not free money. It is a bet that a lower price
    closes more often, and the tool checks whether the bet paid.

    The bet is only meaningful when there *is* a discount, measured
    against a reference price the client has already seen. Without
    one there is no movement to apply and the base probability stands.

    The movement is *up* as the price falls. A cheaper quote closes
    more often, and that is the whole reason a discount is worth
    giving: the price given up buys the extra chance of closing.
    The sensitivity sets how much that extra chance is worth to this
    segment -- a budget client moves a lot on price, an enterprise
    one barely moves at all.
    """
    base = quote.win_probability
    if list_price <= 0:
        return base
    relative_discount = (list_price - price) / list_price
    if relative_discount <= 0:
        return base
    sensitivity = SEGMENT_PRICE_SENSITIVITY[quote.segment]
    probability = base * (Decimal("1") + sensitivity * relative_discount)
    if probability < MINIMUM_WIN_PROBABILITY:
        return MINIMUM_WIN_PROBABILITY
    if probability > Decimal("1"):
        return Decimal("1")
    return probability


def floor_price_for(cost: QuoteCost, policy: PricingPolicy) -> Decimal:
    """The lowest price the deal can be sold at.

    The cost has already had the risk taken off the top of it, so
    this is the price at which the risk is paid for and nothing more
    is left. Below it, the business is not making money on the work.
    """
    if policy.floor_margin >= 1:
        return cost.total_cost
    return cost.total_cost / (Decimal("1") - policy.floor_margin)


def expected_value(price: Decimal, cost: Decimal, probability: Decimal) -> Decimal:
    """What the deal is worth in expectation.

    The margin if it closes, weighted by the chance that it does.
    This is the number that decides whether a bigger price is a
    better price.

    The cost is the risk-adjusted one, because the risk is carried
    whether the deal closes or not.
    """
    return (price - cost) * probability


def _counter_price(
    floor_price: Decimal,
    quote: Quote,
    policy: PricingPolicy,
) -> Decimal:
    """The price to counter with.

    The counter has to be above the floor, inside the client's
    budget, and above what was quoted -- because a counter below what
    the seller already asked for is not a counter, it is a
    concession, and a counter above the budget is a refusal with
    extra steps.

    Where the budget is known, the counter claims a share of the
    headroom between the floor and the budget and leaves the rest as
    room to concede. Where it is not known, the counter falls back to
    the floor plus a little, and the report says the budget was
    unknown so the counter is a guess.

    When the client's budget cannot reach the floor there is no price
    that is both above the floor and inside the budget, so the
    counter is the floor -- what the seller would have to be paid --
    and the engine walks away rather than negotiating. The counter is
    not clamped down to the budget here, because a counter below the
    floor is a price the seller cannot accept, and quoting it would
    be offering to lose money.
    """
    budget = quote.estimated_client_budget

    if budget is None:
        # No budget to aim at, so aim a little above the floor and
        # leave the rest of the quoted price as room to concede.
        counter = floor_price + policy.counter_aggression * (
            quote.quoted_price - floor_price
        )
    elif budget <= floor_price:
        # The client cannot afford the floor. There is nothing to
        # negotiate, so the counter is the floor and the engine walks
        # away.
        counter = floor_price
    else:
        # The counter claims a share of the headroom between the
        # floor and the budget, so it lands between the two and can
        # never be above the budget. The branches are doing the
        # clamping: there is no separate clamp to forget.
        counter = floor_price + policy.counter_aggression * (budget - floor_price)

    if counter < floor_price:
        counter = floor_price
    return counter


def judge_quote(quote: Quote, basis: CostBasis, policy: PricingPolicy) -> PriceVerdict:
    """Decide what to do about one quote."""
    reasons: list[str] = []

    cost = cost_quote(quote, basis, policy)

    # The reference price a discount would be measured against, and
    # how far below it this quote is. For a new client there is no
    # discount, because nothing was discounted.
    list_price = list_price_for(quote, cost, policy)
    discount = discount_for(quote, list_price)

    # The chance this closes at the price on the table, and at the
    # reference price, so the discount can be judged.
    probability = win_probability_at(quote, quote.quoted_price, list_price)

    # The risk weight for this client. A budget client's risk counts
    # for more, because a price is worth less to them and the risk is
    # a bigger share of it.
    #
    # The risk-adjusted cost is the cost the business is really
    # carrying. Everything downstream uses it: the floor price, the
    # margin that is reported, and the money the deal is worth. If
    # the floor price were worked out from one cost and the margin
    # from another, a quote could clear the floor margin and still
    # sit below the floor price, and the two numbers would disagree
    # about the same deal.
    #
    # The weight *replaces* the risk that is already inside
    # `cost.total_cost`; it does not sit on top of it. The allowances
    # are already charged once in the cost, and the weight says how
    # much they are worth for this client -- a budget client's risk
    # is worth a fifth more, an enterprise client's a quarter less.
    # Adding the weighted risk on top of a cost that already carries
    # the unweighted risk charges the risk twice for a mid-market
    # client and nearly three times for a budget one, and the margin
    # the seller is shown is wrong by the whole of the risk.
    risk_weight = SEGMENT_RISK_WEIGHT[quote.segment]
    base_risk = cost.overrun_allowance + cost.change_allowance
    risk_adjusted_cost = cost.total_cost - base_risk + risk_weight * base_risk
    floor_price = floor_price_for(
        QuoteCost(
            lines=cost.lines,
            direct_cost=cost.direct_cost,
            overhead=cost.overhead,
            contingency=cost.contingency,
            overrun_allowance=cost.overrun_allowance,
            change_allowance=cost.change_allowance,
            total_cost=risk_adjusted_cost,
            margin_at_quoted_price=cost.margin_at_quoted_price,
            margin_if_risk=cost.margin_if_risk,
        ),
        policy,
    )

    # The margin the business really keeps, on the risk-adjusted
    # cost. The margin before the risk is kept too, because the gap
    # between the two is what the risk is worth.
    margin_rate = Decimal("0")
    if quote.quoted_price > 0:
        margin_rate = (quote.quoted_price - risk_adjusted_cost) / quote.quoted_price
    margin_amount = quote.quoted_price - risk_adjusted_cost
    risk_adjusted_value = expected_value(
        quote.quoted_price, risk_adjusted_cost, probability
    )

    # Did the discount buy more expected value than it cost? The
    # comparison is only meaningful when there is a discount, because
    # without one the two prices are the same deal.
    list_probability = win_probability_at(quote, list_price, list_price)
    list_value = expected_value(list_price, risk_adjusted_cost, list_probability)
    discount_justified = discount <= 0 or risk_adjusted_value >= list_value

    # Walking away is not free. The sunk cost is charged against the
    # deal if it closes, and only the unrecoverable part is charged
    # against it if it does not.
    unrecoverable = (Decimal("1") - policy.sunk_cost_share) * quote.sunk_cost
    better_than_walking = margin_amount - unrecoverable

    counter_price = _counter_price(floor_price, quote, policy)

    decision = "accept"
    blocked = False
    refusal_reason = ""

    # A quote that is not executable is not a quote.
    if quote.has_breakdown:
        difference = abs(quote.lines_total - quote.quoted_price)
        if difference > MONEY_TOLERANCE:
            blocked = True
            refusal_reason = refusal_reason or "the line items do not add up to the quoted price"
            reasons.append(
                f"the line items add up to {quote.lines_total:.2f} against a quoted "
                f"price of {quote.quoted_price:.2f}, so {difference:.2f} of the price "
                "has not been costed"
            )

    if quote.quoted_price < risk_adjusted_cost:
        blocked = True
        refusal_reason = refusal_reason or "the price is below what it costs to deliver"
        reasons.append(
            f"the quoted price of {quote.quoted_price:.2f} is below the "
            f"{risk_adjusted_cost:.2f} it costs to deliver, so this is a loss"
        )

    if discount > policy.max_discount:
        blocked = True
        refusal_reason = refusal_reason or "the discount is past what the policy allows"
        reasons.append(
            f"the price is {discount:.1%} off the {list_price:.2f} price quoted "
            f"last time, past the {policy.max_discount:.1%} the policy allows"
        )

    if quote.win_probability < policy.minimum_win_probability:
        blocked = True
        refusal_reason = refusal_reason or "the chance of closing is under the minimum"
        reasons.append(
            f"the chance of closing is {quote.win_probability:.0%}, under the "
            f"{policy.minimum_win_probability:.0%} minimum, so the capacity it "
            "would take is worth more elsewhere"
        )

    # Below the floor price, but better than walking away. The sunk
    # cost is what makes this possible, and it is counted once,
    # here.
    below_floor = quote.quoted_price < floor_price

    # A client whose budget cannot reach the floor is not a
    # negotiation. There is no price that is both above the floor and
    # inside the budget, so any counter is either a price the seller
    # cannot accept or a price the client cannot pay. The deal is a
    # walk away.
    budget_below_floor = (
        quote.estimated_client_budget is not None
        and quote.estimated_client_budget <= floor_price
    )

    if blocked:
        decision = "walk away"
    elif budget_below_floor:
        decision = "walk away"
        refusal_reason = refusal_reason or "the client's budget is below the floor price"
        reasons.append(
            f"the client's budget of {quote.estimated_client_budget:.2f} is below "
            f"the {floor_price:.2f} floor price, so there is no price that is both "
            "worth taking and affordable and the deal is a walk away rather than a "
            "negotiation"
        )
    elif below_floor and quote.sunk_cost > 0 and better_than_walking > 0:
        decision = "accept"
        reasons.append(
            f"the price is under the {floor_price:.2f} floor, but the deal is "
            f"{better_than_walking:.2f} better than walking away once the "
            f"{unrecoverable:.2f} of sunk cost that cannot be recovered is counted"
        )
    elif below_floor:
        decision = "counter"
    elif margin_rate < policy.target_margin:
        decision = "counter"
    elif discount > 0 and not discount_justified:
        decision = "counter"
        reasons.append(
            f"the discount of {discount:.1%} is worth {risk_adjusted_value:.2f} in "
            f"expectation against {list_value:.2f} at the price quoted last time, "
            "so it cost more than it bought"
        )

    if margin_rate < policy.target_margin:
        if decision == "accept":
            # The deal was taken anyway, because walking away would
            # have cost more. Saying "below the target" on its own
            # reads like a reason not to take it.
            reasons.append(
                f"the margin of {margin_rate:.1%} is below the "
                f"{policy.target_margin:.1%} target, and it was taken anyway because "
                "the sunk cost made it the better deal"
            )
        else:
            reasons.append(
                f"the quoted price leaves a margin of {margin_rate:.1%}, below the "
                f"{policy.target_margin:.1%} target"
            )

    if cost.overrun_allowance > 0:
        reasons.append(
            f"an overrun on the fixed-price work is expected and is charged at "
            f"{cost.overrun_allowance:.2f}"
        )

    if cost.change_allowance > 0:
        reasons.append(
            f"the work on this quote is changeable, so the change allowance of "
            f"{cost.change_allowance:.2f} is charged against the price"
        )

    if cost.overrun_allowance > 0 or cost.change_allowance > 0:
        reasons.append(
            f"the risk in this quote is worth "
            f"{cost.overrun_allowance + cost.change_allowance:.2f}, so the margin "
            f"falls from {cost.margin_at_quoted_price:.1%} to {margin_rate:.1%}"
        )

    if quote.estimated_client_budget is not None:
        if quote.estimated_client_budget > floor_price:
            reasons.append(
                f"the client's budget of {quote.estimated_client_budget:.2f} leaves "
                f"{quote.estimated_client_budget - floor_price:.2f} of room above the "
                "floor price"
            )
        elif not budget_below_floor:
            # When the budget is below the floor the deal has already
            # been walked away from above, and that reason says it
            # better than this one would. Saying it twice makes the
            # page read as though there were two separate problems.
            reasons.append(
                f"the client's budget of {quote.estimated_client_budget:.2f} is below "
                f"the {floor_price:.2f} floor price, so there is nothing to negotiate"
            )
    else:
        reasons.append(
            "the client's budget is unknown, so the counter price is a midpoint "
            "between the floor and the quoted price"
        )

    # The expectation line has to agree with the decision above it.
    #
    # On a quote that is being taken, "the deal is worth $6,888 in
    # expectation" is the point. On a quote that is being refused, the
    # same sentence reads as an endorsement sitting under a WALK AWAY
    # heading, and the seller is left wondering why the deal was
    # refused when it is worth something. A positive number under a
    # refusal has to say what the refusal is actually about.
    if risk_adjusted_value > 0:
        if decision == "walk away":
            reasons.append(
                f"the deal would be worth {risk_adjusted_value:.2f} in expectation at "
                f"a {probability:.0%} chance of closing, but the reasons above are "
                "what it has to be accepted on"
            )
        else:
            reasons.append(
                f"the deal is worth {risk_adjusted_value:.2f} in expectation at a "
                f"{probability:.0%} chance of closing"
            )

    return PriceVerdict(
        quote=quote,
        policy=policy,
        cost=cost,
        decision=decision,
        floor_price=floor_price,
        counter_price=counter_price,
        margin_amount=margin_amount,
        margin_rate=margin_rate,
        risk_adjusted_value=risk_adjusted_value,
        better_than_walking=better_than_walking,
        list_price=list_price,
        discount=discount,
        win_probability=probability,
        discount_justified=discount_justified,
        refusal_reason=refusal_reason,
        reasons=reasons,
    )


def judge_all(
    quotes: list[Quote], basis: CostBasis, policy: PricingPolicy
) -> list[PriceVerdict]:
    """Judge every quote, the ones that need a decision first.

    A list sorted by quote reference is a list nobody reads. The
    quotes that have to be walked away from come first, because they
    are the ones that need a person, and the ones that can be
    accepted come last.
    """
    verdicts = [judge_quote(quote, basis, policy) for quote in quotes]

    def urgency(verdict: PriceVerdict) -> tuple[int, Decimal, str]:
        order = {"walk away": 0, "counter": 1, "accept": 2}
        return (order.get(verdict.decision, 3), verdict.floor_price, verdict.quote.client)

    return sorted(verdicts, key=urgency)
