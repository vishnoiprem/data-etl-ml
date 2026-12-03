"""A demonstration of the early-payment discount analyser.

The scenario is a wholesale kitchen supplier, a hardware merchant and a
software vendor, and a business that holds some cash earning a little
and can borrow a little more.

Run it:

    python3 scripts/run_demo.py
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from earlypay import (  # noqa: E402
    Funding,
    Invoice,
    Outcome,
    PaymentTerms,
    plan_batch,
    render_batch,
    render_decision,
    render_invoice_list,
    render_summary,
)

TODAY = date(2026, 3, 2)

#: The supplier that offers the classic early-payment discount.
KITCHEN_TERMS = PaymentTerms(discount_rate=0.02, discount_days=10, net_days=30)
#: A supplier that is generous with its window.
HARDWARE_TERMS = PaymentTerms(discount_rate=0.015, discount_days=20, net_days=45)
#: A supplier whose discount is small and whose window is short.
SOFTWARE_TERMS = PaymentTerms(discount_rate=0.005, discount_days=7, net_days=30)
#: A supplier with no discount at all.
FREIGHT_TERMS = PaymentTerms(discount_rate=0.0, discount_days=0, net_days=60)

INVOICES = [
    Invoice(
        invoice_id="INV-1042",
        supplier_name="Ardley Kitchen Supply",
        amount=14_800.00,
        invoice_date=date(2026, 2, 20),
        terms=KITCHEN_TERMS,
    ),
    Invoice(
        invoice_id="INV-1043",
        supplier_name="Brackwell Hardware",
        amount=6_250.00,
        invoice_date=date(2026, 2, 10),
        terms=HARDWARE_TERMS,
    ),
    Invoice(
        invoice_id="INV-1044",
        supplier_name="Cardew Software",
        amount=22_400.00,
        invoice_date=date(2026, 2, 24),
        terms=SOFTWARE_TERMS,
    ),
    Invoice(
        invoice_id="INV-1045",
        supplier_name="Fenner Freight",
        amount=3_100.00,
        invoice_date=date(2026, 2, 5),
        terms=FREIGHT_TERMS,
    ),
    Invoice(
        invoice_id="INV-1046",
        supplier_name="Gower Toolworks",
        amount=9_975.00,
        invoice_date=date(2026, 3, 1),
        terms=PaymentTerms(discount_rate=0.02, discount_days=10, net_days=30),
    ),
]

#: A business with a modest cash balance earning a little, and credit
#: it can draw on at a rate well above what its own cash earns.
FUNDING = Funding(
    available_cash=18_000.00,
    cash_yield=0.04,
    borrowing_rate=0.11,
    borrowing_fee=35.00,
)


def main() -> None:
    print("=" * 78)
    print("  THE DECISION ON EACH INVOICE")
    print("=" * 78)
    print()
    print(f"  Today: {TODAY.isoformat()}")
    print(
        f"  Cash: {FUNDING.available_cash:,.2f} earning "
        f"{FUNDING.cash_yield * 100:.2f}% a year"
    )
    print(
        f"  Borrowing: {FUNDING.borrowing_rate * 100:.2f}% a year, "
        f"fee {FUNDING.borrowing_fee:,.2f} per invoice"
    )
    print()

    decisions = plan_batch(INVOICES, FUNDING, TODAY)
    for decision in decisions:
        print(render_decision(decision))
        print()

    print(render_batch(decisions))
    print()

    print(render_invoice_list(INVOICES))
    print()

    print("  THE ONE-LINE VERSION")
    print("  " + "-" * 76)
    print("  " + render_summary(decisions).rstrip())
    print()

    take = [d for d in decisions if d.decision is Outcome.TAKE_DISCOUNT]
    total_discount = sum(d.discount_amount for d in decisions)
    total_cost = sum(d.cost_of_paying_early for d in take)
    total_net = sum(d.net_benefit for d in take)
    total_gain = sum(d.gain_on_borrowed for d in take)
    print("  WHAT THE NUMBERS ADD UP TO")
    print("  " + "-" * 76)
    print(f"  Discounts on offer:   {total_discount:>12,.2f}")
    print(f"  Cost of taking them:  {total_cost:>12,.2f}")
    print(f"  Net worth taking:     {total_net:>12,.2f}")
    print(f"  Borrowed money earns: {total_gain:>12,.2f}")
    print(f"  Total value:          {total_net + total_gain:>12,.2f}")
    print()

    # A second business: one whose cash earns more than it borrows at.
    # There the answer is different, and the difference is worth
    # seeing.
    print("=" * 78)
    print("  A BUSINESS WHOSE CASH EARNS MORE THAN IT BORROWS AT")
    print("=" * 78)
    print()
    rich = Funding(
        available_cash=120_000.00,
        cash_yield=0.09,
        borrowing_rate=0.04,
        borrowing_fee=25.00,
    )
    print(
        f"  Cash: {rich.available_cash:,.2f} earning "
        f"{rich.cash_yield * 100:.2f}% a year"
    )
    print(
        f"  Borrowing: {rich.borrowing_rate * 100:.2f}% a year, "
        f"fee {rich.borrowing_fee:,.2f} per invoice"
    )
    print()
    rich_decisions = plan_batch(INVOICES, rich, TODAY)
    for decision in rich_decisions:
        if decision.decision is Outcome.TAKE_DISCOUNT:
            print(render_decision(decision))
            print()
    print(render_batch(rich_decisions))
    print()


if __name__ == "__main__":
    main()
