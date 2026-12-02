#!/usr/bin/env python3
"""The demo.

A book of presentations, and the report on them. The README quotes this
output word for word.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from dlc import (  # noqa: E402
    Book,
    Credit,
    DocumentKind,
    Policy,
    Presentation,
    PresentedDocument,
    assess,
    render_report,
)


def build_book() -> Book:
    """The book the demo reports on."""
    policy = Policy(
        financing_rate=0.08,
        discrepancy_fee=750.0,
        waiver_fee=400.0,
        waiver_delay_days=5,
        payment_days=90,
        critical_value=400_000.0,
        high_value=150_000.0,
        medium_value=40_000.0,
        as_at=date(2025, 12, 1),
    )

    presentations = (
        # Clean. Everything the credit calls for is in the folder and
        # everything says what the credit says.
        Presentation(
            credit=Credit(
                credit_number="LC-2025-0417",
                amount=180_000.0,
                expiry=date(2026, 1, 30),
                latest_shipment=date(2025, 12, 15),
                required_documents=(
                    DocumentKind.INVOICE,
                    DocumentKind.BILL_OF_LADING,
                    DocumentKind.CERTIFICATE_OF_ORIGIN,
                ),
                required_wording={
                    DocumentKind.CERTIFICATE_OF_ORIGIN: "Made in Vietnam",
                },
                required_port="Haiphong",
                goods_description="Cotton garments",
            ),
            documents=(
                PresentedDocument(
                    kind=DocumentKind.INVOICE,
                    dated_on=date(2025, 12, 18),
                    amount=180_000.0,
                ),
                PresentedDocument(
                    kind=DocumentKind.BILL_OF_LADING,
                    dated_on=date(2025, 12, 12),
                    port="Haiphong",
                ),
                PresentedDocument(
                    kind=DocumentKind.CERTIFICATE_OF_ORIGIN,
                    dated_on=date(2025, 12, 13),
                    wording="Made in Vietnam",
                ),
            ),
            presented_on=date(2025, 12, 22),
            shipped_on=date(2025, 12, 12),
        ),
        # A large credit with a missing document. The largest thing on
        # the book, and the waiver is worth asking for because the
        # money is worth more than the fee.
        Presentation(
            credit=Credit(
                credit_number="LC-2025-0451",
                amount=875_000.0,
                expiry=date(2026, 4, 30),
                latest_shipment=date(2026, 2, 15),
                required_documents=(
                    DocumentKind.INVOICE,
                    DocumentKind.BILL_OF_LADING,
                    DocumentKind.CERTIFICATE_OF_ORIGIN,
                    DocumentKind.INSURANCE_POLICY,
                ),
                required_wording={
                    DocumentKind.CERTIFICATE_OF_ORIGIN: "Made in Vietnam",
                },
                required_port="Haiphong",
                goods_description="Industrial machinery",
            ),
            documents=(
                PresentedDocument(
                    kind=DocumentKind.INVOICE,
                    dated_on=date(2026, 3, 2),
                    amount=875_000.0,
                ),
                PresentedDocument(
                    kind=DocumentKind.BILL_OF_LADING,
                    dated_on=date(2026, 2, 10),
                    port="Haiphong",
                ),
                PresentedDocument(
                    kind=DocumentKind.CERTIFICATE_OF_ORIGIN,
                    dated_on=date(2026, 2, 12),
                    wording="Made in Vietnam",
                ),
            ),
            presented_on=date(2026, 3, 4),
            shipped_on=date(2026, 2, 10),
        ),
        # The certificate of origin is missing. Waivable, and worth
        # getting waived because the money is worth more than the fee.
        Presentation(
            credit=Credit(
                credit_number="LC-2025-0388",
                amount=320_000.0,
                expiry=date(2026, 2, 15),
                latest_shipment=date(2025, 12, 10),
                required_documents=(
                    DocumentKind.INVOICE,
                    DocumentKind.BILL_OF_LADING,
                    DocumentKind.CERTIFICATE_OF_ORIGIN,
                ),
                required_wording={
                    DocumentKind.CERTIFICATE_OF_ORIGIN: "Made in Vietnam",
                },
                required_port="Haiphong",
                goods_description="Footwear",
            ),
            documents=(
                PresentedDocument(
                    kind=DocumentKind.INVOICE,
                    dated_on=date(2025, 12, 20),
                    amount=320_000.0,
                ),
                PresentedDocument(
                    kind=DocumentKind.BILL_OF_LADING,
                    dated_on=date(2025, 12, 9),
                    port="Haiphong",
                ),
            ),
            presented_on=date(2025, 12, 24),
            shipped_on=date(2025, 12, 9),
        ),
        # The bill of lading names the wrong port and the certificate
        # of origin carries the wrong wording. Two discrepancies, both
        # waivable, and the credit has plenty of time left.
        Presentation(
            credit=Credit(
                credit_number="LC-2025-0298",
                amount=95_000.0,
                expiry=date(2026, 3, 10),
                latest_shipment=date(2025, 12, 20),
                required_documents=(
                    DocumentKind.INVOICE,
                    DocumentKind.BILL_OF_LADING,
                    DocumentKind.CERTIFICATE_OF_ORIGIN,
                ),
                required_wording={
                    DocumentKind.CERTIFICATE_OF_ORIGIN: "Made in Vietnam",
                },
                required_port="Haiphong",
                goods_description="Furniture fittings",
            ),
            documents=(
                PresentedDocument(
                    kind=DocumentKind.INVOICE,
                    dated_on=date(2025, 12, 30),
                    amount=95_000.0,
                ),
                PresentedDocument(
                    kind=DocumentKind.BILL_OF_LADING,
                    dated_on=date(2025, 12, 19),
                    port="Cat Lai",
                ),
                PresentedDocument(
                    kind=DocumentKind.CERTIFICATE_OF_ORIGIN,
                    dated_on=date(2025, 12, 21),
                    wording="Made in Cambodia",
                ),
            ),
            presented_on=date(2026, 1, 5),
            shipped_on=date(2025, 12, 19),
        ),
        # The credit expired a fortnight before the papers were handed
        # in. There is nothing to waive this against.
        Presentation(
            credit=Credit(
                credit_number="LC-2025-0472",
                amount=265_000.0,
                expiry=date(2025, 11, 30),
                latest_shipment=date(2025, 11, 20),
                required_documents=(
                    DocumentKind.INVOICE,
                    DocumentKind.BILL_OF_LADING,
                ),
                required_wording={},
                required_port="Haiphong",
                goods_description="Steel fasteners",
            ),
            documents=(
                PresentedDocument(
                    kind=DocumentKind.INVOICE,
                    dated_on=date(2025, 11, 28),
                    amount=265_000.0,
                ),
                PresentedDocument(
                    kind=DocumentKind.BILL_OF_LADING,
                    dated_on=date(2025, 11, 19),
                    port="Haiphong",
                ),
            ),
            presented_on=date(2025, 12, 14),
            shipped_on=date(2025, 11, 19),
        ),
        # The goods shipped a month after the credit's last date, which
        # is outside the window a late shipment can be waived in.
        Presentation(
            credit=Credit(
                credit_number="LC-2025-0558",
                amount=58_000.0,
                expiry=date(2026, 1, 20),
                latest_shipment=date(2025, 11, 25),
                required_documents=(
                    DocumentKind.INVOICE,
                    DocumentKind.BILL_OF_LADING,
                ),
                required_wording={},
                required_port="Haiphong",
                goods_description="Hand tools",
            ),
            documents=(
                PresentedDocument(
                    kind=DocumentKind.INVOICE,
                    dated_on=date(2025, 12, 26),
                    amount=58_000.0,
                ),
                PresentedDocument(
                    kind=DocumentKind.BILL_OF_LADING,
                    dated_on=date(2025, 12, 26),
                    port="Haiphong",
                ),
            ),
            presented_on=date(2025, 12, 29),
            shipped_on=date(2025, 12, 26),
        ),
        # A late shipment inside the window. Waivable, but the credit
        # expires so soon that there is no time to ask.
        Presentation(
            credit=Credit(
                credit_number="LC-2025-0513",
                amount=42_000.0,
                expiry=date(2025, 12, 31),
                latest_shipment=date(2025, 12, 1),
                required_documents=(
                    DocumentKind.INVOICE,
                    DocumentKind.BILL_OF_LADING,
                ),
                required_wording={},
                required_port="Haiphong",
                goods_description="Kitchenware",
            ),
            documents=(
                PresentedDocument(
                    kind=DocumentKind.INVOICE,
                    dated_on=date(2025, 12, 12),
                    amount=42_000.0,
                ),
                PresentedDocument(
                    kind=DocumentKind.BILL_OF_LADING,
                    dated_on=date(2025, 12, 12),
                    port="Haiphong",
                ),
            ),
            presented_on=date(2025, 12, 15),
            shipped_on=date(2025, 12, 12),
        ),
        # Small, and the invoice is wrong. Paying now costs less than
        # getting it waived: the waiver costs a fixed fee and a delay,
        # and on a credit this small the money saved by waiting is not
        # worth either.
        Presentation(
            credit=Credit(
                credit_number="LC-2025-0620",
                amount=12_000.0,
                expiry=date(2026, 2, 28),
                latest_shipment=date(2025, 12, 30),
                required_documents=(
                    DocumentKind.INVOICE,
                    DocumentKind.BILL_OF_LADING,
                ),
                required_wording={},
                required_port="Haiphong",
                goods_description="Tableware",
            ),
            documents=(
                PresentedDocument(
                    kind=DocumentKind.INVOICE,
                    dated_on=date(2026, 1, 8),
                    amount=14_500.0,
                ),
                PresentedDocument(
                    kind=DocumentKind.BILL_OF_LADING,
                    dated_on=date(2025, 12, 28),
                    port="Haiphong",
                ),
            ),
            presented_on=date(2026, 1, 10),
            shipped_on=date(2025, 12, 28),
        ),
        # Clean, and small.
        Presentation(
            credit=Credit(
                credit_number="LC-2025-0664",
                amount=15_000.0,
                expiry=date(2026, 4, 30),
                latest_shipment=date(2026, 2, 1),
                required_documents=(
                    DocumentKind.INVOICE,
                    DocumentKind.BILL_OF_LADING,
                ),
                required_wording={},
                required_port="Haiphong",
                goods_description="Bamboo mats",
            ),
            documents=(
                PresentedDocument(
                    kind=DocumentKind.INVOICE,
                    dated_on=date(2026, 2, 10),
                    amount=15_000.0,
                ),
                PresentedDocument(
                    kind=DocumentKind.BILL_OF_LADING,
                    dated_on=date(2026, 1, 28),
                    port="Haiphong",
                ),
            ),
            presented_on=date(2026, 2, 12),
            shipped_on=date(2026, 1, 28),
        ),
    )

    return Book(presentations=presentations, policy=policy)


def main() -> int:
    """Print the report."""
    book = build_book()
    assessments = assess(book)
    print(render_report(assessments, book.policy))
    return 0


if __name__ == "__main__":
    sys.exit(main())
