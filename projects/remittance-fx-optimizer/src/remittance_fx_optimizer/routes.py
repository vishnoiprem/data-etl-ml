"""The routes and corridors the bank has.

This is the catalogue. A different bank has a different one, which is
why the routes live here rather than being hard-coded into the
engine.

The shape of the catalogue is the shape of the problem: SWIFT is the
fallback that works almost anywhere and costs the most, SEPA is cheap
and fast inside the euro area, local clearing is cheaper and faster
still but only into one country, and instant rails are the fastest and
the most restricted.
"""

from __future__ import annotations

from .model import (
    Corridor,
    CorridorStatus,
    Currency,
    DeliverySpeed,
    PaymentRail,
    PayoutMethod,
    Route,
    ServiceTier,
)


#: The currencies the bank deals in.
CURRENCIES: dict[str, Currency] = {
    "GBP": Currency(code="GBP", decimal_places=2),
    "EUR": Currency(code="EUR", in_euro_area=True, decimal_places=2),
    "USD": Currency(code="USD", decimal_places=2),
    "INR": Currency(code="INR", decimal_places=2),
    "PHP": Currency(code="PHP", decimal_places=2),
    "VND": Currency(code="VND", decimal_places=0),
    "NGN": Currency(code="NGN", decimal_places=2),
    "MXN": Currency(code="MXN", decimal_places=2),
    "JPY": Currency(code="JPY", decimal_places=0),
}


#: The routes.
ROUTES: tuple[Route, ...] = (
    Route(
        name="SWIFT standard",
        rail=PaymentRail.SWIFT,
        tier=ServiceTier.STANDARD,
        payout_method=PayoutMethod.BANK_ACCOUNT,
        currencies=("GBP", "EUR", "USD", "INR", "PHP", "VND", "NGN", "MXN", "JPY"),
        percentage_fee=0.0015,
        fixed_fee=18.0,
        fx_spread=0.0085,
        delivery_speed=DeliverySpeed.THREE_TO_FIVE_DAYS,
        max_amount=500_000.0,
    ),
    Route(
        name="SWIFT priority",
        rail=PaymentRail.SWIFT,
        tier=ServiceTier.PRIORITY,
        payout_method=PayoutMethod.BANK_ACCOUNT,
        currencies=("GBP", "EUR", "USD", "INR", "PHP", "VND", "NGN", "MXN", "JPY"),
        percentage_fee=0.0015,
        fixed_fee=35.0,
        fx_spread=0.0045,
        delivery_speed=DeliverySpeed.NEXT_DAY,
        max_amount=500_000.0,
    ),
    Route(
        name="SEPA instant transfer",
        rail=PaymentRail.SEPA,
        tier=ServiceTier.PRIORITY,
        payout_method=PayoutMethod.BANK_ACCOUNT,
        currencies=("EUR",),
        percentage_fee=0.0,
        fixed_fee=0.90,
        fx_spread=0.0012,
        delivery_speed=DeliverySpeed.SAME_DAY,
        max_amount=100_000.0,
    ),
    Route(
        name="SEPA standard transfer",
        rail=PaymentRail.SEPA,
        tier=ServiceTier.ECONOMY,
        payout_method=PayoutMethod.BANK_ACCOUNT,
        currencies=("EUR",),
        percentage_fee=0.0,
        fixed_fee=0.70,
        fx_spread=0.0025,
        delivery_speed=DeliverySpeed.NEXT_DAY,
        max_amount=100_000.0,
    ),
    Route(
        name="India IMPS local clearing",
        rail=PaymentRail.LOCAL_CLEARING,
        tier=ServiceTier.STANDARD,
        payout_method=PayoutMethod.BANK_ACCOUNT,
        serves=("IN",),
        currencies=("INR",),
        percentage_fee=0.0,
        fixed_fee=4.50,
        fx_spread=0.0035,
        delivery_speed=DeliverySpeed.NEXT_DAY,
        max_amount=100_000.0,
    ),
    Route(
        name="Philippines InstaPay",
        rail=PaymentRail.LOCAL_CLEARING,
        tier=ServiceTier.STANDARD,
        payout_method=PayoutMethod.BANK_ACCOUNT,
        serves=("PH",),
        currencies=("PHP",),
        percentage_fee=0.0,
        fixed_fee=3.20,
        fx_spread=0.0040,
        delivery_speed=DeliverySpeed.NEXT_DAY,
        max_amount=50_000.0,
    ),
    Route(
        name="Vietnam domestic transfer",
        rail=PaymentRail.LOCAL_CLEARING,
        tier=ServiceTier.STANDARD,
        payout_method=PayoutMethod.BANK_ACCOUNT,
        serves=("VN",),
        currencies=("VND",),
        percentage_fee=0.0,
        fixed_fee=2.80,
        fx_spread=0.0050,
        delivery_speed=DeliverySpeed.NEXT_DAY,
        max_amount=50_000.0,
    ),
    Route(
        name="Nigeria NIP local clearing",
        rail=PaymentRail.LOCAL_CLEARING,
        tier=ServiceTier.STANDARD,
        payout_method=PayoutMethod.BANK_ACCOUNT,
        serves=("NG",),
        currencies=("NGN",),
        percentage_fee=0.0,
        fixed_fee=6.50,
        fx_spread=0.0060,
        delivery_speed=DeliverySpeed.TWO_TO_THREE_DAYS,
        max_amount=25_000.0,
    ),
    Route(
        name="Mexico SPEI local clearing",
        rail=PaymentRail.LOCAL_CLEARING,
        tier=ServiceTier.STANDARD,
        payout_method=PayoutMethod.BANK_ACCOUNT,
        serves=("MX",),
        currencies=("MXN",),
        percentage_fee=0.0,
        fixed_fee=4.00,
        fx_spread=0.0045,
        delivery_speed=DeliverySpeed.NEXT_DAY,
        max_amount=50_000.0,
    ),
    Route(
        name="SEPA cash out",
        rail=PaymentRail.SEPA,
        tier=ServiceTier.STANDARD,
        payout_method=PayoutMethod.CASH_OUT,
        currencies=("EUR",),
        percentage_fee=0.001,
        fixed_fee=4.50,
        fx_spread=0.0040,
        delivery_speed=DeliverySpeed.NEXT_DAY,
        max_amount=20_000.0,
    ),
    Route(
        name="India UPI wallet payout",
        rail=PaymentRail.LOCAL_CLEARING,
        tier=ServiceTier.PRIORITY,
        payout_method=PayoutMethod.MOBILE_WALLET,
        serves=("IN",),
        currencies=("INR",),
        percentage_fee=0.0,
        fixed_fee=1.90,
        fx_spread=0.0045,
        delivery_speed=DeliverySpeed.SAME_DAY,
        max_amount=15_000.0,
    ),
    Route(
        name="Philippines wallet payout",
        rail=PaymentRail.LOCAL_CLEARING,
        tier=ServiceTier.STANDARD,
        payout_method=PayoutMethod.MOBILE_WALLET,
        serves=("PH",),
        currencies=("PHP",),
        percentage_fee=0.0,
        fixed_fee=2.10,
        fx_spread=0.0050,
        delivery_speed=DeliverySpeed.NEXT_DAY,
        max_amount=10_000.0,
    ),
    Route(
        name="Card payout",
        rail=PaymentRail.CARD,
        tier=ServiceTier.STANDARD,
        payout_method=PayoutMethod.CARD,
        currencies=("GBP", "EUR", "USD", "PHP", "VND", "MXN"),
        percentage_fee=0.015,
        fixed_fee=0.0,
        fx_spread=0.0100,
        delivery_speed=DeliverySpeed.TWO_TO_THREE_DAYS,
        max_amount=20_000.0,
    ),
)


#: The corridors.
CORRIDORS: tuple[Corridor, ...] = (
    Corridor(
        country="DE",
        country_name="Germany",
        currency="EUR",
        available_routes=(
            "SEPA instant transfer",
            "SEPA standard transfer",
            "SEPA cash out",
            "SWIFT standard",
            "SWIFT priority",
        ),
    ),
    Corridor(
        country="FR",
        country_name="France",
        currency="EUR",
        available_routes=(
            "SEPA instant transfer",
            "SEPA standard transfer",
            "SEPA cash out",
            "SWIFT standard",
            "SWIFT priority",
        ),
    ),
    Corridor(
        country="IN",
        country_name="India",
        currency="INR",
        available_routes=(
            "India IMPS local clearing",
            "India UPI wallet payout",
            "SWIFT standard",
            "SWIFT priority",
        ),
    ),
    Corridor(
        country="PH",
        country_name="Philippines",
        currency="PHP",
        available_routes=(
            "Philippines InstaPay",
            "Philippines wallet payout",
            "Card payout",
            "SWIFT standard",
            "SWIFT priority",
        ),
    ),
    Corridor(
        country="VN",
        country_name="Vietnam",
        currency="VND",
        available_routes=(
            "Vietnam domestic transfer",
            "Card payout",
            "SWIFT standard",
        ),
    ),
    Corridor(
        country="NG",
        country_name="Nigeria",
        currency="NGN",
        available_routes=(
            "Nigeria NIP local clearing",
            "SWIFT standard",
        ),
        status=CorridorStatus.RESTRICTED,
        reason="Correspondent de-risking on the naira corridor.",
    ),
    Corridor(
        country="MX",
        country_name="Mexico",
        currency="MXN",
        available_routes=(
            "Mexico SPEI local clearing",
            "Card payout",
            "SWIFT standard",
            "SWIFT priority",
        ),
    ),
    Corridor(
        country="RU",
        country_name="Russia",
        currency="USD",
        available_routes=("SWIFT standard",),
        status=CorridorStatus.CLOSED,
        reason="Sanctions. No route is available.",
    ),
)


#: The rates the bank is quoting, and the spread it takes on each.
#:
#: The rates are indicative. What matters for the routing is the
#: spread, which is what makes one route more expensive than another.
FX_QUOTES = {
    "GBP/EUR": {"rate": 1.1680, "spread": 0.0},
    "GBP/USD": {"rate": 1.2710, "spread": 0.0},
    "GBP/INR": {"rate": 106.40, "spread": 0.0},
    "GBP/PHP": {"rate": 73.85, "spread": 0.0},
    "GBP/VND": {"rate": 31_240.0, "spread": 0.0},
    "GBP/NGN": {"rate": 1_865.0, "spread": 0.0},
    "GBP/MXN": {"rate": 23.40, "spread": 0.0},
    "USD/EUR": {"rate": 0.9190, "spread": 0.0},
}
