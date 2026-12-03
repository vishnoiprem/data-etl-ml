"""The engine: is the discount worth taking?

The question sounds simple and is not. A discount is worth a share of
the invoice; taking it means having the cash earlier than you would
otherwise. Whether that is a good trade depends entirely on what the
cash would have done in the meantime, and on where it comes from.

**The discount is a return on the cash, not a gift.** Two percent off
for paying twenty days early is not a two percent return. It is a two
percent return on the cash for twenty days, which annualises to
something quite different -- and quite large. That is the whole
reason early payment discounts exist, and the whole reason they are
worth checking.

**The cost of paying early has two parts,** and which one applies
depends on where the cash comes from:

- **the cash you already have.** Paying early spends cash you were
  holding, and cash you were holding was earning something. The cost
  is what it would have earned over the days you gave up.
- **borrowed cash.** If you have to borrow, the cost is the interest
  and the fee.

A business sitting on cash earning 8% should take a 2/10 discount
almost regardless of the invoice. A business paying 12% to borrow and
holding cash that earns nothing should wait.

**The comparison is always against the alternative.** Waiting is not
free either: the money you keep for those extra days is money you
have, and the annualised cost of not taking a discount is a real
number that belongs in the report.

The decision is the honest one: take the discount when it pays more
than paying early costs, and otherwise wait -- and say which, and by
how much.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from .model import (
    Choice,
    Decision,
    Funding,
    Invoice,
    Outcome,
    PaymentTerms,
)

#: Days in a year, for turning a rate into a per-day rate.
DAYS_IN_YEAR = 365.0


def _daily_rate(annual_rate: float) -> float:
    """A share per year as a share per day.

    A simple daily rate is not the same as compounding, and it is not
    the same as the effective annual rate a bank quotes. It is the
    rate this tool works in, and it is applied the same way on both
    sides of the comparison so the comparison is fair.
    """
    return annual_rate / DAYS_IN_YEAR


def _days_between(start: date, end: date) -> int:
    """How many days from one date to another, never negative."""
    return max(0, (end - start).days)


def effective_cost_of_terms(terms: PaymentTerms) -> float:
    """The annualised cost of *not* taking the discount.

    Paying in thirty days instead of ten is a free loan from the
    supplier for twenty days. The cost of that loan, as a share per
    year, is what the discount would have had to beat.

    This is the number a finance director actually wants: the
    percentage the business is paying, per year, for the privilege of
    paying late.

    It is what the discount rate is *not*. A 2% discount for twenty
    extra days is not a 2% annual cost of credit -- it is a much
    larger number, which is why suppliers offer these terms and why
    a business with cheap cash should take them.
    """
    if not terms.has_discount or terms.extra_days == 0:
        return 0.0
    # The discount is what the supplier charges for the extra days.
    # The loan is the difference between paying early and paying late.
    return terms.discount_rate * (DAYS_IN_YEAR / terms.extra_days)


def effective_return_of_discount(terms: PaymentTerms) -> float:
    """The annualised return of taking the discount.

    This is the same number as `effective_cost_of_terms`, and it is
    stated from the other side: taking the discount is an investment
    that returns the discount over the days it saves.
    """
    return effective_cost_of_terms(terms)


@dataclass(frozen=True)
class _Funding:
    """Where the money comes from, and what it costs.

    This is the answer to "what does paying early cost", broken into
    the parts a report needs to show separately.
    """

    #: What paying early costs: the return given up plus the interest
    #: and the fee. Never negative.
    cost: float = 0.0
    #: What the borrowed money earns while it sits in the balance.
    gain: float = 0.0
    #: How much is paid from the business's own cash.
    paid_from_cash: float = 0.0
    #: How much is borrowed.
    borrowed: float = 0.0
    #: Why it costs what it costs.
    reason: str = ""


def _cost_of_paying_early(
    invoice: Invoice,
    funding: Funding,
    today: date,
    days_early: int,
) -> _Funding:
    """What it costs to pay the invoice now rather than later.

    Every pound of the invoice has to come from somewhere, and each
    source has its own price:

    - **the business's own cash** costs the return that cash stops
      earning, at `cash_yield`
    - **borrowed cash** costs the interest at `borrowing_rate`, plus
      the fee

    The business uses whichever source is cheaper for the money it
    actually has, and borrows the rest. Two things follow from this
    that are easy to get wrong.

    **Borrowed money is not free money.** It has to come from
    somewhere: the bank, at the borrowing rate, or the business's own
    balance, at the yield. So the net price of a borrowed pound is not
    the interest rate alone -- it is the interest rate *less* the
    return that money earns while it is borrowed, because borrowed
    money sits in the balance and goes to work like everything else.

    This is what makes the two routes the same decision seen from two
    sides. A business with 100,000 earning 8% that pays a 10,000
    invoice early from that cash gives up 43.84 of return. A business
    that borrows the 10,000 at 0% instead still has 110,000 in the
    balance earning 8%, rather than 100,000, so it gains 43.84 --
    exactly the same 43.84 the other route gave up, less whatever the
    borrowing costs. The routes agree, which is the test that the
    model is right.

    **A business with no cash of its own cannot borrow cheaply
    because its cash earns nothing.** With no cash, the yield is
    irrelevant -- there is no balance for the borrowed money to sit in
    and work -- and the whole amount is priced at the borrowing rate.

    The result is a cost and, separately, a gain. The gain is the
    return the business earns on money it borrowed while it sat in the
    balance. It is reported as a gain and never netted into the cost,
    because a cost of −27.40 in a report reads as a mistake, and
    because a reader who sees "paying early costs 43.84" and a separate
    "borrowing gains 27.40" can see both parts, whereas a single
    netted number hides which is which.
    """
    days = max(0, days_early)

    # The price of each source, per pound, for the days given up.
    own_rate = _daily_rate(funding.cash_yield)
    borrow_rate = _daily_rate(funding.borrowing_rate)

    # How much of the invoice the business can pay from its own cash.
    own_cash = min(funding.available_cash, invoice.amount)
    borrowed = invoice.amount - own_cash

    if borrowed > 0 and not funding.can_borrow:
        # The business has to find money it does not have and cannot
        # borrow, so the discount cannot be taken at all. Saying so is
        # better than pretending it can.
        return _Funding(
            cost=float("inf"),
            reason=(
                "There is not enough cash to pay early and the business cannot "
                "borrow, so the discount cannot be taken."
            ),
        )

    # The facility may already be committed. A business that has
    # borrowed 40,000 of a 50,000 facility has 10,000 left, and a
    # discount is not worth borrowing past a limit to get.
    headroom = funding.borrowing_headroom
    if borrowed > headroom:
        return _Funding(
            cost=float("inf"),
            reason=(
                f"Paying early would need {borrowed:,.2f} of borrowing, and the "
                f"business has only {headroom:,.2f} of facility left. The "
                "discount cannot be taken without borrowing past the limit."
            ),
        )

    # Which source is cheaper?
    #
    # The net price of a borrowed pound is the interest less the return
    # the borrowed money earns while it sits in the balance. That net
    # price is what is compared with the yield the business's own cash
    # earns, because that is what the business is really paying.
    if own_cash > 0:
        if borrow_rate < own_rate:
            # Borrowing is genuinely cheaper than the business's own
            # cash earns, so it borrows the whole invoice and leaves
            # its cash where it is, working at the higher yield.
            #
            # It may not be able to borrow the whole invoice, in which
            # case it borrows what it can and pays the rest from cash.
            borrowable = min(invoice.amount, headroom)
            own = invoice.amount - borrowable
            interest = borrowable * borrow_rate * days
            gain = borrowable * own_rate * days
            own_cost = own * own_rate * days
            cost = interest + own_cost + funding.borrowing_fee
            reason = (
                f"The business borrows at {funding.borrowing_rate * 100:.2f}% "
                f"a year and its own cash earns "
                f"{funding.cash_yield * 100:.2f}%, so it borrows "
                f"{borrowable:,.2f} and leaves the cash in place. Over "
                f"{days_early} day(s) that costs {cost:,.2f}, including a "
                f"fee of {funding.borrowing_fee:,.2f}, and the borrowed "
                f"money earns {gain:,.2f} while it is in the balance."
            )
            if own > 0:
                reason += (
                    f" The remaining {own:,.2f} comes from the balance, "
                    f"giving up {own_cost:,.2f} of its return."
                )
            return _Funding(
                cost=cost,
                gain=gain,
                paid_from_cash=own,
                borrowed=borrowable,
                reason=reason,
            )

        # The business's own cash is the cheaper source, so it is used
        # first and the borrowing covers the rest.
        own_cost = own_cash * own_rate * days
        borrow_cost = borrowed * borrow_rate * days + funding.borrowing_fee
        cost = own_cost + borrow_cost
        if borrowed <= 0:
            reason = (
                f"The cash is already in the business, and it earns "
                f"{funding.cash_yield * 100:.2f}% a year. Paying "
                f"{days_early} day(s) early gives up "
                f"{own_cost:,.2f} of that return."
            )
        else:
            reason = (
                f"The business has {own_cash:,.2f} of its own cash, which "
                f"earns {funding.cash_yield * 100:.2f}% a year, and borrows "
                f"the other {borrowed:,.2f} at "
                f"{funding.borrowing_rate * 100:.2f}% a year, which is more "
                f"than the cash earns. Over {days_early} day(s) that costs "
                f"{cost:,.2f}, including a fee of {funding.borrowing_fee:,.2f}."
            )
        return _Funding(
            cost=cost,
            paid_from_cash=own_cash,
            borrowed=borrowed,
            reason=reason,
        )

    # No cash of the business's own: the whole amount is borrowed, and
    # the borrowing rate is the price. The yield is irrelevant, because
    # there is no balance for the borrowed money to sit in and work.
    interest = invoice.amount * borrow_rate * days
    cost = interest + funding.borrowing_fee
    reason = (
        f"The business has no cash of its own left, so it borrows the whole "
        f"{invoice.amount:,.2f} at {funding.borrowing_rate * 100:.2f}% a "
        f"year. Over {days_early} day(s) that costs {cost:,.2f}, including "
        f"a fee of {funding.borrowing_fee:,.2f}."
    )
    return _Funding(cost=cost, borrowed=invoice.amount, reason=reason)


def decide(invoice: Invoice, funding: Funding, today: date | None = None) -> Decision:
    """Work out whether to take the discount or wait.

    Every invoice gets an answer, and the answer says why.
    """
    if today is None:
        today = invoice.invoice_date

    result = Decision(invoice=invoice, funding=funding)
    result.cash_available = funding.available_cash
    terms = invoice.terms

    if not terms.has_discount:
        result.decision = Outcome.NO_DISCOUNT
        result.reason = (
            f"These terms are {terms.as_text()}, which offers no discount for "
            "paying early. There is nothing to decide."
        )
        return result

    if invoice.paid:
        result.decision = Outcome.EXPIRED
        result.reason = "The invoice has already been paid. There is nothing to decide."
        return result

    deadline = invoice.discount_deadline()
    if today > deadline:
        result.decision = Outcome.EXPIRED
        result.reason = (
            f"The discount window closed on {deadline.isoformat()}, and today is "
            f"{today.isoformat()}. The discount can no longer be taken."
        )
        return result

    # How many days early does paying on time actually pay? If today
    # is already past the net date, the full amount is due and there
    # is nothing left to gain.
    net_date = invoice.net_due_date()
    days_early = _days_between(deadline, net_date)

    result.days_early = days_early
    result.discount_amount = invoice.discount_amount
    result.effective_return = effective_return_of_discount(terms)
    result.effective_cost = effective_cost_of_terms(terms)

    money = _cost_of_paying_early(invoice, funding, today, days_early)
    cost = money.cost
    gain = money.gain
    cost_reason = money.reason
    result.cost_of_paying_early = cost
    result.gain_on_borrowed = gain

    # What is each choice worth? Taking the discount saves
    # `discount_amount` and costs `cost`. Waiting saves nothing and
    # costs nothing, so the comparison is the discount against the
    # cost. The gain on borrowed money is separate: it is not a reason
    # to take the discount, it is a bonus that comes with it.
    net = invoice.discount_amount - cost
    result.net_benefit = net
    result.total_value = net + gain

    if cost == float("inf"):
        result.decision = Outcome.PAY_FULL
        result.take_discount = Choice(
            name="Take the discount",
            cash_out=invoice.discounted_amount,
            paid_on=min(deadline, today),
            value=float("-inf"),
            reason=cost_reason,
        )
        result.pay_full = Choice(
            name="Pay in full on time",
            cash_out=invoice.amount,
            paid_on=net_date,
            value=0.0,
            reason="The full amount is due on the normal terms.",
        )
        result.reason = cost_reason
        return result

    if net > 0:
        result.decision = Outcome.TAKE_DISCOUNT
        # The money actually moves only now, when the discount is
        # taken. Recording it before the decision would say the
        # business paid 10,000 from cash on an invoice it is waiting
        # on, and the next invoice in the book would be told the cash
        # had gone.
        result.paid_from_cash = money.paid_from_cash
        result.borrowed = money.borrowed
        result.reason = (
            f"Take the discount. It is worth {invoice.discount_amount:,.2f}, and "
            f"paying early costs {cost:,.2f}, so it is worth "
            f"{net:,.2f}. {cost_reason}"
        )
    else:
        result.decision = Outcome.PAY_FULL
        result.reason = (
            f"Wait and pay in full. The discount is worth "
            f"{invoice.discount_amount:,.2f}, but paying early costs "
            f"{cost:,.2f}, so it is not worth it -- it is "
            f"{abs(net):,.2f} out of pocket. {cost_reason}"
        )

    result.take_discount = Choice(
        name="Take the discount",
        cash_out=invoice.discounted_amount,
        paid_on=min(deadline, today),
        value=result.total_value,
        reason=(
            f"Pay {invoice.discounted_amount:,.2f} on "
            f"{min(deadline, today).isoformat()} instead of "
            f"{invoice.amount:,.2f} on {net_date.isoformat()}, "
            f"{days_early} day(s) early."
        ),
    )
    result.pay_full = Choice(
        name="Pay in full on time",
        cash_out=invoice.amount,
        paid_on=net_date,
        value=0.0,
        reason=(
            f"Pay {invoice.amount:,.2f} on {net_date.isoformat()} and keep the "
            f"cash for {days_early} more day(s)."
        ),
    )

    return result


def summarise(invoices: list[Invoice], funding: Funding, today: date | None = None) -> dict:
    """The headline numbers for a batch of invoices.

    The total is what the business gains or loses by taking every
    discount it is offered, not by taking the discounts it should
    take. A book of invoices where most of the discounts are not worth
    taking is a book where the answer is "wait".

    This decides each invoice on its own, against the same cash
    balance. That is right for a single invoice and wrong for a book:
    see `plan_batch` for the version that spends the cash as it goes.
    """
    decisions = [decide(invoice, funding, today) for invoice in invoices]

    take = [d for d in decisions if d.decision is Outcome.TAKE_DISCOUNT]
    wait = [d for d in decisions if d.decision is Outcome.PAY_FULL]

    total_discount = sum(d.discount_amount for d in decisions)
    total_cost = sum(
        d.cost_of_paying_early
        for d in decisions
        if d.decision is Outcome.TAKE_DISCOUNT
    )
    total_net = sum(d.net_benefit for d in take)
    total_gain = sum(d.gain_on_borrowed for d in take)
    total_value = sum(d.total_value for d in take)

    return {
        "invoices": len(invoices),
        "take": len(take),
        "wait": len(wait),
        "total_discount": total_discount,
        "total_cost": total_cost,
        "total_net": total_net,
        "total_gain": total_gain,
        "total_value": total_value,
        "decisions": decisions,
    }


def plan_batch(
    invoices: list[Invoice],
    funding: Funding,
    today: date | None = None,
) -> list[Decision]:
    """Decide a whole book, spending the cash as it goes.

    Deciding each invoice on its own against the same balance is a
    trap. A business with 18,000 of cash and three invoices of 14,800,
    6,250 and 9,975 would decide that all three can be paid early from
    cash -- 49,025 out of a balance of 18,000. Each decision is
    defensible on its own and the book together is nonsense.

    So the book is worked through in the order the money is needed:
    the invoices whose discount deadlines fall first are decided
    first, because those are the ones that run out of time. Each
    invoice that takes its discount spends the cash, and that cash is
    not available to the next one.

    The order is by discount deadline, not by invoice date and not by
    size. What runs out first is the discount, so what runs out first
    is the deadline.

    **Waiting does not spend cash.** An invoice the business waits on
    is paid on the normal terms, and until then the money is still in
    the business. Only taking a discount moves money out of the
    balance before the invoice is due.
    """
    if today is None:
        today = max((i.invoice_date for i in invoices), default=date.today())

    # The invoices with the earliest deadline first. Ties are broken
    # by the larger invoice, because when two deadlines fall on the
    # same day the bigger one is the harder one to fund.
    ordered = sorted(
        invoices,
        key=lambda i: (i.discount_deadline(), -i.amount, i.invoice_id),
    )

    decisions: list[Decision] = []
    cash_left = funding.available_cash
    borrowed_total = funding.borrowed_so_far

    for invoice in ordered:
        # The business is judged against the cash it has left and the
        # facility it has not yet drawn, on the same terms otherwise.
        current = Funding(
            available_cash=cash_left,
            cash_yield=funding.cash_yield,
            borrowing_rate=funding.borrowing_rate,
            borrowing_fee=funding.borrowing_fee,
            can_borrow=funding.can_borrow,
            borrowing_limit=funding.borrowing_limit,
            borrowed_so_far=borrowed_total,
        )
        decision = decide(invoice, current, today)
        decisions.append(decision)

        if decision.decision is Outcome.TAKE_DISCOUNT:
            # The discount is taken, so the money leaves the business
            # now. Which money depends on the decision: if the
            # business paid from its own cash, that cash is gone. If
            # it borrowed the lot, its own cash never left the
            # balance -- the borrowed money did -- and the balance is
            # left holding exactly what it was holding.
            cash_left -= decision.paid_from_cash
            # Whatever was borrowed is that much more facility
            # committed.
            borrowed_total += decision.borrowed

    # The report reads better in the order the business thinks about
    # them: by deadline, which is the order the money is needed.
    return decisions


def annualised_cost_of_waiting(invoice: Invoice) -> float:
    """The cost of not taking the discount, per year, as a share.

    This is the number that goes in a board paper: the business is
    paying this much a year, on this invoice, for the privilege of
    paying late.
    """
    return effective_cost_of_terms(invoice.terms)


def days_until(today: date, target: date) -> int:
    """How many days from today until a date."""
    return _days_between(today, target)


def deadline_for(invoice: Invoice, terms: PaymentTerms | None = None) -> date:
    """The last day the discount can be taken."""
    if terms is None:
        return invoice.discount_deadline()
    return invoice.invoice_date + timedelta(days=terms.discount_days)
