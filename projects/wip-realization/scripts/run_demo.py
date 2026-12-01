#!/usr/bin/env python3
"""The demo: five projects, each a different trap.

Run it and read the output. Every scenario here is a case where the
obvious calculation gives the wrong answer, and the point of the tool
is that the wrong answer is the expensive one.
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from wip_realization import (  # noqa: E402
    Agreement,
    Billability,
    BillingPolicy,
    Milestone,
    PricingModel,
    RateCard,
    Task,
    Timesheet,
    WipPolicy,
    realize,
)
from wip_realization.report import (  # noqa: E402
    render_invoice,
    render_project,
    render_summary,
)

#: What the business charges and what it costs.
#:
#: The cost is what an hour costs *directly* -- the salary and the
#: tools. The overhead multiplier covers the rest of running the
#: business: sales, admin, rent, the software. Putting a billable
#: rate in the cost column would count the overhead twice.
CARD = RateCard(
    cost_by_role={
        "developer": Decimal("85"),
        "designer": Decimal("70"),
        "analyst": Decimal("65"),
    },
    rate_by_role={
        "developer": Decimal("140"),
        "designer": Decimal("120"),
        "analyst": Decimal("110"),
    },
    default_cost=Decimal("85"),
    default_rate=Decimal("140"),
    overhead_multiplier=Decimal("1.25"),
)

#: The rules the business works by.
POLICY = WipPolicy(
    floor_margin=Decimal("0.15"),
    target_margin=Decimal("0.35"),
    max_unbilled_share=Decimal("0.10"),
    weekly_hours_expected=Decimal("40"),
    estimate_error_hours=Decimal("8"),
)

#: How much unbilled work the business carries before invoicing it.
BILLING = BillingPolicy(carry_unbilled_share=Decimal("1.00"))

#: How much unbilled work the business carries before invoicing it.
#: Cobalt is carried at a lower share, so the work sits on the books.
COBALT_BILLING = BillingPolicy(carry_unbilled_share=Decimal("0.60"))


def northgate_analytics() -> Agreement:
    """The plain case.

    A time-and-materials project worked roughly as estimated. The
    tool should invoice the billable hours, carry nothing, and say
    the project is on track.

    Nothing here is a trap. That is the point of including it: the
    other four are only interesting if the plain one is handled
    correctly.
    """
    return Agreement(
        project="Northgate analytics",
        client="Northgate Foods",
        contract_value=Decimal("30000"),
        pricing_model=PricingModel.TIME_AND_MATERIALS,
        tasks=(
            Task(
                name="Data pipeline",
                estimated_hours=Decimal("120"),
                planned_role="developer",
            ),
            Task(
                name="Dashboard",
                estimated_hours=Decimal("80"),
                planned_role="designer",
            ),
        ),
        milestones=(),
        period_end="2026-11-30",
    )


def halcyon_portal() -> Agreement:
    """The fixed-price trap.

    A fixed-price project with a milestone that is not finished.
    The hours against it are real work and the client cannot be
    invoiced for them -- they pay the price when the milestone is
    earned, not by the hour.

    A tool that bills hours on fixed-price work is how a client finds
    out that the seller's inefficiency was their money.
    """
    return Agreement(
        project="Halcyon portal",
        client="Halcyon Foods",
        contract_value=Decimal("36000"),
        pricing_model=PricingModel.FIXED_PRICE,
        tasks=(
            Task(
                name="Discovery",
                estimated_hours=Decimal("40"),
                milestone="Design",
                planned_role="analyst",
            ),
            Task(
                name="Build",
                estimated_hours=Decimal("160"),
                milestone="Build",
                planned_role="developer",
            ),
            Task(
                name="Launch",
                estimated_hours=Decimal("40"),
                milestone="Launch",
                planned_role="developer",
            ),
        ),
        milestones=(
            Milestone(name="Design", share_of_payment=Decimal("0.25"), complete=True),
            Milestone(name="Build", share_of_payment=Decimal("0.50"), complete=False),
            Milestone(name="Launch", share_of_payment=Decimal("0.25"), complete=False),
        ),
        period_end="2026-11-30",
    )


def ridgeway_erp() -> Agreement:
    """The estimate-error trap.

    A time-and-materials project where one task ran twenty-two hours
    over its estimate of forty. The naive tool bills all sixty-two
    hours. The right tool bills forty and treats the other
    twenty-two as the seller's own mistake -- unless a change order
    was agreed.

    This is the trap that destroys margin without a trace: the
    estimate error is laundered through the invoice and nobody
    notices.
    """
    return Agreement(
        project="Ridgeway ERP",
        client="Ridgeway Dental Group",
        contract_value=Decimal("32000"),
        pricing_model=PricingModel.TIME_AND_MATERIALS,
        tasks=(
            Task(
                name="Data migration",
                estimated_hours=Decimal("40"),
                planned_role="developer",
            ),
            Task(
                name="Integration",
                estimated_hours=Decimal("160"),
                planned_role="developer",
            ),
        ),
        milestones=(),
        period_end="2026-11-30",
    )


def cobalt_rebuild() -> Agreement:
    """The unbilled-work trap.

    A time-and-materials project with a lot of work done and none of
    it invoiced. The work is an asset -- the client owes it once it
    is invoiced -- but the client does not owe it today, and it costs
    money to carry.

    The project is also drifting: the realised margin is under the
    planned one because the work that was done cost more than it
    was sold for.
    """
    return Agreement(
        project="Cobalt rebuild",
        client="Cobalt Health",
        contract_value=Decimal("70000"),
        pricing_model=PricingModel.TIME_AND_MATERIALS,
        tasks=(
            Task(
                name="Migration",
                estimated_hours=Decimal("150"),
                planned_role="developer",
            ),
            Task(
                name="Reporting",
                estimated_hours=Decimal("100"),
                planned_role="analyst",
            ),
        ),
        milestones=(),
        period_end="2026-11-30",
    )


def meridian_pilot() -> Agreement:
    """The overspend trap.

    A fixed-price project that has gone badly. The work is over the
    estimate, the realised margin is under the floor, and the
    forecast says the project is going to lose money.

    The naive tool reports the booked margin -- the contract value
    minus the estimate -- which looks fine. The right tool reports
    the forecast, which says this project needs a change order, a
    renegotiation, or a decision to stop.
    """
    return Agreement(
        project="Meridian pilot",
        client="Meridian Freight",
        contract_value=Decimal("44000"),
        pricing_model=PricingModel.FIXED_PRICE,
        tasks=(
            Task(
                name="Pilot build",
                estimated_hours=Decimal("200"),
                planned_role="developer",
            ),
            Task(
                name="Rollout",
                estimated_hours=Decimal("120"),
                planned_role="developer",
            ),
        ),
        milestones=(
            Milestone(name="Pilot", share_of_payment=Decimal("0.60"), complete=True),
            Milestone(name="Rollout", share_of_payment=Decimal("0.40"), complete=False),
        ),
        period_end="2026-11-30",
    )


def timesheets_for(agreement: Agreement) -> list[Timesheet]:
    """The hours worked on a project."""
    sheets: list[Timesheet] = []

    if agreement.project == "Northgate analytics":
        sheets = [
            Timesheet("Ana Ruiz", "developer", "Data pipeline", Decimal("120"), "2026-11-06"),
            Timesheet("Ben Cole", "designer", "Dashboard", Decimal("76"), "2026-11-20"),
            Timesheet("Ana Ruiz", "developer", "Data pipeline", Decimal("12"), "2026-11-27",
                      Billability.OVERHEAD),
        ]

    elif agreement.project == "Halcyon portal":
        sheets = [
            Timesheet("Cara Diaz", "analyst", "Discovery", Decimal("44"), "2026-11-13"),
            Timesheet("Ben Cole", "designer", "Discovery", Decimal("18"), "2026-11-13"),
            Timesheet("Ana Ruiz", "developer", "Build", Decimal("156"), "2026-11-27"),
        ]

    elif agreement.project == "Ridgeway ERP":
        sheets = [
            Timesheet("Dan Ford", "developer", "Data migration", Decimal("62"), "2026-11-20"),
            Timesheet("Ana Ruiz", "developer", "Integration", Decimal("140"), "2026-11-27"),
            Timesheet("Ana Ruiz", "developer", "Data migration", Decimal("6"), "2026-11-27",
                      Billability.OUT_OF_SCOPE),
        ]

    elif agreement.project == "Cobalt rebuild":
        sheets = [
            Timesheet("Ana Ruiz", "developer", "Migration", Decimal("96"), "2026-11-20"),
            Timesheet("Cara Diaz", "analyst", "Reporting", Decimal("70"), "2026-11-27"),
            Timesheet("Ben Cole", "designer", "Reporting", Decimal("24"), "2026-11-27"),
        ]

    elif agreement.project == "Meridian pilot":
        sheets = [
            Timesheet("Dan Ford", "developer", "Pilot build", Decimal("140"), "2026-11-20"),
            Timesheet("Ana Ruiz", "developer", "Pilot build", Decimal("128"), "2026-11-20"),
            Timesheet("Cara Diaz", "developer", "Rollout", Decimal("96"), "2026-11-27"),
        ]

    return sheets


def main() -> int:
    agreements = [
        northgate_analytics(),
        halcyon_portal(),
        ridgeway_erp(),
        cobalt_rebuild(),
        meridian_pilot(),
    ]

    positions = [
        realize(
            agreement,
            timesheets_for(agreement),
            CARD,
            POLICY,
            COBALT_BILLING
            if agreement.project == "Cobalt rebuild"
            else BILLING,
        )
        for agreement in agreements
    ]

    for position in positions:
        print(render_invoice(position))
        print()

    for position in positions:
        print(render_project(position))
        print()

    print(render_summary(positions))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
