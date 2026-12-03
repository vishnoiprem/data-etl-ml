"""What the reader is shown.

The report is the part of the tool a person actually reads, so the
tests here are mostly about what it says. A figure that is right but
never printed is no use to anybody, and a sentence that says the
wrong thing is worse than no sentence at all.
"""

from __future__ import annotations

from datetime import date

import pytest

from dmt.engine import assess
from dmt.model import (
    Charge,
    ChargeKind,
    Container,
    ContainerType,
    Party,
    Policy,
    Tariff,
    TariffBand,
    TariffTable,
)
from dmt.report import render_charge, render_report

AS_AT = date(2026, 3, 31)


def make_policy(**overrides) -> Policy:
    """A policy, with whatever the test needs changed."""
    fields = {
        "as_at": AS_AT,
        "charge_back_days": 30,
        "contest_threshold": 500.0,
        "critical_value": 5_000.0,
        "high_value": 2_000.0,
        "medium_value": 500.0,
        "contest_cost": 150.0,
    }
    fields.update(overrides)
    return Policy(**fields)


def make_container(**overrides) -> Container:
    """A container, with whatever the test needs changed."""
    fields = {
        "reference": "DMTU-0000001",
        "container_type": ContainerType.DRY_40,
        "released_on": date(2026, 3, 10),
        "picked_up_on": date(2026, 3, 15),
        "returned_on": date(2026, 3, 20),
        "liable_party": Party.CONSIGNEE,
        "note": "a note about the container",
    }
    fields.update(overrides)
    return Container(**fields)


def make_tariff(**overrides) -> Tariff:
    """A dry 40 foot demurrage tariff, with whatever the test changes."""
    fields = {
        "kind": ChargeKind.DEMURRAGE,
        "container_type": ContainerType.DRY_40,
        "free_days": 5,
        "bands": (
            TariffBand(from_day=1, per_day=75.0),
            TariffBand(from_day=6, per_day=150.0),
        ),
        "cap": None,
    }
    fields.update(overrides)
    return Tariff(**fields)


def make_tariffs(tariff: Tariff | None = None) -> TariffTable:
    """A table holding one tariff."""
    the_tariff = tariff if tariff is not None else make_tariff()
    return TariffTable(
        tariffs={(the_tariff.kind, the_tariff.container_type): the_tariff}
    )


def make_charge(**overrides) -> Charge:
    """A charge, with whatever the test needs changed."""
    fields = {
        "container": make_container(),
        "kind": ChargeKind.DEMURRAGE,
        "from_day": date(2026, 3, 10),
        "to_day": date(2026, 3, 15),
        "billed_days": 6,
        "billed_amount": 75.0,
        "note": "",
    }
    fields.update(overrides)
    return Charge(**fields)


def render_one(charge: Charge, tariff: Tariff | None = None) -> str:
    """Render one charge on its own."""
    the_tariff = tariff if tariff is not None else make_tariff()
    assessments = assess((charge,), make_tariffs(the_tariff), make_policy())
    return render_charge(assessments[0])


def render_book(charges, tariff: Tariff | None = None) -> str:
    """Render a whole book."""
    the_tariff = tariff if tariff is not None else make_tariff()
    assessments = assess(charges, make_tariffs(the_tariff), make_policy())
    return render_report(assessments, make_policy(), make_tariffs(the_tariff))


class TestTheHeading:
    """The top of the report."""

    def test_the_report_names_the_book(self):
        text = render_book((make_charge(),))
        assert "THE BOOK OF DEMURRAGE AND DETENTION CHARGES" in text

    def test_the_report_says_the_day_it_is_read_as_at(self):
        text = render_book((make_charge(),))
        assert "2026-03-31" in text


class TestTheSummary:
    """The figures at the top of the report."""

    def test_the_summary_says_what_was_billed(self):
        text = render_book((make_charge(billed_amount=1_000.0),))
        assert "1,000.00" in text

    def test_the_summary_says_what_the_tariff_allows(self):
        text = render_book((make_charge(billed_amount=1_000.0),))
        assert "75.00" in text

    def test_the_summary_says_how_much_was_billed_over(self):
        text = render_book((make_charge(billed_amount=1_000.0),))
        assert "925.00" in text

    def test_the_summary_says_how_much_is_worth_contesting(self):
        text = render_book((make_charge(billed_amount=1_000.0),))
        assert "worth contesting" in text

    def test_the_summary_says_the_money_still_to_come(self):
        text = render_book((make_charge(billed_amount=1_000.0),))
        assert "more is about to be charged" in text

    def test_the_summary_reports_an_undercharge(self):
        text = render_book((make_charge(billed_amount=30.0),))
        assert "under-billed" in text

    def test_the_summary_does_not_report_an_undercharge_that_is_not_there(self):
        text = render_book((make_charge(billed_amount=1_000.0),))
        assert "under-billed" not in text

    def test_the_summary_counts_the_charges(self):
        charges = (make_charge(), make_charge(billed_amount=1_000.0))
        text = render_book(charges)
        assert "charges on the bill  2" in text

    def test_the_summary_gives_the_worst_severity(self):
        charges = (
            make_charge(billed_amount=100.0),
            make_charge(billed_amount=6_000.0),
        )
        text = render_book(charges)
        assert "worst severity       critical" in text


class TestTheRunningList:
    """The list of charges that are still running."""

    def _running_charge(self, **overrides):
        container = make_container(returned_on=None, picked_up_on=date(2026, 3, 2))
        fields = {
            "container": container,
            "kind": ChargeKind.DETENTION,
            "from_day": date(2026, 3, 20),
            "to_day": AS_AT,
            "billed_amount": 600.0,
        }
        fields.update(overrides)
        return make_charge(**fields)

    def _detention_tariff(self):
        return make_tariff(
            kind=ChargeKind.DETENTION,
            container_type=ContainerType.DRY_40,
            free_days=7,
            bands=(
                TariffBand(from_day=1, per_day=50.0),
                TariffBand(from_day=6, per_day=100.0),
            ),
        )

    def test_a_running_charge_is_listed(self):
        text = render_book((self._running_charge(),), self._detention_tariff())
        assert "WHAT IS STILL RUNNING" in text

    def test_a_stopped_charge_is_not_listed(self):
        text = render_book((make_charge(),))
        assert "WHAT IS STILL RUNNING" not in text

    def test_the_list_shows_what_a_week_more_would_cost(self):
        # The exposure is what a week costs, not what one day costs,
        # because the tariff escalates. The figure has to be there:
        # the label alone would not do.
        text = render_book((self._running_charge(),), self._detention_tariff())
        assert "700.00 more if it runs a week" in text

    def test_the_list_shows_the_daily_rate(self):
        text = render_book((self._running_charge(),), self._detention_tariff())
        assert "a day from tomorrow" in text

    def test_the_running_charge_says_what_it_will_cost_next_day(self):
        text = render_book((self._running_charge(),), self._detention_tariff())
        assert "The next day will cost" in text

    def test_the_running_charge_says_what_a_week_would_cost(self):
        text = render_book((self._running_charge(),), self._detention_tariff())
        assert "another week would cost" in text

    def test_the_running_charge_says_what_the_tariff_allows_so_far(self):
        text = render_book((self._running_charge(),), self._detention_tariff())
        assert "of which the tariff allows" in text

    def test_the_running_charge_says_what_the_carrier_has_billed(self):
        text = render_book((self._running_charge(),), self._detention_tariff())
        assert "The carrier has billed 600.00 so far" in text


class TestTheContestList:
    """The list of charges worth contesting."""

    def test_a_big_overcharge_is_listed(self):
        text = render_book((make_charge(billed_amount=1_000.0),))
        assert "WHAT TO CONTEST" in text

    def test_a_small_overcharge_is_not_listed(self):
        text = render_book((make_charge(billed_amount=80.0),))
        assert "WHAT TO CONTEST" not in text

    def test_the_list_shows_how_much_is_overbilled(self):
        text = render_book((make_charge(billed_amount=1_000.0),))
        assert "925.00 over" in text

    def test_a_running_overcharge_is_still_listed(self):
        # Getting the container out stops the charge growing. It does
        # not recover the overcharge, so the overcharge is still on the
        # list to contest.
        container = make_container(returned_on=None, picked_up_on=date(2026, 3, 2))
        charge = make_charge(
            container=container,
            kind=ChargeKind.DETENTION,
            from_day=date(2026, 3, 20),
            to_day=AS_AT,
            billed_amount=1_000.0,
        )
        tariff = make_tariff(
            kind=ChargeKind.DETENTION,
            container_type=ContainerType.DRY_40,
            free_days=7,
            bands=(TariffBand(from_day=1, per_day=50.0),),
        )
        text = render_book((charge,), tariff)
        assert "WHAT TO CONTEST" in text
        assert "750.00 over" in text

    def test_the_total_matches_the_list(self):
        # The headline figure and the list have to agree. A reader who
        # adds up the list has to arrive at the headline.
        charges = (
            make_charge(billed_amount=1_000.0),
            make_charge(billed_amount=2_000.0),
        )
        text = render_book(charges)
        assert "2,850.00 of that is worth contesting" in text
        assert "925.00 over" in text
        assert "1,925.00 over" in text


class TestTheWrongDaysList:
    """The list of charges billed for days that were not chargeable."""

    def test_a_charge_billed_for_too_many_days_is_listed(self):
        text = render_book((make_charge(billed_days=10),))
        assert "WHAT IS BILLED FOR THE WRONG DAYS" in text

    def test_a_charge_billed_for_the_right_days_is_not_listed(self):
        text = render_book((make_charge(billed_days=1),))
        assert "WHAT IS BILLED FOR THE WRONG DAYS" not in text

    def test_the_list_shows_both_numbers_of_days(self):
        text = render_book((make_charge(billed_days=10),))
        assert "10 days billed, 1 chargeable" in text


class TestTheChargeItself:
    """One charge, told about once."""

    def test_the_charge_names_the_container(self):
        text = render_one(make_charge())
        assert "DMTU-0000001" in text

    def test_the_charge_names_the_kind(self):
        text = render_one(make_charge())
        assert "demurrage" in text

    def test_the_charge_shows_the_billed_amount(self):
        text = render_one(make_charge(billed_amount=1_000.0))
        assert "1,000.00" in text

    def test_the_charge_shows_the_note(self):
        text = render_one(make_charge())
        assert "a note about the container" in text

    def test_the_charge_shows_the_container_type_in_words(self):
        text = render_one(make_charge())
        assert "a 40 foot dry box" in text

    def test_the_charge_names_the_liable_party(self):
        text = render_one(make_charge())
        assert "the consignee" in text

    def test_the_charge_shows_the_free_days(self):
        text = render_one(make_charge())
        assert "allows 5 free days" in text

    def test_the_charge_shows_the_tariff_steps(self):
        text = render_one(make_charge())
        assert "75.00 a day" in text
        assert "150.00 a day from day 6" in text

    def test_the_charge_shows_the_cap_when_there_is_one(self):
        tariff = make_tariff(cap=5_000.0)
        text = render_one(make_charge(), tariff)
        assert "up to 5,000.00" in text

    def test_the_charge_says_how_much_is_too_much(self):
        text = render_one(make_charge(billed_amount=1_000.0))
        assert "925.00 too much" in text

    def test_the_charge_says_when_it_has_been_billed_under(self):
        text = render_one(make_charge(billed_amount=30.0))
        assert "45.00 less than the tariff allows" in text

    def test_a_correct_charge_says_so(self):
        # A charge is only wholly right when the days are right too.
        text = render_one(make_charge(billed_amount=75.0, billed_days=1))
        assert "The charge is right." in text


class TestTheGrammar:
    """The report has to read like a person wrote it."""

    def test_one_day_is_singular(self):
        text = render_one(make_charge())
        assert "1 day is actually chargeable" in text

    def test_no_days_is_plural(self):
        # A window inside the free time has nothing chargeable in it.
        charge = make_charge(
            from_day=date(2026, 3, 10),
            to_day=date(2026, 3, 12),
            billed_days=3,
            billed_amount=0.0,
        )
        text = render_one(charge)
        assert "0 days are actually chargeable" in text

    def test_many_days_is_plural(self):
        text = render_one(make_charge(billed_days=10))
        assert "billed 10 days" in text

    def test_the_report_never_says_one_days(self):
        text = render_one(make_charge())
        assert "1 days" not in text

    def test_the_report_never_says_one_days_are(self):
        text = render_one(make_charge())
        assert "1 day are" not in text


class TestTheMoneyRightDaysWrong:
    """A bill can get the money right and the days wrong."""

    def _charge(self):
        container = make_container(picked_up_on=date(2026, 3, 24))
        return make_charge(
            container=container,
            from_day=date(2026, 3, 10),
            to_day=date(2026, 3, 24),
            billed_days=15,
            billed_amount=1_125.0,
        )

    def test_the_report_says_the_money_is_right(self):
        # The prose line, not just the phrase: the instruction also
        # says the money is right, so the assertion has to be on the
        # line that carries both halves of the finding.
        text = render_one(self._charge())
        assert "The money is right, but the days are not." in text

    def test_the_report_says_the_days_are_not(self):
        text = render_one(self._charge())
        assert "but the days are not" in text

    def test_the_report_does_not_say_the_charge_is_right(self):
        # Saying "the charge is right" would contradict the line above
        # it and would tell the reader the days are right too.
        text = render_one(self._charge())
        assert "The charge is right." not in text

    def test_the_instruction_does_not_say_the_charge_is_right(self):
        text = render_one(self._charge())
        assert "Pay it. The charge is right" not in text

    def test_the_instruction_asks_for_the_days_to_be_queried(self):
        text = render_one(self._charge())
        assert "query the days" in text


class TestTheChargeBack:
    """Whether the bill can still be charged to the other party."""

    def test_an_old_bill_says_it_cannot_be_charged_back(self):
        charge = make_charge(to_day=date(2026, 1, 1))
        text = render_one(charge)
        assert "cannot be charged to the consignee" in text

    def test_a_current_bill_does_not_say_that(self):
        charge = make_charge(to_day=date(2026, 3, 20))
        text = render_one(charge)
        assert "cannot be charged" not in text

    def test_the_fact_block_says_the_charge_back_ended(self):
        charge = make_charge(to_day=date(2026, 1, 1))
        text = render_one(charge)
        assert "charge back ended yes" in text


class TestTheInstruction:
    """What the reader is told to do."""

    def test_a_correct_charge_is_to_be_paid(self):
        text = render_one(make_charge(billed_amount=75.0))
        assert "Pay it" in text

    def test_a_big_overcharge_is_to_be_contested(self):
        text = render_one(make_charge(billed_amount=1_000.0))
        assert "Contest it" in text

    def test_a_running_charge_is_to_have_the_container_moved(self):
        container = make_container(returned_on=None, picked_up_on=date(2026, 3, 2))
        charge = make_charge(
            container=container,
            kind=ChargeKind.DETENTION,
            from_day=date(2026, 3, 20),
            to_day=AS_AT,
            billed_amount=600.0,
        )
        tariff = make_tariff(
            kind=ChargeKind.DETENTION,
            container_type=ContainerType.DRY_40,
            free_days=7,
            bands=(TariffBand(from_day=1, per_day=50.0),),
        )
        text = render_one(charge, tariff)
        assert "Get the container out" in text

    def test_a_running_overcharge_is_told_to_do_both(self):
        # Getting the container out stops the charge growing. It does
        # not recover the overcharge, so the reader has to be told to
        # do both.
        container = make_container(returned_on=None, picked_up_on=date(2026, 3, 2))
        charge = make_charge(
            container=container,
            kind=ChargeKind.DETENTION,
            from_day=date(2026, 3, 20),
            to_day=AS_AT,
            billed_amount=1_000.0,
        )
        tariff = make_tariff(
            kind=ChargeKind.DETENTION,
            container_type=ContainerType.DRY_40,
            free_days=7,
            bands=(TariffBand(from_day=1, per_day=50.0),),
        )
        text = render_one(charge, tariff)
        assert "Get the container out, and contest" in text

    def test_a_running_overcharge_says_how_much_to_contest(self):
        container = make_container(returned_on=None, picked_up_on=date(2026, 3, 2))
        charge = make_charge(
            container=container,
            kind=ChargeKind.DETENTION,
            from_day=date(2026, 3, 20),
            to_day=AS_AT,
            billed_amount=1_000.0,
        )
        tariff = make_tariff(
            kind=ChargeKind.DETENTION,
            container_type=ContainerType.DRY_40,
            free_days=7,
            bands=(TariffBand(from_day=1, per_day=50.0),),
        )
        text = render_one(charge, tariff)
        assert "750.00" in text


class TestTheFactBlock:
    """The figures at the bottom of each charge."""

    def test_the_fact_block_shows_the_billed_days(self):
        text = render_one(make_charge(billed_days=10))
        assert "billed days       10" in text

    def test_the_fact_block_shows_the_chargeable_days(self):
        text = render_one(make_charge(billed_days=10))
        assert "chargeable days   1" in text

    def test_the_fact_block_shows_the_overcharge(self):
        text = render_one(make_charge(billed_amount=1_000.0))
        assert "overcharge        925.00" in text

    def test_the_fact_block_shows_the_severity(self):
        text = render_one(make_charge(billed_amount=1_000.0))
        assert "severity          medium" in text

    def test_the_fact_block_shows_the_resolution(self):
        text = render_one(make_charge(billed_amount=1_000.0))
        assert "resolution        Contest it" in text

    def test_the_fact_block_shows_that_a_stopped_charge_is_not_running(self):
        text = render_one(make_charge())
        assert "still running     no" in text

    def test_the_fact_block_shows_the_weekly_exposure(self):
        container = make_container(returned_on=None, picked_up_on=date(2026, 3, 2))
        charge = make_charge(
            container=container,
            kind=ChargeKind.DETENTION,
            from_day=date(2026, 3, 20),
            to_day=AS_AT,
            billed_amount=600.0,
        )
        tariff = make_tariff(
            kind=ChargeKind.DETENTION,
            container_type=ContainerType.DRY_40,
            free_days=7,
            bands=(TariffBand(from_day=1, per_day=50.0),),
        )
        text = render_one(charge, tariff)
        # The label alone would not do: the figure has to be there.
        assert "weekly exposure   350.00" in text


class TestTheGlossaries:
    """The two glossaries at the bottom."""

    def test_the_report_explains_the_resolutions(self):
        text = render_book((make_charge(),))
        assert "WHAT THE RESOLUTIONS MEAN" in text

    def test_the_report_explains_the_severities(self):
        text = render_book((make_charge(),))
        assert "WHAT THE SEVERITIES MEAN" in text

    def test_the_glossary_says_what_getting_the_container_out_means(self):
        text = render_book((make_charge(),))
        assert "Get the container out" in text

    def test_the_glossary_says_the_two_actions_do_different_jobs(self):
        text = render_book((make_charge(),))
        assert "Neither action does the other's job." in text


class TestTheWholeBook:
    """The report as a whole."""

    def test_an_empty_book_still_renders(self):
        text = render_book(())
        assert "THE BOOK OF DEMURRAGE AND DETENTION CHARGES" in text

    def test_an_empty_book_has_no_charges(self):
        text = render_book(())
        assert "charges on the bill  0" in text

    def test_every_charge_is_shown(self):
        charges = (
            make_charge(),
            make_charge(billed_amount=1_000.0),
        )
        text = render_book(charges)
        assert text.count("DMTU-0000001") >= 2

    def test_the_report_ends_with_the_severity_glossary(self):
        text = render_book((make_charge(),))
        assert text.rstrip().endswith("Nothing is at stake.")
