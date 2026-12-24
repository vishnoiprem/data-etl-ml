"""The inputs: a supplier offer, a freight lane, a duty line, and a
selling price.

An import into India is not one number. It is a chain, and every link
of the chain has to be right or the margin is fiction:

    supplier price  ->  freight  ->  customs duty  ->  a platform fee
                    ->  what the buyer actually pays

This package works out what a first order costs, what each unit earns
back, and which of two ways of bringing the goods in is cheaper.

The two ideas this tool is built around are the ones that are usually
wrong:

**Freight is charged on chargeable weight, not actual weight.** A
light thing in a big box is a heavy thing. A face brush that weighs 53
grams but ships in a 9.5 x 9.2 x 2.7 cm gift box measures 0.39 kg of
volumetric weight -- you pay for the box, not the brush. A model that
charges freight on the weight on the scale will understate the freight
by seven times and turn a marginal product into a good one.

**IGST is not a cost.** Customs duty is a real, permanent cost that
stays in your landed cost forever. IGST is a tax you pay at the border
and then claim back as input tax credit against your output GST. It
costs you cash flow, not money. A tool that adds IGST to the landed
cost and never gives it back overstates the cost of every unit by
nearly a fifth and kills the exact products that are most worth
bringing in.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import Enum


class FreightMode(str, Enum):
    """How the shipment travels.

    The choice changes the arithmetic completely. Air freight is
    charged per kilogram of chargeable weight and is priced for speed.
    Sea LCL is charged per cubic metre and is priced for bulk, but it
    carries fixed per-shipment charges -- documentation, CHA, DO --
    that do not scale with the volume. A first order of 100 units cannot
    fill a container and cannot pay for a clearance agent, and a tool
    that ignores the fixed charges will recommend sea freight for an
    order that loses money getting here.
    """

    #: By air. Charged per kg of chargeable weight.
    AIR = "air"

    #: Less-than-container-load by sea. Charged per CBM, plus fixed
    #: per-shipment charges.
    SEA_LCL = "sea_lcl"


class DutyStatus(str, Enum):
    """Whether a duty line is certain, contested, or unknown.

    A duty rate that two published sources disagree about is not a
    rate. It is a range, and the range is worth more than the point
    estimate: a product that only clears its target margin at the
    bottom of the duty range is a product whose margin is a guess.
    """

    #: Confirmed by at least one authoritative published source.
    CONFIRMED = "confirmed"

    #: Sources disagree. The tool reports both ends of the range.
    CONTESTED = "contested"

    #: Not established. The tool refuses to price it and says so.
    UNKNOWN = "unknown"


class SupplierTier(str, Enum):
    """A price break the supplier offers.

    A supplier quotes a ladder, not a price. The unit cost of the
    smallest order is usually higher than the unit cost of the largest
    one, so "what does it cost" has no answer until you say how many
    you are buying. A tool that quotes one tier and calls it the price
    is quoting the wrong number for every buyer.
    """

    #: The smallest order the supplier will take.
    MOQ = "moq"

    #: A mid-volume break.
    STANDARD = "standard"

    #: The largest break -- needs volume you may not want yet.
    BULK = "bulk"


@dataclass(frozen=True, slots=True)
class PriceTier:
    """One price break from a supplier.

    The unit price is in USD. The minimum quantity is the smallest
    order that gets this price.
    """

    #: Which break this is.
    tier: SupplierTier

    #: The unit price in USD, at and above the minimum quantity.
    unit_usd: float

    #: The smallest order that gets this price.
    min_qty: int

    #: Where the number came from. This is not optional: a price with
    #: no source is a guess, and the whole point of this tool is that
    #: the numbers are auditable.
    source: str = ""

    def unit_cost_for(self, qty: int) -> float:
        """The unit cost of buying ``qty`` units.

        The cheapest break you actually qualify for. Asking for more
        than the MOQ does not make the unit price worse.
        """
        if qty < self.min_qty:
            raise ValueError(
                f"cannot buy {qty} units at this tier -- the minimum is {self.min_qty}"
            )
        return self.unit_usd


@dataclass(frozen=True, slots=True)
class SupplierOffer:
    """What one factory will sell you, and in what box.

    The dimensions are here because they decide the freight. A product
    that arrives loose and a product that arrives in a gift box are
    the same brush and two completely different shipments.
    """

    #: The offer's own reference.
    offer_id: str

    #: Where the goods are made.
    source_country: str

    #: The product's name.
    product: str

    #: The price ladder.
    tiers: tuple[PriceTier, ...]

    #: The weight of one packaged unit, in kilograms.
    unit_weight_kg: float

    #: The packaged unit's dimensions, in centimetres.
    length_cm: float
    width_cm: float
    height_cm: float

    #: How many units fit in one carton.
    units_per_carton: int = 1

    #: The carton dimensions, in centimetres. Empty when the goods
    #: ship loose.
    carton_length_cm: float = 0.0
    carton_width_cm: float = 0.0
    carton_height_cm: float = 0.0

    #: Where this offer came from.
    source: str = ""

    def tier_for(self, qty: int) -> PriceTier:
        """The cheapest break you qualify for at ``qty`` units.

        The highest minimum-quantity break that ``qty`` reaches, and
        so the cheapest unit price.
        """
        usable = [t for t in self.tiers if qty >= t.min_qty]
        if not usable:
            smallest = min(t.min_qty for t in self.tiers)
            raise ValueError(
                f"minimum order is {smallest} units; {qty} is below it"
            )
        return max(usable, key=lambda t: t.min_qty)

    @property
    def moq(self) -> int:
        """The smallest order this supplier will take."""
        return min(t.min_qty for t in self.tiers)

    @property
    def unit_volume_m3(self) -> float:
        """The volume of one packaged unit, in cubic metres."""
        return (self.length_cm * self.width_cm * self.height_cm) / 1_000_000.0


@dataclass(frozen=True, slots=True)
class FreightLane:
    """What it costs to move freight from one country to another.

    Air is priced per kilogram of chargeable weight. Sea LCL is priced
    per cubic metre, and carries fixed charges per shipment.
    """

    #: The lane, e.g. "CN-IN".
    lane: str

    #: The mode.
    mode: FreightMode

    #: For air: the price per kilogram of chargeable weight, in USD.
    #: For sea: the price per cubic metre, in USD.
    rate_usd: float

    #: The fixed charges a sea shipment incurs whatever its size:
    #: documentation, customs clearance, the delivery order. Air has
    #: none of these.
    fixed_shipment_usd: float = 0.0

    #: The minimum billable weight for a shipment.
    min_chargeable_kg: float = 0.0

    #: The source of the rate.
    source: str = ""

    #: The date the rate was quoted.
    quoted_on: date | None = None


@dataclass(frozen=True, slots=True)
class DutyLine:
    """One line of customs duty for a product.

    Duty is charged on the CIF value -- cost, insurance, freight -- not
    on the landed cost. A model that charges duty on the landed cost
    is charging duty on duty.

    The SWS (Social Welfare Surcharge) is a percentage *of the BCD*,
    not of the CIF. That is the second thing that goes wrong: adding
    10% of the CIF instead of 10% of the BCD overstates it by more
    than a percentage point on every shipment.
    """

    #: The tariff line, e.g. "9603 90 00".
    hs_code: str

    #: What the line covers, in words.
    description: str

    #: The basic customs duty, as a share of CIF.
    bcd_pct: float

    #: The social welfare surcharge, as a share of the BCD.
    sws_pct_of_bcd: float

    #: The additional import duty, as a share of CIF. Usually nil.
    aidc_pct: float = 0.0

    #: The IGST, as a share of (CIF + BCD + SWS + AIDC).
    igst_pct: float = 0.18

    #: How confident we are in this line.
    status: DutyStatus = DutyStatus.CONFIRMED

    #: The competing rate, when the status is contested.
    contested_bcd_pct: float | None = None

    #: The source of the rate.
    source: str = ""

    def duty_on(self, cif_usd: float) -> float:
        """The customs duty on a CIF value, in USD.

        Duty only. IGST is not duty -- it is a creditable tax, and it
        is handled by the caller.
        """
        bcd = cif_usd * self.bcd_pct
        sws = bcd * self.sws_pct_of_bcd
        aidc = cif_usd * self.aidc_pct
        return bcd + sws + aidc

    def igst_on(self, cif_usd: float) -> float:
        """The IGST on a CIF value, in USD.

        Creditable against output GST for a registered importer, so it
        is a cash-flow cost, not a permanent one.
        """
        assessable = cif_usd + self.duty_on(cif_usd)
        return assessable * self.igst_pct


@dataclass(frozen=True, slots=True)
class SellingPrice:
    """What the buyer pays, and what the marketplace takes.

    The platform fee is a share of the selling price. It is a real
    cost and it is not in the landed cost, so a model that forgets it
    reports a margin that the seller will never see.
    """

    #: The price the buyer pays, in USD.
    price_usd: float

    #: The marketplace's take, as a share of the selling price.
    platform_fee_pct: float

    #: Which marketplace.
    platform: str = ""

    #: How the price was established. "listed" means a price that is
    #: on a live listing and can be checked; "asking" means a seller
    #: quoted it and may be optimistic.
    basis: str = "listed"

    #: The source of the price.
    source: str = ""

    @property
    def fee_usd(self) -> float:
        """The marketplace's fee, in USD."""
        return self.price_usd * self.platform_fee_pct

    @property
    def net_to_seller_usd(self) -> float:
        """What the seller keeps after the marketplace takes its fee."""
        return self.price_usd - self.fee_usd


@dataclass(frozen=True, slots=True)
class SourcingPlan:
    """One candidate: a product, a supplier, a way of shipping it, and
    a price it sells for.

    Every number the tool works out comes from one of these.
    """

    #: The product's name.
    product: str

    #: The supplier's offer.
    offer: SupplierOffer

    #: How many units to order.
    quantity: int

    #: The freight lane.
    lane: FreightLane

    #: The duty line.
    duty: DutyLine

    #: The selling price.
    selling: SellingPrice

    #: Whether the importer can claim input tax credit. If not, IGST
    #: is a permanent cost and belongs in the landed cost.
    gst_registered: bool = True

    #: Notes for the reader.
    notes: str = ""


@dataclass(frozen=True, slots=True)
class UnitEconomics:
    """What one unit costs to bring in, and what it earns back.

    These are the numbers a decision is made on, so each one says
    exactly what it is and where it comes from.
    """

    #: The supplier's unit price for this quantity.
    unit_price_usd: float

    #: The freight charged per unit.
    freight_per_unit_usd: float

    #: The total freight for the shipment, before spreading it.
    total_freight_usd: float

    #: The customs duty per unit.
    duty_per_unit_usd: float

    #: The IGST per unit. Creditable when the importer is registered.
    igst_per_unit_usd: float

    #: The marketplace's fee per unit.
    platform_fee_usd: float

    #: The permanent landed cost: price, freight and duty.
    landed_cost_usd: float

    #: The landed cost including IGST, for an importer who cannot
    #: claim it back.
    landed_cost_with_igst_usd: float

    #: The chargeable weight of the whole shipment, in kilograms.
    chargeable_weight_kg: float

    #: What the unit sells for.
    selling_price_usd: float

    #: What the seller keeps after the marketplace's fee.
    net_revenue_usd: float

    #: The profit per unit, after the landed cost and the fee.
    profit_per_unit_usd: float

    #: The profit per unit as a share of the selling price.
    margin_pct: float

    #: The cash tied up in the first order, in USD.
    first_order_cash_usd: float

    #: The cash tied up in the order *excluding* creditable IGST.
    first_order_cash_net_of_igst_usd: float


@dataclass(frozen=True, slots=True)
class Verdict:
    """Whether a plan is worth doing, and what is wrong with it if not.

    A verdict with no reason attached is not a verdict, it is a
    shrug. Every verdict here says which test it failed and by how
    much.
    """

    #: Whether to place the order.
    go: bool

    #: The verdict as a reader would say it.
    label: str

    #: Why, in words.
    reason: str

    #: The checks that failed, if any.
    blockers: tuple[str, ...] = ()
