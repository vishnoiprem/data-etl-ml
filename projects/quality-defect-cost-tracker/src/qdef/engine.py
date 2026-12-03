"""What poor quality costs, and who to talk to about it.

The judgements here are the ones a quality report has to make:

1. **What a defect costs.** The disposition decides. Scrap, rework,
   return and claim are four different bills, and the tool works
   them out from the value of the goods plus the rates the business
   has told it.

2. **What the defective goods cost the business to own.** Goods that
   cannot be sold tie up money. The cost of money on that money is a
   cost of poor quality, separate from the loss itself.

3. **Which defects are the supplier's.** Not all of them. A bad
   specification is the business's own fault, and charging a supplier
   for it is how a supplier stops being willing to help.

4. **Who to talk to first.** A supplier whose defects reached the
   customer comes before a supplier whose defects merely cost money,
   whatever the money says: a defect that escapes costs a
   replacement, a call-out and the account.
"""

from __future__ import annotations

from datetime import date

from .model import (
    Cause,
    Defect,
    Disposition,
    Outcome,
    Plan,
    Policy,
    Quality,
    Shipment,
    Supplier,
)

#: A supplier whose quality costs at least this much a year is worth
#: a conversation. Below it, the cost is real but the conversation
#: costs more than the problem.
MIN_ANNUAL_COST_TO_ACT = 500.0


def _days_between(start: date, end: date) -> int:
    """How many days from one date to another."""
    return (end - start).days


def average_days_to_detect(shipments: tuple[Shipment, ...]) -> float:
    """How long, on average, a defect took to be found.

    The clock runs from when the goods arrived to when the defect was
    found. A defect found at the door takes no time at all; a defect
    found at the customer takes as long as the customer took to
    notice, which is why escapes are so much more expensive.

    Measured over days that have gone negative — a defect recorded
    before the goods arrived — the days are counted as zero, because
    a negative wait is not a wait.
    """
    waits: list[int] = []
    for shipment in shipments:
        for defect in shipment.defects:
            waited = _days_between(shipment.received_date, defect.found_date)
            waits.append(max(0, waited))
    if not waits:
        return 0.0
    return sum(waits) / len(waits)


def defect_cost_of(defect: Defect, policy: Policy) -> float:
    """What one defect costs the business.

    Four dispositions, four bills.

    **Scrap.** The unit is thrown away. The business paid for it and
    gets nothing, so the cost is the value of the goods. The cost of
    money on that money is counted separately, as holding cost,
    because it is a different kind of number: it is the cost of owning
    unsellable stock, not the loss of the stock itself.

    **Rework.** The unit is fixed and sold, so the business paid for
    the unit and for the fixing, and it will never earn the margin the
    unit was supposed to earn. If the business has told us the margin,
    that lost margin is part of the cost. If it has not, the rework
    costs what it costs and nothing more.

    **Return.** The unit goes back to the supplier and the money comes
    back eventually. What is lost is the freight, which goes both
    ways, and the cost of money for the days the money is out. The
    value of the goods is not lost — it comes back — so it is not
    counted as a cost here.

    **Claim.** The unit was shipped, and it failed at the customer.
    The business pays for the replacement goods and for the call-out.
    This is the most expensive disposition by a long way.
    """
    if defect.disposition is Disposition.SCRAP:
        return defect.defective_value

    if defect.disposition is Disposition.REWORK:
        cost = defect.quantity * policy.rework_cost
        if policy.knows_margin:
            cost += defect.defective_value * (policy.margin or 0.0)
        return cost

    if defect.disposition is Disposition.RETURN:
        cost = defect.quantity * policy.return_freight
        cost += defect.defective_value * policy.cost_of_money * (policy.return_days / 365.0)
        return cost

    if defect.disposition is Disposition.CLAIM:
        return defect.defective_value + defect.quantity * policy.callout_cost

    raise ValueError(f"unknown disposition {defect.disposition!r}")


def defect_costs_of(defects: list[Defect], policy: Policy) -> float:
    """What a book of defects costs, to the penny."""
    return sum(defect_cost_of(d, policy) for d in defects)


def escape_cost_of(defects: list[Defect], policy: Policy) -> float:
    """What the defects that reached the customer cost.

    These are counted separately from the defects the business found
    itself, because they are a different kind of number and because
    they decide the ranking: a defect that escapes has already cost
    a customer their patience, and no amount of money fixes that.
    """
    return defect_costs_of([d for d in defects if d.is_customer_fault], policy)


def unsellable_value_of(defects: list[Defect]) -> float:
    """What the defective goods are worth, sitting there unsold.

    Scapped and claimed goods are gone: they cannot be sold and they
    are not coming back. Returned goods are coming back, and reworked
    goods will be sold, so neither is tied up in unsellable stock.
    """
    return sum(
        d.defective_value
        for d in defects
        if d.disposition in (Disposition.SCRAP, Disposition.CLAIM)
    )


def holding_cost_of(defects: list[Defect], policy: Policy) -> float:
    """The cost of money on goods that cannot be sold.

    The money is tied up until the goods are written off. This is a
    cost of owning stock, not a cost of the stock, so it is kept
    apart from the loss.
    """
    return unsellable_value_of(defects) * policy.cost_of_money


def supplier_fault_holding_of(defects: list[Defect], policy: Policy) -> float:
    """The holding cost on the goods the supplier made unsellable.

    Unsellable goods have a cause, and the cause decides whose money
    is tied up. Goods scrapped because the business's specification
    was wrong tie up the business's money, not the supplier's.
    """
    value = sum(
        d.defective_value
        for d in defects
        if d.is_supplier_fault and d.disposition in (Disposition.SCRAP, Disposition.CLAIM)
    )
    return value * policy.cost_of_money


def own_fault_holding_of(defects: list[Defect], policy: Policy) -> float:
    """The holding cost on the goods the business made unsellable."""
    value = sum(
        d.defective_value
        for d in defects
        if not d.is_supplier_fault and d.disposition in (Disposition.SCRAP, Disposition.CLAIM)
    )
    return value * policy.cost_of_money


def supplier_fault_cost_of(
    defects: list[Defect], policy: Policy
) -> float:
    """What the supplier should be held to.

    Only the defects that are the supplier's fault, and the money
    tied up in the goods they made unsellable. A defect caused by the
    business's own specification is not the supplier's to pay for,
    and putting it on their bill is how a supplier stops being
    willing to help.
    """
    return (
        defect_costs_of([d for d in defects if d.is_supplier_fault], policy)
        + supplier_fault_holding_of(defects, policy)
    )


def inspection_cost_of(supplier: Supplier) -> float:
    """What inspecting this supplier's goods costs.

    A standing cost, paid every time, for as long as the quality is
    in doubt. It is the price of finding out whether the goods are any
    good, and it exists whether or not they turn out to be bad.
    """
    return supplier.inspection_cost_total


def outcome_for(
    supplier_fault_value_rate: float,
    supplier_fault_cost: float,
    escapes: int,
    total_cost: float,
) -> Outcome:
    """The verdict on one supplier.

    Three things decide it:

    - **Did the defects reach the customer?** If they did, this is
      `FIX` or `REPLACE` whatever the money says. The business has
      already paid for the quality in a customer's trust.
    - **How much of the money was defective, and whose fault was
      it?** The value rate decides the difference between `GOOD`,
      `WATCH` and `FIX`, because the money is what the business
      loses. The value rate is used rather than the unit rate because
      a supplier can ship a lot of cheap bad goods and hardly cost
      anything, or a few expensive ones and cost a great deal.

      The rate that decides it is the rate of the defects **that are
      the supplier's fault**. A supplier is not judged on defects the
      business caused itself: judging them on it is how a supplier
      ends up on a watch list for somebody else's mistake, and how a
      supplier stops being willing to help.
    - **Is it worth a conversation?** A supplier whose quality costs
      less than the cost of a conversation is `WATCH` at most, even
      if the rate is bad. It is real, but it is not worth anybody's
      time yet.

    `REPLACE` is reserved for the case where the defects escaped and
    the supplier cost a great deal: there is a conversation to have
    about the goods themselves, not about the paperwork.
    """
    if escapes > 0:
        if total_cost >= MIN_ANNUAL_COST_TO_ACT * 4:
            return Outcome.REPLACE
        return Outcome.FIX

    if supplier_fault_value_rate >= 0.05:
        return Outcome.FIX

    if supplier_fault_value_rate >= 0.01:
        return Outcome.WATCH

    if total_cost >= MIN_ANNUAL_COST_TO_ACT:
        return Outcome.WATCH

    return Outcome.GOOD


def reason_for(
    defect_rate: float,
    defect_value_rate: float,
    supplier_fault_value_rate: float,
    supplier_fault_cost: float,
    escapes: int,
    total_cost: float,
    outcome: Outcome,
) -> str:
    """Why the verdict is what it is.

    The reason has to say which rate decided it, because the rates
    can disagree and a reader who is not told cannot check the
    working. It also has to say plainly when the business is the
    villain, because that is the verdict in a quality report that
    most needs explaining.
    """
    own_fault = total_cost - supplier_fault_cost
    nothing_to_blame = supplier_fault_cost <= 0 and own_fault > 0

    if outcome is Outcome.REPLACE:
        return (
            f"{escapes} units reached the customer and the quality cost "
            f"{total_cost:,.2f}: the goods are the problem, not the paperwork"
        )

    if outcome is Outcome.FIX:
        if escapes > 0:
            return (
                f"{escapes} units reached the customer: the cost is "
                f"{total_cost:,.2f} and the customers have already paid for it"
            )
        if nothing_to_blame:
            return (
                f"{defect_value_rate:.1%} of the money was defective, but none of "
                f"it was the supplier's fault: this is a conversation with "
                f"yourself, not with them"
            )
        return (
            f"{supplier_fault_value_rate:.1%} of the money was defective and "
            f"the supplier's fault: {supplier_fault_cost:,.2f} of quality cost"
        )

    if outcome is Outcome.WATCH:
        if nothing_to_blame:
            return (
                f"none of the {defect_value_rate:.1%} of the money that was "
                f"defective was the supplier's fault: the {total_cost:,.2f} is "
                f"the business's own doing"
            )
        if total_cost < MIN_ANNUAL_COST_TO_ACT:
            return (
                f"{supplier_fault_value_rate:.1%} of the money was defective and "
                f"the supplier's fault, but the quality only costs "
                f"{total_cost:,.2f}: watch it, do not act yet"
            )
        return (
            f"{supplier_fault_value_rate:.1%} of the money was defective and "
            f"the supplier's fault: {supplier_fault_cost:,.2f} of quality cost"
        )

    if outcome is Outcome.GOOD:
        if nothing_to_blame:
            return (
                f"none of the {defect_value_rate:.1%} of the money that was "
                f"defective was the supplier's fault"
            )
        return (
            f"the quality is sound: {supplier_fault_value_rate:.1%} of the money "
            f"was defective and the supplier's fault"
        )

    return "there is not enough in the book to say anything"


def quality_for(supplier: Supplier, policy: Policy) -> Quality:
    """The verdict on one supplier, with the numbers behind it.

    **The verdict is judged on the defects that are the supplier's
    fault.** The raw rate is still reported, because the business
    needs to see the mess it made itself — that mess still cost
    money and still has to be fixed, just not by the supplier.
    """
    defects = supplier.defects
    shipments = supplier.shipments

    defect_rate = supplier.defect_rate
    defect_value_rate = supplier.defect_value_rate

    # The escapes are counted in UNITS, not in records. Three widgets
    # that failed at three customers is three escapes, and counting
    # the record as one understates the exposure threefold.
    escapes = sum(d.quantity for d in defects if d.is_customer_fault)

    supplier_defects = [d for d in defects if d.is_supplier_fault]
    supplier_units = sum(d.quantity for d in supplier_defects)
    supplier_value = sum(d.defective_value for d in supplier_defects)
    supplier_fault_rate = (
        supplier_units / supplier.units_received if supplier.units_received > 0 else 0.0
    )
    supplier_fault_value_rate = (
        supplier_value / supplier.goods_value if supplier.goods_value > 0 else 0.0
    )

    # The costs are split by *where the defect was found*, because
    # that is what makes an escape more expensive. The fault split
    # is a separate cut across the same costs, not a third bucket.
    own_found = [d for d in defects if not d.is_customer_fault]
    defect_cost = defect_costs_of(own_found, policy)
    escape_cost = escape_cost_of(defects, policy)
    inspection_cost = inspection_cost_of(supplier)
    unsellable_value = unsellable_value_of(defects)
    holding_cost = holding_cost_of(defects, policy)

    total_cost = defect_cost + escape_cost + inspection_cost + holding_cost
    # The fault split follows the cause of each defect, including the
    # money tied up in the goods it made unsellable. Goods scrapped
    # because the business's own specification was wrong tie up the
    # business's money, not the supplier's.
    supplier_fault_cost = (
        defect_costs_of(supplier_defects, policy)
        + supplier_fault_holding_of(defects, policy)
    )
    own_fault_cost = (
        defect_costs_of([d for d in defects if not d.is_supplier_fault], policy)
        + own_fault_holding_of(defects, policy)
    )
    # The inspection belongs to neither party. It is money spent
    # LOOKING for the defects, and it is the price of not knowing, not
    # a bill for anybody.
    unattributed_cost = inspection_cost

    outcome = outcome_for(
        supplier_fault_value_rate, supplier_fault_cost, escapes, total_cost
    )
    reason = reason_for(
        defect_rate,
        defect_value_rate,
        supplier_fault_value_rate,
        supplier_fault_cost,
        escapes,
        total_cost,
        outcome,
    )

    return Quality(
        supplier=supplier,
        policy=policy,
        outcome=outcome,
        shipment_count=len(shipments),
        defect_rate=defect_rate,
        defect_value_rate=defect_value_rate,
        supplier_fault_rate=supplier_fault_rate,
        supplier_fault_value_rate=supplier_fault_value_rate,
        average_days_to_detect=average_days_to_detect(shipments),
        escapes=escapes,
        defect_cost=defect_cost,
        escape_cost=escape_cost,
        inspection_cost=inspection_cost,
        unsellable_value=unsellable_value,
        holding_cost=holding_cost,
        supplier_fault_cost=supplier_fault_cost,
        own_fault_cost=own_fault_cost,
        unattributed_cost=unattributed_cost,
        reason=reason,
    )


def plan(suppliers: list[Supplier], policy: Policy) -> Plan:
    """The whole book of suppliers, and where the money is going."""
    qualities = [quality_for(s, policy) for s in suppliers]
    if not qualities:
        return Plan(qualities=[], policy=policy, reason="there is no book to judge")

    total_value = sum(q.supplier.goods_value for q in qualities)
    total_unsellable = sum(q.unsellable_value for q in qualities)
    total_own_fault = sum(q.own_fault_cost for q in qualities)
    total_unattributed = sum(q.unattributed_cost for q in qualities)
    return Plan(
        qualities=qualities,
        policy=policy,
        goods_received=total_value,
        unsellable_value=total_unsellable,
        own_fault_cost=total_own_fault,
        unattributed_cost=total_unattributed,
        reason=_plan_reason(
            qualities, total_value, total_unsellable, total_own_fault
        ),
    )


def _plan_reason(
    qualities: list[Quality],
    total_value: float,
    total_unsellable: float,
    total_own_fault: float,
) -> str:
    """One sentence about the whole book."""
    total = sum(q.total_cost for q in qualities)
    escapes = sum(q.escapes for q in qualities)
    if total_value <= 0:
        return "there is no book to judge"

    share = total_unsellable / total_value if total_value > 0 else 0.0
    if total_own_fault > 0:
        # The share is of the ATTRIBUTABLE bill, not of the total
        # cost: the inspection belongs to nobody and would otherwise
        # dilute the business's own share of the blame.
        attributable = sum(q.attributable_bill for q in qualities)
        own_share = total_own_fault / attributable if attributable > 0 else 0.0
        if escapes > 0:
            return (
                f"{total:,.2f} of quality cost across the book, {escapes} units "
                f"reached customers, and {own_share:.0%} of the blame was the "
                f"business's own doing"
            )
        return (
            f"{total:,.2f} of quality cost across the book, {share:.1%} of the "
            f"money bought was unsellable, and {own_share:.0%} of the blame was "
            f"the business's own doing"
        )
    if escapes > 0:
        return (
            f"{total:,.2f} of quality cost across the book, and {escapes} units "
            f"reached customers"
        )
    return (
        f"{total:,.2f} of quality cost across the book, "
        f"{share:.1%} of the money bought was unsellable"
    )


def not_supplier_fault(defects: list[Defect]) -> list[Defect]:
    """The defects that are not the supplier's fault.

    Useful for a report that wants to say how much of the mess is
    the business's own doing.
    """
    return [d for d in defects if d.cause is not Cause.SUPPLIER]
