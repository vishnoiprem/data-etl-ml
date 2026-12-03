#!/usr/bin/env python3
"""The demo.

A contract, a book of change orders, and the report on them. The README
quotes this output word for word.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from cho import (  # noqa: E402
    Book,
    ChangeLine,
    ChangeOrder,
    CoStatus,
    Contract,
    ContractLine,
    CostCategory,
    Payment,
    Policy,
    assess,
    render_report,
)


def build_book() -> Book:
    """The book the demo reports on."""
    policy = Policy(
        critical_value=100_000.0,
        high_value=40_000.0,
        medium_value=10_000.0,
        rate_query_threshold=2_500.0,
        negotiated_rate_ceiling=1.10,
        as_at=date(2026, 2, 2),
    )

    contract = Contract(
        contract_id="CN-2025-118",
        owner="Harbour Point Developments Ltd",
        contractor="Marchmont Construction Ltd",
        contract_sum=4_800_000.0,
        date=date(2025, 4, 14),
        # A different markup on each kind of cost. Labour is marked up
        # least, equipment most, and subcontract not at all.
        markup_by_category={
            CostCategory.LABOUR: 0.08,
            CostCategory.MATERIAL: 0.12,
            CostCategory.SUBCONTRACT: 0.00,
            CostCategory.EQUIPMENT: 0.18,
        },
        markup_applies_to=(
            CostCategory.LABOUR,
            CostCategory.MATERIAL,
            CostCategory.EQUIPMENT,
        ),
        has_not_to_exceed=True,
        not_to_exceed_amount=5_200_000.0,
        completion_date=date(2025, 12, 19),
        lines=(
            ContractLine(
                scope_item="Reinforced concrete slab to podium level",
                quantity=1_850.0,
                unit="m2",
                unit_rate=145.0,
                category=CostCategory.MATERIAL,
            ),
            ContractLine(
                scope_item="Balustrade to stair core",
                quantity=64.0,
                unit="m",
                unit_rate=210.0,
                category=CostCategory.MATERIAL,
            ),
            ContractLine(
                scope_item="Structural steel frame to level 4",
                quantity=112.0,
                unit="tonne",
                unit_rate=4_850.0,
                category=CostCategory.MATERIAL,
            ),
            ContractLine(
                scope_item="Mosaic tiling to lobby floor",
                quantity=420.0,
                unit="m2",
                unit_rate=88.0,
                category=CostCategory.MATERIAL,
            ),
            ContractLine(
                scope_item="Tower crane hire",
                quantity=26.0,
                unit="week",
                unit_rate=3_400.0,
                category=CostCategory.EQUIPMENT,
            ),
        ),
    )

    change_orders = (
        # Clean. A labour change at the contract's own labour markup,
        # authorised in writing, on work the contract does not cover.
        ChangeOrder(
            co_id="CO-001",
            contract_id="CN-2025-118",
            description="Additional site labour for the revised basement drainage layout",
            category=CostCategory.LABOUR,
            status=CoStatus.APPROVED,
            submitted_on=date(2025, 6, 4),
            authorised_by="R. Ellery, Project Director",
            quantity=320.0,
            unit_rate=41.50,
            lines=(
                ChangeLine(
                    co_id="CO-001",
                    description="Additional drainage labour gang",
                    quantity=320.0,
                    unit_rate=41.50,
                    category=CostCategory.LABOUR,
                    markup_applied=0.08,
                ),
            ),
        ),
        # Excessive markup. The contractor has applied fifteen per cent
        # to labour work where the contract allows eight. The excess is
        # the seven points on the work, not the whole fifteen.
        ChangeOrder(
            co_id="CO-002",
            contract_id="CN-2025-118",
            description="Overtime to complete the structural steel frame",
            category=CostCategory.LABOUR,
            status=CoStatus.EXECUTED,
            submitted_on=date(2025, 7, 22),
            authorised_by="R. Ellery, Project Director",
            lines=(
                ChangeLine(
                    co_id="CO-002",
                    description="Structural steel erection overtime",
                    quantity=480.0,
                    unit_rate=62.00,
                    category=CostCategory.LABOUR,
                    markup_applied=0.15,
                ),
            ),
        ),
        # Duplicate scope. The contract already pays for the podium
        # slab, and this change asks for it again.
        ChangeOrder(
            co_id="CO-003",
            contract_id="CN-2025-118",
            description="Reinforced concrete slab to podium level",
            category=CostCategory.MATERIAL,
            status=CoStatus.APPROVED,
            submitted_on=date(2025, 5, 9),
            authorised_by="R. Ellery, Project Director",
            lines=(
                ChangeLine(
                    co_id="CO-003",
                    description="Reinforced concrete slab to podium level",
                    quantity=1_850.0,
                    unit_rate=145.00,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.12,
                ),
            ),
        ),
        # No written authorisation at all. Nothing has been done yet,
        # so this one can be fixed on paper.
        ChangeOrder(
            co_id="CO-004",
            contract_id="CN-2025-118",
            description="Replacement of the defective lobby balustrade fixings",
            category=CostCategory.MATERIAL,
            status=CoStatus.PROPOSED,
            submitted_on=date(2025, 8, 11),
            authorised_by=None,
            lines=(
                ChangeLine(
                    co_id="CO-004",
                    description="Balustrade to stair core fixings replacement",
                    quantity=64.0,
                    unit_rate=96.00,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.12,
                ),
            ),
        ),
        # Already paid. It was overpriced when it was approved and it
        # has been settled, so nothing is still owed and nothing is
        # still recoverable.
        ChangeOrder(
            co_id="CO-005",
            contract_id="CN-2025-118",
            description="Extra tower crane weeks for the delayed steel delivery",
            category=CostCategory.EQUIPMENT,
            status=CoStatus.PAID,
            submitted_on=date(2025, 9, 2),
            authorised_by="R. Ellery, Project Director",
            lines=(
                ChangeLine(
                    co_id="CO-005",
                    description="Tower crane hire extension",
                    quantity=6.0,
                    unit_rate=3_400.00,
                    category=CostCategory.EQUIPMENT,
                    markup_applied=0.30,
                ),
            ),
        ),
        # A lump sum that repeats scope the contract already pays for.
        # There is no rate on it, so the rate checks do not apply, but
        # the duplication does.
        ChangeOrder(
            co_id="CO-006",
            contract_id="CN-2025-118",
            description="Mosaic tiling to lobby floor",
            category=CostCategory.SUBCONTRACT,
            status=CoStatus.APPROVED,
            submitted_on=date(2025, 6, 30),
            authorised_by="R. Ellery, Project Director",
            is_lump_sum=True,
            quantity=1.0,
            unit_rate=44_000.00,
            lines=(),
        ),
        # A rate materially above the contract's own rate. The contract
        # pays 210 for the balustrade and this change has priced it at
        # 385, which is over the contract's rate and over the ceiling
        # the contract allows a negotiated rate to reach.
        ChangeOrder(
            co_id="CO-007",
            contract_id="CN-2025-118",
            description="Balustrade to stair core",
            category=CostCategory.MATERIAL,
            status=CoStatus.APPROVED,
            submitted_on=date(2025, 10, 14),
            authorised_by="R. Ellery, Project Director",
            lines=(
                ChangeLine(
                    co_id="CO-007",
                    description="Balustrade to stair core",
                    quantity=20.0,
                    unit_rate=385.00,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.12,
                ),
            ),
        ),
        # Small. A low-value change, clean apart from a markup that is
        # only slightly over the contract's rate, so it is worth
        # knowing about and not worth the work.
        ChangeOrder(
            co_id="CO-008",
            contract_id="CN-2025-118",
            description="Additional protective sheeting to the stair core",
            category=CostCategory.MATERIAL,
            status=CoStatus.APPROVED,
            submitted_on=date(2025, 11, 5),
            authorised_by="R. Ellery, Project Director",
            lines=(
                ChangeLine(
                    co_id="CO-008",
                    description="Protective sheeting to stair core",
                    quantity=40.0,
                    unit_rate=22.50,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.15,
                ),
            ),
        ),
        # Raised after the contract was complete. This is a claim, not
        # a change order, even though the parties are disputing it.
        ChangeOrder(
            co_id="CO-009",
            contract_id="CN-2025-118",
            description="Rectification of the basement slab crack after handover",
            category=CostCategory.MATERIAL,
            status=CoStatus.DISPUTED,
            submitted_on=date(2026, 1, 16),
            authorised_by=None,
            lines=(
                ChangeLine(
                    co_id="CO-009",
                    description="Basement slab crack rectification",
                    quantity=120.0,
                    unit_rate=310.00,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.12,
                ),
            ),
        ),
        # The contractor has come in under the contract's own rate on
        # the structural steel, but has left the contract's markup off
        # it. The owner does not get its share of the saving.
        ChangeOrder(
            co_id="CO-010",
            contract_id="CN-2025-118",
            description="Structural steel frame to level 4",
            category=CostCategory.MATERIAL,
            status=CoStatus.APPROVED,
            submitted_on=date(2025, 7, 8),
            authorised_by="R. Ellery, Project Director",
            lines=(
                ChangeLine(
                    co_id="CO-010",
                    description="Structural steel frame to level 4",
                    quantity=24.0,
                    unit_rate=4_150.00,
                    category=CostCategory.MATERIAL,
                    markup_applied=0.00,
                ),
            ),
        ),
    )

    payments = (
        Payment(
            co_id="CO-005",
            amount_paid=26_412.00,
            date=date(2025, 10, 17),
        ),
    )

    return Book(
        contract=contract,
        change_orders=change_orders,
        payments=payments,
        policy=policy,
    )


def main() -> int:
    """Print the report."""
    book = build_book()
    assessments = assess(book)
    print(render_report(assessments, book.policy))
    return 0


if __name__ == "__main__":
    sys.exit(main())
