"""The data model for cross-border remittance costing.

A bank sending money across borders has several routes it can use, and
they are not interchangeable. A SWIFT transfer through a correspondent
bank is slow and expensive but works anywhere. A SEPA transfer is cheap
and fast but only inside the euro area. A local clearing system in the
destination country is cheap and fast but only works for that country
and only for local accounts.

Three things decide which route wins: what it costs, when the money
arrives, and whether it can be used at all. A route that arrives in
three days is cheaper and better for a supplier paid in ninety days,
and useless for a payroll run on Friday.

The model here captures the corridors, the routes, the quotes and the
policy that says which of them the bank will actually use.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum


class PaymentRail(str, Enum):
    """How the money actually moves."""

    SWIFT = "swift"
    SEPA = "sepa"
    LOCAL_CLEARING = "local_clearing"
    INSTANT = "instant"
    CARD = "card"

    @property
    def label(self) -> str:
        return {
            "swift": "SWIFT",
            "sepa": "SEPA",
            "local_clearing": "Local clearing",
            "instant": "Instant payment",
            "card": "Card payout",
        }[self.value]


class DeliverySpeed(str, Enum):
    """When the money arrives, in terms the customer understands."""

    SAME_DAY = "same_day"
    NEXT_DAY = "next_day"
    TWO_TO_THREE_DAYS = "two_to_three_days"
    THREE_TO_FIVE_DAYS = "three_to_five_days"
    FIVE_PLUS_DAYS = "five_plus_days"

    @property
    def label(self) -> str:
        return {
            "same_day": "Same day",
            "next_day": "Next day",
            "two_to_three_days": "2-3 business days",
            "three_to_five_days": "3-5 business days",
            "five_plus_days": "5+ business days",
        }[self.value]

    @property
    def rank(self) -> int:
        """How fast it is. Lower is faster."""
        return {
            "same_day": 0,
            "next_day": 1,
            "two_to_three_days": 2,
            "three_to_five_days": 3,
            "five_plus_days": 4,
        }[self.value]

    @property
    def needs_identified_recipient(self) -> bool:
        """Whether the money has to be credited to a known account.

        A same-day payout credits the recipient's account straight
        away, which means it has to know which account. A rail that
        moves the money as a document between two banks does not: the
        money arrives and the payee is identified afterwards, when the
        paperwork lands.

        So an unidentified recipient rules out the same-day rails and
        leaves the rest. It does not rule out the payment.
        """
        return self is DeliverySpeed.SAME_DAY


class ServiceTier(str, Enum):
    """How much the customer is paying for speed."""

    ECONOMY = "economy"
    STANDARD = "standard"
    PRIORITY = "priority"

    @property
    def label(self) -> str:
        return {
            "economy": "Economy",
            "standard": "Standard",
            "priority": "Priority",
        }[self.value]

    @property
    def rank(self) -> int:
        return {"economy": 0, "standard": 1, "priority": 2}[self.value]


class CorridorStatus(str, Enum):
    """Whether the route is open."""

    OPEN = "open"
    RESTRICTED = "restricted"
    CLOSED = "closed"

    @property
    def label(self) -> str:
        return {
            "open": "Open",
            "restricted": "Restricted",
            "closed": "Closed",
        }[self.value]


class PayoutMethod(str, Enum):
    """How the recipient gets the money."""

    BANK_ACCOUNT = "bank_account"
    CASH_OUT = "cash_out"
    MOBILE_WALLET = "mobile_wallet"
    CARD = "card"


@dataclass(frozen=True)
class Currency:
    """A currency and the things that vary about it."""

    code: str
    #: Whether the currency sits in the euro area. SEPA only works
    #: inside it.
    in_euro_area: bool = False
    #: The minor unit. Most currencies have two decimal places; the
    #: Japanese yen has none, and rounding a yen amount to two places
    #: invents precision that does not exist.
    decimal_places: int = 2


#: The currencies the model knows about, by code.
#:
#: The minor unit varies and the difference is visible on a payment.
#: The Japanese yen and the Vietnamese dong have no minor unit at all,
#: so an amount in either is a whole number and is printed as one.
CURRENCIES_BY_CODE: dict[str, Currency] = {
    "GBP": Currency(code="GBP"),
    "EUR": Currency(code="EUR", in_euro_area=True),
    "USD": Currency(code="USD"),
    "INR": Currency(code="INR"),
    "PHP": Currency(code="PHP"),
    "VND": Currency(code="VND", decimal_places=0),
    "NGN": Currency(code="NGN"),
    "MXN": Currency(code="MXN"),
    "JPY": Currency(code="JPY", decimal_places=0),
}


def decimal_places_for(currency: str) -> int:
    """How many decimal places a currency has.

    Two for anything the model does not know, which is the common
    case and the safe one.
    """
    currency_info = CURRENCIES_BY_CODE.get(currency)
    if currency_info is None:
        return 2
    return currency_info.decimal_places


@dataclass(frozen=True)
class Route:
    """One way of getting money to a country.

    A route is the combination of a rail, a service tier and a payout
    method. The same corridor can be served by several of them, and
    they differ in cost, speed and whether they work for this
    particular payment.
    """

    name: str
    rail: PaymentRail
    tier: ServiceTier
    payout_method: PayoutMethod

    #: The countries this route serves. Empty means everywhere the
    #: rail's own rules allow.
    serves: tuple[str, ...] = ()

    #: The currencies this route can deliver.
    currencies: tuple[str, ...] = ()

    #: The fee as a share of the amount sent.
    percentage_fee: float = 0.0

    #: The fixed fee, in the sending currency.
    fixed_fee: float = 0.0

    #: The bank's spread on the exchange rate, as a fraction. This is
    #: the hidden cost. A route that looks free can be the most
    #: expensive one.
    fx_spread: float = 0.0

    #: How long the money takes.
    delivery_speed: DeliverySpeed = DeliverySpeed.THREE_TO_FIVE_DAYS

    #: The largest amount this route will carry.
    max_amount: float = float("inf")

    #: The smallest amount this route will carry.
    min_amount: float = 0.0

    #: The days this route does not run. A route that only settles on
    #: weekdays cannot move money on a Sunday.
    settlement_days: tuple[int, ...] = (0, 1, 2, 3, 4)

    def __post_init__(self) -> None:
        if self.percentage_fee < 0:
            raise ValueError(f"{self.name}: the percentage fee cannot be negative")
        if self.fixed_fee < 0:
            raise ValueError(f"{self.name}: the fixed fee cannot be negative")
        if self.fx_spread < 0 or self.fx_spread >= 1:
            raise ValueError(f"{self.name}: the spread must be between 0 and 1")
        if self.min_amount > self.max_amount:
            raise ValueError(f"{self.name}: the minimum is above the maximum")
        if not self.settlement_days:
            raise ValueError(f"{self.name}: the route has to settle on something")


@dataclass(frozen=True)
class Corridor:
    """A country and how the bank can reach it."""

    country: str
    country_name: str
    currency: str
    #: The rails that can reach this country at all.
    available_routes: tuple[str, ...] = ()

    #: The status of the corridor as a whole.
    status: CorridorStatus = CorridorStatus.OPEN

    #: Why the corridor is restricted or closed. A correspondent
    #: de-risking, a sanctions regime, a national holiday.
    reason: str = ""

    #: Whether the bank can send to this corridor at all.
    def is_open(self) -> bool:
        return self.status is not CorridorStatus.CLOSED


@dataclass(frozen=True)
class Quote:
    """One price for moving a specific amount of money.

    The fee can depend on the amount, so a quote is for a specific
    amount rather than a rate card. The customer is quoted for what
    they are sending today.
    """

    route_name: str
    amount: float
    fee: float
    fx_rate: float
    send_currency: str
    receive_currency: str
    #: The amount the recipient actually gets.
    receive_amount: float = 0.0
    #: When the money will arrive.
    delivery_speed: DeliverySpeed = DeliverySpeed.THREE_TO_FIVE_DAYS
    #: Whether the money arrives on the day it is sent.
    same_day: bool = False


@dataclass(frozen=True)
class Payment:
    """A payment the customer wants to make."""

    payment_id: str
    sender: str
    recipient: str
    destination_country: str
    amount: float
    send_currency: str
    receive_currency: str
    #: When the customer wants the money to arrive.
    required_by: date
    #: When the customer is sending it.
    send_date: date
    #: How fast it has to be. The customer's own view of urgency.
    urgency: DeliverySpeed = DeliverySpeed.THREE_TO_FIVE_DAYS
    payout_method: PayoutMethod = PayoutMethod.BANK_ACCOUNT
    #: Whether the bank knows who the recipient is. An unidentified
    #: recipient cannot be paid by an instant rail.
    recipient_identified: bool = True

    def __post_init__(self) -> None:
        if self.amount <= 0:
            raise ValueError(f"{self.payment_id}: the amount must be positive")
        if self.send_date > self.required_by:
            raise ValueError(
                f"{self.payment_id}: the money cannot arrive before it is sent"
            )
        if not self.payment_id.strip():
            raise ValueError("the payment id cannot be empty")
        if not self.recipient.strip():
            raise ValueError(f"{self.payment_id}: the recipient cannot be empty")


@dataclass(frozen=True)
class RouteQuote:
    """A route priced for one payment."""

    route: Route
    fee: float
    fx_rate: float
    receive_amount: float
    delivery_speed: DeliverySpeed
    arrival_date: date
    arrives_in_time: bool
    #: The amount sent, in the sending currency. The spread cost is
    #: measured against it, so the quote has to carry it.
    amount: float = 0.0
    #: The spread actually applied to the exchange rate, which is the
    #: bank's spread on the pair plus the route's own margin. The
    #: report shows this and not the route's margin alone, because
    #: those are two different numbers and only one of them is what
    #: the customer paid.
    fx_spread: float = 0.0
    #: Why the route is not usable, if it is not.
    disqualification: str = ""

    @property
    def is_usable(self) -> bool:
        return not self.disqualification

    @property
    def spread_cost(self) -> float:
        """What the exchange rate costs the customer.

        The recipient gets less than the mid-market rate would give
        them. Converting what they get back into the sending currency
        and comparing it with what was sent measures the difference,
        and that difference is what the spread took.

        It is invisible on the statement: the money arrived, and it
        arrived a little light, and nothing says why.
        """
        if self.fx_rate <= 0:
            return 0.0
        received_in_sending_currency = self.receive_amount / self.fx_rate
        return self.amount - received_in_sending_currency

    @property
    def total_cost(self) -> float:
        """The cost to the customer, in the sending currency.

        The fee is what the bank charges. The spread is the cost of
        the exchange rate itself, which the customer only sees in
        the amount that arrives. Both have to be counted, because a
        route with a small fee and a wide spread is not the cheap
        route.

        A route that charges nothing at all is not free: the spread
        is still being charged, and it is charged in the amount the
        recipient receives rather than on the statement.
        """
        return self.fee + self.spread_cost


@dataclass(frozen=True)
class RoutingPolicy:
    """What the bank will and will not do."""

    name: str = "Standard remittance policy"

    #: The maximum spread on the exchange rate the bank will offer.
    max_fx_spread: float = 0.015

    #: The largest fee the bank will charge on a single payment.
    max_fee: float = 500.0

    #: Whether a route that misses the required-by date can be used
    #: at all. If not, it is priced and then rejected.
    allow_late: bool = False

    #: The smallest amount the bank will send.
    min_payment: float = 1.0

    #: The largest amount the bank will send on a single payment.
    max_payment: float = 500_000.0

    def __post_init__(self) -> None:
        if self.max_fx_spread < 0 or self.max_fx_spread >= 1:
            raise ValueError("the maximum spread must be between 0 and 1")
        if self.max_fee < 0:
            raise ValueError("the maximum fee cannot be negative")
        if self.min_payment > self.max_payment:
            raise ValueError("the minimum payment is above the maximum")


@dataclass(frozen=True)
class RoutingResult:
    """The chosen route and the ones that were rejected."""

    payment: Payment
    chosen: RouteQuote | None
    alternatives: tuple[RouteQuote, ...] = ()
    rejected: tuple[RouteQuote, ...] = ()
    notes: tuple[str, ...] = ()

    @property
    def has_route(self) -> bool:
        return self.chosen is not None

    @property
    def cheapest(self) -> float:
        if self.chosen is None:
            return 0.0
        return self.chosen.total_cost


@dataclass(frozen=True)
class FxQuote:
    """What the bank will do the currency at."""

    pair: str
    rate: float
    #: The spread the bank takes on the rate.
    spread: float = 0.0
    #: When the rate was set. A rate quoted on Monday is not the rate
    #: on Friday.
    as_of: str = ""
    #: How many decimal places the receiving currency has.
    decimal_places: int = 2

    def convert(self, amount: float) -> float:
        """The amount the recipient gets."""
        return round(amount * self.rate * (1.0 - self.spread), self.decimal_places)
