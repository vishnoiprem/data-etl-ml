"""Working out how a supplier is performing, and what it is costing.

The scoring runs in four steps, one for each of the things a supplier is
judged on.

1. **Delivery** is worked out. An order that arrives late is a failure,
   and the later it is the worse. A small grace period is allowed,
   because being a day late is not the same as being a fortnight late,
   and a score that treats them the same is not worth having.

2. **Quality** is worked out. The share of orders that arrived right.

3. **Price** is worked out. How far above the market the supplier is.

4. **Responsiveness** is taken as given. It is the one measure that
   comes from the buyer's own experience rather than from the order
   history, and it is kept separate for that reason.

Then the **cost** is worked out, which is the number that decides what
to do: what the lateness has cost, what the wrong goods have cost, and
how much more than the market is being paid.
"""

from __future__ import annotations

from decimal import Decimal

from .model import (
    DeliveryRecord,
    Scorecard,
    ScorecardPolicy,
    SupplierBook,
    SupplierRecord,
)


def _money(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.01"))


def _delivery_score(deliveries: tuple[DeliveryRecord, ...], policy: ScorecardPolicy) -> float:
    """How reliably they deliver, out of 100.

    An order that arrives early scores full marks. An order that is
    late scores less the later it is. The score is the average across
    the orders, so one bad delivery on a long history does not condemn
    a supplier, and a supplier that is late every time cannot hide
    behind the good ones.
    """
    if not deliveries:
        return 0.0

    total = 0.0
    for delivery in deliveries:
        days_late = delivery.days_late - policy.late_grace_days
        if days_late <= 0:
            # On time, early, or inside the grace period. Full marks.
            total += 100.0
            continue
        # Ten days late scores nothing. Each day late takes a tenth
        # of the score off, so the scale runs out at a fortnight.
        total += max(0.0, 100.0 - (days_late * 10.0))

    return round(total / len(deliveries), 1)


def _quality_score(deliveries: tuple[DeliveryRecord, ...]) -> float:
    """How often it arrives right, out of 100."""
    if not deliveries:
        return 0.0
    correct = sum(1 for d in deliveries if d.correct)
    return round((correct / len(deliveries)) * 100.0, 1)


def _price_score(record: SupplierRecord) -> float:
    """How competitive the price is, out of 100.

    A supplier at the market price scores full marks. One above it
    scores less the further above it is. A supplier for whom there is
    no market price is given full marks on price, because the price is
    not known to be wrong and a score that punished the buyer for not
    knowing would be noise.
    """
    if record.market_price is None or record.market_price <= 0:
        return 100.0

    ratio = record.annual_spend / record.market_price
    if ratio <= Decimal("1"):
        return 100.0
    # Ten percent over the market scores nothing.
    return round(max(0.0, 100.0 - float((ratio - Decimal("1")) * 100)), 1)


def _costs(
    record: SupplierRecord, policy: ScorecardPolicy
) -> tuple[Decimal, Decimal, Decimal]:
    """What the performance is costing, in money.

    Three separate things, because they have three different answers:

    - the cost of the order being late, which is the cost of holding
      stock and the cost of the work being stopped
    - the cost of the wrong thing arriving, which is the cost of
      sending it back and buying it again
    - the gap between what is paid and what the market charges
    """
    delay_cost = Decimal("0")
    defect_cost = Decimal("0")

    for delivery in record.deliveries:
        days_late = delivery.days_late - policy.late_grace_days
        if days_late > 0:
            delay_cost += delivery.value * policy.cost_of_delay * Decimal(days_late)
        if not delivery.correct:
            # The order has to be redone. The cost is the order
            # itself, not the order times a fraction.
            defect_cost += delivery.value

    price_gap = Decimal("0")
    if record.market_price is not None:
        gap = record.annual_spend - record.market_price
        if gap > 0:
            price_gap = gap

    return _money(delay_cost), _money(defect_cost), _money(price_gap)


def _verdict(
    scorecard: Scorecard, policy: ScorecardPolicy, delivery_count: int
) -> str:
    """What to do about this supplier.

    The order of the decisions matters. A supplier with almost no
    history is not a bad supplier, it is an unknown one, and the
    answer is to watch it rather than to replace it. A supplier the
    business depends on is a problem to be managed, not a problem to
    be solved by walking away.

    The score that decides this is the **weakest** of the four parts,
    not the average. A supplier that delivers late every single time
    and is otherwise excellent has a good average and a delivery
    problem, and the average would hide it. A supplier with no
    deliveries at all cannot be scored and is not judged here.

    There are four answers for a supplier with enough history, and
    the thresholds are the policy's own:

    - ``keep`` — nothing below the target
    - ``review`` — a part is below the target, worth a conversation
    - ``escalate`` — a part is below the critical score, so it is
      more than a conversation
    - ``replace`` — a part is below the replace score

    The middle band is the one that used to be missing. A supplier
    scoring 55 and one scoring 79 both used to be told to "review",
    which is the same as telling the buyer to go and have a chat
    about a supplier that is failing. The critical score is where
    that stops being enough.
    """
    if delivery_count < policy.minimum_deliveries:
        return "not enough history"

    weakest_name, weakest_score = scorecard.weakest

    if weakest_score < policy.replace_below:
        # Bad enough to look for another one.
        if scorecard.critical:
            # The business depends on this supplier. Replacing it is
            # not on the table, so the answer is to manage it — but
            # it is still the worst answer in the book, and it is
            # reported as the escalation it is rather than as a
            # routine management job.
            return "manage urgently"
        return "replace"

    if weakest_score < policy.critical_score:
        # Serious, but not yet unfixable.
        if scorecard.critical:
            return "manage urgently"
        return "escalate"

    if weakest_score < policy.target_score:
        # A problem worth a conversation.
        if scorecard.critical:
            return "manage"
        return "review"

    return "keep"


def _reasons(
    record: SupplierRecord,
    scorecard: Scorecard,
    policy: ScorecardPolicy,
) -> list[str]:
    """Why this supplier is what it is."""
    reasons: list[str] = []

    total = len(record.deliveries)
    orders = "order" if total == 1 else "orders"

    if scorecard.delivery < policy.target_score:
        late = sum(1 for d in record.deliveries if d.is_late)
        reasons.append(f"{late} of {total} {orders} arrived late")

    if scorecard.quality < policy.target_score:
        wrong = sum(1 for d in record.deliveries if not d.correct)
        reasons.append(
            f"{wrong} of {total} {orders} "
            f"{'was' if wrong == 1 else 'were'} wrong"
        )

    if scorecard.price_gap > 0 and record.market_price is not None:
        # The gap is reported whenever there is one, not only when the
        # price score is poor. Ten percent over the market still scores
        # well enough to keep, and the buyer still wants to know.
        reasons.append(
            f"it costs {scorecard.price_gap:,.2f} more than the market price "
            f"of {record.market_price:,.2f}"
        )

    if scorecard.responsiveness < policy.target_score:
        reasons.append(
            f"it is hard to get hold of, scoring {scorecard.responsiveness:.1f}"
        )

    if scorecard.critical:
        reasons.append("the business depends on this supplier")

    # The reason a supplier was escalated is that a part of it scored
    # below the critical score. The reason it was reviewed is that a
    # part of it scored below the target, which the reasons above
    # already spell out. Saying it here keeps the reader from having
    # to compare the scores against the policy to work out which of
    # the two it is.
    weakest_name, weakest_score = scorecard.weakest
    if weakest_score < policy.critical_score:
        reasons.append(
            f"the {weakest_name} score of {weakest_score:.1f} is below the "
            f"{policy.critical_score:.0f} the policy treats as serious"
        )

    if len(record.deliveries) < policy.minimum_deliveries:
        count = len(record.deliveries)
        reasons.append(
            f"there {'is' if count == 1 else 'are'} only {count} "
            f"{'order' if count == 1 else 'orders'} on record, "
            f"and {policy.minimum_deliveries} are needed for the score to "
            f"mean anything"
        )

    if not reasons:
        reasons.append("nothing to raise")

    return reasons


def score(
    record: SupplierRecord, policy: ScorecardPolicy | None = None
) -> Scorecard:
    """Score one supplier."""
    policy = policy or ScorecardPolicy()

    delivery = _delivery_score(record.deliveries, policy)
    quality = _quality_score(record.deliveries)
    price = _price_score(record)
    delay_cost, defect_cost, price_gap = _costs(record, policy)

    card = Scorecard(
        supplier=record.name,
        category=record.category,
        policy=policy,
        delivery=delivery,
        quality=quality,
        price=price,
        responsiveness=record.responsiveness_score,
        annual_spend=record.annual_spend,
        delivery_count=len(record.deliveries),
        delay_cost=delay_cost,
        defect_cost=defect_cost,
        price_gap=price_gap,
        critical=record.critical,
    )

    card.reasons = _reasons(record, card, policy)
    card.verdict = _verdict(card, policy, len(record.deliveries))
    return card


def book(
    records: list[SupplierRecord], policy: ScorecardPolicy | None = None
) -> SupplierBook:
    """Score every supplier in the book."""
    policy = policy or ScorecardPolicy()
    return SupplierBook(
        scores=[score(r, policy) for r in records], policy=policy
    )
