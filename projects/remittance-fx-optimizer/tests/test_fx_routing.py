"""The routing engine: business days, pricing and the choice of route."""

from __future__ import annotations

from datetime import date

import pytest

from remittance_fx_optimizer import (
    Corridor,
    CorridorStatus,
    DeliverySpeed,
    FxQuote,
    Payment,
    PaymentRail,
    PayoutMethod,
    Route,
    RoutingPolicy,
    ServiceTier,
    business_days_between,
    price_route,
    route_batch,
    route_payment,
)
from remittance_fx_optimizer.routing import _arrival_date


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


def a_route(**kwargs) -> Route:
    defaults = dict(
        name="Test route",
        rail=PaymentRail.SWIFT,
        tier=ServiceTier.STANDARD,
        payout_method=PayoutMethod.BANK_ACCOUNT,
        percentage_fee=0.001,
        fixed_fee=10.0,
        fx_spread=0.005,
        delivery_speed=DeliverySpeed.TWO_TO_THREE_DAYS,
        max_amount=500_000.0,
    )
    defaults.update(kwargs)
    return Route(**defaults)


def the_corridor(**kwargs) -> tuple[Corridor, ...]:
    defaults = dict(
        country="DE",
        country_name="Germany",
        currency="EUR",
        available_routes=("Test route",),
    )
    defaults.update(kwargs)
    return (Corridor(**defaults),)


def the_quote(**kwargs) -> dict[str, FxQuote]:
    defaults = dict(pair="GBP/EUR", rate=1.1680)
    defaults.update(kwargs)
    return {"GBP/EUR": FxQuote(**defaults)}


class TestBusinessDays:
    def test_the_same_day_is_zero_days(self):
        assert business_days_between(date(2026, 11, 30), date(2026, 11, 30)) == 0

    def test_the_next_weekday_is_one_day(self):
        assert business_days_between(date(2026, 11, 30), date(2026, 12, 1)) == 1

    def test_the_weekend_does_not_count(self):
        # Friday to Monday is one business day.
        friday = date(2026, 11, 27)
        monday = date(2026, 11, 30)
        assert business_days_between(friday, monday) == 1

    def test_a_backwards_range_is_zero(self):
        assert business_days_between(date(2026, 12, 1), date(2026, 11, 30)) == 0


class TestArrival:
    def test_a_same_day_route_arrives_on_the_day(self):
        assert _arrival_date(date(2026, 11, 30), DeliverySpeed.SAME_DAY) == date(
            2026, 11, 30
        )

    def test_a_same_day_route_moves_off_a_weekend(self):
        saturday = date(2026, 11, 28)
        assert _arrival_date(saturday, DeliverySpeed.SAME_DAY) == date(2026, 11, 30)

    def test_a_next_day_route_skips_the_weekend(self):
        friday = date(2026, 11, 27)
        assert _arrival_date(friday, DeliverySpeed.NEXT_DAY) == date(2026, 11, 30)

    def test_a_three_to_five_day_route_takes_four_business_days(self):
        monday = date(2026, 11, 30)
        assert _arrival_date(monday, DeliverySpeed.THREE_TO_FIVE_DAYS) == date(
            2026, 12, 4
        )


class TestPriceRoute:
    def test_the_fee_is_the_fixed_fee_plus_the_percentage(self):
        route = a_route(percentage_fee=0.001, fixed_fee=10.0)
        quote = price_route(
            route, a_payment(amount=10_000.0), the_quote()["GBP/EUR"], RoutingPolicy()
        )
        assert quote.fee == pytest.approx(20.0)

    def test_the_route_spread_reduces_the_amount_received(self):
        route = a_route(fx_spread=0.01)
        quote = price_route(
            route, a_payment(amount=10_000.0), the_quote()["GBP/EUR"], RoutingPolicy()
        )
        assert quote.receive_amount == pytest.approx(10_000 * 1.1680 * 0.99, rel=1e-4)

    def test_a_route_that_arrives_late_is_rejected(self):
        route = a_route(delivery_speed=DeliverySpeed.FIVE_PLUS_DAYS)
        payment = a_payment(
            send_date=date(2026, 11, 30),
            required_by=date(2026, 12, 1),
            urgency=DeliverySpeed.FIVE_PLUS_DAYS,
        )
        quote = price_route(route, payment, the_quote()["GBP/EUR"], RoutingPolicy())
        assert not quote.is_usable
        assert "after the" in quote.disqualification

    def test_a_late_route_is_allowed_when_the_policy_says_so(self):
        route = a_route(delivery_speed=DeliverySpeed.FIVE_PLUS_DAYS)
        payment = a_payment(
            send_date=date(2026, 11, 30),
            required_by=date(2026, 12, 1),
            urgency=DeliverySpeed.FIVE_PLUS_DAYS,
        )
        quote = price_route(
            route, payment, the_quote()["GBP/EUR"], RoutingPolicy(allow_late=True)
        )
        assert quote.is_usable

    def test_a_route_that_is_too_slow_for_the_urgency_is_rejected(self):
        route = a_route(delivery_speed=DeliverySpeed.FIVE_PLUS_DAYS)
        payment = a_payment(urgency=DeliverySpeed.NEXT_DAY)
        quote = price_route(route, payment, the_quote()["GBP/EUR"], RoutingPolicy())
        assert not quote.is_usable
        assert "slower than" in quote.disqualification

    def test_a_route_that_cannot_carry_the_amount_is_rejected(self):
        route = a_route(max_amount=5_000.0)
        quote = price_route(
            route, a_payment(amount=10_000.0), the_quote()["GBP/EUR"], RoutingPolicy()
        )
        assert not quote.is_usable
        assert "at most" in quote.disqualification

    def test_a_route_below_its_minimum_is_rejected(self):
        route = a_route(min_amount=50_000.0)
        quote = price_route(
            route, a_payment(amount=10_000.0), the_quote()["GBP/EUR"], RoutingPolicy()
        )
        assert not quote.is_usable

    def test_a_route_with_the_wrong_payout_method_is_rejected(self):
        route = a_route(payout_method=PayoutMethod.CARD)
        payment = a_payment(payout_method=PayoutMethod.BANK_ACCOUNT)
        quote = price_route(route, payment, the_quote()["GBP/EUR"], RoutingPolicy())
        assert not quote.is_usable
        assert "does not match" in quote.disqualification

    def test_a_spread_above_the_policy_is_rejected(self):
        route = a_route(fx_spread=0.05)
        quote = price_route(route, a_payment(), the_quote()["GBP/EUR"], RoutingPolicy())
        assert not quote.is_usable
        assert "spread" in quote.disqualification

    def test_a_fee_above_the_policy_is_rejected(self):
        route = a_route(fixed_fee=900.0)
        quote = price_route(route, a_payment(), the_quote()["GBP/EUR"], RoutingPolicy())
        assert not quote.is_usable
        assert "fee" in quote.disqualification

    def test_a_rejected_route_is_still_priced(self):
        # A rejection with no price on it tells the customer nothing.
        route = a_route(max_amount=1.0)
        quote = price_route(
            route, a_payment(amount=10_000.0), the_quote()["GBP/EUR"], RoutingPolicy()
        )
        assert quote.fee > 0
        assert quote.receive_amount > 0


class TestRoutePayment:
    def test_the_only_usable_route_is_chosen(self):
        result = route_payment(
            a_payment(), (a_route(),), the_corridor(), the_quote()
        )
        assert result.has_route
        assert result.chosen.route.name == "Test route"

    def test_a_closed_corridor_has_no_route(self):
        corridor = the_corridor(
            status=CorridorStatus.CLOSED,
            reason="Sanctions.",
        )
        result = route_payment(a_payment(), (a_route(),), corridor, the_quote())
        assert not result.has_route
        assert any("closed" in note for note in result.notes)

    def test_the_reason_a_corridor_is_closed_is_given(self):
        corridor = the_corridor(
            status=CorridorStatus.CLOSED,
            reason="Sanctions.",
        )
        result = route_payment(a_payment(), (a_route(),), corridor, the_quote())
        assert any("Sanctions" in note for note in result.notes)

    def test_an_unknown_country_has_no_route(self):
        corridor = the_corridor(country="FR")
        result = route_payment(
            a_payment(destination_country="DE"), (a_route(),), corridor, the_quote()
        )
        assert not result.has_route

    def test_a_missing_rate_has_no_route(self):
        result = route_payment(a_payment(), (a_route(),), the_corridor(), {})
        assert not result.has_route
        assert any("no rate" in note for note in result.notes)

    def test_an_amount_outside_the_policy_has_no_route(self):
        result = route_payment(
            a_payment(amount=1_000_000.0),
            (a_route(),),
            the_corridor(),
            the_quote(),
            RoutingPolicy(max_payment=500_000.0),
        )
        assert not result.has_route
        assert any("outside the range" in note for note in result.notes)

    def test_a_corridor_with_no_matching_route_has_no_route(self):
        result = route_payment(
            a_payment(),
            (a_route(serves=("IN",)),),
            the_corridor(),
            the_quote(),
        )
        assert not result.has_route
        assert any("No route" in note for note in result.notes)

    def test_a_route_for_the_wrong_currency_is_not_considered(self):
        result = route_payment(
            a_payment(),
            (a_route(currencies=("INR",)),),
            the_corridor(),
            the_quote(),
        )
        assert not result.has_route

    def test_the_cheapest_route_that_arrives_in_time_wins(self):
        expensive = a_route(
            name="Expensive fast route",
            fixed_fee=50.0,
            fx_spread=0.005,
            delivery_speed=DeliverySpeed.NEXT_DAY,
        )
        cheap = a_route(
            name="Cheap slow route",
            fixed_fee=1.0,
            fx_spread=0.006,
            delivery_speed=DeliverySpeed.THREE_TO_FIVE_DAYS,
        )
        corridor = (
            Corridor(
                country="DE",
                country_name="Germany",
                currency="EUR",
                available_routes=("Expensive fast route", "Cheap slow route"),
            ),
        )
        result = route_payment(
            a_payment(urgency=DeliverySpeed.THREE_TO_FIVE_DAYS),
            (expensive, cheap),
            corridor,
            the_quote(),
        )
        assert result.chosen.route.name == "Cheap slow route"

    def test_a_fast_route_is_not_bought_unless_it_is_needed(self):
        # The customer gave a deadline, not a preference for speed.
        fast = a_route(
            name="Fast route",
            fixed_fee=40.0,
            fx_spread=0.005,
            delivery_speed=DeliverySpeed.NEXT_DAY,
        )
        slow = a_route(
            name="Slow route",
            fixed_fee=1.0,
            fx_spread=0.006,
            delivery_speed=DeliverySpeed.THREE_TO_FIVE_DAYS,
        )
        corridor = (
            Corridor(
                country="DE",
                country_name="Germany",
                currency="EUR",
                available_routes=("Fast route", "Slow route"),
            ),
        )
        result = route_payment(
            a_payment(urgency=DeliverySpeed.THREE_TO_FIVE_DAYS),
            (fast, slow),
            corridor,
            the_quote(),
        )
        assert result.chosen.route.name == "Slow route"

    def test_a_faster_route_wins_when_the_deadline_needs_it(self):
        fast = a_route(
            name="Fast route",
            fixed_fee=40.0,
            fx_spread=0.005,
            delivery_speed=DeliverySpeed.NEXT_DAY,
        )
        slow = a_route(
            name="Slow route",
            fixed_fee=1.0,
            fx_spread=0.006,
            delivery_speed=DeliverySpeed.THREE_TO_FIVE_DAYS,
        )
        corridor = (
            Corridor(
                country="DE",
                country_name="Germany",
                currency="EUR",
                available_routes=("Fast route", "Slow route"),
            ),
        )
        result = route_payment(
            a_payment(
                urgency=DeliverySpeed.NEXT_DAY,
                required_by=date(2026, 12, 1),
            ),
            (fast, slow),
            corridor,
            the_quote(),
        )
        assert result.chosen.route.name == "Fast route"

    def test_the_alternatives_are_listed(self):
        second = a_route(name="Second route", fixed_fee=20.0)
        corridor = (
            Corridor(
                country="DE",
                country_name="Germany",
                currency="EUR",
                available_routes=("Test route", "Second route"),
            ),
        )
        result = route_payment(
            a_payment(), (a_route(), second), corridor, the_quote()
        )
        assert len(result.alternatives) == 1

    def test_the_rejected_routes_are_listed_with_their_reason(self):
        bad = a_route(name="Bad route", max_amount=1.0)
        corridor = (
            Corridor(
                country="DE",
                country_name="Germany",
                currency="EUR",
                available_routes=("Test route", "Bad route"),
            ),
        )
        result = route_payment(
            a_payment(), (a_route(), bad), corridor, the_quote()
        )
        assert len(result.rejected) == 1
        assert result.rejected[0].disqualification


class TestRouteBatch:
    def test_every_payment_is_routed(self):
        results = route_batch(
            (
                a_payment(payment_id="REM-001"),
                a_payment(payment_id="REM-002"),
            ),
            (a_route(),),
            the_corridor(),
            the_quote(),
        )
        assert len(results) == 2
        assert all(r.has_route for r in results)


class TestWhatARouteReallyCosts:
    """The total cost is the fee plus what the exchange rate takes.

    A route that charges nothing is not free. The spread is charged
    in the amount the recipient receives, and it is the larger part of
    the cost on almost every route.
    """

    def test_the_total_cost_is_the_fee_plus_the_spread(self):
        # The route charges 10.00 and takes 0.5% of the rate. On
        # 10,000 at 1.1680 that spread is worth about 42.74.
        quote = price_route(
            a_route(fixed_fee=10.0, percentage_fee=0.0, fx_spread=0.005),
            a_payment(amount=10_000.0),
            the_quote()["GBP/EUR"],
            RoutingPolicy(),
        )
        assert quote.fee == pytest.approx(10.0)
        assert quote.spread_cost == pytest.approx(10_000 - 10_000 * 0.995, rel=1e-3)
        assert quote.total_cost == pytest.approx(quote.fee + quote.spread_cost)

    def test_the_total_cost_is_not_the_fee(self):
        """The number the customer is quoted has to be the real one.

        On a local rail the fee is a few pounds and the spread is
        tens. Reporting the fee alone understates the cost by most
        of its size, and the customer reconciles against the number
        they were given.
        """
        quote = price_route(
            a_route(fixed_fee=4.50, percentage_fee=0.0, fx_spread=0.0035),
            a_payment(amount=8_500.0, receive_currency="INR"),
            FxQuote(pair="GBP/INR", rate=106.40),
            RoutingPolicy(),
        )
        assert quote.total_cost > quote.fee * 5

    def test_a_route_with_no_fee_is_not_free(self):
        """A zero-fee route still has a spread, and it still costs."""
        quote = price_route(
            a_route(fixed_fee=0.0, percentage_fee=0.0, fx_spread=0.0025),
            a_payment(amount=10_000.0),
            the_quote()["GBP/EUR"],
            RoutingPolicy(),
        )
        assert quote.fee == 0.0
        assert quote.total_cost > 0.0

    def test_the_result_reports_the_real_total_cost(self):
        result = route_payment(
            a_payment(amount=10_000.0), (a_route(),), the_corridor(), the_quote()
        )
        assert result.cheapest == pytest.approx(result.chosen.total_cost)
        assert result.cheapest > result.chosen.fee

    def test_the_savings_note_counts_the_spread(self):
        """Two routes with the same fee are not the same price.

        The one with the worse rate costs more, and the note has to
        say so, because that is the whole reason the worse-fee route
        can win.
        """
        good = a_route(name="Good rate", fixed_fee=10.0, fx_spread=0.001)
        bad = a_route(name="Bad rate", fixed_fee=10.0, fx_spread=0.010)
        corridor = (
            Corridor(
                country="DE",
                country_name="Germany",
                currency="EUR",
                available_routes=("Good rate", "Bad rate"),
            ),
        )
        result = route_payment(
            a_payment(), (good, bad), corridor, the_quote()
        )
        assert result.chosen.route.name == "Good rate"
        assert any("less than" in note for note in result.notes)

    def test_the_two_routes_are_not_scored_on_the_fee_alone(self):
        """The cheaper fee does not always win.

        The route with the lower fee has the wider spread, and the
        spread is worth more than the fee difference. Scoring on the
        fee picks the route that costs the customer more.

        Both spreads are inside the policy limit on purpose: if one
        were rejected the other would win by default, and the test
        would pass whether or not the routes were scored on the fee.
        """
        cheap_fee_wide_spread = a_route(
            name="Cheap fee, wide spread",
            fixed_fee=1.0,
            fx_spread=0.014,
        )
        dear_fee_narrow_spread = a_route(
            name="Dear fee, narrow spread",
            fixed_fee=40.0,
            fx_spread=0.002,
        )
        corridor = (
            Corridor(
                country="DE",
                country_name="Germany",
                currency="EUR",
                available_routes=("Cheap fee, wide spread", "Dear fee, narrow spread"),
            ),
        )
        result = route_payment(
            a_payment(amount=10_000.0),
            (cheap_fee_wide_spread, dear_fee_narrow_spread),
            corridor,
            the_quote(),
        )
        assert result.chosen.route.name == "Dear fee, narrow spread"
        # Both were usable, so the choice was made on the cost and
        # not on one of them being rejected.
        assert result.rejected == ()


class TestTheUnidentifiedRecipient:
    """A same-day payout has to know which account to credit.

    An unidentified recipient rules the same-day routes out. It does
    not rule the payment out: a slower route that does not need a
    named account is still a route.
    """

    def _the_routes(self) -> tuple[Route, ...]:
        return (
            a_route(name="Same day", delivery_speed=DeliverySpeed.SAME_DAY, fx_spread=0.001),
            a_route(name="Next day", delivery_speed=DeliverySpeed.NEXT_DAY, fx_spread=0.002),
        )

    def _the_corridor(self) -> tuple[Corridor, ...]:
        return (
            Corridor(
                country="DE",
                country_name="Germany",
                currency="EUR",
                available_routes=("Same day", "Next day"),
            ),
        )

    def test_a_same_day_route_is_not_used_for_an_unidentified_recipient(self):
        result = route_payment(
            a_payment(recipient_identified=False),
            self._the_routes(),
            self._the_corridor(),
            the_quote(),
        )
        assert result.chosen.route.name == "Next day"

    def test_the_rejection_says_why(self):
        result = route_payment(
            a_payment(recipient_identified=False),
            self._the_routes(),
            self._the_corridor(),
            the_quote(),
        )
        rejected = {r.route.name: r.disqualification for r in result.rejected}
        assert "Same day" in rejected
        assert "identified" in rejected["Same day"]

    def test_an_identified_recipient_still_gets_the_same_day_route(self):
        """The rule must not cost an identified customer their instant rail."""
        result = route_payment(
            a_payment(recipient_identified=True),
            self._the_routes(),
            self._the_corridor(),
            the_quote(),
        )
        assert result.chosen.route.name == "Same day"

    def test_the_payment_is_still_routed(self):
        """An unidentified recipient is a slower route, not no route."""
        result = route_payment(
            a_payment(recipient_identified=False),
            self._the_routes(),
            self._the_corridor(),
            the_quote(),
        )
        assert result.has_route
