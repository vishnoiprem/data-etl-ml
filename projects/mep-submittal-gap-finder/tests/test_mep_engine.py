"""The judgement.

Every test here pins a rule the tool has to keep. The ones that look
fussy are fussy on purpose: each of them was a defect that got
through, and each of them is written so that it fails if the defect
comes back.

Two of them are worth calling out before anything else.

**The timely filing limit is measured from the date of service.** Not
from the date the claim was submitted, and not from the date the
report was run. The payer is saying "tell me about this work within
so many days of the day you did it", so the date of service is the
date the clock runs from. Reading it from the submission date would
give every slow practice a free extension of the payer's clock.

**A charge belonging to one patient is never counted against another
patient's total.** Every per-patient figure is built out of that
patient's own rows and nothing else.
"""

from __future__ import annotations

from datetime import date

import pytest

from mep import (
    Action,
    Book,
    Charge,
    Claim,
    ClaimLine,
    DocumentKind,
    GapKind,
    Patient,
    Payer,
    Policy,
    Recoverability,
    Severity,
    assess,
    assess_charge,
    broken_count,
    clean_count,
    gap_counts,
    patient_charge_count,
    patient_totals,
    total_at_stake,
    total_recoverable,
    total_recovery_cost,
    total_unrecoverable,
    worst_severity,
)

#: The day the tests are judged as at. Nothing in here may depend on
#: the day the test happens to be run.
AS_AT = date(2026, 12, 3)


def make_patient(
    patient_id: str = "PT-TEST-0001",
    name: str = "Test Patient",
    plan_id: str = "BCBS-PPO",
) -> Patient:
    """A patient the tests can vary."""
    return Patient(patient_id=patient_id, name=name, plan_id=plan_id)


def make_payer(
    plan_id: str = "BCBS-PPO",
    plan_name: str = "Blue Cross Blue Shield PPO",
    timely_filing_days: int = 90,
    required_documents: tuple[DocumentKind, ...] = (),
    requires_pre_authorisation: bool = False,
    pre_authorisation_codes: tuple[str, ...] = (),
) -> Payer:
    """A payer the tests can vary."""
    return Payer(
        plan_id=plan_id,
        plan_name=plan_name,
        timely_filing_days=timely_filing_days,
        required_documents=required_documents,
        requires_pre_authorisation=requires_pre_authorisation,
        pre_authorisation_codes=pre_authorisation_codes,
    )


def make_charge(
    charge_id: str = "CHG-TEST-0001",
    patient: Patient | None = None,
    date_of_service: date = date(2026, 10, 1),
    procedure_code: str = "CPT-29881",
    charge_amount: float = 1_000.0,
    plan_id: str = "BCBS-PPO",
    provider: str = "Dr Test",
    documents: tuple[DocumentKind, ...] = (),
    supported_code: str | None = None,
    authorisation_number: str | None = None,
) -> Charge:
    """A charge the tests can vary."""
    return Charge(
        charge_id=charge_id,
        patient=patient if patient is not None else make_patient(),
        date_of_service=date_of_service,
        procedure_code=procedure_code,
        charge_amount=charge_amount,
        plan_id=plan_id,
        provider=provider,
        documents=documents,
        supported_code=supported_code,
        authorisation_number=authorisation_number,
    )


def make_claim(
    claim_id: str = "CLM-TEST-0001",
    plan_id: str = "BCBS-PPO",
    submitted_on: date = date(2026, 10, 10),
    charge_ids: tuple[str, ...] = ("CHG-TEST-0001",),
    status: str = "submitted",
) -> Claim:
    """A claim the tests can vary."""
    return Claim(
        claim_id=claim_id,
        plan_id=plan_id,
        submitted_on=submitted_on,
        lines=tuple(ClaimLine(charge_id, 1_000.0) for charge_id in charge_ids),
        status=status,
    )


def policy(**overrides: object) -> Policy:
    """The policy, with whatever the test wants changed."""
    overrides.setdefault("as_at", AS_AT)
    return Policy(**overrides)  # type: ignore[arg-type]


def assess_one(
    charge: Charge,
    claims: tuple[Claim, ...] = (),
    payers: tuple[Payer, ...] | None = None,
    **policy_overrides: object,
) -> object:
    """Assess one charge with sensible defaults."""
    if payers is None:
        payers = (make_payer(),)
    return assess_charge(charge, claims, payers, policy(**policy_overrides))


class TestTheFilingLimit:
    """The timely filing limit, and the date it runs from."""

    def test_the_limit_runs_from_the_date_of_service(self):
        """This is the one that matters.

        The work was done on 12 June. BCBS allows 90 days. So the
        claim had to be in by 10 September. The claim went in on
        12 November, which is 63 days late.

        Read from the date the claim was submitted, the same charge
        would look like it was filed on the day it was filed -- zero
        days -- and would come out clean. The two readings have to
        give different answers here, or this test proves nothing.
        """
        charge = make_charge(
            date_of_service=date(2026, 6, 12),
            charge_amount=3_150.0,
        )
        claim = make_claim(submitted_on=date(2026, 11, 12))
        assessment = assess_one(charge, claims=(claim,))
        assert any(gap.kind is GapKind.LATE_FILED for gap in assessment.gaps)

    def test_a_claim_filed_inside_the_window_is_not_late(self):
        """The service was on 12 June and the claim went in on
        1 August, which is inside the 90 days.
        """
        charge = make_charge(date_of_service=date(2026, 6, 12))
        claim = make_claim(submitted_on=date(2026, 8, 1))
        assessment = assess_one(charge, claims=(claim,))
        assert not any(gap.kind is GapKind.LATE_FILED for gap in assessment.gaps)

    def test_a_claim_filed_on_the_last_day_is_not_late(self):
        """The limit is a deadline, and a deadline includes its last
        day. The service was on 12 June and the claim went in on
        10 September, which is exactly 90 days.
        """
        charge = make_charge(date_of_service=date(2026, 6, 12))
        claim = make_claim(submitted_on=date(2026, 9, 10))
        assessment = assess_one(charge, claims=(claim,))
        assert not any(gap.kind is GapKind.LATE_FILED for gap in assessment.gaps)

    def test_a_claim_filed_one_day_after_the_last_day_is_late(self):
        charge = make_charge(date_of_service=date(2026, 6, 12))
        claim = make_claim(submitted_on=date(2026, 9, 11))
        assessment = assess_one(charge, claims=(claim,))
        assert any(gap.kind is GapKind.LATE_FILED for gap in assessment.gaps)

    def test_a_late_charge_is_unrecoverable(self):
        """Nothing brings a late claim back."""
        charge = make_charge(date_of_service=date(2026, 6, 12))
        claim = make_claim(submitted_on=date(2026, 11, 12))
        assessment = assess_one(charge, claims=(claim,))
        assert assessment.recoverable is False
        assert assessment.recoverability_kind is Recoverability.UNRECOVERABLE

    def test_a_late_charge_is_not_told_to_go_and_get_a_document(self):
        """There is no point chasing paperwork for a claim that can
        never be paid.

        The claim is late and it is also missing its signed order.
        Telling the clerk to go and get the document would be sending
        somebody to do a morning's work for nothing.
        """
        payer = make_payer(required_documents=(DocumentKind.SIGNED_ORDER,))
        charge = make_charge(date_of_service=date(2026, 6, 12))
        claim = make_claim(submitted_on=date(2026, 11, 12))
        assessment = assess_one(charge, claims=(claim,), payers=(payer,))
        assert [gap.kind for gap in assessment.gaps] == [GapKind.LATE_FILED]

    def test_a_never_submitted_charge_past_the_limit_is_late(self):
        """Nothing was filed, so it cannot be filed either now."""
        charge = make_charge(date_of_service=date(2026, 5, 4))
        assessment = assess_one(charge, claims=())
        assert [gap.kind for gap in assessment.gaps] == [GapKind.LATE_FILED]
        assert assessment.recoverable is False

    def test_a_never_submitted_charge_inside_the_limit_is_never_submitted(self):
        """Nothing was filed, so nothing was filed late.

        This charge has never been on a claim. It is not late: there
        is no claim to be late. It is a charge that was never
        submitted, and that is a different thing with a different
        remedy.
        """
        charge = make_charge(date_of_service=date(2026, 10, 3))
        assessment = assess_one(charge, claims=())
        assert [gap.kind for gap in assessment.gaps] == [GapKind.NEVER_SUBMITTED]
        assert assessment.recoverable is True

    def test_a_never_submitted_charge_is_not_charged_for_an_appeal(self):
        """Nothing was submitted, so nothing can be appealed.

        The cost of getting the money back is what it costs to file
        the claim. It is not what it costs to appeal a decision the
        payer has never made.
        """
        charge = make_charge(date_of_service=date(2026, 10, 3))
        assessment = assess_one(
            charge,
            claims=(),
            filing_cost=12.0,
            appeal_cost=250.0,
            document_chase_cost=35.0,
        )
        assert assessment.recovery_cost == 12.0

    def test_a_charge_that_cannot_be_recovered_costs_nothing_to_fix(self):
        """A write-off is a bookkeeping entry, not work.

        Putting a cost on it would price something nobody does.
        """
        charge = make_charge(date_of_service=date(2026, 5, 4))
        assessment = assess_one(charge, claims=(), appeal_cost=250.0)
        assert assessment.recovery_cost == 0.0

    def test_an_unknown_plan_is_not_a_late_claim(self):
        """The tool does not invent a filing limit.

        The practice has booked this charge to a plan it does not
        know about, so there is no window to measure the claim
        against. A limit of zero days would call every claim late,
        which is a rule that fires more broadly than its subject.
        """
        charge = make_charge(plan_id="PLAN-NOBODY-KNOWS")
        claim = make_claim(
            plan_id="PLAN-NOBODY-KNOWS", submitted_on=date(2026, 11, 1)
        )
        assessment = assess_one(charge, claims=(claim,), payers=())
        assert not any(gap.kind is GapKind.LATE_FILED for gap in assessment.gaps)

    def test_a_never_submitted_charge_on_the_last_day_of_the_window_is_not_late(self):
        """The last day of the window is still the window.

        The work was done on 4 September and the payer allows 90
        days, so the claim has to be in by 3 December. The practice
        looks at the book on the 3rd, so the charge can still be
        filed and it is a charge that was never submitted, not a late
        claim.
        """
        charge = make_charge(date_of_service=date(2026, 9, 4))
        assessment = assess_one(charge, claims=(), as_at=date(2026, 12, 3))
        assert [gap.kind for gap in assessment.gaps] == [GapKind.NEVER_SUBMITTED]


class TestTheMissingDocument:
    """The paperwork the payer asks for."""

    def test_a_missing_document_the_payer_asks_for_is_a_gap(self):
        payer = make_payer(required_documents=(DocumentKind.SIGNED_ORDER,))
        charge = make_charge(documents=())
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,), payers=(payer,))
        assert [gap.kind for gap in assessment.gaps] == [GapKind.MISSING_DOCUMENT]

    def test_a_payer_that_asks_for_nothing_gets_no_gap(self):
        """The rule must fire only where the payer actually asks.

        This payer asks for no documents at all, so a charge with no
        documents against it is clean. A rule that fired here would
        tell the practice to chase paperwork for a payer that never
        wanted any.
        """
        payer = make_payer(required_documents=())
        charge = make_charge(documents=())
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,), payers=(payer,))
        assert assessment.gaps == ()

    def test_a_payer_that_asks_for_a_referral_does_not_get_an_order_gap(self):
        """The gap is about the document this payer wants.

        This payer wants a referral and no signed order. A charge
        with neither on it is missing the referral, and it is not
        missing a signed order, because this payer never asked for
        one.
        """
        payer = make_payer(required_documents=(DocumentKind.REFERRAL,))
        charge = make_charge(documents=())
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,), payers=(payer,))
        assert [gap.kind for gap in assessment.gaps] == [GapKind.MISSING_DOCUMENT]
        assert "referral" in assessment.gaps[0].reason_text

    def test_a_charge_carrying_the_document_the_payer_wants_is_clean(self):
        payer = make_payer(required_documents=(DocumentKind.SIGNED_ORDER,))
        charge = make_charge(documents=(DocumentKind.SIGNED_ORDER,))
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,), payers=(payer,))
        assert assessment.gaps == ()

    def test_a_missing_document_is_recoverable(self):
        """The money is still there once the document is chased up."""
        payer = make_payer(required_documents=(DocumentKind.SIGNED_ORDER,))
        charge = make_charge()
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,), payers=(payer,))
        assert assessment.recoverable is True

    def test_the_cost_of_a_missing_document_is_the_cost_of_chasing_it(self):
        payer = make_payer(required_documents=(DocumentKind.SIGNED_ORDER,))
        charge = make_charge()
        claim = make_claim()
        assessment = assess_one(
            charge, claims=(claim,), payers=(payer,), document_chase_cost=35.0
        )
        assert assessment.recovery_cost == 35.0

    def test_a_never_submitted_charge_is_not_also_missing_a_document(self):
        """There is no claim to be missing a document from.

        The charge has never been submitted. Whether it carries the
        paperwork the payer wants is a question about the claim that
        has not been made yet, and asking it now would report the
        same problem twice on one charge.
        """
        payer = make_payer(required_documents=(DocumentKind.SIGNED_ORDER,))
        charge = make_charge(documents=())
        assessment = assess_one(charge, claims=(), payers=(payer,))
        assert [gap.kind for gap in assessment.gaps] == [GapKind.NEVER_SUBMITTED]

    def test_an_unknown_plan_on_a_never_submitted_charge_is_a_wrong_payer(self):
        """There is no payer to bill, so the charge cannot be filed."""
        charge = make_charge(plan_id="PLAN-NOBODY-KNOWS")
        assessment = assess_one(charge, claims=(), payers=())
        assert [gap.kind for gap in assessment.gaps] == [GapKind.WRONG_PAYER]


class TestTheWrongPayer:
    """The claim went to a payer that does not owe for the patient."""

    def test_a_claim_sent_to_the_wrong_payer_is_a_gap(self):
        charge = make_charge(plan_id="UHC-CHOICE")
        claim = make_claim(plan_id="BCBS-PPO")
        assessment = assess_one(charge, claims=(claim,))
        assert any(gap.kind is GapKind.WRONG_PAYER for gap in assessment.gaps)

    def test_a_claim_sent_to_the_right_payer_is_not_a_gap(self):
        charge = make_charge(plan_id="BCBS-PPO")
        claim = make_claim(plan_id="BCBS-PPO")
        assessment = assess_one(charge, claims=(claim,))
        assert not any(gap.kind is GapKind.WRONG_PAYER for gap in assessment.gaps)

    def test_the_gap_says_which_payer_the_claim_went_to(self):
        """The reader has to be able to act on it.

        The charge was booked to UHC and the claim went to BCBS. A
        message that got these two the wrong way round would send the
        clerk to the wrong payer.
        """
        charge = make_charge(plan_id="UHC-CHOICE")
        claim = make_claim(plan_id="BCBS-PPO")
        assessment = assess_one(charge, claims=(claim,))
        gap = [g for g in assessment.gaps if g.kind is GapKind.WRONG_PAYER][0]
        assert "booked to UHC-CHOICE" in gap.reason_text
        assert "sent to BCBS-PPO" in gap.reason_text

    def test_the_action_says_which_payer_to_take_the_claim_off(self):
        """The action has to name the right payer too.

        The claim is sitting with BCBS. It has to be taken off BCBS
        and sent to UHC. An action that said the opposite would send
        the claim to the payer that does not owe for the patient.
        """
        charge = make_charge(plan_id="UHC-CHOICE")
        claim = make_claim(plan_id="BCBS-PPO")
        assessment = assess_one(charge, claims=(claim,))
        gap = [g for g in assessment.gaps if g.kind is GapKind.WRONG_PAYER][0]
        assert "Take the claim off BCBS-PPO and send it to UHC-CHOICE" in (
            gap.action_text
        )

    def test_the_gap_is_measured_against_the_charge_not_the_patient(self):
        """The charge is what was billed, so the charge is what the
        claim has to match.

        The patient's cover on file says UHC, but the charge was
        booked to BCBS and the claim went to BCBS. The claim matches
        the charge, so this is not a wrong-payer gap -- it is a
        charge booked to the wrong plan, which the practice finds out
        about from its own records. Reporting it as a wrong-payer gap
        would send the clerk to the wrong place.
        """
        patient = make_patient(plan_id="UHC-CHOICE")
        charge = make_charge(patient=patient, plan_id="BCBS-PPO")
        claim = make_claim(plan_id="BCBS-PPO")
        assessment = assess_one(charge, claims=(claim,))
        assert not any(gap.kind is GapKind.WRONG_PAYER for gap in assessment.gaps)


class TestThePreAuthorisation:
    """The service was done without the authorisation."""

    def test_a_missing_authorisation_is_a_gap(self):
        payer = make_payer(
            requires_pre_authorisation=True, pre_authorisation_codes=("CPT-99214",)
        )
        charge = make_charge(procedure_code="CPT-99214")
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,), payers=(payer,))
        assert [gap.kind for gap in assessment.gaps] == [GapKind.NO_PRE_AUTHORISATION]

    def test_a_code_the_payer_does_not_name_needs_no_authorisation(self):
        """The rule must fire only for the codes the payer names.

        This payer wants an authorisation for one code and not for the
        rest of the practice's work. A rule that fired on every charge
        would ask for authorisations the payer never wanted.
        """
        payer = make_payer(
            requires_pre_authorisation=True, pre_authorisation_codes=("CPT-99214",)
        )
        charge = make_charge(procedure_code="CPT-93000")
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,), payers=(payer,))
        assert assessment.gaps == ()

    def test_an_authorisation_on_the_charge_is_enough(self):
        payer = make_payer(
            requires_pre_authorisation=True, pre_authorisation_codes=("CPT-99214",)
        )
        charge = make_charge(
            procedure_code="CPT-99214", authorisation_number="AUTH-1"
        )
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,), payers=(payer,))
        assert assessment.gaps == ()

    def test_a_payer_that_wants_no_authorisations_gets_none_asked_for(self):
        payer = make_payer(requires_pre_authorisation=False)
        charge = make_charge(procedure_code="CPT-99214")
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,), payers=(payer,))
        assert assessment.gaps == ()

    def test_a_payer_that_wants_one_for_everything_gets_one_for_everything(self):
        """A payer with no code list wants an authorisation for every
        service, and the rule has to say so.
        """
        payer = make_payer(requires_pre_authorisation=True)
        charge = make_charge(procedure_code="CPT-93000")
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,), payers=(payer,))
        assert [gap.kind for gap in assessment.gaps] == [GapKind.NO_PRE_AUTHORISATION]


class TestTheCodeThatContradicts:
    """The paperwork does not support the code that was billed."""

    def test_a_contradiction_is_a_gap(self):
        charge = make_charge(
            procedure_code="CPT-99213", supported_code="CPT-99212"
        )
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,))
        assert [gap.kind for gap in assessment.gaps] == [GapKind.CODE_CONTRADICTS]

    def test_the_same_code_on_both_sides_is_not_a_contradiction(self):
        charge = make_charge(
            procedure_code="CPT-99213", supported_code="CPT-99213"
        )
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,))
        assert assessment.gaps == ()

    def test_no_supported_code_at_all_is_not_a_contradiction(self):
        """Nobody has said the paperwork says something else."""
        charge = make_charge(supported_code=None)
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,))
        assert assessment.gaps == ()

    def test_a_contradiction_is_recovered_by_appealing(self):
        charge = make_charge(
            procedure_code="CPT-99213", supported_code="CPT-99212"
        )
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,))
        assert assessment.recoverability_kind is Recoverability.RECOVERABLE_BY_APPEAL
        assert assessment.verdict is Action.APPEAL

    def test_a_contradiction_costs_what_an_appeal_costs(self):
        charge = make_charge(
            procedure_code="CPT-99213", supported_code="CPT-99212"
        )
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,), appeal_cost=250.0)
        assert assessment.recovery_cost == 250.0


class TestTheCleanCharge:
    """A charge with nothing wrong with it."""

    def test_a_clean_charge_has_no_gaps(self):
        payer = make_payer(required_documents=(DocumentKind.SIGNED_ORDER,))
        charge = make_charge(documents=(DocumentKind.SIGNED_ORDER,))
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,), payers=(payer,))
        assert assessment.gaps == ()

    def test_a_clean_charge_costs_nothing(self):
        """There is nothing to do, so there is nothing to spend."""
        charge = make_charge()
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,))
        assert assessment.recovery_cost == 0.0

    def test_a_clean_charge_is_not_in_the_money_at_stake(self):
        """It is not broken, so there is no money in trouble."""
        charge = make_charge(charge_amount=5_000.0)
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,))
        assessments = (assessment,)
        assert total_at_stake(assessments) == 0.0

    def test_a_clean_charge_has_the_lowest_severity(self):
        """The band is about money in trouble. A clean charge is not
        money in trouble whatever it is worth.
        """
        charge = make_charge(charge_amount=5_000.0)
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,))
        assert assessment.severity is Severity.NONE

    def test_a_clean_charge_is_not_in_the_patient_totals(self):
        charge = make_charge(charge_amount=5_000.0)
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,))
        assert patient_totals((assessment,)) == {}


class TestTheSeverity:
    """How much a charge is worth worrying about."""

    def test_the_severity_is_cut_on_the_amount_billed(self):
        """The band is about the size of the problem.

        It is not cut on the share of the charge that is lost, because
        that share is a percentage of the amount by construction and
        would rate a five-thousand dollar charge and a fifty dollar
        charge the same way.
        """
        payer = make_payer(required_documents=(DocumentKind.SIGNED_ORDER,))
        charge = make_charge(charge_amount=8_400.0)
        claim = make_claim()
        assessment = assess_one(
            charge,
            claims=(claim,),
            payers=(payer,),
            critical_value=5_000.0,
            high_value=2_000.0,
            medium_value=500.0,
        )
        assert assessment.gaps
        assert assessment.severity is Severity.CRITICAL

    def test_a_big_charge_is_critical(self):
        charge = make_charge(charge_amount=8_400.0)
        assessment = assess_one(charge, claims=(), critical_value=5_000.0)
        assert assessment.severity is Severity.CRITICAL

    def test_a_middle_charge_is_high(self):
        charge = make_charge(charge_amount=3_150.0)
        assessment = assess_one(
            charge, claims=(), critical_value=5_000.0, high_value=2_000.0
        )
        assert assessment.severity is Severity.HIGH

    def test_a_small_charge_is_medium(self):
        charge = make_charge(charge_amount=780.0)
        assessment = assess_one(
            charge,
            claims=(),
            critical_value=5_000.0,
            high_value=2_000.0,
            medium_value=500.0,
        )
        assert assessment.severity is Severity.MEDIUM

    def test_a_tiny_charge_is_low(self):
        charge = make_charge(charge_amount=195.0)
        assessment = assess_one(
            charge,
            claims=(),
            critical_value=5_000.0,
            high_value=2_000.0,
            medium_value=500.0,
        )
        assert assessment.severity is Severity.LOW

    def test_the_severity_does_not_move_with_the_recoverability(self):
        """A charge that is gone is not less money than one that is
        merely late about being fixed.

        The band is on the amount and on nothing else, so the two
        charges below are the same severity even though one of them
        can be paid and the other cannot.
        """
        late = make_charge(charge_amount=2_600.0, date_of_service=date(2026, 6, 1))
        late_claim = make_claim(submitted_on=date(2026, 11, 1))
        late_assessment = assess_one(late, claims=(late_claim,))

        filed = make_charge(charge_amount=2_600.0, date_of_service=date(2026, 10, 1))
        filed_assessment = assess_one(filed, claims=())

        assert late_assessment.severity is filed_assessment.severity


class TestTheTotals:
    """The figures at the top of the report."""

    def _book(self) -> tuple:
        clean = assess_one(
            make_charge(charge_id="CHG-CLEAN", charge_amount=240.0),
            claims=(make_claim(claim_id="CLM-CLEAN", charge_ids=("CHG-CLEAN",)),),
        )
        broken = assess_one(
            make_charge(charge_id="CHG-BROKEN", charge_amount=1_480.0),
            claims=(make_claim(claim_id="CLM-BROKEN", charge_ids=("CHG-BROKEN",)),),
            payers=(make_payer(required_documents=(DocumentKind.SIGNED_ORDER,)),),
        )
        late = assess_one(
            make_charge(
                charge_id="CHG-LATE",
                charge_amount=3_150.0,
                date_of_service=date(2026, 6, 12),
            ),
            claims=(
                make_claim(
                    claim_id="CLM-LATE",
                    charge_ids=("CHG-LATE",),
                    submitted_on=date(2026, 11, 12),
                ),
            ),
        )
        return (clean, broken, late)

    def test_the_headline_is_the_sum_of_the_rows(self):
        """The reader can add up the rows and get the headline.

        If these two ever differ, the report is wrong: the reader has
        no way of telling which figure to believe.
        """
        assessments = self._book()
        rows = sum(
            assessment.amount_at_stake
            for assessment in assessments
            if assessment.gaps
        )
        assert total_at_stake(assessments) == pytest.approx(rows)

    def test_the_headline_leaves_out_the_clean_charges(self):
        assessments = self._book()
        assert total_at_stake(assessments) == pytest.approx(1_480.0 + 3_150.0)

    def test_the_recoverable_and_unrecoverable_money_add_up_to_the_headline(self):
        """Two halves of one figure, and the reader must be able to
        add them back together.
        """
        assessments = self._book()
        assert total_recoverable(assessments) + total_unrecoverable(
            assessments
        ) == pytest.approx(total_at_stake(assessments))

    def test_the_unrecoverable_money_is_the_money_that_is_gone(self):
        assessments = self._book()
        assert total_unrecoverable(assessments) == pytest.approx(3_150.0)

    def test_the_recoverable_money_is_the_money_that_can_be_had(self):
        assessments = self._book()
        assert total_recoverable(assessments) == pytest.approx(1_480.0)

    def test_the_total_says_how_many_charges_it_covers(self):
        """A total without a population is a number the reader has to
        guess at.
        """
        assessments = self._book()
        assert broken_count(assessments) == 2
        assert clean_count(assessments) == 1

    def test_the_cost_of_the_work_is_not_the_money_at_stake(self):
        """They are two different questions.

        One is money the practice will lose. The other is money the
        practice will spend to keep some of it. A reader who added
        them together would be reading one figure as two.
        """
        payer = make_payer(required_documents=(DocumentKind.SIGNED_ORDER,))
        assessment = assess_one(
            make_charge(charge_amount=1_000.0),
            claims=(make_claim(),),
            payers=(payer,),
            document_chase_cost=35.0,
        )
        assert total_at_stake((assessment,)) == pytest.approx(1_000.0)
        assert total_recovery_cost((assessment,)) == pytest.approx(35.0)

    def test_the_work_costs_nothing_on_a_clean_book(self):
        assessments = (
            assess_one(
                make_charge(),
                claims=(make_claim(),),
            ),
        )
        assert total_recovery_cost(assessments) == 0.0

    def test_the_verdict_is_the_first_thing_that_can_be_done(self):
        """A charge with several gaps is told to do one thing.

        The gaps are worked through in the order a clerk would work
        in, and the first one with a remedy is the one reported. This
        charge went to the wrong payer and is also missing the signed
        order the right payer wants, and it has no authorisation. It
        has to be refiled before anybody can chase the paperwork, so
        refiling is the action.
        """
        payer = make_payer(
            required_documents=(DocumentKind.SIGNED_ORDER,),
            requires_pre_authorisation=True,
            pre_authorisation_codes=("CPT-99214",),
        )
        charge = make_charge(procedure_code="CPT-99214", documents=())
        claim = make_claim(plan_id="UHC-CHOICE")
        assessment = assess_one(charge, claims=(claim,), payers=(payer,))
        assert GapKind.WRONG_PAYER in assessment.kinds
        assert GapKind.MISSING_DOCUMENT in assessment.kinds
        assert assessment.verdict is Action.REFILE_WITH_THE_RIGHT_PAYER

    def test_the_verdict_on_a_clean_charge_is_nothing(self):
        charge = make_charge()
        claim = make_claim()
        assessment = assess_one(charge, claims=(claim,))
        assert assessment.verdict is Action.NOTHING

    def test_the_verdict_on_an_unrecoverable_charge_is_to_write_it_off(self):
        charge = make_charge(date_of_service=date(2026, 6, 12))
        claim = make_claim(submitted_on=date(2026, 11, 12))
        assessment = assess_one(charge, claims=(claim,))
        assert assessment.verdict is Action.WRITE_OFF


class TestThePatientTotals:
    """The money each patient has on the book."""

    def _two_patients(self) -> tuple:
        first = make_patient(patient_id="PT-0001", name="First Patient")
        second = make_patient(patient_id="PT-0002", name="Second Patient")

        first_charge = assess_one(
            make_charge(charge_id="CHG-A", patient=first, charge_amount=8_400.0),
            claims=(),
        )
        second_charge = assess_one(
            make_charge(charge_id="CHG-B", patient=second, charge_amount=1_240.0),
            claims=(),
        )
        return (first_charge, second_charge)

    def test_each_patient_gets_only_their_own_money(self):
        """One patient's charge must never be counted against
        another patient's total.

        The two patients here have one broken charge each. If the
        totals were built by adding everything up and splitting it, or
        by carrying a running total over from one patient to the
        next, the figures would come out wrong.
        """
        assessments = self._two_patients()
        totals = patient_totals(assessments)
        assert totals["PT-0001"] == pytest.approx(8_400.0)
        assert totals["PT-0002"] == pytest.approx(1_240.0)

    def test_the_patient_totals_add_up_to_the_headline(self):
        assessments = self._two_patients()
        assert sum(patient_totals(assessments).values()) == pytest.approx(
            total_at_stake(assessments)
        )

    def test_the_counts_are_counted_the_same_way(self):
        assessments = self._two_patients()
        counts = patient_charge_count(assessments)
        assert counts["PT-0001"] == 1
        assert counts["PT-0002"] == 1

    def test_two_charges_for_one_patient_are_added_together(self):
        patient = make_patient(patient_id="PT-0001")
        assessments = (
            assess_one(
                make_charge(charge_id="CHG-A", patient=patient, charge_amount=100.0),
                claims=(),
            ),
            assess_one(
                make_charge(charge_id="CHG-B", patient=patient, charge_amount=250.0),
                claims=(),
            ),
        )
        totals = patient_totals(assessments)
        assert totals["PT-0001"] == pytest.approx(350.0)
        assert patient_charge_count(assessments)["PT-0001"] == 2

    def test_a_patient_with_only_clean_charges_is_not_on_the_list(self):
        patient = make_patient(patient_id="PT-CLEAN")
        assessment = assess_one(
            make_charge(patient=patient),
            claims=(make_claim(),),
        )
        assert patient_totals((assessment,)) == {}


class TestTheBook:
    """The book as a whole."""

    def test_the_worst_severity_is_the_worst_on_the_book(self):
        assessments = (
            assess_one(
                make_charge(charge_id="CHG-BIG", charge_amount=8_400.0),
                claims=(),
                critical_value=5_000.0,
            ),
            assess_one(
                make_charge(charge_id="CHG-SMALL", charge_amount=195.0),
                claims=(),
                critical_value=5_000.0,
            ),
        )
        assert worst_severity(assessments) is Severity.CRITICAL

    def test_an_empty_book_has_no_severity(self):
        assert worst_severity(()) is Severity.NONE

    def test_the_gap_counts_say_what_the_tool_found(self):
        assessments = (
            assess_one(
                make_charge(charge_id="CHG-A"),
                claims=(),
            ),
            assess_one(
                make_charge(charge_id="CHG-B"),
                claims=(),
            ),
        )
        counts = gap_counts(assessments)
        assert counts[GapKind.NEVER_SUBMITTED] == 2

    def test_the_book_runs_from_the_whole_set_of_records(self):
        """The tool takes the charges, the claims and the payers and
        joins them up itself.
        """
        patient = make_patient()
        book = Book(
            patients=(patient,),
            charges=(
                make_charge(charge_id="CHG-A", patient=patient, charge_amount=500.0),
            ),
            claims=(make_claim(charge_ids=("CHG-A",)),),
            payers=(make_payer(),),
            policy=policy(),
        )
        assessments = assess(book)
        assert len(assessments) == 1
        assert assessments[0].gaps == ()


class TestTheDocumentNames:
    """The words in the report."""

    def test_a_signed_order_gets_an_a(self):
        """The article follows the first sound of the name.

        "A signed order", not "an signed order". The name starts
        with a consonant sound, so it takes "a".
        """
        assert DocumentKind.SIGNED_ORDER.article == "a"
        assert DocumentKind.SIGNED_ORDER.name == "signed order"

    def test_a_referral_gets_an_a(self):
        assert DocumentKind.REFERRAL.article == "a"
        assert DocumentKind.REFERRAL.name == "referral"

    def test_an_imaging_report_gets_an_an(self):
        assert DocumentKind.IMAGING_REPORT.article == "an"
        assert DocumentKind.IMAGING_REPORT.name == "imaging report"

    def test_every_document_has_a_name_of_its_own(self):
        """The names are a table, not a rule.

        Every one of these documents happens to have an underscore
        where a space belongs, so a rule that swapped the underscores
        for spaces would give the same answer and would be right by
        luck. The names are a table, and this pins the table.
        """
        assert DocumentKind.SIGNED_ORDER.name == "signed order"
        assert DocumentKind.IMAGING_REPORT.name == "imaging report"
        assert DocumentKind.REFERRAL.name == "referral"
        assert DocumentKind.CLINICAL_NOTES.name == "clinical notes"
        assert DocumentKind.OTHER.name == "document"

    def test_the_missing_document_says_the_right_thing(self):
        payer = make_payer(required_documents=(DocumentKind.SIGNED_ORDER,))
        assessment = assess_one(
            make_charge(),
            claims=(make_claim(),),
            payers=(payer,),
        )
        text = assessment.gaps[0].reason_text
        assert "a signed order" in text
        assert "an signed order" not in text

    def test_a_document_starting_with_a_vowel_gets_an_an(self):
        payer = make_payer(required_documents=(DocumentKind.IMAGING_REPORT,))
        assessment = assess_one(
            make_charge(),
            claims=(make_claim(),),
            payers=(payer,),
        )
        text = assessment.gaps[0].reason_text
        assert "an imaging report" in text
        assert "a imaging report" not in text

    def test_the_missing_document_action_says_the_right_thing(self):
        payer = make_payer(required_documents=(DocumentKind.SIGNED_ORDER,))
        assessment = assess_one(
            make_charge(),
            claims=(make_claim(),),
            payers=(payer,),
        )
        assert "Get a signed order" in assessment.gaps[0].action_text


class TestTheChargeOnMoreThanOneClaim:
    """A charge can sit on more than one claim.

    A practice that files a claim, finds a mistake, and files again
    ends up with the same charge on two claims. The order the claims
    arrive in is an accident of how the practice's systems export
    them, and it must not decide whether the money is lost.

    The rule is: a charge is late only where **every** claim carrying
    it was filed late. Where one claim was filed in time, that claim
    is still live and the money is still there, so the late claim is
    worth reporting -- so that nobody chases it -- but the charge is
    not to be written off.
    """

    def _charge(self) -> Charge:
        """A charge on a 30-day filing window.

        The service is on 1 January, so the claim had to be in by 31
        January. One claim goes in on 15 January and one on 1 March.
        """
        return make_charge(
            charge_id="CHG-TEST-0001",
            date_of_service=date(2026, 1, 1),
            charge_amount=1_000.0,
        )

    def _late_claim(self) -> Claim:
        """The claim that was filed outside the window."""
        return make_claim(
            claim_id="CLM-TEST-LATE",
            submitted_on=date(2026, 3, 1),
        )

    def _good_claim(self) -> Claim:
        """The claim that was filed inside the window."""
        return make_claim(
            claim_id="CLM-TEST-GOOD",
            submitted_on=date(2026, 1, 15),
        )

    def test_the_answer_does_not_depend_on_the_order_of_the_claims(self):
        """Whichever way round the claims come, the answer is the same.

        This is the defect. The engine took the first claim it found
        carrying the charge, so a late claim listed first made the
        charge look lost and a late claim listed second made it look
        clean. The order is an accident of the export, and the money
        does not depend on it.
        """
        payer = make_payer(timely_filing_days=30)
        charge = self._charge()

        late_first = assess_one(
            charge, claims=(self._late_claim(), self._good_claim()), payers=(payer,)
        )
        late_second = assess_one(
            charge, claims=(self._good_claim(), self._late_claim()), payers=(payer,)
        )

        assert late_first.kinds == late_second.kinds
        assert late_first.recoverable == late_second.recoverable
        assert late_first.amount_at_stake == late_second.amount_at_stake

    def test_a_charge_with_one_good_claim_is_not_lost(self):
        """One claim filed in time is enough to keep the money alive."""
        payer = make_payer(timely_filing_days=30)
        assessment = assess_one(
            self._charge(),
            claims=(self._late_claim(), self._good_claim()),
            payers=(payer,),
        )
        assert assessment.recoverable is True
        assert assessment.recoverability_kind is Recoverability.RECOVERABLE

    def test_a_charge_with_one_good_claim_is_not_to_be_written_off(self):
        """The verdict follows the money.

        Writing the charge off would take the money off a patient's
        bill that the payer is about to pay on the claim that was
        filed in time.
        """
        payer = make_payer(timely_filing_days=30)
        assessment = assess_one(
            self._charge(),
            claims=(self._late_claim(), self._good_claim()),
            payers=(payer,),
        )
        assert assessment.verdict is Action.WORK_THE_LIVE_CLAIM
        assert assessment.verdict is not Action.WRITE_OFF

    def test_the_late_claim_is_still_reported(self):
        """The clerk is told about the late claim.

        It is dead money, and a clerk who did not know about it would
        chase it. Reporting the gap but not writing the charge off is
        the whole point of the rule.
        """
        payer = make_payer(timely_filing_days=30)
        assessment = assess_one(
            self._charge(),
            claims=(self._late_claim(), self._good_claim()),
            payers=(payer,),
        )
        assert assessment.kinds == (GapKind.LATE_FILED,)

    def test_the_reason_names_both_claims(self):
        """A billing clerk has to be told which claim to work.

        The reason says which claim was filed late and which one was
        filed in time, because the clerk cannot act on "there is a
        problem" and cannot work a claim they are not told the
        identity of.
        """
        payer = make_payer(timely_filing_days=30)
        assessment = assess_one(
            self._charge(),
            claims=(self._late_claim(), self._good_claim()),
            payers=(payer,),
        )
        reason = assessment.gaps[0].reason_text
        assert "CLM-TEST-LATE" in reason
        assert "CLM-TEST-GOOD" in reason
        assert "2026-01-15" in reason

    def test_a_charge_where_every_claim_is_late_is_lost(self):
        """Two late claims are still two late claims.

        The rule is not "one late claim and the charge is fine". It is
        "one live claim and the charge is fine".
        """
        payer = make_payer(timely_filing_days=30)
        assessment = assess_one(
            self._charge(),
            claims=(
                self._late_claim(),
                make_claim(
                    claim_id="CLM-TEST-LATER",
                    submitted_on=date(2026, 4, 1),
                ),
            ),
            payers=(payer,),
        )
        assert assessment.recoverable is False
        assert assessment.recoverability_kind is Recoverability.UNRECOVERABLE
        assert assessment.verdict is Action.WRITE_OFF

    def test_a_charge_on_one_live_claim_and_no_late_claim_is_clean(self):
        """A single claim filed in time is still clean.

        The rule has to leave the ordinary case alone, or it would be
        a rule that fires more broadly than its subject.
        """
        payer = make_payer(timely_filing_days=30)
        assessment = assess_one(
            self._charge(),
            claims=(self._good_claim(),),
            payers=(payer,),
        )
        assert assessment.clean is True
        assert assessment.gaps == ()


class TestTheClaimThePayerHasAlreadyDecided:
    """What the payer has already done with the claim.

    A claim that has been paid is not a problem. A claim that has
    been denied is a problem the practice can only take further by
    appealing. The tool has to know the difference, because the two
    call for opposite things.
    """

    def _payer(self) -> Payer:
        """A payer that wants a signed order on every claim."""
        return make_payer(required_documents=(DocumentKind.SIGNED_ORDER,))

    def test_a_paid_claim_is_not_a_problem(self):
        """The money has arrived.

        Reporting a paid claim as a missing-document problem would put
        the charge's whole amount into the headline as money in
        trouble, when the practice has already been paid.
        """
        charge = make_charge(documents=())
        claim = make_claim(status="paid")
        assessment = assess_one(charge, claims=(claim,), payers=(self._payer(),))
        assert assessment.gaps == ()
        assert assessment.clean is True

    def test_a_paid_claim_carries_no_money_into_the_headline(self):
        """A paid charge is not money at stake.

        The totals are built out of the broken charges, so a paid
        charge must not appear in them.
        """
        charge = make_charge(documents=())
        claim = make_claim(status="paid")
        assessment = assess_one(charge, claims=(claim,), payers=(self._payer(),))
        assert assessment.severity is Severity.NONE

    def test_a_paid_claim_wins_over_another_claim_on_the_same_charge(self):
        """A paid claim settles the charge wherever else it appears.

        The practice filed twice and the payer paid one of them. The
        money has arrived. The other claim is not worth anything, and
        it is certainly not worth reporting.
        """
        charge = make_charge(documents=())
        paid = make_claim(claim_id="CLM-TEST-PAID", status="paid")
        other = make_claim(
            claim_id="CLM-TEST-OTHER",
            submitted_on=date(2026, 11, 20),
        )
        assessment = assess_one(charge, claims=(other, paid), payers=(self._payer(),))
        assert assessment.gaps == ()
        assert assessment.clean is True

    def test_a_denied_claim_can_be_appealed(self):
        """A refusal can only be answered by an appeal.

        The paperwork gaps are the reasons the payer said no, but the
        remedy is no longer to get the paperwork right and send it
        again -- the payer has already refused. The remedy is to
        appeal, and an appeal is a different thing from chasing a
        document.
        """
        charge = make_charge(documents=())
        claim = make_claim(status="denied")
        assessment = assess_one(charge, claims=(claim,), payers=(self._payer(),))
        assert assessment.gaps
        for gap in assessment.gaps:
            assert gap.recoverability is Recoverability.RECOVERABLE_BY_APPEAL
        assert assessment.recoverability_kind is Recoverability.RECOVERABLE_BY_APPEAL
        assert assessment.verdict is Action.APPEAL

    def test_a_denied_claim_says_the_claim_was_refused(self):
        """The clerk is told which claim was refused."""
        charge = make_charge(documents=())
        claim = make_claim(claim_id="CLM-TEST-DENIED", status="denied")
        assessment = assess_one(charge, claims=(claim,), payers=(self._payer(),))
        assert "CLM-TEST-DENIED" in assessment.gaps[0].reason_text
        assert "appeal" in assessment.gaps[0].action_text.lower()
