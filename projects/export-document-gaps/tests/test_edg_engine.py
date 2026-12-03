"""The judgement: what the tool works out about a file.

These tests check the gaps the tool finds, the money behind them, and
the money that is gone. A file that is wrong in a way the tool does
not see is a claim that gets refused without anybody knowing why.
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
    gap_counts,
    total_at_stake,
    total_awaiting_work,
    total_blocked,
    total_recoverable,
    worst_severity,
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


def a_shipment(**overrides) -> Shipment:
    """A shipment with a complete file."""
    settings = {
        "shipment_id": "S-1",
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


def kinds(assessment) -> list[GapKind]:
    """The kinds of gap found, in order."""
    return [gap.kind for gap in assessment.gaps]


class TestTheCompleteFile:
    """A file with nothing wrong in it."""

    def test_a_complete_file_has_no_gaps(self):
        assert one(a_shipment()).gaps == ()

    def test_a_complete_file_is_complete(self):
        assert one(a_shipment()).file_complete

    def test_a_complete_file_is_worth_acting_on(self):
        assert one(a_shipment(), duty=10_000.0).worth_acting

    def test_a_complete_file_is_worth_money(self):
        # The defect: a complete file reported no recovery at all,
        # because the money was worked out from the gaps and there
        # were none. The best case was worth nothing.
        assessment = one(a_shipment(), duty=10_000.0)
        assert assessment.net_recovery > 0.0

    def test_a_complete_file_is_in_the_headline(self):
        assessment = one(a_shipment(), duty=10_000.0)
        assert total_recoverable((assessment,)) == assessment.net_recovery


class TestTheMissingExportEntry:
    """The export was never declared."""

    def test_no_export_entry_is_found(self):
        shipment = a_shipment(documents=(), export_entry_number=None)
        assert GapKind.NO_EXPORT_ENTRY in kinds(one(shipment))

    def test_no_export_entry_stops_the_other_checks(self):
        # There is no export to confirm, so the exit confirmation is
        # not the next question.
        shipment = a_shipment(documents=(), export_entry_number=None)
        assert GapKind.NO_EXIT_CONFIRMATION not in kinds(one(shipment))

    def test_no_export_entry_says_what_to_do(self):
        shipment = a_shipment(documents=(), export_entry_number=None)
        assert one(shipment).gaps[0].action_text


class TestTheEntryNumber:
    """The export entry cannot be referred to."""

    def test_a_missing_entry_number_is_found(self):
        shipment = a_shipment(export_entry_number=None)
        assert GapKind.NO_EXPORT_ENTRY_NUMBER in kinds(one(shipment))

    def test_a_missing_entry_number_does_not_stop_the_linkage_check(self):
        shipment = a_shipment(export_entry_number=None, linked_import_number=None)
        assert GapKind.NO_IMPORT_LINKAGE in kinds(one(shipment))

    def test_a_correct_linkage_is_not_a_gap_when_the_number_is_missing(self):
        shipment = a_shipment(export_entry_number=None)
        assert GapKind.NO_IMPORT_LINKAGE not in kinds(one(shipment))


class TestTheImportLinkage:
    """The export entry and the import entry have to agree."""

    def test_no_linkage_is_found(self):
        shipment = a_shipment(linked_import_number=None)
        assert GapKind.NO_IMPORT_LINKAGE in kinds(one(shipment))

    def test_the_wrong_linkage_is_found(self):
        shipment = a_shipment(linked_import_number="IMP-0000")
        assert GapKind.WRONG_IMPORT_LINKAGE in kinds(one(shipment))

    def test_the_wrong_linkage_says_which_two(self):
        shipment = a_shipment(linked_import_number="IMP-0000")
        reason = one(shipment).gaps[0].reason_text
        assert "IMP-0000" in reason
        assert "IMP-4471" in reason

    def test_a_correct_linkage_is_not_a_gap(self):
        assert GapKind.WRONG_IMPORT_LINKAGE not in kinds(one(a_shipment()))


class TestTheEvidence:
    """Proof that the goods left."""

    def test_a_missing_exit_confirmation_is_found(self):
        shipment = a_shipment(
            documents=(
                Document(kind=DocumentKind.EXPORT_ENTRY, status=DocumentStatus.HELD),
                Document(
                    kind=DocumentKind.TRANSPORT_DOCUMENT,
                    status=DocumentStatus.HELD,
                    note="United States",
                ),
            )
        )
        assert GapKind.NO_EXIT_CONFIRMATION in kinds(one(shipment))

    def test_a_requested_exit_confirmation_is_not_held(self):
        # The defect: a document that had been asked for and had not
        # arrived was counted as held, so the file was called complete.
        shipment = a_shipment(
            documents=(
                Document(kind=DocumentKind.EXPORT_ENTRY, status=DocumentStatus.HELD),
                Document(
                    kind=DocumentKind.EXIT_CONFIRMATION,
                    status=DocumentStatus.REQUESTED,
                ),
                Document(
                    kind=DocumentKind.TRANSPORT_DOCUMENT,
                    status=DocumentStatus.HELD,
                    note="United States",
                ),
            )
        )
        assert GapKind.NO_EXIT_CONFIRMATION in kinds(one(shipment))

    def test_a_requested_exit_confirmation_says_it_was_asked_for(self):
        shipment = a_shipment(
            documents=(
                Document(kind=DocumentKind.EXPORT_ENTRY, status=DocumentStatus.HELD),
                Document(
                    kind=DocumentKind.EXIT_CONFIRMATION,
                    status=DocumentStatus.REQUESTED,
                ),
                Document(
                    kind=DocumentKind.TRANSPORT_DOCUMENT,
                    status=DocumentStatus.HELD,
                    note="United States",
                ),
            )
        )
        assert "asked for" in one(shipment).gaps[0].reason_text

    def test_a_missing_transport_document_is_found(self):
        shipment = a_shipment(
            documents=(
                Document(kind=DocumentKind.EXPORT_ENTRY, status=DocumentStatus.HELD),
                Document(
                    kind=DocumentKind.EXIT_CONFIRMATION,
                    status=DocumentStatus.HELD,
                ),
            )
        )
        assert GapKind.NO_TRANSPORT_DOCUMENT in kinds(one(shipment))


class TestTheDescription:
    """The two entries have to describe the same goods."""

    def test_a_mismatch_is_found(self):
        shipment = a_shipment(description="cotton greige fabric")
        assert GapKind.DESCRIPTION_MISMATCH in kinds(one(shipment))

    def test_a_mismatch_ignores_case_and_spacing(self):
        shipment = a_shipment(description="Cotton   Fabric, Greige")
        assert GapKind.DESCRIPTION_MISMATCH not in kinds(one(shipment))

    def test_a_mismatch_says_both_descriptions(self):
        shipment = a_shipment(description="cotton greige fabric")
        reason = one(shipment).gaps[0].reason_text
        assert "cotton greige fabric" in reason
        assert "cotton fabric, greige" in reason


class TestTheQuantity:
    """More cannot go out than came in."""

    def test_too_much_is_found(self):
        shipment = a_shipment(quantity=25_000.0)
        assert GapKind.QUANTITY_EXCEEDS_IMPORT in kinds(one(shipment))

    def test_the_same_quantity_is_not_a_gap(self):
        shipment = a_shipment(quantity=20_000.0)
        assert GapKind.QUANTITY_EXCEEDS_IMPORT not in kinds(one(shipment))

    def test_too_much_says_both_figures(self):
        shipment = a_shipment(quantity=25_000.0)
        reason = one(shipment).gaps[0].reason_text
        assert "25,000.00" in reason
        assert "20,000.00" in reason


class TestTheDates:
    """The export cannot precede the import."""

    def test_an_export_before_its_import_is_found(self):
        shipment = a_shipment(exported_on=date(2025, 1, 1))
        assert GapKind.EXPORT_BEFORE_IMPORT in kinds(one(shipment))

    def test_an_export_on_the_day_of_the_import_is_not_a_gap(self):
        shipment = a_shipment(exported_on=date(2025, 3, 10))
        assert GapKind.EXPORT_BEFORE_IMPORT not in kinds(one(shipment))

    def test_an_export_before_its_import_says_the_two_dates(self):
        shipment = a_shipment(exported_on=date(2025, 1, 1))
        reason = one(shipment).gaps[0].reason_text
        assert "2025-01-01" in reason
        assert "2025-03-10" in reason


class TestTheWindow:
    """The claim has to be made in time."""

    def test_a_closed_window_is_found(self):
        shipment = a_shipment(
            exported_on=date(2024, 11, 30),
            source_import=an_import(imported_on=date(2024, 3, 10)),
        )
        assert GapKind.OUTSIDE_CLAIM_WINDOW in kinds(one(shipment))

    def test_an_open_window_is_not_a_gap(self):
        shipment = a_shipment(exported_on=date(2025, 11, 30))
        assert GapKind.OUTSIDE_CLAIM_WINDOW not in kinds(one(shipment))

    def test_a_closed_window_says_when_it_closed(self):
        shipment = a_shipment(
            exported_on=date(2024, 11, 30),
            source_import=an_import(imported_on=date(2024, 3, 10)),
        )
        reason = one(shipment).gaps[0].reason_text
        assert "2025-11-30" in reason

    def test_the_deadline_is_the_export_plus_the_window(self):
        shipment = a_shipment(exported_on=date(2025, 8, 15))
        assert one(shipment).claim_deadline == date(2026, 8, 15)

    def test_the_window_comes_from_the_policy(self):
        shipment = a_shipment(exported_on=date(2025, 8, 15))
        policy = a_policy(claim_window_days=30)
        assert one(shipment, policy=policy).claim_deadline == date(2025, 9, 14)


class TestTheCertificate:
    """Some schemes need a certificate of origin."""

    def test_a_missing_certificate_is_found(self):
        shipment = a_shipment(needs_certificate_of_origin=True)
        assert GapKind.MISSING_CERTIFICATE_OF_ORIGIN in kinds(one(shipment))

    def test_a_held_certificate_is_not_a_gap(self):
        shipment = a_shipment(
            needs_certificate_of_origin=True,
            documents=(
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
                Document(
                    kind=DocumentKind.CERTIFICATE_OF_ORIGIN,
                    status=DocumentStatus.HELD,
                ),
            ),
        )
        assert GapKind.MISSING_CERTIFICATE_OF_ORIGIN not in kinds(one(shipment))

    def test_a_certificate_is_not_needed_when_the_scheme_does_not_want_one(self):
        assert GapKind.MISSING_CERTIFICATE_OF_ORIGIN not in kinds(one(a_shipment()))


class TestTheDestination:
    """The two documents have to agree on where the goods went."""

    def test_a_mismatch_is_found(self):
        shipment = a_shipment(
            documents=(
                Document(kind=DocumentKind.EXPORT_ENTRY, status=DocumentStatus.HELD),
                Document(
                    kind=DocumentKind.EXIT_CONFIRMATION,
                    status=DocumentStatus.HELD,
                ),
                Document(
                    kind=DocumentKind.TRANSPORT_DOCUMENT,
                    status=DocumentStatus.HELD,
                    note="Thailand",
                ),
            )
        )
        assert GapKind.DESTINATION_MISMATCH in kinds(one(shipment))

    def test_the_same_destination_is_not_a_gap(self):
        assert GapKind.DESTINATION_MISMATCH not in kinds(one(a_shipment()))


class TestTheMoney:
    """What the gaps are worth."""

    def test_a_fixable_gap_still_leaves_money_behind_it(self):
        # The defect: a gap that could be fixed took the whole figure
        # to nothing, so the tool told the business there was nothing
        # to win when there was the whole of the duty.
        shipment = a_shipment(linked_import_number=None)
        assessment = one(shipment, duty=10_000.0)
        assert assessment.net_recovery > 0.0

    def test_a_closed_window_leaves_no_money(self):
        # The one gap that cannot be fixed does take the money away,
        # because the money really is gone.
        shipment = a_shipment(
            exported_on=date(2024, 11, 30),
            source_import=an_import(imported_on=date(2024, 3, 10)),
        )
        assert one(shipment, duty=10_000.0).net_recovery == 0.0

    def test_the_cost_of_the_work_is_taken_off(self):
        shipment = a_shipment(linked_import_number=None)
        assessment = one(shipment, duty=10_000.0)
        assert assessment.net_recovery == pytest.approx((10_000.0 - 250.0) * 0.80)

    def test_the_failure_rate_is_taken_off(self):
        # The defect: the rate was not applied, so the tool promised
        # the whole of the duty less the cost of the work, and the
        # business went to the claim expecting money that would not
        # arrive. The figure must be the duty less the cost, at the
        # rate -- so two rates have to give two different answers.
        shipment = a_shipment(linked_import_number=None)
        at_eighty = one(shipment, duty=10_000.0)
        at_half = one(shipment, duty=10_000.0, policy=a_policy(recovery_rate=0.50))
        assert at_eighty.net_recovery == pytest.approx((10_000.0 - 250.0) * 0.80)
        assert at_half.net_recovery == pytest.approx((10_000.0 - 250.0) * 0.50)
        assert at_eighty.net_recovery > at_half.net_recovery

    def test_a_shipment_with_no_duty_is_worth_nothing(self):
        assert one(a_shipment(), duty=0.0).net_recovery == 0.0


class TestTheBlocked:
    """The money that is gone for good."""

    def test_only_the_unfixable_money_is_blocked(self):
        # The defect: every gap counted as blocked money, so the tool
        # told the business that forty thousand dollars of duty could
        # never be claimed when nearly all of it could.
        shipments = (
            a_shipment(shipment_id="S-1", linked_import_number=None),
            a_shipment(
                shipment_id="S-2",
                exported_on=date(2024, 11, 30),
                source_import=an_import(imported_on=date(2024, 3, 10)),
            ),
        )
        assessments = assess(
            shipments,
            a_policy(),
            {"S-1": 10_000.0, "S-2": 1_500.0},
        )
        assert total_blocked(assessments) == 1_500.0

    def test_the_money_waiting_for_work_is_counted_separately(self):
        shipments = (
            a_shipment(shipment_id="S-1", linked_import_number=None),
            a_shipment(
                shipment_id="S-2",
                exported_on=date(2024, 11, 30),
                source_import=an_import(imported_on=date(2024, 3, 10)),
            ),
        )
        assessments = assess(
            shipments,
            a_policy(),
            {"S-1": 10_000.0, "S-2": 1_500.0},
        )
        assert total_awaiting_work(assessments) == 10_000.0

    def test_the_blocked_money_is_not_in_the_recoverable_money(self):
        shipment = a_shipment(
            exported_on=date(2024, 11, 30),
            source_import=an_import(imported_on=date(2024, 3, 10)),
        )
        assessment = one(shipment, duty=10_000.0)
        assert total_recoverable((assessment,)) == 0.0

    def test_the_total_at_stake_is_everything(self):
        shipments = (
            a_shipment(shipment_id="S-1"),
            a_shipment(shipment_id="S-2"),
        )
        assessments = assess(shipments, a_policy(), {"S-1": 10_000.0, "S-2": 5_000.0})
        assert total_at_stake(assessments) == 15_000.0


class TestTheThreshold:
    """The business decides what is worth doing."""

    def test_a_file_below_the_threshold_is_not_worth_acting_on(self):
        assessment = one(a_shipment(), duty=500.0)
        assert not assessment.worth_acting

    def test_a_file_below_the_threshold_is_still_reported(self):
        # The threshold decides whether to work on a file, not whether
        # it exists. A gap is a gap however little is behind it.
        shipment = a_shipment(linked_import_number=None)
        assessment = one(shipment, duty=500.0)
        assert assessment.gaps

    def test_the_threshold_does_not_change_the_gaps(self):
        shipment = a_shipment(linked_import_number=None)
        small = one(shipment, duty=500.0)
        large = one(shipment, duty=50_000.0)
        assert kinds(small) == kinds(large)

    def test_a_file_below_the_threshold_is_not_in_the_headline(self):
        assessment = one(a_shipment(), duty=500.0)
        assert total_recoverable((assessment,)) == 0.0


class TestTheSeverity:
    """How much the gaps matter."""

    def test_a_file_with_no_gaps_has_no_severity(self):
        from edg import Severity

        assert worst_severity((one(a_shipment()),)) is Severity.NONE

    def test_the_severity_follows_the_money(self):
        # The defect: severity was worked out from the money alone, so
        # a file with a lot of duty behind it and a file with a little
        # were reported the same way, and the reader had no way to
        # tell which one to open first. Each band has to be its own
        # band: dropping any one of them collapses two different
        # sizes of problem into one.
        from edg import Severity

        shipment = a_shipment(linked_import_number=None)

        def severity_of(duty: float):
            assessed = assess(
                (shipment,), a_policy(), {shipment.shipment_id: duty}
            )[0]
            return assessed.gaps[0].severity

        assert severity_of(25_000.0) is Severity.CRITICAL
        assert severity_of(15_000.0) is Severity.HIGH
        assert severity_of(5_000.0) is Severity.MEDIUM
        assert severity_of(1_200.0) is Severity.LOW

    def test_a_closed_window_outranks_a_fixable_gap(self):
        # The defect: severity was worked out from the money alone, so
        # a closed window on a small shipment ranked below a wrong
        # description on an even smaller one. The money behind a
        # closed window is gone for good, and that is worse.
        from edg import Severity

        fatal = assess(
            (
                a_shipment(
                    shipment_id="S-1",
                    exported_on=date(2024, 11, 30),
                    source_import=an_import(imported_on=date(2024, 3, 10)),
                ),
            ),
            a_policy(),
            {"S-1": 1_500.0},
        )[0]
        fixable = assess(
            (a_shipment(shipment_id="S-2", description="something else"),),
            a_policy(),
            {"S-2": 1_200.0},
        )[0]
        assert fatal.gaps[0].severity is Severity.HIGH
        assert fixable.gaps[0].severity is Severity.LOW

    def test_every_gap_on_a_shipment_has_the_same_severity(self):
        shipment = a_shipment(linked_import_number=None, description="other")
        assessment = one(shipment, duty=25_000.0)
        severities = {gap.severity for gap in assessment.gaps}
        assert len(severities) == 1


class TestTheBook:
    """The figures across the whole book."""

    def test_the_book_counts_the_gaps(self):
        shipment = a_shipment(linked_import_number=None)
        assessment = one(shipment)
        assert gap_counts((assessment,)) == {GapKind.NO_IMPORT_LINKAGE: 1}

    def test_the_book_counts_each_kind(self):
        shipment = a_shipment(linked_import_number=None)
        assessment = one(shipment)
        counts = gap_counts((assessment,))
        assert counts[GapKind.NO_IMPORT_LINKAGE] == 1

    def test_an_empty_book_has_no_gaps(self):
        assert gap_counts(()) == {}


class TestTheFileAndTheClaim:
    """The paperwork and the timing are two different things."""

    def test_a_closed_window_leaves_the_file_complete(self):
        # The defect: a file with perfect paperwork and a closed
        # window was reported as not complete, which says the
        # paperwork was wrong. It was not. The business was slow.
        shipment = a_shipment(
            exported_on=date(2024, 11, 30),
            source_import=an_import(imported_on=date(2024, 3, 10)),
        )
        assert one(shipment).file_complete

    def test_a_missing_document_leaves_the_file_incomplete(self):
        shipment = a_shipment(linked_import_number=None)
        assert not one(shipment).file_complete

    def test_a_complete_file_has_no_gaps_at_all(self):
        assessment = one(a_shipment())
        assert assessment.file_complete
        assert assessment.gaps == ()


class TestThePolicy:
    """The policy has to make sense."""

    def test_a_window_of_no_days_is_refused(self):
        with pytest.raises(ValueError):
            a_policy(claim_window_days=0)

    def test_a_recovery_rate_above_one_is_refused(self):
        with pytest.raises(ValueError):
            a_policy(recovery_rate=1.5)

    def test_a_negative_cost_is_refused(self):
        with pytest.raises(ValueError):
            a_policy(recovery_cost=-1.0)


class TestTheBookWithoutAnImport:
    """A shipment with no import behind it."""

    def test_a_shipment_with_no_import_has_no_gaps(self):
        # There is no import, so there is nothing to check the
        # paperwork against and nothing to claim.
        shipment = a_shipment(source_import=None)
        assert one(shipment).gaps == ()
