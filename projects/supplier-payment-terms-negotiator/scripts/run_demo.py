"""A worked example on a book of six suppliers.

The book is chosen to cover every answer the tool can give, so the
demo shows the tool working rather than the tool agreeing with
itself:

- a supplier whose discount the business should take and is already taking
- a supplier whose discount is too small to be worth taking
- a supplier with a long net term and no discount at all
- a supplier whose terms are worse than the business's own cycle
- a supplier the business buys so little from that it is not worth a call
- a supplier already on the target terms
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from terms import (  # noqa: E402
    Funding,
    Outcome,
    Policy,
    SupplierTerms,
    Target,
    Terms,
    plan,
    portfolio_summary,
    render_plan,
    render_supplier,
    render_summary,
)


def main() -> None:
    """Run the worked example."""
    # The business pays at thirty days when it can, has cash earning
    # 8%, and can borrow at 12%.
    funding = Funding(
        available_cash=180_000.00,
        cash_yield=0.08,
        borrowing_rate=0.12,
    )
    # The business pays at thirty days when it can, has cash earning
    # 8%, and can borrow at 12%.
    policy = Policy(
        standard_net_days=30,
        min_saving_to_negotiate=500.0,
    )
    # What the business is going to ask every supplier for.
    target = Target(
        discount_rate=0.02,
        discount_days=10,
        net_days=30,
    )

    suppliers = [
        SupplierTerms(
            supplier_name="Ardley Kitchen Supply",
            terms=Terms(discount_rate=0.02, discount_days=10, net_days=30),
            spend=148_000.00,
            invoice_count=96,
        ),
        SupplierTerms(
            supplier_name="Brackwell Hardware",
            terms=Terms(discount_rate=0.015, discount_days=20, net_days=45),
            spend=62_000.00,
            invoice_count=74,
        ),
        SupplierTerms(
            supplier_name="Cardew Software",
            terms=Terms(discount_rate=0.005, discount_days=7, net_days=30),
            spend=9_800.00,
            invoice_count=4,
        ),
        SupplierTerms(
            supplier_name="Fenner Freight",
            terms=Terms(discount_rate=0.0, discount_days=0, net_days=90),
            spend=41_500.00,
            invoice_count=38,
        ),
        SupplierTerms(
            supplier_name="Gower Toolworks",
            terms=Terms(discount_rate=0.0, discount_days=0, net_days=15),
            spend=64_200.00,
            invoice_count=31,
        ),
        SupplierTerms(
            supplier_name="Halloway Print",
            terms=Terms(discount_rate=0.0, discount_days=0, net_days=30),
            spend=1_200.00,
            invoice_count=24,
        ),
    ]

    result = plan(suppliers, target, funding, policy)
    summary = portfolio_summary(result)

    print(render_plan(result))
    print()

    for negotiation in result.worth_negotiating:
        print(render_supplier(negotiation, policy))
        print()

    print("  THE SUMMARY")
    print(f"  {render_summary(result)}")
    print()
    print(
        f"  {summary['negotiate']} to negotiate, {summary['accept']} to accept, "
        f"{summary['replace']} to look at, {summary['nothing_to_do']} with nothing to ask."
    )


if __name__ == "__main__":
    main()
