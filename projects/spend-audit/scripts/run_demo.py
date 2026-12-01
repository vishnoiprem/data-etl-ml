"""The demo: a merchant's supplier invoices, and what went out.

A building supplies merchant. It buys from eleven suppliers and pays
them, mostly on a monthly run, and it has one person in finance who
checks the payments before they go.

The scenario has every case that matters:

- an invoice paid twice, once by card and once by bank transfer,
  where only the card payment can be reversed
- a second invoice paid twice, both by bank transfer, where the money
  has gone and cannot be got back
- an overpayment, where more went out than was invoiced
- a short payment, where less went out and the supplier is owed the
  balance
- a payment with no invoice behind it
- an invoice that was never paid
- a disputed invoice, which must not be chased
- an invoice too old to chase, which is written off rather than
  reported as unpaid
- three early payment offers, two of which are worth taking and one
  of which is not
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from audit import (  # noqa: E402
    AuditPolicy,
    Payment,
    PaymentMethod,
    Supplier,
    SupplierInvoice,
    audit,
    early_payment_opportunities,
    render_breaks,
    render_early_payment,
    render_findings,
    render_summary,
    render_unpaid,
)

AS_OF = date(2026, 11, 30)

POLICY = AuditPolicy(
    minimum_amount=50.0,
    write_off_days=180,
    duplicate_tolerance=0.01,
    duplicate_window_days=3,
    cost_of_cash=0.10,
)


def supplier(name: str, spend: float = 50_000.0, code: str = "") -> Supplier:
    return Supplier(name=name, annual_spend=spend, account_code=code)


def build_invoices() -> list[SupplierInvoice]:
    """What the suppliers have billed."""
    northgate = supplier("Northgate Timber", 180_000.0, "NT-4412")
    harbour = supplier("Harbour Metals", 95_000.0, "HM-0093")
    whitlock = supplier("Whitlock Fixings", 210_000.0, "WF-2201")
    elm = supplier("Elm Street Glass", 22_000.0, "EG-7745")
    redfern = supplier("Redfern Hardware", 340_000.0, "RH-1180")
    kestrel = supplier("Kestrel Freight", 46_000.0, "KF-3355")
    pelham = supplier("Pelham Textiles", 8_000.0, "PT-6620")
    corrigan = supplier("Corrigan Engineering", 120_000.0, "CE-8811")
    marchmont = supplier("Marchmont Contracts", 75_000.0, "MC-5502")
    dunmore = supplier("Dunmore Vets", 18_000.0, "DV-9904")
    bexley = supplier("Bexley Foundry", 4_000.0, "BF-1120")

    invoices: list[SupplierInvoice] = []

    # The plain cases: invoiced and paid the right amount.
    invoices.append(
        SupplierInvoice("SUP-2001", northgate, 4_250.00, AS_OF - timedelta(days=40), AS_OF - timedelta(days=10))
    )
    invoices.append(
        SupplierInvoice("SUP-2005", redfern, 7_300.00, AS_OF - timedelta(days=30), AS_OF - timedelta(days=0))
    )
    invoices.append(
        SupplierInvoice("SUP-2010", harbour, 1_180.50, AS_OF - timedelta(days=34), AS_OF - timedelta(days=4))
    )
    invoices.append(
        SupplierInvoice("SUP-2016", kestrel, 1_640.25, AS_OF - timedelta(days=31), AS_OF - timedelta(days=1))
    )

    # An invoice paid twice, once by card and once by bank transfer.
    # The card payment can be reversed and the transfer cannot, so the
    # finding is worth chasing.
    invoices.append(
        SupplierInvoice("SUP-2021", whitlock, 12_450.00, AS_OF - timedelta(days=29), AS_OF - timedelta(days=9))
    )

    # Another invoice paid twice, both by bank transfer. The money has
    # gone and there is nothing to reverse.
    invoices.append(
        SupplierInvoice("SUP-2022", corrigan, 6_800.00, AS_OF - timedelta(days=25), AS_OF - timedelta(days=5))
    )

    # An overpayment: more went out than was invoiced.
    invoices.append(
        SupplierInvoice("SUP-2023", elm, 640.75, AS_OF - timedelta(days=33), AS_OF - timedelta(days=3))
    )

    # A short payment: less went out than was invoiced.
    invoices.append(
        SupplierInvoice("SUP-2024", marchmont, 3_200.00, AS_OF - timedelta(days=26), AS_OF - timedelta(days=6))
    )

    # An invoice that was never paid.
    invoices.append(
        SupplierInvoice("SUP-2025", dunmore, 855.00, AS_OF - timedelta(days=20), AS_OF - timedelta(days=10))
    )

    # A disputed invoice, which the merchant is not going to pay and
    # which must not be reported as unpaid.
    invoices.append(
        SupplierInvoice(
            "SUP-2026",
            supplier("Marchmont Contracts", 75_000.0, "MC-5502"),
            1_450.00,
            AS_OF - timedelta(days=28),
            AS_OF - timedelta(days=8),
            disputed=True,
        )
    )

    # An invoice too old to chase. It has been written off and is not
    # money the merchant is going to do anything about.
    invoices.append(
        SupplierInvoice("SUP-1962", pelham, 4_600.00, AS_OF - timedelta(days=230), AS_OF - timedelta(days=200))
    )

    # A supplier the merchant has a big account with, invoiced twice
    # for the same amount a fortnight apart. That is not a duplicate,
    # it is two bills.
    invoices.append(
        SupplierInvoice("SUP-2030", redfern, 900.00, AS_OF - timedelta(days=30), AS_OF - timedelta(days=16))
    )
    invoices.append(
        SupplierInvoice("SUP-2031", redfern, 900.00, AS_OF - timedelta(days=16), AS_OF - timedelta(days=2))
    )

    # A small invoice, below the threshold worth chasing.
    invoices.append(
        SupplierInvoice("SUP-2035", bexley, 42.00, AS_OF - timedelta(days=18), AS_OF - timedelta(days=4))
    )

    # --- the early payment offers ------------------------------------
    # Four suppliers offer a discount for paying early. Three of the
    # offers are live and one is not.
    #
    # SUP-2040 and SUP-2041 are worth taking: 2% and 1.5% against
    # thirty days of the cash at 10% a year, which costs 0.82%.
    #
    # SUP-2042 is live and is not worth taking: 2% against ninety
    # days of the cash, which costs 2.47%. The window is longer, and
    # that is the whole difference.
    #
    # SUP-2043's offer is dead. The supplier offers 2% for paying
    # forty days early, but the invoice falls due in ten days, so the
    # last day to pay early was three weeks ago. The merchant cannot
    # take this discount, and the report does not tell it to.
    invoices.append(
        SupplierInvoice(
            "SUP-2040",
            northgate,
            8_400.00,
            AS_OF - timedelta(days=20),
            AS_OF + timedelta(days=40),
            early_payment_discount=0.02,
            early_payment_days=30,
        )
    )
    invoices.append(
        SupplierInvoice(
            "SUP-2041",
            redfern,
            12_250.00,
            AS_OF - timedelta(days=15),
            AS_OF + timedelta(days=75),
            early_payment_discount=0.015,
            early_payment_days=30,
        )
    )
    invoices.append(
        SupplierInvoice(
            "SUP-2042",
            corrigan,
            6_000.00,
            AS_OF - timedelta(days=10),
            AS_OF + timedelta(days=120),
            early_payment_discount=0.02,
            early_payment_days=90,
        )
    )
    invoices.append(
        SupplierInvoice(
            "SUP-2043",
            dunmore,
            4_150.00,
            AS_OF - timedelta(days=25),
            AS_OF + timedelta(days=10),
            early_payment_discount=0.02,
            early_payment_days=40,
        )
    )

    return invoices


def build_payments() -> list[Payment]:
    """What went out."""
    payments: list[Payment] = []

    northgate = supplier("Northgate Timber", 180_000.0, "NT-4412")
    harbour = supplier("Harbour Metals", 95_000.0, "HM-0093")
    whitlock = supplier("Whitlock Fixings", 210_000.0, "WF-2201")
    elm = supplier("Elm Street Glass", 22_000.0, "EG-7745")
    redfern = supplier("Redfern Hardware", 340_000.0, "RH-1180")
    kestrel = supplier("Kestrel Freight", 46_000.0, "KF-3355")
    marchmont = supplier("Marchmont Contracts", 75_000.0, "MC-5502")
    bexley = supplier("Bexley Foundry", 4_000.0, "BF-1120")
    dunmore = supplier("Dunmore Vets", 18_000.0, "DV-9904")

    # The plain cases, paid the right amount.
    payments.append(
        Payment("PMT-9001", northgate, 4_250.00, AS_OF - timedelta(days=8), invoice_number="SUP-2001")
    )
    payments.append(
        Payment("PMT-9002", redfern, 7_300.00, AS_OF - timedelta(days=14), invoice_number="SUP-2005")
    )
    payments.append(
        Payment("PMT-9003", harbour, 1_180.50, AS_OF - timedelta(days=2), invoice_number="SUP-2010")
    )
    payments.append(
        Payment("PMT-9004", kestrel, 1_640.25, AS_OF - timedelta(days=1), invoice_number="SUP-2016")
    )

    # The same invoice paid twice, on different days. The first was a
    # card payment, so it can be reversed.
    payments.append(
        Payment(
            "PMT-9005",
            whitlock,
            12_450.00,
            AS_OF - timedelta(days=7),
            method=PaymentMethod.CARD,
            invoice_number="SUP-2021",
            payment_run="RUN-NOV-A",
        )
    )
    payments.append(
        Payment(
            "PMT-9006",
            whitlock,
            12_450.00,
            AS_OF - timedelta(days=6),
            method=PaymentMethod.BANK_TRANSFER,
            invoice_number="SUP-2021",
            payment_run="RUN-NOV-B",
        )
    )

    # Another invoice paid twice, both by bank transfer.
    payments.append(
        Payment(
            "PMT-9007",
            supplier("Corrigan Engineering", 120_000.0, "CE-8811"),
            6_800.00,
            AS_OF - timedelta(days=4),
            method=PaymentMethod.BANK_TRANSFER,
            invoice_number="SUP-2022",
        )
    )
    payments.append(
        Payment(
            "PMT-9008",
            supplier("Corrigan Engineering", 120_000.0, "CE-8811"),
            6_800.00,
            AS_OF - timedelta(days=3),
            method=PaymentMethod.BANK_TRANSFER,
            invoice_number="SUP-2022",
        )
    )

    # An overpayment: 700 paid against an invoice for 640.75.
    payments.append(
        Payment("PMT-9009", elm, 700.00, AS_OF - timedelta(days=2), invoice_number="SUP-2023")
    )

    # A short payment: 2,600 paid against an invoice for 3,200.
    payments.append(
        Payment("PMT-9010", marchmont, 2_600.00, AS_OF - timedelta(days=5), invoice_number="SUP-2024")
    )

    # A payment with nothing behind it.
    payments.append(
        Payment(
            "PMT-9011",
            dunmore,
            425.00,
            AS_OF - timedelta(days=6),
            method=PaymentMethod.DIRECT_DEBIT,
        )
    )

    # Two payments for the same supplier for the same amount, a
    # fortnight apart. Two bills, not one bill paid twice.
    payments.append(
        Payment("PMT-9012", redfern, 900.00, AS_OF - timedelta(days=12), invoice_number="SUP-2030")
    )
    payments.append(
        Payment("PMT-9013", redfern, 900.00, AS_OF - timedelta(days=1), invoice_number="SUP-2031")
    )

    # A small payment, below the threshold worth chasing.
    payments.append(
        Payment("PMT-9014", bexley, 42.00, AS_OF - timedelta(days=3), invoice_number="SUP-2035")
    )

    return payments


def main() -> None:
    invoices = build_invoices()
    payments = build_payments()
    result = audit(invoices, payments, policy=POLICY, as_of=AS_OF)

    print(render_summary(result))
    print(render_findings(result))
    print(render_breaks(result))
    print(render_unpaid(result))

    # The early payment offers are a separate question from the
    # audit. The audit is about what went out; this is about what has
    # not gone out yet and whether it should go sooner.
    decisions = early_payment_opportunities(invoices, POLICY, AS_OF)
    print(render_early_payment(decisions))


if __name__ == "__main__":
    main()
