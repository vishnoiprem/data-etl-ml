"""The engine: when does the cash go out, and what can be done about it.

Three questions, in order:

**When does the cash go out?** On the invoice date plus the terms, not
on the order date. The book is then a schedule: cash out on each day,
and the schedule is what tells the business whether it can afford
what it has ordered.

**How much working capital is tied up?** The cash that has gone out
on invoices raised but not yet paid. It goes up as invoices are
raised and comes down as they are paid, and the peak is the day the
business is most committed. The average is the number that belongs
in a balance sheet.

**What is worth moving?** Two moves, and they are opposites:

- *Pull forward.* Pay on the discount date instead of the due date.
  The business gets the discount and pays the cash early.
- *Push back.* Pay after the due date, if the supplier allows it.
  The business holds the cash longer and gets nothing for it.

Both are measured against the same thing: what the business's money is
worth over the days moved. The move that gains money is the one to
make, and the tool says which orders those are, by money.

**Everything is worked out from occurrences, not orders.** A purchase
that comes round every month is twelve invoices with twelve due dates,
and the schedule, the working capital and the cash on hand all follow
from the twelve. Pricing the order once and calling it a year would
be out by twelve.
"""

from __future__ import annotations

from datetime import date, timedelta

from .model import (
    Funding,
    Occurrence,
    Outcome,
    Plan,
    Pull,
    PurchaseOrder,
)

#: Days in a year, for turning a rate into a per-day rate.
DAYS_IN_YEAR = 365.0

#: Below this, moving an order is not worth the business's time. The
#: number is a judgement, and it is a judgement about a phone call and
#: a follow-up, not about the arithmetic.
#:
#: It is a bar on what a move is worth *a year*, because that is the
#: figure a business decides on. A purchase that comes round monthly
#: only has to be worth 250 a year to clear the bar, which is about
#: twenty-one a month.
MIN_VALUE_TO_MOVE = 250.0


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

    A business with cash earning 4% and a borrowing rate of 12% has
    two rates, and the cash yield is the right one to hold against,
    because the money the business is holding is money it could have
    been putting to work at 4%. The borrowing rate is the cost of
    money the business does not have, and it is the right benchmark
    only when there is no cash to work with.
    """
    if funding.available_cash > 0 and funding.cash_yield > 0:
        return funding.cash_yield
    return funding.borrowing_rate


def occurrences_of(
    orders: list[PurchaseOrder],
    horizon_days: int = 365,
    start: date | None = None,
) -> list[Occurrence]:
    """Every arrival of every order, inside the horizon.

    This is the real book. Each order is expanded into the times its
    purchase comes round, and the result is what the schedule, the
    working capital and the cash on hand are all worked out from.
    """
    out: list[Occurrence] = []
    for order in orders:
        for occurrence in order.occurrences(horizon_days):
            if start is not None and occurrence.invoice_date < start:
                continue
            out.append(occurrence)
    out.sort(key=lambda o: (o.invoice_date, o.order.order_id))
    return out


def cash_schedule(
    orders: list[PurchaseOrder],
    horizon_days: int = 365,
    start: date | None = None,
) -> dict[date, float]:
    """The cash going out, day by day.

    Every occurrence contributes its payment on its due date, and the
    schedule is the total for each day. The horizon is how far ahead
    the schedule is drawn; a payment falling after it is not counted,
    because a cash plan that reaches past its own horizon is not a
    plan.

    The dates are the working days' dates, and the schedule is
    sparse: a day with no payments in it is not in the schedule at
    all. A dense calendar of zeroes is harder to read than no
    calendar.
    """
    if start is None:
        start = _window_start(orders)
    end = start + timedelta(days=horizon_days)

    schedule: dict[date, float] = {}
    for occurrence in occurrences_of(orders, horizon_days, start):
        due = occurrence.due_date
        if due < start or due > end:
            continue
        schedule[due] = schedule.get(due, 0.0) + occurrence.amount
    return schedule


def working_capital(
    orders: list[PurchaseOrder],
    horizon_days: int = 365,
    start: date | None = None,
) -> tuple[dict[date, float], float, date, float]:
    """The cash tied up in the book, day by day.

    An invoice is raised, the cash is committed, and it stays
    committed until the invoice is paid. That gap is the working
    capital: money that has gone out on orders whose goods the
    business has not got, and which it cannot get back.

    The series is the outstanding commitment on each day. It rises as
    invoices are raised and falls as they are paid, so the peak is the
    day the business is most stretched and the average is what a
    balance sheet would carry.

    Only the occurrences whose whole life falls inside the window are
    counted. An invoice raised inside the window but paid after it is
    *not* left outstanding for the rest of the year, because the
    window has not looked that far: the honest thing is to leave it
    out, rather than to report a commitment that never clears.

    Returns the series, the peak, the day the peak falls on, and the
    average.
    """
    if start is None:
        start = _window_start(orders)
    end = start + timedelta(days=horizon_days)

    raised: dict[date, float] = {}
    paid: dict[date, float] = {}
    for occurrence in occurrences_of(orders, horizon_days, start):
        if occurrence.invoice_date < start or occurrence.due_date > end:
            continue
        raised[occurrence.invoice_date] = (
            raised.get(occurrence.invoice_date, 0.0) + occurrence.amount
        )
        paid[occurrence.due_date] = paid.get(occurrence.due_date, 0.0) + occurrence.amount

    series: dict[date, float] = {}
    running = 0.0
    day = start
    while day <= end:
        running += raised.get(day, 0.0)
        running -= paid.get(day, 0.0)
        series[day] = running
        day += timedelta(days=1)

    peak = max(series.values()) if series else 0.0
    peak_date = max(series, key=lambda d: series[d]) if series else start
    average = sum(series.values()) / len(series) if series else 0.0
    return series, peak, peak_date, average


def cash_on_hand(
    working_capital: dict[date, float],
    available_cash: float,
    horizon_days: int = 365,
    start: date | None = None,
) -> dict[date, float]:
    """The cash the business has spare, day by day.

    This is not the bank balance, and it must not be mistaken for one.
    A trading business buys goods and sells them: the cash it pays
    out comes back in, and subtracting a year's purchases from an
    opening balance would report a healthy business as millions
    short.

    What the book actually ties up is the working capital: cash
    committed to invoices it has not paid yet. So the spare cash on
    any day is what the business holds less what the book has
    committed, and the business is short on a day when the book has
    committed more than the business holds.

    That is the question a purchase-order book can answer, and it is
    the one worth answering: not "does the business end the year
    broke", but "on which days does the book commit more than the
    business can stand behind".
    """
    if working_capital:
        if start is None:
            start = min(working_capital)
        end = start + timedelta(days=horizon_days)
    else:
        end = date(2026, 1, 1)

    series: dict[date, float] = {}
    day = start
    while day <= end:
        series[day] = available_cash - working_capital.get(day, 0.0)
        day += timedelta(days=1)
    return series


def value_of_moving(
    occurrence: Occurrence,
    moved_date: date,
    cost_of_money: float,
    discount_captured: float = 0.0,
) -> float:
    """What moving one invoice's payment to `moved_date` is worth.

    The move is worth two things together, and they are the same
    thing seen from two sides:

    - the cash the business holds for longer, or sooner
    - the discount it captures by paying early

    The days moved are the days between the due date and the new
    date. Positive means the cash goes out sooner, which costs the
    business the use of that money; negative means it goes out later,
    which is a gain of the use of it.

    So the value is the discount, less the cost of the money over the
    days moved. Pulling an order forward twenty days to capture a 2%
    discount against a business whose money earns 8% is worth
    `2% - 0.44%`, and pulling one forward when the discount is
    smaller than the cost of the money is worth less than nothing.

    This is the value of moving *this one invoice*. The same purchase
    comes round again and again, and the caller multiplies it up.
    """
    days_moved = (occurrence.due_date - moved_date).days
    cost = occurrence.amount * cost_of_money * (days_moved / DAYS_IN_YEAR)
    return discount_captured - cost


def pull(
    order: PurchaseOrder,
    funding: Funding,
) -> Pull:
    """What to do about one purchase order.

    The tool considers both directions and picks the better one. It
    does not assume the business wants cash released -- a business
    sitting on cash earning 4% may be better off paying late, and
    one that is short of cash may be better off paying early.

    The move is judged on the first arrival of the purchase, because
    every arrival carries the same terms and the same gap between the
    discount date and the due date. What changes from one arrival to
    the next is only the calendar, and the calendar is not what makes
    the move worth making.
    """
    cost_of_money = cost_of_money_for(funding)
    first = order.occurrences()[0]

    best_value = 0.0
    best_date = first.due_date
    best_outcome = Outcome.LEAVE
    best_discount = 0.0
    best_reason = ""
    losing_reason = ""

    # Pulling forward: pay on the discount date and take the rebate.
    if order.has_discount:
        discount_date = first.discount_date
        if discount_date < first.due_date:
            captured = first.discount
            value = value_of_moving(first, discount_date, cost_of_money, captured)
            if value > best_value:
                best_value = value
                best_date = discount_date
                best_outcome = Outcome.PULL_FORWARD
                best_discount = captured
                best_reason = (
                    f"Paying on {discount_date.isoformat()} instead of "
                    f"{first.due_date.isoformat()} takes the discount of "
                    f"{captured:,.2f} and costs the business "
                    f"{_cost_of_days(first, discount_date, cost_of_money):,.2f} "
                    "of the money it holds."
                )
            elif value < 0:
                losing_reason = (
                    f"Taking the discount of {captured:,.2f} would cost the "
                    f"business "
                    f"{_cost_of_days(first, discount_date, cost_of_money):,.2f} "
                    "of the money it holds, so the discount is worth less than "
                    "it takes to capture."
                )

    # Pushing back: pay later than the terms say, if the supplier
    # allows it. There is no rebate for this, and that is the point --
    # it is free money, if the supplier will give it.
    if order.max_delay_days > 0:
        latest = first.latest_date
        value = value_of_moving(first, latest, cost_of_money)
        if value > best_value:
            best_value = value
            best_date = latest
            best_outcome = Outcome.PUSH_BACK
            best_discount = 0.0
            best_reason = (
                f"The supplier will wait until {latest.isoformat()}, which is "
                f"{order.max_delay_days} days after the terms run out. Holding "
                f"the cash that long is worth "
                f"{value:,.2f} and costs nothing."
            )

    annual_value = best_value * order.recurrence.times_per_year

    if annual_value < MIN_VALUE_TO_MOVE:
        if losing_reason:
            reason = losing_reason
        elif best_value > 0:
            reason = (
                f"Moving this order would be worth {annual_value:,.2f} a year, "
                "which is not worth the business's time."
            )
        else:
            reason = (
                "There is nothing to move: the supplier offers no discount for "
                "paying early, and no room to pay late."
            )
        return Pull(
            order=order,
            outcome=Outcome.LEAVE,
            current_date=first.due_date,
            moved_date=first.due_date,
            days_moved=0,
            value_per_occurrence=0.0,
            annual_value=0.0,
            discount_captured=0.0,
            reason=reason,
        )

    return Pull(
        order=order,
        outcome=best_outcome,
        current_date=first.due_date,
        moved_date=best_date,
        days_moved=(first.due_date - best_date).days,
        value_per_occurrence=best_value,
        annual_value=annual_value,
        discount_captured=best_discount,
        reason=(
            f"{best_reason} That is worth {annual_value:,.2f} a year, "
            f"counting it {order.recurrence.as_text()}."
        ),
    )


def _cost_of_days(
    occurrence: Occurrence,
    moved_date: date,
    cost_of_money: float,
) -> float:
    """What the cash costs the business over the days moved."""
    days = (occurrence.due_date - moved_date).days
    return occurrence.amount * cost_of_money * (days / DAYS_IN_YEAR)


def plan(
    orders: list[PurchaseOrder],
    funding: Funding,
    horizon_days: int = 365,
    start: date | None = None,
) -> Plan:
    """Work out the whole book, and where the cash hurts.

    The plan is the schedule, the working capital it ties up, and
    which orders are worth moving.
    """
    if start is None:
        start = _window_start(orders)

    result = Plan(funding=funding)
    result.pulls = [pull(o, funding) for o in orders]
    result.schedule = cash_schedule(orders, horizon_days, start)
    series, peak, peak_date, average = working_capital(
        orders, horizon_days, start
    )
    result.working_capital_series = series
    result.peak_working_capital = peak
    result.peak_date = peak_date
    result.average_working_capital = average
    result.total_outflow = sum(result.schedule.values())
    result.cash_series = cash_on_hand(
        series, funding.available_cash, horizon_days, start
    )
    result.peak_payment_day, result.peak_payment = _peak_payment(result.schedule)
    _record_shortfall(result)
    result.reason = _plan_reason(result, funding)
    return result


def _peak_payment(schedule: dict[date, float]) -> tuple[date, float]:
    """The heaviest day in the schedule, and what lands on it.

    The worst day for the bank is not the day the working capital
    peaks. It is the day the most money goes out at once, because
    that is the day the business has to find it. A book that ties up
    a lot steadily can still have one enormous payment in it.
    """
    if not schedule:
        return date(2026, 1, 1), 0.0
    day = max(schedule, key=lambda d: schedule[d])
    return day, schedule[day]


def _window_start(orders: list[PurchaseOrder]) -> date:
    """The first day the plan looks at.

    The window starts at the earliest invoice in the book, because
    that is the first day any of the book's cash is committed. An
    empty book starts on the first of January, which is a harmless
    convention and keeps the series well defined.
    """
    starts = [o.invoice_date for o in orders]
    return min(starts) if starts else date(2026, 1, 1)


def _record_shortfall(result: Plan) -> None:
    """Note where the cash goes, and how deep the hole gets.

    Two different facts, and they must not be confused:

    - **The first breach.** The day the business first has no cash
      left. That is when it has to do something.
    - **The worst of it.** The lowest the balance ever goes. That is
      the size of the hole, and for a book that keeps spending it is
      far bigger than the first breach suggests.

    Reporting the first breach's balance as "the shortfall" would
    name the smallest number in the series, which is the one figure
    least worth knowing.
    """
    if not result.cash_series:
        return

    lowest_day = min(result.cash_series, key=lambda d: result.cash_series[d])
    result.lowest_date = lowest_day
    result.lowest_balance = result.cash_series[lowest_day]

    for day in sorted(result.cash_series):
        balance = result.cash_series[day]
        if balance < 0:
            result.shortfall_date = day
            result.first_breach_date = day
            result.shortfall = -result.lowest_balance
            return
        if result.first_breach_date is None and balance <= 0:
            result.first_breach_date = day


def _plan_reason(result: Plan, funding: Funding) -> str:
    """Why the plan is what it is, in words."""
    worth = result.worth_moving
    shortfall = result.peak_working_capital - funding.available_cash
    if shortfall > 0:
        cash = (
            f"The book ties up {result.peak_working_capital:,.2f} at its peak "
            f"on {result.peak_date.isoformat()}, which is {shortfall:,.2f} "
            "more than the business has. That is the day to worry about."
        )
    else:
        cash = (
            f"The book ties up {result.peak_working_capital:,.2f} at its peak, "
            f"which the business can cover with {funding.available_cash:,.2f} "
            "in hand."
        )
    if result.shortfall_date is not None:
        cash = (
            f"{cash} The book commits more than the business holds from "
            f"{result.shortfall_date.isoformat()}, and the gap is "
            f"{result.shortfall:,.2f} at its worst on "
            f"{result.lowest_date.isoformat()}."
        )
    if result.peak_payment > 0:
        cash = (
            f"{cash} The heaviest day is {result.peak_payment_day.isoformat()}, "
            f"when {result.peak_payment:,.2f} goes out."
        )
    if not worth:
        return f"{cash} Nothing in the book is worth moving."
    top = worth[0]
    return (
        f"{cash} Start with {top.order.order_id}: moving it is worth "
        f"{top.annual_value:,.2f} a year."
    )
