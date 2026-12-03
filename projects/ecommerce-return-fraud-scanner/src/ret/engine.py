"""The judgement.

Which returns are worth a person's time, which customers are costing
the business money, and what each of those costs.

Three ideas run through the whole of this module.

**The window runs from the order date.** A return window is the time
the customer has from the day they bought the thing. Measuring it from
the day they handed it back would mean the window never expires: the
elapsed time would always be zero. So a return that arrived forty days
after the window closed, on an order placed five days before, is
perfectly inside the window.

**A return is not a loss of the refund.** The refund is money that
never came in. What the business lost in cash is what the goods cost
it, less what it got back, plus the handling and the shipping. Charging
the refund as the loss counts the same pound twice.

**The cash loss and the foregone profit are two different numbers.** The
business also gave up the profit it would have made on a sale that did
not stand. That is a real loss, but it is not cash, and the cost of the
goods is already inside the loss on the goods. Adding the two together
counts the cost of the goods twice and hands the reader a figure that
is neither the money out of pocket nor the profit forgone. So the cash
is the net cost, and the profit forgone is reported beside it and never
added to it.

**A block and a lost item are separate findings.** Being on the block
list says something about the customer. It does not say the goods
never came back, and it must not be used as a reason to price a
recovered return as a write-off.
"""

from __future__ import annotations

from datetime import date

from ret.model import (
    Action,
    Book,
    Customer,
    CustomerAssessment,
    Flag,
    FlagFinding,
    ItemCondition,
    Order,
    Policy,
    Return,
    ReturnAssessment,
    ReturnReason,
    Severity,
)


def _days_between(start: date, end: date) -> int:
    """The number of days from one date to another."""
    return (end - start).days


def _order_for(ret: Return, book: Book) -> Order | None:
    """The order a return is against, where the book has one."""
    return book.order(ret.order_id)


def _customer_for(ret: Return, book: Book) -> Customer | None:
    """The customer a return belongs to, where the book has one."""
    return book.customer(ret.customer_id)


def _window_finding(
    ret: Return, order: Order | None, policy: Policy
) -> FlagFinding | None:
    """The return came back after the window had closed.

    The clock starts on the day the order was placed, because that is
    when the customer bought the thing. A return that arrived today
    against an order placed yesterday is inside the window however long
    ago it was, and a return that arrived today against an order placed
    four months ago is outside it.
    """
    if order is None:
        return None
    days = _days_between(order.order_date, ret.return_date)
    if days <= policy.return_window_days:
        return None
    return FlagFinding(
        kind=Flag.OUTSIDE_WINDOW,
        reason_text=(
            f"The order was placed on {order.order_date.isoformat()} and the "
            f"return arrived on {ret.return_date.isoformat()}, {days} days "
            f"later. The return window is {policy.return_window_days} days "
            f"from the order date, so this return came back "
            f"{days - policy.return_window_days} days late."
        ),
        action_text=(
            f"Refuse this refund unless there is a good reason. The goods "
            f"came back more than {policy.return_window_days} days after the "
            f"order was placed, which is outside the return window."
        ),
        action=Action.REFUSE_REFUND,
    )


def _empty_return_finding(ret: Return) -> FlagFinding | None:
    """Nothing came back in the box.

    An empty box is not a return, it is a refund with no goods behind
    it. It is also the clearest sign that the refund should not go out
    at all.

    A return where the goods never arrived at all is the same story
    told from the other end, and it is reported as
    :data:`Flag.GOODS_NOT_RECEIVED` rather than as both. Two findings
    on one return for one set of missing goods would count the same
    thing twice, in the count of findings and in the money.
    """
    if not ret.goods_recovered:
        return None
    for item in ret.items:
        if item.condition is ItemCondition.MISSING:
            return FlagFinding(
                kind=Flag.EMPTY_RETURN,
                reason_text=(
                    f"The box came back without the {item.sku} in it. A return "
                    f"with no goods in it is a refund with nothing behind it."
                ),
                action_text=(
                    f"Refuse the refund on this return. There are no goods "
                    f"back to put on the shelf."
                ),
                action=Action.REFUSE_REFUND,
            )
    return None


def _wrong_item_finding(ret: Return, order: Order | None) -> FlagFinding | None:
    """What came back is not what went out.

    A customer who returns a different product has not returned the
    thing they were given. The tool cannot tell from the paperwork
    alone what came back, so this fires on the recorded condition.

    The rule is deliberately narrow. A customer who says an item was
    faulty and sends it back used has told a story that is at least
    plausible -- it may well have broken after a fortnight of use. But
    a customer who says the item *arrived damaged* cannot be right
    about that: damage on arrival happens before the customer has
    touched it, so an item that comes back used contradicts the claim
    outright. Only that case is a finding, because only that case
    cannot be explained.
    """
    if order is None:
        return None
    if ret.reason is not ReturnReason.DAMAGED:
        return None
    for item in ret.items:
        ordered = order.item(item.sku)
        if ordered is None:
            continue
        if item.condition is ItemCondition.USED:
            return FlagFinding(
                kind=Flag.WRONG_ITEM,
                reason_text=(
                    f"The customer says the {item.sku} arrived damaged, but "
                    f"the {item.sku} came back used. Damage on arrival "
                    f"happens before the customer has touched the item, so "
                    f"a used item does not fit the claim."
                ),
                action_text=(
                    f"Put this return to the returns desk. The reason and the "
                    f"condition do not agree, and a used item with a "
                    f"damage-on-arrival claim is worth a look."
                ),
                action=Action.INVESTIGATE,
            )
    return None


def _duplicate_return_finding(
    ret: Return, book: Book, order: Order | None
) -> FlagFinding | None:
    """The same goods have already been refunded.

    A customer can only hand one item back once. If the order already
    carries an earlier return against the same product, then the later
    of the two refunds is for goods the business never got, or the same
    goods have been paid for twice.

    The rule is deliberately one-directional. Both of the two returns
    against one order match the same description, so a rule that just
    asked "is there another return of this item?" would fire on both
    of them and would accuse each of being the duplicate. There is
    only one duplicate, and it is the one that arrived second, so the
    earlier return is the one that stands and the later one is the
    finding.
    """
    if order is None:
        return None
    for item in ret.items:
        for other in book.returns:
            if other.return_id == ret.return_id:
                continue
            if other.order_id != ret.order_id:
                continue
            for line in other.items:
                if line.sku != item.sku:
                    continue
                if not _came_first(other, ret):
                    continue
                return FlagFinding(
                    kind=Flag.DUPLICATE_RETURN,
                    reason_text=(
                        f"The {item.sku} on this order was already returned "
                        f"earlier, on return {other.return_id}, and refunded. "
                        f"Two refunds against one set of goods means one of "
                        f"them is paid out for nothing."
                    ),
                    action_text=(
                        f"Refuse this refund. The {item.sku} has already been "
                        f"given back and paid for on {other.return_id}."
                    ),
                    action=Action.REFUSE_REFUND,
                )
    return None


def _came_first(earlier: Return, later: Return) -> bool:
    """Whether one return arrived before another.

    Where two returns against the same goods arrived on the same day,
    the one with the earlier reference is taken as the first, so that
    the pair is resolved the same way every time the book is read.
    """
    if earlier.return_date != later.return_date:
        return earlier.return_date < later.return_date
    return earlier.return_id < later.return_id


def _replacement_finding(ret: Return, order: Order | None) -> FlagFinding | None:
    """The return is against a replacement order.

    A replacement is a new order in its own right. The customer
    returned the original, and then the replacement came back as well.
    That is a pattern worth naming, but it is not a second refund of
    the same goods: the business sent two items and got one back. So
    it is a finding on the return, and it does not make the original
    return a second return of the same goods.
    """
    if order is None:
        return None
    if not (order.is_replacement or ret.was_replacement):
        return None
    if order.replaces_order_id is not None:
        came_after = (
            f" It replaces {order.replaces_order_id}, which the customer had "
            f"already sent back."
        )
    else:
        came_after = ""
    return FlagFinding(
        kind=Flag.RETURN_ON_REPLACEMENT,
        reason_text=(
            f"This return is against {order.order_id}, which was sent out "
            f"as a replacement. The customer has now had this item twice and "
            f"sent it back twice.{came_after}"
        ),
        action_text=(
            f"Put this customer on the returns desk. A replacement that comes "
            f"straight back is not a customer who changed their mind."
        ),
        action=Action.INVESTIGATE,
    )


def _card_finding(ret: Return, order: Order | None) -> FlagFinding | None:
    """The refund is going to a different card from the one that paid.

    The business does not always know what to do about this on its own,
    so it is a finding to look at rather than a reason to refuse.

    The comparison is against **the card that paid for the goods that
    came back**, not against every card on the order. An order can be
    paid with more than one card: one item on the first card, another
    item on the second. If the customer sends back the item that was
    paid for with the first card and the refund goes to that same first
    card, then the money is going back where it came from and there is
    nothing to see. Checking the refund against the other line's card
    would report a mismatch that never happened, and would put a
    sentence in front of the reader that is simply not true.
    """
    if order is None:
        return None
    if ret.refund_card_last4 is None:
        return None
    for item in ret.items:
        ordered = order.item(item.sku)
        if ordered is None:
            continue
        if ordered.payment_card_last4 == ret.refund_card_last4:
            continue
        return FlagFinding(
            kind=Flag.CARD_MISMATCH,
            reason_text=(
                f"The {item.sku} was paid for with a card ending "
                f"{ordered.payment_card_last4} and the refund is going to a "
                f"card ending {ret.refund_card_last4}. The refund is not "
                f"going back to the card that paid for the goods."
            ),
            action_text=(
                f"Check this refund before paying it. The money is going "
                f"back to a card that did not pay for the {item.sku}."
            ),
            action=Action.INVESTIGATE,
        )
    return None


def _reason_finding(ret: Return) -> FlagFinding | None:
    """The reason does not match the condition the goods came back in.

    A customer saying the item was faulty when the item comes back
    unopened is describing something that did not happen.
    """
    if ret.reason is not ReturnReason.FAULTY:
        return None
    for item in ret.items:
        if item.condition is ItemCondition.UNOPENED:
            return FlagFinding(
                kind=Flag.SUSPECT_REASON,
                reason_text=(
                    f"The customer says the {item.sku} was faulty, but the "
                    f"{item.sku} came back unopened. An unopened item is not "
                    f"a faulty one."
                ),
                action_text=(
                    f"Put this return to the returns desk. The reason and the "
                    f"condition do not agree."
                ),
                action=Action.INVESTIGATE,
            )
    return None


def _no_show_finding(
    ret: Return, order: Order | None, customer: Customer | None
) -> FlagFinding | None:
    """The goods never came back at all.

    This is different from an empty box, and it is different from a
    blocked customer. An empty box is a box with nothing in it. A
    no-show is a return the business never received, and the customer
    has already been paid back for goods that are still out there
    somewhere.

    Where the customer has already been charged a no-show fee, the
    business has done this once. Charging it again is not a recovery,
    it is a second bite at the same thing, and the advice says so.
    """
    if ret.goods_recovered:
        return None
    if customer is not None and customer.has_been_charged_no_show_fee:
        return FlagFinding(
            kind=Flag.GOODS_NOT_RECEIVED,
            reason_text=(
                f"The goods on this return never came back at all. The "
                f"business has refunded an order it never received the items "
                f"for, and this customer has already been charged a no-show "
                f"fee for a return that never arrived."
            ),
            action_text=(
                f"Refuse the refund, and do not charge a second no-show fee. "
                f"This customer has already paid that penalty once."
            ),
            action=Action.REFUSE_REFUND,
        )
    return FlagFinding(
        kind=Flag.GOODS_NOT_RECEIVED,
        reason_text=(
            f"The goods on this return never came back at all. The business "
            f"has refunded an order it never received the items for."
        ),
        action_text=(
            f"Refuse the refund. The business never received the goods, and "
            f"charging the return shipping or recovering through the card "
            f"scheme is what it should do instead of paying out."
        ),
        action=Action.REFUSE_REFUND,
    )


def _counted_quantity(ret: Return, order: Order | None, sku: str) -> int:
    """How many of this product the business will count as having come back.

    A customer cannot send back more of something than they bought. The
    return sheet says five came back; the order says one was bought.
    The business only ever paid for one, and it only ever sold one, so
    the fifth has no cost behind it and no margin behind it either.

    Counting it would put five times the cost of the goods on a single
    order, and five times the profit the business never earned, on the
    strength of a number on the return sheet. The cost of the goods is
    what the business actually lost, and it cannot be lost five times
    over when the goods only ever cost one.

    So the count is capped at the number that was ordered. Where there
    is no order to count against, the quantity on the return stands on
    its own, because there is nothing to cap it with.
    """
    quantity = 0
    for item in ret.items:
        if item.sku == sku:
            quantity += item.quantity
    if order is None:
        return quantity
    ordered = order.item(sku)
    if ordered is None:
        return quantity
    return min(quantity, ordered.quantity)


def _returned_value(ret: Return, order: Order | None) -> float:
    """What the goods that came back are worth to the business.

    It is what the business charged for them, less the order-level
    discount, spread over what came back. A part return does not carry
    the whole of the discount.

    This is the base the restocking fee rule is worked out on, and it
    comes from the **order** rather than from the return. That matters:
    the refund is money that never came in, so nothing about the cost
    of a return may be worked out from it. A rule priced on the refund
    would put the refund straight back into the loss and break the one
    thing this tool believes about money.
    """
    if order is None:
        return 0.0
    returned_total = 0.0
    for item in ret.items:
        ordered = order.item(item.sku)
        if ordered is None:
            continue
        counted = _counted_quantity(ret, order, item.sku)
        returned_total += ordered.unit_price * counted
    if returned_total <= 0.0:
        return 0.0
    order_total = sum(
        (ordered.unit_price * ordered.quantity for ordered in order.items)
    )
    if order_total > 0.0:
        share = min(1.0, returned_total / order_total)
        return returned_total - order.discount * share
    return returned_total


def _in_scope_for_restocking(ret: Return) -> ReturnItem | None:
    """The item on this return that the restocking fee rule covers.

    The rule is deliberately narrow, because a rule that fires on every
    return would put a finding on every honest return on the book. An
    unopened item is sold on as new and carries no fee. A used item is
    not restocked at all, so there is nothing to charge a fee against.
    Only an opened item is in scope.
    """
    for item in ret.items:
        if item.condition is ItemCondition.OPENED:
            return item
    return None


def _restocking_fee_owed(
    ret: Return, order: Order | None, policy: Policy
) -> float:
    """The restocking fee the business's own rule says should have been
    kept back, and was not.

    This is money the business gave away. The rule is its own: on a
    return where the goods came back opened, the packaging is gone and
    the item cannot go back on the shelf as new, so the business keeps
    back a share of what the goods are worth. Where it did not, that
    share is money the customer got for nothing.

    It is worked out from the policy, so the business's own percentage
    is the number that decides it. A setting that changes nothing would
    be a setting that lies to the reader, and this one is the one that
    makes the rule bite: without a percentage there is no rule, and
    with a different percentage there is a different amount of money
    given away.
    """
    if ret.restocking_fee_charged > 0.0:
        # The fee was charged. What the customer actually paid comes
        # off the loss as a recovery; there is nothing owed on top.
        return 0.0
    if not ret.goods_recovered:
        # The goods never came back. There is nothing to restock and
        # no refund to keep a share of.
        return 0.0
    if _in_scope_for_restocking(ret) is None:
        return 0.0
    owed = _returned_value(ret, order) * policy.restocking_fee_percentage
    if owed <= 0.0:
        return 0.0
    return owed


def _restocking_fee_finding(
    ret: Return, order: Order | None, policy: Policy
) -> FlagFinding | None:
    """The restocking fee the business should have charged and did not.

    The business's own rule is to keep back a share of what the goods
    are worth on a return where the goods come back opened. The
    packaging is gone, so the item cannot go back on the shelf as new,
    and that is what the fee is for. Where the fee was not charged, the
    business has given that money away.
    """
    item = _in_scope_for_restocking(ret)
    if item is None:
        return None
    owed = _restocking_fee_owed(ret, order, policy)
    if owed <= 0.0:
        return None
    return FlagFinding(
        kind=Flag.RESTOCKING_FEE_NOT_TAKEN,
        reason_text=(
            f"The {item.sku} came back opened and no restocking fee was "
            f"charged. The business's own rule is to keep back "
            f"{policy.restocking_fee_percentage:.0%} of what the goods "
            f"are worth on a return like this, which would be "
            f"{owed:,.2f}."
        ),
        action_text=(
            f"Charge the restocking fee of {owed:,.2f} on this return, or "
            f"check whether the customer was let off it deliberately."
        ),
        action=Action.CHARGE_RESTOCKING_FEE,
    )


def _future_return_finding(
    ret: Return, policy: Policy
) -> FlagFinding | None:
    """The return is dated after the review was done as at.

    A return that has not happened yet is a row with a date in it that
    is wrong, not a return to judge. The tool says so rather than
    quietly measuring it, because a date like that will make every
    rule that reads it come out the wrong way.
    """
    if policy.as_at is None:
        return None
    if ret.return_date <= policy.as_at:
        return None
    return FlagFinding(
        kind=Flag.RETURN_DATE_IN_FUTURE,
        reason_text=(
            f"The return is dated {ret.return_date.isoformat()}, which is "
            f"after the review date of {policy.as_at.isoformat()}. A return "
            f"that has not happened yet cannot be judged."
        ),
        action_text=(
            f"Check the date on this return before acting on it. It is dated "
            f"after the review was done."
        ),
        action=Action.INVESTIGATE,
    )


def _findings_for(ret: Return, book: Book) -> tuple[FlagFinding, ...]:
    """Everything wrong with one return."""
    order = _order_for(ret, book)
    customer = _customer_for(ret, book)
    found: list[FlagFinding] = []

    empty = _empty_return_finding(ret)
    if empty is not None:
        found.append(empty)

    no_show = _no_show_finding(ret, order, customer)
    if no_show is not None:
        found.append(no_show)

    duplicate = _duplicate_return_finding(ret, book, order)
    if duplicate is not None:
        found.append(duplicate)

    replacement = _replacement_finding(ret, order)
    if replacement is not None:
        found.append(replacement)

    card = _card_finding(ret, order)
    if card is not None:
        found.append(card)

    wrong = _wrong_item_finding(ret, order)
    if wrong is not None:
        found.append(wrong)

    reason = _reason_finding(ret)
    if reason is not None:
        found.append(reason)

    window = _window_finding(ret, order, book.policy)
    if window is not None:
        found.append(window)

    fee = _restocking_fee_finding(ret, order, book.policy)
    if fee is not None:
        found.append(fee)

    future = _future_return_finding(ret, book.policy)
    if future is not None:
        found.append(future)

    return tuple(found)


#: The order the actions come in, most serious first. The most
#: serious finding on a return is the one the business should act on,
#: so the return's verdict is that action and not whichever finding
#: happened to be checked last.
_ACTION_PRIORITY = {
    Action.REFUSE_REFUND: 0,
    Action.INVESTIGATE: 1,
    Action.CHARGE_RETURN_SHIPPING: 2,
    Action.CHARGE_RESTOCKING_FEE: 3,
    Action.BLOCK_ACCOUNT: 4,
    Action.TIGHTEN_POLICY: 5,
    Action.ALLOW: 6,
}


def _action_for(findings: tuple[FlagFinding, ...]) -> Action:
    """What the business should do about a return.

    The findings do not all carry the same weight. A return with no
    goods in it should not be refunded at all. A return where the
    customer is on the block list is still a return, and it is
    refunded or not on its own merits: being on the block list is a
    finding about the customer, not about this return.

    The most serious finding on the return decides the verdict, and
    the seriousness is in a fixed order rather than in the order the
    findings happen to be found in.
    """
    if not findings:
        return Action.ALLOW
    return min(
        (finding.action for finding in findings),
        key=lambda action: _ACTION_PRIORITY[action],
    )


def _goods_loss(ret: Return, order: Order | None, policy: Policy) -> float:
    """What the business lost on the goods themselves.

    Two things can have happened. Either the goods came back and can
    go on the shelf, in which case the loss is what they cost less
    what they are worth back on the shelf. Or they never came back at
    all, in which case the loss is what they cost, less whatever the
    business gets back through the recovery rate.

    A return where the goods came back is not a lost item, and pricing
    it as one would put a write-off on the book for something that is
    sitting on the shelf.
    """
    loss = 0.0
    for item in ret.items:
        unit_cost = 0.0
        if order is not None:
            ordered = order.item(item.sku)
            if ordered is not None:
                unit_cost = ordered.cost_of_goods
        counted = _counted_quantity(ret, order, item.sku)
        total_cost = unit_cost * counted

        if ret.goods_recovered:
            # The goods came back. They are worth what they are worth
            # on the shelf, and the rest is a loss.
            loss += total_cost - item.resale_value * counted
        else:
            # The goods never came back. The business gets back a
            # share of what they were worth through the card scheme
            # and keeps the rest.
            recoverable = total_cost * policy.recovery_rate_on_lost_items
            loss += total_cost - recoverable
    return max(0.0, loss)


def _recovered_amount(ret: Return, order: Order | None, policy: Policy) -> float:
    """What the business got back on this return.

    The restocking fee is money the customer paid that the business
    would not otherwise have had.

    The resale value of the goods is deliberately *not* in here. It has
    already been netted off against the loss on the goods in
    :func:`_goods_loss`, and counting it a second time as a recovery
    would credit the business twice for the same shelf space.
    """
    return ret.restocking_fee_charged


def _shipping_loss(ret: Return, order: Order | None, policy: Policy) -> float:
    """The shipping the business paid and did not get back.

    When the customer pays the return shipping, the business is not
    out of pocket for the return leg at all, and nothing goes on the
    book for it.

    Where the business does get some of the outbound shipping back --
    from the carrier when the parcel came back, or as a discount on
    the next order -- that comes off the loss. It is the same idea as
    the recovery rate on a lost item: what was recovered is not a
    cost.
    """
    if ret.customer_paid_return_shipping:
        return 0.0
    if order is None:
        return 0.0
    return max(0.0, order.shipping_cost - policy.outbound_shipping_recovery)


def _margin_never_earned(ret: Return, order: Order | None) -> float:
    """The profit on the sale the business never made.

    The business sold the goods and then got them back. It never kept
    the sale, so it never earned the margin on it. This is the money
    that would have been profit if the customer had simply kept the
    thing.

    It is not the revenue. The business did not lose the money the
    customer paid; it never had that money. What it gave up is the gap
    between the price and what the goods cost.

    **It is foregone profit, not cash.** This is the distinction that
    matters, and it is the one the net cost has to keep straight. The
    cost of the goods is already inside the loss on the goods, so
    adding this on top of that loss would count the cost of the goods
    twice and then hand the reader a number that is neither the cash
    out nor the profit forgone. The two figures are reported side by
    side and never added together.

    An order-level discount comes off it. A discount is money given
    away, and a return gives it straight back, so the margin the
    business never earned is the smaller one.
    """
    if order is None:
        return 0.0
    margin = 0.0
    for item in ret.items:
        ordered = order.item(item.sku)
        if ordered is None:
            continue
        counted = _counted_quantity(ret, order, item.sku)
        margin += (ordered.unit_price - ordered.cost_of_goods) * counted
    # The discount is spread over what came back, so that a part
    # return does not carry the whole of it.
    order_total = sum(
        (ordered.unit_price * ordered.quantity for ordered in order.items)
    )
    if order_total > 0.0:
        returned_total = 0.0
        for item in ret.items:
            ordered = order.item(item.sku)
            if ordered is None:
                continue
            counted = _counted_quantity(ret, order, item.sku)
            returned_total += ordered.unit_price * counted
        share = min(1.0, returned_total / order_total)
        margin -= order.discount * share
    return margin


def assess_return(ret: Return, book: Book) -> ReturnAssessment:
    """Work out what is wrong with one return and what it costs."""
    policy = book.policy
    order = _order_for(ret, book)
    customer = _customer_for(ret, book)

    findings = _findings_for(ret, book)

    goods_loss = _goods_loss(ret, order, policy)
    recovered = _recovered_amount(ret, order, policy)
    handling_cost = policy.handling_cost_per_return
    shipping_loss = _shipping_loss(ret, order, policy)
    margin_never_earned = _margin_never_earned(ret, order)
    restocking_fee_owed = _restocking_fee_owed(ret, order, policy)

    # What the business is out of pocket on.
    #
    # This is the cash, and only the cash. It is what the goods cost
    # and did not come back as, plus the handling, plus the shipping it
    # did not get back, less anything it did get back.
    #
    # It also carries the restocking fee the business's own rule says
    # should have been kept back and was not. That is money the
    # business gave away and has not got: it was entitled to it and
    # let it go, so it belongs with the loss. The business's own
    # percentage is what decides how much, which is why that setting
    # changes a money figure rather than only a sentence.
    #
    # The margin never earned is **not** in here, and that is the whole
    # point of the figure. The margin is the profit the business would
    # have made on a sale that did not stand: it is the price less the
    # cost of the goods. The cost of the goods is already inside
    # ``goods_loss``, so adding the margin on top of it would count
    # that cost twice and would leave the reader with a number that is
    # neither the cash out of pocket nor the profit forgone.
    #
    # It is a real loss -- the business did not make the profit it
    # expected -- so it is reported, but as **foregone profit** and on
    # its own line, never added into the cash.
    net_cost = (
        goods_loss
        + handling_cost
        + shipping_loss
        + restocking_fee_owed
        - recovered
    )

    action = _action_for(findings)

    return ReturnAssessment(
        ret=ret,
        order=order,
        customer=customer,
        findings=findings,
        recovered=recovered,
        goods_loss=goods_loss,
        handling_cost=handling_cost,
        shipping_loss=shipping_loss,
        margin_never_earned=margin_never_earned,
        restocking_fee_owed=restocking_fee_owed,
        net_cost=net_cost,
        action=action,
        is_suspicious=bool(findings),
    )


def assess(book: Book) -> tuple[ReturnAssessment, ...]:
    """Work out what is wrong with every return in the book."""
    return tuple(assess_return(ret, book) for ret in book.returns)


def _severity_for(amount: float, policy: Policy) -> Severity:
    """How much a return is worth worrying about.

    The band is cut on the **net cost of the return** -- the money the
    business is out of pocket on it. Not on the refund, and not on the
    customer's return rate.

    The return rate is the trap here. A rate is a share of a
    population, so it is always a small fraction: a customer who has
    returned everything they ever bought has a rate of one hundred
    percent, but that says nothing about how much money is involved.
    Band on the rate and a customer returning two cheap items over
    five years would come out the same as one returning a thousand
    pounds of goods. The bands have to be about money.
    """
    if amount >= policy.critical_value:
        return Severity.CRITICAL
    if amount >= policy.high_value:
        return Severity.HIGH
    if amount >= policy.medium_value:
        return Severity.MEDIUM
    if amount > 0.0:
        return Severity.LOW
    return Severity.NONE


def severity_for(assessment: ReturnAssessment, policy: Policy) -> Severity:
    """The severity of one return."""
    return _severity_for(assessment.amount_at_stake, policy)


def worst_severity(
    assessments: tuple[ReturnAssessment, ...], policy: Policy
) -> Severity:
    """The worst severity in the book."""
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    if not assessments:
        return Severity.NONE
    return min(
        (severity_for(a, policy) for a in assessments),
        key=order.get,
    )


def flag_counts(assessments: tuple[ReturnAssessment, ...]) -> dict[Flag, int]:
    """How many of each kind of finding there are on the book."""
    counts: dict[Flag, int] = {}
    for assessment in assessments:
        for finding in assessment.findings:
            counts[finding.kind] = counts.get(finding.kind, 0) + 1
    return counts


def suspicious_count(assessments: tuple[ReturnAssessment, ...]) -> int:
    """How many returns carry a finding."""
    return sum(1 for assessment in assessments if assessment.is_suspicious)


def total_net_cost(assessments: tuple[ReturnAssessment, ...]) -> float:
    """What the book loses on the returns that carry a finding.

    This is the sum of the net cost of the suspicious returns, and it
    is about those returns and no others. An honest return still costs
    the business something -- handling, mostly -- but it is not what
    the tool is warning about, so it is not in this figure. The report
    says how many returns the figure covers.
    """
    return sum(
        assessment.amount_at_stake
        for assessment in assessments
        if assessment.is_suspicious
    )


def suspicious_net_cost(assessments: tuple[ReturnAssessment, ...]) -> float:
    """What the flagged returns cost in total."""
    return total_net_cost(assessments)


def assess_customer(
    customer: Customer, assessments: tuple[ReturnAssessment, ...], policy: Policy
) -> CustomerAssessment:
    """Work out what a customer is costing the business.

    The return rate is the customer's own share of orders that came
    back. It only means anything where the customer has placed enough
    orders for the share to be more than a coincidence: one return in
    two orders looks like a hundred percent and means almost nothing.
    The business sets that floor, and where a customer is under it the
    rate is unknown rather than good or bad.
    """
    their_returns = [
        a for a in assessments if a.ret.customer_id == customer.customer_id
    ]
    return_count = len(their_returns)
    suspicious = sum(1 for a in their_returns if a.is_suspicious)
    total_cost = sum(a.amount_at_stake for a in their_returns)

    if customer.total_orders < policy.minimum_orders_for_rate:
        rate: float | None = None
        is_offender = False
    else:
        rate = customer.total_returns / customer.total_orders
        is_offender = rate >= policy.repeat_offender_return_rate

    if customer.is_on_block_list:
        action = Action.BLOCK_ACCOUNT
    elif is_offender:
        action = Action.BLOCK_ACCOUNT
    elif suspicious:
        action = Action.TIGHTEN_POLICY
    else:
        action = Action.ALLOW

    return CustomerAssessment(
        customer=customer,
        return_count=return_count,
        suspicious_return_count=suspicious,
        return_rate=rate,
        is_repeat_offender=is_offender,
        is_blocked=customer.is_on_block_list,
        total_cost=total_cost,
        action=action,
    )


def assess_customers(
    book: Book, assessments: tuple[ReturnAssessment, ...]
) -> tuple[CustomerAssessment, ...]:
    """Work out what every customer on the book is costing."""
    return tuple(
        assess_customer(customer, assessments, book.policy)
        for customer in book.customers
    )


def repeat_offender_count(
    customer_assessments: tuple[CustomerAssessment, ...]
) -> int:
    """How many customers count as repeat offenders."""
    return sum(1 for c in customer_assessments if c.is_repeat_offender)


def blocked_count(customer_assessments: tuple[CustomerAssessment, ...]) -> int:
    """How many customers are on the block list."""
    return sum(1 for c in customer_assessments if c.is_blocked)


def total_customer_cost(
    customer_assessments: tuple[CustomerAssessment, ...]
) -> float:
    """What the customers on the book cost in total.

    This is the sum of the net cost of every return each customer
    made, whether or not the return carried a finding. It is a
    different population from the flagged-returns total: it is about
    customers, not about flagged returns, and the report says which is
    which so that a reader is not comparing two figures that cover
    different rows.
    """
    return sum(c.total_cost for c in customer_assessments)
