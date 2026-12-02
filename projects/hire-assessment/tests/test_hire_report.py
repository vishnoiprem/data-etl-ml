"""The reports: what the hiring manager reads, and what it has to say."""

from __future__ import annotations

from decimal import Decimal

from hire_assessment import (
    Candidate,
    Evidence,
    EvidenceKind,
    JudgementCall,
    RoleProfile,
    assess,
)
from hire_assessment.report import (
    WIDTH,
    render_evidence,
    render_gaps,
    render_plan,
    render_reasons,
    render_role,
    render_summary,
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


class TestTheSummary:
    def test_the_name_and_the_role_are_both_on_it(self):
        out = render_summary(assess(candidate(), ROLE))
        assert "Priya Raghunathan" in out
        assert "VP OF AI" in out

    def test_the_verdict_is_in_the_summary(self):
        out = render_summary(assess(candidate(), ROLE))
        assert "Ready" in out

    def test_every_bar_is_listed(self):
        out = render_summary(assess(candidate(), ROLE))
        for name in ("money moved", "value created", "people reached", "team led"):
            assert name in out

    def test_a_missed_bar_is_marked_as_missed(self):
        out = render_summary(
            assess(candidate(evidence=[evidence(team_size=2), evidence(title="another", team_size=2)]), ROLE)
        )
        assert "MISS" in out

    def test_the_bars_cleared_count_is_shown(self):
        out = render_summary(assess(candidate(), ROLE))
        assert "6 of 6" in out

    def test_the_judgement_score_is_shown(self):
        out = render_summary(assess(candidate(), ROLE))
        assert "100/100" in out

    def test_the_money_has_no_space_after_the_dollar_sign(self):
        # "$   93,000,000" is a formatting bug, and a reader sees it.
        out = render_summary(assess(candidate(), ROLE))
        for line in out.splitlines():
            if "$" in line:
                assert "$ " not in line, f"space after the dollar: {line!r}"

    def test_the_money_is_written_with_commas(self):
        # Two pieces of evidence worth $21,000,000 each.
        out = render_summary(assess(candidate(), ROLE))
        assert "$42,000,000" in out

    def test_the_bars_table_is_not_truncated(self):
        # A report that cuts "cleared with room to spare" down to
        # "cleared with ro…" is not a report.
        out = render_summary(assess(candidate(), ROLE))
        assert "…" not in out

    def test_the_lines_fit_the_page(self):
        out = render_summary(assess(candidate(), ROLE))
        for line in out.splitlines():
            assert len(line) <= WIDTH, f"line is {len(line)} wide: {line!r}"


class TestTheEvidence:
    def test_each_thing_is_on_its_own_line(self):
        out = render_evidence(candidate())
        assert out.count("- built") == 2

    def test_the_role_and_the_years_are_shown(self):
        out = render_evidence(candidate())
        assert "Head of AI" in out
        assert "9 years in AI" in out

    def test_a_thing_that_was_not_shipped_says_so(self):
        out = render_evidence(candidate(evidence=[evidence(shipped=False)]))
        assert "not shipped" in out


class TestTheGaps:
    def test_a_candidate_with_no_gaps_is_told_so(self):
        out = render_gaps(assess(candidate(), ROLE))
        assert "Nothing" in out

    def test_a_missed_bar_is_named_in_the_gaps(self):
        a = assess(candidate(evidence=[evidence(team_size=2), evidence(title="another", team_size=2)]), ROLE)
        out = render_gaps(a)
        assert "team led" in out

    def test_the_gaps_say_whether_the_gap_can_close(self):
        a = assess(candidate(evidence=[evidence(team_size=2), evidence(title="another", team_size=2)]), ROLE)
        out = render_gaps(a)
        assert "CAN IT CLOSE?" in out

    def test_a_candidate_with_no_gaps_is_not_asked_about_closing_them(self):
        # There is nothing to close. Asking would imply there is.
        out = render_gaps(assess(candidate(), ROLE))
        assert "CAN IT CLOSE?" not in out

    def test_a_gap_that_can_close_says_so(self):
        # Six million against a bar of ten million is one step away.
        a = assess(
            candidate(
                evidence=[
                    evidence(budget_owned=Decimal("6000000")),
                    evidence(
                        title="another",
                        budget_owned=Decimal("0"),
                        revenue_uplift=Decimal("0"),
                        cost_removed=Decimal("0"),
                    ),
                ]
            ),
            ROLE,
        )
        assert a.could_close
        out = render_gaps(a)
        assert "closes with the right remit" in out

    def test_a_gap_that_cannot_close_says_so(self):
        # A hundred thousand against ten million is not one step.
        a = assess(
            candidate(
                evidence=[
                    evidence(budget_owned=Decimal("100000")),
                    evidence(
                        title="another",
                        budget_owned=Decimal("0"),
                        revenue_uplift=Decimal("0"),
                        cost_removed=Decimal("0"),
                    ),
                ]
            ),
            ROLE,
        )
        assert not a.could_close
        out = render_gaps(a)
        assert "much smaller scale" in out

    def test_a_gap_that_cannot_close_is_not_described_as_closing(self):
        a = assess(
            candidate(
                evidence=[
                    evidence(budget_owned=Decimal("100000")),
                    evidence(
                        title="another",
                        budget_owned=Decimal("0"),
                        revenue_uplift=Decimal("0"),
                        cost_removed=Decimal("0"),
                    ),
                ]
            ),
            ROLE,
        )
        out = render_gaps(a)
        assert "closes with the right remit" not in out


class TestThePlan:
    def test_a_ready_candidate_gets_a_plan_for_the_job(self):
        out = render_plan(assess(candidate(), ROLE))
        assert "THE FIRST NINETY DAYS" in out

    def test_a_candidate_who_is_not_ready_is_told_it_is_not_a_plan(self):
        a = assess(candidate(evidence=[evidence(team_size=2), evidence(title="another", team_size=2)]), ROLE)
        out = render_plan(a)
        assert "WHAT WOULD HAVE TO HAPPEN FIRST" in out
        assert "This is not a plan for the job" in out

    def test_a_not_ready_candidate_is_not_offered_the_normal_heading(self):
        a = assess(candidate(evidence=[evidence(team_size=2), evidence(title="another", team_size=2)]), ROLE)
        assert "THE FIRST NINETY DAYS" not in render_plan(a)

    def test_the_three_phases_are_all_there(self):
        out = render_plan(assess(candidate(), ROLE))
        assert "Days 1-30" in out
        assert "Days 31-60" in out
        assert "Days 61-90" in out

    def test_each_phase_appears_exactly_once(self):
        # The plan used to repeat "Days 1-30" three times.
        out = render_plan(assess(candidate(), ROLE))
        assert out.count("Days 1-30") == 1
        assert out.count("Days 31-60") == 1
        assert out.count("Days 61-90") == 1


class TestTheReasons:
    def test_the_bystander_is_told_what_was_not_counted(self):
        c = candidate(
            evidence=[
                evidence(kind=EvidenceKind.USED, title="the pricing platform"),
                evidence(title="their own thing"),
            ]
        )
        out = render_reasons(assess(c, ROLE))
        assert "the pricing platform" in out
        assert "not counted as their own work" in out

    def test_thin_judgement_is_said_out_loud(self):
        c = candidate(judgement_calls=[], owned_a_mistake=False, has_fired=False)
        out = render_reasons(assess(c, ROLE))
        assert "judgement under pressure" in out

    def test_a_missed_bar_is_explained(self):
        a = assess(candidate(evidence=[evidence(team_size=2), evidence(title="another", team_size=2)]), ROLE)
        out = render_reasons(a)
        assert "falls short" in out


class TestTheRole:
    def test_every_bar_of_the_role_is_listed(self):
        out = render_role(ROLE)
        for name in ("money moved", "value created", "people reached", "team led"):
            assert name in out

    def test_the_bars_are_the_numbers_they_are(self):
        out = render_role(ROLE)
        assert "$10,000,000" in out
        assert "1,000 real users" in out
