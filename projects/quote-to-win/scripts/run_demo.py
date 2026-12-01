#!/usr/bin/env python3
"""The demo: five quotes, each a different trap.

Run it and read the output. Every scenario here is a case where the
obvious calculation gives the wrong answer, and the point of the
tool is that the wrong answer is the expensive one.
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from quote_to_win import (  # noqa: E402
    ClientSegment,
    CostBasis,
    LineItem,
    PricingPolicy,
    Quote,
    judge_all,
)
from quote_to_win.report import (  # noqa: E402
    render_quote_decision,
    render_quote_list,
    render_summary,
)

#: How the business turns work into cost.
#:
#: The hourly cost is what an hour costs *directly* -- the salary and
#: the tools. The overhead multiplier covers the rest of running the
#: business: sales, admin, rent, the software. Putting a billable
#: rate in here instead would count the overhead twice and price
#: every quote out of the market.
BASIS = CostBasis(
    default_hourly_cost=Decimal("55"),
    overhead_multiplier=Decimal("1.35"),
    contingency_rate=Decimal("0.10"),
)

#: The rules the business works by.
POLICY = PricingPolicy(
    target_margin=Decimal("0.35"),
    floor_margin=Decimal("0.15"),
    max_discount=Decimal("0.15"),
    change_request_allowance=Decimal("0.05"),
    sunk_cost_share=Decimal("0.30"),
    minimum_win_probability=Decimal("0.20"),
    counter_aggression=Decimal("0.35"),
)


def ridgeway_dental() -> Quote:
    """The plain case.

    A fixed-scope build with a price that clears the floor but sits
    under the target, and a client with a known budget. The tool
    should say counter, and the counter should land inside the
    budget.

    Nothing here is a trap. That is the point of including it: the
    other four are only interesting if the plain one is handled
    correctly.
    """
    return Quote(
        reference="Q-2026-014",
        client="Ridgeway Dental Group",
        quoted_price=Decimal("63102"),
        segment=ClientSegment.MID_MARKET,
        win_probability=Decimal("0.70"),
        estimated_client_budget=Decimal("68150"),
        line_items=(
            LineItem(
                name="Patient booking web app",
                price=Decimal("38000"),
                cost=Decimal("0"),
                hours=Decimal("180"),
                hourly_cost=Decimal("55"),
                overrun_risk=Decimal("0.20"),
            ),
            LineItem(
                name="Practice management integration",
                price=Decimal("19102"),
                cost=Decimal("0"),
                hours=Decimal("80"),
                hourly_cost=Decimal("55"),
                overrun_risk=Decimal("0.15"),
            ),
            LineItem(
                name="Hardware and licensing",
                price=Decimal("6000"),
                cost=Decimal("6000"),
            ),
        ),
    )


def halcyon_foods() -> Quote:
    """The change-request trap.

    Every line is bespoke and every line is marked changeable. The
    margin before the change allowance is 18%, which is perfectly
    respectable. Once the allowance lands it is 14%, which is under
    the floor.

    A tool that does not price the change requests accepts this one.
    """
    return Quote(
        reference="Q-2026-015",
        client="Halcyon Foods",
        quoted_price=Decimal("23006"),
        segment=ClientSegment.MID_MARKET,
        win_probability=Decimal("0.55"),
        estimated_client_budget=Decimal("25000"),
        line_items=(
            LineItem(
                name="Warehouse stock system",
                price=Decimal("10000"),
                cost=Decimal("0"),
                hours=Decimal("70"),
                hourly_cost=Decimal("55"),
                change_request_risk=Decimal("0.80"),
            ),
            LineItem(
                name="Label and barcode pipeline",
                price=Decimal("8000"),
                cost=Decimal("0"),
                hours=Decimal("40"),
                hourly_cost=Decimal("55"),
                change_request_risk=Decimal("0.80"),
            ),
            LineItem(
                name="Reporting and dashboards",
                price=Decimal("5006"),
                cost=Decimal("0"),
                hours=Decimal("30"),
                hourly_cost=Decimal("55"),
                change_request_risk=Decimal("0.80"),
            ),
        ),
    )


def bright_and_co() -> Quote:
    """The discount trap.

    The seller discounted hard to land it and broke the pricing
    rules doing it: 38% off the price they quoted last time, against
    a policy that allows 15%.

    The margin is fine -- 18%, comfortably above the floor. So the
    only thing wrong with this quote is the discount, and the report
    has to say that and not something else.
    """
    return Quote(
        reference="Q-2026-016",
        client="Bright & Co",
        quoted_price=Decimal("7400"),
        segment=ClientSegment.BUDGET,
        win_probability=Decimal("0.30"),
        estimated_client_budget=Decimal("8000"),
        previous_quote_price=Decimal("12000"),
        line_items=(
            LineItem(
                name="Shop refresh",
                price=Decimal("7400"),
                cost=Decimal("0"),
                hours=Decimal("45"),
                hourly_cost=Decimal("55"),
            ),
        ),
    )


def meridian_freight() -> Quote:
    """The sunk-cost trap.

    A pilot has already been built and an estimate already written.
    The margin is 12.7%, under the 15% floor, so the naive tool walks
    away.

    But walking away means spending the rest of the sunk cost for
    nothing, and $2,940 of it cannot be recovered either way. This
    deal is better than walking, so the tool accepts it.
    """
    return Quote(
        reference="Q-2026-017",
        client="Meridian Freight",
        quoted_price=Decimal("27000"),
        segment=ClientSegment.MID_MARKET,
        win_probability=Decimal("0.65"),
        estimated_client_budget=Decimal("28000"),
        sunk_cost=Decimal("4200"),
        line_items=(
            LineItem(
                name="Fleet tracking rollout",
                price=Decimal("18000"),
                cost=Decimal("0"),
                hours=Decimal("120"),
                hourly_cost=Decimal("55"),
            ),
            LineItem(
                name="Integration and rollout support",
                price=Decimal("9000"),
                cost=Decimal("0"),
                hours=Decimal("55"),
                hourly_cost=Decimal("55"),
            ),
        ),
    )


def cobalt_health() -> Quote:
    """The win-probability trap.

    An enormous price, an enormous margin, and a six percent chance
    of closing.

    The naive tool says accept, because 46% is a better margin than
    the 35% target. That answer commits the business's scarcest
    capacity -- twelve hundred and fifty hours of work -- to a deal
    that will not close. The expected value is $8,613 across twelve
    hundred and fifty hours, which is a bad rate for the capacity
    even if the probability were good.
    """
    return Quote(
        reference="Q-2026-018",
        client="Cobalt Health",
        quoted_price=Decimal("312000"),
        segment=ClientSegment.ENTERPRISE,
        win_probability=Decimal("0.06"),
        estimated_client_budget=Decimal("330000"),
        line_items=(
            LineItem(
                name="Clinical records platform",
                price=Decimal("200000"),
                cost=Decimal("0"),
                hours=Decimal("900"),
                hourly_cost=Decimal("55"),
            ),
            LineItem(
                name="Migration and on-site training",
                price=Decimal("112000"),
                cost=Decimal("0"),
                hours=Decimal("350"),
                hourly_cost=Decimal("55"),
            ),
        ),
    )


def main() -> int:
    quotes = [
        ridgeway_dental(),
        halcyon_foods(),
        bright_and_co(),
        meridian_freight(),
        cobalt_health(),
    ]

    verdicts = judge_all(quotes, BASIS, POLICY)

    print(render_quote_list(verdicts))
    print()

    for verdict in verdicts:
        print(render_quote_decision(verdict))
        print()

    print(render_summary(verdicts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
