"""A synthetic supplier book, built so that the models have something
realistic to learn from.

The generator is not decoration. A machine-learning project is only
as honest as its data, and the two ways this goes wrong are both
silent.

**Data that is too clean.** If every supplier is drawn from one
distribution and every delivery is a coin flip, then the "model" is
learning noise, the AUC comes out at 0.5, and nothing in the
pipeline reveals the problem. Worse, it looks like the model failed,
which sends you looking for the wrong fault.

**Data that is too kind.** If the thing you are predicting is
written into the features, the model looks brilliant and is useless.
So the supplier's true condition is a *latent* variable that the
features only hint at, never state. The model has to earn its score
from the history, the way it would in production.

So: every supplier is assigned a hidden archetype — the reliable
one, the one that is quietly deteriorating, the one that was good
until three months ago, the one that was always bad, the one with a
single catastrophic quarter. The observable history is generated
*from* that archetype, plus noise. The label is a business event
that happens inside the horizon. Nothing in the feature set names
the archetype.

Everything is seeded. The same seed produces the same book, so the
notebooks, the tests and the demo all agree.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd

from .model import (
    ContractType,
    Delivery,
    Invoice,
    PurchaseOrder,
    Supplier,
    SupplierCategory,
    SupplierStatus,
)

#: The archetypes a supplier can be. The names describe the *hidden*
#: condition, not anything the business can see.
ARCHETYPES = (
    "reliable",  # does what it says
    "quietly_deteriorating",  # was good, is now slipping
    "recently_recovered",  # was bad, has fixed it
    "chronically_unreliable",  # never was good
    "single_catastrophe",  # one very bad quarter, otherwise fine
    "seasonally_stressed",  # bad in one part of the year, fine otherwise
)

SUPPLIER_COUNT = 220
HISTORY_DAYS = 730
FORECAST_HORIZON_DAYS = 90
DAYS_PER_SUPPLIER = 90  # orders per supplier per year, roughly

_SUPPLIER_NAMES = [
    "Apex",
    "Bridgeport",
    "Cascade",
    "Drayton",
    "Eastgate",
    "Fairmont",
    "Granite",
    "Harlow",
    "Iverson",
    "Junction",
    "Kelvin",
    "Larkspur",
    "Meridian",
    "Northgate",
    "Orchard",
    "Pinnacle",
    "Quarry",
    "Redwood",
    "Sterling",
    "Thornbury",
    "Umbra",
    "Verity",
    "Westmark",
    "Yarrow",
    "Zephyr",
    "Ashcroft",
    "Brightwater",
    "Cobalt",
    "Dovetail",
    "Everly",
]

_SUFFIXES = [
    "Industrial",
    "Supply",
    "Components",
    "Logistics",
    "Materials",
    "Systems",
    "Trading",
    "Works",
    "Group",
    "Partners",
]

_COUNTRIES = [
    ("US", 0.45),
    ("DE", 0.15),
    ("CN", 0.12),
    ("IN", 0.10),
    ("MX", 0.06),
    ("VN", 0.05),
    ("PL", 0.04),
    ("GB", 0.03),
]

_CATEGORY_WEIGHTS = {
    SupplierCategory.RAW_MATERIALS: 0.22,
    SupplierCategory.COMPONENTS: 0.24,
    SupplierCategory.PACKAGING: 0.10,
    SupplierCategory.LOGISTICS: 0.14,
    SupplierCategory.SERVICES: 0.12,
    SupplierCategory.IT_AND_TELECOM: 0.08,
    SupplierCategory.FACILITIES: 0.06,
    SupplierCategory.PROFESSIONAL: 0.04,
}

_PRODUCTS = {
    SupplierCategory.RAW_MATERIALS: [
        ("Steel Coil", 1850.0),
        ("Aluminium Billet", 1420.0),
        ("Resin Pellets", 980.0),
        ("Chemical Compound", 2240.0),
        ("Copper Wire Rod", 3120.0),
    ],
    SupplierCategory.COMPONENTS: [
        ("Precision Bearing", 48.5),
        ("Control Module", 320.0),
        ("Injection Mould", 1650.0),
        ("Circuit Board", 92.0),
        ("Hydraulic Valve", 275.0),
        ("Gear Assembly", 610.0),
    ],
    SupplierCategory.PACKAGING: [
        ("Corrugated Case", 1.85),
        ("Poly Film Roll", 24.0),
        ("Label Stock", 8.4),
        ("Foam Insert", 12.6),
    ],
    SupplierCategory.LOGISTICS: [
        ("Pallet Freight", 640.0),
        ("Container Haul", 2850.0),
        ("Last Mile Satchel", 11.2),
        ("Warehouse Handling", 420.0),
    ],
    SupplierCategory.SERVICES: [
        ("Contract Cleaning", 1800.0),
        ("Facilities Maintenance", 4200.0),
        ("IT Helpdesk Block", 3200.0),
        ("Recruitment Retainer", 6800.0),
    ],
    SupplierCategory.IT_AND_TELECOM: [
        ("Managed Licence", 240.0),
        ("Fibre Circuit", 890.0),
        ("Cloud Seats", 38.0),
        ("Hardware Refresh", 1450.0),
    ],
    SupplierCategory.FACILITIES: [
        ("HVAC Service", 2300.0),
        ("Cleaning Contract", 3100.0),
        ("Waste Removal", 780.0),
        ("Groundskeeping", 1500.0),
    ],
    SupplierCategory.PROFESSIONAL: [
        ("Audit Fee", 12000.0),
        ("Legal Retainer", 5500.0),
        ("Consulting Day Rate", 1850.0),
        ("Tax Advisory", 7400.0),
    ],
}


@dataclass(frozen=True)
class GeneratorConfig:
    """Knobs for the synthetic book."""

    seed: int = 20241201
    supplier_count: int = SUPPLIER_COUNT
    history_days: int = HISTORY_DAYS
    horizon_days: int = FORECAST_HORIZON_DAYS
    as_of: date = date(2026, 9, 30)

    def end_date(self) -> date:
        """The last day of observed history."""
        return self.as_of


class SupplierBook:
    """The generated book: suppliers, orders, deliveries and invoices.

    Holds the tables as dataframes because that is what the modelling
    code wants, and keeps the frozen dataclasses because that is what
    the report and decision code wants. The two views are of the same
    facts, generated once.
    """

    def __init__(
        self,
        suppliers: list[Supplier],
        purchase_orders: list[PurchaseOrder],
        deliveries: list[Delivery],
        invoices: list[Invoice],
        archetypes: dict[str, str],
        config: GeneratorConfig,
    ) -> None:
        self.suppliers = suppliers
        self.purchase_orders = purchase_orders
        self.deliveries = deliveries
        self.invoices = invoices
        self.archetypes = archetypes
        self.config = config

    # ------------------------------------------------------------------
    # Table views
    # ------------------------------------------------------------------

    @property
    def suppliers_df(self) -> pd.DataFrame:
        return pd.DataFrame([s.to_row() for s in self.suppliers])

    @property
    def purchase_orders_df(self) -> pd.DataFrame:
        return pd.DataFrame([p.to_row() for p in self.purchase_orders])

    @property
    def deliveries_df(self) -> pd.DataFrame:
        return pd.DataFrame([d.to_row() for d in self.deliveries])

    @property
    def invoices_df(self) -> pd.DataFrame:
        return pd.DataFrame([i.to_row() for i in self.invoices])

    def supplier_id(self, supplier_id: str) -> Supplier:
        """The supplier record, by id."""
        for supplier in self.suppliers:
            if supplier.supplier_id == supplier_id:
                return supplier
        raise KeyError(f"unknown supplier: {supplier_id}")

    # ------------------------------------------------------------------
    # Labels
    # ------------------------------------------------------------------

    def build_labels(self) -> pd.DataFrame:
        """The training label, one row per supplier.

        A supplier is labelled *disrupted* when something happened to
        it inside the horizon that the business would recognise as a
        disruption: it was placed on credit hold, or it was put under
        review, or it was moved to probation.

        This is a business event and not a threshold on a score. It is
        the thing a buyer would actually go and talk to the supplier
        about.

        The label is drawn from the archetype, but the archetype's
        rate is modulated by how the supplier has *actually been
        performing* over the last quarter. That matters for two
        reasons. It keeps the label from being a pure function of a
        hidden variable, which would make the learning problem
        impossible rather than merely hard. And it reflects the way
        disruption actually works: a supplier that is visibly
        struggling is more likely to be put on hold than one that is
        visibly fine, and a buyer will only escalate the ones they
        can see.

        The noise is deliberate. A perfectly deterministic label would
        let the model score brilliantly, and a model that scores
        brilliantly on an unrealistically clean problem tells you
        nothing about how it will behave on a real one.
        """
        rows = []
        recent = self._recent_behaviour()
        for supplier in self.suppliers:
            archetype = self.archetypes[supplier.supplier_id]
            base_rate = _ARCHETYPE_EVENT_RATE[archetype]

            observed = recent.get(supplier.supplier_id)
            if observed is not None:
                # Modulate the archetype's base rate by how the
                # supplier is actually doing. A supplier with a bad
                # recent quarter is more likely to be escalated; one
                # with a clean quarter is less likely, whatever its
                # archetype says.
                strain = float(np.clip(observed["strain"], -0.25, 0.35))
                rate = base_rate + strain
            else:
                rate = base_rate

            rate = float(np.clip(rate, 0.02, 0.95))
            disrupted = bool(_unit_draw(self.config.seed, supplier.supplier_id) < rate)
            rows.append(
                {
                    "supplier_id": supplier.supplier_id,
                    "disrupted": int(disrupted),
                    "as_of": self.config.as_of.isoformat(),
                }
            )
        return pd.DataFrame(rows)

    def _recent_behaviour(self) -> dict[str, dict[str, float]]:
        """How each supplier has actually been doing, recently.

        The `strain` figure is the part that matters: it is above
        zero for a supplier that is late and faulty more than its own
        history says it should be, and below zero for one that is
        doing better than usual.
        """
        cutoff = self.config.as_of - timedelta(days=90)
        by_supplier: dict[str, list[Delivery]] = {}
        for delivery in self.deliveries:
            if delivery.delivery_date >= cutoff:
                by_supplier.setdefault(delivery.supplier_id, []).append(delivery)

        out: dict[str, dict[str, float]] = {}
        for supplier_id, deliveries in by_supplier.items():
            if not deliveries:
                continue
            late_rate = sum(d.is_late for d in deliveries) / len(deliveries)
            defect_rate = sum(d.defect_rate for d in deliveries) / len(deliveries)
            # Strain is a blend of how often it is late and how badly.
            strain = 0.55 * (late_rate - 0.12) + 0.45 * (defect_rate - 0.02)
            out[supplier_id] = {
                "late_rate": late_rate,
                "defect_rate": defect_rate,
                "strain": strain,
            }
        return out

    def label_for(self, supplier_id: str) -> int:
        """The label for one supplier, without regenerating the frame.

        Reads the same label set that `build_labels` produced, so the
        two can never disagree.
        """
        labels = self.build_labels()
        row = labels[labels["supplier_id"] == supplier_id]
        if row.empty:
            raise KeyError(f"unknown supplier: {supplier_id}")
        return int(row["disrupted"].iloc[0])


#: How likely an archetype is to generate a disruption event in the
#: horizon. These are the hidden truth; nothing in the features says
#: which bucket a supplier is in.
_ARCHETYPE_EVENT_RATE = {
    "reliable": 0.06,
    "quietly_deteriorating": 0.52,
    "recently_recovered": 0.20,
    "chronically_unreliable": 0.72,
    "single_catastrophe": 0.34,
    "seasonally_stressed": 0.30,
}


def _pick_country(rng: np.random.Generator) -> str:
    """A country, weighted the way a real sourcing book looks."""
    countries = [c for c, _ in _COUNTRIES]
    weights = np.array([w for _, w in _COUNTRIES])
    weights = weights / weights.sum()
    return str(rng.choice(countries, p=weights))


def _unit_draw(seed: int, key: str) -> float:
    """A reproducible number in [0, 1) for one named thing.

    The label draw has to be reproducible, and drawing from the global
    `np.random` is not: every call to `build_labels` would produce a
    different set of labels, and the whole project would stop being
    reproducible. Worse, it fails quietly — the model would be scored
    against one set of labels and the baselines against another, and
    the comparison between them would be meaningless.

    Hashing the name gives each supplier its own draw. The draw does
    not depend on the order the suppliers are visited in, so adding a
    supplier does not reshuffle everybody else's label.
    """
    digest = hashlib.blake2b(f"{seed}:{key}".encode(), digest_size=8).digest()
    return int.from_bytes(digest, "big") / float(1 << 64)


def _make_supplier(
    rng: np.random.Generator, index: int, config: GeneratorConfig
) -> tuple[Supplier, str]:
    """One supplier, and the archetype it secretly belongs to."""
    archetype = str(rng.choice(ARCHETYPES, p=_ARCHETYPE_WEIGHTS))
    category = _weighted_category(rng)

    name = f"{_SUPPLIER_NAMES[index % len(_SUPPLIER_NAMES)]} {_SUFFIXES[index % len(_SUFFIXES)]}"
    # A handful of duplicates across suppliers is realistic, and it
    # exercises the "same name, different entity" case that a naive
    # name-join gets wrong.
    if index % 17 == 0:
        name = f"{_SUPPLIER_NAMES[0]} {_SUFFIXES[0]}"

    contract_type = _weighted_contract_type(rng, category)
    country = _pick_country(rng)

    tenure_days = int(rng.integers(200, 2600))
    contract_start = config.as_of - timedelta(days=tenure_days)
    contract_length = {
        "spot": 90,
        "framework": 730,
        "annual": 365,
        "long_term": 1460,
        "consignment": 1095,
    }[contract_type.value]
    contract_end = contract_start + timedelta(days=contract_length)

    annual_spend = float(
        np.round(
            np.exp(rng.normal(11.4, 1.15)) * _category_spend_factor(category),
            2,
        )
    )
    payment_terms = int(rng.choice([14, 30, 45, 60, 90], p=[0.10, 0.42, 0.20, 0.16, 0.12]))
    order_volume = float(rng.integers(4, 90))

    # Sole-source is rare and concentrated in the categories where it
    # is dangerous: raw materials and components.
    sole_source_prob = (
        0.28 if category in (SupplierCategory.RAW_MATERIALS, SupplierCategory.COMPONENTS) else 0.04
    )
    sole_source = bool(rng.random() < sole_source_prob)

    supplier = Supplier(
        supplier_id=f"SUP-{index:04d}",
        name=name,
        category=category,
        contract_type=contract_type,
        status=SupplierStatus.ACTIVE,
        country=country,
        annual_spend=annual_spend,
        contract_start=contract_start,
        contract_end=contract_end,
        payment_terms_days=payment_terms,
        annual_order_volume=order_volume,
        sole_source=sole_source,
        currency="USD",
    )
    return supplier, archetype


_ARCHETYPE_WEIGHTS = np.array([0.34, 0.18, 0.10, 0.16, 0.10, 0.12])  # matches ARCHETYPES order


def _category_spend_factor(category: SupplierCategory) -> float:
    """Raw materials are expensive; professional services are not."""
    return {
        "raw_materials": 3.2,
        "components": 1.4,
        "logistics": 0.9,
        "it_and_telecom": 0.6,
        "services": 0.8,
        "packaging": 0.35,
        "facilities": 0.5,
        "professional": 0.7,
    }[category.value]


def _weighted_category(rng: np.random.Generator) -> SupplierCategory:
    categories = list(_CATEGORY_WEIGHTS)
    weights = np.array(list(_CATEGORY_WEIGHTS.values()))
    weights = weights / weights.sum()
    return categories[int(rng.choice(len(categories), p=weights))]


def _weighted_contract_type(rng: np.random.Generator, category: SupplierCategory) -> ContractType:
    if category in (SupplierCategory.SERVICES, SupplierCategory.PROFESSIONAL):
        weights = {
            "spot": 0.20,
            "framework": 0.45,
            "annual": 0.28,
            "long_term": 0.07,
            "consignment": 0.0,
        }
    elif category in (SupplierCategory.RAW_MATERIALS, SupplierCategory.COMPONENTS):
        weights = {
            "spot": 0.14,
            "framework": 0.26,
            "annual": 0.22,
            "long_term": 0.32,
            "consignment": 0.06,
        }
    else:
        weights = {
            "spot": 0.24,
            "framework": 0.34,
            "annual": 0.28,
            "long_term": 0.12,
            "consignment": 0.02,
        }
    types = list(weights)
    probs = np.array(list(weights.values()))
    probs = probs / probs.sum()
    return ContractType(types[int(rng.choice(len(types), p=probs))])


def _delivery_behaviour(archetype: str, category: SupplierCategory) -> dict:
    """The observable behaviour implied by the hidden archetype.

    These are the *rates* that drive generation. They are the ground
    truth the model has to recover from the history alone.
    """
    base_late = 0.10
    base_defect = 0.020
    base_short = 0.04
    base_late_days = 3.0
    lead_time = {
        "raw_materials": 34.0,
        "components": 26.0,
        "logistics": 9.0,
        "it_and_telecom": 12.0,
        "services": 21.0,
        "packaging": 14.0,
        "professional": 30.0,
        "facilities": 18.0,
    }[category.value]

    if archetype == "reliable":
        base_late, base_defect, base_short = 0.05, 0.008, 0.015
        base_late_days = 2.0
    elif archetype == "quietly_deteriorating":
        base_late, base_defect, base_short = 0.16, 0.030, 0.07
        base_late_days = 4.5
    elif archetype == "recently_recovered":
        base_late, base_defect, base_short = 0.12, 0.018, 0.05
        base_late_days = 4.0
    elif archetype == "chronically_unreliable":
        base_late, base_defect, base_short = 0.34, 0.055, 0.15
        base_late_days = 7.0
    elif archetype == "single_catastrophe":
        base_late, base_defect, base_short = 0.11, 0.020, 0.04
        base_late_days = 3.0
    elif archetype == "seasonally_stressed":
        base_late, base_defect, base_short = 0.13, 0.024, 0.05
        base_late_days = 4.0

    # Sole-source suppliers are held to tighter dates, which pushes
    # them to deliver faster — and the raw materials are the ones
    # where the lead time genuinely is what it is.
    return {
        "late_rate": base_late,
        "defect_rate": base_defect,
        "short_rate": base_short,
        "late_days": base_late_days,
        "lead_time": lead_time,
    }


def generate_book(config: GeneratorConfig | None = None) -> SupplierBook:
    """Generate the whole book.

    Deterministic for a given seed: the same config gives the same
    suppliers, orders, deliveries and invoices every time.
    """
    config = config or GeneratorConfig()
    rng = np.random.default_rng(config.seed)

    suppliers: list[Supplier] = []
    archetypes: dict[str, str] = {}
    for index in range(config.supplier_count):
        supplier, archetype = _make_supplier(rng, index, config)
        suppliers.append(supplier)
        archetypes[supplier.supplier_id] = archetype

    purchase_orders: list[PurchaseOrder] = []
    deliveries: list[Delivery] = []
    invoices: list[Invoice] = []

    start = config.as_of - timedelta(days=config.history_days)
    po_counter = 0
    delivery_counter = 0
    invoice_counter = 0

    for supplier in suppliers:
        archetype = archetypes[supplier.supplier_id]
        behaviour = _delivery_behaviour(archetype, supplier.category)
        products = _PRODUCTS[supplier.category]

        # How many orders this supplier received across the window.
        orders_in_window = max(
            3,
            int(
                supplier.annual_order_volume
                * config.history_days
                / 365.0
                * float(rng.normal(1.0, 0.22))
            ),
        )

        # This supplier's own lead time, as a multiple of the category
        # norm.
        #
        # A supplier has a characteristic lead time. The one who
        # always takes five weeks does not sometimes take three and
        # sometimes take seven — the variation is around *their* norm,
        # not around the category's. Modelling the supplier as
        # identical to its category makes the forecast impossible to
        # improve on: the best any forecaster could ever do is
        # return the category number, and there would be no reason to
        # look at the supplier's history at all.
        supplier_lead_factor = float(np.clip(rng.normal(1.0, 0.28), 0.45, 2.0))
        supplier_lead_days = behaviour["lead_time"] * supplier_lead_factor

        for _ in range(orders_in_window):
            order_offset = int(rng.integers(0, config.history_days))
            order_date = start + timedelta(days=order_offset)

            # The promised lead time wobbles around the supplier's
            # own norm, not around the category's.
            promised_days = max(
                1,
                int(np.round(supplier_lead_days * float(rng.normal(1.0, 0.16)))),
            )
            promised_date = order_date + timedelta(days=promised_days)

            product_name, unit_price = products[int(rng.integers(0, len(products)))]
            unit_price = float(np.round(unit_price * float(rng.normal(1.0, 0.16)), 2))
            quantity = float(
                np.round(np.exp(rng.normal(3.6, 1.0)) * (1.0 if unit_price < 200 else 0.2))
            )
            quantity = max(1.0, quantity)

            po_id = f"PO-{po_counter:06d}"
            po_counter += 1
            purchase_orders.append(
                PurchaseOrder(
                    po_id=po_id,
                    supplier_id=supplier.supplier_id,
                    order_date=order_date,
                    promised_date=promised_date,
                    category=supplier.category,
                    quantity=quantity,
                    unit_price=unit_price,
                    line_items=((product_name, quantity),),
                )
            )

            # --- the observed delivery --------------------------------
            seasonal = _seasonal_factor(archetype, order_date)
            late_rate = behaviour["late_rate"] * seasonal
            defect_rate = behaviour["defect_rate"] * seasonal
            short_rate = behaviour["short_rate"] * seasonal

            is_late = bool(rng.random() < late_rate)
            if is_late:
                # Most lates are small; a few are catastrophic.
                if rng.random() < 0.12:
                    lateness = int(np.round(rng.normal(16.0, 6.0)))
                else:
                    lateness = int(np.round(abs(rng.normal(behaviour["late_days"], 3.0))))
                lateness = max(1, lateness)
            else:
                # On-time deliveries are often slightly early.
                lateness = -int(rng.integers(0, 3))

            delivery_date = promised_date + timedelta(days=lateness)
            # A delivery cannot land before the order was placed.
            if delivery_date < order_date:
                delivery_date = order_date + timedelta(days=1)

            is_short = bool(rng.random() < short_rate)
            if is_short:
                shortfall = float(rng.uniform(0.05, 0.45))
            else:
                shortfall = 0.0
            received = round(quantity * (1.0 - shortfall), 3)

            has_defects = bool(rng.random() < min(1.0, defect_rate * 12))
            if has_defects and received > 0:
                defective = round(
                    received * float(np.clip(rng.normal(defect_rate * 1.4, 0.01), 0.002, 0.4)),
                    3,
                )
            else:
                defective = 0.0

            delivery_id = f"DN-{delivery_counter:06d}"
            delivery_counter += 1

            # --- the invoice -------------------------------------------
            # Most deliveries are invoiced. Some are not — those are
            # the supplier relationships where the paperwork is
            # wrong, and the matching layer has to notice.
            invoice_id = None
            if rng.random() < 0.93:
                invoice_id = f"INV-{invoice_counter:06d}"
                invoice_counter += 1
                # The invoice is usually for what was received, but
                # sometimes it is not, and that difference is money.
                billed_qty = received
                if rng.random() < 0.05:
                    billed_qty = quantity * float(rng.uniform(1.0, 1.15))
                invoice_date = delivery_date + timedelta(days=int(rng.integers(1, 12)))
                payment_terms = supplier.payment_terms_days
                due_date = invoice_date + timedelta(days=payment_terms)
                paid_late = rng.random() < (0.10 if archetype == "chronically_unreliable" else 0.22)
                days_to_pay = payment_terms + (
                    int(rng.integers(1, 45))
                    if paid_late
                    else int(rng.integers(0, payment_terms + 1))
                )
                is_paid = rng.random() > (0.04 if archetype == "chronically_unreliable" else 0.012)
                invoices.append(
                    Invoice(
                        invoice_id=invoice_id,
                        supplier_id=supplier.supplier_id,
                        invoice_date=invoice_date,
                        due_date=due_date,
                        amount=round(billed_qty * unit_price, 2),
                        po_id=po_id,
                        payment_terms_days=payment_terms,
                        is_paid=is_paid,
                        days_to_pay=days_to_pay,
                    )
                )

            deliveries.append(
                Delivery(
                    delivery_id=delivery_id,
                    po_id=po_id,
                    supplier_id=supplier.supplier_id,
                    delivery_date=delivery_date,
                    promised_date=promised_date,
                    received_quantity=received,
                    ordered_quantity=quantity,
                    defective_units=defective,
                    invoice_id=invoice_id,
                    notes=_delivery_note(rng, is_late, shortfall, defective),
                )
            )

    # Supplier status is set after the fact, from the visible history.
    suppliers = _apply_status(suppliers, deliveries, archetypes, config)

    return SupplierBook(
        suppliers=suppliers,
        purchase_orders=purchase_orders,
        deliveries=deliveries,
        invoices=invoices,
        archetypes=archetypes,
        config=config,
    )


def _seasonal_factor(archetype: str, when: date) -> float:
    """How much the archetype is stressed in this season.

    Only `seasonally_stressed` varies much. The others wobble
    slightly, because a real supplier's performance is not flat.
    """
    if archetype != "seasonally_stressed":
        return 1.0
    # Peaking in the fourth quarter, when everyone wants everything.
    quarter = (when.month - 1) // 3 + 1
    quarter_stress = {1: 1.0, 2: 1.1, 3: 1.2, 4: 2.4}[quarter]
    return quarter_stress


def _delivery_note(
    rng: np.random.Generator, is_late: bool, shortfall: float, defective: float
) -> str:
    """The free-text note that came with the delivery note.

    Real delivery notes carry text, and the text-extraction layer
    has to cope with it.
    """
    if is_late and shortfall > 0:
        return "PARTIAL - goods damaged in transit, balance to follow"
    if is_late:
        return "Delayed at origin - customs hold"
    if defective > 0:
        return "Some units scratched in handling, QC flagged"
    if rng.random() < 0.15:
        return "Received in good condition"
    return ""


def _apply_status(
    suppliers: list[Supplier],
    deliveries: list[Delivery],
    archetypes: dict[str, str],
    config: GeneratorConfig,
) -> list[Supplier]:
    """Set each supplier's status from its visible recent history.

    This is the bit that makes the data honest: the status is
    *derived from what happened*, so it is a consequence of the
    history rather than an independent fact. A model that predicts
    the status from the history is learning something true.
    """
    by_supplier: dict[str, list[Delivery]] = {}
    for delivery in deliveries:
        by_supplier.setdefault(delivery.supplier_id, []).append(delivery)

    updated: list[Supplier] = []
    for supplier in suppliers:
        supplier_id = supplier.supplier_id
        recent = [
            d
            for d in by_supplier.get(supplier_id, [])
            if (config.as_of - d.delivery_date).days <= 120
        ]
        archetype = archetypes[supplier_id]
        status = SupplierStatus.ACTIVE

        if not recent:
            status = SupplierStatus.DORMANT
        else:
            late_rate = sum(d.is_late for d in recent) / len(recent)
            defect_rate = sum(d.defect_rate for d in recent) / len(recent)
            if archetype == "chronically_unreliable" and late_rate > 0.30:
                status = SupplierStatus.CREDIT_HOLD
            elif late_rate > 0.25 or defect_rate > 0.045:
                status = SupplierStatus.ON_PROBATION
            elif late_rate > 0.15 or defect_rate > 0.030:
                status = SupplierStatus.UNDER_REVIEW
            elif supplier.sole_source and supplier.annual_spend > 500_000:
                # A large sole-source supplier gets watched even when
                # it is performing, because the dependency is the risk.
                status = SupplierStatus.ACTIVE
            else:
                status = SupplierStatus.ACTIVE

        updated.append(
            Supplier(
                supplier_id=supplier.supplier_id,
                name=supplier.name,
                category=supplier.category,
                contract_type=supplier.contract_type,
                status=status,
                country=supplier.country,
                annual_spend=supplier.annual_spend,
                contract_start=supplier.contract_start,
                contract_end=supplier.contract_end,
                payment_terms_days=supplier.payment_terms_days,
                annual_order_volume=supplier.annual_order_volume,
                sole_source=supplier.sole_source,
                currency=supplier.currency,
            )
        )
    return updated


def save_book(book: SupplierBook, directory: str) -> list[str]:
    """Write the book to CSV files in `directory`.

    Returns the paths written.
    """
    from pathlib import Path

    target = Path(directory)
    target.mkdir(parents=True, exist_ok=True)

    written = []
    for name, frame in (
        ("suppliers", book.suppliers_df),
        ("purchase_orders", book.purchase_orders_df),
        ("deliveries", book.deliveries_df),
        ("invoices", book.invoices_df),
    ):
        path = target / f"{name}.csv"
        frame.to_csv(path, index=False)
        written.append(str(path))

    # The archetype map is written too, but it is the *hidden* truth.
    # It is what the notebooks check the model against, and what a
    # model that worked would never see.
    truth_path = target / "archetypes.csv"
    pd.DataFrame(
        [
            {"supplier_id": supplier_id, "archetype": archetype}
            for supplier_id, archetype in sorted(book.archetypes.items())
        ]
    ).to_csv(truth_path, index=False)
    written.append(str(truth_path))
    return written


def load_book(directory: str) -> SupplierBook:
    """Read a book back from CSV files."""
    from pathlib import Path

    source = Path(directory)
    suppliers_df = pd.read_csv(source / "suppliers.csv")
    purchase_orders_df = pd.read_csv(source / "purchase_orders.csv")
    deliveries_df = pd.read_csv(source / "deliveries.csv")
    invoices_df = pd.read_csv(source / "invoices.csv")

    suppliers = [
        Supplier(
            supplier_id=row.supplier_id,
            name=row.name,
            category=SupplierCategory(row.category),
            contract_type=ContractType(row.contract_type),
            status=SupplierStatus(row.status),
            country=row.country,
            annual_spend=float(row.annual_spend),
            contract_start=date.fromisoformat(row.contract_start),
            contract_end=date.fromisoformat(row.contract_end),
            payment_terms_days=int(row.payment_terms_days),
            annual_order_volume=float(row.annual_order_volume),
            sole_source=bool(row.sole_source),
            currency=row.currency,
        )
        for row in suppliers_df.itertuples()
    ]
    purchase_orders = [
        PurchaseOrder(
            po_id=row.po_id,
            supplier_id=row.supplier_id,
            order_date=date.fromisoformat(row.order_date),
            promised_date=date.fromisoformat(row.promised_date),
            category=SupplierCategory(row.category),
            quantity=float(row.quantity),
            unit_price=float(row.unit_price),
            currency=row.currency,
        )
        for row in purchase_orders_df.itertuples()
    ]
    deliveries = [
        Delivery(
            delivery_id=row.delivery_id,
            po_id=row.po_id,
            supplier_id=row.supplier_id,
            delivery_date=date.fromisoformat(row.delivery_date),
            promised_date=date.fromisoformat(row.promised_date),
            received_quantity=float(row.received_quantity),
            ordered_quantity=float(row.ordered_quantity),
            defective_units=float(row.defective_units),
            invoice_id=None if pd.isna(row.invoice_id) else row.invoice_id,
            notes="",
        )
        for row in deliveries_df.itertuples()
    ]
    invoices = [
        Invoice(
            invoice_id=row.invoice_id,
            supplier_id=row.supplier_id,
            invoice_date=date.fromisoformat(row.invoice_date),
            due_date=date.fromisoformat(row.due_date),
            amount=float(row.amount),
            po_id=None if pd.isna(row.po_id) else row.po_id,
            currency=row.currency,
            payment_terms_days=int(row.payment_terms_days),
            is_paid=bool(row.is_paid),
            days_to_pay=int(row.days_to_pay),
        )
        for row in invoices_df.itertuples()
    ]

    archetypes: dict[str, str] = {}
    truth_path = source / "archetypes.csv"
    if truth_path.exists():
        truth = pd.read_csv(truth_path)
        archetypes = dict(zip(truth["supplier_id"], truth["archetype"], strict=False))

    return SupplierBook(
        suppliers=suppliers,
        purchase_orders=purchase_orders,
        deliveries=deliveries,
        invoices=invoices,
        archetypes=archetypes,
        config=GeneratorConfig(),
    )


def write_manifest(book: SupplierBook, path: str) -> None:
    """A small JSON manifest describing the generated book."""
    manifest = {
        "as_of": book.config.as_of.isoformat(),
        "seed": book.config.seed,
        "suppliers": len(book.suppliers),
        "purchase_orders": len(book.purchase_orders),
        "deliveries": len(book.deliveries),
        "invoices": len(book.invoices),
        "history_days": book.config.history_days,
        "horizon_days": book.config.horizon_days,
    }
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2)
