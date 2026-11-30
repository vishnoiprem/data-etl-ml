"""The reports and the shipped catalogue."""

from __future__ import annotations

from datetime import date

from remittance_fx_optimizer import (
    DeliverySpeed,
    FxQuote,
    Payment,
    PayoutMethod,
    render_queue,
    render_result,
    route_payment,
)
from remittance_fx_optimizer.routes import CORRIDORS, CURRENCIES, FX_QUOTES, ROUTES


def quotes() -> dict[str, FxQuote]:
    return {
        pair: FxQuote(
            pair=pair,
            rate=values["rate"],
            spread=values["spread"],
            decimal_places=CURRENCIES[pair.split("/")[1]].decimal_places,
        )
        for pair, values in FX_QUOTES.items()
    }


def a_payment(**kwargs) -> Payment:
    defaults = dict(
        payment_id="REM-001",
        sender="Sender",
        recipient="Recipient",
        destination_country="DE",
        amount=10_000.0,
        send_currency="GBP",
        receive_currency="EUR",
        send_date=date(2026, 11, 30),
        required_by=date(2026, 12, 5),
        urgency=DeliverySpeed.TWO_TO_THREE_DAYS,
    )
    defaults.update(kwargs)
    return Payment(**defaults)


class TestCatalogue:
    def test_every_route_in_a_corridor_exists(self):
        names = {route.name for route in ROUTES}
        for corridor in CORRIDORS:
            for route_name in corridor.available_routes:
                assert route_name in names, (
                    f"{corridor.country} lists {route_name}, which does not exist"
                )

    def test_no_route_is_listed_twice(self):
        names = [route.name for route in ROUTES]
        assert len(names) == len(set(names))

    def test_every_corridor_has_at_least_one_route(self):
        for corridor in CORRIDORS:
            assert corridor.available_routes, corridor.country

    def test_a_local_route_only_serves_the_country_it_names(self):
        for route in ROUTES:
            if route.serves:
                assert len(route.serves) == 1, route.name

    def test_every_rate_is_for_a_currency_the_model_knows(self):
        for pair in FX_QUOTES:
            send, receive = pair.split("/")
            assert send in CURRENCIES, pair
            assert receive in CURRENCIES, pair

    def test_the_catalogue_covers_the_corridors_it_lists(self):
        corridors = {c.country for c in CORRIDORS}
        assert len(corridors) >= 5


class TestRenderResult:
    def test_the_report_names_the_route_and_the_fee(self):
        result = route_payment(
            a_payment(), ROUTES, CORRIDORS, quotes()
        )
        report = render_result(result)
        assert "REMITTANCE ROUTE" in report
        assert "Fee" in report
        assert result.chosen.route.name in report

    def test_the_report_shows_the_arrival_date(self):
        result = route_payment(a_payment(), ROUTES, CORRIDORS, quotes())
        report = render_result(result)
        assert result.chosen.arrival_date.isoformat() in report

    def test_the_report_shows_the_rate_spread(self):
        result = route_payment(a_payment(), ROUTES, CORRIDORS, quotes())
        report = render_result(result)
        assert "Rate spread" in report

    def test_a_payment_with_no_route_says_why(self):
        payment = a_payment(destination_country="RU")
        result = route_payment(payment, ROUTES, CORRIDORS, quotes())
        report = render_result(result)
        assert "NO ROUTE AVAILABLE" in report
        assert "WHY NOT" in report

    def test_a_cash_out_payment_to_france_is_routed(self):
        # The France corridor has to list the cash out route, or the
        # payment cannot be made at all.
        payment = a_payment(
            destination_country="FR",
            payout_method=PayoutMethod.CASH_OUT,
        )
        result = route_payment(payment, ROUTES, CORRIDORS, quotes())
        assert result.has_route
        assert result.chosen.route.payout_method is PayoutMethod.CASH_OUT

    def test_a_currency_without_a_minor_unit_is_printed_without_one(self):
        payment = a_payment(
            destination_country="VN",
            receive_currency="VND",
            amount=4_200.0,
        )
        result = route_payment(payment, ROUTES, CORRIDORS, quotes())
        report = render_result(result)
        assert "VND" in report
        assert ".00 VND" not in report

    def test_a_payment_too_large_for_the_local_rail_falls_back_to_swift(self):
        # The local rail is cheaper and faster, so it is the route the
        # engine wants. Above its limit it cannot be used at all, and
        # the customer has to be told why it was passed over.
        payment = a_payment(
            destination_country="IN",
            receive_currency="INR",
            amount=120_000.0,
        )
        result = route_payment(payment, ROUTES, CORRIDORS, quotes())
        assert result.has_route
        assert result.chosen.route.rail.value == "swift"

        rejected = {r.route.name: r.disqualification for r in result.rejected}
        local = [name for name in rejected if "IMPS" in name]
        assert local, rejected
        assert "at most" in rejected[local[0]]

        report = render_result(result)
        assert "at most" in report


class TestRenderQueue:
    def test_the_queue_lists_every_payment(self):
        results = route_payment(a_payment(), ROUTES, CORRIDORS, quotes()), route_payment(
            a_payment(payment_id="REM-002", destination_country="RU"),
            ROUTES,
            CORRIDORS,
            quotes(),
        )
        report = render_queue(results)
        assert "REM-001" in report
        assert "REM-002" in report

    def test_the_queue_totals_the_fees(self):
        results = (route_payment(a_payment(), ROUTES, CORRIDORS, quotes()),)
        report = render_queue(results)
        assert "Total fees charged" in report
