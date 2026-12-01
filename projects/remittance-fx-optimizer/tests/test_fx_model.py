"""The data model: the routes, the corridors and the validation."""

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
)
from remittance_fx_optimizer.model import decimal_places_for


def a_payment(**kwargs) -> Payment:
    defaults = dict(
        payment_id="REM-001",
        sender="Halden Precision Engineering",
        recipient="Rheinwerk Maschinen GmbH",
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
        delivery_speed=DeliverySpeed.THREE_TO_FIVE_DAYS,
    )
    defaults.update(kwargs)
    return Route(**defaults)


class TestPayment:
    def test_a_non_positive_amount_is_rejected(self):
        with pytest.raises(ValueError, match="amount must be positive"):
            a_payment(amount=0)
        with pytest.raises(ValueError, match="amount must be positive"):
            a_payment(amount=-1)

    def test_a_payment_that_cannot_arrive_before_it_is_sent_is_rejected(self):
        with pytest.raises(ValueError, match="cannot arrive before it is sent"):
            a_payment(
                send_date=date(2026, 11, 30),
                required_by=date(2026, 11, 29),
            )

    def test_an_empty_payment_id_is_rejected(self):
        with pytest.raises(ValueError, match="payment id cannot be empty"):
            a_payment(payment_id="  ")

    def test_an_empty_recipient_is_rejected(self):
        with pytest.raises(ValueError, match="recipient cannot be empty"):
            a_payment(recipient="")

    def test_a_payment_on_the_deadline_is_allowed(self):
        payment = a_payment(
            send_date=date(2026, 11, 30),
            required_by=date(2026, 11, 30),
        )
        assert payment.required_by == payment.send_date


class TestRoute:
    def test_a_negative_fee_is_rejected(self):
        with pytest.raises(ValueError, match="percentage fee cannot be negative"):
            a_route(percentage_fee=-0.001)
        with pytest.raises(ValueError, match="fixed fee cannot be negative"):
            a_route(fixed_fee=-1)

    def test_a_spread_outside_zero_to_one_is_rejected(self):
        with pytest.raises(ValueError, match="spread must be between 0 and 1"):
            a_route(fx_spread=1.5)
        with pytest.raises(ValueError, match="spread must be between 0 and 1"):
            a_route(fx_spread=-0.1)

    def test_a_minimum_above_the_maximum_is_rejected(self):
        with pytest.raises(ValueError, match="minimum is above the maximum"):
            a_route(min_amount=100.0, max_amount=50.0)

    def test_a_route_that_never_settles_is_rejected(self):
        with pytest.raises(ValueError, match="has to settle on something"):
            a_route(settlement_days=())


class TestCorridor:
    def test_a_closed_corridor_is_not_open(self):
        corridor = Corridor(
            country="RU",
            country_name="Russia",
            currency="USD",
            status=CorridorStatus.CLOSED,
        )
        assert not corridor.is_open()

    def test_a_restricted_corridor_is_still_open(self):
        # Restricted means there is a reason to look, not that the
        # corridor is unusable.
        corridor = Corridor(
            country="NG",
            country_name="Nigeria",
            currency="NGN",
            status=CorridorStatus.RESTRICTED,
            reason="De-risking.",
        )
        assert corridor.is_open()


class TestPolicy:
    def test_an_out_of_range_spread_is_rejected(self):
        with pytest.raises(ValueError, match="maximum spread must be between 0 and 1"):
            RoutingPolicy(max_fx_spread=1.2)

    def test_a_negative_fee_limit_is_rejected(self):
        with pytest.raises(ValueError, match="maximum fee cannot be negative"):
            RoutingPolicy(max_fee=-1)

    def test_a_minimum_above_the_maximum_is_rejected(self):
        with pytest.raises(ValueError, match="minimum payment is above the maximum"):
            RoutingPolicy(min_payment=1000, max_payment=100)


class TestFxQuote:
    def test_the_conversion_takes_the_spread(self):
        quote = FxQuote(pair="GBP/EUR", rate=1.1680, spread=0.01)
        assert quote.convert(1_000) == pytest.approx(1_000 * 1.1680 * 0.99)

    def test_the_amount_is_rounded_to_the_currency(self):
        quote = FxQuote(pair="GBP/VND", rate=31_240.0, decimal_places=0)
        assert quote.convert(4_200) == 131_208_000

    def test_the_spread_is_taken_before_the_rounding(self):
        quote = FxQuote(pair="GBP/VND", rate=31_240.0, spread=0.005, decimal_places=0)
        assert quote.convert(4_200) == 130_551_960


class TestCurrencies:
    def test_the_yen_has_no_minor_unit(self):
        assert decimal_places_for("JPY") == 0

    def test_the_dong_has_no_minor_unit(self):
        assert decimal_places_for("VND") == 0

    def test_a_two_decimal_currency(self):
        assert decimal_places_for("EUR") == 2

    def test_an_unknown_currency_gets_two_decimal_places(self):
        assert decimal_places_for("XYZ") == 2


class TestEnums:
    def test_the_speeds_are_ordered_from_fastest_to_slowest(self):
        ranks = [
            speed.rank
            for speed in (
                DeliverySpeed.SAME_DAY,
                DeliverySpeed.NEXT_DAY,
                DeliverySpeed.TWO_TO_THREE_DAYS,
                DeliverySpeed.THREE_TO_FIVE_DAYS,
                DeliverySpeed.FIVE_PLUS_DAYS,
            )
        ]
        assert ranks == sorted(ranks)

    def test_the_rails_have_labels(self):
        assert PaymentRail.SWIFT.label == "SWIFT"
        assert PaymentRail.LOCAL_CLEARING.label == "Local clearing"

    def test_the_tiers_are_ordered(self):
        assert (
            ServiceTier.ECONOMY.rank
            < ServiceTier.STANDARD.rank
            < ServiceTier.PRIORITY.rank
        )


class TestTheSameDayRule:
    """A same-day payout has to know which account to credit."""

    def test_a_same_day_speed_needs_an_identified_recipient(self):
        assert DeliverySpeed.SAME_DAY.needs_identified_recipient

    def test_the_slower_speeds_do_not(self):
        for speed in (
            DeliverySpeed.NEXT_DAY,
            DeliverySpeed.TWO_TO_THREE_DAYS,
            DeliverySpeed.THREE_TO_FIVE_DAYS,
            DeliverySpeed.FIVE_PLUS_DAYS,
        ):
            assert not speed.needs_identified_recipient, speed
