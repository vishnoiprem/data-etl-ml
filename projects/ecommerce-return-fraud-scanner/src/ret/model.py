"""The inputs: the orders, the returns, the customers, and what the
business knows.

An online retailer takes returns back. Most returns are honest: the
customer bought the wrong size, the item arrived damaged, the dog ate
the headphones. Some are not, and the ways they are dishonest repeat
often enough to be worth looking for.

The cost of a return is not the refund. The refund is money that never
came in, so it is not a loss -- it is the absence of a sale. What the
business actually loses on a return is the money it spent making the
goods, the handling of receiving them back, the shipping it paid, and
the margin on the sale it never made. Sometimes it also loses the goods
altogether, because they never came back at all.

This module holds the rows the tool reads and the policy it judges them
against. The policy is the business's own set of assumptions: how long
a return is allowed, when a customer counts as a repeat offender, what
handling a return costs, and what the value bands are cut at.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class ItemCondition(str, Enum):
    """The condition the goods came back in.

    The condition decides what the return costs. Goods that come back
    saleable can be put back on the shelf; goods that do not are a
    write-off. Goods that never came back at all are the worst case.
    """

    #: The box was opened but the item inside is unused.
    UNOPENED = "unopened"

    #: The item was opened and looks new, but the packaging is gone.
    OPENED = "opened"

    #: The item was used and cannot be sold again.
    USED = "used"

    #: The item is not in the box at all.
    MISSING = "missing"


class ReturnReason(str, Enum):
    """The reason the customer gave for the return.

    A reason is not proof of anything on its own. It becomes a finding
    when it does not match the item: a customer who says the item was
    faulty and sends back a different product has not returned what
    they said they were returning.
    """

    #: The customer did not want the item.
    CHANGED_MIND = "changed_mind"

    #: The item arrived damaged.
    DAMAGED = "damaged"

    #: The item was not as described on the site.
    NOT_AS_DESCRIBED = "not_as_described"

    #: The item was faulty.
    FAULTY = "faulty"

    #: The customer bought the wrong thing.
    WRONG_ITEM = "wrong_item"

    #: The customer gives no reason at all.
    NO_REASON = "no_reason"


class Flag(str, Enum):
    """The kinds of finding the tool can raise on a return.

    These are the patterns that say a return is not an ordinary one.
    They are not proof of fraud, and the report does not pretend they
    are. They are the returns worth a person looking at.
    """

    #: The box came back with nothing usable in it.
    EMPTY_RETURN = "empty_return"

    #: What came back is not the item that was sent out.
    WRONG_ITEM = "wrong_item"

    #: The same order has been returned twice, or the same goods have
    #: been refunded twice.
    DUPLICATE_RETURN = "duplicate_return"

    #: The reason given does not match the condition the goods came
    #: back in.
    SUSPECT_REASON = "suspect_reason"

    #: The return came back after the return window had closed.
    OUTSIDE_WINDOW = "outside_window"

    #: The return is against a replacement order, so the customer has
    #: already had this item replaced once.
    RETURN_ON_REPLACEMENT = "return_on_replacement"

    #: The customer paid with one card and refunded to another.
    CARD_MISMATCH = "card_mismatch"

    #: The goods never came back at all. The business has refunded an
    #: order it never received the items for.
    GOODS_NOT_RECEIVED = "goods_not_received"

    #: The goods came back saleable and the business's own rule says a
    #: restocking fee should have been charged, and none was.
    RESTOCKING_FEE_NOT_TAKEN = "restocking_fee_not_taken"

    #: The return is dated after the review was done as at, so it has
    #: not happened yet.
    RETURN_DATE_IN_FUTURE = "return_date_in_future"


class Severity(str, Enum):
    """How much a return is worth worrying about."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


class Action(str, Enum):
    """What the business should do about a return."""

    #: Refuse the refund. There is a finding against this return that
    #: the business should not pay out on.
    REFUSE_REFUND = "refuse the refund"

    #: Pay the refund but make the customer pay the return shipping.
    CHARGE_RETURN_SHIPPING = "charge the return shipping"

    #: Block the customer's account from the returns desk.
    BLOCK_ACCOUNT = "block the account"

    #: Charge the restocking fee the business's own rule calls for.
    CHARGE_RESTOCKING_FEE = "charge the restocking fee"

    #: Tighten the return policy for this product.
    TIGHTEN_POLICY = "tighten the policy on this product"

    #: Look at it by hand. The finding is there but the tool is not
    #: sure what to do about it.
    INVESTIGATE = "investigate it"

    #: Nothing wrong with it. Refund it and move on.
    ALLOW = "allow it"


@dataclass(frozen=True, slots=True)
class OrderItem:
    """One line on an order."""

    #: The business's own reference for the product.
    sku: str

    #: How many of it were bought.
    quantity: int

    #: What each one sold for, after any discount.
    unit_price: float

    #: What each one cost the business to make or buy.
    cost_of_goods: float

    #: The last four digits of the card the order was paid with.
    payment_card_last4: str


@dataclass(frozen=True, slots=True)
class Order:
    """One order the customer placed."""

    #: The business's own reference for the order.
    order_id: str

    #: The customer who placed it.
    customer_id: str

    #: The date the order was placed.
    order_date: date

    #: What was bought.
    items: tuple[OrderItem, ...]

    #: What the business paid to ship it out.
    shipping_cost: float = 0.0

    #: The discount given on the order as a whole, on top of any
    #: discount already in the item prices. It comes off the margin
    #: the business never earned, because a discount is money given
    #: away and a return gives it straight back.
    discount: float = 0.0

    #: Whether this order was sent out as a replacement for an
    #: earlier return. A replacement is a new order in its own right.
    is_replacement: bool = False

    #: The return this order replaces, where it is a replacement.
    replaces_order_id: str | None = None

    def item(self, sku: str) -> OrderItem | None:
        """The line for this product, where the order has one."""
        for item in self.items:
            if item.sku == sku:
                return item
        return None


@dataclass(frozen=True, slots=True)
class ReturnItem:
    """One line on a return."""

    #: The product that was sent back.
    sku: str

    #: How many of it came back.
    quantity: int

    #: The condition the goods came back in.
    condition: ItemCondition

    #: What the goods are worth to the business if they can be sold
    #: again. Zero for goods that cannot.
    resale_value: float = 0.0


@dataclass(frozen=True, slots=True)
class Return:
    """One return the customer made."""

    #: The business's own reference for the return.
    return_id: str

    #: The order the return is against.
    order_id: str

    #: The customer who made it.
    customer_id: str

    #: The date the return arrived back at the warehouse.
    return_date: date

    #: What came back.
    items: tuple[ReturnItem, ...]

    #: The reason the customer gave.
    reason: ReturnReason

    #: What the business refunded.
    refund_amount: float

    #: What the business charged back as a restocking fee.
    restocking_fee_charged: float = 0.0

    #: Whether the customer paid the return shipping or the retailer
    #: did.
    customer_paid_return_shipping: bool = False

    #: Whether this return was against a replacement order.
    was_replacement: bool = False

    #: The last four digits of the card the refund was paid to.
    refund_card_last4: str | None = None

    #: Whether the goods were recovered and can go back on the shelf.
    goods_recovered: bool = True


@dataclass(frozen=True, slots=True)
class Customer:
    """One customer, as the business knows them."""

    #: The business's own reference for the customer.
    customer_id: str

    #: The date the customer first bought something.
    since: date

    #: How many orders they have placed.
    total_orders: int

    #: How many returns they have made.
    total_returns: int

    #: What the customer is worth to the business over their life.
    lifetime_value: float

    #: Whether the customer is on the returns block list.
    is_on_block_list: bool = False

    #: Whether the business has already charged this customer a fee
    #: for a return where the goods never came back.
    has_been_charged_no_show_fee: bool = False


@dataclass(frozen=True, slots=True)
class Policy:
    """The business's own assumptions.

    These are the numbers the business sets, not the numbers any rule
    sets, and they are the numbers the report is written against.
    Every field here changes something the tool prints.
    """

    #: How many days after the order a return is allowed. Measured
    #: from the order date, because that is when the clock starts.
    return_window_days: int = 30

    #: The share of orders a customer has to have placed before their
    #: return rate means anything. Below this the rate is noise.
    minimum_orders_for_rate: int = 5

    #: The return rate at which a customer counts as a repeat
    #: offender.
    repeat_offender_return_rate: float = 0.40

    #: What it costs the business to receive and process a return.
    handling_cost_per_return: float = 12.00

    #: What the business paid to ship the goods out, which it does not
    #: get back when the item comes back. Only a cost where the
    #: retailer paid the return shipping.
    outbound_shipping_recovery: float = 0.0

    #: The share of the value of a lost item the business gets back,
    #: through the card scheme or on the goods coming back later.
    recovery_rate_on_lost_items: float = 0.0

    #: The share of a refund kept back as a restocking fee. This is the
    #: business's own rule: where a return came back saleable and no
    #: fee was charged, the tool works out what should have been.
    restocking_fee_percentage: float = 0.10

    #: The value bands the severity is cut at.
    critical_value: float = 500.0
    high_value: float = 200.0
    medium_value: float = 50.0

    #: The date the review is done as at.
    as_at: date | None = None


@dataclass(frozen=True, slots=True)
class Book:
    """The returns, the orders behind them, and the policy."""

    orders: tuple[Order, ...]
    returns: tuple[Return, ...]
    customers: tuple[Customer, ...]
    policy: Policy = field(default_factory=Policy)

    def order(self, order_id: str) -> Order | None:
        """The order with this reference, where the book has one."""
        for order in self.orders:
            if order.order_id == order_id:
                return order
        return None

    def customer(self, customer_id: str) -> Customer | None:
        """The customer with this reference, where the book has one."""
        for customer in self.customers:
            if customer.customer_id == customer_id:
                return customer
        return None


@dataclass(frozen=True, slots=True)
class FlagFinding:
    """One thing wrong with a return."""

    #: What is wrong.
    kind: Flag

    #: Why the tool thinks so.
    reason_text: str

    #: What the business should do about it.
    action_text: str

    #: The action, as one of the tool's own words.
    action: Action


@dataclass(frozen=True, slots=True)
class ReturnAssessment:
    """What the tool worked out about one return."""

    #: The return itself.
    ret: Return

    #: The order it is against, where the book has one.
    order: Order | None

    #: The customer who made it, where the book has one.
    customer: Customer | None

    #: Everything wrong with it.
    findings: tuple[FlagFinding, ...]

    #: The money the business gets back: the restocking fee, the
    #: value of the goods that came back, and the shipping recovered.
    recovered: float

    #: The money the business loses on the goods themselves: what they
    #: cost to make, less what came back.
    goods_loss: float

    #: The money spent handling the return.
    handling_cost: float

    #: The shipping the business paid and did not get back.
    shipping_loss: float

    #: The profit on the sale the business never made, because the
    #: goods went back out the door and never came back in.
    #:
    #: This is **foregone profit, not cash**. The cost of the goods is
    #: already inside :attr:`goods_loss`, so this figure is never
    #: added to the net cost. It is reported on its own line so that a
    #: reader can see the profit the business gave up without the two
    #: being counted as one sum.
    margin_never_earned: float

    #: The restocking fee the business's own rule says should have been
    #: kept back on this return, and was not.
    #:
    #: This is money the business was entitled to and gave away, so it
    #: sits in the net cost. It is worked out from
    #: :attr:`Policy.restocking_fee_percentage`, which is the number
    #: that decides the rule.
    restocking_fee_owed: float

    #: How much the business is out of pocket on this return.
    #:
    #: This is the cash: what the goods cost and did not come back
    #: as, plus the handling, plus the shipping it did not get back,
    #: plus the restocking fee it should have kept back, less anything
    #: it did get back. It is not the refund, and it is not the
    #: foregone profit.
    net_cost: float

    #: What the business should do about it.
    action: Action

    #: Whether this return is a finding or an ordinary return.
    is_suspicious: bool

    @property
    def amount_at_stake(self) -> float:
        """The one number the reader weighs a return by.

        This is the net cost of the return: what the business is out of
        pocket on it, after everything it got back. It is the same
        measure on every return, including the honest ones, which is
        what lets the report rank them all together.

        It is deliberately *not* the refund. The refund is money that
        never arrived, so putting it in here would count the same
        pound twice: once as a refund and again as the loss of the
        margin on a sale that was never made. And it is deliberately
        not the revenue either, because the business did not lose the
        revenue -- it never had it. What it lost is what the goods
        cost, less what came back.

        It is deliberately not the foregone profit either. The profit
        the business gave up is a real loss and it is reported, but on
        its own line, because the cost of the goods is already inside
        the loss on the goods and adding the profit on top of that
        would count the same cost of goods twice.
        """
        return self.net_cost

    def return_rate(self, policy: Policy) -> float | None:
        """The customer's share of orders that came back.

        This is ``None`` where the customer has not placed enough
        orders for the rate to mean anything. It is not zero, and it
        is not one: it is unknown, and the two are different.
        """
        if self.customer is None:
            return None
        if self.customer.total_orders < policy.minimum_orders_for_rate:
            return None
        return self.customer.total_returns / self.customer.total_orders


@dataclass(frozen=True, slots=True)
class CustomerAssessment:
    """What the tool worked out about one customer."""

    #: The customer.
    customer: Customer

    #: How many returns they made.
    return_count: int

    #: How many of those returns carry a finding.
    suspicious_return_count: int

    #: Their return rate, where they have placed enough orders for it
    #: to mean anything.
    return_rate: float | None

    #: Whether they count as a repeat offender under the business's
    #: rule.
    is_repeat_offender: bool

    #: Whether they are on the returns block list.
    is_blocked: bool

    #: What the business has lost on their returns.
    total_cost: float

    #: What the business should do about them.
    action: Action
