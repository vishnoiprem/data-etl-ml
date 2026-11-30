"""The demo: a mid-sized trading business with a cash problem.

Run it with `make demo`.

The scenario is a business that looks healthy on the balance sheet and
is running out of cash. Its receivables are slipping, its payroll runs
on the 15th, its VAT is due on the 7th, and it has agreed a lease
payment that is larger than it planned for. The forecast should say so
twelve weeks before the money is actually short, and it should be able
to say which week the trouble lands in.

Four reports:

1. the base case forecast
2. the three scenarios side by side
3. where the cash is going, by bucket
4. last month's forecast scored against what actually happened
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from cashflow_forecast import (  # noqa: E402
    ActualFlow,
    Bucket,
    Certainty,
    ExpectedFlow,
    FlowDirection,
    ForecastPolicy,
    OpeningPosition,
    Scenario,
    build_forecast,
    compute_variances,
    late_flows,
    match_actuals,
    match_result,
    render_buckets,
    render_forecast,
    render_scenarios,
    render_variances,
)

AS_OF = date(2026, 11, 30)

POLICY = ForecastPolicy(
    minimum_cash=120_000.0,
    horizon_weeks=13,
    refresh_interval_days=7,
    grace_period_days=3,
    minimum_certainty=Certainty.PROBABLE,
)

OPENING = OpeningPosition(
    cash_at_bank=185_400.0,
    overdraft_limit=250_000.0,
    as_of=AS_OF,
)


def inflows() -> list[ExpectedFlow]:
    """The customer receipts expected over the horizon."""
    return [
        # Certain: a signed contract with a delivery schedule.
        ExpectedFlow(
            flow_id="INV-4401",
            direction=FlowDirection.INFLOW,
            amount=64_000.0,
            due_date=date(2026, 12, 4),
            bucket=Bucket.RECEIVABLES,
            certainty=Certainty.CERTAIN,
            description="Northwind retail contract, December delivery",
        ),
        ExpectedFlow(
            flow_id="INV-4402",
            direction=FlowDirection.INFLOW,
            amount=38_500.0,
            due_date=date(2026, 12, 11),
            bucket=Bucket.RECEIVABLES,
            certainty=Certainty.PROBABLE,
            description="Harbour Logistics, invoice 8841",
        ),
        ExpectedFlow(
            flow_id="INV-4403",
            direction=FlowDirection.INFLOW,
            amount=91_200.0,
            due_date=date(2026, 12, 18),
            bucket=Bucket.RECEIVABLES,
            certainty=Certainty.PROBABLE,
            description="Kestrel Manufacturing, quarterly settlement",
        ),
        ExpectedFlow(
            flow_id="INV-4404",
            direction=FlowDirection.INFLOW,
            amount=22_700.0,
            due_date=date(2026, 12, 24),
            bucket=Bucket.RECEIVABLES,
            certainty=Certainty.PROBABLE,
            description="Fielding & Sons, invoice 2210",
        ),
        ExpectedFlow(
            flow_id="INV-4405",
            direction=FlowDirection.INFLOW,
            amount=45_000.0,
            due_date=date(2027, 1, 8),
            bucket=Bucket.RECEIVABLES,
            certainty=Certainty.PROBABLE,
            description="Northwind retail contract, January delivery",
        ),
        ExpectedFlow(
            flow_id="INV-4406",
            direction=FlowDirection.INFLOW,
            amount=31_000.0,
            due_date=date(2027, 1, 15),
            bucket=Bucket.RECEIVABLES,
            certainty=Certainty.PROBABLE,
            description="Harbour Logistics, invoice 8867",
        ),
        # Speculative: a new contract that has not started.
        ExpectedFlow(
            flow_id="PIPE-001",
            direction=FlowDirection.INFLOW,
            amount=55_000.0,
            due_date=date(2027, 1, 22),
            bucket=Bucket.RECEIVABLES,
            certainty=Certainty.SPECULATIVE,
            description="Prospect pipeline, unsigned",
        ),
    ]


def outflows() -> list[ExpectedFlow]:
    """The payments expected over the horizon."""
    return [
        ExpectedFlow(
            flow_id="PAY-7001",
            direction=FlowDirection.OUTFLOW,
            amount=142_000.0,
            due_date=date(2026, 12, 3),
            bucket=Bucket.INVENTORY,
            certainty=Certainty.CERTAIN,
            description="Supplier settlement, Q4 stock",
        ),
        ExpectedFlow(
            flow_id="PAY-7002",
            direction=FlowDirection.OUTFLOW,
            amount=96_500.0,
            due_date=date(2026, 12, 11),
            bucket=Bucket.PAYROLL,
            certainty=Certainty.CERTAIN,
            description="December payroll and pension",
        ),
        ExpectedFlow(
            flow_id="PAY-7003",
            direction=FlowDirection.OUTFLOW,
            amount=58_900.0,
            due_date=date(2026, 12, 15),
            bucket=Bucket.OTHER,
            certainty=Certainty.CERTAIN,
            description="Warehouse lease, quarterly",
        ),
        ExpectedFlow(
            flow_id="PAY-7004",
            direction=FlowDirection.OUTFLOW,
            amount=41_200.0,
            due_date=date(2027, 1, 7),
            bucket=Bucket.TAX,
            certainty=Certainty.CERTAIN,
            description="VAT return, October period",
        ),
        ExpectedFlow(
            flow_id="PAY-7005",
            direction=FlowDirection.OUTFLOW,
            amount=96_500.0,
            due_date=date(2027, 1, 15),
            bucket=Bucket.PAYROLL,
            certainty=Certainty.CERTAIN,
            description="January payroll and pension",
        ),
        ExpectedFlow(
            flow_id="PAY-7006",
            direction=FlowDirection.OUTFLOW,
            amount=37_400.0,
            due_date=date(2027, 1, 9),
            bucket=Bucket.DEBT,
            certainty=Certainty.CERTAIN,
            description="Term loan instalment",
        ),
        ExpectedFlow(
            flow_id="PAY-7007",
            direction=FlowDirection.OUTFLOW,
            amount=26_800.0,
            due_date=date(2027, 1, 22),
            bucket=Bucket.INVENTORY,
            certainty=Certainty.PROBABLE,
            description="Supplier settlement, January stock",
        ),
        ExpectedFlow(
            flow_id="PAY-7008",
            direction=FlowDirection.OUTFLOW,
            amount=18_400.0,
            due_date=date(2027, 2, 1),
            bucket=Bucket.CAPEX,
            certainty=Certainty.PROBABLE,
            description="Forklift replacement",
        ),
    ]


def last_months_actuals() -> tuple[list[ExpectedFlow], list[ActualFlow]]:
    """October's expected flows and what actually arrived.

    October is behind us, so these carry real dates and the variance
    report has something to score.
    """
    expected = [
        ExpectedFlow(
            flow_id="INV-4310",
            direction=FlowDirection.INFLOW,
            amount=52_000.0,
            due_date=date(2026, 10, 9),
            bucket=Bucket.RECEIVABLES,
            certainty=Certainty.PROBABLE,
            description="Northwind retail contract, October delivery",
        ),
        ExpectedFlow(
            flow_id="INV-4311",
            direction=FlowDirection.INFLOW,
            amount=29_400.0,
            due_date=date(2026, 10, 16),
            bucket=Bucket.RECEIVABLES,
            certainty=Certainty.PROBABLE,
            description="Harbour Logistics, invoice 8799",
        ),
        ExpectedFlow(
            flow_id="INV-4312",
            direction=FlowDirection.INFLOW,
            amount=18_750.0,
            due_date=date(2026, 10, 23),
            bucket=Bucket.RECEIVABLES,
            certainty=Certainty.PROBABLE,
            description="Fielding & Sons, invoice 2188",
        ),
        ExpectedFlow(
            flow_id="PAY-6901",
            direction=FlowDirection.OUTFLOW,
            amount=94_200.0,
            due_date=date(2026, 10, 2),
            bucket=Bucket.INVENTORY,
            certainty=Certainty.CERTAIN,
            description="Supplier settlement, Q3 stock",
        ),
        ExpectedFlow(
            flow_id="PAY-6902",
            direction=FlowDirection.OUTFLOW,
            amount=94_200.0,
            due_date=date(2026, 10, 16),
            bucket=Bucket.PAYROLL,
            certainty=Certainty.CERTAIN,
            description="October payroll and pension",
        ),
        ExpectedFlow(
            flow_id="PAY-6903",
            direction=FlowDirection.OUTFLOW,
            amount=57_600.0,
            due_date=date(2026, 10, 20),
            bucket=Bucket.OTHER,
            certainty=Certainty.CERTAIN,
            description="Warehouse lease, quarterly",
        ),
    ]

    actuals = [
        ActualFlow(
            actual_id="ACT-9001",
            direction=FlowDirection.INFLOW,
            amount=52_000.0,
            value_date=date(2026, 10, 14),
            bucket=Bucket.RECEIVABLES,
            description="Northwind, five days late",
        ),
        ActualFlow(
            actual_id="ACT-9002",
            direction=FlowDirection.INFLOW,
            amount=24_600.0,
            value_date=date(2026, 10, 21),
            bucket=Bucket.RECEIVABLES,
            description="Harbour Logistics, part paid",
        ),
        ActualFlow(
            actual_id="ACT-9003",
            direction=FlowDirection.INFLOW,
            amount=18_750.0,
            value_date=date(2026, 10, 23),
            bucket=Bucket.RECEIVABLES,
            description="Fielding & Sons, on time",
        ),
        ActualFlow(
            actual_id="ACT-9004",
            direction=FlowDirection.OUTFLOW,
            amount=94_200.0,
            value_date=date(2026, 10, 2),
            bucket=Bucket.INVENTORY,
            description="Supplier settlement, on time",
        ),
        ActualFlow(
            actual_id="ACT-9005",
            direction=FlowDirection.OUTFLOW,
            amount=101_400.0,
            value_date=date(2026, 10, 16),
            bucket=Bucket.PAYROLL,
            description="October payroll, higher than planned",
        ),
        ActualFlow(
            actual_id="ACT-9006",
            direction=FlowDirection.OUTFLOW,
            amount=57_600.0,
            value_date=date(2026, 10, 20),
            bucket=Bucket.OTHER,
            description="Warehouse lease, on time",
        ),
        # Money that arrived that nobody was forecasting.
        ActualFlow(
            actual_id="ACT-9007",
            direction=FlowDirection.INFLOW,
            amount=9_800.0,
            value_date=date(2026, 10, 27),
            bucket=Bucket.RECEIVABLES,
            description="Settlement on an old disputed invoice",
        ),
    ]

    return expected, actuals


def main() -> None:
    flows = inflows() + outflows()

    base = build_forecast(OPENING, flows, POLICY, Scenario.BASE, start=AS_OF)
    pessimistic = build_forecast(OPENING, flows, POLICY, Scenario.PESSIMISTIC, start=AS_OF)
    optimistic = build_forecast(OPENING, flows, POLICY, Scenario.OPTIMISTIC, start=AS_OF)

    print(render_forecast(base))
    print()
    print(render_scenarios(
        {
            Scenario.PESSIMISTIC: pessimistic,
            Scenario.BASE: base,
            Scenario.OPTIMISTIC: optimistic,
        }
    ))
    print()
    print(render_buckets(base))

    expected_oct, actuals_oct = last_months_actuals()
    result = match_result(expected_oct, actuals_oct, POLICY)
    matched = result.flows
    # Only the matched actuals go into the variance. The unmatched
    # ones are reported on their own, because a windfall is not a
    # forecast that came true.
    variances = compute_variances(matched, result.matched_actuals)
    late = late_flows(matched, POLICY)
    print()
    print(
        render_variances(
            variances,
            POLICY,
            late,
            unmatched_flows=result.unmatched_flows,
            unmatched_actuals=result.unmatched_actuals,
        )
    )


if __name__ == "__main__":
    main()
