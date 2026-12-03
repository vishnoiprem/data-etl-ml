"""What the reader sees.

The report is what the tool is for. These tests are about the things
that would mislead a reader: a headline that does not say what it
covers, a charge labelled one way and told to do another, a figure
that is not available on a charge where it cannot be, and a per-patient
number that carries another patient's money.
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
    Patient,
    Payer,
    Policy,
    assess,
    render_book,
    render_charge,
    render_charges,
    render_patients,
    render_report,
)

AS_AT = date(2026, 12, 3)


def make_patient(
    patient_id: str = "PT-RPT-0001",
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
    charge_id: str = "CHG-RPT-0001",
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
    claim_id: str = "CLM-RPT-0001",
    plan_id: str = "BCBS-PPO",
    submitted_on: date = date(2026, 10, 10),
    charge_ids: tuple[str, ...] = ("CHG-RPT-0001",),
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


def build_book() -> Book:
    """A book with one of everything."""
    first = make_patient("PT-RPT-0001", "Marisol Alvarez")
    second = make_patient("PT-RPT-0002", "Devon Barnes")

    clean = make_charge(
        "CHG-RPT-0001",
        patient=first,
        charge_amount=240.0,
        procedure_code="CPT-99214",
        documents=(DocumentKind.SIGNED_ORDER,),
    )
    filed = make_charge(
        "CHG-RPT-0002", patient=first, charge_amount=1_480.0, procedure_code="CPT-93000"
    )
    late = make_charge(
        "CHG-RPT-0003",
        patient=second,
        charge_amount=3_150.0,
        date_of_service=date(2026, 6, 12),
        procedure_code="CPT-73721",
    )
    never = make_charge(
        "CHG-RPT-0004",
        patient=second,
        charge_amount=8_400.0,
        date_of_service=date(2026, 10, 3),
    )
    wrong = make_charge(
        "CHG-RPT-0005",
        patient=second,
        charge_amount=310.0,
        plan_id="UHC-CHOICE",
        procedure_code="CPT-99213",
    )

    charges = (clean, filed, late, never, wrong)
    claims = (
        make_claim("CLM-RPT-0001", charge_ids=("CHG-RPT-0001",)),
        make_claim("CLM-RPT-0002", charge_ids=("CHG-RPT-0002",)),
        make_claim(
            "CLM-RPT-0003",
            charge_ids=("CHG-RPT-0003",),
            submitted_on=date(2026, 11, 12),
        ),
        make_claim("CLM-RPT-0005", charge_ids=("CHG-RPT-0005",)),
    )
    payers = (
        make_payer(required_documents=(DocumentKind.SIGNED_ORDER,)),
        make_payer(
            plan_id="UHC-CHOICE",
            plan_name="UnitedHealthcare Choice Plus",
            timely_filing_days=90,
        ),
    )
    return Book(
        patients=(first, second),
        charges=charges,
        claims=claims,
        payers=payers,
        policy=Policy(
            critical_value=5_000.0,
            high_value=2_000.0,
            medium_value=500.0,
            as_at=AS_AT,
        ),
    )


class TestTheHeadline:
    """The top of the page."""

    def test_it_counts_the_charges(self):
        assessments = assess(build_book())
        text = render_book(assessments)
        assert f"{len(assessments)} charges in the book" in text

    def test_it_counts_the_broken_charges(self):
        assessments = assess(build_book())
        broken = sum(1 for a in assessments if a.gaps)
        text = render_book(assessments)
        assert f"{broken} of them have something wrong with them" in text

    def test_it_counts_the_clean_charges(self):
        assessments = assess(build_book())
        clean = sum(1 for a in assessments if not a.gaps)
        text = render_book(assessments)
        assert f"{clean} of them are clean" in text

    def test_the_totals_say_how_many_charges_they_cover(self):
        """A total without a population is a number the reader has to
        guess at.
        """
        assessments = assess(build_book())
        broken = sum(1 for a in assessments if a.gaps)
        text = render_book(assessments)
        assert f"is what it costs to fix the {broken} broken charges" in text

    def test_the_two_halves_of_the_money_add_up_to_the_headline(self):
        """A reader who adds the two halves has to get the headline.

        The money that is gone and the money that can still be had are
        two halves of the same figure. If they do not add up, one of
        the three lines is wrong.
        """
        from mep import total_at_stake, total_recoverable, total_unrecoverable

        assessments = assess(build_book())
        text = render_book(assessments)
        headline = total_at_stake(assessments)
        gone = total_unrecoverable(assessments)
        still_had = total_recoverable(assessments)
        assert gone + still_had == pytest.approx(headline)
        assert f"{headline:,.2f} is what it costs to fix" in text
        assert f"{gone:,.2f} of that is gone for good" in text
        assert f"{still_had:,.2f} of it can still be had" in text

    def test_it_names_the_worst_severity(self):
        text = render_book(assess(build_book()))
        assert "the worst of them is critical" in text

    def test_it_lists_the_gaps_it_found(self):
        text = render_book(assess(build_book()))
        assert "the gaps on the book are:" in text

    def test_the_headline_is_the_sum_of_the_rows(self):
        """The reader can add up the rows and get the headline."""
        assessments = assess(build_book())
        text = render_book(assessments)
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        rows = [
            line.strip().split()[1]
            for line in attention.splitlines()
            if line.strip()
        ]
        total = float(rows[0].replace(",", ""))
        for row in rows[1:]:
            total += float(row.replace(",", ""))
        headline = [
            line.strip()
            for line in text.splitlines()
            if "is what it costs to fix" in line
        ][0]
        assert f"{total:,.2f}" in headline


class TestTheAttentionList:
    """The charges the reader should open."""

    def test_it_lists_the_broken_charges(self):
        text = render_book(assess(build_book()))
        assert "CHG-RPT-0002" in text
        assert "CHG-RPT-0004" in text

    def test_it_does_not_list_the_clean_charges(self):
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "CHG-RPT-0001" not in attention

    def test_the_figure_beside_a_charge_is_the_amount_billed(self):
        """One measure on every charge."""
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "8,400.00" in attention
        assert "3,150.00" in attention

    def test_it_says_what_to_do_about_each_charge(self):
        text = render_book(assess(build_book()))
        assert "file it now" in text
        assert "write it off" in text
        assert "get the document" in text

    def test_the_charges_are_in_the_worst_first(self):
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        positions = [
            attention.index("CHG-RPT-0004"),
            attention.index("CHG-RPT-0003"),
            attention.index("CHG-RPT-0002"),
            attention.index("CHG-RPT-0005"),
        ]
        assert positions == sorted(positions)

    def test_the_list_shows_the_gap_kinds(self):
        text = render_book(assess(build_book()))
        attention = text.split("WHAT NEEDS ATTENTION")[1].split("WHAT TO DO")[0]
        assert "never_submitted" in attention
        assert "late_filed" in attention


class TestWhatToDo:
    """The instructions."""

    def test_it_gives_the_reason_and_the_action(self):
        text = render_book(assess(build_book()))
        assert "WHAT TO DO" in text
        assert text.count("WHAT TO DO        ") >= 2

    def test_it_names_the_patient_the_money_belongs_to(self):
        """The reader has to know whose money it is."""
        text = render_book(assess(build_book()))
        assert "Patient PT-RPT-0001" in text
        assert "Marisol Alvarez" in text

    def test_it_explains_the_late_filing_in_days(self):
        text = render_book(assess(build_book()))
        assert "63 days late" in text

    def test_it_says_the_filing_deadline(self):
        text = render_book(assess(build_book()))
        assert "had to be in by 2026-09-10" in text


class TestTheChargeBlock:
    """One charge's own block."""

    def _block(self, charge_id: str) -> list[str]:
        assessments = assess(build_book())
        for assessment in assessments:
            if assessment.charge.charge_id == charge_id:
                return render_charge(assessment, Policy(as_at=AS_AT))
        raise AssertionError(f"no charge {charge_id}")

    def test_it_shows_the_amount_and_the_dates(self):
        block = self._block("CHG-RPT-0002")
        text = "\n".join(block)
        assert "1,480.00" in text
        assert "2026-09-21" not in text
        assert "2026-10-01" in text

    def test_it_says_what_to_do(self):
        block = self._block("CHG-RPT-0004")
        text = "\n".join(block)
        assert "verdict         file it now" in text

    def test_a_clean_charge_shows_no_cost_to_fix(self):
        """Nothing is wrong with it, so there is nothing to spend on
        it. Putting a figure on a clean charge would price work
        nobody does.
        """
        block = self._block("CHG-RPT-0001")
        text = "\n".join(block)
        assert "cost to fix     nothing to fix" in text
        assert "can be recovered clean, nothing is wrong with it" in text

    def test_a_clean_charge_shows_no_money_at_stake(self):
        """The headline only counts the broken charges.

        A clean charge is not money in trouble, so printing an amount
        beside it would make the block answer a different question
        from the one the headline answers, and a reader who added the
        two together would get a figure that means nothing.
        """
        block = self._block("CHG-RPT-0001")
        text = "\n".join(block)
        assert "money at stake  nothing at stake, this charge is clean" in text
        assert "money at stake  240.00" not in text

    def test_a_clean_charge_says_it_has_no_gaps(self):
        block = self._block("CHG-RPT-0001")
        text = "\n".join(block)
        assert "gap                none" in text

    def test_a_broken_charge_lists_its_gaps(self):
        block = self._block("CHG-RPT-0002")
        text = "\n".join(block)
        assert "gap                missing_document" in text

    def test_a_charge_that_was_never_filed_says_so(self):
        block = self._block("CHG-RPT-0004")
        text = "\n".join(block)
        assert "none, this charge was never filed" in text

    def test_a_charge_that_cannot_be_recovered_says_so(self):
        block = self._block("CHG-RPT-0003")
        text = "\n".join(block)
        assert "can be recovered unrecoverable" in text

    def test_an_unrecoverable_charge_costs_nothing_to_fix(self):
        """A write-off is a bookkeeping entry, not work."""
        block = self._block("CHG-RPT-0003")
        text = "\n".join(block)
        assert "cost to fix     0.00" in text


class TestThePatientList:
    """The money each patient has on the book."""

    def test_it_lists_each_patient_with_their_own_money(self):
        """One patient's charge must never be counted against
        another patient's total.
        """
        assessments = assess(build_book())
        text = render_patients(assessments)
        assert "PT-RPT-0001" in text
        assert "PT-RPT-0002" in text

    def test_the_patient_figures_add_up_to_the_headline(self):
        from mep import patient_totals, total_at_stake

        assessments = assess(build_book())
        totals = patient_totals(assessments)
        assert sum(totals.values()) == total_at_stake(assessments)

    def test_the_figures_are_the_patients_own_rows(self):
        from mep import patient_totals

        assessments = assess(build_book())
        totals = patient_totals(assessments)
        first = totals["PT-RPT-0001"]
        second = totals["PT-RPT-0002"]
        # Marisol has the 1,480 charge; Devon has the 3,150, the
        # 8,400 and the 310.
        assert first == 1_480.0
        assert second == 3_150.0 + 8_400.0 + 310.0

    def test_it_says_how_many_charges_each_patient_has(self):
        assessments = assess(build_book())
        text = render_patients(assessments)
        assert "1 broken charge" in text
        assert "3 broken charges" in text


class TestTheWholeReport:
    """The whole page."""

    def test_it_has_every_heading(self):
        text = render_report(assess(build_book()), Policy(as_at=AS_AT))
        for heading in (
            "MEP SUBMITTAL GAP FINDER",
            "WHAT NEEDS ATTENTION",
            "WHAT TO DO",
            "WHAT THE GAPS MEAN",
            "WHAT THE SEVERITIES MEAN",
            "THE PATIENTS",
            "THE CHARGES",
        ):
            assert heading in text

    def test_it_explains_every_gap_kind(self):
        text = render_report(assess(build_book()), Policy(as_at=AS_AT))
        for kind in (
            "never_submitted",
            "missing_document",
            "late_filed",
            "wrong_payer",
            "no_pre_authorisation",
            "code_contradicts",
        ):
            assert kind in text

    def test_it_explains_every_severity(self):
        text = render_report(assess(build_book()), Policy(as_at=AS_AT))
        for severity in ("critical", "high", "medium", "low", "none"):
            assert severity in text

    def test_every_charge_gets_a_block(self):
        text = render_report(assess(build_book()), Policy(as_at=AS_AT))
        for number in (
            "CHG-RPT-0001",
            "CHG-RPT-0002",
            "CHG-RPT-0003",
            "CHG-RPT-0004",
            "CHG-RPT-0005",
        ):
            assert number in text

    def test_an_empty_book_does_not_crash(self):
        empty = Book(
            patients=(),
            charges=(),
            claims=(),
            payers=(),
            policy=Policy(as_at=AS_AT),
        )
        text = render_report(assess(empty), empty.policy)
        assert "0 charges in the book" in text

    def test_a_book_with_nothing_wrong_does_not_crash(self):
        book = build_book()
        clean_book = Book(
            patients=book.patients,
            charges=(),
            claims=(),
            payers=book.payers,
            policy=book.policy,
        )
        text = render_report(assess(clean_book), clean_book.policy)
        assert "0 charges in the book" in text
