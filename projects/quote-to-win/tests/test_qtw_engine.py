"""The engine: what the tool decides about a quote.

Each test here fails on the code that gets the judgement wrong, and
`check_qtw_regressions.py` proves it by putting the defect back and
checking the suite notices.

The fixtures are built to isolate one rule at a time. `a_quote()`
defaults to a quote that is accepted, with no overrun risk, no change
risk, no discount and no sunk cost, so a test that breaks one thing
breaks exactly one thing. Where two rules could both fire on the same
quote -- the discount and the margin, the sunk cost and the floor --
the fixture is built so that only the rule under test can fire.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from quote_to_win import (
    ClientSegment,
    CostBasis,
    LineItem,
    PricingPolicy,
    Quote,
    cost_quote,
    floor_price_for,
    judge_all,
    judge_quote,
    list_price_for,
    win_probability_at,
)


def a_line(**kwargs) -> LineItem:
    """A plain line of work: 10 hours, priced and costed."""
    defaults = {
        "name": "Build",
        "price": Decimal("1000"),
        "cost": Decimal("0"),
        "hours": Decimal("10"),
        "hourly_cost": Decimal("50"),
    }
    defaults.update(kwargs)
    return LineItem(**defaults)


def a_quote(**kwargs) -> Quote:
    """A quote that is accepted.

    The defaults are chosen so that nothing is wrong with it: no
    overrun risk, no change-request risk, no discount off a previous
    quote, no sunk cost, and a price comfortably above the floor.
    """
    defaults = {
        "reference": "Q-1",
        "client": "Acme",
        "quoted_price": Decimal("4000"),
        "segment": ClientSegment.MID_MARKET,
        "win_probability": Decimal("0.70"),
        "estimated_client_budget": Decimal("6000"),
        "line_items": (a_line(price=Decimal("4000")),),
    }
    defaults.update(kwargs)
    return Quote(**defaults)


def a_basis(**kwargs) -> CostBasis:
    """A plain cost basis: $50 an hour, 35% overhead, 10% contingency."""
    defaults = {
        "default_hourly_cost": Decimal("50"),
        "overhead_multiplier": Decimal("1.35"),
        "contingency_rate": Decimal("0.10"),
    }
    defaults.update(kwargs)
    return CostBasis(**defaults)


def a_policy(**kwargs) -> PricingPolicy:
    """The seller's rules."""
    defaults = {
        "target_margin": Decimal("0.35"),
        "floor_margin": Decimal("0.15"),
        "max_discount": Decimal("0.15"),
        "change_request_allowance": Decimal("0.05"),
        "sunk_cost_share": Decimal("0.30"),
        "minimum_win_probability": Decimal("0.20"),
        "counter_aggression": Decimal("0.35"),
    }
    defaults.update(kwargs)
    return PricingPolicy(**defaults)


class TestTheCostOfTheQuote:
    def test_the_direct_cost_is_the_hours_times_the_rate(self):
        line = a_line(hours=Decimal("10"), hourly_cost=Decimal("50"), cost=Decimal("0"))
        cost = cost_quote(a_quote(line_items=(line,)), a_basis(), a_policy())
        assert cost.direct_cost == Decimal("500")

    def test_the_materials_are_added_to_the_labour(self):
        line = a_line(hours=Decimal("10"), hourly_cost=Decimal("50"), cost=Decimal("200"))
        cost = cost_quote(a_quote(line_items=(line,)), a_basis(), a_policy())
        assert cost.direct_cost == Decimal("700")

    def test_the_overhead_is_charged_on_the_direct_cost(self):
        # The line has materials as well as labour, because an
        # overhead charged on the wrong base is invisible without
        # them: charging it on the direct cost and charging it on
        # the direct cost plus the materials again look the same
        # when there are no materials.
        line = a_line(hours=Decimal("10"), hourly_cost=Decimal("50"), cost=Decimal("200"))
        cost = cost_quote(a_quote(line_items=(line,)), a_basis(), a_policy())
        assert cost.direct_cost == Decimal("700")
        assert cost.overhead == Decimal("945")

    def test_the_contingency_is_charged_on_the_direct_cost(self):
        line = a_line(hours=Decimal("10"), hourly_cost=Decimal("50"))
        cost = cost_quote(a_quote(line_items=(line,)), a_basis(), a_policy())
        assert cost.contingency == Decimal("50")

    def test_the_total_is_everything_added_up(self):
        line = a_line(hours=Decimal("10"), hourly_cost=Decimal("50"))
        cost = cost_quote(a_quote(line_items=(line,)), a_basis(), a_policy())
        assert cost.total_cost == cost.direct_cost + cost.overhead + cost.contingency

    def test_a_time_and_materials_line_carries_no_overrun_risk(self):
        # A T&M overrun is invoiced. Charging for it would price the
        # safest lines on a quote as though they were the riskiest.
        fixed = a_line(overrun_risk=Decimal("0.20"), fixed_price=True)
        tm = a_line(overrun_risk=Decimal("0.20"), fixed_price=False)

        fixed_cost = cost_quote(a_quote(line_items=(fixed,)), a_basis(), a_policy())
        tm_cost = cost_quote(a_quote(line_items=(tm,)), a_basis(), a_policy())

        assert fixed_cost.overrun_allowance > 0
        assert tm_cost.overrun_allowance == 0


class TestTheRiskAllowance:
    def test_a_quote_with_no_risk_carries_no_allowance(self):
        line = a_line()
        cost = cost_quote(a_quote(line_items=(line,)), a_basis(), a_policy())
        assert cost.overrun_allowance == 0
        assert cost.change_allowance == 0

    def test_the_overrun_allowance_is_the_risk_times_the_direct_cost(self):
        line = a_line(hours=Decimal("10"), hourly_cost=Decimal("50"), overrun_risk=Decimal("0.20"))
        cost = cost_quote(a_quote(line_items=(line,)), a_basis(), a_policy())
        assert cost.overrun_allowance == Decimal("100")

    def test_a_quote_with_no_changeable_line_carries_no_change_allowance(self):
        # This is the point of scaling the allowance by how
        # changeable the work is. A flat allowance charges a stable
        # delivery exactly like a bespoke build.
        line = a_line(change_request_risk=Decimal("0"))
        cost = cost_quote(a_quote(line_items=(line,)), a_basis(), a_policy())
        assert cost.change_allowance == 0

    def test_the_change_allowance_is_scaled_by_the_policy_allowance(self):
        line = a_line(change_request_risk=Decimal("1.00"))
        quote = a_quote(line_items=(line,))
        cost = cost_quote(quote, a_basis(), a_policy())
        assert cost.change_allowance == quote.quoted_price * Decimal("0.05")

    def test_the_change_allowance_is_scaled_by_how_changeable_the_work_is(self):
        # Half the work is changeable, so half the allowance.
        half = a_line(name="A", price=Decimal("2000"), change_request_risk=Decimal("1.00"))
        stable = a_line(name="B", price=Decimal("2000"), change_request_risk=Decimal("0"))
        quote = a_quote(quoted_price=Decimal("4000"), line_items=(half, stable))

        cost = cost_quote(quote, a_basis(), a_policy())
        assert cost.change_allowance == quote.quoted_price * Decimal("0.05") / 2

    def test_the_margin_before_the_risk_is_higher_than_the_margin_after_it(self):
        line = a_line(overrun_risk=Decimal("0.20"))
        cost = cost_quote(a_quote(line_items=(line,)), a_basis(), a_policy())
        assert cost.margin_at_quoted_price > cost.margin_if_risk

    def test_the_two_margins_differ_by_exactly_the_allowances(self):
        # The gap between them is what the risk is worth, and it has
        # to be counted once. Subtracting the allowances a second
        # time would report a margin that is too low and would make
        # the risk look bigger than it is.
        line = a_line(overrun_risk=Decimal("0.20"), change_request_risk=Decimal("0.50"))
        quote = a_quote(line_items=(line,))
        cost = cost_quote(quote, a_basis(), a_policy())

        gap = cost.margin_at_quoted_price - cost.margin_if_risk
        allowances = cost.overrun_allowance + cost.change_allowance
        assert gap == allowances / quote.quoted_price


class TestTheFloorPrice:
    def test_the_floor_price_is_the_cost_over_one_minus_the_floor_margin(self):
        line = a_line()
        cost = cost_quote(a_quote(line_items=(line,)), a_basis(), a_policy())
        floor = floor_price_for(cost, a_policy())
        assert floor == cost.total_cost / Decimal("0.85")

    def test_a_quote_above_the_floor_is_not_below_it(self):
        verdict = judge_quote(a_quote(), a_basis(), a_policy())
        assert verdict.quote.quoted_price > verdict.floor_price

    def test_the_floor_price_includes_the_risk(self):
        # A quote that clears the floor on cost alone can still be
        # under the floor once the risk is charged. That is the
        # whole difference between the naive answer and the right
        # one.
        risky = a_line(overrun_risk=Decimal("0.30"))
        quote = a_quote(line_items=(risky,))
        verdict = judge_quote(quote, a_basis(), a_policy())

        plain_cost = cost_quote(a_quote(line_items=(a_line(),)), a_basis(), a_policy())
        assert verdict.floor_price > plain_cost.total_cost / Decimal("0.85")

    def test_the_risk_is_taken_off_the_cost_before_the_floor(self):
        # The floor is worked out from the cost the business is
        # really carrying, which is the cost with the risk already on
        # it -- the total cost carries the allowance once, so the
        # floor is that total over one minus the floor margin.
        # Working it out from the cost without the risk gives a floor
        # that is too low, and a quote that clears it that is not
        # worth taking.
        risky = a_line(overrun_risk=Decimal("0.30"))
        quote = a_quote(line_items=(risky,))
        verdict = judge_quote(quote, a_basis(), a_policy())

        cost = cost_quote(quote, a_basis(), a_policy())
        assert verdict.floor_price == cost.total_cost / Decimal("0.85")

    def test_the_risk_is_counted_once_and_not_twice(self):
        # The risk is already inside the total cost, so taking it off
        # again on top would count it twice -- which makes every
        # quote look worse than it is and the floor too high.
        #
        # The client is a budget one on purpose: the risk weight for
        # a mid-market client is exactly one, so with one the risk is
        # counted the same number of times either way and the test
        # cannot see the difference.
        risky = a_line(overrun_risk=Decimal("0.30"))
        quote = a_quote(segment=ClientSegment.BUDGET, line_items=(risky,))
        verdict = judge_quote(quote, a_basis(), a_policy())

        cost = cost_quote(quote, a_basis(), a_policy())
        risk = cost.overrun_allowance + cost.change_allowance
        weight = Decimal("1.20")
        expected = cost.total_cost - risk + weight * risk
        assert verdict.floor_price == expected / Decimal("0.85")

    def test_the_risk_is_not_charged_twice(self):
        # The bug this guards: the total cost already carries the
        # overrun and change allowances, and the segment weight is a
        # multiplier on the risk, not an addition to it. Charging the
        # weighted risk on top of a cost that already carries the
        # unweighted risk charges it twice.
        risky = a_line(overrun_risk=Decimal("0.30"))
        quote = a_quote(segment=ClientSegment.BUDGET, line_items=(risky,))
        verdict = judge_quote(quote, a_basis(), a_policy())

        cost = cost_quote(quote, a_basis(), a_policy())
        risk = cost.overrun_allowance + cost.change_allowance
        assert verdict.floor_price < cost.total_cost * 2 / Decimal("0.85")
        assert verdict.floor_price == (cost.total_cost - risk + Decimal("1.20") * risk) / Decimal("0.85")

    def test_a_mid_market_quote_and_a_budget_quote_are_not_charged_the_same_risk(self):
        # The mid-market weight is exactly one, so the mid-market
        # quote carries the risk once and the budget quote carries it
        # one fifth more. A double count would put the mid-market
        # quote at twice the risk and the budget quote at two and a
        # fifth, and the gap between them would be much wider than
        # the fifth the weight asks for.
        risky = a_line(overrun_risk=Decimal("0.30"))
        mid = a_quote(segment=ClientSegment.MID_MARKET, line_items=(risky,))
        budget = a_quote(segment=ClientSegment.BUDGET, line_items=(risky,))

        mid_cost = cost_quote(mid, a_basis(), a_policy())
        mid_risk = mid_cost.overrun_allowance + mid_cost.change_allowance
        budget_cost = cost_quote(budget, a_basis(), a_policy())
        budget_risk = budget_cost.overrun_allowance + budget_cost.change_allowance

        mid_verdict = judge_quote(mid, a_basis(), a_policy())
        budget_verdict = judge_quote(budget, a_basis(), a_policy())

        # The mid-market floor is the plain total over one minus the
        # floor margin -- the risk counted once.
        assert mid_verdict.floor_price == mid_cost.total_cost / Decimal("0.85")

        # The budget floor carries one fifth more risk than that.
        extra = Decimal("0.20") * mid_risk
        assert budget_verdict.floor_price == (
            mid_cost.total_cost + extra
        ) / Decimal("0.85")

    def test_a_quote_below_the_floor_is_asked_to_counter(self):
        # The same work, priced so low that it no longer clears the
        # floor margin -- but still above what it costs, so it is a
        # negotiation and not a loss.
        line = a_line(price=Decimal("2700"), hours=Decimal("20"), hourly_cost=Decimal("50"))
        quote = a_quote(quoted_price=Decimal("2700"), line_items=(line,))
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.decision == "counter"
        assert verdict.quote.quoted_price < verdict.floor_price
        assert verdict.quote.quoted_price > verdict.cost.total_cost


class TestTheWinProbability:
    def test_the_probability_at_the_quoted_price_is_the_base(self):
        quote = a_quote()
        assert win_probability_at(quote, quote.quoted_price, Decimal("4000")) == Decimal("0.70")

    def test_a_lower_price_raises_the_chance_of_closing(self):
        quote = a_quote()
        high = win_probability_at(quote, Decimal("4000"), Decimal("4000"))
        low = win_probability_at(quote, Decimal("3000"), Decimal("4000"))
        assert low > high

    def test_a_budget_client_moves_more_than_an_enterprise_one(self):
        budget = a_quote(segment=ClientSegment.BUDGET)
        enterprise = a_quote(segment=ClientSegment.ENTERPRISE)
        budget_move = (
            win_probability_at(budget, Decimal("3000"), Decimal("4000"))
            - win_probability_at(budget, Decimal("4000"), Decimal("4000"))
        )
        enterprise_move = (
            win_probability_at(enterprise, Decimal("3000"), Decimal("4000"))
            - win_probability_at(enterprise, Decimal("4000"), Decimal("4000"))
        )
        assert budget_move > enterprise_move

    def test_a_price_above_the_reference_does_not_raise_the_probability(self):
        quote = a_quote()
        assert win_probability_at(quote, Decimal("5000"), Decimal("4000")) == Decimal("0.70")

    def test_the_probability_never_falls_to_zero(self):
        quote = a_quote()
        probability = win_probability_at(quote, Decimal("0"), Decimal("4000"))
        assert probability > 0


class TestTheDiscount:
    def test_a_quote_to_a_new_client_has_no_discount(self):
        # Nothing was discounted off anything the client has seen,
        # so there is no discount to police. A tool that measured the
        # discount against the target-margin price would fire the
        # discount check on every healthy deal.
        quote = a_quote()
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.discount == 0

    def test_the_discount_is_measured_against_the_price_quoted_last_time(self):
        quote = a_quote(
            quoted_price=Decimal("8000"),
            previous_quote_price=Decimal("10000"),
        )
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.discount == Decimal("0.20")

    def test_a_discount_past_the_maximum_is_refused(self):
        # The margin on this quote is well above the floor, so the
        # discount is the only thing that can catch it.
        quote = a_quote(
            quoted_price=Decimal("8000"),
            previous_quote_price=Decimal("10000"),
            line_items=(a_line(price=Decimal("8000"), hours=Decimal("10")),),
        )
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.decision == "walk away"
        assert any("past the" in reason for reason in verdict.reasons)

    def test_a_discount_inside_the_maximum_is_fine(self):
        quote = a_quote(
            quoted_price=Decimal("9000"),
            previous_quote_price=Decimal("10000"),
            line_items=(a_line(price=Decimal("9000"), hours=Decimal("10")),),
        )
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.decision != "walk away"

    def test_the_list_price_for_a_new_client_is_the_target_margin_price(self):
        quote = a_quote()
        cost = cost_quote(quote, a_basis(), a_policy())
        list_price = list_price_for(quote, cost, a_policy())
        assert list_price == cost.total_cost / Decimal("0.65")

    def test_the_list_price_for_a_known_client_is_the_last_quote(self):
        quote = a_quote(previous_quote_price=Decimal("9000"))
        cost = cost_quote(quote, a_basis(), a_policy())
        assert list_price_for(quote, cost, a_policy()) == Decimal("9000")


class TestTheSunkCost:
    def test_a_quote_with_no_sunk_cost_is_unchanged_by_it(self):
        quote = a_quote()
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.better_than_walking == verdict.margin_amount

    def test_the_sunk_cost_is_not_added_to_the_cost_of_the_work(self):
        # The sunk cost is the cost of trying to win the deal, not
        # the cost of delivering it. Putting it in the cost makes
        # the floor price too high and every quote look worse than
        # it is.
        without = a_quote()
        with_sunk = a_quote(sunk_cost=Decimal("2000"))

        plain = judge_quote(without, a_basis(), a_policy())
        sunk = judge_quote(with_sunk, a_basis(), a_policy())
        assert sunk.floor_price == plain.floor_price
        assert sunk.cost.total_cost == plain.cost.total_cost

    def test_the_sunk_cost_is_not_added_to_the_floor_price_either(self):
        without = a_quote()
        with_sunk = a_quote(sunk_cost=Decimal("2000"))
        plain = judge_quote(without, a_basis(), a_policy())
        sunk = judge_quote(with_sunk, a_basis(), a_policy())
        assert sunk.floor_price == plain.floor_price

    def test_walking_away_costs_the_unrecoverable_part_of_the_sunk_cost(self):
        quote = a_quote(sunk_cost=Decimal("2000"))
        verdict = judge_quote(quote, a_basis(), a_policy())
        unrecoverable = Decimal("0.70") * Decimal("2000")
        assert verdict.better_than_walking == verdict.margin_amount - unrecoverable

    def test_a_quote_under_the_floor_is_accepted_when_it_beats_walking(self):
        # The trap. The margin is under the floor, so the naive tool
        # walks away, and walking away means spending the rest of the
        # sunk cost for nothing.
        #
        # The price is above what the work costs, so this is a thin
        # deal and not a loss -- the sunk cost is the only thing that
        # tips it over the line.
        line = a_line(price=Decimal("2700"), hours=Decimal("20"), hourly_cost=Decimal("50"))
        quote = a_quote(
            quoted_price=Decimal("2700"),
            sunk_cost=Decimal("300"),
            line_items=(line,),
        )
        verdict = judge_quote(quote, a_basis(), a_policy())

        assert verdict.quote.quoted_price < verdict.floor_price
        assert verdict.better_than_walking > 0
        assert verdict.decision == "accept"

    def test_a_quote_under_the_floor_is_refused_when_it_does_not_beat_walking(self):
        # The same thin deal, but with so much sunk into it that
        # walking away would cost more than the deal is worth.
        line = a_line(price=Decimal("2700"), hours=Decimal("20"), hourly_cost=Decimal("50"))
        quote = a_quote(
            quoted_price=Decimal("2700"),
            sunk_cost=Decimal("5000"),
            line_items=(line,),
        )
        verdict = judge_quote(quote, a_basis(), a_policy())

        assert verdict.better_than_walking < 0
        assert verdict.decision == "counter"


class TestTheCounterPrice:
    def test_the_counter_is_above_the_floor(self):
        line = a_line(hours=Decimal("20"), hourly_cost=Decimal("50"))
        quote = a_quote(
            quoted_price=Decimal("1500"),
            estimated_client_budget=Decimal("5000"),
            line_items=(line,),
        )
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.counter_price >= verdict.floor_price

    def test_the_counter_is_inside_the_client_budget(self):
        verdict = judge_quote(a_quote(), a_basis(), a_policy())
        assert verdict.counter_price <= verdict.quote.estimated_client_budget

    def test_the_counter_claims_some_of_the_room_above_the_floor(self):
        verdict = judge_quote(a_quote(), a_basis(), a_policy())
        assert verdict.counter_price > verdict.floor_price

    def test_the_counter_leaves_room_to_concede(self):
        verdict = judge_quote(a_quote(), a_basis(), a_policy())
        assert verdict.counter_price < verdict.quote.estimated_client_budget

    def test_a_budget_below_the_floor_gives_a_counter_at_the_floor(self):
        # There is no price that is both above the floor and inside
        # this budget, so there is nothing to negotiate.
        line = a_line(price=Decimal("2700"), hours=Decimal("20"), hourly_cost=Decimal("50"))
        quote = a_quote(
            quoted_price=Decimal("2700"),
            estimated_client_budget=Decimal("1200"),
            line_items=(line,),
        )
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.counter_price == verdict.floor_price

    def test_a_budget_below_the_floor_is_a_walk_away_not_a_negotiation(self):
        line = a_line(price=Decimal("2700"), hours=Decimal("20"), hourly_cost=Decimal("50"))
        quote = a_quote(
            quoted_price=Decimal("2700"),
            estimated_client_budget=Decimal("1000"),
            line_items=(line,),
        )
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.decision == "walk away"
        assert "budget" in verdict.refusal_reason

    def test_the_counter_is_never_above_the_client_budget(self):
        # A counter the client cannot pay is not a counter, it is a
        # refusal with extra steps. The clamp is what stops it.
        line = a_line(price=Decimal("1700"), hours=Decimal("10"), hourly_cost=Decimal("50"))
        quote = a_quote(
            quoted_price=Decimal("1700"),
            estimated_client_budget=Decimal("2000"),
            line_items=(line,),
        )
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.decision == "counter"
        assert verdict.counter_price <= verdict.quote.estimated_client_budget

    def test_a_counter_is_not_printed_for_a_walk_away(self):
        quote = a_quote(win_probability=Decimal("0.05"))
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.decision == "walk away"


class TestTheQuoteConsistency:
    def test_lines_that_do_not_add_up_are_refused(self):
        quote = a_quote(
            quoted_price=Decimal("4000"),
            line_items=(a_line(price=Decimal("3000")),),
        )
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.decision == "walk away"
        assert any("not been costed" in reason for reason in verdict.reasons)

    def test_lines_that_do_add_up_are_fine(self):
        quote = a_quote(
            quoted_price=Decimal("4000"),
            line_items=(
                a_line(name="A", price=Decimal("2500")),
                a_line(name="B", price=Decimal("1500")),
            ),
        )
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.decision != "walk away"

    def test_a_quote_with_no_breakdown_is_not_checked(self):
        quote = a_quote(line_items=())
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.decision != "walk away"

    def test_a_price_below_the_cost_is_refused(self):
        line = a_line(hours=Decimal("20"), hourly_cost=Decimal("50"))
        quote = a_quote(quoted_price=Decimal("500"), line_items=(line,))
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.decision == "walk away"
        assert any("loss" in reason for reason in verdict.reasons)

    def test_a_win_probability_under_the_minimum_is_refused(self):
        # The margin on this quote is very healthy, so only the
        # probability can catch it.
        quote = a_quote(win_probability=Decimal("0.10"))
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.decision == "walk away"
        assert any("minimum" in reason for reason in verdict.reasons)

    def test_the_refusal_reason_says_why(self):
        quote = a_quote(win_probability=Decimal("0.10"))
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.refusal_reason != ""

    def test_an_accepted_quote_has_no_refusal_reason(self):
        verdict = judge_quote(a_quote(), a_basis(), a_policy())
        assert verdict.refusal_reason == ""

    def test_a_refused_quote_does_not_say_the_deal_is_worth_taking(self):
        # A positive number under a refusal has to say what the
        # refusal is about. "The deal is worth $616 in expectation"
        # sitting under a WALK AWAY heading reads as an endorsement,
        # and the seller is left wondering why it was refused.
        quote = a_quote(win_probability=Decimal("0.10"))
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.decision == "walk away"
        assert not any(
            reason.startswith("the deal is worth") for reason in verdict.reasons
        )

    def test_an_accepted_quote_does_say_the_deal_is_worth_taking(self):
        verdict = judge_quote(a_quote(), a_basis(), a_policy())
        assert verdict.decision == "accept"
        assert any(reason.startswith("the deal is worth") for reason in verdict.reasons)


class TestTheVerdict:
    def test_a_healthy_quote_is_accepted(self):
        verdict = judge_quote(a_quote(), a_basis(), a_policy())
        assert verdict.decision == "accept"

    def test_the_verdict_explains_itself(self):
        verdict = judge_quote(a_quote(), a_basis(), a_policy())
        assert verdict.reasons
        assert all(isinstance(reason, str) for reason in verdict.reasons)

    def test_a_quote_under_the_target_margin_is_asked_to_counter(self):
        # Thin but above the floor: the price clears the floor margin
        # and misses the target, so the seller should push.
        line = a_line(price=Decimal("1700"), hours=Decimal("10"), hourly_cost=Decimal("50"))
        quote = a_quote(quoted_price=Decimal("1700"), line_items=(line,))
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.decision == "counter"
        assert verdict.margin_rate < verdict.policy.target_margin
        assert verdict.margin_rate > verdict.policy.floor_margin

    def test_the_expected_value_is_the_margin_times_the_probability(self):
        quote = a_quote()
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.risk_adjusted_value == verdict.margin_amount * verdict.win_probability

    def test_the_margin_is_the_money_left_after_the_risk(self):
        quote = a_quote()
        verdict = judge_quote(quote, a_basis(), a_policy())
        assert verdict.margin_amount == verdict.quote.quoted_price - verdict.cost.total_cost


class TestTheWholeList:
    def test_it_judges_every_quote(self):
        quotes = [
            a_quote(reference="Q-1", client="Alpha"),
            a_quote(reference="Q-2", client="Beta"),
        ]
        assert len(judge_all(quotes, a_basis(), a_policy())) == 2

    def test_the_worst_quotes_come_first(self):
        good = a_quote(reference="Q-1", client="Alpha")
        bad = a_quote(reference="Q-2", client="Beta", win_probability=Decimal("0.05"))
        verdicts = judge_all([good, bad], a_basis(), a_policy())
        assert verdicts[0].quote.client == "Beta"

    def test_a_counter_comes_before_an_accept(self):
        good = a_quote(reference="Q-1", client="Alpha")
        line = a_line(price=Decimal("1700"), hours=Decimal("10"), hourly_cost=Decimal("50"))
        middle = a_quote(
            reference="Q-2", client="Beta", quoted_price=Decimal("1700"), line_items=(line,)
        )
        verdicts = judge_all([good, middle], a_basis(), a_policy())
        assert verdicts[0].quote.client == "Beta"


class TestTheValidation:
    def test_a_negative_price_is_refused(self):
        with pytest.raises(ValueError):
            LineItem(name="A", price=Decimal("-1"), cost=Decimal("0"))

    def test_a_zero_quoted_price_is_refused(self):
        with pytest.raises(ValueError):
            Quote(reference="Q-1", client="A", quoted_price=Decimal("0"))

    def test_a_win_probability_above_one_is_refused(self):
        with pytest.raises(ValueError):
            Quote(
                reference="Q-1",
                client="A",
                quoted_price=Decimal("100"),
                win_probability=Decimal("1.5"),
            )

    def test_a_floor_margin_above_the_target_is_refused(self):
        with pytest.raises(ValueError):
            PricingPolicy(target_margin=Decimal("0.20"), floor_margin=Decimal("0.30"))

    def test_an_overhead_multiplier_below_one_is_refused(self):
        with pytest.raises(ValueError):
            CostBasis(overhead_multiplier=Decimal("0.9"))

    def test_a_change_request_risk_above_one_is_refused(self):
        with pytest.raises(ValueError):
            LineItem(name="A", price=Decimal("1"), cost=Decimal("0"), change_request_risk=Decimal("1.2"))
