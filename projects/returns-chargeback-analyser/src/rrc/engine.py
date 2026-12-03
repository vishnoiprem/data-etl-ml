"""The judgement: what each reason really costs.

The arithmetic here is the whole point of the tool, and every rule in
it is a rule that has to be *priced* rather than assumed:

- a return brings the goods back; a chargeback does not;
- a return that can be sold again earns a second margin, and one that
  cannot earns nothing;
- a chargeback never had a sale, so its margin was lost outright,
  where a return's margin was earned and then given back;
- money recovered from a third party comes off the cost, but money the
  business has not said it will recover cannot be counted;
- a fix is a one-off cost and the saving is a run rate, so they are
  compared over the horizon and never against each other.
"""

from __future__ import annotations

from .model import (
    Case,
    Category,
    CategoryVerdict,
    Plan,
    Policy,
    Reason,
    ReasonCost,
    Reason_,
    Responsibility,
    Verdict,
)

#: Which reasons are the business's own fault, and so can be put right.
_BUSINESS_REASONS = {
    Reason.WRONG_ITEM,
    Reason.NOT_AS_DESCRIBED,
    Reason.ARRIVED_LATE,
    Reason.DUPLICATE,
}

#: Which reasons belong to the carrier, and so can be claimed.
_CARRIER_REASONS = {
    Reason.DAMAGED_IN_TRANSIT,
    Reason.NOT_RECEIVED,
}

#: Which reasons nobody is at fault for.
_CUSTOMER_REASONS = {
    Reason.CHANGED_MIND,
}

#: Which reasons are a dispute against the business with the card
#: scheme.
_SCHEME_REASONS = {
    Reason.FRAUD,
}


def responsibility_for(reason: Reason) -> Responsibility:
    """Whose fault a reason is.

    The business can argue about reasons and cannot argue about
    arithmetic, so the tool works the responsibility out from the
    reason rather than asking the business to say it.
    """
    if reason in _BUSINESS_REASONS:
        return Responsibility.BUSINESS
    if reason in _CARRIER_REASONS:
        return Responsibility.CARRIER
    if reason in _CUSTOMER_REASONS:
        return Responsibility.CUSTOMER
    if reason in _SCHEME_REASONS:
        return Responsibility.CARD_SCHEME
    return Responsibility.UNKNOWN


def _recovered_for(reason: Reason_, category: Category, policy: Policy) -> float:
    """What the business gets back from a third party.

    Two sources, and they are not the same thing:

    - a **carrier claim** or a **restocking fee** that the business has
      named. This is money already agreed, and it comes straight off
      the cost.
    - the **appeal win rate**, which is what the business gets back on
      the cases it wins. This is only counted for a chargeback, because
      a return has no appeal: the refund has already been given.

    A business that has not said whether it recovers anything is not
    allowed to have it counted, because a recovery that has not been
    said is a hope, and a hope is not a number.
    """
    recovered = 0.0

    if reason.recoverable is not None:
        recovered += reason.recoverable * reason.count

    if category.case is Case.CHARGEBACK and policy.fights_chargebacks:
        # What is fought for is what is at stake, won at the rate the
        # business wins. The refund is the amount in dispute.
        at_stake = reason.refund_amount * reason.count
        recovered += at_stake * category.appeal_win_rate

    return recovered


def _recovered_breakdown(
    reason: Reason_, category: Category, policy: Policy
) -> tuple[float, float]:
    """What the business gets back, split by where it comes from.

    The two are reported apart because they come from different places
    and a reader acts on them differently: one is money already agreed
    with a carrier, the other is money won by appealing.
    """
    claimed = 0.0
    if reason.recoverable is not None:
        claimed += reason.recoverable * reason.count

    appealed = 0.0
    if category.case is Case.CHARGEBACK and policy.fights_chargebacks:
        at_stake = reason.refund_amount * reason.count
        appealed += at_stake * category.appeal_win_rate

    return claimed, appealed


def _cost_for(reason: Reason_, category: Category, policy: Policy) -> ReasonCost:
    """Work out what one reason costs.

    The difference between a return and a chargeback runs through every
    line:

    - a return brings the goods back, so the goods cost is recovered
      (as goods, if they can be sold again) and a second sale earns a
      second margin. A chargeback brings nothing back, so the goods
      cost is a loss and there is no second sale.
    - a return *had* a sale: the margin was earned and then given
      back with the refund. A chargeback *never had* a sale, so its
      margin was lost outright and no refund is needed to account for
      it.
    """
    count = reason.count
    refund_total = reason.refund_amount * count
    handling_total = reason.handling_cost * count
    postage_total = reason.postage_cost * count if reason.business_pays_postage else 0.0

    if category.case is Case.RETURN:
        # The goods come back. If they can be sold again, the cost of
        # them is not lost -- it becomes stock again.
        goods_back = reason.goods_cost * count if reason.resaleable else 0.0
        goods_lost = reason.goods_cost * count if not reason.resaleable else 0.0

        # The sale happened, so its margin was earned. It is given back
        # with the refund, so the margin is lost -- but the margin was
        # already in the refund, so it is not counted twice.
        margin_lost = 0.0

        # A second sale earns a second margin. It is a margin and not a
        # price, because what the business earns on a sale is the
        # margin, and it is only a share of it because the goods often
        # sell at less the second time round.
        second_sale = (
            category.margin_per_sale * reason.second_sale_share * count
            if reason.resaleable
            else 0.0
        )
    else:
        # The goods never come back and the money is gone.
        goods_back = 0.0
        goods_lost = reason.goods_cost * count

        # No sale ever happened, so the margin was never earned and has
        # to be lost. It is not inside the refund, because the refund
        # is what the customer paid and the margin was never part of
        # it.
        margin_lost = category.margin_per_sale * count

        second_sale = 0.0

    recovered = _recovered_for(reason, category, policy)
    recovered_claimed, recovered_appealed = _recovered_breakdown(reason, category, policy)

    gross_cost = refund_total + handling_total + postage_total + goods_lost + margin_lost

    # The goods that came back are stock again, so they are not a cost.
    # The second sale is money earned, so it is not a cost either.
    net_cost = gross_cost - goods_back - second_sale - recovered

    # A recovery cannot be bigger than the loss it recovers. A carrier
    # that pays more than the goods cost is a good outcome, but it is
    # not a *negative cost*, and letting it go negative would make the
    # category total smaller than its biggest single reason -- and
    # would let a claimable loss drag a fixable one out of the ranking.
    # The excess is kept, and reported as a gain.
    if net_cost < 0:
        recovery_surplus = -net_cost
        net_cost = 0.0
    else:
        recovery_surplus = 0.0

    fix_cost = 0.0
    saving = 0.0
    pays_back = False

    months = policy.horizon_months
    responsibility = responsibility_for(reason.reason)

    # Only a reason that is the **business's own fault** can be fixed by
    # the business. A carrier's failure is claimed from the carrier, not
    # put right by the business, so pricing a "fix" for it would tell
    # the business to spend money on something it does not control --
    # and it would rank a claimable loss above a loss the business can
    # actually stop.
    #
    # A fraud dispute is the exception, and only when the business
    # fights chargebacks: a fraud check is something the business
    # installs, so it is a fix the business can make, and it is priced
    # here so the reader can see what it would be worth.
    #
    # The rule is written once, here, and the result is carried on the
    # cost. The selector asks the cost rather than repeating the rule,
    # because a second copy of a rule is a second chance to get it
    # wrong -- and a copy that cannot be reached is a copy nobody can
    # test.
    can_be_fixed = (
        reason.fix_cost is not None
        and reason.fix_effectiveness is not None
        and (
            responsibility is Responsibility.BUSINESS
            or (
                responsibility is Responsibility.CARD_SCHEME
                and policy.fights_chargebacks
            )
        )
    )

    if can_be_fixed:
        # The fix is a one-off and the saving is a run rate, so they
        # are compared over the horizon.
        fix_cost = reason.fix_cost or 0.0
        avoided = net_cost * months * (reason.fix_effectiveness or 0.0)
        saving = avoided - fix_cost
        pays_back = saving > 0

    # The cost that would be left after the fix, over the horizon. It
    # is on the same basis as the saving, so the two can be compared.
    cost_after_fix = net_cost * months - (saving if can_be_fixed else 0.0)

    if responsibility is Responsibility.CUSTOMER:
        reason_text = (
            "the customer changed their mind, so there is nothing to put"
            " right and the only sensible thing is to stop treating it"
            " as a failure"
        )
    elif responsibility is Responsibility.CARRIER:
        reason_text = (
            "the carrier is at fault, so it can be claimed rather than"
            " put right, and the business does not have to carry it"
        )
    elif responsibility is Responsibility.CARD_SCHEME:
        if can_be_fixed and pays_back:
            reason_text = (
                "the dispute was raised against the business with the card"
                " scheme, so it can only be fought, and a fraud check"
                f" would pay for itself: it costs {fix_cost:,.2f} and saves"
                f" {saving:,.2f} over {months} periods"
            )
        else:
            reason_text = (
                "the dispute was raised against the business with the card"
                " scheme, so it can only be fought, and the cost of fighting"
                " it is worth more than the money"
            )
    elif responsibility is Responsibility.UNKNOWN:
        reason_text = (
            "the customer gave no reason, so there is nothing to conclude"
            " and nothing to fix"
        )
    elif can_be_fixed and pays_back:
        reason_text = (
            f"putting it right costs {fix_cost:,.2f} and saves"
            f" {saving:,.2f} over {months} periods"
        )
    elif can_be_fixed:
        reason_text = (
            f"putting it right costs {fix_cost:,.2f} and saves"
            f" {saving:,.2f} over {months} periods, so it does not pay"
            f" for itself"
        )
    else:
        reason_text = "the business has not said what it would cost to put this right"

    return ReasonCost(
        reason=reason,
        case=category.case,
        responsibility=responsibility,
        horizon_months=months,
        refund_total=refund_total,
        goods_back=goods_back,
        goods_lost=goods_lost,
        handling_total=handling_total,
        postage_total=postage_total,
        margin_lost=margin_lost,
        second_sale=second_sale,
        recovered=recovered,
        recovered_claimed=recovered_claimed,
        recovered_appealed=recovered_appealed,
        gross_cost=gross_cost,
        net_cost=net_cost,
        recovery_surplus=recovery_surplus,
        fix_cost=fix_cost,
        cost_after_fix=cost_after_fix,
        saving=saving,
        pays_back=pays_back,
        can_be_fixed=can_be_fixed,
        reason_text=reason_text,
    )


def _fix_candidate(costs: tuple[ReasonCost, ...], policy: Policy) -> ReasonCost | None:
    """The reason worth putting right, when there is one.

    A reason is a candidate when it **can be put right at all** -- which
    is a question of whose failure it is, and the answer is carried on
    the cost -- and when it **pays back**: the fix costs less than the
    saving over the horizon. A reason that does not pay back is not
    worth doing, however much it costs.

    Where more than one pays back, the one that saves the most is the
    one to do -- but only when it saves more than the material amount,
    because a difference below that is not a difference.
    """
    candidates = [
        c
        for c in costs
        if c.can_be_fixed
        and c.pays_back
        and c.saving >= policy.material_amount
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda c: c.saving)


def analyse(category: Category, policy: Policy) -> CategoryVerdict:
    """Work out what one category costs, and what to do about it."""
    costs = tuple(
        sorted(
            (_cost_for(r, category, policy) for r in category.reasons),
            key=lambda c: c.net_cost,
            reverse=True,
        )
    )

    to_fix = _fix_candidate(costs, policy)
    total_cost = sum(c.net_cost for c in costs)

    if to_fix is not None:
        reason_text = (
            f"{to_fix.reason.reason.value.replace('_', ' ')} is worth"
            f" putting right, and it would save {to_fix.saving:,.2f} over"
            f" {policy.horizon_months} periods"
        )
    elif costs and costs[0].net_cost > 0:
        # Nothing pays back. The reason has to say *why* nothing does,
        # and the honest reason is usually that the losses are not the
        # business's to fix. Saying "putting it right would cost more
        # than it saves" when there is nothing to put right is the kind
        # of sentence that sends somebody looking for a fix that does
        # not exist.
        dearest = costs[0]
        others = costs[1:]

        fixable_but_not_worth_it = [
            c
            for c in costs
            if c.responsibility is Responsibility.BUSINESS and c.saving < policy.material_amount
        ]
        claimable = [c for c in costs if c.responsibility is Responsibility.CARRIER]
        unfixable = [
            c
            for c in costs
            if c.responsibility
            in (Responsibility.CUSTOMER, Responsibility.CARD_SCHEME, Responsibility.UNKNOWN)
        ]

        if fixable_but_not_worth_it:
            reason_text = (
                f"nothing is worth putting right: fixing"
                f" {fixable_but_not_worth_it[0].reason.reason.value.replace('_', ' ')}"
                f" would cost more than it saves, and it saves"
                f" {fixable_but_not_worth_it[0].saving:,.2f} over"
                f" {policy.horizon_months} periods"
            )
        elif claimable and not unfixable:
            reason_text = (
                f"nothing is worth putting right: the losses are the"
                f" carrier's, so they should be claimed rather than put"
                f" right, and the dearest of them"
                f" ({dearest.reason.reason.value.replace('_', ' ')}) costs"
                f" {dearest.net_cost:,.2f} a period"
            )
        elif unfixable and not others:
            reason_text = (
                f"nothing is worth putting right: the customer changed their"
                f" mind, so there is no fix to make and the"
                f" {dearest.net_cost:,.2f} a period is the cost of doing"
                f" business"
            )
        elif unfixable:
            reason_text = (
                f"nothing is worth putting right: the losses are not the"
                f" business's to fix, and the dearest of them"
                f" ({dearest.reason.reason.value.replace('_', ' ')}) costs"
                f" {dearest.net_cost:,.2f} a period"
            )
        else:
            reason_text = (
                f"nothing is worth putting right: the dearest reason costs"
                f" {dearest.net_cost:,.2f} a period, and putting it right"
                f" would cost more than it saves"
            )
    elif costs:
        reason_text = "this category costs the business nothing it can do anything about"
    else:
        reason_text = "there is nothing in this category"

    return CategoryVerdict(
        category=category,
        policy=policy,
        costs=costs,
        to_fix=to_fix,
        total_cost=total_cost,
        reason_text=reason_text,
    )


def plan(categories: tuple[Category, ...], policy: Policy) -> Plan:
    """Cost every category in the book, dearest first."""
    verdicts = tuple(
        sorted(
            (analyse(c, policy) for c in categories),
            key=lambda v: v.total_cost,
            reverse=True,
        )
    )
    return Plan(verdicts=verdicts, policy=policy)
