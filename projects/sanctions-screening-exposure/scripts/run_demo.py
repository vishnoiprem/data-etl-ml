#!/usr/bin/env python3
"""The demo.

A book of shipments, the restricted lists they are screened against,
and the report on them. The README quotes this output word for word.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from scr import (  # noqa: E402
    Book,
    ListKind,
    ListedParty,
    Party,
    PartyOnShipment,
    Policy,
    Shipment,
    assess,
    render_report,
)


def build_book() -> Book:
    """The book the demo reports on."""
    policy = Policy(
        penalty_rate=0.50,
        clearance_cost_rate=0.03,
        goods_loss_rate=0.85,
        review_cost_rate=0.05,
        critical_value=400_000.0,
        high_value=150_000.0,
        medium_value=40_000.0,
        as_at=date(2025, 12, 1),
    )

    listed = (
        ListedParty(
            name="Volkov Industrial Group",
            list_kind=ListKind.SANCTIONED,
            registration="RU-774512",
            country="RU",
            listed_on=date(2023, 3, 14),
            note="military-industrial supplier",
        ),
        ListedParty(
            name="Sirius Metals Trading",
            list_kind=ListKind.SANCTIONED,
            registration="IR-330981",
            country="IR",
            listed_on=date(2024, 8, 2),
        ),
        ListedParty(
            name="Eastgate Logistics",
            list_kind=ListKind.WATCHLIST,
            registration="SG-901144",
            country="SG",
            listed_on=date(2025, 1, 19),
        ),
        ListedParty(
            name="Petrolina State Oil",
            list_kind=ListKind.STATE_OWNED,
            registration="IR-220455",
            country="IR",
            listed_on=date(2022, 11, 30),
        ),
        ListedParty(
            name="Northwind Shipping",
            list_kind=ListKind.WATCHLIST,
            registration="MT-554820",
            country="MT",
            listed_on=date(2025, 6, 8),
        ),
    )

    shipments = (
        # The supplier is a listed party, matched on its registration
        # number. The worst shipment in the book.
        Shipment(
            shipment_number="SH-2025-0411",
            supplier=PartyOnShipment(
                name="Volkov Industrial",
                role=Party.SUPPLIER,
                country="RU",
                registration="RU-774512",
            ),
            consignee=PartyOnShipment(
                name="Harbour Textiles Ltd",
                role=Party.CONSIGNEE,
                country="GB",
                registration="GB-441902",
            ),
            carrier=PartyOnShipment(
                name="Meridian Freight",
                role=Party.CARRIER,
                country="NL",
                registration="NL-220188",
            ),
            value=850_000.0,
            shipping_on=date(2025, 12, 15),
        ),
        # The end user is a listed party. The goods go to them.
        Shipment(
            shipment_number="SH-2025-0388",
            supplier=PartyOnShipment(
                name="Kadence Textiles",
                role=Party.SUPPLIER,
                country="PT",
                registration="PT-118042",
            ),
            consignee=PartyOnShipment(
                name="Rivermill Apparel",
                role=Party.CONSIGNEE,
                country="GB",
                registration="GB-993021",
            ),
            end_user=PartyOnShipment(
                name="Sirius Metals Trading",
                role=Party.END_USER,
                country="IR",
                registration="IR-330981",
            ),
            value=420_000.0,
            shipping_on=date(2025, 12, 20),
        ),
        # A state-owned party: not barred, but the ownership has to be
        # checked. Its name is on no list at all.
        Shipment(
            shipment_number="SH-2025-0455",
            supplier=PartyOnShipment(
                name="Caspian Petrochem",
                role=Party.SUPPLIER,
                country="AZ",
                registration="AZ-330127",
                state_owned=True,
            ),
            consignee=PartyOnShipment(
                name="Bramble Chemicals Ltd",
                role=Party.CONSIGNEE,
                country="GB",
                registration="GB-778810",
            ),
            value=310_000.0,
            shipping_on=date(2025, 12, 18),
        ),
        # The bank is on the watchlist. The goods are not.
        Shipment(
            shipment_number="SH-2025-0402",
            supplier=PartyOnShipment(
                name="Thornbury Weaving",
                role=Party.SUPPLIER,
                country="PT",
                registration="PT-556210",
            ),
            consignee=PartyOnShipment(
                name="Quayside Trading",
                role=Party.CONSIGNEE,
                country="GB",
                registration="GB-331095",
            ),
            bank=PartyOnShipment(
                name="Eastgate Logistics",
                role=Party.BANK,
                country="SG",
                registration="SG-901144",
            ),
            value=180_000.0,
            shipping_on=date(2025, 12, 22),
        ),
        # A name that resembles a listed name but does not match it.
        Shipment(
            shipment_number="SH-2025-0501",
            supplier=PartyOnShipment(
                name="Northwind Shipping Agency",
                role=Party.SUPPLIER,
                country="MT",
                registration="MT-900411",
            ),
            consignee=PartyOnShipment(
                name="Marchmont Retail",
                role=Party.CONSIGNEE,
                country="GB",
                registration="GB-662301",
            ),
            value=95_000.0,
            shipping_on=date(2025, 12, 28),
        ),
        # Clean.
        Shipment(
            shipment_number="SH-2025-0367",
            supplier=PartyOnShipment(
                name="Verdant Fibre Co",
                role=Party.SUPPLIER,
                country="ES",
                registration="ES-771902",
            ),
            consignee=PartyOnShipment(
                name="Halstead Manufacturing",
                role=Party.CONSIGNEE,
                country="GB",
                registration="GB-220145",
            ),
            value=240_000.0,
            shipping_on=date(2025, 12, 19),
        ),
        # A listed party, but the business is a different company with
        # a similar name and its own registration number.
        Shipment(
            shipment_number="SH-2025-0298",
            supplier=PartyOnShipment(
                name="Volkov Industrial Group",
                role=Party.SUPPLIER,
                country="CY",
                registration="CY-889021",
            ),
            consignee=PartyOnShipment(
                name="Elmwood Distribution",
                role=Party.CONSIGNEE,
                country="GB",
                registration="GB-550812",
            ),
            value=140_000.0,
            shipping_on=date(2025, 12, 14),
        ),
        # Clean, and small.
        Shipment(
            shipment_number="SH-2025-0540",
            supplier=PartyOnShipment(
                name="Brightloom Silks",
                role=Party.SUPPLIER,
                country="IN",
                registration="IN-440922",
            ),
            consignee=PartyOnShipment(
                name="Wexford House",
                role=Party.CONSIGNEE,
                country="IE",
                registration="IE-331027",
            ),
            value=22_000.0,
            shipping_on=date(2025, 12, 30),
        ),
        # A listed party on the consignee side, and nothing else.
        Shipment(
            shipment_number="SH-2025-0472",
            supplier=PartyOnShipment(
                name="Longreach Exports",
                role=Party.SUPPLIER,
                country="AU",
                registration="AU-661092",
            ),
            consignee=PartyOnShipment(
                name="Volkov Industrial Group",
                role=Party.CONSIGNEE,
                country="RU",
                registration="RU-774512",
            ),
            value=265_000.0,
            shipping_on=date(2025, 12, 17),
        ),
        # The carrier is listed. The goods and the buyer are not.
        Shipment(
            shipment_number="SH-2025-0513",
            supplier=PartyOnShipment(
                name="Saltmarsh Ceramics",
                role=Party.SUPPLIER,
                country="ES",
                registration="ES-990411",
            ),
            consignee=PartyOnShipment(
                name="Alderton Stores",
                role=Party.CONSIGNEE,
                country="GB",
                registration="GB-118203",
            ),
            carrier=PartyOnShipment(
                name="Northwind Shipping",
                role=Party.CARRIER,
                country="MT",
                registration="MT-554820",
            ),
            value=58_000.0,
            shipping_on=date(2025, 12, 26),
        ),
        # Clean.
        Shipment(
            shipment_number="SH-2025-0330",
            supplier=PartyOnShipment(
                name="Ashgrove Timber",
                role=Party.SUPPLIER,
                country="CA",
                registration="CA-770218",
            ),
            consignee=PartyOnShipment(
                name="Pellworth Joinery",
                role=Party.CONSIGNEE,
                country="GB",
                registration="GB-447013",
            ),
            value=73_000.0,
            shipping_on=date(2025, 12, 16),
        ),
        # A name close to a listed name, on a shipment too small to be
        # worth holding. The business would spend more on storing and
        # clearing the goods than the goods are worth, so it lets the
        # shipment go and has the paperwork checked instead. The goods
        # are still exposed: if the check says the party is the listed
        # one, the goods are taken.
        Shipment(
            shipment_number="SH-2025-0558",
            supplier=PartyOnShipment(
                name="Volkov Industrial",
                role=Party.SUPPLIER,
                country="RU",
                registration="RU-900113",
            ),
            consignee=PartyOnShipment(
                name="Thornbury Stores",
                role=Party.CONSIGNEE,
                country="GB",
                registration="GB-774210",
            ),
            value=1_800.0,
            shipping_on=date(2025, 12, 29),
        ),
    )

    return Book(shipments=shipments, listed_parties=listed, policy=policy)


def main() -> int:
    """Print the report."""
    book = build_book()
    assessments = assess(book)
    print(render_report(assessments, book.policy))
    return 0


if __name__ == "__main__":
    sys.exit(main())
