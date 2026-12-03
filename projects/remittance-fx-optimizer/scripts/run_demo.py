"""Seven payments, seven corridors, one book of routes.

The payments are chosen to show the decisions the engine has to make:
a euro payment that should go SEPA because it is cheap and fast, a
rupee payment that should go through local clearing, a peso payment
where the customer needs it same day, a payment to a closed corridor,
one that is too large for the local rail, one that has to be paid out
in cash, and one where the only route is too slow.
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from remittance_fx_optimizer import (  # noqa: E402
    DeliverySpeed,
    FxQuote,
    Payment,
    PayoutMethod,
    RoutingPolicy,
    render_queue,
    render_result,
    route_batch,
)
from remittance_fx_optimizer.routes import (  # noqa: E402
    CORRIDORS,
    CURRENCIES,
    FX_QUOTES,
    ROUTES,
)


BASE = date(2026, 11, 30)


def the_payments() -> tuple[Payment, ...]:
    """Seven payments, each showing a different decision."""
    return (
        Payment(
            payment_id="REM-001",
            sender="Halden Precision Engineering",
            recipient="Rheinwerk Maschinen GmbH",
            destination_country="DE",
            amount=45_000.0,
            send_currency="GBP",
            receive_currency="EUR",
            send_date=BASE,
            required_by=BASE + timedelta(days=5),
            urgency=DeliverySpeed.TWO_TO_THREE_DAYS,
        ),
        Payment(
            payment_id="REM-002",
            sender="Okafor Nutrition Consultancy",
            recipient="Chennai Software Services Pvt Ltd",
            destination_country="IN",
            amount=8_500.0,
            send_currency="GBP",
            receive_currency="INR",
            send_date=BASE,
            required_by=BASE + timedelta(days=3),
            urgency=DeliverySpeed.NEXT_DAY,
        ),
        Payment(
            payment_id="REM-003",
            sender="Calder Marine Services",
            recipient="Puerto Vallarta Marine Supply",
            destination_country="MX",
            amount=12_000.0,
            send_currency="GBP",
            receive_currency="MXN",
            send_date=BASE,
            required_by=BASE + timedelta(days=1),
            urgency=DeliverySpeed.NEXT_DAY,
        ),
        Payment(
            payment_id="REM-004",
            sender="Marchetti Events & Catering",
            recipient="Moskva Trading LLC",
            destination_country="RU",
            amount=3_000.0,
            send_currency="GBP",
            receive_currency="USD",
            send_date=BASE,
            required_by=BASE + timedelta(days=10),
            urgency=DeliverySpeed.FIVE_PLUS_DAYS,
        ),
        Payment(
            payment_id="REM-005",
            sender="Brackenhill Textiles",
            recipient="Metro Garments Pvt Ltd",
            destination_country="IN",
            amount=120_000.0,
            send_currency="GBP",
            receive_currency="INR",
            send_date=BASE,
            required_by=BASE + timedelta(days=4),
            urgency=DeliverySpeed.TWO_TO_THREE_DAYS,
        ),
        Payment(
            payment_id="REM-006",
            sender="Ridgeway Groundworks",
            recipient="Barcelona Materials SL",
            destination_country="FR",
            amount=9_000.0,
            send_currency="GBP",
            receive_currency="EUR",
            send_date=BASE,
            required_by=BASE + timedelta(days=3),
            urgency=DeliverySpeed.NEXT_DAY,
            payout_method=PayoutMethod.CASH_OUT,
        ),
        Payment(
            payment_id="REM-007",
            sender="Halden Precision Engineering",
            recipient="Hanoi Precision Ltd",
            destination_country="VN",
            amount=4_200.0,
            send_currency="GBP",
            receive_currency="VND",
            send_date=BASE,
            required_by=BASE + timedelta(days=2),
            urgency=DeliverySpeed.NEXT_DAY,
        ),
        Payment(
            payment_id="REM-008",
            sender="Calder Marine Services",
            recipient="Rosslare Chandlery Ltd",
            destination_country="DE",
            amount=5_000.0,
            send_currency="GBP",
            receive_currency="EUR",
            send_date=BASE,
            required_by=BASE + timedelta(days=1),
            urgency=DeliverySpeed.NEXT_DAY,
            recipient_identified=False,
        ),
    )


def quotes() -> dict[str, FxQuote]:
    """The rates the bank is quoting today."""
    return {
        pair: FxQuote(
            pair=pair,
            rate=values["rate"],
            spread=values["spread"],
            as_of="2026-11-30",
            decimal_places=CURRENCIES[pair.split("/")[1]].decimal_places,
        )
        for pair, values in FX_QUOTES.items()
    }


def main() -> None:
    policy = RoutingPolicy()
    results = route_batch(
        the_payments(), ROUTES, CORRIDORS, quotes(), policy
    )
    for result in results:
        print(render_result(result))
    print(render_queue(results))


if __name__ == "__main__":
    main()
