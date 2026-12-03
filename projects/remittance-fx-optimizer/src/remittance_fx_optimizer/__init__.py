"""Cross-border remittance routing.

A bank sending money across borders has several routes it can use, and
they are not interchangeable. This works out which route to use for a
payment: what it costs, when the money arrives, and whether it can be
used at all.
"""

from .model import (
    Corridor,
    CorridorStatus,
    Currency,
    DeliverySpeed,
    FxQuote,
    Payment,
    PaymentRail,
    PayoutMethod,
    Route,
    RouteQuote,
    RoutingPolicy,
    RoutingResult,
    ServiceTier,
)
from .report import render_queue, render_result
from .routes import CORRIDORS, CURRENCIES, FX_QUOTES, ROUTES
from .routing import (
    business_days_between,
    price_route,
    route_batch,
    route_payment,
)

__all__ = [
    "CORRIDORS",
    "CURRENCIES",
    "FX_QUOTES",
    "ROUTES",
    "Corridor",
    "CorridorStatus",
    "Currency",
    "DeliverySpeed",
    "FxQuote",
    "Payment",
    "PaymentRail",
    "PayoutMethod",
    "Route",
    "RouteQuote",
    "RoutingPolicy",
    "RoutingResult",
    "ServiceTier",
    "business_days_between",
    "price_route",
    "render_queue",
    "render_result",
    "route_batch",
    "route_payment",
]
