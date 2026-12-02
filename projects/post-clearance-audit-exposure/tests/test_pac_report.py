"""What the reader sees.

A report that says two contradictory things at once is worse than no
report, so these tests check that the page hangs together: the figure
on a row is the figure the severity follows, the reason and the action
agree, and every entry is on the page.
"""

from __future__ import annotations

from datetime import date

import pytest

from pac import Book, Entry, Policy, assess, render_report
from pac.model import RiskKind, Severity

AS_AT = date(2025, 12, 1)


def make_policy(**overrides: object) -> Policy:
    """A policy, with the given fields changed."""
    settings: dict[str, object] = {
        "audit_window_days": 1095,
        "audit_rate": 0.10,
        "penalty_rate": 0.50,
        "flat_penalty_rate": 0.10,
        "self_audit_cost_rate": 0.08,
        "critical_value": 5_000.0,
        "high_value": 2_000.0,
        "medium_value": 500.0,
        "as_at": AS_AT,
    }
    settings.update(overrides)
    return Policy(**settings)  # type: ignore[arg-type]


def make_entry(**overrides: object) -> Entry:
    """An entry inside the window, with the given fields changed."""
    settings: dict[str, object] = {
        "entry_number": "CE-2025-0001",
        "released_on": date(2025, 1, 1),
        "duty_paid": 100_000.0,
        "declared_value": 1_000_000.0,
        "correct_value": 1_000_000.0,
        "correct_duty": 100_000.0,
    }
    settings.update(overrides)
    return Entry(**settings)  # type: ignore[arg-type]


def render(entries, policy: Policy | None = None) -> str:
    """The report on some entries."""
    book = Book(entries=tuple(entries), policy=policy or make_policy())
    return render_report(assess(book), book.policy)


def book_section(report: str) -> str:
    """The part of the report above the entries."""
    return report.split("\n\nTHE ENTRIES")[0]


def entries_section(report: str) -> str:
    """The part of the report below the book."""
    return report.split("\n\nTHE ENTRIES")[1]


def attention_section(report: str) -> str:
    """The rows under WHAT NEEDS ATTENTION."""
    book = book_section(report)
    return book.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]


class TestTheBook:
    """The headline figures."""

    def test_the_book_counts_the_entries(self):
        report = render((make_entry(), make_entry(entry_number="CE-2025-0002")))
        assert "2 entries in the book" in report

    def test_the_book_counts_the_exposed_entries(self):
        entries = (
            make_entry(entry_number="CE-2025-0001"),
            make_entry(
                entry_number="CE-2025-0002",
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        assert "1 of them are exposed to an audit" in report

    def test_a_clean_book_says_nothing_is_exposed(self):
        report = render((make_entry(),))
        assert "0 of them are exposed to an audit" in report

    def test_the_book_states_the_money_at_risk(self):
        entries = (
            make_entry(
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        assert "2,500.00 is at risk" in report

    def test_the_book_states_the_cost_of_looking_first(self):
        entries = (
            make_entry(
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        assert "8,000.00 is what it would cost to audit those entries first" in report

    def test_the_book_counts_the_entries_worth_looking_at(self):
        entries = (
            make_entry(
                entry_number="CE-2025-0001",
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
            make_entry(
                entry_number="CE-2025-0002",
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=1_010_000.0,
                correct_duty=101_000.0,
            ),
        )
        report = render(entries)
        assert "1 of them are worth auditing before the authority does" in report

    def test_the_book_states_the_worst_severity(self):
        entries = (
            make_entry(entry_number="CE-2025-0001"),
            make_entry(
                entry_number="CE-2025-0002",
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=5_000_000.0,
                correct_duty=500_000.0,
            ),
        )
        report = render(entries)
        assert "the worst of them is critical" in report


class TestTheAttentionRows:
    """The rows under WHAT NEEDS ATTENTION."""

    def test_the_row_carries_the_money_at_stake(self):
        entries = (
            make_entry(
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        row = attention_section(report).strip()
        assert "2,500.00" in row

    def test_the_row_carries_the_money_at_stake_and_not_the_duty(self):
        # The severity follows the exposure, so the figure on the row
        # has to be the exposure. A reader who adds up the rows has to
        # arrive at the headline.
        entries = (
            make_entry(
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        row = attention_section(report).strip()
        assert "100,000.00" not in row
        assert "2,500.00" in row

    def test_the_rows_add_up_to_the_headline(self):
        entries = (
            make_entry(
                entry_number="CE-2025-0001",
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
            make_entry(
                entry_number="CE-2025-0002",
                duty_paid=50_000.0,
                claimed_preference=True,
                preference_entitled=False,
            ),
        )
        report = render(entries)
        assert "3,000.00 is at risk" in report
        assert "2,500.00" in attention_section(report)
        assert "500.00" in attention_section(report)

    def test_the_row_names_the_risks(self):
        entries = (
            make_entry(
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        assert "value_understated" in attention_section(report)

    def test_the_row_says_whether_to_look_first(self):
        entries = (
            make_entry(
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        assert "audit it yourself" in attention_section(report)

    def test_a_clean_entry_is_not_in_the_attention_rows(self):
        report = render((make_entry(),))
        assert "CE-2025-0001" not in attention_section(report)

    def test_the_entries_are_in_worst_order(self):
        entries = (
            make_entry(
                entry_number="CE-2025-0001",
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
            make_entry(
                entry_number="CE-2025-0002",
                duty_paid=50_000.0,
                claimed_preference=True,
                preference_entitled=False,
            ),
        )
        report = render(entries)
        section = attention_section(report)
        assert section.index("CE-2025-0001") < section.index("CE-2025-0002")


class TestTheEntryBlock:
    """One entry's block."""

    def test_the_block_names_the_entry(self):
        report = render((make_entry(entry_number="CE-2025-0001"),))
        assert "CE-2025-0001" in entries_section(report)

    def test_the_block_shows_the_days_remaining(self):
        report = render((make_entry(),))
        assert "days remaining" in entries_section(report)

    def test_the_block_shows_the_money_at_risk(self):
        entries = (
            make_entry(
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        assert "at risk           2,500.00" in entries_section(report)

    def test_the_block_shows_the_duty_owed(self):
        entries = (
            make_entry(
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        assert "duty owed         50,000.00" in entries_section(report)

    def test_the_block_shows_the_duty_recoverable(self):
        entries = (
            make_entry(
                duty_paid=100_000.0,
                declared_value=1_500_000.0,
                correct_value=1_000_000.0,
                correct_duty=80_000.0,
            ),
        )
        report = render(entries)
        assert "duty recoverable  20,000.00" in entries_section(report)

    def test_the_block_shows_the_verdict(self):
        entries = (
            make_entry(
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        assert "verdict           audit it yourself" in entries_section(report)

    def test_a_clean_entry_says_its_risk_is_none(self):
        report = render((make_entry(),))
        assert "risk                none" in entries_section(report)

    def test_a_clean_entry_does_not_say_none_twice(self):
        report = render((make_entry(),))
        block = entries_section(report).split("CE-2025-0001")[1]
        assert block.count("risk                none") == 1

    def test_the_block_shows_the_cost_of_looking(self):
        entries = (
            make_entry(
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        assert "to look yourself  8,000.00" in entries_section(report)

    def test_the_block_shows_the_penalty_avoided(self):
        entries = (
            make_entry(
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        assert "penalty avoided   22,500.00" in entries_section(report)

    def test_a_clean_entry_shows_no_cost_of_looking(self):
        # There is nothing to look for, so there is nothing to pay for.
        report = render((make_entry(),))
        assert "to look yourself" not in entries_section(report)

    def test_an_out_of_time_entry_shows_no_duty_owed(self):
        # The entry cannot be re-assessed, so no duty is owed on it.
        entries = (
            make_entry(
                released_on=date(2018, 1, 1),
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        assert "duty owed" not in entries_section(report)

    def test_an_out_of_time_entry_does_not_ask_to_pay_duty(self):
        entries = (
            make_entry(
                released_on=date(2018, 1, 1),
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        assert "pay the" not in entries_section(report)


class TestThePageDoesNotContradictItself:
    """The reason and the action have to agree."""

    def test_an_out_of_time_entry_is_not_told_to_pay_duty(self):
        entries = (
            make_entry(
                released_on=date(2018, 1, 1),
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        assert "the authority cannot re-assess it" in report
        assert "before the authority asks for it" not in report

    def test_an_already_audited_entry_is_given_one_action(self):
        entries = (
            make_entry(already_audited=True, released_on=date(2018, 1, 1)),
        )
        report = render(entries)
        block = entries_section(report)
        assert block.count("WHAT TO DO") == 1

    def test_the_penalty_named_in_the_reason_is_the_penalty_used(self):
        entries = (
            make_entry(
                duty_paid=100_000.0,
                claimed_preference=True,
                preference_entitled=False,
            ),
        )
        report = render(entries)
        assert "penalty of 10,000.00" in entries_section(report)

    def test_an_overstatement_says_the_money_is_recoverable(self):
        entries = (
            make_entry(
                duty_paid=100_000.0,
                declared_value=1_500_000.0,
                correct_value=1_000_000.0,
                correct_duty=80_000.0,
            ),
        )
        report = render(entries)
        assert "recoverable" in entries_section(report)
        assert "Claim back" in entries_section(report)

    def test_the_days_remaining_and_the_reason_agree(self):
        entries = (
            make_entry(released_on=date(2018, 1, 1)),
            make_entry(
                entry_number="CE-2025-0002",
                released_on=date(2025, 6, 1),
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        section = entries_section(report)
        assert "can look at this entry for another" in section
        # The number of days in the reason is the number of days on
        # the entry's own block.
        assert "days remaining    912" in section
        assert "can look at this entry for another 912 days" in section

    def test_the_headline_exposure_matches_the_rows(self):
        entries = (
            make_entry(
                entry_number="CE-2025-0001",
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        headline = "2,500.00 is at risk"
        assert headline in book_section(report)
        assert "2,500.00" in attention_section(report)


class TestEveryEntryIsShown:
    """Every entry in the book is on the page."""

    def test_every_entry_appears(self):
        entries = tuple(
            make_entry(entry_number=f"CE-2025-{number:04d}") for number in range(1, 6)
        )
        report = render(entries)
        for number in range(1, 6):
            assert f"CE-2025-{number:04d}" in entries_section(report)

    def test_a_clean_entry_appears_too(self):
        # A reader has to see the entries that were looked at and found
        # sound, or the report cannot be trusted to have looked at all.
        entries = (
            make_entry(entry_number="CE-2025-0001"),
            make_entry(entry_number="CE-2025-0002"),
        )
        report = render(entries)
        assert "CE-2025-0002" in entries_section(report)

    def test_the_number_of_entries_is_the_number_of_blocks(self):
        entries = tuple(
            make_entry(entry_number=f"CE-2025-{number:04d}") for number in range(1, 4)
        )
        report = render(entries)
        section = entries_section(report)
        assert section.count("released on") == 3


class TestTheMeanings:
    """The explanations at the bottom of the page."""

    def test_every_risk_kind_is_explained(self):
        report = render((make_entry(),))
        section = book_section(report).split("WHAT THE RISKS MEAN")[1]
        for kind in RiskKind:
            assert kind.value in section

    def test_every_severity_is_explained(self):
        report = render((make_entry(),))
        section = book_section(report).split("WHAT THE SEVERITIES MEAN")[1]
        for severity in Severity:
            assert severity.value in section

    def test_the_section_headings_are_present(self):
        report = render((make_entry(),))
        assert "WHAT THE RISKS MEAN" in report
        assert "WHAT THE SEVERITIES MEAN" in report


class TestTheVerdict:
    """The verdict on each entry."""

    def test_a_small_error_is_left_to_the_authority(self):
        entries = (
            make_entry(
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=1_010_000.0,
                correct_duty=101_000.0,
            ),
        )
        report = render(entries)
        assert "verdict           wait" in entries_section(report)

    def test_the_verdict_is_not_left_to_the_authority_when_it_is_worth_looking(self):
        entries = (
            make_entry(
                duty_paid=100_000.0,
                declared_value=1_000_000.0,
                correct_value=1_500_000.0,
                correct_duty=150_000.0,
            ),
        )
        report = render(entries)
        assert "verdict           wait" not in entries_section(report)

    def test_an_entry_with_nothing_on_it_is_given_no_verdict(self):
        report = render((make_entry(),))
        assert "verdict" not in entries_section(report)

    def test_an_entry_with_no_exposure_is_given_no_verdict(self):
        # Money owed back is a claim, not a choice between looking and
        # waiting, so it does not carry a verdict.
        entries = (
            make_entry(
                duty_paid=100_000.0,
                declared_value=1_500_000.0,
                correct_value=1_000_000.0,
                correct_duty=80_000.0,
            ),
        )
        report = render(entries)
        assert "verdict" not in entries_section(report)


@pytest.mark.parametrize("number", [1, 2, 3, 4, 5])
def test_the_page_renders_for_any_number_of_entries(number: int):
    """The page does not fall over on an empty or a large book."""
    entries = tuple(
        make_entry(entry_number=f"CE-2025-{index:04d}") for index in range(number)
    )
    report = render(entries)
    assert "POST-CLEARANCE AUDIT EXPOSURE" in report


def test_an_empty_book_still_renders():
    """An empty book is a report, not a crash."""
    report = render(())
    assert "0 entries in the book" in report
    assert "0 of them are exposed to an audit" in report
