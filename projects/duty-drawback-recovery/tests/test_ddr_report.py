"""The report: what the reader sees.

These tests check that the page says what the tool found, and that it
does not say two contradictory things at once. A report that
contradicts itself cannot be checked against a customs bill.
"""

from __future__ import annotations

from datetime import date

import pytest

from ddr import (
    Claim,
    DrawbackBasis,
    Export,
    Import,
    Policy,
    assess,
    render_book,
    render_exposures,
    render_recovery,
    render_report,
)

TODAY = date(2025, 12, 1)


def an_import(duty_paid: float = 10_000.0, description: str = "widgets") -> Import:
    """An import with duty paid on it."""
    return Import(
        description=description,
        tariff_code="8481.80",
        origin="China",
        value=100_000.0,
        duty_paid=duty_paid,
        imported_on=date(2025, 1, 1),
    )


def an_export(
    export_id: str = "E-1",
    source_import: Import | None = None,
    share_used: float = 1.0,
    basis: DrawbackBasis = DrawbackBasis.MANUFACTURING,
    exported_on: date | None = None,
    with_import: bool = True,
) -> Export:
    """An export drawing on an import."""
    if with_import and source_import is None:
        source_import = an_import()
    return Export(
        export_id=export_id,
        description="things",
        destination="United States",
        value=50_000.0,
        basis=basis,
        source_import=source_import if with_import else None,
        share_used=share_used,
        exported_on=exported_on if exported_on is not None else date(2025, 6, 1),
    )


def a_policy(**overrides) -> Policy:
    """The business's own assumptions."""
    settings = {
        "minimum_recovery_value": 1_000.0,
        "recovery_cost": 500.0,
        "recovery_rate": 0.80,
        "critical_recovery_value": 10_000.0,
        "high_recovery_value": 5_000.0,
        "medium_recovery_value": 2_000.0,
        "as_at": TODAY,
    }
    settings.update(overrides)
    return Policy(**settings)


def one(export: Export, claim: Claim | None = None, policy: Policy | None = None):
    """Judge one export."""
    policy = policy if policy is not None else a_policy()
    claims = {export.export_id: claim} if claim is not None else None
    return assess((export,), policy, claims)[0]


def text_of(recovery) -> str:
    """The block for one export, as a string."""
    return "\n".join(render_recovery(recovery))


def _is_the_labelled_row(line: str, label: str) -> list[str]:
    """The rows on the page that carry the given label."""
    return [line for line in line.splitlines() if line.strip().startswith(label)]


def _figure_on(line: str) -> str:
    """The figure on a labelled row."""
    parts = line.split()
    return parts[-1]


class TestTheShipmentBlock:
    """What one export's block says."""

    def test_the_block_names_the_export(self):
        export = an_export("E-1")
        assert "E-1" in text_of(one(export))

    def test_the_block_gives_the_status(self):
        export = an_export()
        assert "recoverable" in text_of(one(export))

    def test_the_block_gives_the_severity(self):
        export = an_export()
        assert "high" in text_of(one(export))

    def test_the_block_gives_the_basis(self):
        export = an_export(basis=DrawbackBasis.UNUSED_MERCHANDISE)
        assert "unused_merchandise" in text_of(one(export))

    def test_the_block_gives_the_share_used(self):
        export = an_export(share_used=0.4)
        assert "40.0%" in text_of(one(export))

    def test_the_block_gives_the_refund_rate(self):
        export = an_export(basis=DrawbackBasis.UNUSED_MERCHANDISE)
        assert "99.0%" in text_of(one(export))

    def test_the_block_names_the_import(self):
        export = an_export(source_import=an_import(description="cotton fabric"))
        assert "cotton fabric" in text_of(one(export))

    def test_the_block_gives_the_reason(self):
        export = an_export()
        assert "The goods were exported" in text_of(one(export))

    def test_the_block_gives_the_action(self):
        export = an_export()
        assert "WHAT TO DO" in text_of(one(export))


class TestTheDuties:
    """The money on the page."""

    def test_the_block_shows_the_duty_paid_on_the_import(self):
        export = an_export(source_import=an_import(duty_paid=10_000.0))
        rows = _is_the_labelled_row(text_of(one(export)), "duty paid on import")
        assert rows
        assert _figure_on(rows[0]) == "10,000.00"

    def test_the_block_shows_the_duty_claimed(self):
        export = an_export(source_import=an_import(duty_paid=10_000.0), share_used=0.4)
        rows = _is_the_labelled_row(text_of(one(export)), "duty claimed")
        assert rows
        assert _figure_on(rows[0]) == "4,000.00"

    def test_the_block_shows_the_duty_that_may_be_claimed(self):
        export = an_export(source_import=an_import(duty_paid=10_000.0))
        rows = _is_the_labelled_row(text_of(one(export)), "duty allowed")
        assert rows
        assert _figure_on(rows[0]) == "10,000.00"

    def test_the_block_shows_the_duty_that_comes_back(self):
        export = an_export(source_import=an_import(duty_paid=10_000.0))
        rows = _is_the_labelled_row(text_of(one(export)), "duty recoverable")
        assert rows
        assert _figure_on(rows[0]) == "10,000.00"

    def test_the_block_shows_the_net_recovery(self):
        export = an_export(source_import=an_import(duty_paid=10_000.0))
        rows = _is_the_labelled_row(text_of(one(export)), "net recovery")
        assert rows
        assert _figure_on(rows[0]) == "7,600.00"

    def test_the_retention_is_visible_in_the_figures(self):
        # The defect: the unused merchandise scheme keeps a retention,
        # and a page that showed the full duty as recoverable
        # over-promised by that much on every claim.
        export = an_export(
            source_import=an_import(duty_paid=10_000.0),
            basis=DrawbackBasis.UNUSED_MERCHANDISE,
        )
        text = text_of(one(export))
        claimed = _figure_on(_is_the_labelled_row(text, "duty claimed")[0])
        recoverable = _figure_on(_is_the_labelled_row(text, "duty recoverable")[0])
        assert float(claimed.replace(",", "")) > float(recoverable.replace(",", ""))

    def test_an_export_with_nothing_to_recover_shows_no_net_recovery_row(self):
        export = an_export(source_import=an_import(duty_paid=0.0))
        assert _is_the_labelled_row(text_of(one(export)), "net recovery") == []

    def test_the_over_claim_is_shown(self):
        shared = an_import(duty_paid=10_000.0)
        recoveries = assess(
            (an_export("E-1", shared), an_export("E-2", shared)),
            a_policy(),
        )
        rows = _is_the_labelled_row(text_of(recoveries[1]), "over-claimed")
        assert rows
        assert _figure_on(rows[0]) == "10,000.00"


class TestTheDebts:
    """What the business owes, and what it cannot get."""

    def test_an_expired_claim_shows_no_net_recovery(self):
        export = an_export(exported_on=date(2020, 6, 1))
        assert _is_the_labelled_row(text_of(one(export)), "net recovery") == []

    def test_an_export_with_no_duty_paid_shows_no_net_recovery(self):
        export = an_export(source_import=an_import(duty_paid=0.0))
        assert _is_the_labelled_row(text_of(one(export)), "net recovery") == []


class TestTheBook:
    """The book at the top of the page."""

    def test_the_book_says_how_many_exports_there_are(self):
        recoveries = assess((an_export("E-1"), an_export("E-2")), a_policy())
        assert "2 exports in the book" in render_book(recoveries)

    def test_the_book_says_how_many_are_worth_acting_on(self):
        recoveries = assess((an_export("E-1"), an_export("E-2")), a_policy())
        assert "2 of them worth acting on" in render_book(recoveries)

    def test_the_book_gives_the_headline(self):
        recoveries = assess((an_export("E-1"),), a_policy())
        assert "7,600.00 of duty can still be drawn back" in render_book(recoveries)

    def test_the_book_gives_the_in_flight_total(self):
        export = an_export()
        recoveries = assess(
            (export,),
            a_policy(),
            {"E-1": Claim(filed_on=date(2025, 7, 1))},
        )
        assert "7,600.00 has been claimed and is in flight" in render_book(recoveries)

    def test_a_book_with_nothing_in_flight_does_not_mention_it(self):
        recoveries = assess((an_export("E-1"),), a_policy())
        book = render_book(recoveries)
        assert "has been claimed and is in flight" not in book

    def test_the_book_reports_the_duty_claimed_more_than_once(self):
        shared = an_import(duty_paid=10_000.0)
        recoveries = assess(
            (an_export("E-1", shared), an_export("E-2", shared)),
            a_policy(),
        )
        assert "10,000.00 of duty has been claimed more than once" in render_book(recoveries)

    def test_the_book_says_the_worst_severity(self):
        recoveries = assess(
            (
                an_export("E-1", an_import(duty_paid=20_000.0)),
                an_export("E-2", an_import(duty_paid=2_000.0)),
            ),
            a_policy(),
        )
        assert "the worst of them is critical" in render_book(recoveries)

    def test_the_book_lists_what_needs_attention(self):
        recoveries = assess((an_export("E-1"),), a_policy())
        assert "WHAT NEEDS ATTENTION" in render_book(recoveries)
        assert "E-1" in render_book(recoveries)

    def test_the_book_says_what_to_do(self):
        recoveries = assess((an_export("E-1"),), a_policy())
        assert "WHAT TO DO" in render_book(recoveries)

    def test_the_book_does_not_list_a_claim_that_is_in_flight(self):
        export = an_export()
        recoveries = assess(
            (export,),
            a_policy(),
            {"E-1": Claim(filed_on=date(2025, 7, 1))},
        )
        book = render_book(recoveries)
        attention = book.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "E-1" not in attention

    def test_an_empty_book_says_nothing_needs_attention(self):
        assert "Nothing." in render_book(())


class TestEveryExportIsShown:
    """Nothing is dropped from the page."""

    def test_every_export_appears_in_the_report(self):
        exports = (an_export("E-1"), an_export("E-2"), an_export("E-3"))
        recoveries = assess(exports, a_policy())
        text = render_report(recoveries)
        for export in exports:
            assert export.export_id in text

    def test_the_report_ends_with_the_exports(self):
        recoveries = assess((an_export("E-1"),), a_policy())
        assert "THE EXPORTS" in render_report(recoveries)

    def test_the_exposures_render_the_same_blocks(self):
        recoveries = assess((an_export("E-1"), an_export("E-2")), a_policy())
        text = render_exposures(recoveries)
        assert "E-1" in text
        assert "E-2" in text


class TestTheMeanings:
    """The explanations on the page."""

    def test_the_statuses_are_explained(self):
        recoveries = assess((an_export("E-1"),), a_policy())
        book = render_book(recoveries)
        for status in (
            "recovered",
            "recoverable",
            "recoverable_claimed",
            "appealable",
            "appealable_appealed",
            "no_source_import",
            "no_duty_paid",
            "expired",
        ):
            assert status in book

    def test_the_severities_are_explained(self):
        recoveries = assess((an_export("E-1"),), a_policy())
        book = render_book(recoveries)
        for severity in ("critical", "high", "medium", "low", "none"):
            assert severity in book


class TestThePageDoesNotContradictItself:
    """A page that contradicts itself cannot be checked."""

    def test_the_action_does_not_ask_for_a_claim_the_window_has_closed(self):
        # The defect: the page told the business to file a claim for an
        # export whose window had closed four years earlier.
        export = an_export(exported_on=date(2020, 6, 1))
        text = text_of(one(export))
        assert "File the" not in text

    def test_the_action_does_not_ask_for_a_claim_on_an_expired_claim(self):
        export = an_export(exported_on=date(2024, 1, 1))
        recovery = one(export, Claim(filed_on=date(2025, 6, 1), allowed=True))
        assert "File the" not in text_of(recovery)

    def test_the_action_does_not_ask_for_duty_that_was_never_paid(self):
        export = an_export(source_import=an_import(duty_paid=0.0))
        assert "File the" not in text_of(one(export))

    def test_the_action_does_not_ask_for_duty_there_is_no_import_for(self):
        export = an_export(with_import=False)
        assert "File the" not in text_of(one(export))

    def test_the_action_does_not_ask_for_a_claim_that_was_allowed(self):
        export = an_export()
        recovery = one(export, Claim(filed_on=date(2025, 7, 1), allowed=True))
        assert "File the" not in text_of(recovery)

    def test_the_money_on_the_page_adds_up_to_the_headline(self):
        exports = (
            an_export("E-1", an_import(duty_paid=10_000.0)),
            an_export("E-2", an_import(duty_paid=20_000.0)),
        )
        recoveries = assess(exports, a_policy())
        expected = sum(recovery.net_recovery for recovery in recoveries)
        assert f"{expected:,.2f} of duty can still be drawn back" in render_book(recoveries)

    def test_the_headline_does_not_count_the_money_that_is_in_flight(self):
        export = an_export()
        recoveries = assess(
            (export,),
            a_policy(),
            {"E-1": Claim(filed_on=date(2025, 7, 1))},
        )
        assert "7,600.00 of duty can still be drawn back" not in render_book(recoveries)

    def test_the_duty_claimed_twice_is_not_in_the_headline(self):
        shared = an_import(duty_paid=10_000.0)
        recoveries = assess(
            (an_export("E-1", shared), an_export("E-2", shared)),
            a_policy(),
        )
        book = render_book(recoveries)
        # Only the first claim on the import is money.
        assert "7,600.00 of duty can still be drawn back" in book
