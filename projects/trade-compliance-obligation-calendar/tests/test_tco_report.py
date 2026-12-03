"""The report: what the reader sees."""

from __future__ import annotations

from datetime import date

from tco.engine import assess
from tco.model import (
    Consequence,
    Frequency,
    Obligation,
    ObligationKind,
    Policy,
    Resolution,
    Severity,
    Status,
)
from tco.report import render_book, render_obligations, render_obligation, render_report

AS_AT = date(2026, 3, 31)


def make_policy(**kwargs) -> Policy:
    """The policy under test."""
    return Policy(as_at=AS_AT, **kwargs)


def make_obligation(**kwargs) -> Obligation:
    """One obligation."""
    return Obligation(
        reference=kwargs.pop("reference", "OBL-001"),
        kind=kwargs.pop("kind", ObligationKind.DEFERRED_DUTY),
        due_on=kwargs.pop("due_on", date(2026, 3, 10)),
        frequency=kwargs.pop("frequency", Frequency.MONTHLY),
        consequence=kwargs.pop("consequence", Consequence.AUTOMATIC_DUTY),
        amount_at_risk=kwargs.pop("amount_at_risk", 20_000.0),
        daily_cost=kwargs.pop("daily_cost", 100.0),
        status=kwargs.pop("status", Status.OPEN),
        completed_on=kwargs.pop("completed_on", None),
        note=kwargs.pop("note", ""),
    )


def build_book() -> tuple[Obligation, ...]:
    """A calendar with one of every case."""
    return (
        make_obligation(reference="OBL-001"),
        make_obligation(
            reference="OBL-002",
            due_on=date(2026, 3, 1),
            amount_at_risk=60_000.0,
            daily_cost=120.0,
        ),
        make_obligation(
            reference="OBL-003",
            due_on=date(2026, 6, 30),
            amount_at_risk=90_000.0,
            consequence=Consequence.LOSS_OF_ADMISSION,
        ),
        make_obligation(
            reference="OBL-004",
            due_on=date(2026, 3, 31),
            kind=ObligationKind.DRAWBACK_CLAIM,
            consequence=Consequence.LOSS_OF_CLAIM,
            amount_at_risk=18_750.0,
        ),
        make_obligation(
            reference="OBL-005",
            due_on=date(2026, 3, 10),
            status=Status.MET,
            completed_on=date(2026, 3, 25),
        ),
        make_obligation(
            reference="OBL-006",
            due_on=date(2026, 1, 1),
            status=Status.NOT_APPLICABLE,
        ),
        make_obligation(
            reference="OBL-007",
            due_on=date(2026, 3, 20),
            consequence=Consequence.DEMAND_FOR_SECURITY,
            amount_at_risk=35_000.0,
            daily_cost=75.0,
        ),
    )


def section(text: str, heading: str, until: str) -> str:
    """One section of the report, from its heading to the next one."""
    start = text.index(heading)
    end = text.index(until, start)
    return text[start:end]


class TestTheHeadline:
    """The book at the top of the page."""

    def test_it_counts_the_obligations(self) -> None:
        text = render_book(assess(build_book(), make_policy()), make_policy())
        assert "7 obligations on the book" in text

    def test_it_counts_the_met_and_the_not_applicable(self) -> None:
        text = render_book(assess(build_book(), make_policy()), make_policy())
        assert "1 of them have been met" in text
        assert "1 of them do not apply" in text

    def test_it_counts_the_overdue_and_the_due_soon(self) -> None:
        text = render_book(assess(build_book(), make_policy()), make_policy())
        assert "3 of them are overdue" in text
        assert "1 of them fall due within 14 days" in text

    def test_it_says_the_worst_of_the_overdue_ones(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        worst = min(
            (a for a in assessments if a.overdue), key=lambda a: a.risk_amount
        )
        assert "the worst of the overdue ones is" in text
        assert worst.severity.value in text

    def test_it_says_what_is_at_stake_on_the_overdue_ones(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        expected = sum(a.risk_amount for a in assessments if a.overdue)
        assert f"{expected:,.2f} is at stake on the overdue ones" in text

    def test_it_reports_the_scheduled_value_separately(self) -> None:
        # The value that is coming is not money that has been lost.
        # Reporting one figure for both put the whole future book on
        # the headline.
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        scheduled = sum(
            a.obligation.amount_at_risk
            for a in assessments
            if a.obligation.status is Status.OPEN and not a.overdue
        )
        assert f"{scheduled:,.2f} is scheduled to fall due" in text

    def test_it_says_the_cost_of_the_delay(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        expected = sum(a.cost_so_far for a in assessments)
        assert f"{expected:,.2f} of cost has run up" in text

    def test_it_says_what_it_costs_to_put_the_overdue_ones_right(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        expected = sum(a.remedy_cost for a in assessments)
        assert f"{expected:,.2f} is what it costs to put the 3 overdue ones right" in text


class TestTheOverdueList:
    """The obligations that have been missed."""

    def test_it_lists_the_overdue_ones(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = section(
            render_book(assessments, make_policy()), "WHAT IS OVERDUE", "WHAT FALLS DUE SOON"
        )
        for assessment in assessments:
            if assessment.overdue:
                assert assessment.obligation.reference in text
            else:
                assert assessment.obligation.reference not in text

    def test_the_figure_beside_an_obligation_is_the_money_at_risk(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = section(
            render_book(assessments, make_policy()), "WHAT IS OVERDUE", "WHAT FALLS DUE SOON"
        )
        for assessment in assessments:
            if assessment.overdue:
                assert f"{assessment.risk_amount:,.2f}" in text

    def test_it_says_what_the_figures_are(self) -> None:
        book = build_book()
        text = render_book(assess(book, make_policy()), make_policy())
        assert "the figures are the money at risk on each obligation" in text

    def test_it_says_when_there_is_nothing_overdue(self) -> None:
        book = (make_obligation(reference="OBL-001", due_on=date(2026, 9, 1)),)
        text = render_book(assess(book, make_policy()), make_policy())
        assert "nothing: every obligation on the book is up to date" in text

    def test_it_names_the_resolution(self) -> None:
        book = build_book()
        text = render_book(assess(book, make_policy()), make_policy())
        assert "pay the duty" in text
        assert "provide security" in text


class TestTheDueSoonList:
    """The obligations that are coming round."""

    def test_it_lists_the_ones_that_fall_due_soon(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = section(
            render_book(assessments, make_policy()),
            "WHAT FALLS DUE SOON",
            "WHAT TO DO",
        )
        assert "OBL-004" in text
        assert "OBL-003" not in text

    def test_it_says_when_nothing_falls_due_soon(self) -> None:
        book = (
            make_obligation(reference="OBL-001", due_on=date(2026, 9, 1)),
        )
        text = render_book(assess(book, make_policy()), make_policy())
        assert "nothing falls due in the lead time" in text

    def test_it_says_an_obligation_due_today_is_due_today(self) -> None:
        # "0 days" is a number, not a time. The reader has to act on
        # this one today.
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        soon = section(text, "WHAT FALLS DUE SOON", "WHAT TO DO")
        entry = next(a for a in assessments if a.obligation.reference == "OBL-004")
        assert entry.days_until_due == 0
        assert "today" in soon
        assert "0 days" not in soon

    def test_it_names_the_kind_in_words(self) -> None:
        # The other lists are in words. A list that says
        # "drawback_claim" beside one that says "pay the duty" makes
        # the reader stop and decode.
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        soon = section(text, "WHAT FALLS DUE SOON", "WHAT TO DO")
        assert "drawback claim" in soon
        assert "drawback_claim" not in soon


class TestWhatToDo:
    """The advice."""

    def test_an_overdue_obligation_is_told_what_to_do(self) -> None:
        book = build_book()
        text = render_book(assess(book, make_policy()), make_policy())
        assert "Pay the duty on the deferment account" in text

    def test_it_says_what_the_authority_will_do(self) -> None:
        book = build_book()
        text = render_book(assess(book, make_policy()), make_policy())
        assert "the duty is charged automatically" in text
        assert "security is demanded" in text

    def test_it_says_what_is_at_stake(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        entry = next(a for a in assessments if a.obligation.reference == "OBL-002")
        # The figure in the prose is the money at stake, which is what
        # the list and the headline show. Reporting only the duty here
        # would leave the reader with two different figures for the
        # same thing.
        assert f"What is at stake is {entry.risk_amount:,.2f}" in text
        assert f"{entry.obligation.amount_at_risk:,.2f} of duty plus" in text

    def test_an_obligation_due_today_is_told_it_is_due_today(self) -> None:
        book = build_book()
        text = render_book(assess(book, make_policy()), make_policy())
        assert "falls due today" in text

    def test_a_claim_due_today_is_told_to_file_it(self) -> None:
        book = build_book()
        text = render_book(assess(book, make_policy()), make_policy())
        assert "File the claim, before the window closes" in text

    def test_an_obligation_done_late_is_told_it_was_late(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_book(assessments, make_policy())
        entry = next(a for a in assessments if a.obligation.reference == "OBL-005")
        # The late list, which is a row per obligation.
        late = section(text, "WHAT WAS DONE LATE", "WHAT DOES NOT APPLY")
        assert "OBL-005" in late
        assert f"{entry.days_overdue} days" in late
        assert "2026-03-25" in late
        # And the sentence that says how late it was. That lives with
        # the completed obligations, not in the list.
        done = section(text, "WHAT HAS BEEN DONE", "WHAT WAS DONE LATE")
        assert f"{entry.days_overdue} days late" in done

    def test_an_obligation_done_on_time_is_told_nothing_is_outstanding(self) -> None:
        book = (
            make_obligation(
                reference="OBL-001",
                due_on=date(2026, 3, 10),
                status=Status.MET,
                completed_on=date(2026, 3, 5),
            ),
        )
        text = render_book(assess(book, make_policy()), make_policy())
        # The obligation's own line, not the blanket remark about the
        # book. A completed obligation has to appear in its own right,
        # or the reader cannot tell which one it was.
        assert "The obligation OBL-001 was due on 2026-03-10 and was done on time." in text
        assert "OBL-001" in text

    def test_an_obligation_that_does_not_apply_is_said_so(self) -> None:
        book = (
            make_obligation(
                reference="OBL-001",
                due_on=date(2026, 3, 10),
                status=Status.NOT_APPLICABLE,
            ),
        )
        text = render_book(assess(book, make_policy()), make_policy())
        assert "does not apply to this business" in text

    def test_a_completed_obligation_is_not_told_about_twice(self) -> None:
        # A late completion is a completed obligation. Listing it in
        # both the late section and the done section printed the same
        # sentence twice, which reads as two different obligations.
        book = build_book()
        text = render_book(assess(book, make_policy()), make_policy())
        assert text.count("was done on 2026-03-25") == 1
        # And the late section is a list, not a second telling.
        late = section(text, "WHAT WAS DONE LATE", "WHAT DOES NOT APPLY")
        assert "days late" not in late


class TestWhatIsComing:
    """The obligations that are not due yet."""

    def test_it_lists_the_ones_that_are_not_due_yet(self) -> None:
        book = build_book()
        text = render_book(assess(book, make_policy()), make_policy())
        assert "OBL-003" in text

    def test_it_does_not_list_the_overdue_ones_there(self) -> None:
        book = build_book()
        text = section(
            render_book(assess(book, make_policy()), make_policy()),
            "WHAT IS COMING",
            "WHAT THE RESOLUTIONS MEAN",
        )
        assert "OBL-002" not in text

    def test_it_says_when_there_is_nothing_coming(self) -> None:
        book = (
            make_obligation(
                reference="OBL-001",
                due_on=date(2026, 3, 1),
            ),
        )
        text = render_book(assess(book, make_policy()), make_policy())
        assert "nothing further is scheduled" in text


class TestTheObligationBlock:
    """One obligation's block."""

    def test_it_shows_the_due_date_and_the_status(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        entry = next(a for a in assessments if a.obligation.reference == "OBL-002")
        text = "\n".join(render_obligation(entry, make_policy()))
        assert "due on         2026-03-01" in text
        assert "status         open" in text

    def test_it_shows_the_value_and_what_is_at_stake_separately(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        entry = next(a for a in assessments if a.obligation.reference == "OBL-002")
        text = "\n".join(render_obligation(entry, make_policy()))
        assert f"value          {entry.obligation.amount_at_risk:,.2f}" in text
        assert f"at risk        {entry.risk_amount:,.2f}" in text

    def test_it_says_not_done_for_an_obligation_that_was_not_done(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        entry = next(a for a in assessments if a.obligation.reference == "OBL-002")
        text = "\n".join(render_obligation(entry, make_policy()))
        assert "completed on   not done" in text

    def test_it_shows_the_consequence_in_words(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        entry = next(a for a in assessments if a.obligation.reference == "OBL-007")
        text = "\n".join(render_obligation(entry, make_policy()))
        assert "consequence    security is demanded" in text

    def test_it_does_not_show_a_negative_number_of_days_to_a_date_that_has_passed(self) -> None:
        # "-34 days to due" is arithmetic, not information. The block
        # says how long ago it was due.
        book = build_book()
        assessments = assess(book, make_policy())
        entry = next(a for a in assessments if a.obligation.reference == "OBL-002")
        text = "\n".join(render_obligation(entry, make_policy()))
        assert "-34" not in text
        assert "days to due    30 days ago" in text

    def test_it_shows_the_days_to_due_for_an_obligation_that_is_still_to_do(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        entry = next(a for a in assessments if a.obligation.reference == "OBL-003")
        text = "\n".join(render_obligation(entry, make_policy()))
        assert "days to due    91" in text


class TestTheWholeReport:
    """The whole page."""

    def test_it_has_the_sections(self) -> None:
        text = render_report(assess(build_book(), make_policy()), make_policy())
        for heading in (
            "TRADE COMPLIANCE OBLIGATION CALENDAR",
            "WHAT IS OVERDUE",
            "WHAT FALLS DUE SOON",
            "WHAT TO DO",
            "WHAT WAS DONE LATE",
            "WHAT HAS BEEN DONE",
            "WHAT DOES NOT APPLY",
            "WHAT IS COMING",
            "WHAT THE RESOLUTIONS MEAN",
            "WHAT THE SEVERITIES MEAN",
            "THE OBLIGATIONS",
        ):
            assert heading in text

    def test_it_explains_every_resolution(self) -> None:
        text = render_report(assess(build_book(), make_policy()), make_policy())
        for resolution in Resolution:
            assert resolution.value in text

    def test_it_explains_every_severity(self) -> None:
        text = render_report(assess(build_book(), make_policy()), make_policy())
        for severity in Severity:
            assert severity.value in text
        # The explanation is the point of the section. Asserting only
        # the band name would pass whether the band was explained or
        # not.
        assert "a great deal is at stake" in text
        assert "a meaningful amount is at stake" in text
        assert "worth working towards" in text
        assert "worth knowing, not worth the work" in text
        assert "nothing here is wrong" in text

    def test_every_obligation_has_a_block(self) -> None:
        book = build_book()
        assessments = assess(book, make_policy())
        text = render_obligations(assessments, make_policy())
        for assessment in assessments:
            assert f"  {assessment.obligation.reference}" in text
