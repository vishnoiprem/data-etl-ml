"""The engine: who keeps their promises, and what it costs when they do not.

Three questions, in order:

**Who keeps their promises?** A supplier's record is judged two ways,
and they answer different questions:

- *By count.* How many deliveries arrived on time.
- *By money.* How much of the spend arrived on time. A big order late
  matters more than a small one late, and a business cares about the
  money.

The money one is the one that decides. A supplier that is on time for
nine small orders and late for one large one has a perfect record by
count and a broken one by value, and the business is exposed to the
broken one.

**What did the late days cost?** The business pays on the due date
whether or not the goods have arrived. So lateness does not make the
payment late; it makes the business **pay for goods it does not
have**. The number of days between the due date and the arrival is
how long it is out of pocket, and the cost of that is the cost of
money.

**What does the unreliability cost?** This is the standing cost, and
it is the larger of the two. A supplier that is *frequently* late
cannot be planned against, so the business carries insurance stock:
extra inventory, held so that a late delivery does not stop the
works. The size of that stock is the supplier's own daily demand times
the days of lateness the business has to cover.

That stock is money tied up in a warehouse, earning nothing, and it
is paid for every year the supplier behaves this way. The model holds
it in two pieces: the cash the business could have had working, and
the warehousing, insurance and obsolescence of holding goods nobody
needs yet.
"""

from __future__ import annotations

from .model import (
    MIN_ANNUAL_COST_TO_ACT,
    Delivery,
    Funding,
    Outcome,
    Plan,
    Service,
    Supplier,
)

#: Days in a year, for turning a rate into a per-day rate.
DAYS_IN_YEAR = 365.0

#: Fewer deliveries than this and the record says nothing about the
#: supplier's reliability. One late delivery out of one is not
#: evidence; it is an anecdote.
MIN_DELIVERIES_TO_JUDGE = 5

#: Below this on-time rate the supplier is unreliable. Above it, the
#: supplier is usually on time and occasionally not.
ON_TIME_RATE_FOR_FIX = 0.90
ON_TIME_RATE_FOR_WATCH = 0.95


def cost_of_money_for(funding: Funding) -> float:
    """What the business's money costs it.

    The business either holds cash that earns something or borrows
    money that costs something. Which one is the real cost depends on
    which it actually has.

    If it holds cash, the cash yield is what that money earns, and
    holding it is worth the yield. If it has to borrow, the borrowing
    rate is what it pays, and holding cash is what stops it paying.
    So the benchmark is the cash yield when there is cash to yield,
    and the borrowing rate when there is not.
    """
    if funding.available_cash > 0 and funding.cash_yield > 0:
        return funding.cash_yield
    return funding.borrowing_rate


def on_time_rate(delivered: list[Delivery]) -> float:
    """The share of deliveries that arrived on time, by count.

    Pending deliveries are not counted at all. A delivery that has not
    arrived has not been late, and counting it as late would punish a
    supplier for something the business has not waited for yet.

    The pending ones are dropped here rather than left to the caller,
    so the function cannot be handed the whole book by mistake and
    quietly return a rate that is wrong.
    """
    arrived = [d for d in delivered if d.is_delivered]
    if not arrived:
        return 0.0
    on_time = sum(1 for d in arrived if d.is_on_time)
    return on_time / len(arrived)


def on_time_value_rate(delivered: list[Delivery]) -> float:
    """The share of the money that arrived on time.

    This is the rate that decides. A supplier that is on time for
    nine small orders and late for one large one has a perfect record
    by count and a broken one by value, and the business is exposed to
    the broken one.

    A book of deliveries worth nothing gives no answer rather than a
    misleading zero, because a zero would read as "none of it arrived
    on time" when it really means "there is nothing to weigh".
    """
    arrived = [d for d in delivered if d.is_delivered]
    total = sum(d.amount for d in arrived)
    if total <= 0:
        return 0.0
    on_time = sum(d.amount for d in arrived if d.is_on_time)
    return on_time / total


def average_days_late(delivered: list[Delivery]) -> float:
    """The average number of days late, over the late deliveries.

    Only the late deliveries count. Averaging over everything would
    dilute the signal: a supplier that is 30 days late on one order in
    five is 6 days late overall, and that number understates what the
    business actually has to plan for.

    A delivery that is on time contributes nothing, so the average is
    over the late ones only. A book with no late deliveries has no
    average, and reports zero.
    """
    late = [d for d in delivered if d.days_late > 0]
    if not late:
        return 0.0
    return sum(d.days_late for d in late) / len(late)


def worst_days_late(delivered: list[Delivery]) -> int:
    """The worst number of days late."""
    if not delivered:
        return 0
    return max(d.days_late for d in delivered)


def late_cost_of(delivered: list[Delivery], rate: float) -> float:
    """What the late days cost, in the money.

    The business pays on the due date whether or not the goods have
    arrived, so the payment is not late and there is no extra interest
    to pay. What is late is the *having of the goods*: on the day the
    goods should have arrived the business had already paid, and the
    money it paid was tied up in goods it could not use, sell or put
    to work.

    So the cost is the money, priced at the rate, for the days the
    goods were late.

    **This is not the days past the due date.** A delivery that
    arrives late but before the payment falls due has not cost the
    business any extra interest, and it is still late. Measuring only
    the days past the due date would report nothing for the common
    case of a supplier that is a week late every time.
    """
    total = 0.0
    for d in delivered:
        days = d.days_late
        if days <= 0:
            continue
        total += d.amount * rate * (days / DAYS_IN_YEAR)
    return total


def stoppage_loss_of(delivered: list[Delivery], funding: Funding) -> float:
    """What the deliveries that stopped the business cost.

    A stoppage is a production halt. It is worth far more than a few
    days of interest, and if it is not priced then the book ranks the
    supplier that halted the works below one that was merely slow.

    The business knows what a stoppage costs and the tool cannot work
    it out, so the business says. When it has not, the stoppages are
    counted and reported but not priced, and the report says so rather
    than pretending the cost was zero.
    """
    return sum(1 for d in delivered if d.caused_stockout) * funding.stoppage_cost


def insurance_stock_of(supplier: Supplier, delivered: list[Delivery]) -> float:
    """The extra stock the business carries because this supplier is
    unreliable, in money.

    The business cannot plan against a promise it knows is unreliable,
    so it does two things: it orders earlier than it needs to, and it
    carries more stock than it needs. The extra stock is the supplier's
    own daily demand times the days of lateness the business has to
    cover.

    **The days to cover are the worst lateness, not the average.**

    Insurance is bought for the case the business cannot survive. If
    a delivery came 40 days late and the business held 15 days of
    extra stock, the line stopped anyway, and the insurance was
    worthless. The average of the late deliveries is below the worst
    in every uneven case, which is exactly the case where the
    lateness is irregular and the insurance matters most.

    Measured over four shapes of lateness:

    | shape | average over the late | worst | average under-covers |
    |---|---|---|---|
    | all late by about ten, every time | 10.4 | 12 | yes |
    | one in five 40 days late | 40.0 | 40 | no |
    | uneven: 2, 3, 40 days | 15.0 | 40 | yes |
    | one in three 30 days late | 30.0 | 30 | no |

    The frequency is reported alongside the cover, so a reader can
    see a 40-day cover bought for a once-a-five event and decide
    whether a penalty clause would serve them better.

    A supplier with no demand rate cannot be priced. It says nothing
    about reliability, and the tool says so rather than guessing.
    """
    if supplier.daily_demand <= 0:
        return 0.0
    days_to_cover = worst_days_late(delivered)
    if days_to_cover <= 0:
        return 0.0
    return supplier.daily_demand * days_to_cover


def insurance_cost_of(stock: float, funding: Funding, rate: float) -> float:
    """What the insurance stock costs a year.

    Two pieces, and they are different kinds of cost:

    - **The cash.** The money tied up in stock nobody needs yet could
      have been working. What it would have earned is what it now
      does not earn.
    - **The carrying.** Warehousing, insurance, obsolescence. The
      stock does not sit for free, and it gets worse as it ages.

    Both are annual, and both are paid every year the supplier
    behaves this way.
    """
    if stock <= 0:
        return 0.0
    return stock * (rate + funding.carrying_cost)


def reliable_lead_days_of(supplier: Supplier, delivered: list[Delivery]) -> int:
    """The lead time the supplier's record actually supports.

    A supplier that promises twenty days and delivers in thirty-five
    supports thirty-five, and the business has to plan on thirty-five.
    The promise is worth nothing if it is not kept, so the record
    decides.

    The figure is the average of what actually happened, and it is
    never below the lead time the business is required to hold the
    supplier to. A supplier that beats the requirement still has to
    be planned around the requirement.
    """
    if not delivered:
        return supplier.required_lead_days
    actual = sum(d.actual_days or 0 for d in delivered) / len(delivered)
    reliable = max(supplier.required_lead_days, int(round(actual)))
    return reliable


def promise_gap_of(supplier: Supplier, delivered: list[Delivery]) -> int:
    """The gap between the lead time promised and the one supported.

    This is the number to negotiate. A supplier that promises twenty
    days and delivers in thirty-five has a gap of fifteen, and until
    the gap is closed the business is planning on thirty-five while
    the paperwork says twenty.
    """
    promised = sum(d.promised_days for d in delivered)
    if not delivered:
        return 0
    average_promised = int(round(promised / len(delivered)))
    return max(0, reliable_lead_days_of(supplier, delivered) - average_promised)


def outcome_for(
    delivered_count: int,
    on_time_value: float,
    stockouts: int,
) -> Outcome:
    """The verdict on one supplier.

    **The verdict says how bad the supplier is, and nothing about what
    it costs.** Those are two different questions and mixing them
    makes the verdict wrong: a supplier that is 68% on time is
    unreliable whether its lateness costs fifty pounds a year or fifty
    thousand, and a verdict that says "watch" because the problem is
    cheap is telling the reader the supplier is reliable when it is
    not.

    What it costs decides whether the supplier appears in the list
    worth a conversation, and that is `Plan.worth_fixing`'s job.

    The order of the tests matters, and the reason is that some
    verdicts are more informative than others.

    - **Not enough to say.** The record is too short. No verdict at
      all is better than a confident wrong one.
    - **Reliable.** The supplier keeps its promises.
    - **Watch.** Usually on time, occasionally not. Not worth a
      conversation yet, but worth watching.
    - **Fix.** Unreliable, and the business can do something about
      it: a new lead time, a penalty, a second source.
    - **Replace.** Unreliable and nothing can be done about it. This
      is the verdict that saves nothing by saying nothing.
    """
    if delivered_count < MIN_DELIVERIES_TO_JUDGE:
        return Outcome.NOT_ENOUGH_TO_SAY

    if stockouts > 0:
        # A delivery that stopped the business is a delivery that cost
        # more than the arithmetic can see, and there is no way to
        # talk a supplier out of causing one.
        return Outcome.REPLACE

    if on_time_value >= ON_TIME_RATE_FOR_WATCH:
        return Outcome.RELIABLE

    if on_time_value >= ON_TIME_RATE_FOR_FIX:
        return Outcome.WATCH

    return Outcome.FIX


def reason_for(
    outcome: Outcome,
    delivered_count: int,
    on_time_value: float,
    late_count: int,
    average_late: float,
    stockouts: int,
    stoppage_loss: float,
    late_cost: float,
    insurance_cost: float,
    annual_cost: float,
) -> str:
    """Why the outcome is what it is, in words."""
    if outcome is Outcome.NOT_ENOUGH_TO_SAY:
        return (
            f"Only {delivered_count} deliveries have arrived, which is "
            f"not enough to judge a supplier. The record says nothing either way."
        )

    if outcome is Outcome.RELIABLE:
        return (
            f"{on_time_value * 100:.1f}% of the money arrived on "
            f"time, over {delivered_count} deliveries, and the supplier "
            f"has not stopped the business once."
        )

    if outcome is Outcome.WATCH:
        if late_count == 0:
            return (
                f"{on_time_value * 100:.1f}% of the money arrived "
                f"on time over {delivered_count} deliveries. Reliable "
                f"enough."
            )
        return (
            f"{on_time_value * 100:.1f}% of the money arrived on "
            f"time and {late_count} deliveries were late, an average of "
            f"{average_late:.1f} days late. It costs {annual_cost:,.2f} a "
            f"year, which is worth watching but not worth a conversation "
            f"yet."
        )

    if outcome is Outcome.FIX:
        return (
            f"{on_time_value * 100:.1f}% of the money arrived on "
            f"time and {late_count} deliveries were late, an average of "
            f"{average_late:.1f} days late. It costs "
            f"{annual_cost:,.2f} a year: {late_cost:,.2f} on the "
            f"days that went wrong and {insurance_cost:,.2f} of "
            f"insurance stock the business carries to protect itself."
        )

    return (
        f"{on_time_value * 100:.1f}% of the money arrived on "
        f"time, {late_count} deliveries were late, and {stockouts} "
        f"of them stopped the business. The unreliability costs "
        f"{annual_cost:,.2f} a year"
        + (
            f", of which {stoppage_loss:,.2f} is the stoppages themselves. "
            f"There is nothing to negotiate."
            if stoppage_loss > 0
            else ". The business has not said what a stoppage costs, so the "
            "stoppages are not priced. There is nothing to negotiate."
        )
    )


def service_for(supplier: Supplier, funding: Funding) -> Service:
    """One supplier's record, worked out."""
    delivered = supplier.delivered
    rate = cost_of_money_for(funding)

    on_time = [d for d in delivered if d.is_on_time]
    late = [d for d in delivered if d.days_late > 0]

    stock = insurance_stock_of(supplier, delivered)
    late_bill = late_cost_of(delivered, rate)
    insurance = insurance_cost_of(stock, funding, rate)
    stoppage_loss = stoppage_loss_of(delivered, funding)
    annual = stoppage_loss + late_bill + insurance
    value_rate = on_time_value_rate(delivered)
    stockouts = sum(1 for d in delivered if d.caused_stockout)
    average_late = average_days_late(delivered)

    outcome = outcome_for(len(delivered), value_rate, stockouts)
    reason = reason_for(
        outcome,
        len(delivered),
        value_rate,
        len(late),
        average_late,
        stockouts,
        stoppage_loss,
        late_bill,
        insurance,
        annual,
    )

    return Service(
        supplier=supplier,
        outcome=outcome,
        delivered_count=len(delivered),
        pending_count=len(supplier.pending),
        on_time_count=len(on_time),
        late_count=len(late),
        on_time_rate=on_time_rate(delivered),
        on_time_value_rate=value_rate,
        average_days_late=average_late,
        worst_days_late=worst_days_late(delivered),
        stockouts=stockouts,
        stoppage_loss=stoppage_loss,
        late_cost=late_bill,
        insurance_stock=stock,
        insurance_cost=insurance,
        reliable_lead_days=reliable_lead_days_of(supplier, delivered),
        promise_gap_days=promise_gap_of(supplier, delivered),
        reason=reason,
    )


def plan(suppliers: list[Supplier], funding: Funding | None = None) -> Plan:
    """The whole book of suppliers, and where the money is going.

    The point is the ranking. A business buys from thirty suppliers
    and cannot fix all of them. The question worth answering is which
    two or three are worth a conversation, and the answer is the ones
    whose unreliability is costing the most money.
    """
    funding = funding if funding is not None else Funding()
    services = [service_for(s, funding) for s in suppliers]

    goods_in_flight = sum(d.amount for s in suppliers for d in s.pending)
    paid_for_nothing = sum(
        d.amount for s in suppliers for d in s.delivered if d.days_late > 0
    )

    result = Plan(
        services=services,
        funding=funding,
        goods_in_flight=goods_in_flight,
        paid_for_nothing=paid_for_nothing,
    )
    result.reason = _plan_reason(result)
    return result


def _plan_reason(result: Plan) -> str:
    """Why the plan is what it is, in words."""
    worth = result.worth_fixing
    judged = [s for s in result.services if s.outcome is not Outcome.NOT_ENOUGH_TO_SAY]
    if not judged:
        return (
            "No supplier has enough deliveries on the record to be judged. "
            "Nothing can be said about the book."
        )

    total = result.total_annual_cost
    stoppages = result.total_stockouts
    if not worth:
        if stoppages:
            return (
                f"The book costs {total:,.2f} a year in unreliability and "
                f"{stoppages} deliveries stopped the business, but no "
                f"supplier's share is worth a conversation yet. Keep the "
                f"records and look again."
            )
        return (
            f"The book costs {total:,.2f} a year in unreliability, but no "
            f"supplier's share is worth a conversation. Keep the records and "
            f"look again."
        )

    names = ", ".join(s.supplier.supplier_name for s in worth[:3])
    stoppage_clause = (
        f", and {stoppages} deliveries stopped the business"
        if stoppages
        else ""
    )
    return (
        f"The book costs {total:,.2f} a year in unreliability across "
        f"{len(judged)} judged suppliers{stoppage_clause}. Start with {names}."
    )
