"""The report: what the reader sees.

These tests check that the page says what the tool found, and that it
does not say two contradictory things at once. A report that
contradicts itself cannot be checked against a customs file.
"""

from __future__ import annotations

from datetime import date

import pytest

from edg import (
    Document,
    DocumentKind,
    DocumentStatus,
    GapKind,
    Import,
    Policy,
    Shipment,
    assess,
    render_book,
    render_report,
    render_shipment,
    render_shipments,
)

TODAY = date(2025, 12, 1)


def an_import(**overrides) -> Import:
    """An import the shipment draws on."""
    settings = {
        "description": "cotton fabric, greige",
        "entry_number": "IMP-4471",
        "quantity": 20_000.0,
        "imported_on": date(2025, 3, 10),
    }
    settings.update(overrides)
    return Import(**settings)


def a_shipment(shipment_id: str = "S-1", **overrides) -> Shipment:
    """A shipment with a complete file."""
    settings = {
        "shipment_id": shipment_id,
        "description": "cotton fabric, greige",
        "destination": "United States",
        "quantity": 12_000.0,
        "exported_on": date(2025, 8, 15),
        "source_import": an_import(),
        "export_entry_number": "EXP-9001",
        "linked_import_number": "IMP-4471",
        "documents": (
            Document(kind=DocumentKind.EXPORT_ENTRY, status=DocumentStatus.HELD),
            Document(
                kind=DocumentKind.EXIT_CONFIRMATION,
                status=DocumentStatus.HELD,
            ),
            Document(
                kind=DocumentKind.TRANSPORT_DOCUMENT,
                status=DocumentStatus.HELD,
                note="United States",
            ),
        ),
    }
    settings.update(overrides)
    return Shipment(**settings)


def a_policy(**overrides) -> Policy:
    """The business's own assumptions."""
    settings = {
        "claim_window_days": 365,
        "minimum_file_value": 1_000.0,
        "recovery_cost": 250.0,
        "recovery_rate": 0.80,
        "critical_file_value": 20_000.0,
        "high_file_value": 10_000.0,
        "medium_file_value": 2_000.0,
        "as_at": TODAY,
    }
    settings.update(overrides)
    return Policy(**settings)


def one(shipment: Shipment, duty: float = 10_000.0, policy: Policy | None = None):
    """Judge one shipment."""
    policy = policy if policy is not None else a_policy()
    return assess((shipment,), policy, {shipment.shipment_id: duty})[0]


def text_of(assessment) -> str:
    """The block for one shipment, as a string."""
    return "\n".join(render_shipment(assessment, a_policy()))


def _is_the_labelled_row(text: str, label: str) -> list[str]:
    """The rows on the page that carry the given label."""
    return [line for line in text.splitlines() if line.strip().startswith(label)]


def _figure_on(line: str) -> str:
    """The figure on a labelled row."""
    parts = line.split()
    return parts[-1]


class TestTheShipmentBlock:
    """What one shipment's block says."""

    def test_the_block_names_the_shipment(self):
        assert "S-1" in text_of(one(a_shipment()))

    def test_the_block_gives_the_destination(self):
        assert "United States" in text_of(one(a_shipment()))

    def test_the_block_gives_the_export_date(self):
        assert "2025-08-15" in text_of(one(a_shipment()))

    def test_the_block_gives_the_import_entry(self):
        assert "IMP-4471" in text_of(one(a_shipment()))

    def test_the_block_gives_the_export_entry(self):
        assert "EXP-9001" in text_of(one(a_shipment()))

    def test_the_block_says_when_the_window_closes(self):
        assert "2026-08-15" in text_of(one(a_shipment()))

    def test_the_block_gives_the_duty_at_stake(self):
        rows = _is_the_labelled_row(text_of(one(a_shipment())), "duty at stake")
        assert rows
        assert _figure_on(rows[0]) == "10,000.00"

    def test_the_block_says_the_file_is_complete(self):
        assert "COMPLETE" in text_of(one(a_shipment()))

    def test_the_block_says_when_the_file_is_not_complete(self):
        shipment = a_shipment(linked_import_number=None)
        assert "NOT COMPLETE" in text_of(one(shipment))

    def test_the_block_gives_the_net_recovery(self):
        rows = _is_the_labelled_row(text_of(one(a_shipment())), "net recovery")
        assert rows
        assert _figure_on(rows[0]) == "7,800.00"


class TestTheGaps:
    """What the block says about each gap."""

    def test_the_block_names_the_gap(self):
        shipment = a_shipment(linked_import_number=None)
        assert "no_import_linkage" in text_of(one(shipment))

    def test_the_block_gives_the_reason(self):
        shipment = a_shipment(linked_import_number=None)
        assert "does not reference the import entry" in text_of(one(shipment))

    def test_the_block_gives_the_action(self):
        shipment = a_shipment(linked_import_number=None)
        assert "amended" in text_of(one(shipment))

    def test_the_block_shows_every_gap(self):
        # The defect: only the first gap was shown, so a file with
        # three gaps in it sent the reader away with one instruction
        # and left the other two to be found later.
        shipment = a_shipment(
            linked_import_number=None,
            description="something else",
        )
        text = text_of(one(shipment))
        assert "no_import_linkage" in text
        assert "description_mismatch" in text


class TestTheFileAndTheClaim:
    """The paperwork and the timing are two different things."""

    def test_a_closed_window_does_not_say_the_file_is_not_complete(self):
        # The defect: a file with perfect paperwork and a closed
        # window was reported as NOT COMPLETE, which says the
        # paperwork was wrong. It was not. The business was slow.
        shipment = a_shipment(
            exported_on=date(2024, 11, 30),
            source_import=an_import(imported_on=date(2024, 3, 10)),
        )
        text = text_of(one(shipment))
        assert "NOT COMPLETE" not in text
        assert "TOO LATE" in text

    def test_a_closed_window_shows_no_net_recovery(self):
        shipment = a_shipment(
            exported_on=date(2024, 11, 30),
            source_import=an_import(imported_on=date(2024, 3, 10)),
        )
        assert _is_the_labelled_row(text_of(one(shipment)), "net recovery") == []


class TestTheBook:
    """The book at the top of the page."""

    def test_the_book_says_how_many_shipments_there_are(self):
        assessments = assess(
            (a_shipment("S-1"), a_shipment("S-2")),
            a_policy(),
            {"S-1": 10_000.0, "S-2": 5_000.0},
        )
        assert "2 shipments in the book" in render_book(assessments)

    def test_the_book_says_how_many_are_worth_acting_on(self):
        assessments = assess(
            (a_shipment("S-1"), a_shipment("S-2")),
            a_policy(),
            {"S-1": 10_000.0, "S-2": 5_000.0},
        )
        assert "2 of them worth acting on" in render_book(assessments)

    def test_the_book_gives_the_headline(self):
        assessments = assess((a_shipment("S-1"),), a_policy(), {"S-1": 10_000.0})
        assert "7,800.00 of duty can still be drawn back" in render_book(assessments)

    def test_the_book_reports_the_money_waiting_for_work(self):
        shipments = (
            a_shipment("S-1", linked_import_number=None),
            a_shipment(
                "S-2",
                exported_on=date(2024, 11, 30),
                source_import=an_import(imported_on=date(2024, 3, 10)),
            ),
        )
        assessments = assess(
            shipments,
            a_policy(),
            {"S-1": 10_000.0, "S-2": 1_500.0},
        )
        book = render_book(assessments)
        assert "10,000.00 of duty is behind paperwork that has to be put right first" in book

    def test_the_book_reports_the_money_that_is_gone(self):
        shipments = (
            a_shipment("S-1", linked_import_number=None),
            a_shipment(
                "S-2",
                exported_on=date(2024, 11, 30),
                source_import=an_import(imported_on=date(2024, 3, 10)),
            ),
        )
        assessments = assess(
            shipments,
            a_policy(),
            {"S-1": 10_000.0, "S-2": 1_500.0},
        )
        book = render_book(assessments)
        assert "1,500.00 of duty can no longer be claimed at all" in book

    def test_the_book_does_not_call_fixable_money_blocked(self):
        # The defect: every gap counted as blocked money, so the page
        # told the business that money it could still claim was gone
        # for good.
        shipment = a_shipment("S-1", linked_import_number=None)
        assessments = assess((shipment,), a_policy(), {"S-1": 10_000.0})
        book = render_book(assessments)
        assert "can no longer be claimed at all" not in book

    def test_the_book_lists_what_needs_attention(self):
        shipment = a_shipment("S-1", linked_import_number=None)
        assessments = assess((shipment,), a_policy(), {"S-1": 10_000.0})
        assert "WHAT NEEDS ATTENTION" in render_book(assessments)
        assert "S-1" in render_book(assessments)

    def test_the_book_lists_a_shipment_once(self):
        # The defect: one row per gap, so a file with three gaps in it
        # appeared three times in the list.
        shipment = a_shipment(
            "S-1",
            linked_import_number=None,
            description="something else",
        )
        assessments = assess((shipment,), a_policy(), {"S-1": 10_000.0})
        book = render_book(assessments)
        attention = book.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert attention.count("S-1") == 1

    def test_the_book_says_what_to_do(self):
        shipment = a_shipment("S-1", linked_import_number=None)
        assessments = assess((shipment,), a_policy(), {"S-1": 10_000.0})
        assert "WHAT TO DO" in render_book(assessments)

    def test_the_book_shows_every_action(self):
        # The defect: only the first gap's action was shown.
        shipment = a_shipment(
            "S-1",
            linked_import_number=None,
            description="something else",
        )
        assessments = assess((shipment,), a_policy(), {"S-1": 10_000.0})
        book = render_book(assessments)
        todo = book.split("WHAT TO DO")[1].split("WHAT THE GAPS MEAN")[0]
        assert todo.count("S-1") == 2

    def test_the_book_says_the_worst_severity(self):
        shipments = (
            a_shipment("S-1", linked_import_number=None),
            a_shipment("S-2", description="something else"),
        )
        assessments = assess(
            shipments,
            a_policy(),
            {"S-1": 25_000.0, "S-2": 1_200.0},
        )
        assert "the worst of them is critical" in render_book(assessments)

    def test_a_book_with_no_gaps_does_not_list_what_needs_attention(self):
        assessments = assess((a_shipment("S-1"),), a_policy(), {"S-1": 10_000.0})
        book = render_book(assessments)
        assert "WHAT NEEDS ATTENTION" not in book


class TestEveryShipmentIsShown:
    """Nothing is dropped from the page."""

    def test_every_shipment_appears_in_the_report(self):
        shipments = (a_shipment("S-1"), a_shipment("S-2"), a_shipment("S-3"))
        assessments = assess(
            shipments,
            a_policy(),
            {"S-1": 10_000.0, "S-2": 5_000.0, "S-3": 1_000.0},
        )
        text = render_report(assessments, a_policy())
        for shipment in shipments:
            assert shipment.shipment_id in text

    def test_the_report_ends_with_the_shipments(self):
        assessments = assess((a_shipment("S-1"),), a_policy(), {"S-1": 10_000.0})
        assert "THE SHIPMENTS" in render_report(assessments, a_policy())

    def test_the_shipments_render_the_same_blocks(self):
        assessments = assess(
            (a_shipment("S-1"), a_shipment("S-2")),
            a_policy(),
            {"S-1": 10_000.0, "S-2": 5_000.0},
        )
        text = render_shipments(assessments, a_policy())
        assert "S-1" in text
        assert "S-2" in text


class TestTheMeanings:
    """The explanations on the page."""

    def test_the_gaps_are_explained(self):
        assessments = assess((a_shipment("S-1"),), a_policy(), {"S-1": 10_000.0})
        book = render_book(assessments)
        for kind in GapKind:
            assert kind.value in book

    def test_the_severities_are_explained(self):
        assessments = assess((a_shipment("S-1"),), a_policy(), {"S-1": 10_000.0})
        book = render_book(assessments)
        for severity in ("critical", "high", "medium", "low", "none"):
            assert severity in book


class TestThePageDoesNotContradictItself:
    """A page that contradicts itself cannot be checked."""

    def test_the_money_on_the_page_adds_up_to_the_headline(self):
        shipments = (a_shipment("S-1"), a_shipment("S-2"))
        assessments = assess(
            shipments,
            a_policy(),
            {"S-1": 10_000.0, "S-2": 5_000.0},
        )
        expected = sum(
            assessment.net_recovery
            for assessment in assessments
            if assessment.worth_acting
        )
        assert f"{expected:,.2f} of duty can still be drawn back" in render_book(assessments)

    def test_the_money_that_is_gone_is_not_in_the_headline(self):
        shipment = a_shipment(
            "S-1",
            exported_on=date(2024, 11, 30),
            source_import=an_import(imported_on=date(2024, 3, 10)),
        )
        assessments = assess((shipment,), a_policy(), {"S-1": 10_000.0})
        book = render_book(assessments)
        assert "0.00 of duty can still be drawn back" in book

    def test_a_complete_file_is_in_the_headline(self):
        # The defect: a complete file was worth nothing, so the best
        # case never appeared in the headline at all.
        shipment = a_shipment("S-1")
        assessments = assess((shipment,), a_policy(), {"S-1": 10_000.0})
        assert "7,800.00 of duty can still be drawn back" in render_book(assessments)
