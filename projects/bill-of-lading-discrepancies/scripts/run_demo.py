#!/usr/bin/env python3
"""Run the tool over a book of shipments and print the report.

The demo is the tool's own output. It is what the README quotes, and
it is what the defects were found in: reading the output is how a
reader finds out that the tool is telling them something false.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from bld import (  # noqa: E402
    DocumentKind,
    FieldKind,
    Policy,
    Rules,
    Shipment,
    Value,
    assess,
    render_report,
)


def rules() -> Rules:
    """The rules the checking bank applies."""
    return Rules(
        quantity_tolerance_pct=5.0,
        weight_tolerance_pct=5.0,
        later_date_is_discrepancy=True,
        description_must_correspond=True,
        incoterm_must_be_named=True,
        examination_days=5,
        cure_days=7,
        critical_value=100_000.0,
        high_value=50_000.0,
        medium_value=10_000.0,
        amendment_cost=250.0,
    )


def policy(has_sailed: bool = False) -> Policy:
    """The business the bank is dealing with."""
    return Policy(
        as_at=date(2026, 4, 15),
        rules=rules(),
        shipment_has_sailed=has_sailed,
        cargo_value=185_000.0,
    )


def value(
    kind: DocumentKind,
    field: FieldKind,
    text: str,
) -> Value:
    """A fact on a document."""
    return Value(kind=kind, field=field, value=text)


def bill(
    *,
    description: str,
    quantity: str,
    packages: str,
    weight: str,
    date_of_shipment: str,
    parties: str,
    incoterm: str,
    port_of_loading: str,
    port_of_discharge: str,
    freight_terms: str,
) -> tuple[Value, ...]:
    """The master bill of lading."""
    return (
        value(DocumentKind.BILL_OF_LADING, FieldKind.DESCRIPTION, description),
        value(DocumentKind.BILL_OF_LADING, FieldKind.QUANTITY, quantity),
        value(DocumentKind.BILL_OF_LADING, FieldKind.PACKAGES, packages),
        value(DocumentKind.BILL_OF_LADING, FieldKind.WEIGHT, weight),
        value(DocumentKind.BILL_OF_LADING, FieldKind.DATE_OF_SHIPMENT, date_of_shipment),
        value(DocumentKind.BILL_OF_LADING, FieldKind.PARTIES, parties),
        value(DocumentKind.BILL_OF_LADING, FieldKind.INCOTERM, incoterm),
        value(DocumentKind.BILL_OF_LADING, FieldKind.PORT_OF_LOADING, port_of_loading),
        value(DocumentKind.BILL_OF_LADING, FieldKind.PORT_OF_DISCHARGE, port_of_discharge),
        value(DocumentKind.BILL_OF_LADING, FieldKind.FREIGHT_TERMS, freight_terms),
    )


def invoice(
    *,
    description: str,
    quantity: str,
    packages: str,
    weight: str,
    date_of_shipment: str,
    parties: str,
    incoterm: str,
    port_of_loading: str,
    port_of_discharge: str,
    freight_terms: str,
) -> tuple[Value, ...]:
    """The commercial invoice."""
    return (
        value(DocumentKind.COMMERCIAL_INVOICE, FieldKind.DESCRIPTION, description),
        value(DocumentKind.COMMERCIAL_INVOICE, FieldKind.QUANTITY, quantity),
        value(DocumentKind.COMMERCIAL_INVOICE, FieldKind.PACKAGES, packages),
        value(DocumentKind.COMMERCIAL_INVOICE, FieldKind.WEIGHT, weight),
        value(DocumentKind.COMMERCIAL_INVOICE, FieldKind.DATE_OF_SHIPMENT, date_of_shipment),
        value(DocumentKind.COMMERCIAL_INVOICE, FieldKind.PARTIES, parties),
        value(DocumentKind.COMMERCIAL_INVOICE, FieldKind.INCOTERM, incoterm),
        value(DocumentKind.COMMERCIAL_INVOICE, FieldKind.PORT_OF_LOADING, port_of_loading),
        value(DocumentKind.COMMERCIAL_INVOICE, FieldKind.PORT_OF_DISCHARGE, port_of_discharge),
        value(DocumentKind.COMMERCIAL_INVOICE, FieldKind.FREIGHT_TERMS, freight_terms),
    )


def packing(
    *,
    description: str,
    quantity: str,
    packages: str,
    weight: str,
) -> tuple[Value, ...]:
    """The packing list."""
    return (
        value(DocumentKind.PACKING_LIST, FieldKind.DESCRIPTION, description),
        value(DocumentKind.PACKING_LIST, FieldKind.QUANTITY, quantity),
        value(DocumentKind.PACKING_LIST, FieldKind.PACKAGES, packages),
        value(DocumentKind.PACKING_LIST, FieldKind.WEIGHT, weight),
    )


def shipments() -> tuple[Shipment, ...]:
    """The book of shipments."""
    return (
        # A clean shipment. Nothing to say about it.
        Shipment(
            reference="MAEU-7781204",
            master_bill=bill(
                description="10 pallets of cotton drill, 5000 metres",
                quantity="10 pallets",
                packages="10 pallets",
                weight="4800 kg",
                date_of_shipment="2026-04-02",
                parties="Avilx Textiles Ltd as seller to Meridian Apparel Inc as buyer",
                incoterm="FOB Shanghai",
                port_of_loading="Shanghai",
                port_of_discharge="Long Beach",
                freight_terms="freight collect",
            ),
            house_bill=(),
            invoice=invoice(
                description="10 pallets of cotton drill, 5000 metres",
                quantity="10 pallets",
                packages="10 pallets",
                weight="4800 kg",
                date_of_shipment="2026-04-02",
                parties="Avilx Textiles Ltd as seller to Meridian Apparel Inc as buyer",
                incoterm="FOB Shanghai",
                port_of_loading="Shanghai",
                port_of_discharge="Long Beach",
                freight_terms="freight collect",
            ),
            packing_list=packing(
                description="10 pallets of cotton drill, 5000 metres",
                quantity="10 pallets",
                packages="10 pallets",
                weight="4800 kg",
            ),
        ),
        # A shipment with the classic holds: a general description, a
        # package count that does not agree, a wrong consignee, and a
        # bill dated later than the invoice.
        Shipment(
            reference="OOLU-3341877",
            master_bill=bill(
                description="general cargo",
                quantity="400 bales",
                packages="400 bales",
                weight="18600 kg",
                date_of_shipment="2026-04-08",
                parties="Avilx Textiles Ltd as seller to Meridian Apparel Inc as buyer",
                incoterm="FOB Ningbo",
                port_of_loading="Ningbo",
                port_of_discharge="Long Beach",
                freight_terms="freight collect",
            ),
            house_bill=(),
            invoice=invoice(
                description="400 bales of woven polyester fabric, 32000 metres",
                quantity="400 bales",
                packages="380 bales",
                weight="18600 kg",
                date_of_shipment="2026-04-05",
                parties="Avilx Textiles Ltd as seller to Northgate Retail Inc as buyer",
                incoterm="FOB Ningbo",
                port_of_loading="Ningbo",
                port_of_discharge="Long Beach",
                freight_terms="freight collect",
            ),
            packing_list=packing(
                description="400 bales of woven polyester fabric, 32000 metres",
                quantity="400 bales",
                packages="380 bales",
                weight="18600 kg",
            ),
        ),
        # A shipment whose differences are all inside the rules: a
        # quantity three per cent over with a matching invoice, a
        # weight two per cent out, and a bill dated earlier.
        Shipment(
            reference="MSCU-2210495",
            master_bill=bill(
                description="500 cartons of stainless steel fittings",
                quantity="500 cartons",
                packages="500 cartons",
                weight="22400 kg",
                date_of_shipment="2026-03-28",
                parties="Avilx Textiles Ltd as seller to Meridian Apparel Inc as buyer",
                incoterm="CIF Felixstowe",
                port_of_loading="Singapore",
                port_of_discharge="Felixstowe",
                freight_terms="freight prepaid",
            ),
            house_bill=(),
            invoice=invoice(
                description="500 cartons of stainless steel fittings",
                quantity="515 cartons",
                packages="500 cartons",
                weight="22800 kg",
                date_of_shipment="2026-03-30",
                parties="Avilx Textiles Ltd as seller to Meridian Apparel Inc as buyer",
                incoterm="CIF Felixstowe",
                port_of_loading="Singapore",
                port_of_discharge="Felixstowe",
                freight_terms="freight prepaid",
            ),
            packing_list=packing(
                description="500 cartons of stainless steel fittings",
                quantity="515 cartons",
                packages="500 cartons",
                weight="22800 kg",
            ),
        ),
        # A shipment with a wrong Incoterm and a house bill that
        # disagrees with the master bill.
        Shipment(
            reference="TEMU-6640912",
            master_bill=bill(
                description="120 drums of epoxy resin",
                quantity="120 drums",
                packages="120 drums",
                weight="26400 kg",
                date_of_shipment="2026-04-01",
                parties="Avilx Textiles Ltd as seller to Meridian Apparel Inc as buyer",
                incoterm="FOB Busan",
                port_of_loading="Busan",
                port_of_discharge="Oakland",
                freight_terms="freight collect",
            ),
            house_bill=(
                value(DocumentKind.HOUSE_BILL, FieldKind.DESCRIPTION,
                      "120 drums of epoxy resin"),
                value(DocumentKind.HOUSE_BILL, FieldKind.QUANTITY, "120 drums"),
                value(DocumentKind.HOUSE_BILL, FieldKind.PACKAGES, "120 drums"),
                value(DocumentKind.HOUSE_BILL, FieldKind.WEIGHT, "26400 kg"),
                value(DocumentKind.HOUSE_BILL, FieldKind.DATE_OF_SHIPMENT,
                      "2026-04-03"),
                value(DocumentKind.HOUSE_BILL, FieldKind.PARTIES,
                      "Avilx Textiles Ltd as seller to Meridian Apparel Inc as buyer"),
                value(DocumentKind.HOUSE_BILL, FieldKind.INCOTERM, "FOB Busan"),
                value(DocumentKind.HOUSE_BILL, FieldKind.PORT_OF_LOADING, "Busan"),
                value(DocumentKind.HOUSE_BILL, FieldKind.PORT_OF_DISCHARGE,
                      "Oakland"),
                value(DocumentKind.HOUSE_BILL, FieldKind.FREIGHT_TERMS,
                      "freight collect"),
            ),
            invoice=invoice(
                description="120 drums of epoxy resin",
                quantity="120 drums",
                packages="120 drums",
                weight="26400 kg",
                date_of_shipment="2026-04-01",
                parties="Avilx Textiles Ltd as seller to Meridian Apparel Inc as buyer",
                incoterm="CIF Oakland",
                port_of_loading="Busan",
                port_of_discharge="Oakland",
                freight_terms="freight collect",
            ),
            packing_list=packing(
                description="120 drums of epoxy resin",
                quantity="120 drums",
                packages="120 drums",
                weight="26400 kg",
            ),
        ),
    )


def book_of_shipments() -> tuple[tuple[Shipment, bool], ...]:
    """The book, and whether each shipment has sailed.

    The last one has. A discrepancy on cargo that is already at sea
    cannot be put right before it lands, so the days to cure are
    counted from the arrival rather than from today.
    """
    everything = shipments()
    return tuple((shipment, False) for shipment in everything) + (
        (everything[3], True),
    )


def main() -> int:
    """Print the report for every shipment in the book."""
    for shipment, sailed in book_of_shipments():
        book = policy(has_sailed=sailed)
        assessments = assess(shipment, book)
        print(render_report(assessments, book, shipment, book.rules))
        print("=" * 72)
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
