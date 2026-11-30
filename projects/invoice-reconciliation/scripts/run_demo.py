"""The demo: a quarter of a merchant's invoices and the payments.

Run it with `make demo`.

A wholesaler bills about forty customers a month. Some pay on time and
quote the reference. Some pay on time and quote nothing. Some pay
late. Some pay short. One customer pays the wrong invoice twice, and
one payment arrives that belongs to nobody.

The scenario is built so that every figure in it is deliberate: the
amounts are round, the dates land inside the quarter, and the findings
are the ones a merchant actually has to deal with.

The reports:

1. the money in, and the verdict on it
2. what is still owed, and by whom
3. where the money is wrong
4. who paid late
5. the money that matches no invoice
6. what to chase, and what was written off
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from invrec import (  # noqa: E402
    Invoice,
    MatchPolicy,
    Payment,
    reconcile,
    render_breaks,
    render_chase,
    render_late,
    render_outstanding,
    render_summary,
    render_unidentified,
)

AS_OF = date(2026, 11, 30)
PERIOD_START = date(2026, 9, 1)

POLICY = MatchPolicy(
    on_time_days=3,
    tolerance_amount=0.01,
    write_off_days=90,
    minimum_to_chase=1.0,
)


def invoice(
    number: str,
    customer: str,
    issued: date,
    due: date,
    amount: float,
    reference: str = "",
) -> Invoice:
    return Invoice(
        number=number,
        customer=customer,
        issued_on=issued,
        due_on=due,
        amount=amount,
        reference=reference or number,
    )


def payment(
    received: date,
    amount: float,
    reference: str = "",
    customer: str = "",
) -> Payment:
    return Payment(
        received_on=received,
        amount=amount,
        reference=reference,
        customer=customer,
    )


def build_invoices() -> list[Invoice]:
    """The invoices the merchant raised.

    The amounts fall into three bands so the scenario exercises the
    hard cases: a lot of invoices at the same round amount, some at
    an odd amount, and a few large ones.
    """
    invoices: list[Invoice] = []
    day = PERIOD_START

    customers = [
        ("Northgate Trading", 4_250.00),
        ("Harbour Foods", 1_180.50),
        ("Whitlock & Sons", 2_900.00),
        ("Elm Street Cafe", 640.75),
        ("Redfern Hardware", 7_300.00),
        ("Kestrel Logistics", 1_640.25),
        ("Marchmont Schools", 3_200.00),
        ("Dunmore Vets", 855.00),
        ("Silverbrook Cafe", 2_150.00),
        ("Ashfield Bakery", 1_975.40),
    ]

    # Ten customers, three invoices each over the quarter.
    for cycle in range(3):
        for index, (customer, base) in enumerate(customers):
            number = f"INV-{2000 + cycle * 10 + index + 1}"
            issued = day + timedelta(days=index * 3)
            due = issued + timedelta(days=30)
            # The amount is the base on the first cycle and the same
            # base on the second, so there are invoices of the same
            # amount and the pairing has to use the due date.
            amount = base if cycle != 1 else round(base * 1.1, 2)
            invoices.append(invoice(number, customer, issued, due, amount))

    # An old invoice, from before the quarter, that was never paid.
    invoices.append(
        invoice(
            "INV-1974",
            "Pelham Textiles",
            date(2026, 5, 4),
            date(2026, 6, 3),
            980.00,
        )
    )

    # An invoice old enough to be written off rather than chased.
    invoices.append(
        invoice(
            "INV-1962",
            "Corrigan Engineering",
            date(2026, 3, 11),
            date(2026, 4, 10),
            4_600.00,
        )
    )

    # A small invoice from a customer who never quotes a reference.
    # The payment for it comes in with no reference either, so the
    # two can only be tied together on the amount.
    invoices.append(
        invoice(
            "INV-2031",
            "Byfield Joinery",
            date(2026, 10, 6),
            date(2026, 11, 5),
            512.40,
        )
    )

    return invoices


def build_payments(invoices: list[Invoice]) -> list[Payment]:
    """The payments that arrived.

    Most of them are good. A few are not, and each kind of not-good
    is there for a reason.
    """
    by_number = {inv.number: inv for inv in invoices}
    payments: list[Payment] = []

    # Every invoice in the quarter except a handful is paid, and paid
    # on time with the reference quoted.
    not_paid = {
        "INV-2004",  # short paid
        "INV-2007",  # paid late
        "INV-2011",  # never paid
        "INV-2013",  # overpaid
        "INV-2019",  # paid short
        "INV-2023",  # never paid
        "INV-2025",  # paid late
        "INV-2029",  # never paid
        "INV-1962",  # written off, and never paid
        "INV-1974",  # written off, and never paid
        "INV-2031",  # paid, but without a reference
    }

    for inv in invoices:
        if inv.number in not_paid:
            continue
        # Paid one to four days after the due date, which is inside
        # the three-day tolerance for most of them.
        lag = 1 + (len(payments) % 4)
        payments.append(
            payment(
                inv.due_on + timedelta(days=lag),
                inv.amount,
                reference=inv.reference,
                customer=inv.customer,
            )
        )

    # Short paid: the customer paid most of it and not all of it.
    short = by_number["INV-2004"]
    payments.append(
        payment(
            short.due_on + timedelta(days=2),
            short.amount - 150.00,
            reference=short.reference,
            customer=short.customer,
        )
    )

    # Late, but the right amount. The money arrived; the merchant
    # just had it late.
    late = by_number["INV-2007"]
    payments.append(
        payment(
            late.due_on + timedelta(days=21),
            late.amount,
            reference=late.reference,
            customer=late.customer,
        )
    )

    # Overpaid: the customer paid for two invoices in one payment.
    over = by_number["INV-2013"]
    payments.append(
        payment(
            over.due_on + timedelta(days=1),
            over.amount + 2_150.00,
            reference=over.reference,
            customer=over.customer,
        )
    )

    # Short paid, a second time.
    short2 = by_number["INV-2019"]
    payments.append(
        payment(
            short2.due_on + timedelta(days=3),
            short2.amount - 425.00,
            reference=short2.reference,
            customer=short2.customer,
        )
    )

    # Late, a second time.
    late2 = by_number["INV-2025"]
    payments.append(
        payment(
            late2.due_on + timedelta(days=16),
            late2.amount,
            reference=late2.reference,
            customer=late2.customer,
        )
    )

    # A payment with no reference for an invoice whose customer never
    # quotes one. The amount is all there is to go on. It arrived
    # early, before the due date, which is the best a merchant can
    # hope for.
    no_ref = by_number["INV-2031"]
    payments.append(
        payment(
            no_ref.issued_on,
            no_ref.amount,
            reference="",
            customer=no_ref.customer,
        )
    )

    # A duplicate: Northgate has already paid both of their 4,250
    # invoices, and pays one of them again.
    duplicate = by_number["INV-2001"]
    payments.append(
        payment(
            duplicate.due_on + timedelta(days=1),
            duplicate.amount,
            reference="",
            customer=duplicate.customer,
        )
    )

    # A payment that matches no invoice at all: an old customer paying
    # an account that was closed years ago.
    payments.append(payment(date(2026, 10, 14), 475.00, reference="", customer="Lapsed"))

    # A second payment of the same amount, also matching nothing.
    payments.append(payment(date(2026, 10, 28), 475.00, reference="", customer="Lapsed"))

    return payments


def main() -> None:
    invoices = build_invoices()
    payments = build_payments(invoices)

    result = reconcile(invoices, payments, policy=POLICY, as_of=AS_OF)

    print(render_summary(result))
    print(render_outstanding(result))
    print(render_breaks(result))
    print(render_late(result))
    print(render_unidentified(result))
    print(render_chase(result, POLICY))


if __name__ == "__main__":
    main()
