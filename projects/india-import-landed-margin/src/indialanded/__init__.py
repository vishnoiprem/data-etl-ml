"""india-import-landed-margin -- what a first import order into India
really costs, and what it earns back.

The money in an import order is not the unit price. It is the unit
price plus the freight plus the duty, and the freight is charged on
the space the goods take up rather than on what they weigh, and the
duty is charged on the CIF rather than on the landed cost, and the
IGST is credited back rather than paid. Get any of those three wrong
and the product you thought was the best one available is not.

The tool takes a supplier offer, a freight lane, a duty line and a
selling price, and gives back what one unit costs, what one unit
earns, whether to order, and -- if there is a cheaper way to bring the
same goods in -- which way that is.
"""

from __future__ import annotations

from .engine import (
    assess,
    break_even_quantity,
    chargeable_weight_kg,
    cheapest_way_in,
    cif_usd,
    duty_range,
    freight_for,
    freight_for_air,
    freight_for_sea,
    price_needed_for_margin,
    quantity_sweep,
    shipment_cbm,
    tier_summary,
    verdict_for,
    volume_weight_kg,
)
from .model import (
    DutyLine,
    DutyStatus,
    FreightLane,
    FreightMode,
    PriceTier,
    SellingPrice,
    SourcingPlan,
    SupplierOffer,
    SupplierTier,
    UnitEconomics,
    Verdict,
)

__all__ = [
    "DutyLine",
    "DutyStatus",
    "FreightLane",
    "FreightMode",
    "PriceTier",
    "SellingPrice",
    "SourcingPlan",
    "SupplierOffer",
    "SupplierTier",
    "UnitEconomics",
    "Verdict",
    "assess",
    "break_even_quantity",
    "chargeable_weight_kg",
    "cheapest_way_in",
    "cif_usd",
    "duty_range",
    "freight_for",
    "freight_for_air",
    "freight_for_sea",
    "price_needed_for_margin",
    "quantity_sweep",
    "shipment_cbm",
    "tier_summary",
    "verdict_for",
    "volume_weight_kg",
]
