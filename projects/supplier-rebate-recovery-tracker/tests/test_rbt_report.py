"""What the reader sees.

The report is where the tool meets a person, and a number that is
presented wrongly is worse than a number that is missing. These tests
pin the rules the report applies, and each one of them pins a rule
that was once broken -- there is a revert for every rule in
`check_rbt_regressions.py` that puts the old presentation back and
checks the suite goes red.
"""

import pytest

from rbt import (
    Band,
    Period,
    Policy,
    Verdict,
    analyse,
    book,
)
from rbt.report import render_book, render_period, render_report

POLICY = Policy(
    material_amount=1_000.0,
    collection_rate=0.90,
    chase_rate=0.80,
)


def an_agreement(**overrides):
    """An agreement with three bands, unless overridden."""
    from rbt import Agreement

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


def small_agreement(**overrides):
    """An agreement whose rebate is too small to chase on its own."""
    fields = {
        "supplier": "stationers",
        "bands": (Band(threshold=5_000.0, rate=0.01, name="standard"),),
    }
    fields.update(overrides)
    return an_agreement(**fields)


def chase_agreement():
    """An agreement one tier below a jump that is worth reaching."""
    return an_agreement(
        supplier="bearingco",
        bands=(
            Band(threshold=40_000.0, rate=0.01, name="standard"),
            Band(threshold=46_000.0, rate=0.08, name="preferred"),
        ),
    )


class TestTheVerdictLine:
    """The headline of each period."""

    def test_the_verdict_is_shown(self):
        lines = render_period(analyse(a_period(), an_agreement(), POLICY))
        assert any("VERDICT      CLAIM" in line for line in lines)

    def test_the_reason_is_shown_next_to_the_verdict(self):
        lines = render_period(analyse(a_period(), an_agreement(), POLICY))
        joined = "\n".join(lines)
        assert "WHY" in joined
        assert "days left to claim it" in joined


class TestTheSpend:
    """What was spent and what of it counts."""

    def test_the_spend_and_the_qualifying_spend_are_both_shown(self):
        lines = render_period(
            analyse(a_period(), an_agreement(qualifying_share=0.75), POLICY)
        )
        joined = "\n".join(lines)
        assert "260,000.00" in joined
        assert "195,000.00" in joined

    def test_the_qualifying_share_is_shown_as_the_share_it_is(self):
        # The share was rendered as a whole number of percent, so 0.755
        # was shown as 76%. That is not a rounding of the share; it is
        # a different share, and the reader checks their own
        # arithmetic against it.
        lines = render_period(
            analyse(a_period(), an_agreement(qualifying_share=0.755), POLICY)
        )
        joined = "\n".join(lines)
        assert "(75.5%)" in joined
        assert "(76%)" not in joined


class TestTheTier:
    """Which tier, and at what rate."""

    def test_the_tier_and_its_threshold_are_shown(self):
        lines = render_period(analyse(a_period(), an_agreement(), POLICY))
        joined = "\n".join(lines)
        assert "gold" in joined
        assert "250,000.00" in joined

    def test_the_rate_is_shown_at_the_rate_it_is(self):
        lines = render_period(analyse(a_period(), an_agreement(), POLICY))
        joined = "\n".join(lines)
        assert "3.5%" in joined

    def test_no_tier_is_said_plainly(self):
        lines = render_period(
            analyse(a_period(spend=10_000.0), an_agreement(), POLICY)
        )
        assert any("no tier" in line for line in lines)


class TestTheClaim:
    """What can still be claimed."""

    def test_the_days_left_are_shown(self):
        lines = render_period(analyse(a_period(), an_agreement(), POLICY))
        assert any("41 days left" in line for line in lines)

    def test_the_collection_rate_is_stated(self):
        lines = render_period(analyse(a_period(), an_agreement(), POLICY))
        joined = "\n".join(lines)
        assert "90% collection rate" in joined

    def test_a_closed_window_says_so_without_showing_a_collection_figure(self):
        # The figure was shown and then taken away underneath, which
        # leaves the number in the reader's head.
        lines = render_period(
            analyse(a_period(days_to_claim=-23), an_agreement(), POLICY)
        )
        joined = "\n".join(lines)
        assert "the window closed 23 days ago" in joined
        assert "collection rate" not in joined

    def test_no_tier_means_nothing_to_claim(self):
        lines = render_period(
            analyse(a_period(spend=10_000.0), an_agreement(), POLICY)
        )
        joined = "\n".join(lines)
        assert "no tier was reached" in joined


class TestTheChase:
    """Whether to spend more."""

    def test_the_chase_spend_is_shown(self):
        lines = render_period(
            analyse(a_period(spend=44_000.0), chase_agreement(), POLICY)
        )
        assert any("2,000.00" in line for line in lines)

    def test_the_chase_spend_is_described_as_spend(self):
        # The line said "spending more  2,000.00" and the reader had
        # to work out whether that was spend, rebate, or something
        # else.
        lines = render_period(
            analyse(a_period(spend=44_000.0), chase_agreement(), POLICY)
        )
        assert any("of spend" in line for line in lines)

    def test_the_chase_rate_is_stated(self):
        # The collection figure says "at a 90% collection rate" and the
        # chase figure said nothing, so the reader had to guess what it
        # was a share of.
        lines = render_period(
            analyse(a_period(spend=44_000.0), chase_agreement(), POLICY)
        )
        assert any("80% chase rate" in line for line in lines)

    def test_a_chase_that_costs_more_than_it_earns_says_so(self):
        agreement = an_agreement(
            bands=(
                Band(threshold=80_000.0, rate=0.02, name="standard"),
                Band(threshold=100_000.0, rate=0.05, name="preferred"),
            )
        )
        lines = render_period(analyse(a_period(spend=94_000.0), agreement, POLICY))
        assert any("costs more" in line for line in lines)

    def test_no_higher_tier_means_nothing_to_chase(self):
        agreement = an_agreement(
            bands=(
                Band(threshold=100_000.0, rate=0.02, name="silver"),
                Band(threshold=250_000.0, rate=0.035, name="gold"),
            )
        )
        lines = render_period(analyse(a_period(spend=260_000.0), agreement, POLICY))
        assert any("no higher tier" in line for line in lines)


class TestTheAction:
    """What the reader is told to do."""

    def test_a_claim_tells_the_reader_to_claim_it(self):
        lines = render_period(analyse(a_period(), an_agreement(), POLICY))
        assert any("so claim" in line for line in lines)

    def test_a_small_claim_is_not_told_to_be_claimed_on_its_own(self):
        lines = render_period(
            analyse(a_period(spend=6_400.0), small_agreement(), POLICY)
        )
        joined = "\n".join(lines)
        assert "not worth claiming on its own" in joined

    def test_a_small_claim_is_still_said_to_be_owed(self):
        # The money is owed, and it is too small to chase on its own.
        # Reporting it as though there is nothing to do would lose it.
        lines = render_period(
            analyse(a_period(spend=6_400.0), small_agreement(), POLICY)
        )
        joined = "\n".join(lines)
        assert "it earned" in joined
        assert "64.00" in joined

    def test_a_lapsed_rebate_asks_for_a_renegotiation(self):
        lines = render_period(
            analyse(a_period(days_to_claim=-23), an_agreement(), POLICY)
        )
        assert any("ask" in line and "steelworks" in line for line in lines)

    def test_a_chase_tells_the_reader_to_spend_more(self):
        lines = render_period(
            analyse(a_period(spend=44_000.0), chase_agreement(), POLICY)
        )
        assert any("so spend" in line for line in lines)


class TestTheBook:
    """The whole book."""

    def test_the_period_count_is_shown(self):
        b = book(((a_period(), an_agreement()),), POLICY)
        assert "1 periods" in render_book(b)

    def test_the_earned_total_is_shown(self):
        b = book(((a_period(), an_agreement()),), POLICY)
        assert "9,100.00 of rebates earned in all" in render_book(b)

    def test_the_recoverable_total_is_shown(self):
        b = book(((a_period(), an_agreement()),), POLICY)
        assert "8,190.00 can still be claimed" in render_book(b)

    def test_the_summary_says_what_the_worth_claiming_total_is(self):
        # The headline and the list underneath it have to be the same
        # number. The list is a list of the claims worth making, so a
        # headline that introduces it must quote the list's sum.
        b = book(((a_period(), an_agreement()),), POLICY)
        joined = render_book(b)
        assert "8,190.00 of that is worth claiming" in joined
        assert "8,190.00 would be claimed by:" in joined

    def test_the_summary_separates_the_money_lost_from_the_money_uncollected(self):
        # The collection rate takes money off every open claim too,
        # but that money is not lost to a deadline.
        open_period = a_period()
        lapsed = a_period(label="Q4", spend=215_000.0, days_to_claim=-23)
        agreement = an_agreement(
            bands=(Band(threshold=200_000.0, rate=0.04, name="partner"),)
        )
        b = book(((open_period, agreement), (lapsed, agreement)), POLICY)
        joined = render_book(b)
        assert "8,600.00 was earned and then lost to a closed window" in joined
        assert "will not be collected" in joined

    def test_the_two_loss_lines_in_the_summary_do_not_overlap(self):
        # "of the rest will not be collected" reads as a separate
        # bucket, so the reader adds the two lines. If the lapsed
        # money is inside the uncollected money, the loss is counted
        # twice.
        open_period = a_period()
        lapsed = a_period(label="Q4", spend=215_000.0, days_to_claim=-23)
        agreement = an_agreement(
            bands=(Band(threshold=200_000.0, rate=0.04, name="partner"),)
        )
        b = book(((open_period, agreement), (lapsed, agreement)), POLICY)
        joined = render_book(b)
        assert "1,040.00 of the rest will not be collected" in joined

    def test_the_worth_claiming_list_adds_up_to_its_headline(self):
        b = book(
            (
                (a_period(), an_agreement()),
                (a_period(label="Q2", spend=6_400.0), small_agreement()),
            ),
            POLICY,
        )
        joined = render_book(b)
        assert "8,190.00 of that is worth claiming" in joined
        assert "8,190.00 would be claimed by:" in joined

    def test_the_small_claim_is_not_in_the_list_of_claims_worth_making(self):
        b = book(
            (
                (a_period(), an_agreement()),
                (a_period(label="Q2", spend=6_400.0), small_agreement()),
            ),
            POLICY,
        )
        joined = render_book(b)
        listed = joined.split("would be claimed by:")[1].split("EVERY PERIOD")[0]
        assert "stationers" not in listed

    def test_the_every_period_list_names_every_period(self):
        b = book(
            (
                (a_period(), an_agreement()),
                (a_period(label="Q2", spend=6_400.0), small_agreement()),
            ),
            POLICY,
        )
        joined = render_book(b)
        assert "steelworks - Q1" in joined
        assert "stationers - Q2" in joined

    def test_the_every_period_list_shows_the_figures_it_summarises(self):
        b = book(((a_period(), an_agreement()),), POLICY)
        joined = render_book(b)
        assert "spent 260,000.00" in joined
        assert "earned 9,100.00" in joined

    def test_the_verdicts_are_explained(self):
        b = book(((a_period(), an_agreement()),), POLICY)
        joined = render_book(b)
        assert "WHAT THE VERDICTS MEAN" in joined
        for verdict in Verdict:
            assert verdict.value in joined

    def test_an_empty_book_says_so(self):
        b = book((), POLICY)
        assert "no periods" in render_book(b)

    def test_the_report_contains_every_period_in_full(self):
        b = book(((a_period(), an_agreement()),), POLICY)
        joined = render_report(b)
        assert "THE SPEND" in joined
        assert "THE TIER" in joined
        assert "WHAT IT CAN STILL CLAIM" in joined
        assert "IS IT WORTH SPENDING MORE" in joined
        assert "WHAT TO DO" in joined


class TestTheMoney:
    """The money formatting."""

    def test_money_has_thousands_separators(self):
        from rbt.report import money

        assert money(1234567.891) == "1,234,567.89"

    def test_money_is_always_two_decimal_places(self):
        from rbt.report import money

        assert money(1000.0) == "1,000.00"
        assert money(1000.5) == "1,000.50"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__]))
