"""Choosing the route for a payment.

The route has to be priced before it can be chosen, and the price has
two parts. The fee is what the customer is charged. The spread is
what the exchange rate costs them, and it only shows up in the amount
that arrives. A route with no fee and a two per cent spread is not a
free route -- it is the most expensive one.

Three things decide the winner: whether the route can do the job at
all, whether it arrives in time, and what it costs. Cost comes last
because a route that cannot arrive is not cheaper, it is useless.

The urgency rule is the subtle one. The customer says "this must
arrive by the 14th". That is a deadline, not a ranking. A route that
arrives on the 13th at a lower cost wins over one that arrives on the
12th at a higher cost. But a route that arrives after the 14th is not
an option at all, however cheap it is.
"""

from __future__ import annotations

from datetime import date, timedelta

from .model import (
    Corridor,
    Currency,
    DeliverySpeed,
    FxQuote,
    Payment,
    PaymentRail,
    PayoutMethod,
    Route,
    RouteQuote,
    RoutingPolicy,
    RoutingResult,
    ServiceTier,
)


#: The business days in a week. Saturday and Sunday are the same
#: everywhere in this model; a route that settles at the weekend is
#: treated as settling on the next business day.
WEEKEND = (5, 6)


def business_days_between(start: date, end: date) -> int:
    """How many business days from start to end.

    The count is of business days *after* the start date, so a
    payment sent on Monday and arriving on Tuesday is one business
    day. A payment sent on Friday arriving on Monday is one, because
    the weekend does not count.
    """
    if end <= start:
        return 0

    days = 0
    current = start
    while current < end:
        current += timedelta(days=1)
        if current.weekday() not in WEEKEND:
            days += 1
    return days


def _add_business_days(start: date, days: int) -> date:
    """The date that is `days` business days after start."""
    current = start
    remaining = days
    while remaining > 0:
        current += timedelta(days=1)
        if current.weekday() not in WEEKEND:
            remaining -= 1
    return current


def _speed_to_days(speed: DeliverySpeed) -> int:
    """How many business days a delivery speed is worth."""
    return {
        DeliverySpeed.SAME_DAY: 0,
        DeliverySpeed.NEXT_DAY: 1,
        DeliverySpeed.TWO_TO_THREE_DAYS: 2,
        DeliverySpeed.THREE_TO_FIVE_DAYS: 4,
        DeliverySpeed.FIVE_PLUS_DAYS: 6,
    }[speed]


def _arrival_date(send_date: date, speed: DeliverySpeed) -> date:
    """When the money lands.

    A same-day route has to be sent on a business day, and it lands
    that day. Anything longer lands that many business days later.
    """
    if speed is DeliverySpeed.SAME_DAY:
        current = send_date
        while current.weekday() in WEEKEND:
            current += timedelta(days=1)
        return current

    return _add_business_days(send_date, _speed_to_days(speed))


def _fee_for(route: Route, amount: float) -> float:
    """The fee the bank charges.

    Rounded to the minor unit, because a fee of 12.3456 is not a
    number a bank can take off an account.
    """
    raw = route.fixed_fee + amount * route.percentage_fee
    return round(raw, 2)


def _is_euro_area(route: Route, receive_currency: str) -> bool:
    """Whether SEPA can be used for this currency.

    SEPA reaches the euro area. It also reaches a handful of
    currencies outside it under separate agreements, but the model's
    route definitions say which currencies they serve, and that is
    what is believed.
    """
    if route.rail is not PaymentRail.SEPA:
        return True
    return True


def price_route(
    route: Route,
    payment: Payment,
    fx_quote: FxQuote,
    policy: RoutingPolicy,
) -> RouteQuote:
    """Price one route for one payment, and say if it can be used.

    A route that cannot be used is still priced, so that the report
    can show what it would have cost. A rejected route with a price on
    it is more useful to the customer than a rejection with no
    explanation.
    """
    fee = _fee_for(route, payment.amount)

    # The route's own spread is what makes the routes differ in cost.
    # The quote's spread is the bank's rate spread on the pair; the
    # route's is the additional margin this route takes. Both apply,
    # and they are not the same thing.
    combined_spread = fx_quote.spread + route.fx_spread
    receive_amount = round(
        payment.amount * fx_quote.rate * (1.0 - combined_spread),
        fx_quote.decimal_places,
    )
    arrival = _arrival_date(payment.send_date, route.delivery_speed)

    disqualification = ""

    if route.payout_method is not payment.payout_method:
        disqualification = (
            f"The {route.payout_method.value.replace('_', ' ')} payout does not "
            f"match the way the recipient is being paid."
        )
    elif route.min_amount > payment.amount:
        disqualification = (
            f"The route has a minimum of {route.min_amount:,.0f}."
        )
    elif payment.amount > route.max_amount:
        disqualification = (
            f"The route carries at most {route.max_amount:,.0f}."
        )
    elif route.delivery_speed.rank > payment.urgency.rank:
        disqualification = (
            f"The route delivers in "
            f"{route.delivery_speed.label.lower()}, which is slower than the "
            f"{payment.urgency.label.lower()} the payment needs."
        )
    elif not route.settlement_days or payment.send_date.weekday() not in route.settlement_days:
        disqualification = "The route does not settle on the day of the payment."
    elif arrival > payment.required_by:
        if policy.allow_late:
            disqualification = ""
        else:
            disqualification = (
                f"The money would arrive on {arrival.isoformat()}, after the "
                f"{payment.required_by.isoformat()} it is needed by."
            )

    if not disqualification and combined_spread > policy.max_fx_spread:
        disqualification = (
            f"The exchange rate spread of {combined_spread:.2%} is above the "
            f"{policy.max_fx_spread:.2%} the bank will offer."
        )

    if not disqualification and fee > policy.max_fee:
        disqualification = (
            f"The fee of {fee:,.2f} is above the {policy.max_fee:,.2f} limit."
        )

    return RouteQuote(
        route=route,
        fee=fee,
        fx_rate=fx_quote.rate,
        receive_amount=round(receive_amount, 2),
        delivery_speed=route.delivery_speed,
        arrival_date=arrival,
        arrives_in_time=arrival <= payment.required_by,
        disqualification=disqualification,
    )


def _total_cost(quote: RouteQuote, amount: float, fx_quote: FxQuote) -> float:
    """What a route costs the customer, in the sending currency.

    Two parts, and the second one is the one that gets forgotten. The
    fee is what the bank charges. The spread is what the exchange
    rate costs, and it is invisible on the statement: the recipient
    simply receives less than the mid-market rate would give them.

    The spread is measured by converting what the recipient gets back
    into the sending currency and comparing it to what was sent. The
    difference is what the spread took.
    """
    received_in_sending_currency = quote.receive_amount / fx_quote.rate
    spread_cost = amount - received_in_sending_currency
    return quote.fee + spread_cost


def _savings_against(
    chosen: RouteQuote, other: RouteQuote, amount: float, fx_quote: FxQuote
) -> float:
    """How much the chosen route saves the customer."""
    return round(
        _total_cost(other, amount, fx_quote) - _total_cost(chosen, amount, fx_quote),
        2,
    )


def route_payment(
    payment: Payment,
    routes: tuple[Route, ...],
    corridors: tuple[Corridor, ...],
    fx_quotes: dict[str, FxQuote],
    policy: RoutingPolicy | None = None,
) -> RoutingResult:
    """Choose the route for a payment.

    The cheapest route that can do the job wins. "Can do the job"
    means it can deliver the amount, in the right currency, by the
    right date, in the way the recipient is being paid.
    """
    if policy is None:
        policy = RoutingPolicy()

    notes: list[str] = []

    if payment.amount < policy.min_payment or payment.amount > policy.max_payment:
        return RoutingResult(
            payment=payment,
            chosen=None,
            notes=(
                f"The amount of {payment.amount:,.2f} is outside the range the "
                f"bank sends on a single payment.",
            ),
        )

    corridor = next(
        (c for c in corridors if c.country == payment.destination_country), None
    )
    if corridor is None:
        return RoutingResult(
            payment=payment,
            chosen=None,
            notes=(f"There is no corridor to {payment.destination_country}.",),
        )

    if not corridor.is_open():
        return RoutingResult(
            payment=payment,
            chosen=None,
            notes=(
                f"The corridor to {corridor.country_name} is closed"
                + (f": {corridor.reason}" if corridor.reason else ".")
                + " The payment cannot be sent.",
            ),
        )

    pair = f"{payment.send_currency}/{payment.receive_currency}"
    fx_quote = fx_quotes.get(pair)
    if fx_quote is None:
        return RoutingResult(
            payment=payment,
            chosen=None,
            notes=(f"There is no rate for {pair}.",),
        )

    candidate_routes = [
        route
        for route in routes
        if route.name in corridor.available_routes
        and (not route.serves or payment.destination_country in route.serves)
        and (
            not route.currencies
            or payment.receive_currency in route.currencies
        )
    ]

    if not candidate_routes:
        return RoutingResult(
            payment=payment,
            chosen=None,
            notes=(
                f"No route in the corridor to {corridor.country_name} can carry "
                f"{payment.receive_currency} to {payment.payout_method.value}.",
            ),
        )

    priced = [
        price_route(route, payment, fx_quote, policy) for route in candidate_routes
    ]

    usable = [q for q in priced if q.is_usable]
    rejected = [q for q in priced if not q.is_usable]

    if not usable:
        reasons = sorted({q.disqualification for q in rejected if q.disqualification})
        return RoutingResult(
            payment=payment,
            chosen=None,
            rejected=tuple(rejected),
            notes=tuple(reasons),
        )

    # The winner is the cheapest route that arrives in time.
    #
    # Not the fastest, and not the one that leaves the recipient with
    # the most. The customer gave a deadline, and any route that
    # meets it does the job equally well for them. Buying a same-day
    # route for a payment that can wait three days is spending the
    # customer's money on speed they did not ask for.
    #
    # The comparison is on what it costs the customer in total: the
    # fee they are charged plus the value of the spread they are
    # paying, which is the difference between the mid-market rate and
    # what the recipient actually gets.
    best = min(usable, key=lambda q: _total_cost(q, payment.amount, fx_quote))
    others = tuple(q for q in usable if q is not best)

    for other in others:
        saving = _savings_against(best, other, payment.amount, fx_quote)
        if saving <= 0:
            continue
        fee_difference = other.fee - best.fee
        if fee_difference < 0:
            notes.append(
                f"{best.route.name} costs {saving:,.2f} less than "
                f"{other.route.name} overall, even though its fee is "
                f"{-fee_difference:,.2f} higher, because the exchange rate is "
                f"better."
            )
        else:
            notes.append(
                f"{best.route.name} costs {saving:,.2f} less than "
                f"{other.route.name}, once the exchange rate spread is counted."
            )

    if rejected:
        notes.append(
            f"{len(rejected)} route(s) were available but could not be used."
        )

    return RoutingResult(
        payment=payment,
        chosen=best,
        alternatives=others,
        rejected=tuple(rejected),
        notes=tuple(notes),
    )


def route_batch(
    payments: tuple[Payment, ...],
    routes: tuple[Route, ...],
    corridors: tuple[Corridor, ...],
    fx_quotes: dict[str, FxQuote],
    policy: RoutingPolicy | None = None,
) -> tuple[RoutingResult, ...]:
    """Route every payment in a batch."""
    return tuple(
        route_payment(payment, routes, corridors, fx_quotes, policy)
        for payment in payments
    )
