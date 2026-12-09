"""The engine, tested against the numbers it has to get right.

Each test here pins one thing that is easy to get wrong and that
changes the answer. They are grouped by the mistake they prevent:

- **the wrong weight** -- freight charged on what the goods weigh
  rather than on the space they take up;
- **the wrong base** -- duty charged on the landed cost rather than on
  the CIF, and the SWS charged on the CIF rather than on the BCD;
- **the wrong tax** -- IGST treated as a permanent cost when it is
  creditable;
- **the wrong price** -- one tier of a supplier's ladder quoted as
  "the price", and the platform fee left out of the margin;
- **the wrong size** -- an order size below the supplier's minimum
  priced as though it could be bought.
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))

from indialanded import (  # noqa: E402
    DutyLine,
    DutyStatus,
    FreightLane,
    FreightMode,
    PriceTier,
    SellingPrice,
    SourcingPlan,
    SupplierOffer,
    SupplierTier,
    assess,
    break_even_quantity,
    chargeable_weight_kg,
    cheapest_way_in,
    cif_usd,
    freight_for_air,
    price_needed_for_margin,
    quantity_sweep,
    shipment_cbm,
    verdict_for,
)
from indialanded.engine import _with_duty_rate  # noqa: E402

# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #


def make_offer(
    unit_weight_kg: float = 0.053,
    length_cm: float = 9.5,
    width_cm: float = 9.2,
    height_cm: float = 2.7,
    tiers: tuple[PriceTier, ...] | None = None,
) -> SupplierOffer:
    if tiers is None:
        tiers = (
            PriceTier(SupplierTier.MOQ, 1.20, 20),
            PriceTier(SupplierTier.STANDARD, 0.55, 50),
            PriceTier(SupplierTier.BULK, 0.50, 100),
        )
    return SupplierOffer(
        offer_id="TEST-1",
        source_country="CN",
        product="a test thing",
        tiers=tiers,
        unit_weight_kg=unit_weight_kg,
        length_cm=length_cm,
        width_cm=width_cm,
        height_cm=height_cm,
    )


def make_duty(
    bcd_pct: float = 0.20,
    sws_pct_of_bcd: float = 0.10,
    status: DutyStatus = DutyStatus.CONFIRMED,
    contested: float | None = None,
) -> DutyLine:
    return DutyLine(
        hs_code="9603 90 00",
        description="brushes",
        bcd_pct=bcd_pct,
        sws_pct_of_bcd=sws_pct_of_bcd,
        aidc_pct=0.0,
        igst_pct=0.18,
        status=status,
        contested_bcd_pct=contested,
    )


AIR = FreightLane(lane="CN-IN", mode=FreightMode.AIR, rate_usd=6.20)
SEA = FreightLane(
    lane="CN-IN", mode=FreightMode.SEA_LCL, rate_usd=55.00, fixed_shipment_usd=380.00
)


def make_plan(**overrides) -> SourcingPlan:
    tiers = overrides.pop("tiers", None)
    defaults = dict(
        product="a test thing",
        offer=make_offer(tiers=tiers) if tiers is not None else make_offer(),
        quantity=100,
        lane=AIR,
        duty=make_duty(),
        selling=SellingPrice(price_usd=2.04, platform_fee_pct=0.22, platform="amazon_in"),
    )
    defaults.update(overrides)
    return SourcingPlan(**defaults)


# --------------------------------------------------------------------------- #
# The wrong weight
# --------------------------------------------------------------------------- #


class TestTheChargeableWeight:
    def test_a_light_thing_in_a_big_box_is_a_heavy_thing(self):
        """The volumetric weight wins when the box is bigger than the goods.

        A genuinely boxy product: 50 g of goods in a 20 x 15 x 10 cm
        box. The box is 3 cubic decimetres and measures half a
        kilogram, ten times the weight of what is in it.
        """
        chargeable = chargeable_weight_kg(0.050, 20.0, 15.0, 10.0, 1)
        actual = 0.050
        volumetric = 20.0 * 15.0 * 10.0 / 6000
        assert chargeable == pytest.approx(volumetric)
        assert chargeable == pytest.approx(actual * 10, rel=1e-3)

    def test_a_dense_thing_is_charged_on_its_weight(self):
        """The face brush is dense enough that the goods outweigh the
        box, and the shipment is billed on the 5.30 kg of goods rather
        than the 3.93 kg of boxes."""
        chargeable = chargeable_weight_kg(0.053, 9.5, 9.2, 2.7, 100)
        assert chargeable == pytest.approx(5.3)

    def test_a_heavy_thing_is_charged_on_its_weight(self):
        """The actual weight wins when the goods are heavy."""
        chargeable = chargeable_weight_kg(4.0, 10.0, 10.0, 10.0, 1)
        assert chargeable == pytest.approx(4.0)

    def test_the_volumetric_weight_is_for_the_whole_shipment_not_one_unit(self):
        """A boxy product: 50 g of goods in a 20 x 15 x 10 cm box.

        The volumetric weight of the whole shipment is 50 kg -- ten
        times the weight of the goods in it. Computed on one unit
        only it would be 0.5 kg, and the shipment would be billed on
        the 5 kg of goods instead of the 50 kg of boxes: a tenfold
        error in the freight.
        """
        boxy = chargeable_weight_kg(0.050, 20.0, 15.0, 10.0, 100)
        assert boxy == pytest.approx(50.0)
        one_unit_only = max(0.050 * 100, 20.0 * 15.0 * 10.0 / 6000)
        assert one_unit_only == pytest.approx(5.0)
        assert boxy == pytest.approx(one_unit_only * 10)

    def test_the_chargeable_weight_is_the_greater_of_the_two(self):
        actual = 0.100 * 100
        volumetric = 15.5 * 11.6 * 2.2 * 100 / 6000
        chargeable = chargeable_weight_kg(0.100, 15.5, 11.6, 2.2, 100)
        assert chargeable == pytest.approx(max(actual, volumetric))

    def test_the_shipment_volume_is_in_cubic_metres(self):
        assert shipment_cbm(9.5, 9.2, 2.7, 100) == pytest.approx(0.023598)

    def test_a_shipment_of_nothing_is_not_a_shipment(self):
        with pytest.raises(ValueError):
            chargeable_weight_kg(0.053, 9.5, 9.2, 2.7, 0)


class TestTheFreightBill:
    def test_freight_is_charged_on_the_chargeable_weight(self):
        """Not on the weight on the scale. For a boxy product the
        difference is ten times."""
        plan = make_plan(
            quantity=100,
            offer=make_offer(unit_weight_kg=0.050, length_cm=20.0,
                             width_cm=15.0, height_cm=10.0),
        )
        economics = assess(plan)
        actual_only = plan.offer.unit_weight_kg * 100
        assert economics.total_freight_usd > actual_only * AIR.rate_usd

    def test_freight_per_unit_is_flat_for_a_boxy_product_too(self):
        """Freight per unit does not fall with volume, for any
        product: both the weight and the volume scale with the number
        of units, so the per-unit freight is the same at 100 and at
        1,000.

        What *does* fall with volume is the supplier's unit price, and
        that is where the margin comes from.
        """
        plan = make_plan(
            offer=make_offer(
                unit_weight_kg=0.050, length_cm=20.0, width_cm=15.0, height_cm=10.0,
                tiers=(
                    PriceTier(SupplierTier.MOQ, 1.20, 20),
                    PriceTier(SupplierTier.STANDARD, 0.55, 100),
                    PriceTier(SupplierTier.BULK, 0.50, 1000),
                ),
            ),
        )
        sweep = quantity_sweep(plan)
        freight = {qty: e.freight_per_unit_usd for qty, e in sweep}
        assert freight[1000] == pytest.approx(freight[100], rel=1e-3)
        prices = {qty: e.unit_price_usd for qty, e in sweep}
        assert prices[1000] < prices[100]

    def test_freight_per_unit_is_flat_for_a_dense_product(self):
        """The face brush is billed on its weight at every size, so
        freight per unit does not move. This is why its margin comes
        from the supplier's price ladder rather than from freight."""
        sweep = quantity_sweep(make_plan())
        freight = {qty: e.freight_per_unit_usd for qty, e in sweep}
        assert freight[1000] == pytest.approx(freight[100], rel=1e-3)

    def test_the_shipment_freight_is_the_sum_of_the_units_freight(self):
        economics = assess(make_plan(quantity=100))
        assert economics.total_freight_usd == pytest.approx(
            economics.freight_per_unit_usd * 100, rel=1e-3
        )

    def test_air_freight_is_floored_at_the_minimum_chargeable_weight(self):
        lane = FreightLane(
            lane="CN-IN", mode=FreightMode.AIR, rate_usd=6.20, min_chargeable_kg=45.0
        )
        # 10 units of a tiny thing would be 0.53 kg, but the carrier
        # bills 45 kg.
        assert freight_for_air(lane, 0.53) == pytest.approx(45.0 * 6.20)

    def test_sea_carries_the_fixed_charges_a_small_order_cannot_avoid(self):
        """A 100-unit order does not fill a container and cannot pay
        for a clearance agent."""
        plan = make_plan(quantity=100, lane=SEA)
        economics = assess(plan)
        volume_only = economics.total_freight_usd - SEA.fixed_shipment_usd
        assert volume_only < economics.total_freight_usd
        assert economics.total_freight_usd > SEA.fixed_shipment_usd

    def test_sea_is_more_expensive_per_unit_than_air_on_a_small_order(self):
        """Even though the headline rate is lower."""
        plan = make_plan(quantity=100)
        _, best = cheapest_way_in(plan, (AIR, SEA))
        air_only = assess(replace(plan, lane=AIR))
        sea_only = assess(replace(plan, lane=SEA))
        assert air_only.landed_cost_usd < sea_only.landed_cost_usd
        assert best.landed_cost_usd == pytest.approx(air_only.landed_cost_usd)


# --------------------------------------------------------------------------- #
# The wrong base
# --------------------------------------------------------------------------- #


class TestTheDutyBase:
    def test_duty_is_charged_on_the_cif_and_not_on_the_landed_cost(self):
        """Charging duty on the landed cost is charging duty on duty."""
        plan = make_plan(quantity=100)
        economics = assess(plan)
        cif = cif_usd(plan, economics.total_freight_usd)
        assert economics.duty_per_unit_usd == pytest.approx(
            plan.duty.duty_on(cif) / 100, rel=1e-3
        )
        # Duty on the landed cost would be materially higher.
        on_landed = plan.duty.duty_on(economics.landed_cost_usd * 100) / 100
        assert on_landed > economics.duty_per_unit_usd

    def test_the_sws_is_a_share_of_the_bcd_and_not_of_the_cif(self):
        """10% of the BCD is 2% of the CIF. Taking 10% of the CIF
        overstates it by eight points on every unit."""
        duty = make_duty(bcd_pct=0.20, sws_pct_of_bcd=0.10)
        assert duty.duty_on(100.0) == pytest.approx(20.0 + 2.0)

    def test_the_sws_on_a_duty_line_with_no_bcd_is_nothing(self):
        duty = make_duty(bcd_pct=0.0, sws_pct_of_bcd=0.10)
        assert duty.duty_on(100.0) == pytest.approx(0.0)

    def test_the_aidc_is_added_when_it_is_not_nil(self):
        duty = make_duty(bcd_pct=0.20)
        duty = replace(duty, aidc_pct=0.20)
        assert duty.duty_on(100.0) == pytest.approx(20.0 + 2.0 + 20.0)

    def test_the_igst_is_charged_on_the_cif_plus_the_duty(self):
        duty = make_duty(bcd_pct=0.20)
        assert duty.igst_on(100.0) == pytest.approx((100.0 + 22.0) * 0.18)


class TestTheDutyUncertainty:
    def test_a_contested_rate_is_carried_as_contested(self):
        duty = make_duty(status=DutyStatus.CONTESTED, contested=0.0)
        assert duty.status is DutyStatus.CONTESTED

    def test_the_duty_range_runs_from_low_to_high_whatever_the_order(self):
        """The rate that happens to be stored first is not necessarily
        the lower of the two."""
        from indialanded.engine import duty_range

        duty = make_duty(bcd_pct=0.20, status=DutyStatus.CONTESTED, contested=0.0)
        plan = make_plan(duty=duty)
        low, high = duty_range(plan, 100.0)
        assert low == pytest.approx(0.0)
        assert high == pytest.approx(22.0)
        assert low < high

    def test_a_contested_rate_does_not_block_an_order_that_works_at_both_ends(self):
        """If the margin clears the bar at the worse rate too, the
        uncertainty is not costing the order anything.

        The duty line here stores the *lower* of the two rates, so
        the order looks good at the rate the tool happens to hold --
        and the tool has to look at the other rate before it decides.
        """
        duty = make_duty(bcd_pct=0.0, status=DutyStatus.CONTESTED, contested=0.20)
        plan = make_plan(duty=duty, quantity=1000)
        economics = assess(plan)
        # At the stored (lower) rate the order clears the bar.
        assert economics.margin_pct > 0.25
        # And it clears it at the higher rate too.
        at_high = assess(_with_duty_rate(plan, 0.20))
        assert at_high.margin_pct > 0.25

        verdict = verdict_for(economics, plan)
        assert verdict.go, verdict.blockers

    def test_a_contested_rate_does_not_block_an_order_that_works_at_both_ends_in_reverse(self):
        """The same order, with the *higher* rate stored.

        Which end of the range the tool happens to hold must not
        change the answer: an order that clears the bar at both ends
        is orderable whether the duty line says 0% or 20%.
        """
        duty = make_duty(bcd_pct=0.20, status=DutyStatus.CONTESTED, contested=0.0)
        plan = make_plan(duty=duty, quantity=1000)
        economics = assess(plan)
        assert economics.margin_pct > 0.25
        at_low = assess(_with_duty_rate(plan, 0.0))
        assert at_low.margin_pct > 0.25

        verdict = verdict_for(economics, plan)
        assert verdict.go, verdict.blockers
        assert not verdict.blockers, verdict.blockers

    def test_a_contested_rate_blocks_an_order_that_only_works_at_one_end(self):
        """The order clears the bar at the lower rate and fails at the
        higher one, so which rate turns out to be right decides the
        order -- and the tool says so.

        At $1.60 the margin is 26.2% with no basic duty and 14.8% at
        20%, so the bar is cleared at one end and missed at the other.
        """
        duty = make_duty(status=DutyStatus.CONTESTED, contested=0.0)
        plan = make_plan(duty=duty, quantity=1000,
                          selling=SellingPrice(price_usd=1.60, platform_fee_pct=0.22))
        at_low = assess(_with_duty_rate(plan, 0.0))
        at_high = assess(_with_duty_rate(plan, 0.20))
        assert at_low.margin_pct >= 0.25
        assert at_high.margin_pct < 0.25

        verdict = verdict_for(at_low, plan)
        assert not verdict.go
        assert any("contested" in b for b in verdict.blockers)

    def test_a_contested_rate_is_not_reported_twice(self):
        """When the margin has already failed outright, the contested
        rate is not the reason, and saying so just says the same
        thing twice."""
        duty = make_duty(status=DutyStatus.CONTESTED, contested=0.0)
        # Selling at $1.20 against a $1.08 landed cost fails the margin
        # at both ends of the contested rate, so the contested rate is
        # not what is stopping the order.
        plan = make_plan(
            duty=duty,
            quantity=1000,
            selling=SellingPrice(price_usd=1.20, platform_fee_pct=0.22),
        )
        economics = assess(plan)
        assert economics.margin_pct < 0.25
        verdict = verdict_for(economics, plan)
        assert len(verdict.blockers) == 1
        assert "margin" in verdict.blockers[0]

    def test_an_unknown_rate_blocks_the_order(self):
        plan = make_plan(duty=make_duty(status=DutyStatus.UNKNOWN))
        verdict = verdict_for(assess(plan), plan)
        assert not verdict.go
        assert any("not established" in b for b in verdict.blockers)


# --------------------------------------------------------------------------- #
# The wrong tax
# --------------------------------------------------------------------------- #


class TestTheIgst:
    def test_igst_is_not_in_the_landed_cost_when_it_is_creditable(self):
        """A registered importer claims it back. It is cash flow, not
        cost, and putting it in the landed cost overstates the cost of
        every unit by nearly a fifth."""
        plan = make_plan(gst_registered=True)
        economics = assess(plan)
        assert economics.igst_per_unit_usd > 0
        assert economics.landed_cost_usd == pytest.approx(
            economics.unit_price_usd
            + economics.freight_per_unit_usd
            + economics.duty_per_unit_usd,
            rel=1e-6,
        )
        assert economics.landed_cost_with_igst_usd == economics.landed_cost_usd

    def test_igst_is_in_the_landed_cost_when_it_cannot_be_claimed(self):
        plan = make_plan(gst_registered=False)
        economics = assess(plan)
        assert economics.landed_cost_with_igst_usd == pytest.approx(
            economics.landed_cost_usd + economics.igst_per_unit_usd, rel=1e-6
        )

    def test_the_cash_the_order_needs_is_reported_net_of_the_igst(self):
        plan = make_plan(gst_registered=True, quantity=100)
        economics = assess(plan)
        assert economics.first_order_cash_net_of_igst_usd == pytest.approx(
            economics.first_order_cash_usd - economics.igst_per_unit_usd * 100, rel=1e-3
        )

    def test_the_igst_cash_is_never_larger_than_the_whole_cash_figure(self):
        economics = assess(make_plan())
        assert economics.first_order_cash_usd >= economics.first_order_cash_net_of_igst_usd


# --------------------------------------------------------------------------- #
# The wrong price
# --------------------------------------------------------------------------- #


class TestThePriceLadder:
    def test_buying_more_never_makes_the_unit_price_worse(self):
        offer = make_offer()
        assert offer.tier_for(100).unit_usd <= offer.tier_for(20).unit_usd

    def test_the_tier_you_qualify_for_is_the_cheapest_one_you_can_get(self):
        offer = make_offer()
        assert offer.tier_for(50).unit_usd == 0.55
        assert offer.tier_for(100).unit_usd == 0.50

    def test_an_order_below_the_supplier_minimum_cannot_be_priced(self):
        offer = make_offer()
        with pytest.raises(ValueError):
            offer.tier_for(10)

    def test_the_selling_price_used_is_the_one_for_the_quantity_ordered(self):
        """Pricing 1,000 units at the 20-unit price overstates the
        cost of the order and understates the margin."""
        at_20 = assess(make_plan(quantity=20))
        at_1000 = assess(make_plan(quantity=1000))
        assert at_1000.unit_price_usd < at_20.unit_price_usd

    def test_the_platform_fee_is_taken_off_the_selling_price(self):
        economics = assess(make_plan())
        assert economics.net_revenue_usd == pytest.approx(
            economics.selling_price_usd - economics.platform_fee_usd, rel=1e-6
        )
        assert economics.platform_fee_usd > 0

    def test_the_profit_is_after_the_fee_and_the_landed_cost(self):
        economics = assess(make_plan())
        assert economics.profit_per_unit_usd == pytest.approx(
            economics.net_revenue_usd - economics.landed_cost_usd, rel=1e-6
        )

    def test_the_margin_is_a_share_of_the_selling_price(self):
        economics = assess(make_plan())
        assert economics.margin_pct == pytest.approx(
            economics.profit_per_unit_usd / economics.selling_price_usd, abs=1e-4
        )


# --------------------------------------------------------------------------- #
# The wrong size
# --------------------------------------------------------------------------- #


class TestTheOrderSize:
    def test_quantities_below_the_minimum_are_skipped_not_priced(self):
        """The sweep must not price an order the supplier will not
        take. The default quantities all clear the minimum, so this
        asks for some that do not."""
        sweep = quantity_sweep(make_plan(), (10, 15, 20, 100))
        quantities = [qty for qty, _ in sweep]
        assert quantities == [20, 100]
        assert all(qty >= make_offer().moq for qty, _ in sweep)

    def test_the_break_even_quantity_is_the_smallest_one_that_works(self):
        plan = make_plan()
        be = break_even_quantity(plan)
        assert be is not None
        at_be = assess(replace(plan, quantity=be))
        assert at_be.margin_pct >= 0.25
        below = assess(replace(plan, quantity=be - 1))
        assert below.margin_pct < 0.25

    def test_a_product_that_never_works_has_no_break_even_quantity(self):
        """The pet brush loses money at every size."""
        plan = make_plan(
            selling=SellingPrice(price_usd=1.67, platform_fee_pct=0.15),
            offer=make_offer(
                unit_weight_kg=0.100,
                length_cm=15.5,
                width_cm=11.6,
                height_cm=2.2,
                tiers=(
                    PriceTier(SupplierTier.MOQ, 2.33, 10),
                    PriceTier(SupplierTier.STANDARD, 2.14, 100),
                ),
            ),
        )
        assert break_even_quantity(plan) is None

    def test_the_price_needed_is_infinite_when_nothing_works(self):
        plan = make_plan(
            selling=SellingPrice(price_usd=1.00, platform_fee_pct=0.22),
        )
        assert price_needed_for_margin(plan) == float("inf")

    def test_the_cash_ceiling_is_respected_by_the_break_even_quantity(self):
        """A product that only works on an order too big to fund is
        not a product.

        With a ladder that only gets cheap at 2,000 units, the order
        that clears the margin bar costs about $1,900. With a $1,000
        ceiling there is no order size that both clears the margin bar
        and can be funded, so the tool has to say there is no answer
        rather than quote a quantity that cannot be paid for.
        """
        plan = make_plan(
            tiers=(
                PriceTier(SupplierTier.MOQ, 1.20, 20),
                PriceTier(SupplierTier.STANDARD, 0.90, 100),
                PriceTier(SupplierTier.BULK, 0.45, 2000),
            ),
        )
        unlimited = break_even_quantity(plan)
        assert unlimited == 2000
        economics = assess(replace(plan, quantity=unlimited))
        assert economics.first_order_cash_net_of_igst_usd > 1000.0

        assert break_even_quantity(plan, max_cash_usd=1000.0) is None
        assert break_even_quantity(plan, max_cash_usd=5000.0) == 2000


class TestTheVerdict:
    def test_a_thin_margin_is_a_blocker_and_the_verdict_says_why(self):
        plan = make_plan(
            selling=SellingPrice(price_usd=1.10, platform_fee_pct=0.22),
            quantity=1000,
        )
        verdict = verdict_for(assess(plan), plan)
        assert not verdict.go
        assert any("margin" in b for b in verdict.blockers)

    def test_a_healthy_order_is_told_to_order_it(self):
        plan = make_plan(quantity=1000)
        verdict = verdict_for(assess(plan), plan)
        assert verdict.go
        assert verdict.label == "order it"

    def test_the_verdict_is_judged_against_the_quantity_it_is_given(self):
        """The verdict has to be taken against the same order size as
        the numbers printed next to it."""
        plan = make_plan(quantity=1000)
        economics = assess(plan)
        assert verdict_for(economics, plan).go

    def test_every_blocker_has_words_in_it(self):
        """A blocker with no reason attached is not a blocker."""
        plan = make_plan(quantity=100)
        verdict = verdict_for(assess(plan), plan)
        for blocker in verdict.blockers:
            assert len(blocker) > 20


class TestTheDutyRateHelper:
    def test_changing_the_rate_does_not_change_anything_else(self):
        plan = make_plan(duty=make_duty(status=DutyStatus.CONTESTED, contested=0.0))
        at_low = assess(_with_duty_rate(plan, 0.0))
        at_high = assess(_with_duty_rate(plan, 0.20))
        assert at_low.landed_cost_usd < at_high.landed_cost_usd
        assert at_low.unit_price_usd == at_high.unit_price_usd
        assert at_low.freight_per_unit_usd == at_high.freight_per_unit_usd
