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

    def test_the_queue_totals_the_cost_of_the_exchange_rates(self):
        """The fee is not the cost.

        A queue that totals only the fees says the day's cost is a
        few pounds when it is tens. The bank is quoting what the
        customer pays, and the spread is the largest part of it.
        """
        results = (route_payment(a_payment(), ROUTES, CORRIDORS, quotes()),)
        report = render_queue(results)

        spread_lines = [
            line for line in report.splitlines() if "Cost of the exchange rates" in line
        ]
        assert len(spread_lines) == 1
        expected = f"{results[0].chosen.spread_cost:,.2f}"
        assert expected in spread_lines[0]
        assert "Total cost to the customers" in report

    def test_the_queue_total_cost_is_more_than_the_total_fees(self):
        """The two totals are separate and the cost is the larger one."""
        results = (route_payment(a_payment(), ROUTES, CORRIDORS, quotes()),)
        report = render_queue(results)

        fee_line = next(
            line for line in report.splitlines() if "Total fees charged" in line
        )
        cost_line = next(
            line for line in report.splitlines() if "Total cost to the customers" in line
        )
        fee = float(fee_line.split()[-1].replace(",", ""))
        cost = float(cost_line.split()[-1].replace(",", ""))
        assert cost > fee

    def test_the_queue_shows_the_total_cost_of_each_payment(self):
        """Each row has to carry the cost, not just the fee."""
        results = (route_payment(a_payment(), ROUTES, CORRIDORS, quotes()),)
        report = render_queue(results)
        assert "TOTAL" in report

    def test_the_queue_row_carries_the_real_total_cost(self):
        """The row figure is the total cost, not the fee.

        The assertion is on the row, because the fee appears in the
        same row and looking for the number anywhere in the report
        would pass either way.
        """
        results = (route_payment(a_payment(), ROUTES, CORRIDORS, quotes()),)
        report = render_queue(results)

        chosen = results[0].chosen
        row_lines = [
            line
            for line in report.splitlines()
            if line.strip().startswith("REM-001")
        ]
        assert len(row_lines) == 1
        assert f"{chosen.total_cost:,.2f}" in row_lines[0]
        assert f"{chosen.fee:,.2f}" in row_lines[0]


class TestWhatItCosts:
    """The section that says what the payment really costs."""

    def _a_result(self, **kwargs):
        payment = a_payment(**kwargs)
        return route_payment(payment, ROUTES, CORRIDORS, quotes())

    def test_the_report_shows_the_total_cost(self):
        result = self._a_result()
        report = render_result(result)
        assert "WHAT IT COSTS" in report
        assert "Total cost" in report

    def test_the_total_cost_shown_is_the_real_total_cost(self):
        """The figure has to be the one the customer pays.

        Not the fee. The assertion is on the line, because the fee
        appears on a line of its own and looking for the number
        anywhere in the report would pass either way.
        """
        result = self._a_result()
        report = render_result(result)

        total_lines = [
            line for line in report.splitlines() if line.strip().startswith("Total cost")
        ]
        assert len(total_lines) == 1
        expected = f"{result.chosen.total_cost:,.2f}"
        assert expected in total_lines[0]

    def test_the_cost_of_the_exchange_rate_is_shown_on_its_own(self):
        """The spread is the part that is invisible on the statement.

        It is charged in the amount the recipient receives, so it
        never appears on a fee schedule. It has to be named, and the
        figure on the line has to be the real one.
        """
        result = self._a_result()
        report = render_result(result)

        spread_lines = [
            line
            for line in report.splitlines()
            if line.strip().startswith("Cost of the exchange rate")
        ]
        assert len(spread_lines) == 1
        assert f"{result.chosen.spread_cost:,.2f}" in spread_lines[0]

    def test_the_report_explains_that_the_spread_is_not_on_the_statement(self):
        result = self._a_result()
        report = render_result(result)
        assert "not charged" in report
        assert "on the statement" in report

    def test_the_alternatives_table_shows_the_total_cost(self):
        """The routes that were not chosen are shown with their real cost.

        A customer who sees a table of fees has no way to know that
        the route with the lower fee costs more.
        """
        result = route_payment(
            a_payment(destination_country="DE"),
            ROUTES,
            CORRIDORS,
            quotes(),
        )
        report = render_result(result)
        assert "TOTAL COST" in report

    def test_the_alternatives_table_carries_the_real_total_cost(self):
        """The table has to show the cost, not the fee."""
        result = route_payment(
            a_payment(destination_country="DE"),
            ROUTES,
            CORRIDORS,
            quotes(),
        )
        report = render_result(result)

        for other in result.alternatives:
            row = [
                line for line in report.splitlines() if other.route.name in line
            ]
            assert row, other.route.name
            assert f"{other.total_cost:,.2f}" in row[0]

    def test_the_rate_spread_shown_is_the_one_that_was_charged(self):
        """The spread on the report is the spread that was charged.

        The bank takes a spread on the rate it quotes, and the route
        takes its own margin on top. The customer pays both, so the
        number on the report has to be the sum. Showing the route's
        margin alone understates it.

        The quote below carries a spread of its own so that the two
        are not the same number.
        """
        rate_with_spread = {
            "GBP/EUR": FxQuote(pair="GBP/EUR", rate=1.1680, spread=0.0040)
        }
        result = route_payment(
            a_payment(destination_country="DE"), ROUTES, CORRIDORS, rate_with_spread
        )
        report = render_result(result)

        chosen = result.chosen
        spread_lines = [
            line for line in report.splitlines() if line.strip().startswith("Rate spread")
        ]
        assert len(spread_lines) == 1
        assert f"{chosen.fx_spread:.2%}" in spread_lines[0]
        # The route's own margin is smaller than what was charged.
        assert chosen.fx_spread > chosen.route.fx_spread

    def test_a_payment_with_no_route_has_no_cost_section(self):
        payment = a_payment(destination_country="RU")
        result = route_payment(payment, ROUTES, CORRIDORS, quotes())
        report = render_result(result)
        assert "WHAT IT COSTS" not in report


class TestThePageWidth:
    """Every line has to fit the page.

    A report is read on a page. A line that runs off the right of it
    is a line the reader loses the end of, and the reasons a route
    was rejected are the part that matters.
    """

    def _every_report(self) -> list[str]:
        payments = (
            a_payment(payment_id="REM-001"),
            a_payment(
                payment_id="REM-002",
                destination_country="IN",
                receive_currency="INR",
                amount=120_000.0,
            ),
            a_payment(payment_id="REM-003", destination_country="RU"),
            a_payment(payment_id="REM-004", destination_country="MX", receive_currency="MXN"),
            a_payment(payment_id="REM-005", destination_country="VN", receive_currency="VND"),
        )
        results = tuple(
            route_payment(payment, ROUTES, CORRIDORS, quotes()) for payment in payments
        )
        reports = [render_result(result) for result in results]
        reports.append(render_queue(results))
        return reports

    def test_no_report_is_wider_than_the_page(self):
        for report in self._every_report():
            for line in report.splitlines():
                assert len(line) <= 78, f"line is {len(line)} wide: {line!r}"

    def test_a_long_route_name_does_not_push_the_page_out(self):
        """A route name too long for its column is cut, not pushed out."""
        result = route_payment(
            a_payment(
                destination_country="MX",
                receive_currency="MXN",
            ),
            ROUTES,
            CORRIDORS,
            quotes(),
        )
        report = render_result(result)
        for line in report.splitlines():
            assert len(line) <= 78, f"line is {len(line)} wide: {line!r}"
