"""The engine: judging a candidate, and what it is costing to be wrong."""

from __future__ import annotations

from decimal import Decimal

from hire_assessment import (
    Candidate,
    Evidence,
    EvidenceKind,
    JudgementCall,
    RoleProfile,
    assess,
    first_ninety_days,
)

ROLE = RoleProfile(
    title="VP of AI",
    budget_required=Decimal("10000000"),
    value_required=Decimal("5000000"),
    users_required=1000,
    team_required=10,
    shipped_required=2,
    months_live_required=6,
)


def evidence(**kwargs) -> Evidence:
    """A piece of evidence, with the defaults the tests do not vary."""
    defaults = {
        "title": "the model",
        "kind": EvidenceKind.BUILT,
        "revenue_uplift": Decimal("20000000"),
        "cost_removed": Decimal("1000000"),
        "budget_owned": Decimal("15000000"),
        "users": 50000,
        "shipped": True,
        "months_live": 18,
        "team_size": 12,
    }
    defaults.update(kwargs)
    return Evidence(**defaults)


def candidate(**kwargs) -> Candidate:
    """A candidate, with the defaults the tests do not vary.

    Two pieces of evidence, because the bar is two things shipped. A
    candidate with one thing has not cleared the bar, and the default
    has to clear everything for the tests that vary one bar to mean
    what they say.
    """
    defaults = {
        "name": "Priya Raghunathan",
        "current_role": "Head of AI",
        "years_in_ai": 9,
        "evidence": [evidence(), evidence(title="the second thing")],
        "judgement_calls": [JudgementCall("shipped it", "it worked")],
        "owned_a_mistake": True,
        "has_fired": True,
    }
    defaults.update(kwargs)
    return Candidate(**defaults)


def bar(a, name: str):
    """One bar of an assessment."""
    for b in a.bars:
        if b.name == name:
            return b
    raise AssertionError(f"there is no bar called {name}")


class TestTheBars:
    def test_a_candidate_who_clears_everything_is_ready(self):
        a = assess(candidate(), ROLE)
        assert len(a.missed) == 0
        assert a.verdict in ("ready", "strong hire")

    def test_each_bar_is_judged_on_its_own(self):
        # The money is fine and the team is not. Only one bar fails.
        a = assess(candidate(evidence=[evidence(team_size=2), evidence(title="another", team_size=2)]), ROLE)
        assert len(a.missed) == 1
        assert bar(a, "team led").is_short
        assert not bar(a, "money moved").is_short

    def test_the_money_bar_is_the_budget_trusted(self):
        a = assess(candidate(), ROLE)
        assert bar(a, "money moved").met

    def test_the_value_bar_is_value_created(self):
        a = assess(candidate(), ROLE)
        assert bar(a, "value created").met

    def test_spend_is_not_value(self):
        # A candidate who spent a lot has not created any value. The
        # two are different questions and the bar only asks one.
        a = assess(
            candidate(
                evidence=[
                    evidence(
                        revenue_uplift=Decimal("0"),
                        cost_removed=Decimal("0"),
                        budget_owned=Decimal("50000000"),
                    )
                ]
            ),
            ROLE,
        )
        assert bar(a, "money moved").met
        assert bar(a, "value created").is_short

    def test_a_candidate_with_no_evidence_clears_nothing(self):
        a = assess(candidate(evidence=[]), ROLE)
        assert len(a.missed) == 6

    def test_the_weakest_bar_is_the_one_that_fell_furthest_short(self):
        # Two bars missed. The money is further short than the team.
        a = assess(
            candidate(
                evidence=[
                    evidence(
                        budget_owned=Decimal("100000"),
                        team_size=6,
                    ),
                    evidence(title="another", budget_owned=Decimal("0")),
                ]
            ),
            ROLE,
        )
        assert bar(a, "money moved").multiple < bar(a, "team led").multiple
        assert a.weakest.name == "money moved"


class TestWhatIsTheirs:
    def test_something_they_merely_used_is_not_their_value(self):
        c = candidate(
            evidence=[
                evidence(kind=EvidenceKind.USED, revenue_uplift=Decimal("50000000")),
                evidence(title="small own thing", revenue_uplift=Decimal("100000")),
            ]
        )
        a = assess(c, ROLE)
        assert bar(a, "value created").is_short

    def test_something_they_merely_used_is_not_their_reach(self):
        c = candidate(
            evidence=[
                evidence(kind=EvidenceKind.USED, users=900000),
                evidence(title="small own thing", users=500),
            ]
        )
        a = assess(c, ROLE)
        assert bar(a, "people reached").is_short

    def test_something_they_merely_used_is_not_a_thing_they_shipped(self):
        c = candidate(
            evidence=[
                evidence(kind=EvidenceKind.USED, shipped=True),
                evidence(title="small own thing", shipped=False),
            ]
        )
        a = assess(c, ROLE)
        assert bar(a, "things shipped").is_short

    def test_the_bystander_is_told_what_was_not_counted(self):
        c = candidate(
            evidence=[
                evidence(kind=EvidenceKind.USED, title="the pricing platform"),
                evidence(title="their own thing"),
            ]
        )
        a = assess(c, ROLE)
        assert any("the pricing platform" in r for r in a.reasons)


class TestTheNumbers:
    def test_two_budgets_are_not_one_big_budget(self):
        # Two chances to be trusted with fifteen million is not thirty
        # million of trust. The question the bar asks is "how much were
        # you trusted with at once", and the answer is fifteen million.
        c = candidate(
            evidence=[
                evidence(budget_owned=Decimal("15000000")),
                evidence(title="the second thing", budget_owned=Decimal("15000000")),
            ]
        )
        assert c.total_budget == Decimal("15000000")

    def test_the_budget_bar_sees_the_largest_budget_not_the_sum(self):
        c = candidate(
            evidence=[
                evidence(budget_owned=Decimal("15000000")),
                evidence(title="the second thing", budget_owned=Decimal("15000000")),
            ]
        )
        a = assess(c, ROLE)
        assert bar(a, "money moved").actual == "$15,000,000"

    def test_a_product_they_used_is_not_a_thing_they_shipped(self):
        # The count of things shipped has to come from their own work.
        c = candidate(
            evidence=[
                evidence(kind=EvidenceKind.USED, shipped=True),
                evidence(title="their own thing", shipped=True),
            ]
        )
        assert c.shipped_count == 1

    def test_the_value_is_the_value_they_created_not_the_value_they_spent(self):
        # A hundred million of budget and no value is not a hundred
        # million of value. The two are different questions.
        e = evidence(
            revenue_uplift=Decimal("0"),
            cost_removed=Decimal("0"),
            budget_owned=Decimal("100000000"),
        )
        assert e.value == Decimal("0")


class TestTheVerdict:
    def test_one_missed_bar_is_not_ready(self):
        a = assess(candidate(evidence=[evidence(team_size=2), evidence(title="another", team_size=2)]), ROLE)
        assert a.verdict == "not ready"

    def test_the_average_does_not_decide_the_verdict(self):
        # Everything is well clear except the money, which is well
        # short. The average is good and the verdict must not be.
        a = assess(
            candidate(
                evidence=[
                    evidence(
                        budget_owned=Decimal("100000"),
                        revenue_uplift=Decimal("50000000"),
                        cost_removed=Decimal("5000000"),
                        users=900000,
                        team_size=40,
                        months_live=40,
                    ),
                    evidence(title="another", budget_owned=Decimal("0")),
                ]
            ),
            ROLE,
        )
        assert len(a.missed) == 1
        assert a.verdict == "not ready"

    def test_a_candidate_clearing_everything_well_is_a_strong_hire(self):
        # Three things shipped against a bar of two is 1.5 times the
        # bar, which is what the count bars ask for. Two against two is
        # exactly the job and no margin, so this fixture has to ship a
        # third thing to be a strong hire at all.
        #
        # The money bar needs 2.5 times the budget and the team bar
        # needs 1.5 times the headcount, so the default fixture is not
        # enough on either of those either.
        a = assess(
            candidate(
                evidence=[
                    evidence(budget_owned=Decimal("30000000"), team_size=16),
                    evidence(title="the second thing"),
                    evidence(title="the third thing"),
                ]
            ),
            ROLE,
        )
        assert a.verdict == "strong hire"

    def test_a_candidate_clearing_everything_only_narrowly_is_ready(self):
        # Clears everything, but by a thin margin on the count bars.
        a = assess(
            candidate(
                evidence=[
                    evidence(
                        budget_owned=Decimal("11000000"),
                        revenue_uplift=Decimal("5500000"),
                        cost_removed=Decimal("0"),
                        users=1100,
                        team_size=11,
                        months_live=7,
                    ),
                    evidence(
                        title="second thing",
                        budget_owned=Decimal("0"),
                        revenue_uplift=Decimal("0"),
                        cost_removed=Decimal("0"),
                        users=0,
                        team_size=0,
                        months_live=0,
                    ),
                ]
            ),
            ROLE,
        )
        assert len(a.missed) == 0
        assert a.verdict == "ready"

    def test_a_count_bar_is_not_held_to_the_money_margin(self):
        # Shipping three things when two are needed is not a thin
        # margin. Treating it as one would call a good candidate
        # merely ready.
        a = assess(
            candidate(
                evidence=[
                    evidence(
                        budget_owned=Decimal("30000000"),
                        revenue_uplift=Decimal("30000000"),
                        cost_removed=Decimal("0"),
                        users=100000,
                        team_size=20,
                        months_live=24,
                    ),
                    evidence(
                        title="second",
                        budget_owned=Decimal("0"),
                        revenue_uplift=Decimal("0"),
                        cost_removed=Decimal("0"),
                        users=0,
                        team_size=0,
                        months_live=0,
                    ),
                    evidence(
                        title="third",
                        budget_owned=Decimal("0"),
                        revenue_uplift=Decimal("0"),
                        cost_removed=Decimal("0"),
                        users=0,
                        team_size=0,
                        months_live=0,
                    ),
                ]
            ),
            ROLE,
        )
        assert bar(a, "things shipped").is_clear
        assert a.verdict == "strong hire"


class TestJudgement:
    def test_no_judgement_calls_scores_nothing(self):
        c = candidate(judgement_calls=[], owned_a_mistake=False, has_fired=False)
        assert c.judgement_score == 0.0

    def test_owning_a_mistake_counts(self):
        c = candidate(judgement_calls=[], owned_a_mistake=True, has_fired=False)
        assert c.judgement_score == 30.0

    def test_having_had_something_fail_counts(self):
        c = candidate(judgement_calls=[], owned_a_mistake=False, has_fired=True)
        assert c.judgement_score == 30.0

    def test_the_full_set_scores_the_top(self):
        assert candidate().judgement_score == 100.0

    def test_thin_judgement_is_said_out_loud(self):
        c = candidate(judgement_calls=[], owned_a_mistake=False, has_fired=False)
        a = assess(c, ROLE)
        assert any("judgement under pressure" in r for r in a.reasons)

    def test_tested_judgement_is_said_out_loud(self):
        a = assess(candidate(), ROLE)
        assert any("judgement under pressure has been tested" in r for r in a.reasons)


class TestCanTheGapClose:
    def test_a_gap_with_no_prior_scale_cannot_close(self):
        # Four people is not nine people. No good six months turns
        # one into the other.
        a = assess(
            candidate(evidence=[evidence(team_size=4, budget_owned=Decimal("100000")), evidence(title="another", team_size=4, budget_owned=Decimal("0"))]),
            ROLE,
        )
        assert not a.could_close

    def test_a_gap_with_prior_scale_at_the_bar_can_close(self):
        # Nine people against a bar of ten is one step away.
        a = assess(
            candidate(
                evidence=[
                    evidence(
                        team_size=9,
                        budget_owned=Decimal("6000000"),
                        revenue_uplift=Decimal("3000000"),
                        cost_removed=Decimal("0"),
                        users=600,
                    ),
                    evidence(title="another", budget_owned=Decimal("0")),
                ]
            ),
            ROLE,
        )
        assert a.could_close

    def test_the_gap_is_not_closeable_because_of_somebody_elses_work(self):
        # A candidate who led nobody personally has not led a team at
        # any scale, whatever the team they sat in did.
        a = assess(
            candidate(
                evidence=[
                    evidence(kind=EvidenceKind.USED, team_size=200),
                ]
            ),
            ROLE,
        )
        assert not a.could_close

    def test_a_gap_does_not_close_from_any_old_scale_at_all(self):
        # A hundred thousand of budget against a ten million bar is
        # not "a smaller version of the same job". It is a different
        # job, and no good first six months turns one into the other.
        a = assess(
            candidate(
                evidence=[
                    evidence(budget_owned=Decimal("100000")),
                    evidence(title="another", budget_owned=Decimal("0")),
                ]
            ),
            ROLE,
        )
        assert not a.could_close

    def test_a_gap_does_not_close_on_a_thing_they_never_shipped(self):
        # The candidate has never shipped anything of their own, so
        # the "things shipped" job has not been done at any scale.
        a = assess(
            candidate(
                evidence=[
                    evidence(shipped=False),
                ]
            ),
            ROLE,
        )
        assert not a.could_close


class TestTheFirstNinetyDays:
    def test_the_plan_has_three_phases(self):
        plan = first_ninety_days(candidate(), ROLE)
        assert len(plan) == 3
        assert plan[0][0] == "Days 1-30"
        assert plan[1][0] == "Days 31-60"
        assert plan[2][0] == "Days 61-90"

    def test_the_plan_is_built_from_the_gaps(self):
        # The money is missing, so the money is in the first phase.
        plan = first_ninety_days(
            candidate(
                evidence=[
                    evidence(team_size=2, budget_owned=Decimal("100000")),
                    evidence(title="another", team_size=2, budget_owned=Decimal("0")),
                ]
            ),
            ROLE,
        )
        assert "budget" in plan[0][1]

    def test_the_phases_are_not_all_the_same(self):
        plan = first_ninety_days(
            candidate(
                evidence=[
                    evidence(team_size=2, budget_owned=Decimal("100000")),
                    evidence(title="another", team_size=2, budget_owned=Decimal("0")),
                ]
            ),
            ROLE,
        )
        assert plan[0][1] != plan[1][1]
        assert plan[1][1] != plan[2][1]

    def test_a_candidate_with_no_gaps_gets_the_full_plan(self):
        plan = first_ninety_days(candidate(), ROLE)
        assert "read the systems" in plan[0][1]

    def test_no_gap_is_dropped_from_the_plan(self):
        # A candidate who is short on everything has six gaps, and the
        # plan has to cover all of them. A phase used to keep only its
        # first item, which quietly threw away the value gap and the
        # team gap.
        a = assess(
            candidate(
                evidence=[
                    evidence(
                        budget_owned=Decimal("0"),
                        revenue_uplift=Decimal("0"),
                        cost_removed=Decimal("0"),
                        users=0,
                        team_size=0,
                        shipped=False,
                        months_live=0,
                    )
                ]
            ),
            ROLE,
        )
        assert len(a.missed) == 6
        plan = " ".join(text for _, text in first_ninety_days(candidate(
            evidence=[
                evidence(
                    budget_owned=Decimal("0"),
                    revenue_uplift=Decimal("0"),
                    cost_removed=Decimal("0"),
                    users=0,
                    team_size=0,
                    shipped=False,
                    months_live=0,
                )
            ]
        ), ROLE))
        # The budget, the value, the team, the shipping, the time and
        # the reach. Six gaps, six things in the plan.
        assert "budget and the mandate" in plan
        assert "find the two places where the money is" in plan
        assert "meet every person who would report" in plan
        assert "in front of real users" in plan
        assert "leave the current thing running" in plan
        assert "users who are not being served" in plan

    def test_a_gap_whose_phase_is_full_still_appears(self):
        # Two gaps land in the first phase. Both have to be in it.
        plan = first_ninety_days(
            candidate(
                evidence=[
                    evidence(
                        budget_owned=Decimal("0"),
                        revenue_uplift=Decimal("0"),
                        cost_removed=Decimal("0"),
                        users=50000,
                        team_size=12,
                        shipped=True,
                        months_live=18,
                    ),
                    evidence(
                        title="another",
                        budget_owned=Decimal("0"),
                        revenue_uplift=Decimal("0"),
                        cost_removed=Decimal("0"),
                        users=50000,
                        team_size=12,
                        shipped=True,
                        months_live=18,
                    ),
                ]
            ),
            ROLE,
        )
        assert "budget and the mandate" in plan[0][1]
        assert "find the two places where the money is" in plan[0][1]

    def test_the_items_in_a_phase_are_separate_sentences(self):
        # Each item in a phase is a whole sentence with commas already
        # inside it. Running them together with commas makes one long
        # run-on sentence that a reader has to unpick.
        plan = first_ninety_days(
            candidate(
                evidence=[
                    evidence(
                        budget_owned=Decimal("0"),
                        revenue_uplift=Decimal("0"),
                        cost_removed=Decimal("0"),
                        users=50000,
                        team_size=12,
                        shipped=True,
                        months_live=18,
                    ),
                    evidence(
                        title="another",
                        budget_owned=Decimal("0"),
                        revenue_uplift=Decimal("0"),
                        cost_removed=Decimal("0"),
                        users=50000,
                        team_size=12,
                        shipped=True,
                        months_live=18,
                    ),
                ]
            ),
            ROLE,
        )
        first = plan[0][1]
        assert first.count(";") == 1
        assert "; " in first


class TestTheBook:
    def test_the_strongest_is_the_bar_cleared_by_the_most(self):
        a = assess(candidate(), ROLE)
        assert "times the bar" in a.strongest

    def test_the_strongest_says_how_many_times_over(self):
        a = assess(candidate(), ROLE)
        assert any(ch.isdigit() for ch in a.strongest)

    def test_clearance_is_the_share_of_bars_cleared(self):
        a = assess(candidate(evidence=[evidence(team_size=2), evidence(title="another", team_size=2)]), ROLE)
        assert a.clearance == 5 / 6
