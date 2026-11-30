"""The demo: a book of contracts coming up for renewal.

A building supplies merchant has twelve contracts. It has never had a
process for watching them, so some of them have renewed themselves at a
higher price without anybody noticing, and one is about to.

The scenario has every case that matters:

- a contract whose notice deadline has already passed, so it has
  renewed itself and the only thing left is to ask for a shorter
  notice next time
- a contract due within a fortnight
- a contract renewing far more than the market would give, where the
  supplier will not move and the buyer has to decide whether to stay
- a contract that cannot be left at the end of the term
- a contract that takes longer to switch away from than there is time
  to do it in
- a contract below the value worth spending a meeting on
"""

from __future__ import annotations

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from renewal import (  # noqa: E402
    Contract,
    RenewalPolicy,
    render_actions,
    render_detail,
    render_summary,
    render_watch,
    watch,
)

AS_OF = date(2026, 11, 30)

POLICY = RenewalPolicy(
    target_decision_days=60,
    acceptable_over_market=Decimal("0.05"),
    walk_away_increase=Decimal("0.15"),
    minimum_value=Decimal("5000.00"),
)


def build_contracts() -> list[Contract]:
    """The book."""
    return [
        Contract(
            supplier="Marchmont Contracts",
            service="delivery and haulage",
            current_annual_cost=Decimal("48000.00"),
            renews_on=date(2027, 1, 15),
            notice_days=60,
            expected_increase=Decimal("0.08"),
            market_price=Decimal("46000.00"),
            can_exit=True,
            exit_cost=Decimal("0"),
            switching_days=30,
            service_score=88.0,
        ),
        Contract(
            supplier="Whitlock Fixings",
            service="site consumables",
            current_annual_cost=Decimal("21500.00"),
            renews_on=date(2026, 12, 8),
            notice_days=30,
            expected_increase=Decimal("0.06"),
            market_price=Decimal("19800.00"),
            can_exit=True,
            exit_cost=Decimal("0"),
            switching_days=21,
            service_score=92.0,
        ),
        Contract(
            supplier="Kestrel Freight",
            service="out-of-hours pallet delivery",
            current_annual_cost=Decimal("14200.00"),
            renews_on=date(2026, 12, 20),
            notice_days=30,
            expected_increase=Decimal("0.04"),
            market_price=None,
            can_exit=True,
            exit_cost=Decimal("0"),
            switching_days=14,
            service_score=85.0,
        ),
        Contract(
            supplier="Redfern Hardware",
            service="timber and sheet goods",
            current_annual_cost=Decimal("96000.00"),
            renews_on=date(2027, 3, 1),
            notice_days=90,
            expected_increase=Decimal("0.12"),
            market_price=Decimal("74000.00"),
            can_exit=True,
            exit_cost=Decimal("1200.00"),
            switching_days=45,
            service_score=74.0,
        ),
        Contract(
            supplier="Harbour Metals",
            service="steel stockholding",
            current_annual_cost=Decimal("38000.00"),
            renews_on=date(2027, 2, 14),
            notice_days=60,
            expected_increase=Decimal("0.07"),
            market_price=Decimal("36000.00"),
            can_exit=False,
            exit_cost=Decimal("0"),
            switching_days=60,
            service_score=90.0,
        ),
        Contract(
            supplier="Corrigan Engineering",
            service="plant maintenance",
            current_annual_cost=Decimal("27500.00"),
            renews_on=date(2026, 12, 1),
            notice_days=60,
            expected_increase=Decimal("0.05"),
            market_price=None,
            can_exit=True,
            exit_cost=Decimal("0"),
            switching_days=60,
            service_score=86.0,
        ),
        Contract(
            supplier="Pelham Textiles",
            service="protective clothing",
            current_annual_cost=Decimal("3200.00"),
            renews_on=date(2027, 1, 31),
            notice_days=30,
            expected_increase=Decimal("0.05"),
            market_price=None,
            can_exit=True,
            exit_cost=Decimal("0"),
            switching_days=7,
            service_score=80.0,
        ),
        Contract(
            supplier="Elm Street Glass",
            service="glazing",
            current_annual_cost=Decimal("8900.00"),
            renews_on=date(2027, 4, 1),
            notice_days=45,
            expected_increase=Decimal("0.03"),
            market_price=Decimal("8500.00"),
            can_exit=True,
            exit_cost=Decimal("0"),
            switching_days=30,
            service_score=88.0,
        ),
        Contract(
            supplier="Dunmore Vets",
            service="staff health scheme",
            current_annual_cost=Decimal("6400.00"),
            renews_on=date(2026, 12, 31),
            notice_days=31,
            expected_increase=Decimal("0.02"),
            market_price=Decimal("6200.00"),
            can_exit=True,
            exit_cost=Decimal("0"),
            switching_days=30,
            service_score=95.0,
        ),
        Contract(
            supplier="Northgate Timber",
            service="softwood and sheet",
            current_annual_cost=Decimal("52000.00"),
            renews_on=date(2027, 2, 1),
            notice_days=60,
            expected_increase=Decimal("0.05"),
            market_price=Decimal("51000.00"),
            can_exit=True,
            exit_cost=Decimal("0"),
            switching_days=30,
            service_score=90.0,
        ),
        Contract(
            supplier="Bexley Foundry",
            service="castings",
            current_annual_cost=Decimal("7400.00"),
            renews_on=date(2027, 5, 1),
            notice_days=60,
            expected_increase=Decimal("0.04"),
            market_price=None,
            can_exit=True,
            exit_cost=Decimal("0"),
            switching_days=60,
            service_score=70.0,
        ),
        Contract(
            supplier="Marchmont Facilities",
            service="office cleaning",
            current_annual_cost=Decimal("4100.00"),
            renews_on=date(2027, 1, 31),
            notice_days=30,
            expected_increase=Decimal("0.05"),
            market_price=None,
            can_exit=True,
            exit_cost=Decimal("0"),
            switching_days=7,
            service_score=82.0,
        ),
    ]


def main() -> None:
    contracts = build_contracts()
    the_watch = watch(contracts, policy=POLICY, as_of=AS_OF)

    print(render_summary(the_watch))
    print(render_watch(the_watch))
    print(render_actions(the_watch))

    urgent = [a for a in the_watch.contracts if a.urgency.days_to_deadline <= 14]
    if urgent:
        print(render_detail(the_watch, urgent[0]))


if __name__ == "__main__":
    main()
