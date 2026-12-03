"""The inputs: the charges, the claims, the payers, and the policy.

A medical practice sees a patient, does the work, and writes down a
charge against the patient's insurance plan. Later, a billing clerk
takes those charges and makes a claim out of them, and sends the claim
to the insurer. Between the charge and the claim there is a gap, and
the money behind that gap does not announce itself: an insurer only
tells you about a claim it has seen, so a charge that was never turned
into a claim simply disappears from the practice's own books as well.

This module holds what the practice's systems know. The judgement --
which charges will never be paid, what they are worth, and what to do
about each one -- is in `engine.py`, and the page the reader sees is
in `report.py`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum


class DocumentKind(str, Enum):
    """A piece of paperwork a payer can ask for.

    Payers do not all ask for the same things. A payer that requires a
    signed order for imaging does not care about the referral letter,
    and a charge under a payer that requires neither is clean however
    few documents are attached to it. The kinds are kept apart so that
    the tool can say which document is missing, rather than that
    "something" is missing.
    """

    #: The order the clinician signed for the service.
    SIGNED_ORDER = "signed_order"

    #: The report the imaging produced, where the service was imaging.
    IMAGING_REPORT = "imaging_report"

    #: The referral from the referring clinician, where the plan wants one.
    REFERRAL = "referral"

    #: The record of the clinical notes for the service.
    CLINICAL_NOTES = "clinical_notes"

    #: Any other document the payer calls for.
    OTHER = "other"

    @property
    def name(self) -> str:
        """The document's name, as a person would say it.

        The raw enum value is a machine name -- ``signed_order`` --
        which is not something to put in front of a person. This is
        what the document is called on a claim form.
        """
        return _DOCUMENT_NAMES[self]

    @property
    def article(self) -> str:
        """The word to put in front of the document's name.

        "An order", "a referral". The article depends on how the name
        starts, not on the name itself, so it is worked out from the
        first sound of the name.
        """
        first_letter = self.name[0].lower()
        if first_letter in "aeiou":
            return "an"
        return "a"


#: What each document is called on a claim form. The enum value is a
#: machine name; this is the name a person would use.
_DOCUMENT_NAMES = {
    DocumentKind.SIGNED_ORDER: "signed order",
    DocumentKind.IMAGING_REPORT: "imaging report",
    DocumentKind.REFERRAL: "referral",
    DocumentKind.CLINICAL_NOTES: "clinical notes",
    DocumentKind.OTHER: "document",
}


class GapKind(str, Enum):
    """A way a charge will not be paid.

    These are the ways money goes missing between a charge and a paid
    claim. They are kept apart because each one has a different
    remedy, and a practice that is told only that "something is
    wrong" cannot act.
    """

    #: The charge was never put on a claim at all.
    NEVER_SUBMITTED = "never_submitted"

    #: The claim went in without a document the payer asks for.
    MISSING_DOCUMENT = "missing_document"

    #: The claim went in after the payer's timely filing limit.
    LATE_FILED = "late_filed"

    #: The charge was billed to a payer that does not match the
    #: patient's cover, or to nobody at all.
    WRONG_PAYER = "wrong_payer"

    #: The payer wants a pre-authorisation and there was not one.
    NO_PRE_AUTHORISATION = "no_pre_authorisation"

    #: The documents on the claim say the service was something other
    #: than what was billed.
    CODE_CONTRADICTS = "code_contradicts"


class Recoverability(str, Enum):
    """Whether the money can still be got, and how.

    The distinction that matters to a practice manager is not "is
    there a problem" but "is this money gone or is this work". A
    charge that was never submitted is money that can simply be
    submitted. A charge filed after the payer's limit is money that
    cannot be got at all.
    """

    #: Nothing is wrong with this charge. It is on a claim, properly
    #: made, and the payer will pay it on the usual terms.
    CLEAN = "clean"

    #: The money can still be had, by doing something: filing the
    #: claim, getting a document, asking for an authorisation, or
    #: refiling with the right payer.
    RECOVERABLE = "recoverable"

    #: The money can still be had, but only by appealing a decision
    #: the payer has already made.
    RECOVERABLE_BY_APPEAL = "recoverable_by_appeal"

    #: The money cannot be had. Nothing anybody does now brings it
    #: back.
    UNRECOVERABLE = "unrecoverable"


class Action(str, Enum):
    """What the practice should do about a charge.

    The wording is what a billing clerk would be told to do, in the
    order a person would actually do it.
    """

    #: Nothing. The charge is clean.
    NOTHING = "nothing"

    #: Send the claim now.
    FILE_NOW = "file_it_now"

    #: Go and get the missing document, then send the claim.
    GET_THE_DOCUMENT = "get_the_document"

    #: Ask the payer for the authorisation, then send the claim.
    REQUEST_AUTHORISATION = "request_authorisation"

    #: Send the claim again, to the payer who actually covers this
    #: patient.
    REFILE_WITH_THE_RIGHT_PAYER = "refile_with_the_right_payer"

    #: Appeal the decision the payer has already made.
    APPEAL = "appeal"

    #: Work the claim that was filed in time, and leave the late one
    #: alone.
    #:
    #: A charge can sit on more than one claim. Where one of them was
    #: filed inside the payer's window and another was filed outside
    #: it, the money is still there on the first one. There is nothing
    #: to file and nothing to appeal: the clerk works the claim that
    #: the payer will pay, and does not chase the one it will not.
    WORK_THE_LIVE_CLAIM = "work_the_live_claim"

    #: Write the charge off. Nothing brings it back.
    WRITE_OFF = "write_it_off"


class Severity(str, Enum):
    """How much a charge is worth worrying about."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


#: The severity order, worst first.
SEVERITY_ORDER = (
    Severity.CRITICAL,
    Severity.HIGH,
    Severity.MEDIUM,
    Severity.LOW,
    Severity.NONE,
)


@dataclass(frozen=True, slots=True)
class Patient:
    """One patient of the practice.

    The patient is here so that charges can be counted per patient,
    and so that the report can tell the reader whose money it is. A
    practice manager almost always wants to know which patients the
    problems belong to, because those are the patients who will get a
    bill they should not get.
    """

    #: The practice's own reference for the patient.
    patient_id: str

    #: The patient's name, as the practice writes it.
    name: str

    #: The plan the patient is covered by, as the practice recorded it
    #: at the time of the visit.
    plan_id: str


@dataclass(frozen=True, slots=True)
class Payer:
    """One insurance plan the practice bills.

    Each payer has its own rules, and the rules are what the tool
    judges the charges against. They are facts about the payer's
    contract, not about the practice, and they differ from plan to
    plan: one payer wants a signed order, another wants a referral,
    a third wants neither.
    """

    #: The plan's own identifier.
    plan_id: str

    #: The plan's name, as a reader would say it.
    plan_name: str

    #: How many days after the date of service a claim may still be
    #: filed and paid. Past this the payer will not pay it, whatever
    #: the practice does.
    timely_filing_days: int

    #: The documents this payer asks for on every claim.
    required_documents: tuple[DocumentKind, ...] = ()

    #: Whether this payer wants a pre-authorisation before the
    #: service is done.
    requires_pre_authorisation: bool = False

    #: The codes this payer will not pay for without an
    #: authorisation.
    pre_authorisation_codes: tuple[str, ...] = ()

    def needs_pre_authorisation(self, procedure_code: str) -> bool:
        """Whether this payer wants an authorisation for this service.

        A payer that wants an authorisation for everything wants one
        for every charge. A payer that wants one only for particular
        services wants one for those services and not for the rest.
        """
        if not self.requires_pre_authorisation:
            return False
        if not self.pre_authorisation_codes:
            return True
        return procedure_code in self.pre_authorisation_codes


@dataclass(frozen=True, slots=True)
class Charge:
    """One piece of work done for a patient, and billed for.

    The charge is what the practice earned the right to be paid for.
    It is recorded on the day of service, and everything the tool
    judges it by hangs off that date: the timely filing limit, the
    documents, and the payer it was booked to.
    """

    #: The practice's own reference for the charge.
    charge_id: str

    #: The patient the work was done for.
    patient: Patient

    #: The day the work was done.
    date_of_service: date

    #: The code the work was billed under.
    procedure_code: str

    #: What was billed.
    charge_amount: float

    #: The plan the charge was booked to.
    plan_id: str

    #: Who did the work.
    provider: str

    #: The documents attached to the charge when it was booked.
    documents: tuple[DocumentKind, ...] = ()

    #: The code the paperwork on the claim actually supports, where it
    #: is different from the code that was billed.
    supported_code: str | None = None

    #: Whether the claim carried a pre-authorisation number.
    authorisation_number: str | None = None

    def has_document(self, kind: DocumentKind) -> bool:
        """Whether this charge carries the given document."""
        return kind in self.documents


@dataclass(frozen=True, slots=True)
class ClaimLine:
    """One charge put on a claim."""

    #: The charge this line is for.
    charge_id: str

    #: The amount billed on the line.
    billed: float


@dataclass(frozen=True, slots=True)
class Claim:
    """One submission to a payer.

    A claim carries one or more charges. The payer on the claim is the
    one the claim was sent to, and it is not always the plan the
    charge was booked to -- which is one of the ways money goes
    missing.
    """

    #: The practice's own reference for the claim.
    claim_id: str

    #: The payer the claim was sent to.
    plan_id: str

    #: The day the claim was submitted.
    submitted_on: date

    #: The charges on the claim.
    lines: tuple[ClaimLine, ...] = ()

    #: Where the claim has got to with the payer.
    #:
    #: ``submitted`` means the payer has it and has not said anything.
    #: ``denied`` means the payer has refused it and the practice can
    #: appeal. ``paid`` means it is not a problem any more.
    status: str = "submitted"

    def charge_ids(self) -> tuple[str, ...]:
        """The charges on this claim."""
        return tuple(line.charge_id for line in self.lines)


@dataclass(frozen=True, slots=True)
class Policy:
    """The practice's own assumptions.

    These are the numbers the business sets, not the numbers the
    payer sets: what it costs the practice to do the paperwork, what
    it costs to appeal, and where the severity bands are cut. Every
    one of them is used by the engine, and a setting that changed
    nothing would be a setting that lied to the reader.
    """

    #: What it costs the practice to chase up a missing document.
    document_chase_cost: float = 35.0

    #: What it costs the practice to file a claim that has been held
    #: back.
    filing_cost: float = 12.0

    #: What it costs the practice to appeal a denial.
    appeal_cost: float = 250.0

    #: The charge amount at which a gap is critical.
    critical_value: float = 5_000.0

    #: The charge amount at which a gap is high.
    high_value: float = 2_000.0

    #: The charge amount at which a gap is medium.
    medium_value: float = 500.0

    #: The day the review is done as at.
    #:
    #: Whether a charge can still be filed on time depends on what day
    #: it is, which would make the tool's answer change with the wall
    #: clock. The date is the practice's to set.
    as_at: date | None = None


@dataclass(frozen=True, slots=True)
class Book:
    """The charges, the claims, the payers, and the policy."""

    patients: tuple[Patient, ...]
    charges: tuple[Charge, ...]
    claims: tuple[Claim, ...]
    payers: tuple[Payer, ...]
    policy: Policy = field(default_factory=Policy)

    def payer(self, plan_id: str) -> Payer | None:
        """The payer with that plan id, if the book knows it."""
        for payer in self.payers:
            if payer.plan_id == plan_id:
                return payer
        return None


@dataclass(frozen=True, slots=True)
class Gap:
    """One way a charge will not be paid."""

    kind: GapKind

    #: Why it is a gap, in a sentence.
    reason_text: str

    #: What to do about it.
    action_text: str

    #: The action, as a thing the practice does.
    action: Action

    #: Whether the money can still be had.
    recoverability: Recoverability


@dataclass(frozen=True, slots=True)
class ChargeAssessment:
    """What the tool worked out about one charge."""

    charge: Charge

    #: The gaps found on this charge.
    gaps: tuple[Gap, ...]

    #: Whether the charge can still be paid at all.
    recoverable: bool

    #: The money at stake on this charge.
    #:
    #: This is the amount billed. It is the same figure whether the
    #: charge is clean or broken, and it is the figure the severity is
    #: cut on, so that the number in the row and the number in the
    #: band always mean the same thing.
    amount_at_stake: float

    #: What the practice would have to spend to get the money.
    recovery_cost: float

    #: How much this charge is worth worrying about.
    severity: Severity

    #: The claim the charge was found on, where it was found on one.
    claim: Claim | None = None

    @property
    def clean(self) -> bool:
        """Whether nothing is wrong with this charge."""
        return not self.gaps

    @property
    def recoverability_kind(self) -> Recoverability:
        """Whether the money on this charge can still be had.

        The charge takes the worst of its gaps. A charge with one gap
        that cannot be worked round and another that can is still a
        charge whose money is gone, and saying it is "recoverable"
        because one of its two problems has a remedy would be wrong.
        """
        if not self.gaps:
            return Recoverability.CLEAN
        if not self.recoverable:
            return Recoverability.UNRECOVERABLE
        if any(
            gap.recoverability is Recoverability.RECOVERABLE_BY_APPEAL
            for gap in self.gaps
        ):
            return Recoverability.RECOVERABLE_BY_APPEAL
        return Recoverability.RECOVERABLE

    @property
    def kinds(self) -> tuple[GapKind, ...]:
        """The kinds of gap on this charge."""
        return tuple(gap.kind for gap in self.gaps)

    @property
    def verdict(self) -> Action:
        """What the practice should do about this charge.

        Where a charge has more than one gap, the gaps are worked
        through in the order they appear and the first one that can be
        acted on is the one that is reported. There is no point
        telling a clerk to go and get a document for a charge that
        cannot be filed at all.

        A gap that says "write it off" is only reported where the
        money really is gone. Where the charge sits on more than one
        claim and one of them was filed late but another is still
        live, the money is not gone: the late claim is to be left
        alone, and the live one is to be worked. Telling the practice
        to write the charge off would take money off a patient's bill
        that the payer is about to pay, so the verdict follows the
        money and says the charge is to be worked, not written off.

        The fallback below is the case where every gap on the charge
        says "write it off" yet the money can still be had. That is
        only possible where one gap is unrecoverable and another is
        not, and the recoverable one is the only thing worth doing,
        so the charge is worked rather than written off.
        """
        if not self.gaps:
            return Action.NOTHING
        for gap in self.gaps:
            if gap.action is not Action.WRITE_OFF:
                return gap.action
        # Every gap is a write-off. If the money can still be had, the
        # charge is not to be written off.
        if self.recoverable:
            return Action.WORK_THE_LIVE_CLAIM
        return self.gaps[0].action
