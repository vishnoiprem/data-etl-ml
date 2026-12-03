"""The judgement: what the business has earned from a supplier, and
whether it can still have it.

These tests pin the rules the engine applies, and each one of them
pins a rule that was once broken. A test that cannot fail on the
broken code is not guarding anything, so every rule here has a revert
in `check_rbt_regressions.py` that puts the old behaviour back and
checks the suite goes red.
"""

import pytest

from rbt import (
    Agreement,
    Band,
    Period,
    Policy,
    Tier,
    Verdict,
    analyse,
    book,
)

POLICY = Policy(
    material_amount=1_000.0,
    collection_rate=0.90,
    chase_rate=0.80,
)


def an_agreement(**overrides) -> Agreement:
    """An agreement with three bands, unless overridden."""
    fields = {
        "supplier": "steelworks",
        "bands": (
            Band(threshold=100_000.0, rate=0.02, name="silver"),
            Band(threshold=250_000.0, rate=0.035, name="gold"),
            Band(threshold=500_000.0, rate=0.05, name="platinum"),
        ),
    }
    fields.update(overrides)
    return Agreement(**fields)


def a_period(**overrides) -> Period:
    """A period that reached the gold band, unless overridden."""
    fields = {
        "label": "Q1",
        "spend": 260_000.0,
        "days_to_claim": 41,
    }
    fields.update(overrides)
    return Period(**fields)


class TestTheTier:
    """Which band the spending reached."""

    def test_the_highest_band_reached_is_the_one_that_applies(self):
        verdict = analyse(a_period(), an_agreement(), POLICY)
        assert verdict.reached_band is not None
        assert verdict.reached_band.name == "gold"

    def test_spend_below_the_lowest_band_reaches_no_band(self):
        verdict = analyse(a_period(spend=50_000.0), an_agreement(), POLICY)
        assert verdict.reached_band is None
        assert verdict.tier is Tier.NONE

    def test_spend_exactly_on_the_threshold_reaches_the_band(self):
        verdict = analyse(a_period(spend=250_000.0), an_agreement(), POLICY)
        assert verdict.reached_band is not None
        assert verdict.reached_band.name == "gold"

    def test_the_bands_do_not_have_to_be_in_order(self):
        agreement = an_agreement(
            bands=(
                Band(threshold=500_000.0, rate=0.05, name="platinum"),
                Band(threshold=100_000.0, rate=0.02, name="silver"),
            )
        )
        verdict = analyse(a_period(spend=260_000.0), agreement, POLICY)
        assert verdict.reached_band.name == "silver"

    def test_an_agreement_with_no_bands_reaches_no_band(self):
        verdict = analyse(
            a_period(), an_agreement(bands=()), POLICY
        )
        assert verdict.reached_band is None
        assert verdict.earned == pytest.approx(0.0)


class TestTheQualifyingSpend:
    """Only some of the spend counts."""

    def test_all_the_spend_qualifies_by_default(self):
        verdict = analyse(a_period(), an_agreement(), POLICY)
        assert verdict.qualifying_spend == pytest.approx(260_000.0)

    def test_only_the_qualifying_share_counts(self):
        agreement = an_agreement(qualifying_share=0.75)
        verdict = analyse(a_period(), agreement, POLICY)
        assert verdict.qualifying_spend == pytest.approx(195_000.0)

    def test_spend_that_does_not_qualify_does_not_reach_a_band(self):
        # 260,000 of spend, of which only a quarter qualifies, is
        # 65,000 -- below the silver band. Counting the whole spend
        # would have reached gold and claimed a rebate the supplier
        # never owed.
        agreement = an_agreement(qualifying_share=0.25)
        verdict = analyse(a_period(), agreement, POLICY)
        assert verdict.reached_band is None
        assert verdict.earned == pytest.approx(0.0)

    def test_the_rebate_is_on_the_qualifying_spend_and_not_on_all_of_it(self):
        agreement = an_agreement(qualifying_share=0.75)
        verdict = analyse(a_period(), agreement, POLICY)
        assert verdict.earned == pytest.approx(195_000.0 * 0.02)


class TestTheRebate:
    """What the business earned."""

    def test_the_rebate_is_the_rate_on_the_qualifying_spend(self):
        verdict = analyse(a_period(), an_agreement(), POLICY)
        assert verdict.earned == pytest.approx(260_000.0 * 0.035)

    def test_nothing_is_earned_without_a_band(self):
        verdict = analyse(a_period(spend=10_000.0), an_agreement(), POLICY)
        assert verdict.earned == pytest.approx(0.0)


class TestTheClaimWindow:
    """Whether the money can still be claimed."""

    def test_a_rebate_can_be_claimed_while_the_window_is_open(self):
        verdict = analyse(a_period(days_to_claim=41), an_agreement(), POLICY)
        assert verdict.claimable
        assert verdict.recoverable > 0

    def test_a_rebate_cannot_be_claimed_once_the_window_has_closed(self):
        verdict = analyse(a_period(days_to_claim=-23), an_agreement(), POLICY)
        assert not verdict.claimable
        assert verdict.recoverable == pytest.approx(0.0)

    def test_a_rebate_lost_to_a_closed_window_is_not_recoverable(self):
        # This is the whole point of the tool. A rebate that was
        # earned and never claimed is money the business has already
        # lost, and reporting it as recoverable sends somebody to
        # chase something that cannot be chased.
        verdict = analyse(a_period(days_to_claim=-23), an_agreement(), POLICY)
        assert verdict.earned == pytest.approx(9_100.0)
        assert verdict.recoverable == pytest.approx(0.0)

    def test_a_closed_window_is_a_lapse(self):
        verdict = analyse(a_period(days_to_claim=-23), an_agreement(), POLICY)
        assert verdict.tier is Tier.LAPSED

    def test_a_lapsed_rebate_is_worth_renegotiating(self):
        verdict = analyse(a_period(days_to_claim=-23), an_agreement(), POLICY)
        assert verdict.verdict is Verdict.RENEGOTIATE

    def test_a_zero_day_window_is_closed(self):
        verdict = analyse(a_period(days_to_claim=0), an_agreement(), POLICY)
        assert not verdict.claimable


class TestTheCollectionRate:
    """The business will not get the whole rebate."""

    def test_the_recoverable_is_the_earned_times_the_collection_rate(self):
        verdict = analyse(a_period(), an_agreement(), POLICY)
        assert verdict.recoverable == pytest.approx(9_100.0 * 0.90)

    def test_a_full_collection_rate_collects_the_whole_rebate(self):
        verdict = analyse(a_period(), an_agreement(), Policy(collection_rate=1.0))
        assert verdict.recoverable == pytest.approx(9_100.0)

    def test_no_collection_rate_collects_nothing(self):
        verdict = analyse(a_period(), an_agreement(), Policy(collection_rate=0.0))
        assert verdict.recoverable == pytest.approx(0.0)


class TestTheMaterialAmount:
    """A rebate too small to chase is not a claim."""

    def test_a_claim_over_the_material_amount_is_worth_claiming(self):
        verdict = analyse(a_period(), an_agreement(), POLICY)
        assert verdict.verdict is Verdict.CLAIM

    def test_a_claim_under_the_material_amount_is_not_worth_claiming(self):
        agreement = an_agreement(
            bands=(Band(threshold=5_000.0, rate=0.01, name="standard"),)
        )
        verdict = analyse(a_period(spend=6_400.0), agreement, POLICY)
        assert verdict.recoverable < POLICY.material_amount
        assert verdict.verdict is not Verdict.CLAIM

    def test_a_small_claim_is_not_the_same_as_nothing(self):
        # There is money owed, and it is too small to chase on its
        # own. That is not the same as there being nothing to do, and
        # the tool has to say which one it is.
        agreement = an_agreement(
            bands=(Band(threshold=5_000.0, rate=0.01, name="standard"),)
        )
        verdict = analyse(a_period(spend=6_400.0), agreement, POLICY)
        assert verdict.verdict is Verdict.MINOR
        assert verdict.recoverable > 0

    def test_a_small_claim_is_not_in_the_list_of_claims_worth_making(self):
        small = an_agreement(
            supplier="stationers",
            bands=(Band(threshold=5_000.0, rate=0.01, name="standard"),),
        )
        big = an_agreement()
        b = book(
            (
                (a_period(spend=6_400.0), small),
                (a_period(), big),
            ),
            POLICY,
        )
        assert [v.agreement.supplier for v in b.worth_claiming] == ["steelworks"]

    def test_a_small_claim_is_still_counted_as_recoverable(self):
        # It is not worth chasing, but it is still money the business
        # is owed, and the total has to say so.
        agreement = an_agreement(
            bands=(Band(threshold=5_000.0, rate=0.01, name="standard"),)
        )
        b = book(((a_period(spend=6_400.0), agreement),), POLICY)
        assert b.total_recoverable > 0
        assert b.worth_claiming_total == pytest.approx(0.0)


class TestTheChase:
    """Whether spending more to reach the next tier is worth it."""

    def test_the_chase_spend_is_the_gap_to_the_next_band(self):
        agreement = an_agreement(
            bands=(
                Band(threshold=40_000.0, rate=0.01, name="standard"),
                Band(threshold=50_000.0, rate=0.06, name="preferred"),
            )
        )
        verdict = analyse(a_period(spend=44_000.0), agreement, POLICY)
        assert verdict.chase_spend == pytest.approx(6_000.0)

    def test_the_chase_spend_is_the_total_spend_and_not_the_qualifying_spend(self):
        # The gap is 6,000 of *qualifying* spend, but the business
        # only gets 75% of its spend to count, so it has to spend
        # 8,000 to get 6,000 that counts.
        agreement = an_agreement(
            bands=(
                Band(threshold=40_000.0, rate=0.01, name="standard"),
                Band(threshold=50_000.0, rate=0.06, name="preferred"),
            ),
            qualifying_share=0.75,
        )
        verdict = analyse(a_period(spend=40_000.0), agreement, POLICY)
        assert verdict.chase_spend == pytest.approx(13_333.3333, rel=1e-4)

    def test_the_chase_is_worth_it_when_the_rate_step_beats_the_extra_spend(self):
        agreement = an_agreement(
            bands=(
                Band(threshold=40_000.0, rate=0.01, name="standard"),
                Band(threshold=46_000.0, rate=0.08, name="preferred"),
            )
        )
        verdict = analyse(a_period(spend=44_000.0), agreement, POLICY)
        assert verdict.chase_worth is not None
        assert verdict.chase_worth > 0
        assert verdict.verdict is Verdict.CHASE

    def test_the_chase_is_not_worth_it_when_it_costs_more_than_it_earns(self):
        agreement = an_agreement(
            bands=(
                Band(threshold=80_000.0, rate=0.02, name="standard"),
                Band(threshold=100_000.0, rate=0.05, name="preferred"),
            )
        )
        verdict = analyse(a_period(spend=94_000.0), agreement, POLICY)
        assert verdict.chase_worth is not None
        assert verdict.chase_worth < 0
        assert verdict.verdict is not Verdict.CHASE

    def test_the_chase_counts_the_rebate_the_business_would_have_had_anyway(self):
        # Reaching the new band earns the new rate on *all* the
        # qualifying spend, but the business would have had the old
        # rate anyway. Counting the whole new rebate would claim the
        # money it already had.
        agreement = an_agreement(
            bands=(
                Band(threshold=40_000.0, rate=0.01, name="standard"),
                Band(threshold=50_000.0, rate=0.06, name="preferred"),
            )
        )
        verdict = analyse(a_period(spend=44_000.0), agreement, POLICY)
        gain = (0.06 * 50_000.0 - 0.01 * 44_000.0) * 0.80
        assert verdict.chase_worth == pytest.approx(gain - 6_000.0)

    def test_there_is_nothing_to_chase_when_the_top_band_is_reached(self):
        # The spend has to reach the *highest* band, otherwise there is
        # still a band above it and there is something to chase.
        agreement = an_agreement(
            bands=(
                Band(threshold=100_000.0, rate=0.02, name="silver"),
                Band(threshold=250_000.0, rate=0.035, name="gold"),
            )
        )
        verdict = analyse(a_period(spend=260_000.0), agreement, POLICY)
        assert verdict.reached_band.name == "gold"
        assert verdict.chase_spend is None

    def test_there_is_nothing_to_chase_when_there_are_no_bands(self):
        verdict = analyse(a_period(), an_agreement(bands=()), POLICY)
        assert verdict.chase_spend is None

    def test_a_chase_is_worth_more_than_a_small_claim_it_sits_alongside(self):
        # A period with a small claim and a worthwhile chase must
        # report the chase, or the chase is hidden behind the claim.
        agreement = an_agreement(
            bands=(
                Band(threshold=40_000.0, rate=0.01, name="standard"),
                Band(threshold=46_000.0, rate=0.08, name="preferred"),
            )
        )
        verdict = analyse(a_period(spend=44_000.0), agreement, POLICY)
        assert verdict.recoverable < POLICY.material_amount
        assert verdict.verdict is Verdict.CHASE


class TestTheReason:
    """The sentence under the verdict."""

    def test_the_reason_says_why_the_verdict_is_what_it_is(self):
        verdict = analyse(a_period(), an_agreement(), POLICY)
        assert "earned" in verdict.reason_text
        assert "days left" in verdict.reason_text

    def test_the_reason_of_a_lapsed_period_says_the_money_is_gone(self):
        verdict = analyse(a_period(days_to_claim=-23), an_agreement(), POLICY)
        assert "the money is gone" in verdict.reason_text

    def test_the_reason_of_a_chase_is_about_the_chase(self):
        agreement = an_agreement(
            bands=(
                Band(threshold=40_000.0, rate=0.01, name="standard"),
                Band(threshold=46_000.0, rate=0.08, name="preferred"),
            )
        )
        verdict = analyse(a_period(spend=44_000.0), agreement, POLICY)
        assert verdict.verdict is Verdict.CHASE
        assert "would reach the next tier" in verdict.reason_text

    def test_the_reason_of_a_small_claim_says_it_is_too_small(self):
        agreement = an_agreement(
            bands=(Band(threshold=5_000.0, rate=0.01, name="standard"),)
        )
        verdict = analyse(a_period(spend=6_400.0), agreement, POLICY)
        assert "less than the" in verdict.reason_text

    def test_each_reason_is_about_the_verdict_it_is_printed_under(self):
        cases = [
            (a_period(), an_agreement()),
            (a_period(days_to_claim=-23), an_agreement()),
            (
                a_period(spend=6_400.0),
                an_agreement(bands=(Band(threshold=5_000.0, rate=0.01),)),
            ),
            (
                a_period(spend=44_000.0),
                an_agreement(
                    bands=(
                        Band(threshold=40_000.0, rate=0.01),
                        Band(threshold=46_000.0, rate=0.08),
                    )
                ),
            ),
        ]
        reasons = set()
        for period, agreement in cases:
            verdict = analyse(period, agreement, POLICY)
            reasons.add(verdict.reason_text)
        assert len(reasons) == len(cases)


class TestTheBook:
    """The whole book."""

    def test_the_totals_add_up(self):
        b = book(((a_period(), an_agreement()),), POLICY)
        assert b.total_earned == pytest.approx(9_100.0)
        assert b.total_recoverable == pytest.approx(9_100.0 * 0.90)

    def test_the_lapsed_total_is_only_the_money_lost_to_a_closed_window(self):
        # The collection rate takes money off every open claim too,
        # but that money is not lost to a deadline and must not be
        # counted as though it were.
        open_period = a_period()
        lapsed = a_period(label="Q4", spend=215_000.0, days_to_claim=-23)
        agreement = an_agreement(
            bands=(Band(threshold=200_000.0, rate=0.04, name="partner"),)
        )
        b = book(((open_period, agreement), (lapsed, agreement)), POLICY)
        assert b.total_lapsed == pytest.approx(215_000.0 * 0.04)

    def test_the_lapsed_money_is_not_counted_as_uncollected_as_well(self):
        # A lapsed rebate was earned and never recoverable, so the
        # whole of it is in the lapsed total. If it is also in the
        # uncollected total, the reader adds two summary lines and gets
        # the same loss counted twice.
        lapsed = a_period(label="Q4", spend=215_000.0, days_to_claim=-23)
        agreement = an_agreement(
            bands=(Band(threshold=200_000.0, rate=0.04, name="partner"),)
        )
        b = book(((lapsed, agreement),), POLICY)
        assert b.total_lapsed == pytest.approx(8_600.0)
        assert b.total_uncollected == pytest.approx(0.0)

    def test_the_two_loss_totals_never_overlap(self):
        # The whole point: the reader adds the two lines together and
        # has to get the total loss.
        open_period = a_period()
        lapsed = a_period(label="Q4", spend=215_000.0, days_to_claim=-23)
        agreement = an_agreement(
            bands=(Band(threshold=200_000.0, rate=0.04, name="partner"),)
        )
        b = book(((open_period, agreement), (lapsed, agreement)), POLICY)
        # The open claim earned 10,400 and will collect 9,360, so 1,040
        # of it is the collection rate and nothing more.
        assert b.total_uncollected == pytest.approx(1_040.0)
        assert b.total_lapsed + b.total_uncollected == pytest.approx(
            b.total_earned - b.total_recoverable
        )

    def test_the_worth_claiming_total_is_the_sum_of_the_worth_claiming_list(self):
        b = book(((a_period(), an_agreement()),), POLICY)
        assert b.worth_claiming_total == pytest.approx(
            sum(v.recoverable for v in b.worth_claiming)
        )

    def test_the_periods_are_ordered_by_what_can_be_claimed(self):
        small = an_agreement(
            supplier="small",
            bands=(Band(threshold=5_000.0, rate=0.01, name="standard"),),
        )
        b = book(
            (
                (a_period(spend=6_400.0), small),
                (a_period(), an_agreement()),
            ),
            POLICY,
        )
        assert b.verdicts[0].agreement.supplier == "steelworks"

    def test_an_empty_book_has_nothing_in_it(self):
        b = book((), POLICY)
        assert b.total_earned == pytest.approx(0.0)
        assert b.worth_claiming == ()


class TestTheInputs:
    """The tool refuses inputs that make no sense."""

    def test_a_negative_spend_is_refused(self):
        with pytest.raises(ValueError, match="spend cannot be negative"):
            a_period(spend=-1.0)

    def test_a_rate_above_one_is_refused(self):
        with pytest.raises(ValueError, match="rebate rate"):
            Band(threshold=1.0, rate=1.5)

    def test_a_negative_threshold_is_refused(self):
        with pytest.raises(ValueError, match="threshold cannot be negative"):
            Band(threshold=-1.0, rate=0.1)

    def test_a_qualifying_share_above_one_is_refused(self):
        with pytest.raises(ValueError, match="qualifying share"):
            an_agreement(qualifying_share=1.5)

    def test_a_collection_rate_above_one_is_refused(self):
        with pytest.raises(ValueError, match="collection rate"):
            Policy(collection_rate=1.5)

    def test_a_negative_material_amount_is_refused(self):
        with pytest.raises(ValueError, match="material amount"):
            Policy(material_amount=-1.0)
