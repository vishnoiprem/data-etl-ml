#!/usr/bin/env python3
"""Prove the tests guard the rules they name.

A test that passes is not evidence of anything. The only evidence that
a test guards a rule is that it fails when the rule is broken. So this
script breaks each rule on purpose, one at a time, and checks that
some test notices.

The rules it breaks are the defects that were found by reading the
output of the tool, not the output of the tests. Each one was a way
the book told a reader something false or hid something true.

If a revert comes back UNGUARDED, the fault is in the test, not in the
revert: the test does not reach the branch, or it asserts on the wrong
thing, or it does not isolate the rule it names. The cure is to fix
the fixture, the test, or the revert -- never to weaken the assertion.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "dmt"
ENGINE = SRC / "engine.py"
MODEL = SRC / "model.py"
REPORT = SRC / "report.py"


@dataclass(frozen=True)
class Revert:
    """One broken rule, and the test that should notice."""

    name: str
    file: Path
    old: str
    new: str
    test: str
    also: tuple[tuple[str, str], ...] = ()
    also_in: tuple[tuple[Path, str, str], ...] = ()


REVERTS = (
    Revert(
        name="the free time is not taken off the start of the window",
        file=ENGINE,
        old="    billable = max(0, present_days - tariff.free_days)",
        new="    billable = present_days",
        test="tests/test_dmt_engine.py::TestTheChargeableWindow::"
        "test_the_free_days_come_off_the_start",
    ),
    Revert(
        name="demurrage does not stop when the container is picked up",
        file=ENGINE,
        old="        end = charge.container.picked_up_on or charge.to_day",
        new="        end = charge.to_day",
        test="tests/test_dmt_engine.py::TestTheChargeableWindow::"
        "test_demurrage_stops_when_the_container_is_picked_up",
    ),
    Revert(
        name="detention does not stop when the container goes back",
        file=ENGINE,
        old="        end = charge.container.returned_on or charge.to_day",
        new="        end = charge.to_day",
        test="tests/test_dmt_engine.py::TestTheChargeableWindow::"
        "test_detention_stops_when_the_container_goes_back",
    ),
    Revert(
        name="detention does not start when the container was released",
        file=ENGINE,
        old="        start = charge.container.released_on or charge.from_day",
        new="        start = charge.from_day",
        test="tests/test_dmt_engine.py::TestTheChargeableWindow::"
        "test_detention_starts_when_the_container_was_released",
    ),
    Revert(
        name="the cap does not stop the charge",
        file=ENGINE,
        old="    if tariff.cap is not None:\n        total = min(total, tariff.cap)",
        new="    if False:\n        total = min(total, tariff.cap)",
        test="tests/test_dmt_engine.py::TestTheTariff::test_the_cap_stops_the_charge",
    ),
    Revert(
        name="the next day is not charged at the band it has reached",
        file=ENGINE,
        old="    band = _band_for_day(tariff.bands, tomorrow_chargeable)",
        new="    band = tariff.bands[0]",
        test="tests/test_dmt_engine.py::TestTheNextDayCost::"
        "test_a_charge_past_the_first_band_costs_the_second_rate",
    ),
    Revert(
        name="the next day is charged even inside the free time",
        file=ENGINE,
        old="    if tomorrow_chargeable == today_chargeable:\n"
        "        # Tomorrow is still inside the free time. It costs nothing.\n"
        "        return 0.0",
        new="    if tomorrow_chargeable == today_chargeable:\n"
        "        # Tomorrow is still inside the free time. It costs nothing.\n"
        "        return tariff.bands[0].per_day",
        test="tests/test_dmt_engine.py::TestTheNextDayCost::"
        "test_a_charge_inside_the_free_time_costs_nothing_tomorrow",
    ),
    Revert(
        name="the free time is not taken off the week",
        file=ENGINE,
        old="    return tariff_amount(tariff, max(0, present_days + 7 - tariff.free_days)) - (",
        new="    return tariff_amount(tariff, present_days + 7) - (",
        test="tests/test_dmt_engine.py::TestTheWeeklyExposure::"
        "test_the_free_time_comes_off_the_week",
    ),
    Revert(
        name="the week is charged at one rate however long it runs",
        file=ENGINE,
        old="    return tariff_amount(tariff, max(0, present_days + 7 - tariff.free_days)) - (",
        new="    return 7.0 * next_day_cost(tariff, present_days) - (",
        test="tests/test_dmt_engine.py::TestTheWeeklyExposure::"
        "test_a_week_that_crosses_a_band_costs_more",
    ),
    Revert(
        name="a stopped charge is given a next day cost",
        file=ENGINE,
        old="    if still_running:\n"
        "        # Only a running charge has a next day. The present days are",
        new="    if True:\n"
        "        # Only a running charge has a next day. The present days are",
        test="tests/test_dmt_engine.py::TestTheRunningMoney::"
        "test_a_stopped_charge_has_no_next_day_cost",
    ),
    Revert(
        name="a stopped charge is given a weekly exposure",
        file=ENGINE,
        old="    if still_running:\n        exposure = weekly_exposure(tariff, present_days)",
        new="    if True:\n        exposure = weekly_exposure(tariff, present_days)",
        test="tests/test_dmt_engine.py::TestTheRunningMoney::"
        "test_a_stopped_charge_has_no_weekly_exposure",
    ),
    Revert(
        name="the running amount is not what it has cost plus the week",
        file=ENGINE,
        old="        running_amount = correct_amount + exposure",
        new="        running_amount = exposure",
        test="tests/test_dmt_engine.py::TestTheRunningMoney::"
        "test_the_running_amount_is_what_it_has_cost_plus_the_week",
    ),
    Revert(
        name="a running charge is banded on the day rather than the week",
        file=ENGINE,
        old="        at_stake += exposure",
        new="        at_stake += next_cost",
        test="tests/test_dmt_engine.py::TestTheSeverity::"
        "test_a_running_charge_is_banded_on_the_week_not_the_day",
    ),
    Revert(
        name="a charge with no tariff is read as zero",
        file=ENGINE,
        old="        raise ValueError(\n"
        "            f\"no {charge.kind.value} tariff for "
        "{charge.container.container_type.value}\"\n"
        "        )",
        new="        return None",
        test="tests/test_dmt_engine.py::TestTheNoTariff::"
        "test_a_charge_with_no_tariff_is_refused",
    ),
    Revert(
        name="the charge back window is not applied",
        file=ENGINE,
        old="    charge_back_expired = (policy.as_at - charge.to_day).days > "
        "policy.charge_back_days",
        new="    charge_back_expired = False",
        test="tests/test_dmt_engine.py::TestTheChargeBack::"
        "test_a_bill_past_the_window_cannot_be_charged_back",
    ),
    Revert(
        name="a running charge is not told to have the container moved",
        file=ENGINE,
        old="    if still_running:\n"
        "        # The container has not gone back, so the charge keeps running",
        new="    if False:\n"
        "        # The container has not gone back, so the charge keeps running",
        test="tests/test_dmt_engine.py::TestTheResolution::"
        "test_a_running_charge_is_to_have_the_container_moved",
    ),
    Revert(
        name="a running overcharge is dropped from the contest list",
        file=ENGINE,
        old="    return tuple(a for a in assessments if a.worth_contesting)",
        new="    return tuple(\n"
        "        a\n"
        "        for a in assessments\n"
        "        if a.worth_contesting and not a.still_running\n"
        "    )",
        test="tests/test_dmt_engine.py::TestTheTotals::"
        "test_a_running_overcharge_is_in_the_contest_list",
    ),
    Revert(
        name="the worth contesting total does not match the list",
        file=ENGINE,
        old="    return sum(a.overcharge for a in assessments if a.worth_contesting)",
        new="    return sum(\n"
        "        a.overcharge\n"
        "        for a in assessments\n"
        "        if a.worth_contesting and not a.still_running\n"
        "    )",
        test="tests/test_dmt_engine.py::TestTheTotals::"
        "test_the_worth_contesting_total_matches_the_list",
    ),
    Revert(
        name="the still running total does not match the list",
        file=ENGINE,
        old="    return sum(a.weekly_exposure for a in assessments if a.still_running)",
        new="    return sum(a.next_day_cost for a in assessments if a.still_running)",
        test="tests/test_dmt_engine.py::TestTheTotals::"
        "test_the_still_running_total_matches_the_list",
    ),
    Revert(
        name="a charge billed for too many days is not flagged",
        file=ENGINE,
        old="    wrong_days_billed = charge.billed_days > chargeable_days",
        new="    wrong_days_billed = False",
        test="tests/test_dmt_engine.py::TestTheWrongDays::"
        "test_billing_more_days_than_are_chargeable_is_wrong",
    ),
    Revert(
        name="the report says one days",
        file=REPORT,
        old='    return f"{count} day" if count == 1 else f"{count} days"',
        new='    return f"{count} days"',
        test="tests/test_dmt_report.py::TestTheGrammar::test_one_day_is_singular",
    ),
    Revert(
        name="the report says one day are",
        file=REPORT,
        old='    return "is" if count == 1 else "are"',
        new='    return "are"',
        test="tests/test_dmt_report.py::TestTheGrammar::test_one_day_is_singular",
    ),
    Revert(
        name="the report calls a charge right when the days are wrong",
        file=REPORT,
        old="        if assessment.wrong_days_billed:\n"
        "            lines.append(\n"
        "                f\"    The money is right, but the days are not. The carrier \"",
        new="        if False:\n"
        "            lines.append(\n"
        "                f\"    The money is right, but the days are not. The carrier \"",
        test="tests/test_dmt_report.py::TestTheMoneyRightDaysWrong::"
        "test_the_report_says_the_money_is_right",
    ),
    Revert(
        name="the report tells the reader to pay a charge with the wrong days",
        file=REPORT,
        old="    if assessment.wrong_days_billed:\n"
        "        # The money is right but the days are not.",
        new="    if False:\n"
        "        # The money is right but the days are not.",
        test="tests/test_dmt_report.py::TestTheMoneyRightDaysWrong::"
        "test_the_instruction_does_not_say_the_charge_is_right",
    ),
    Revert(
        name="the report drops the weekly exposure from the fact block",
        file=REPORT,
        old='    lines.append(f"    weekly exposure   {_money(assessment.weekly_exposure)}")',
        new='    lines.append("    weekly exposure   -")',
        test="tests/test_dmt_report.py::TestTheFactBlock::"
        "test_the_fact_block_shows_the_weekly_exposure",
    ),
    Revert(
        name="the report shows the cost so far as the cost of a running charge",
        file=REPORT,
        old="                f\"{_money(a.weekly_exposure)} more if it runs a week  \"",
        new="                f\"{_money(a.correct_amount)} more if it runs a week  \"",
        test="tests/test_dmt_report.py::TestTheRunningList::"
        "test_the_list_shows_what_a_week_more_would_cost",
    ),
    Revert(
        name="the report does not say what a week would cost",
        file=REPORT,
        old='            f"running. The carrier has billed {_money(assessment.billed_amount)} "',
        new='            f"running. The carrier has billed {_money(assessment.billed_amount)} "',
        also=(
            (
                '            f"so far, of which the tariff allows "\n'
                '            f"{_money(assessment.correct_amount)}. The next day will cost "\n'
                '            f"{_money(assessment.next_day_cost)}, and another week would "\n'
                '            f"cost {_money(assessment.weekly_exposure)} more, because the "\n'
                '            f"tariff escalates the longer it runs."',
                '            f"so far, of which the tariff allows "\n'
                '            f"{_money(assessment.correct_amount)}."',
            ),
        ),
        test="tests/test_dmt_report.py::TestTheRunningList::"
        "test_the_running_charge_says_what_a_week_would_cost",
    ),
    Revert(
        name="the report does not say what the tariff allows on a running charge",
        file=REPORT,
        old='            f"so far, of which the tariff allows "\n'
        '            f"{_money(assessment.correct_amount)}. The next day will cost "',
        new='            f"so far. The next day will cost "',
        test="tests/test_dmt_report.py::TestTheRunningList::"
        "test_the_running_charge_says_what_the_tariff_allows_so_far",
    ),
    Revert(
        name="a running overcharge is only told to have the container moved",
        file=REPORT,
        old="    if resolution is Resolution.GET_THE_CONTAINER_OUT:\n"
        "        if assessment.worth_contesting:",
        new="    if resolution is Resolution.GET_THE_CONTAINER_OUT:\n"
        "        if False:",
        test="tests/test_dmt_report.py::TestTheInstruction::"
        "test_a_running_overcharge_is_told_to_do_both",
    ),
    Revert(
        name="the glossary stops saying the two actions do different jobs",
        file=REPORT,
        old="      billed. Neither action does the other's job.",
        new="      billed.",
        test="tests/test_dmt_report.py::TestTheGlossaries::"
        "test_the_glossary_says_the_two_actions_do_different_jobs",
    ),
    Revert(
        name="the report stops saying what is about to be charged",
        file=REPORT,
        old='        f"{_money(running)} more is about to be charged, because a "',
        new='        f"{_money(running)} is still running, because a "',
        test="tests/test_dmt_report.py::TestTheSummary::"
        "test_the_summary_says_the_money_still_to_come",
    ),
    Revert(
        name="the report stops showing the cap",
        file=REPORT,
        old="    if tariff.cap is not None:\n        steps += f\", up to {_money(tariff.cap)}\"",
        new="    if False:\n        steps += f\", up to {_money(tariff.cap)}\"",
        test="tests/test_dmt_report.py::TestTheChargeItself::"
        "test_the_charge_shows_the_cap_when_there_is_one",
    ),
    Revert(
        name="the report stops saying the bill cannot be charged back",
        file=REPORT,
        old="    if assessment.charge_back_expired:",
        new="    if False:",
        test="tests/test_dmt_report.py::TestTheChargeBack::"
        "test_an_old_bill_says_it_cannot_be_charged_back",
    ),
    Revert(
        name="the correct days are not recorded on the assessment",
        file=ENGINE,
        old="        correct_days=chargeable_days,",
        new="        correct_days=charge.billed_days,",
        test="tests/test_dmt_engine.py::TestTheWrongDays::"
        "test_the_correct_days_are_the_chargeable_days",
    ),
)


def apply(revert: Revert) -> None:
    """Break the rule."""
    text = revert.file.read_text()
    if revert.old not in text:
        raise SystemExit(
            f"revert '{revert.name}' does not apply: the anchor is not in "
            f"{revert.file}"
        )
    text = text.replace(revert.old, revert.new, 1)
    for old, new in revert.also:
        if old not in text:
            raise SystemExit(
                f"revert '{revert.name}' does not apply: the second anchor "
                f"is not in {revert.file}"
            )
        text = text.replace(old, new, 1)
    revert.file.write_text(text)

    for path, old, new in revert.also_in:
        other = path.read_text()
        if old not in other:
            raise SystemExit(
                f"revert '{revert.name}' does not apply: the anchor is not "
                f"in {path}"
            )
        path.write_text(other.replace(old, new, 1))


def restore(revert: Revert) -> None:
    """Put the rule back."""
    text = revert.file.read_text()
    text = text.replace(revert.new, revert.old, 1)
    for old, new in reversed(revert.also):
        text = text.replace(new, old, 1)
    revert.file.write_text(text)

    for path, old, new in reversed(revert.also_in):
        other = path.read_text()
        path.write_text(other.replace(new, old, 1))


def run_one(test: str) -> tuple[bool, str]:
    """Run one test. Returns whether it failed, and the output."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", test, "-p", "no:cacheprovider"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    output = result.stdout + result.stderr
    # A suite that BREAKS is not a suite that NOTICED. The failure has
    # to be in the output, not just in the exit code.
    failed = "FAILED " in output or "ERROR " in output
    return failed, output


def main() -> int:
    """Break each rule and check that a test notices."""
    shutil.copytree(SRC, SRC.with_name("dmt_backup"), dirs_exist_ok=True)

    guarded = 0
    unguarded: list[str] = []

    for revert in REVERTS:
        backup = SRC.with_name("dmt_backup")
        shutil.rmtree(SRC)
        shutil.copytree(backup, SRC)
        try:
            apply(revert)
        except SystemExit as exc:
            print(f"  BROKE    {revert.name}")
            print(f"           {exc}")
            unguarded.append(revert.name)
            continue

        failed, output = run_one(revert.test)
        if failed:
            guarded += 1
            print(f"  GUARDED  {revert.name}")
        else:
            print(f"  UNGUARDED  {revert.name}")
            print(f"           the test {revert.test} did not fail")
            unguarded.append(revert.name)

        shutil.rmtree(SRC)
        shutil.copytree(backup, SRC)

    shutil.rmtree(SRC.with_name("dmt_backup"))

    print()
    print(f"{guarded} of {len(REVERTS)} reverts are guarded.")
    if unguarded:
        print()
        print("These came back unguarded. Each one is a fault in the test,")
        print("not a pass: the test does not reach the branch, or it does")
        print("not isolate the rule it names. Fix the fixture, the test, or")
        print("the revert. Do not weaken the assertion.")
        for name in unguarded:
            print(f"  - {name}")
        return 1

    print("Every revert breaks a test that notices.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
