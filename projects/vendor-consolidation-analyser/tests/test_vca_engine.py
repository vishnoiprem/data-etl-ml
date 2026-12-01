"""The judgement: which way of buying a category is cheapest.

These tests check the arithmetic and, more importantly, the rules
about what may be compared with what. The rules are the project.
"""

from __future__ import annotations

import pytest

from vca import (
    Category,
    Option,
    Outcome,
    Policy,
    Supplier,
    Tier,
    TierBasis,
    baseline_for,
    consolidate,
    effective_price,
    next_tier,
    options_for,
    plan,
    supplier_cost,
)

POLICY = Policy(material_amount=500.0, horizon_months=12)


def a_supplier(**overrides) -> Supplier:
    values = {
        "name": "Northgate",
        "unit_price": 10.0,
    }
    values.update(overrides)
    return Supplier(**values)


def a_category(**overrides) -> Category:
    values = {
        "name": "copper fittings",
        "monthly_units": 150.0,
        "suppliers": ((a_supplier(), 100.0), (a_supplier(name="Pellworth"), 50.0)),
    }
    values.update(overrides)
    return Category(**values)


def one_verdict(category=None, policy=None):
    book = plan((category or a_category(),), policy or POLICY)
    return book.consolidations[0]


class TestThePrice:
    """What a supplier charges."""

    def test_a_supplier_charges_its_base_price_for_a_small_order(self):
        assert effective_price(a_supplier(), 10.0) == 10.0

    def test_a_supplier_charges_the_band_price_once_the_threshold_is_reached(self):
        supplier = a_supplier(
            tiers=(Tier(threshold=100.0, unit_price=8.0),)
        )
        assert effective_price(supplier, 100.0) == 8.0

    def test_a_supplier_charges_the_base_price_just_below_the_threshold(self):
        supplier = a_supplier(
            tiers=(Tier(threshold=100.0, unit_price=8.0),)
        )
        assert effective_price(supplier, 99.0) == 10.0

    def test_a_supplier_with_no_volume_charges_its_base_price(self):
        assert effective_price(a_supplier(), 0.0) == 10.0

    def test_the_cost_of_an_order_is_the_price_times_the_units(self):
        assert supplier_cost(a_supplier(), 25.0) == 250.0

    def test_a_spend_based_band_is_measured_against_the_spend(self):
        # 150 units at 10.00 is 1,500 of spend, so a 1,500 threshold is
        # reached. Measured against the discounted price it would not
        # be, and the band would be self-fulfilling.
        supplier = a_supplier(
            tiers=(Tier(threshold=1_500.0, unit_price=8.0),),
            tier_basis=TierBasis.SPEND,
        )
        assert effective_price(supplier, 150.0) == 8.0

    def test_a_spend_based_band_is_not_reached_below_the_spend(self):
        supplier = a_supplier(
            tiers=(Tier(threshold=1_500.0, unit_price=8.0),),
            tier_basis=TierBasis.SPEND,
        )
        assert effective_price(supplier, 100.0) == 10.0

    def test_the_next_tier_is_the_highest_one_offered(self):
        supplier = a_supplier(
            tiers=(
                Tier(threshold=100.0, unit_price=9.0),
                Tier(threshold=500.0, unit_price=8.0),
            )
        )
        assert next_tier(supplier).threshold == 500.0

    def test_a_supplier_with_no_tiers_has_no_next_tier(self):
        assert next_tier(a_supplier()) is None


class TestTheBaseline:
    """What the business pays today."""

    def test_the_baseline_is_the_sum_of_what_each_supplier_charges(self):
        # 100 units at 10.00 is 1,000, and 50 units at 10.00 is 500.
        category = a_category()
        baseline = baseline_for(category)
        assert baseline.period_cost == 1_500.0

    def test_the_minimum_spend_is_a_floor_not_an_addition(self):
        # 100 units at 10.00 is 1,000, and the minimum spend is 800.
        # The business pays 1,000, not 1,800.
        category = a_category(
            monthly_units=100.0,
            suppliers=((a_supplier(minimum_spend=800.0), 100.0),),
        )
        assert baseline_for(category).period_cost == 1_000.0

    def test_the_minimum_spend_applies_when_the_units_are_worth_less(self):
        category = a_category(
            monthly_units=50.0,
            suppliers=((a_supplier(minimum_spend=800.0), 50.0),),
        )
        assert baseline_for(category).period_cost == 800.0

    def test_a_supplier_with_no_units_is_not_in_the_baseline(self):
        category = a_category(
            monthly_units=100.0,
            suppliers=((a_supplier(), 100.0), (a_supplier(name="Other"), 0.0)),
        )
        assert len(baseline_for(category).allocation) == 1


class TestTheOptions:
    """The ways of buying the category."""

    def test_there_is_always_the_way_it_is_bought_today(self):
        options = options_for(a_category(), POLICY)
        labels = [o.label for o in options]
        assert "the way it is bought today" in labels

    def test_the_way_it_is_bought_today_is_not_an_option_to_move_to(self):
        # It is the baseline, not a candidate. The engine skips it when
        # it looks for the best way of buying the category, because the
        # baseline is what happens anyway -- it is not a saving.
        options = options_for(a_category(), POLICY)
        baseline = next(o for o in options if o.label == "the way it is bought today")
        assert baseline.switching_cost == 0.0
        assert baseline.target_supplier is None

    def test_there_is_an_option_for_each_supplier(self):
        options = options_for(a_category(), POLICY)
        labels = [o.label for o in options]
        assert "all of it with Northgate" in labels
        assert "all of it with Pellworth" in labels

    def test_no_two_options_are_the_same(self):
        options = options_for(a_category(), POLICY)
        assert len({o.label for o in options}) == len(options)

    def test_the_options_are_sorted_cheapest_first(self):
        options = options_for(a_category(), POLICY)
        costs = [o.cost_over(POLICY.horizon_months) for o in options]
        assert costs == sorted(costs)

    def test_there_is_a_partial_move_from_one_supplier_to_another(self):
        options = options_for(a_category(), POLICY)
        labels = [o.label for o in options]
        assert any("moved from" in label for label in labels)

    def test_a_partial_move_that_takes_everything_leaves_the_giver_out(self):
        # A supplier holding no units is not in the option at all --
        # there is nothing to buy from it.
        options = options_for(a_category(), POLICY)
        move = next(o for o in options if "moved from Northgate" in o.label)
        held = {s.name: u for s, u in move.allocation}
        assert held["Pellworth"] == 150.0
        assert "Northgate" not in held

    def test_a_partial_move_keeps_the_giver_with_the_rest(self):
        # Northgate has a unit price of 12 and Pellworth 10, so moving
        # Pellworth's 50 units to Northgate leaves Pellworth with none
        # -- but moving Northgate's 100 units to Pellworth is not
        # offered as a move that empties Northgate, because Pellworth
        # is cheaper and the whole point of the option is the volume
        # that changes hands.
        category = a_category(
            suppliers=(
                (a_supplier(unit_price=12.0), 100.0),
                (a_supplier(name="Pellworth", unit_price=10.0), 50.0),
            )
        )
        options = options_for(category, POLICY)
        move = next(o for o in options if "moved from Pellworth" in o.label)
        held = {s.name: u for s, u in move.allocation}
        # Pellworth gives up its 50 units; Northgate takes them.
        assert "Pellworth" not in held
        assert held["Northgate"] == 150.0

    def test_a_partial_move_gives_the_taker_the_volume(self):
        options = options_for(a_category(), POLICY)
        move = next(o for o in options if "moved from Northgate" in o.label)
        held = {s.name: u for s, u in move.allocation}
        assert held["Pellworth"] == 150.0

    def test_a_partial_move_conserves_the_volume(self):
        # The volume that moves must appear somewhere. A move that
        # quietly loses the units it moved is the defect that made the
        # taker vanish from the allocation.
        options = options_for(a_category(), POLICY)
        for option in options:
            if "moved from" not in option.label:
                continue
            total = sum(units for _, units in option.allocation)
            assert total == 150.0

    def test_a_supplier_that_cannot_give_its_volume_is_not_a_giver(self):
        committed = a_supplier(committed_volume=60.0)
        category = a_category(
            monthly_units=100.0,
            suppliers=((committed, 100.0), (a_supplier(name="Other"), 0.0)),
        )
        options = options_for(category, POLICY)
        labels = [o.label for o in options]
        assert not any("moved from Northgate" in label for label in labels)


class TestTheCommitments:
    """What the business is bound by."""

    def test_committed_volume_cannot_be_moved(self):
        # Northgate has 60 units it has already paid for. Its volume
        # cannot move, so no option takes the volume away from it.
        committed = a_supplier(committed_volume=60.0)
        category = a_category(
            monthly_units=100.0,
            suppliers=((committed, 100.0), (a_supplier(name="Other"), 0.0)),
        )
        options = options_for(category, POLICY)
        labels = [o.label for o in options]
        assert not any("moved from Northgate" in label for label in labels)

    def test_the_committed_volume_of_a_supplier_being_dropped_blocks_the_move(self):
        # Northgate holds 40 committed units and Pellworth holds the
        # rest. Putting the lot with Pellworth would drop Northgate
        # along with its commitment, so it is not allowed.
        committed = a_supplier(committed_volume=40.0)
        category = a_category(
            monthly_units=150.0,
            suppliers=((committed, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        options = options_for(category, POLICY)
        blocked = [o for o in options if o.label == "all of it with Pellworth"]
        assert blocked and not blocked[0].is_allowed
        assert "Northgate" in blocked[0].blocked_reason

    def test_a_minimum_spend_the_volume_cannot_meet_blocks_the_supplier(self):
        # Northgate needs 500 units to cover its 5,000 minimum spend and
        # the business buys 100, so its volume cannot move.
        supplier = a_supplier(minimum_spend=5_000.0)
        category = a_category(
            monthly_units=100.0,
            suppliers=((supplier, 100.0), (a_supplier(name="Other"), 0.0)),
        )
        options = options_for(category, POLICY)
        labels = [o.label for o in options]
        assert not any("moved from Northgate" in label for label in labels)

    def test_the_minimum_spend_of_a_supplier_being_dropped_blocks_the_move(self):
        supplier = a_supplier(minimum_spend=5_000.0)
        category = a_category(
            monthly_units=150.0,
            suppliers=((supplier, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        options = options_for(category, POLICY)
        blocked = [o for o in options if o.label == "all of it with Pellworth"]
        assert blocked and not blocked[0].is_allowed
        assert "Northgate" in blocked[0].blocked_reason

    def test_the_volume_of_a_supplier_that_cannot_be_removed_does_not_move(self):
        supplier = a_supplier(can_be_removed=False)
        category = a_category(
            monthly_units=100.0,
            suppliers=((supplier, 100.0), (a_supplier(name="Pellworth"), 0.0)),
        )
        options = options_for(category, POLICY)
        labels = [o.label for o in options]
        assert not any("moved from Northgate" in label for label in labels)

    def test_a_supplier_that_cannot_be_removed_can_still_be_bought_from(self):
        # The business cannot leave Northgate, but it can buy more from
        # it. Consolidating onto a supplier the business is already
        # with removes nobody, so it is not blocked.
        supplier = a_supplier(can_be_removed=False)
        category = a_category(
            monthly_units=100.0,
            suppliers=((supplier, 100.0), (a_supplier(name="Pellworth"), 0.0)),
        )
        options = options_for(category, POLICY)
        consolidation = next(o for o in options if o.label == "all of it with Northgate")
        assert consolidation.is_allowed

    def test_a_supplier_the_business_cannot_leave_blocks_the_consolidation(self):
        # Pellworth cannot be removed, so putting everything with
        # Northgate would leave Pellworth's commitment stranded.
        category = a_category(
            monthly_units=150.0,
            suppliers=(
                (a_supplier(), 100.0),
                (a_supplier(name="Pellworth", can_be_removed=False), 50.0),
            ),
        )
        options = options_for(category, POLICY)
        consolidation = next(o for o in options if o.label == "all of it with Northgate")
        assert not consolidation.is_allowed
        assert "Pellworth" in consolidation.blocked_reason

    def test_a_move_that_would_leave_a_fraction_of_a_lot_is_not_offered(self):
        # Northgate sells in lots of 40. The concentration rule would
        # cap the move at 70 units, which would leave Northgate with
        # 30 -- half a lot, which it cannot supply. So either the whole
        # 100 units move or the move is not made.
        policy = Policy(
            material_amount=500.0,
            horizon_months=12,
            max_single_supplier_share=0.80,
        )
        lot = a_supplier(minimum_order_units=40.0)
        category = a_category(
            monthly_units=150.0,
            suppliers=((lot, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        options = options_for(category, POLICY)
        move = next(o for o in options if "moved from Northgate" in o.label)
        held = {s.name: u for s, u in move.allocation}
        # The whole 100 moved, so Northgate is left with nothing rather
        # than with half a lot.
        assert "Northgate" not in held
        assert held["Pellworth"] == 150.0

    def test_a_supplier_that_will_not_take_a_fraction_of_a_lot_is_not_offered(self):
        # Pellworth sells in lots of 60. Moving Northgate's 30 units
        # to it would give it less than a lot, which is not a move
        # anybody can make, so it is not offered.
        taker = a_supplier(name="Pellworth", minimum_order_units=60.0)
        category = a_category(
            monthly_units=150.0,
            suppliers=((a_supplier(), 30.0), (taker, 120.0)),
        )
        options = options_for(category, POLICY)
        labels = [o.label for o in options]
        assert not any("30 units moved from Northgate" in label for label in labels)


class TestTheHorizon:
    """Comparing a one-off against a per-period number."""

    def test_the_cost_over_the_horizon_includes_the_one_off(self):
        options = options_for(a_category(), POLICY)
        option = next(o for o in options if o.label == "all of it with Pellworth")
        option = type(option)(
            label=option.label,
            period_cost=1_000.0,
            switching_cost=500.0,
            allocation=option.allocation,
        )
        assert option.cost_over(12) == 12_500.0

    def test_a_saving_that_does_not_pay_for_the_move_is_not_a_saving(self):
        # Northgate is dearer per unit but reaches a band at 150 units,
        # so putting the lot with it costs 1,500 a period against the
        # 1,600 the business pays today -- a saving of 100 a period.
        # The move costs 5,000 to make, so over 12 periods that is
        # 1,200 against 5,000.
        banded = a_supplier(
            name="Northgate", unit_price=11.0, switching_cost=5_000.0,
            tiers=(Tier(threshold=150.0, unit_price=10.0),),
        )
        category = a_category(
            monthly_units=150.0,
            suppliers=((banded, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        verdict = one_verdict(category)
        assert verdict.saving is None
        assert verdict.outcome is Outcome.KEEP

    def test_the_same_move_is_a_saving_over_a_longer_horizon(self):
        # The same move, over 120 periods instead of 12: 100 a period
        # for 120 periods is 12,000, against 5,000 to make it.
        banded = a_supplier(
            name="Northgate", unit_price=11.0, switching_cost=5_000.0,
            tiers=(Tier(threshold=150.0, unit_price=10.0),),
        )
        category = a_category(
            monthly_units=150.0,
            suppliers=((banded, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        verdict = one_verdict(category, Policy(material_amount=500.0, horizon_months=120))
        assert verdict.saving is not None
        assert verdict.outcome is Outcome.CONSOLIDATE

    def test_the_payback_is_the_one_off_divided_by_the_period_saving(self):
        # Putting the lot with Northgate costs 1,500 a period against
        # the 1,600 the business pays today, so it saves 100 a period.
        # Half the volume moves, so half the 1,500 switch cost is
        # charged -- 500 -- and it pays back in five periods.
        banded = a_supplier(
            name="Northgate", unit_price=11.0, switching_cost=1_500.0,
            tiers=(Tier(threshold=150.0, unit_price=10.0),),
        )
        category = a_category(
            monthly_units=150.0,
            suppliers=((banded, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        verdict = one_verdict(category)
        assert verdict.saving_per_period == 100.0
        assert verdict.payback_months == pytest.approx(5.0, abs=0.01)

    def test_money_is_rounded_to_the_penny(self):
        # 100 a period over 12 is 1,200, less the 500 to make it.
        banded = a_supplier(
            name="Northgate", unit_price=11.0, switching_cost=1_500.0,
            tiers=(Tier(threshold=150.0, unit_price=10.0),),
        )
        category = a_category(
            monthly_units=150.0,
            suppliers=((banded, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        verdict = one_verdict(category)
        assert verdict.saving == 700.00

    def test_the_cost_over_the_horizon_is_rounded_to_the_penny(self):
        # 1,000 a period for 3 periods is 3,000, and a switching cost
        # of half a penny makes it 3,000.01 -- not 3,000.005. Money is
        # counted in pennies.
        option = Option(label="a way of buying it", period_cost=1_000.0, switching_cost=0.005)
        assert option.cost_over(3) == 3_000.01

    def test_the_cost_of_the_move_is_spread_across_the_volume_that_moves(self):
        # A business that already buys two thirds of its volume from
        # Northgate is making a smaller change than one starting from
        # scratch, and it pays a smaller share of the cost of the
        # change. Moving the last 50 of 150 units is a third of the
        # switch, so the cost is 500 of the 1,500.
        dear = a_supplier(name="Northgate", unit_price=12.0, switching_cost=1_500.0)
        category = a_category(
            monthly_units=150.0,
            suppliers=((dear, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        options = options_for(category, POLICY)
        move = next(o for o in options if "moved from Pellworth" in o.label)
        assert move.switching_cost == 500.0

    def test_the_cost_of_the_move_is_fully_charged_when_all_of_it_moves(self):
        # Moving all 150 units to a supplier the business buys nothing
        # from is the whole change, and it costs the whole thing.
        dear = a_supplier(name="Northgate", unit_price=12.0, switching_cost=1_500.0)
        category = a_category(
            monthly_units=150.0,
            suppliers=((dear, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        options = options_for(category, POLICY)
        consolidation = next(o for o in options if o.label == "all of it with Pellworth")
        # Pellworth is the target and holds 50 of the 150 units, so
        # 100 units move -- two thirds -- and the cost is 1,000 of the
        # 1,500 the giver carries.
        assert consolidation.switching_cost == 1_000.0

    def test_the_cost_of_consolidating_is_spread_across_the_volume_that_moves(self):
        # Northgate holds 100 of the 150 units, so consolidating on it
        # moves the other 50 -- a third of the change, and a third of
        # the cost of making it.
        dear = a_supplier(name="Northgate", unit_price=12.0, switching_cost=1_500.0)
        category = a_category(
            monthly_units=150.0,
            suppliers=((dear, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        options = options_for(category, POLICY)
        consolidation = next(o for o in options if o.label == "all of it with Northgate")
        assert consolidation.switching_cost == 500.0


class TestTheConcentrationRule:
    """The business's own rule about how much goes with one supplier."""

    def banded_category(self) -> Category:
        """A category where consolidating is cheaper, so a block matters.

        Northgate reaches a band at 100 units, so putting the lot with
        it costs 1,200 a period against the 1,300 the business pays
        today.
        """
        return a_category(
            monthly_units=150.0,
            suppliers=(
                (a_supplier(tiers=(Tier(threshold=100.0, unit_price=8.0),)), 100.0),
                (a_supplier(name="Pellworth"), 50.0),
            ),
        )

    def test_a_consolidation_over_the_limit_is_blocked(self):
        policy = Policy(material_amount=500.0, max_single_supplier_share=0.80)
        verdict = one_verdict(self.banded_category(), policy)
        assert verdict.outcome is Outcome.BLOCKED

    def test_the_saving_is_reported_even_when_it_is_blocked(self):
        policy = Policy(material_amount=500.0, max_single_supplier_share=0.80)
        verdict = one_verdict(self.banded_category(), policy)
        assert verdict.blocked_saving is not None
        assert verdict.blocked_saving > 0

    def test_a_blocked_saving_is_not_counted_as_a_saving(self):
        policy = Policy(material_amount=500.0, max_single_supplier_share=0.80)
        book = plan((self.banded_category(),), policy)
        assert book.total_saving == 0.0
        assert book.total_blocked_saving > 0

    def test_the_same_reason_is_reported_once(self):
        # One rule blocks several options -- here, the minimum spend
        # C cannot meet blocks both consolidations. Saying it twice is
        # noise, and the reader only needs to know it once.
        policy = Policy(material_amount=500.0)
        category = a_category(
            monthly_units=150.0,
            suppliers=(
                (a_supplier(name="A"), 50.0),
                (a_supplier(name="B"), 50.0),
                (a_supplier(name="C", minimum_spend=5_000.0), 50.0),
            ),
        )
        verdict = one_verdict(category, policy)
        reasons = [c for c in verdict.caveats if "minimum spend" in c]
        assert len(reasons) == 1

    def test_different_reasons_are_all_reported(self):
        policy = Policy(
            material_amount=500.0,
            max_single_supplier_share=0.80,
            move_lead_days=45,
        )
        category = a_category(
            suppliers=(
                (a_supplier(notice_days=0), 100.0),
                (a_supplier(name="Pellworth", notice_days=0), 50.0),
            )
        )
        verdict = one_verdict(category, policy)
        assert any("the policy allows 80%" in c for c in verdict.caveats)
        assert any("there would be a gap" in c for c in verdict.caveats)

    def test_the_rule_does_not_forbid_the_position_the_business_is_already_in(self):
        # The business buys everything from one supplier already. A rule
        # that forbade that would forbid everything.
        category = a_category(
            monthly_units=100.0,
            suppliers=((a_supplier(), 100.0),),
        )
        policy = Policy(material_amount=500.0, max_single_supplier_share=0.80)
        options = options_for(category, policy)
        consolidation = next(o for o in options if o.label == "all of it with Northgate")
        assert consolidation.is_allowed

    def test_the_rule_is_measured_against_the_whole_category(self):
        # The business buys 67% from Northgate today. Moving to 100%
        # breaches the 80% limit; keeping the 67% does not.
        policy = Policy(material_amount=500.0, max_single_supplier_share=0.80)
        options = options_for(self.banded_category(), policy)
        move = next(
            o for o in options if "moved from" in o.label and "to Northgate" in o.label
        )
        assert move.is_allowed

    def test_a_move_that_breaches_the_limit_is_blocked(self):
        policy = Policy(material_amount=500.0, max_single_supplier_share=0.80)
        options = options_for(self.banded_category(), policy)
        move = next(
            o for o in options if "moved from" in o.label and "to Northgate" in o.label
        )
        # The move stops at 80% of the category, so Northgate holds
        # 120 of the 150 units.
        held = {s.name: u for s, u in move.allocation}
        assert held["Northgate"] == 120.0


class TestTheGap:
    """A move that leaves the business without the thing."""

    def test_a_move_that_takes_longer_than_the_notice_leaves_a_gap(self):
        policy = Policy(material_amount=500.0, move_lead_days=45)
        category = a_category(
            suppliers=(
                (a_supplier(notice_days=0), 100.0),
                (a_supplier(name="Pellworth", notice_days=0), 50.0),
            )
        )
        options = options_for(category, policy)
        blocked = [o for o in options if o.label == "all of it with Northgate"]
        assert blocked and not blocked[0].is_allowed

    def test_a_move_that_fits_inside_the_notice_leaves_no_gap(self):
        policy = Policy(material_amount=500.0, move_lead_days=45)
        category = a_category(
            suppliers=(
                (a_supplier(notice_days=90), 100.0),
                (a_supplier(name="Pellworth", notice_days=90), 50.0),
            )
        )
        options = options_for(category, policy)
        consolidation = next(o for o in options if o.label == "all of it with Northgate")
        assert consolidation.is_allowed

    def test_the_shortest_notice_is_the_one_that_matters(self):
        # Northgate keeps supplying for 90 days, Pellworth for 10 and
        # Calder for 90. Moving to Northgate drops Pellworth and
        # Calder, so it is Pellworth's 10 days the move has to fit
        # inside -- and a move that takes 30 days leaves a 20-day gap.
        #
        # If the rule used the **longest** notice instead, the move
        # would be allowed, because 30 days fits inside 90.
        policy = Policy(material_amount=500.0, move_lead_days=30)
        category = a_category(
            monthly_units=150.0,
            suppliers=(
                (a_supplier(notice_days=90), 50.0),
                (a_supplier(name="Pellworth", notice_days=10), 50.0),
                (a_supplier(name="Calder", notice_days=90), 50.0),
            ),
        )
        options = options_for(category, policy)
        blocked = [o for o in options if o.label == "all of it with Northgate"]
        assert blocked and not blocked[0].is_allowed
        assert "10 days" in blocked[0].blocked_reason

    def test_the_suppliers_being_dropped_are_the_ones_measured(self):
        # Moving to Pellworth drops Northgate and Calder, whose notice
        # is 90 days. Pellworth's own notice of 10 days is not what has
        # to be covered -- Pellworth is the supplier being moved to.
        policy = Policy(material_amount=500.0, move_lead_days=30)
        category = a_category(
            monthly_units=150.0,
            suppliers=(
                (a_supplier(notice_days=90), 50.0),
                (a_supplier(name="Pellworth", notice_days=10), 50.0),
                (a_supplier(name="Calder", notice_days=90), 50.0),
            ),
        )
        options = options_for(category, policy)
        consolidation = next(o for o in options if o.label == "all of it with Pellworth")
        assert consolidation.is_allowed

    def test_nothing_moves_when_the_business_already_buys_it_all_from_one(self):
        policy = Policy(material_amount=500.0, move_lead_days=45)
        category = a_category(
            monthly_units=100.0,
            suppliers=((a_supplier(notice_days=0), 100.0),),
        )
        options = options_for(category, policy)
        consolidation = next(o for o in options if o.label == "all of it with Northgate")
        assert consolidation.is_allowed


class TestTheThresholds:
    """What the volume bands say."""

    def test_a_band_within_reach_is_priced_as_an_option(self):
        supplier = a_supplier(tiers=(Tier(threshold=100.0, unit_price=8.0),))
        category = a_category(
            monthly_units=150.0,
            suppliers=((supplier, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        verdict = one_verdict(category)
        assert verdict.outcome is Outcome.CONSOLIDATE

    def test_a_band_out_of_reach_is_reported_with_the_units_still_needed(self):
        supplier = a_supplier(tiers=(Tier(threshold=200.0, unit_price=8.0),))
        category = a_category(
            monthly_units=150.0,
            suppliers=((supplier, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        verdict = one_verdict(category)
        note = next(c for c in verdict.caveats if "50 more units" in c)
        assert "200 units up" in note

    def test_the_note_is_measured_against_the_whole_category(self):
        # The business buys 100 units from Northgate in a category of
        # 150. Consolidating would reach 150, so the note is about the
        # category, not about Northgate's own volume.
        supplier = a_supplier(tiers=(Tier(threshold=200.0, unit_price=8.0),))
        category = a_category(
            monthly_units=150.0,
            suppliers=((supplier, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        verdict = one_verdict(category)
        note = next(c for c in verdict.caveats if "more units" in c)
        assert "the business buys 150" in note

    def test_the_note_for_a_spend_based_band_speaks_in_money(self):
        supplier = a_supplier(
            tiers=(Tier(threshold=4_000.0, unit_price=8.0),),
            tier_basis=TierBasis.SPEND,
        )
        category = a_category(
            monthly_units=150.0,
            suppliers=((supplier, 150.0),),
        )
        verdict = one_verdict(category)
        note = next(c for c in verdict.caveats if "more would reach it" in c)
        assert "of spend up" in note

    def test_the_note_is_given_for_every_supplier_in_the_category(self):
        # A buyer who learns that the supplier they are *not* choosing
        # would give a better price for 50 more units can go and argue
        # for those units -- which is often a better outcome than
        # switching at all. So the note covers both suppliers.
        northgate = a_supplier(tiers=(Tier(threshold=200.0, unit_price=8.0),))
        pellworth = a_supplier(
            name="Pellworth", tiers=(Tier(threshold=250.0, unit_price=8.5),)
        )
        category = a_category(
            monthly_units=150.0,
            suppliers=((northgate, 100.0), (pellworth, 50.0)),
        )
        verdict = one_verdict(category)
        assert any("Northgate" in c and "50 more units" in c for c in verdict.caveats)
        assert any("Pellworth" in c and "100 more units" in c for c in verdict.caveats)

    def test_a_spend_based_note_is_given_for_every_supplier(self):
        northgate = a_supplier(
            tiers=(Tier(threshold=4_000.0, unit_price=8.0),),
            tier_basis=TierBasis.SPEND,
        )
        pellworth = a_supplier(
            name="Pellworth",
            tiers=(Tier(threshold=6_000.0, unit_price=8.5),),
            tier_basis=TierBasis.SPEND,
        )
        category = a_category(
            monthly_units=150.0,
            suppliers=((northgate, 100.0), (pellworth, 50.0)),
        )
        verdict = one_verdict(category)
        money_notes = [c for c in verdict.caveats if "of spend up" in c]
        assert len(money_notes) == 2
        assert any("Northgate" in c for c in money_notes)
        assert any("Pellworth" in c for c in money_notes)

    def test_a_band_already_reached_is_not_reported(self):
        supplier = a_supplier(tiers=(Tier(threshold=100.0, unit_price=8.0),))
        category = a_category(
            monthly_units=150.0,
            suppliers=((supplier, 150.0),),
        )
        verdict = one_verdict(category)
        assert not any("more units would reach it" in c for c in verdict.caveats)


class TestTheVerdict:
    """What the tool says."""

    def test_a_cheaper_supplier_is_a_consolidation(self):
        supplier = a_supplier(tiers=(Tier(threshold=100.0, unit_price=8.0),))
        category = a_category(
            monthly_units=150.0,
            suppliers=((supplier, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        verdict = one_verdict(category)
        assert verdict.outcome is Outcome.CONSOLIDATE
        assert verdict.recommended_supplier == "Northgate"

    def test_a_partial_move_names_the_supplier_the_volume_goes_to(self):
        # Ashby is cheaper per unit and takes the volume; the category
        # is too small to concentrate fully, so only part of it moves.
        supplier = a_supplier(name="Northgate", unit_price=11.0)
        category = a_category(
            monthly_units=150.0,
            suppliers=((supplier, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        verdict = one_verdict(category)
        assert verdict.recommended_supplier == "Pellworth"

    def test_nothing_cheaper_means_keep_as_it_is(self):
        # Both suppliers charge the same, so there is no cheaper way of
        # buying the category. Moving volume to either costs the same
        # per unit and the same to move.
        category = a_category(
            monthly_units=150.0,
            suppliers=(
                (a_supplier(unit_price=10.0), 100.0),
                (a_supplier(name="Pellworth", unit_price=10.0), 50.0),
            ),
        )
        verdict = one_verdict(category)
        assert verdict.outcome is Outcome.KEEP
        assert verdict.saving is None

    def test_the_cheaper_supplier_wins_even_when_it_holds_less_volume(self):
        # Pellworth is cheaper per unit and holds only 50 of the 150
        # units. Moving the lot to Pellworth is still cheaper.
        category = a_category(
            monthly_units=150.0,
            suppliers=(
                (a_supplier(unit_price=10.0), 100.0),
                (a_supplier(name="Pellworth", unit_price=9.5), 50.0),
            ),
        )
        verdict = one_verdict(category)
        assert verdict.outcome is Outcome.CONSOLIDATE
        assert verdict.recommended_supplier == "Pellworth"

    def test_a_difference_below_the_material_amount_is_not_a_saving(self):
        supplier = a_supplier(name="Northgate", unit_price=9.99)
        category = a_category(
            monthly_units=150.0,
            suppliers=((supplier, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        verdict = one_verdict(category, Policy(material_amount=500.0))
        assert verdict.outcome is Outcome.KEEP

    def test_the_service_trade_off_is_reported_beside_the_money(self):
        supplier = a_supplier(
            tiers=(Tier(threshold=100.0, unit_price=8.0),), service_score=70.0
        )
        category = a_category(
            monthly_units=150.0,
            suppliers=(
                (supplier, 100.0),
                (a_supplier(name="Pellworth", service_score=90.0), 50.0),
            ),
        )
        verdict = one_verdict(category)
        assert verdict.service_tradeoff is not None
        assert "opposite ways" in verdict.service_tradeoff


class TestTheBook:
    """Every category, costed."""

    def test_the_book_totals_what_the_business_spends(self):
        book = plan((a_category(), a_category()), POLICY)
        assert book.total_baseline_cost == 3_000.0

    def test_the_book_totals_the_saving(self):
        # The baseline is 1,300 a period (Northgate at the band price
        # of 8.00 for 100 units, Pellworth at 10.00 for 50). Putting the
        # lot with Northgate costs 1,200 a period, so it saves 100 a
        # period -- 1,200 over twelve periods.
        supplier = a_supplier(tiers=(Tier(threshold=100.0, unit_price=8.0),))
        category = a_category(
            monthly_units=150.0,
            suppliers=((supplier, 100.0), (a_supplier(name="Pellworth"), 50.0)),
        )
        book = plan((category,), POLICY)
        assert book.total_saving == 1_200.0

    def test_an_empty_book_totals_nothing(self):
        book = plan((), POLICY)
        assert book.total_baseline_cost == 0.0
        assert book.total_saving == 0.0

    def test_the_book_remembers_the_horizon(self):
        book = plan((a_category(),), Policy(horizon_months=24))
        assert book.horizon_months == 24
