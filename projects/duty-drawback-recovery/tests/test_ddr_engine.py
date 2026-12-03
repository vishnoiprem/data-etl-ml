"""The engine: where each export stands, and what it is worth.

These tests pin the behaviour that was wrong while the tool was being
built. Each one names the defect it guards against, so that a failure
says what broke rather than only that something did.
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
    Severity,
    Status,
    assess,
    total_claimed,
    total_in_flight,
    total_over_claimed,
    total_recoverable,
    worst_severity,
)

#: The date the book is judged as at. Fixed, so that the tests do not
#: change with the wall clock.
TODAY = date(2025, 12, 1)


def an_import(
    duty_paid: float = 10_000.0,
    description: str = "widgets",
    value: float = 100_000.0,
) -> Import:
    """An import with duty paid on it."""
    return Import(
        description=description,
        tariff_code="8481.80",
        origin="China",
        value=value,
        duty_paid=duty_paid,
        imported_on=date(2025, 1, 1),
    )


def an_export(
    export_id: str = "E-1",
    source_import: Import | None = None,
    share_used: float = 1.0,
    basis: DrawbackBasis = DrawbackBasis.MANUFACTURING,
    exported_on: date | None = None,
    value: float = 50_000.0,
    with_import: bool = True,
) -> Export:
    """An export drawing on an import.

    Pass ``with_import=False`` for an export that names no import at
    all, which is the case where there is nothing to draw back.
    """
    if with_import and source_import is None:
        source_import = an_import()
    return Export(
        export_id=export_id,
        description="things",
        destination="United States",
        value=value,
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


class TestTheStatus:
    """Where an export stands."""

    def test_an_export_with_no_import_has_nothing_to_draw_back(self):
        recovery = one(an_export(with_import=False))
        assert recovery.status is Status.NO_SOURCE_IMPORT

    def test_an_export_with_no_import_is_not_recoverable(self):
        recovery = one(an_export(with_import=False))
        assert recovery.status is not Status.RECOVERABLE
        assert recovery.net_recovery == 0.0

    def test_an_import_with_no_duty_paid_has_nothing_to_draw_back(self):
        # The defect: an import on which no duty was paid was reported
        # as recoverable, which put a claim on the page for money that
        # does not exist.
        recovery = one(an_export(source_import=an_import(duty_paid=0.0)))
        assert recovery.status is Status.NO_DUTY_PAID

    def test_an_import_with_no_duty_paid_is_not_recoverable(self):
        recovery = one(an_export(source_import=an_import(duty_paid=0.0)))
        assert recovery.status is not Status.RECOVERABLE
        assert recovery.net_recovery == 0.0

    def test_an_export_with_duty_paid_is_recoverable(self):
        recovery = one(an_export())
        assert recovery.status is Status.RECOVERABLE

    def test_a_claim_that_was_allowed_has_been_recovered(self):
        recovery = one(
            an_export(),
            Claim(filed_on=date(2025, 7, 1), allowed=True),
        )
        assert recovery.status is Status.RECOVERED

    def test_a_claim_that_was_refused_can_be_appealed(self):
        recovery = one(
            an_export(),
            Claim(filed_on=date(2025, 7, 1), allowed=False),
        )
        assert recovery.status is Status.APPEALABLE

    def test_a_refusal_that_was_appealed_is_in_flight(self):
        recovery = one(
            an_export(),
            Claim(filed_on=date(2025, 7, 1), allowed=False, appealed=True),
        )
        assert recovery.status is Status.APPEALABLE_APPEALED


class TestTheWindow:
    """Whether a claim can still be made."""

    def test_a_claim_filed_after_the_window_is_expired(self):
        recovery = one(
            an_export(exported_on=date(2024, 1, 1)),
            Claim(filed_on=date(2025, 6, 1), allowed=True),
        )
        assert recovery.status is Status.EXPIRED

    def test_a_claim_filed_after_the_window_is_worth_nothing(self):
        # The defect: an expired claim still reported a net recovery,
        # which sent the business to work a claim the authority would
        # refuse.
        recovery = one(
            an_export(exported_on=date(2024, 1, 1)),
            Claim(filed_on=date(2025, 6, 1), allowed=True),
        )
        assert recovery.net_recovery == 0.0

    def test_a_claim_filed_inside_the_window_is_not_expired(self):
        recovery = one(
            an_export(exported_on=date(2025, 1, 1)),
            Claim(filed_on=date(2025, 3, 1), allowed=True),
        )
        assert recovery.status is Status.RECOVERED

    def test_a_window_that_has_closed_with_no_claim_is_expired(self):
        # The defect: an export whose window had closed and which was
        # never claimed was reported as recoverable, with an action
        # telling the business to file a claim that would be refused.
        recovery = one(an_export(exported_on=date(2020, 6, 1)))
        assert recovery.status is Status.EXPIRED

    def test_a_window_that_has_closed_with_no_claim_is_worth_nothing(self):
        recovery = one(an_export(exported_on=date(2020, 6, 1)))
        assert recovery.net_recovery == 0.0

    def test_a_closed_window_does_not_ask_for_a_claim(self):
        recovery = one(an_export(exported_on=date(2020, 6, 1)))
        assert "Nothing to do" in recovery.action_text

    def test_a_closed_window_says_when_it_closed(self):
        recovery = one(an_export(exported_on=date(2020, 6, 1)))
        assert "2021-06-01" in recovery.reason_text

    def test_the_window_is_judged_against_the_date_the_book_is_asked_for(self):
        policy = a_policy(as_at=date(2021, 1, 1))
        recovery = one(
            an_export(exported_on=date(2020, 6, 1)),
            policy=policy,
        )
        assert recovery.status is Status.RECOVERABLE

    def test_without_a_date_the_window_cannot_be_judged(self):
        # No date to judge against means no window to run. The
        # shipment is real and the reader is better served by a number
        # to check than by silence.
        recovery = one(an_export(exported_on=date(2020, 6, 1)), policy=a_policy(as_at=None))
        assert recovery.status is Status.RECOVERABLE


class TestTheMoney:
    """What the duty comes back as."""

    def test_the_claim_is_the_duty_paid_times_the_share(self):
        recovery = one(an_export(source_import=an_import(duty_paid=10_000.0), share_used=0.4))
        assert recovery.duty_claimed == pytest.approx(4_000.0)

    def test_the_recovery_is_the_duty_after_the_scheme_rate(self):
        recovery = one(
            an_export(
                source_import=an_import(duty_paid=10_000.0),
                basis=DrawbackBasis.UNUSED_MERCHANDISE,
            )
        )
        assert recovery.duty_recoverable == pytest.approx(9_900.0)

    def test_the_unused_merchandise_scheme_keeps_a_retention(self):
        # The defect: the scheme refunds most of the duty, not all of
        # it. Refunding the whole of it over-promised by the
        # retention on every claim.
        recovery = one(
            an_export(
                source_import=an_import(duty_paid=10_000.0),
                basis=DrawbackBasis.UNUSED_MERCHANDISE,
            )
        )
        assert recovery.duty_recoverable < 10_000.0

    def test_the_manufacturing_scheme_refunds_the_duty_paid(self):
        recovery = one(
            an_export(
                source_import=an_import(duty_paid=10_000.0),
                basis=DrawbackBasis.MANUFACTURING,
            )
        )
        assert recovery.duty_recoverable == pytest.approx(10_000.0)

    def test_the_substitution_scheme_refunds_the_duty_paid(self):
        recovery = one(
            an_export(
                source_import=an_import(duty_paid=10_000.0),
                basis=DrawbackBasis.SUBSTITUTION,
            )
        )
        assert recovery.duty_recoverable == pytest.approx(10_000.0)

    def test_the_claim_is_bounded_by_the_duty_actually_paid(self):
        # The defect: the claim was computed from the rate rather than
        # from the bill, so an import that was relieved of duty at the
        # border promised money it had never paid.
        recovery = one(an_export(source_import=an_import(duty_paid=1_000.0)))
        assert recovery.duty_claimed == pytest.approx(1_000.0)

    def test_a_share_above_one_is_refused(self):
        # A share above one would let an export draw back more duty
        # than was ever paid on the import it names.
        with pytest.raises(ValueError):
            an_export(source_import=an_import(duty_paid=10_000.0), share_used=2.0)

    def test_the_net_recovery_takes_off_the_cost_of_claiming(self):
        recovery = one(an_export(source_import=an_import(duty_paid=10_000.0)))
        assert recovery.net_recovery == pytest.approx((10_000.0 - 500.0) * 0.80)

    def test_the_net_recovery_takes_off_the_share_of_claims_that_fail(self):
        recovery = one(an_export(source_import=an_import(duty_paid=10_000.0)))
        expected = (10_000.0 - 500.0) * 0.80
        assert recovery.net_recovery == pytest.approx(expected)

    def test_a_claim_that_costs_more_than_it_returns_is_worth_nothing(self):
        recovery = one(
            an_export(source_import=an_import(duty_paid=10_000.0)),
            policy=a_policy(recovery_cost=20_000.0),
        )
        assert recovery.net_recovery == 0.0

    def test_a_claim_that_is_never_allowed_is_worth_nothing(self):
        recovery = one(
            an_export(source_import=an_import(duty_paid=10_000.0)),
            policy=a_policy(recovery_rate=0.0),
        )
        assert recovery.net_recovery == 0.0


class TestTheDutyPool:
    """The duty on an import can only be drawn back once."""

    def test_two_exports_cannot_claim_the_same_duty_twice(self):
        # The defect: two exports each claiming the whole of one
        # import reported twice the duty as recoverable, and the
        # business would have had the whole claim refused.
        shared = an_import(duty_paid=10_000.0)
        recoveries = assess(
            (an_export("E-1", shared), an_export("E-2", shared)),
            a_policy(),
        )
        assert recoveries[0].duty_allowed == pytest.approx(10_000.0)
        assert recoveries[1].duty_allowed == pytest.approx(0.0)

    def test_the_excess_is_reported_as_an_over_claim(self):
        shared = an_import(duty_paid=10_000.0)
        recoveries = assess(
            (an_export("E-1", shared), an_export("E-2", shared)),
            a_policy(),
        )
        assert recoveries[1].over_claimed == pytest.approx(10_000.0)

    def test_the_over_claim_is_not_money(self):
        shared = an_import(duty_paid=10_000.0)
        recoveries = assess(
            (an_export("E-1", shared), an_export("E-2", shared)),
            a_policy(),
        )
        assert recoveries[1].net_recovery == pytest.approx(0.0)

    def test_the_over_claim_does_not_go_into_the_headline(self):
        shared = an_import(duty_paid=10_000.0)
        recoveries = assess(
            (an_export("E-1", shared), an_export("E-2", shared)),
            a_policy(),
        )
        assert total_recoverable(recoveries) == pytest.approx(recoveries[0].net_recovery)

    def test_the_action_says_not_to_claim_the_excess(self):
        shared = an_import(duty_paid=10_000.0)
        recoveries = assess(
            (an_export("E-1", shared), an_export("E-2", shared)),
            a_policy(),
        )
        assert "Do not claim" in recoveries[1].action_text

    def test_two_exports_that_split_the_import_are_both_claimable(self):
        shared = an_import(duty_paid=10_000.0)
        recoveries = assess(
            (
                an_export("E-1", shared, share_used=0.6),
                an_export("E-2", shared, share_used=0.4),
            ),
            a_policy(),
        )
        assert recoveries[0].over_claimed == 0.0
        assert recoveries[1].over_claimed == 0.0
        assert recoveries[0].duty_allowed == pytest.approx(6_000.0)
        assert recoveries[1].duty_allowed == pytest.approx(4_000.0)

    def test_a_closed_window_does_not_starve_a_live_claim(self):
        # The defect: an export whose window had closed took duty from
        # the import, so a live claim on the same import was told it
        # had been claimed twice.
        shared = an_import(duty_paid=10_000.0)
        recoveries = assess(
            (
                an_export("E-1", shared, exported_on=date(2020, 6, 1)),
                an_export("E-2", shared, exported_on=date(2025, 6, 1)),
            ),
            a_policy(),
        )
        assert recoveries[1].over_claimed == 0.0
        assert recoveries[1].duty_allowed == pytest.approx(10_000.0)

    def test_an_import_with_no_duty_does_not_starve_a_live_claim(self):
        shared = an_import(duty_paid=0.0)
        recoveries = assess(
            (
                an_export("E-1", shared),
                an_export("E-2", shared),
            ),
            a_policy(),
        )
        assert recoveries[1].over_claimed == 0.0

    def test_different_imports_do_not_compete(self):
        recoveries = assess(
            (
                an_export("E-1", an_import(duty_paid=10_000.0)),
                an_export("E-2", an_import(duty_paid=10_000.0)),
            ),
            a_policy(),
        )
        assert recoveries[0].over_claimed == 0.0
        assert recoveries[1].over_claimed == 0.0


class TestTheThreshold:
    """What the threshold decides, and what it does not."""

    def test_a_recovery_below_the_threshold_is_not_worth_acting_on(self):
        recovery = one(
            an_export(source_import=an_import(duty_paid=1_000.0)),
            policy=a_policy(minimum_recovery_value=5_000.0),
        )
        assert recovery.worth_acting is False

    def test_a_recovery_above_the_threshold_is_worth_acting_on(self):
        recovery = one(
            an_export(source_import=an_import(duty_paid=10_000.0)),
            policy=a_policy(minimum_recovery_value=1_000.0),
        )
        assert recovery.worth_acting is True

    def test_the_threshold_does_not_decide_whether_money_is_owed(self):
        # The defect: the threshold was allowed to decide whether a
        # recovery existed, which hid real money behind a knob.
        recovery = one(
            an_export(source_import=an_import(duty_paid=10_000.0)),
            policy=a_policy(minimum_recovery_value=100_000.0),
        )
        assert recovery.duty_recoverable == pytest.approx(10_000.0)
        assert recovery.status is Status.RECOVERABLE

    def test_the_threshold_does_not_decide_the_severity(self):
        recovery = one(
            an_export(source_import=an_import(duty_paid=10_000.0)),
            policy=a_policy(
                minimum_recovery_value=100_000.0,
                critical_recovery_value=1_000.0,
            ),
        )
        assert recovery.severity is Severity.CRITICAL


class TestTheSeverity:
    """How much it matters."""

    def test_a_recovery_above_the_critical_band_is_critical(self):
        recovery = one(
            an_export(source_import=an_import(duty_paid=20_000.0)),
        )
        assert recovery.severity is Severity.CRITICAL

    def test_a_recovery_above_the_high_band_is_high(self):
        recovery = one(an_export(source_import=an_import(duty_paid=8_000.0)))
        assert recovery.severity is Severity.HIGH

    def test_a_recovery_above_the_medium_band_is_medium(self):
        recovery = one(an_export(source_import=an_import(duty_paid=4_000.0)))
        assert recovery.severity is Severity.MEDIUM

    def test_a_recovery_below_the_medium_band_is_low(self):
        recovery = one(an_export(source_import=an_import(duty_paid=2_000.0)))
        assert recovery.severity is Severity.LOW

    def test_nothing_to_recover_is_not_severe(self):
        recovery = one(an_export(source_import=an_import(duty_paid=0.0)))
        assert recovery.severity is Severity.NONE

    def test_an_expired_claim_is_not_severe(self):
        recovery = one(
            an_export(exported_on=date(2020, 6, 1)),
        )
        assert recovery.severity is Severity.NONE

    def test_the_bands_are_not_built_out_of_the_threshold(self):
        # The defect: the severity bands were the minimum recovery
        # value multiplied, so raising the threshold for the small
        # cases raised the bar for the worst ones too.
        recovery = one(
            an_export(source_import=an_import(duty_paid=20_000.0)),
            policy=a_policy(
                minimum_recovery_value=50_000.0,
                critical_recovery_value=10_000.0,
            ),
        )
        assert recovery.severity is Severity.CRITICAL


class TestTheBook:
    """The totals across the book."""

    def test_the_headline_is_the_sum_of_what_can_still_be_won(self):
        recoveries = assess(
            (
                an_export("E-1", an_import(duty_paid=10_000.0)),
                an_export("E-2", an_import(duty_paid=20_000.0)),
            ),
            a_policy(),
        )
        expected = sum(recovery.net_recovery for recovery in recoveries)
        assert total_recoverable(recoveries) == pytest.approx(expected)

    def test_a_claim_already_filed_is_not_counted_as_money_to_be_won(self):
        # The defect: a recovery already asked for was counted in the
        # headline, so the business counted it twice.
        export = an_export()
        recoveries = assess(
            (export,),
            a_policy(),
            {"E-1": Claim(filed_on=date(2025, 7, 1))},
        )
        assert recoveries[0].status is Status.RECOVERABLE_CLAIMED
        assert total_recoverable(recoveries) == 0.0
        assert total_in_flight(recoveries) == pytest.approx(recoveries[0].net_recovery)

    def test_a_recovery_below_the_threshold_is_not_in_the_headline(self):
        recoveries = assess(
            (an_export(source_import=an_import(duty_paid=1_000.0)),),
            a_policy(minimum_recovery_value=5_000.0),
        )
        assert total_recoverable(recoveries) == 0.0

    def test_the_total_claimed_is_the_duty_actually_claimed(self):
        # The defect: the total counted every export's claim, including
        # ones where nothing had been claimed at all.
        export = an_export()
        recoveries = assess((export,), a_policy())
        assert total_claimed(recoveries) == 0.0

    def test_the_total_claimed_counts_a_claim_that_was_filed(self):
        export = an_export(source_import=an_import(duty_paid=10_000.0))
        recoveries = assess(
            (export,),
            a_policy(),
            {"E-1": Claim(filed_on=date(2025, 7, 1), allowed=False)},
        )
        assert total_claimed(recoveries) == pytest.approx(10_000.0)

    def test_the_total_over_claimed_is_reported(self):
        shared = an_import(duty_paid=10_000.0)
        recoveries = assess(
            (an_export("E-1", shared), an_export("E-2", shared)),
            a_policy(),
        )
        assert total_over_claimed(recoveries) == pytest.approx(10_000.0)

    def test_an_empty_book_has_no_worst_severity(self):
        assert worst_severity(()) is Severity.NONE

    def test_the_worst_severity_is_the_worst_in_the_book(self):
        recoveries = assess(
            (
                an_export("E-1", an_import(duty_paid=20_000.0)),
                an_export("E-2", an_import(duty_paid=2_000.0)),
            ),
            a_policy(),
        )
        assert worst_severity(recoveries) is Severity.CRITICAL


class TestTheReasons:
    """Why each export is what it is."""

    def test_a_recoverable_export_says_the_duty_that_was_paid(self):
        recovery = one(an_export(source_import=an_import(duty_paid=10_000.0)))
        assert "10,000.00" in recovery.reason_text

    def test_a_recoverable_export_says_the_share_that_was_used(self):
        recovery = one(an_export(source_import=an_import(duty_paid=10_000.0), share_used=0.4))
        assert "40.0 per cent" in recovery.reason_text

    def test_a_recoverable_export_that_used_the_whole_import_says_so(self):
        recovery = one(an_export(source_import=an_import(duty_paid=10_000.0)))
        assert "The whole of the import went into this export" in recovery.reason_text

    def test_an_appealable_export_says_why_it_was_refused(self):
        recovery = one(
            an_export(),
            Claim(filed_on=date(2025, 7, 1), allowed=False, refusal_reason="no link"),
        )
        assert "no link" in recovery.reason_text

    def test_an_export_with_no_import_says_there_is_none(self):
        recovery = one(an_export(with_import=False))
        assert "does not name an import" in recovery.reason_text

    def test_an_import_with_no_duty_says_the_duty_was_zero(self):
        recovery = one(an_export(source_import=an_import(duty_paid=0.0)))
        assert "No duty was paid" in recovery.reason_text


class TestTheActions:
    """What to do about each export."""

    def test_a_recoverable_export_asks_for_the_claim_to_be_filed(self):
        recovery = one(an_export())
        assert "File the" in recovery.action_text

    def test_the_action_names_the_basis(self):
        recovery = one(an_export(basis=DrawbackBasis.UNUSED_MERCHANDISE))
        assert "unused merchandise" in recovery.action_text

    def test_a_recovered_export_says_to_do_nothing(self):
        recovery = one(
            an_export(),
            Claim(filed_on=date(2025, 7, 1), allowed=True),
        )
        assert "Nothing to do" in recovery.action_text

    def test_an_appealable_export_asks_for_the_refusal_to_be_appealed(self):
        recovery = one(
            an_export(),
            Claim(filed_on=date(2025, 7, 1), allowed=False),
        )
        assert "Appeal the refusal" in recovery.action_text

    def test_a_recovery_below_the_threshold_is_not_worth_chasing(self):
        recovery = one(
            an_export(source_import=an_import(duty_paid=1_000.0)),
            policy=a_policy(minimum_recovery_value=5_000.0),
        )
        assert "not worth chasing" in recovery.action_text

    def test_the_action_says_the_duty_that_may_be_claimed(self):
        recovery = one(an_export(source_import=an_import(duty_paid=10_000.0)))
        assert "The duty being claimed is 10,000.00" in recovery.action_text
