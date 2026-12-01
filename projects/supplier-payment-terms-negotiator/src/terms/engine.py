"""The engine: which supplier is worth a phone call?

The question sounds simple and is not. Every supplier charges for
credit, and only some of them say so on the invoice. A supplier that
offers "2/10 net 30" is loud about it. A supplier that offers "net 90"
and no discount at all is charging the business more for credit and
saying nothing.

**The comparison has to be like for like.** A 2% discount for twenty
days is not a 2% return; it is a 2% return *over twenty days*, which
annualises to 36.50%. And a supplier's net term is not a cost in
itself -- "net 60" is only expensive relative to the cycle the
business would have used anyway. So every supplier is priced against
the business's own payment cycle, and the currency is money a year.

**What the terms are worth the business.** For a supplier's terms
there are exactly two things the business can do, and it picks the
better one:

- *Wait.* Pay at the net date, forgo the rebate, and hold the cash
  that much longer than it would have held it.
- *Take.* Pay early, get the rebate, and deploy the cash that much
  sooner.

Taking is worth it when the rebate's annual rate beats what the
business's own money earns or costs -- which is the same arithmetic
the early-payment analyser does, seen from the other side.

**What the negotiation is worth is annual money, not a percentage.**
"36.50% a year" is a rate; "11,400 a year" is a budget line. The
second is what gets a call made, so the plan reports the second and
shows the first alongside it.

**Not every gap is worth chasing.** A supplier the business buys 200 a
month from is not worth a conversation however bad the terms are. The
saving is what decides, and the plan says who to talk to first, by
money.
"""

from __future__ import annotations

from .model import (
    Funding,
    Negotiation,
    NegotiationPlan,
    Outcome,
    Policy,
    SupplierTerms,
    Target,
    Terms,
)

#: Days in a year, for turning a rate into a per-day rate.
DAYS_IN_YEAR = 365.0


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

    This is the mirror of the early-payment analyser, which asks where
    the cash comes from when paying an invoice early. Here the cash is
    not being spent -- it is being held -- and holding it is what the
    supplier's net term is costing.

    A business with cash earning 4% and a borrowing rate of 12% has
    two rates, and the cash yield is the right one to hold against,
    because the money the supplier is holding is money the business
    could have been putting to work at 4%. The borrowing rate is the
    cost of money the business does not have, and it is the right
    benchmark only when there is no cash to work with.
    """
    if funding.available_cash > 0 and funding.cash_yield > 0:
        return funding.cash_yield
    return funding.borrowing_rate


def supplier_credit_rate(terms: Terms) -> float:
    """The rate the supplier charges for credit, per year.

    For terms with a discount this is the implied annual return on
    paying early: "2/10 net 30" charges 36.50% a year for the twenty
    days of cash it takes early. It is the supplier's price for the
    credit, and it is the number a supplier is making the business
    pay.

    For terms with no discount the supplier states nothing, so the
    rate is zero. That is not because the credit is free -- it is
    because the supplier has put the price of it into the invoice
    price instead of onto the invoice, which is precisely why a
    silent supplier needs comparing against one that talks.
    """
    if not terms.has_discount:
        return 0.0
    return terms.discount_rate * (DAYS_IN_YEAR / max(1, terms.extra_days))


def credit_against_cycle(terms: Terms, policy: Policy) -> int:
    """Days of credit the terms give beyond the business's own cycle.

    This is the number of days the business holds the cash, less the
    days it would have held it anyway. Negative when the supplier
    makes the business pay sooner than it wants to -- which is a
    supplier making the business worse off than its own cycle, and
    the thing the tool most needs to say.
    """
    if terms.has_discount:
        # The business takes the discount and pays on the discount
        # date, so that is how long it holds the cash.
        return policy.standard_net_days - terms.discount_days
    return terms.net_days - policy.standard_net_days


def annual_value_of_terms(
    terms: Terms,
    spend: float,
    cost_of_money: float,
    policy: Policy,
) -> float:
    """What a set of terms is worth the business over a year.

    Measured against the business's own payment cycle, so zero means
    "no better and no worse than paying on time", and the number is
    money a year.

    The business has two options and takes the better of them.

    **Wait.** Pay at the net date, forgo the rebate, and hold the
    cash that much longer than the standard cycle. That is worth the
    cash-yield value of the extra days.

    **Take.** Pay on the discount date, get the rebate, and deploy
    the cash that much sooner. The rebate is worth `discount_rate` of
    the spend; the cash given up is worth the cost of money over the
    days the discount demands early.

    The two are not additive and must not be added: waiting and
    taking are alternatives for the same invoice, and the business
    does one or the other. So the value of the terms is the better of
    the two, and which one it is depends on whether the rebate beats
    the cost of the cash it costs to capture.
    """
    if not terms.has_discount:
        # There is only one option: pay at the net date and hold the
        # cash. The credit is worth what the business earns on it.
        extra = terms.net_days - policy.standard_net_days
        return spend * cost_of_money * (extra / DAYS_IN_YEAR)

    # Waiting: hold the cash to the net date instead of the standard
    # cycle, and give up the rebate.
    wait = spend * cost_of_money * (
        (terms.net_days - policy.standard_net_days) / DAYS_IN_YEAR
    )
    # Taking: get the rebate, and deploy the cash early.
    take = (
        spend * terms.discount_rate
        - spend * cost_of_money * (terms.extra_days / DAYS_IN_YEAR)
        + wait
    )
    return max(wait, take)


def saving_from(
    supplier: SupplierTerms,
    target: Target,
    cost_of_money: float,
    policy: Policy,
) -> float:
    """What better terms would be worth over a year.

    The saving is what the target terms are worth the business minus
    what the supplier's current terms are worth, both measured
    against the same payment cycle.

    Because both figures are money a year against the same baseline,
    the difference is directly comparable, and a target that is no
    better than what the business already has is worth nothing --
    and says so by returning zero rather than a negative number. A
    negative saving would read as "you would lose money by asking",
    which is not what a worse target means.
    """
    current = annual_value_of_terms(supplier.terms, supplier.spend, cost_of_money, policy)
    wanted = annual_value_of_terms(target.as_terms, supplier.spend, cost_of_money, policy)
    return wanted - current


def negotiate(
    supplier: SupplierTerms,
    target: Target,
    funding: Funding,
    policy: Policy,
) -> Negotiation:
    """What to do about one supplier's terms.

    Every supplier gets an answer, and the answer says why.

    There are four answers, and they are not a ranking -- they are
    different situations:

    - **Accept.** The terms are fine, or bad but not worth a call.
    - **Negotiate.** Asking for the target would be worth real money.
    - **Replace.** The terms leave the business worse off than its own
      payment cycle, and no realistic ask fixes it. The conversation
      is about leaving, not about terms.
    - **Nothing to do.** There is nothing to ask for.
    """
    cost_of_money = cost_of_money_for(funding)
    result = Negotiation(supplier=supplier)
    result.benchmark = cost_of_money
    result.credit_rate = supplier_credit_rate(supplier.terms)
    result.credit_vs_cycle = credit_against_cycle(supplier.terms, policy)
    result.annual_value = annual_value_of_terms(
        supplier.terms, supplier.spend, cost_of_money, policy
    )
    result.target_credit_rate = supplier_credit_rate(target.as_terms)
    result.target_value = annual_value_of_terms(
        target.as_terms, supplier.spend, cost_of_money, policy
    )
    result.annual_saving = saving_from(supplier, target, cost_of_money, policy)

    # Would the business actually capture the discount it is asking
    # for? A discount worth less than the business's own money is not
    # worth having, so negotiating for it is a wasted conversation.
    result.can_take_discount = _worth_taking(target.as_terms, cost_of_money)
    # And is the discount the supplier is offering now worth taking?
    # When it is not, the business is better off paying on time, and
    # the terms are better than they look.
    result.discount_on_offer_is_worth_taking = _worth_taking(
        supplier.terms, cost_of_money
    )

    if not target.as_terms.has_discount:
        result.outcome = Outcome.NOTHING_TO_DO
        result.reason = (
            "The business is not asking for a discount, so there is nothing "
            "to negotiate with this supplier."
        )
        return result

    # The terms leave the business worse off than its own payment
    # cycle. That is the case where the supplier is charging for
    # something the business would rather not have bought.
    if result.annual_value < 0:
        if result.target_value <= 0:
            result.outcome = Outcome.REPLACE
            result.reason = (
                f"These terms are worth {result.annual_value:,.2f} a year to "
                f"the business, which is worse than the {policy.standard_net_days}-day "
                "cycle it would otherwise pay on. Even asking for "
                f"{target.as_terms.as_text()} would leave them worse than "
                "that. The supplier is making the business pay early for "
                "credit it does not need, and no realistic ask fixes it."
            )
            return result
        # The terms are worse than the business's own cycle, and the
        # target would fix that. But the threshold still applies: a
        # supplier the business buys little from is not worth a call
        # however badly it treats the business.
        if result.annual_saving < policy.min_saving_to_negotiate:
            result.outcome = Outcome.ACCEPT
            result.reason = (
                f"These terms are worth {result.annual_value:,.2f} a year to "
                f"the business, which is worse than the "
                f"{policy.standard_net_days}-day cycle it would otherwise "
                f"pay on. Getting {target.as_terms.as_text()} would be worth "
                f"{result.annual_saving:,.2f} a year, which is not worth the "
                "business's time. The terms are bad but the spend is small."
            )
            return result
        result.outcome = Outcome.NEGOTIATE
        result.reason = (
            f"These terms are worth {result.annual_value:,.2f} a year to the "
            f"business, which is worse than the {policy.standard_net_days}-day "
            f"cycle it would otherwise pay on. Getting "
            f"{target.as_terms.as_text()} would turn that into "
            f"{result.target_value:,.2f} a year, so it is worth asking."
        )
        return result

    if result.annual_saving <= 0:
        result.outcome = Outcome.ACCEPT
        if not result.can_take_discount and target.as_terms.has_discount:
            # The discount the business is asking for is worth less
            # than its own money costs to capture, so winning it would
            # not make the terms any better. That is a different
            # fact from "the terms are fine", and it is the more
            # useful one: it says the ask is the wrong ask.
            result.reason = (
                f"The discount in {target.as_terms.as_text()} is worth "
                f"{result.target_credit_rate * 100:.2f}% a year, and the "
                f"business's own money costs {cost_of_money * 100:.2f}%. A "
                "discount worth less than the money it costs to capture is "
                "not worth having, so there is nothing worth asking for -- "
                "and the terms are worth what they are already worth."
            )
            return result
        result.reason = (
            f"These terms are worth {result.annual_value:,.2f} a year to the "
            f"business, and asking for {target.as_terms.as_text()} would not "
            "make them any better. There is nothing to gain by asking."
        )
        return result

    if result.annual_saving < policy.min_saving_to_negotiate:
        result.outcome = Outcome.ACCEPT
        result.reason = (
            f"Negotiating would be worth {result.annual_saving:,.2f} a year, "
            "which is not worth the business's time. The terms are bad but "
            "the spend is small."
        )
        return result

    result.outcome = Outcome.NEGOTIATE
    result.reason = (
        f"These terms are worth {result.annual_value:,.2f} a year to the "
        f"business. Getting {target.as_terms.as_text()} would make them "
        f"worth {result.target_value:,.2f} a year, which is worth "
        f"{result.annual_saving:,.2f} a year on {supplier.spend:,.2f} of "
        "spend."
    )
    return result


def _worth_taking(terms: Terms, cost_of_money: float) -> bool:
    """Whether the discount on these terms is worth taking.

    A discount is only worth having if the rebate beats what the
    business's money costs over the days it takes to capture it. A
    2% discount for twenty days is a 36.50% annual return, so it beats
    a business whose money costs 12%. A 0.5% discount for seven days
    is a 7.93% annual return, which does not.

    This is the same arithmetic the early-payment analyser does, seen
    from the other side: here it is checking whether the deal on the
    table is worth having, not whether to take it today.
    """
    if not terms.has_discount:
        return False
    return supplier_credit_rate(terms) > cost_of_money


def plan(
    suppliers: list[SupplierTerms],
    target: Target,
    funding: Funding,
    policy: Policy,
) -> NegotiationPlan:
    """Work out the whole book of suppliers, and where to push.

    The plan is ordered by money: the supplier whose negotiation is
    worth the most a year is the one to call first.
    """
    result = NegotiationPlan(target=target, funding=funding, policy=policy)
    result.benchmark = cost_of_money_for(funding)
    result.negotiations = [negotiate(s, target, funding, policy) for s in suppliers]
    result.reason = _plan_reason(result)
    return result


def _plan_reason(result: NegotiationPlan) -> str:
    """Why the plan is what it is, in words."""
    worth = result.worth_negotiating
    if not worth:
        return (
            "There is nothing worth negotiating. Every supplier's terms are "
            f"no worse than the {result.policy.standard_net_days}-day cycle "
            "the business would pay on anyway."
        )
    top = worth[0]
    return (
        f"Start with {top.supplier.supplier_name}: it is worth "
        f"{top.annual_saving:,.2f} a year. "
        f"{len(worth)} supplier(s) are worth a conversation, worth "
        f"{result.total_annual_saving:,.2f} a year between them."
    )


def portfolio_summary(result: NegotiationPlan) -> dict:
    """The headline numbers for a book of suppliers."""
    by_outcome: dict[Outcome, int] = {}
    for negotiation in result.negotiations:
        by_outcome[negotiation.outcome] = by_outcome.get(negotiation.outcome, 0) + 1

    total_spend = sum(n.supplier.spend for n in result.negotiations)
    worth = result.worth_negotiating

    return {
        "suppliers": len(result.negotiations),
        "total_spend": total_spend,
        "negotiate": by_outcome.get(Outcome.NEGOTIATE, 0),
        "accept": by_outcome.get(Outcome.ACCEPT, 0),
        "replace": by_outcome.get(Outcome.REPLACE, 0),
        "nothing_to_do": by_outcome.get(Outcome.NOTHING_TO_DO, 0),
        "total_annual_saving": result.total_annual_saving,
        "negotiations": worth,
        "plan": result,
    }
