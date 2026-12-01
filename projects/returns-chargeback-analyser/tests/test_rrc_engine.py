"""The arithmetic, and the rules about what may be compared.

The engine is where the money is decided, so these tests check the
arithmetic line by line. Every rule here was a mistake that had to be
found by running the thing and reading the output.
"""

from __future__ import annotations

import pytest

from rrc import (
    Case,
    Category,
    Policy,
    Reason,
    Reason_,
    Responsibility,
    Verdict,
    analyse,
    plan,
    responsibility_for,
)

POLICY = Policy(material_amount=500.0, horizon_months=12)


def a_reason(**overrides) -> Reason_:
    """One reason, with sensible defaults."""
    values = {
        "reason": Reason.WRONG_ITEM,
        "count": 100,
        "refund_amount": 40.0,
        "goods_cost": 15.0,
        "handling_cost": 2.0,
        "postage_cost": 4.0,
        "second_sale_share": 0.0,
        "recoverable": 0.0,
    }
    values.update(overrides)
    return Reason_(**values)


def a_category(**overrides) -> Category:
    """One category, with sensible defaults."""
    values = {
        "name": "clothing",
        "case": Case.RETURN,
        "margin_per_sale": 15.0,
        "reasons": (a_reason(),),
    }
    values.update(overrides)
    return Category(**values)


def one_cost(category=None, policy=None):
    """The cost of the only reason in a category."""
    book = analyse(category or a_category(), policy or POLICY)
    return book.costs[0]


class TestResponsibility:
    """Whose fault a reason is."""

    @pytest.mark.parametrize(
        "reason",
        [
            Reason.WRONG_ITEM,
            Reason.NOT_AS_DESCRIBED,
            Reason.ARRIVED_LATE,
            Reason.DUPLICATE,
        ],
    )
    def test_a_reason_the_business_caused_is_the_businesss(self, reason):
        assert responsibility_for(reason) is Responsibility.BUSINESS

    @pytest.mark.parametrize(
        "reason",
        [Reason.DAMAGED_IN_TRANSIT, Reason.NOT_RECEIVED],
    )
    def test_a_reason_the_carrier_caused_is_the_carriers(self, reason):
        assert responsibility_for(reason) is Responsibility.CARRIER

    def test_a_change_of_mind_is_the_customers(self):
        assert responsibility_for(Reason.CHANGED_MIND) is Responsibility.CUSTOMER

    def test_a_fraud_dispute_is_the_card_schemes(self):
        assert responsibility_for(Reason.FRAUD) is Responsibility.CARD_SCHEME

    def test_no_reason_given_is_nobodys(self):
        assert responsibility_for(Reason.NO_REASON_GIVEN) is Responsibility.UNKNOWN


class TestTheCostOfAReturn:
    """A return brings the goods back."""

    def test_the_refund_is_the_refund_times_the_count(self):
        cost = one_cost(a_category(reasons=(a_reason(count=140, refund_amount=42.0),)))
        assert cost.refund_total == pytest.approx(140 * 42.0)

    def test_the_goods_that_come_back_are_stock_again(self):
        cost = one_cost(a_category(reasons=(a_reason(count=100, goods_cost=15.0),)))
        assert cost.goods_back == pytest.approx(1_500.0)

    def test_goods_that_cannot_be_sold_again_are_lost(self):
        cost = one_cost(
            a_category(reasons=(a_reason(count=100, goods_cost=15.0, resaleable=False),))
        )
        assert cost.goods_back == 0.0
        assert cost.goods_lost == pytest.approx(1_500.0)

    def test_a_return_does_not_lose_the_margin(self):
        # The sale happened. Its margin was earned and then given back
        # with the refund, so it is not a separate loss on top.
        cost = one_cost(
            a_category(reasons=(a_reason(count=100),), margin_per_sale=20.0)
        )
        assert cost.margin_lost == 0.0

    def test_the_handling_and_the_postage_are_charged(self):
        cost = one_cost(
            a_category(
                reasons=(a_reason(count=100, handling_cost=2.0, postage_cost=4.0),)
            )
        )
        assert cost.handling_total == pytest.approx(200.0)
        assert cost.postage_total == pytest.approx(400.0)

    def test_postage_the_customer_pays_is_not_the_businesss_cost(self):
        cost = one_cost(
            a_category(
                reasons=(a_reason(count=100, postage_cost=4.0, business_pays_postage=False),)
            )
        )
        assert cost.postage_total == 0.0

    def test_the_second_sale_earns_a_second_margin(self):
        # A return that goes back on the shelf sells again, and the
        # business earns its margin on that sale too.
        cost = one_cost(
            a_category(
                reasons=(
                    a_reason(
                        count=100,
                        resaleable=True,
                        second_sale_share=0.70,
                    ),
                ),
                margin_per_sale=20.0,
            )
        )
        assert cost.second_sale == pytest.approx(20.0 * 0.70 * 100)

    def test_a_second_sale_of_nothing_is_nothing(self):
        cost = one_cost(
            a_category(
                reasons=(a_reason(count=100, resaleable=False, second_sale_share=0.70),),
                margin_per_sale=20.0,
            )
        )
        assert cost.second_sale == 0.0


class TestTheCostOfAChargeback:
    """A chargeback takes the money and keeps the goods."""

    def test_the_goods_never_come_back(self):
        cost = one_cost(
            a_category(case=Case.CHARGEBACK, reasons=(a_reason(count=100),))
        )
        assert cost.goods_back == 0.0
        assert cost.goods_lost == pytest.approx(1_500.0)

    def test_the_margin_was_never_earned_and_is_lost(self):
        cost = one_cost(
            a_category(
                case=Case.CHARGEBACK,
                reasons=(a_reason(count=100),),
                margin_per_sale=20.0,
            )
        )
        assert cost.margin_lost == pytest.approx(2_000.0)

    def test_there_is_no_second_sale(self):
        cost = one_cost(
            a_category(
                case=Case.CHARGEBACK,
                reasons=(a_reason(count=100, resaleable=True, second_sale_share=0.7),),
                margin_per_sale=20.0,
            )
        )
        assert cost.second_sale == 0.0


class TestTheRecovery:
    """What the business gets back."""

    def test_a_claimed_recovery_comes_off_the_cost(self):
        cost = one_cost(
            a_category(reasons=(a_reason(count=10, recoverable=100.0),))
        )
        assert cost.recovered_claimed == pytest.approx(1_000.0)

    def test_a_recovery_the_business_has_not_said_is_not_counted(self):
        # A recovery that has not been said is a hope, and a hope is
        # not a number.
        cost = one_cost(a_category(reasons=(a_reason(recoverable=None),)))
        assert cost.recovered == 0.0
        assert cost.recovered_claimed == 0.0

    def test_a_return_is_not_appealed_because_the_refund_is_already_given(self):
        cost = one_cost(
            a_category(
                case=Case.RETURN,
                reasons=(a_reason(count=10, refund_amount=100.0),),
                appeal_win_rate=0.5,
            )
        )
        assert cost.recovered_appealed == 0.0

    def test_a_chargeback_the_business_wins_comes_back(self):
        cost = one_cost(
            a_category(
                case=Case.CHARGEBACK,
                reasons=(a_reason(count=10, refund_amount=100.0),),
                appeal_win_rate=0.5,
            )
        )
        assert cost.recovered_appealed == pytest.approx(500.0)

    def test_a_chargeback_the_business_does_not_fight_is_not_recovered(self):
        cost = one_cost(
            a_category(
                case=Case.CHARGEBACK,
                reasons=(a_reason(count=10, refund_amount=100.0),),
                appeal_win_rate=0.5,
            ),
            Policy(material_amount=500.0, horizon_months=12, fights_chargebacks=False),
        )
        assert cost.recovered_appealed == 0.0


class TestTheRecoveryCannotExceedTheLoss:
    """A carrier that pays more than the loss is a gain, not a
    negative cost."""

    def test_a_cost_never_goes_below_zero(self):
        cost = one_cost(
            a_category(reasons=(a_reason(count=10, recoverable=10_000.0),))
        )
        assert cost.net_cost == 0.0

    def test_the_surplus_is_kept_and_reported(self):
        cost = one_cost(
            a_category(
                reasons=(
                    a_reason(
                        count=10,
                        refund_amount=10.0,
                        goods_cost=0.0,
                        handling_cost=0.0,
                        postage_cost=0.0,
                        recoverable=1_000.0,
                    ),
                )
            )
        )
        assert cost.net_cost == 0.0
        assert cost.recovery_surplus == pytest.approx(9_900.0)

    def test_a_category_total_is_never_smaller_than_its_biggest_reason(self):
        category = a_category(
            reasons=(
                a_reason(count=10, recoverable=10_000.0),
                a_reason(count=100, refund_amount=40.0),
            )
        )
        verdict = analyse(category, POLICY)
        assert verdict.total_cost >= verdict.costs[0].net_cost


class TestTheFix:
    """What fixing a reason is worth."""

    def test_the_fix_is_only_offered_for_the_businesss_own_fault(self):
        # A carrier's failure is claimed, not put right. Offering the
        # business a "fix" for something it does not control would rank
        # a claimable loss above a loss it can actually stop.
        category = a_category(
            reasons=(
                a_reason(
                    reason=Reason.NOT_RECEIVED,
                    count=100,
                    refund_amount=40.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=0.8,
                ),
            )
        )
        verdict = analyse(category, POLICY)
        assert verdict.to_fix is None
        assert verdict.verdict is not Verdict.FIX

    def test_a_carriers_failure_has_no_saving_priced_for_it(self):
        # The rule is not only that the carrier's loss is not offered
        # as the thing to fix: the business is not offered a "fix" for
        # something it does not control at all, so there is no saving
        # priced for it.
        category = a_category(
            reasons=(
                a_reason(
                    reason=Reason.NOT_RECEIVED,
                    count=100,
                    refund_amount=40.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=0.8,
                ),
            )
        )
        cost = analyse(category, POLICY).costs[0]
        assert cost.saving == 0.0
        assert cost.fix_cost == 0.0
        assert cost.pays_back is False

    def test_a_carriers_failure_is_not_a_fix_the_business_can_make(self):
        # The rule that decides this lives in one place and is carried
        # on the cost, so the selector and the engine cannot disagree
        # about it. A carrier's loss is claimed, not put right.
        category = a_category(
            reasons=(
                a_reason(
                    reason=Reason.NOT_RECEIVED,
                    count=100,
                    refund_amount=40.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=0.8,
                ),
            )
        )
        cost = analyse(category, POLICY).costs[0]
        assert cost.can_be_fixed is False

    def test_a_reason_the_business_caused_is_a_fix_it_can_make(self):
        category = a_category(
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=0.8,
                ),
            )
        )
        cost = analyse(category, POLICY).costs[0]
        assert cost.can_be_fixed is True

    def test_a_fraud_dispute_is_not_a_fix_when_the_business_does_not_fight_it(self):
        # A fraud check is a fix the business can make, but only if it
        # fights chargebacks at all.
        category = a_category(
            case=Case.CHARGEBACK,
            reasons=(
                a_reason(
                    reason=Reason.FRAUD,
                    count=100,
                    refund_amount=40.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=0.8,
                ),
            )
        )
        fought = analyse(category, POLICY).costs[0]
        not_fought = analyse(
            category, Policy(material_amount=500.0, horizon_months=12,
                             fights_chargebacks=False)
        ).costs[0]
        assert fought.can_be_fixed is True
        assert not_fought.can_be_fixed is False

    def test_a_carriers_failure_is_not_the_reason_to_fix(self):
        # Even when the business's own reason does not pay back, the
        # carrier's loss must not be promoted into its place.
        category = a_category(
            reasons=(
                a_reason(
                    reason=Reason.WRONG_ITEM,
                    count=100,
                    refund_amount=40.0,
                    fix_cost=1_000_000.0,
                    fix_effectiveness=0.8,
                ),
                a_reason(
                    reason=Reason.NOT_RECEIVED,
                    count=500,
                    refund_amount=40.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=0.8,
                ),
            )
        )
        verdict = analyse(category, POLICY)
        assert verdict.to_fix is None

    def test_a_fix_that_pays_back_is_the_one_to_do(self):
        category = a_category(
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=0.8,
                ),
            )
        )
        verdict = analyse(category, POLICY)
        assert verdict.to_fix is not None
        assert verdict.verdict is Verdict.FIX

    def test_a_fix_that_does_not_pay_back_is_not_offered(self):
        category = a_category(
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    fix_cost=1_000_000.0,
                    fix_effectiveness=0.8,
                ),
            )
        )
        verdict = analyse(category, POLICY)
        assert verdict.to_fix is None

    def test_the_saving_is_measured_over_the_horizon(self):
        # The fix is a one-off and the saving is a run rate, so they
        # are compared over the horizon and never against each other.
        category = a_category(
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        cost = analyse(category, POLICY).costs[0]
        # 100 x 40 = 4,000 a period, over 12 periods = 48,000, less the
        # 1,000 the fix costs.
        assert cost.saving == pytest.approx(48_000.0 - 1_000.0)

    def test_a_saving_below_the_material_amount_is_not_a_saving(self):
        # 40 a period over 12 periods is 480, less the 100 the fix
        # costs, is a saving of 380. It is positive, so the fix pays
        # back -- but it is below the material amount, so it is not
        # worth doing.
        category = a_category(
            reasons=(
                a_reason(
                    count=1,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=100.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        verdict = analyse(category, Policy(material_amount=500.0, horizon_months=12))
        cost = verdict.costs[0]
        assert cost.saving == pytest.approx(380.0)
        assert cost.pays_back is True
        assert verdict.to_fix is None

    def test_a_saving_above_the_material_amount_is_offered(self):
        category = a_category(
            reasons=(
                a_reason(
                    count=1,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=100.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        verdict = analyse(category, Policy(material_amount=200.0, horizon_months=12))
        assert verdict.to_fix is not None

    def test_the_cost_after_the_fix_is_on_the_horizon_basis(self):
        category = a_category(
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        cost = analyse(category, POLICY).costs[0]
        assert cost.cost_after_fix == pytest.approx(cost.net_cost_over - cost.saving)


class TestTheBasis:
    """A period figure and a horizon figure are never mixed."""

    def test_the_net_cost_is_for_one_period(self):
        cost = one_cost(a_category(reasons=(a_reason(count=100),)))
        assert cost.net_cost == pytest.approx(cost.net_cost_over / 12)

    def test_the_category_total_is_for_one_period(self):
        category = a_category(reasons=(a_reason(count=100),))
        verdict = analyse(category, POLICY)
        assert verdict.total_cost_over == pytest.approx(verdict.total_cost * 12)

    def test_the_book_total_is_for_one_period(self):
        book = plan((a_category(), a_category()), POLICY)
        assert book.total_cost_over == pytest.approx(book.total_cost * 12)

    def test_a_saving_cannot_be_larger_than_the_cost_it_saves(self):
        # The saving is over the horizon and so is the cost. A saving
        # bigger than the whole cost over the same horizon would mean
        # the arithmetic had mixed the two bases.
        category = a_category(
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        verdict = analyse(category, POLICY)
        assert verdict.to_fix is not None
        assert verdict.to_fix.saving < verdict.total_cost_over

    def test_the_horizon_the_business_states_is_the_one_used(self):
        category = a_category(reasons=(a_reason(count=100),))
        verdict = analyse(category, Policy(material_amount=500.0, horizon_months=36))
        assert verdict.total_cost_over == pytest.approx(verdict.total_cost * 36)

    def test_the_saving_is_measured_over_the_horizon_the_business_states(self):
        # A business that thinks three years ahead is not buying a fix
        # on a year's worth of savings. The saving has to run over the
        # horizon the business states.
        category = a_category(
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        year = analyse(category, Policy(material_amount=500.0, horizon_months=12))
        three_years = analyse(
            category, Policy(material_amount=500.0, horizon_months=36)
        )
        # 4,000 a period: 48,000 over a year, 144,000 over three.
        assert year.to_fix is not None
        assert three_years.to_fix is not None
        assert year.to_fix.saving == pytest.approx(47_000.0)
        assert three_years.to_fix.saving == pytest.approx(143_000.0)

    def test_the_cost_after_the_fix_uses_the_horizon_the_business_states(self):
        category = a_category(
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        verdict = analyse(category, Policy(material_amount=500.0, horizon_months=36))
        cost = verdict.costs[0]
        assert cost.horizon_months == 36
        assert cost.net_cost_over == pytest.approx(cost.net_cost * 36)


class TestTheRejectedFixes:
    """The fixes the business asked about and was told to drop."""

    def test_a_fix_that_does_not_pay_back_is_rejected(self):
        category = a_category(
            reasons=(
                a_reason(
                    count=1,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=100_000.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        verdict = analyse(category, POLICY)
        assert len(verdict.rejected_fixes) == 1
        assert verdict.rejected_fixes[0].fix_cost == pytest.approx(100_000.0)

    def test_a_fix_that_saves_too_little_is_rejected(self):
        # 40 a period over 12 periods is 480, less the 100 the fix
        # costs, is a saving of 380. It comes out ahead, but it is
        # below the 500 the business says is worth acting on, so it is
        # not worth doing -- and it has to be shown, because the
        # business asked.
        category = a_category(
            reasons=(
                a_reason(
                    count=1,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=100.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        verdict = analyse(category, Policy(material_amount=500.0, horizon_months=12))
        assert len(verdict.rejected_fixes) == 1
        assert verdict.rejected_fixes[0].saving == pytest.approx(380.0)

    def test_a_fix_that_is_worth_doing_is_not_rejected(self):
        category = a_category(
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=0.8,
                ),
            )
        )
        verdict = analyse(category, POLICY)
        assert verdict.rejected_fixes == ()
        assert verdict.to_fix is not None

    def test_a_carriers_loss_is_not_a_rejected_fix(self):
        # There is no fix to turn down for a carrier's failure -- there
        # is a claim to make. Showing a rejected fix would be asking the
        # business to spend money on something it does not control.
        category = a_category(
            reasons=(
                a_reason(
                    reason=Reason.NOT_RECEIVED,
                    count=100,
                    refund_amount=40.0,
                    fix_cost=100_000.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        verdict = analyse(category, POLICY)
        assert verdict.rejected_fixes == ()

    def test_a_second_fix_that_pays_back_is_a_candidate_too(self):
        # The tool names one reason to fix, but a category can have two
        # fixes worth making, and the business asked about both.
        category = a_category(
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=1.0,
                ),
                a_reason(
                    reason=Reason.NOT_AS_DESCRIBED,
                    count=38,
                    refund_amount=42.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=100.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        verdict = analyse(category, POLICY)
        assert len(verdict.candidate_fixes) == 2
        assert verdict.to_fix is verdict.candidate_fixes[0]

    def test_a_rejected_fix_is_not_a_candidate(self):
        category = a_category(
            reasons=(
                a_reason(
                    count=1,
                    refund_amount=40.0,
                    goods_cost=0.0,
                    handling_cost=0.0,
                    postage_cost=0.0,
                    fix_cost=100_000.0,
                    fix_effectiveness=1.0,
                ),
            )
        )
        verdict = analyse(category, POLICY)
        assert verdict.candidate_fixes == ()


class TestTheVerdict:
    """What the tool says to do."""

    def test_a_reason_worth_fixing_is_a_fix(self):
        category = a_category(
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=0.8,
                ),
            )
        )
        assert analyse(category, POLICY).verdict is Verdict.FIX

    def test_a_loss_the_business_cannot_stop_is_an_accept(self):
        category = a_category(
            reasons=(
                a_reason(
                    reason=Reason.CHANGED_MIND,
                    count=100,
                    refund_amount=40.0,
                ),
            )
        )
        assert analyse(category, POLICY).verdict is Verdict.ACCEPT

    def test_a_category_that_costs_nothing_is_an_ignore(self):
        category = a_category(
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    recoverable=1_000.0,
                ),
            )
        )
        assert analyse(category, POLICY).verdict is Verdict.IGNORE

    def test_the_reason_names_the_reason_to_fix(self):
        category = a_category(
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=0.8,
                ),
            )
        )
        verdict = analyse(category, POLICY)
        assert "wrong item" in verdict.reason_text

    def test_the_reason_says_the_saving_and_the_horizon(self):
        category = a_category(
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=0.8,
                ),
            )
        )
        verdict = analyse(category, POLICY)
        assert "over 12 periods" in verdict.reason_text

    def test_the_reason_says_a_change_of_mind_is_not_a_failure(self):
        # "Nothing is worth putting right: the dearest reason costs X
        # and putting it right would cost more than it saves" is a
        # sentence that sends somebody looking for a fix that does not
        # exist.
        category = a_category(
            reasons=(
                a_reason(
                    reason=Reason.CHANGED_MIND,
                    count=100,
                    refund_amount=40.0,
                ),
            )
        )
        verdict = analyse(category, POLICY)
        assert "changed their mind" in verdict.reason_text
        assert "cost more than it saves" not in verdict.reason_text

    def test_the_reason_says_a_carrier_loss_should_be_claimed(self):
        category = a_category(
            reasons=(
                a_reason(
                    reason=Reason.NOT_RECEIVED,
                    count=100,
                    refund_amount=40.0,
                ),
            )
        )
        verdict = analyse(category, POLICY)
        assert "claimed" in verdict.reason_text

    def test_the_saving_is_only_booked_for_the_reason_to_fix(self):
        # A reason that costs money but is not worth fixing has no
        # saving to book.
        category = a_category(
            reasons=(
                a_reason(
                    reason=Reason.CHANGED_MIND,
                    count=100,
                    refund_amount=40.0,
                ),
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=0.8,
                ),
            )
        )
        verdict = analyse(category, POLICY)
        assert verdict.total_saving == pytest.approx(verdict.to_fix.saving)


class TestTheBook:
    """Every category, costed."""

    def test_the_book_costs_every_category(self):
        book = plan((a_category(), a_category(name="shoes")), POLICY)
        assert len(book.verdicts) == 2

    def test_the_book_is_ordered_by_what_it_costs(self):
        dear = a_category(name="dear", reasons=(a_reason(count=1000),))
        cheap = a_category(name="cheap", reasons=(a_reason(count=1, refund_amount=1.0),))
        book = plan((cheap, dear), POLICY)
        assert book.verdicts[0].category.name == "dear"

    def test_the_book_names_what_is_worth_fixing(self):
        fixable = a_category(
            name="clothing",
            reasons=(
                a_reason(
                    count=100,
                    refund_amount=40.0,
                    fix_cost=1_000.0,
                    fix_effectiveness=0.8,
                ),
            ),
        )
        book = plan((fixable,), POLICY)
        assert book.total_saving > 0
        assert len(book.worth_fixing) == 1

    def test_an_empty_book_is_empty(self):
        book = plan((), POLICY)
        assert book.verdicts == ()
        assert book.total_cost == 0.0


class TestTheInputs:
    """The business cannot say nonsense."""

    def test_a_negative_count_is_refused(self):
        with pytest.raises(ValueError):
            a_reason(count=-1)

    def test_a_negative_refund_is_refused(self):
        with pytest.raises(ValueError):
            a_reason(refund_amount=-1.0)

    def test_a_second_sale_share_over_one_is_refused(self):
        with pytest.raises(ValueError):
            a_reason(second_sale_share=1.5)

    def test_a_fix_effectiveness_over_one_is_refused(self):
        with pytest.raises(ValueError):
            a_reason(fix_effectiveness=2.0)

    def test_a_negative_margin_is_refused(self):
        with pytest.raises(ValueError):
            a_category(margin_per_sale=-1.0)

    def test_a_horizon_of_no_months_is_refused(self):
        with pytest.raises(ValueError):
            Policy(horizon_months=0)

    def test_an_appeal_win_rate_over_one_is_refused(self):
        with pytest.raises(ValueError):
            a_category(appeal_win_rate=1.5)
