"""The judgement.

Which charges will never be paid, what they are worth, and what the
practice should do about each one.

The rules here are the ones a practice manager would state out loud:
work done but never claimed, work claimed without the paperwork the
payer wants, work claimed too late to be paid, work claimed against
the wrong payer, work done without the authorisation the payer
requires, and work billed under a code the paperwork does not
support.

The order of the checks matters and is deliberate. The timing check
comes first, because a charge filed after the payer's limit is
unpayable whatever else is wrong with it, and a report that says
"get the missing document" for a charge that can never be filed is
wasting the clerk's morning.

Two things about a charge are worth stating up front, because both of
them decide real money and both of them used to be got wrong.

**A charge can be on more than one claim.** A practice that files a
claim and then has to file a corrected one ends up with the same
charge on two submissions. The tool therefore looks at every claim
carrying the charge and not at whichever one happens to come first in
a list. The order of the claims is not a fact about the world, and
the answer must not depend on it.

**A claim the payer has already paid is not a problem.** The money has
arrived. There is no gap on it, no money at stake on it, and nothing
for a clerk to do. A claim the payer has refused, on the other hand,
is a problem whose remedy is an appeal rather than a phone call.

Whether the money is gone is read off each gap's own recoverability
rather than off the kind of the gap. A claim filed late is usually
money gone -- but not where the same charge also sits on a claim that
was filed in time, because the money can still be had on the live one.
"""

from __future__ import annotations

from datetime import date, timedelta

from mep.model import (
    Action,
    Book,
    Charge,
    ChargeAssessment,
    Claim,
    DocumentKind,
    Gap,
    GapKind,
    Payer,
    Policy,
    Recoverability,
    Severity,
)


def _days_between(start: date, end: date) -> int:
    """The number of days from one date to another."""
    return (end - start).days


def _filing_deadline(charge: Charge, payer: Payer) -> date:
    """The last day a claim for this charge can be filed and paid.

    The clock runs from the **date of service**, not from the date the
    claim was submitted. This is worth being explicit about, because
    the other reading is easy to reach for and it is wrong.

    The payer is saying: "tell me about this work within so many
    days of the day you did it." The date of service is the day the
    work happened. The submission date is the day the practice got
    round to it, and measuring from there would give every slow
    practice a free extension of the payer's clock -- and would make
    a charge filed on time look late simply because the claim sat in
    a queue. Every row on the book would be measured against the
    wrong day, in both directions.
    """
    return charge.date_of_service + timedelta(days=payer.timely_filing_days)


def _claims_for(charge: Charge, claims: tuple[Claim, ...]) -> tuple[Claim, ...]:
    """Every claim this charge was put on.

    A charge can legitimately sit on more than one claim. A practice
    that files a claim and then has to file a corrected one, or a
    second one after the first was rejected, ends up with the same
    charge on two submissions. It is a normal thing and the tool has
    to cope with it.

    The order of the claims is not a fact about the world. Two claims
    carrying the same charge can be in any order, and the answer the
    tool gives must not depend on which one happens to be first in a
    tuple. Reading only the first match and ignoring the rest is the
    way a charge gets reported as a thousand pounds gone for good on
    one run and as perfectly clean on the next, with the same book
    underneath both.
    """
    return tuple(
        claim for claim in claims if charge.charge_id in claim.charge_ids()
    )


def _claim_for(
    charge: Charge,
    claims: tuple[Claim, ...],
    payer: Payer | None = None,
) -> Claim | None:
    """The claim this charge was put on, if it was put on one.

    Where the charge sits on more than one claim, this is the claim
    the tool treats as the main one: the one the practice can still do
    something with. A claim the payer has paid comes first, because
    the money has arrived and there is nothing to chase. Failing
    that, a claim that was filed in time comes before one that was
    filed late, because a late claim is one the payer will refuse and
    there is no work to do on it. Failing that, a claim that is still
    with the payer comes before one that has been refused.

    The choice does not depend on the order the claims are in. It is
    made on what each claim's own facts say, so that the same book
    always produces the same report.
    """
    carrying = _claims_for(charge, claims)
    if not carrying:
        return None

    for claim in carrying:
        if claim.status == "paid":
            return claim

    deadline = (
        _filing_deadline(charge, payer) if payer is not None else None
    )

    def _in_time(claim: Claim) -> bool:
        if deadline is None:
            return True
        return claim.submitted_on <= deadline

    for claim in carrying:
        if _in_time(claim) and claim.status != "denied":
            return claim
    for claim in carrying:
        if claim.status != "denied":
            return claim
    return carrying[0]


def _late_filed_gap(
    charge: Charge,
    payer: Payer | None,
    claim: Claim | None,
    carrying: tuple[Claim, ...] = (),
) -> Gap | None:
    """The charge was filed after the payer's limit.

    This is measured from the date of service. Where the charge was
    never submitted at all, this gap does not apply: nothing was
    filed, so nothing was filed late. The charge is dealt with as a
    charge that was never submitted, and it is dealt with in its own
    right below.

    Where the practice does not know the plan the charge was booked
    to, there is no window to measure against, and the tool does not
    invent one. A limit of zero days would call every claim late,
    which is a rule that fires more broadly than its subject.

    **A charge is only lost if every claim carrying it is late.**
    Where the same charge was put on two claims, one filed in time
    and one filed late, the money is not gone: the claim that was
    filed in time is still live, and the payer will pay that one. The
    late claim is dead, but a dead claim on a charge that also has a
    live one is not money lost, and telling the practice to write the
    charge off would take money off a patient's bill that the payer
    is going to pay.

    So the rule is: the charge is late only where **no** claim
    carrying it can still be paid. Where some can and some cannot,
    the late ones are still worth telling the clerk about -- so that
    nobody chases the dead one -- but the money is recoverable and
    the gap says so.

    The action follows the money. Where the money is gone, the gap
    says to write the charge off. Where a live claim is still carrying
    the money, the gap does not say that: the charge is to be worked
    on the live claim, and the clerk is told which one that is. A
    charge with a live claim behind it is not a charge to be written
    off, and a verdict of "appeal it" would send the clerk to the
    wrong desk, so the recoverable late gap carries the action that
    matches what is actually to be done.

    The rule looks at every claim carrying the charge, so the answer
    is the same whichever order the claims are in.
    """
    if claim is None:
        return None

    if payer is None:
        return None

    deadline = _filing_deadline(charge, payer)

    # Every claim carrying this charge, including the main one.
    every = carrying if carrying else (claim,)
    late = [other for other in every if other.submitted_on > deadline]
    if not late:
        # Not one claim carrying this charge was filed late.
        return None

    live = [
        other
        for other in every
        if other.submitted_on <= deadline and other.status != "denied"
    ]

    if live:
        # There is still a route to being paid. The late claim is
        # named so the clerk does not chase it, but the money is not
        # lost and the remedy is to work the live claim.
        live_claim = live[0]
        late_ids = ", ".join(sorted(other.claim_id for other in late))
        return Gap(
            kind=GapKind.LATE_FILED,
            reason_text=(
                f"The work was done on {charge.date_of_service.isoformat()} and "
                f"{payer.plan_name} allows {payer.timely_filing_days} days to file "
                f"it, so the claim had to be in by {deadline.isoformat()}. Claim "
                f"{late_ids} went in after that date, and the payer will not "
                f"pay a claim filed outside the window. Claim "
                f"{live_claim.claim_id} was filed on "
                f"{live_claim.submitted_on.isoformat()} and is still live, so "
                f"the money is not lost -- but do not chase the late one."
            ),
            action_text=(
                f"Work claim {live_claim.claim_id}, which was filed in time. "
                f"Leave the late claim alone; the payer will not pay it."
            ),
            action=Action.WORK_THE_LIVE_CLAIM,
            recoverability=Recoverability.RECOVERABLE,
        )

    # Every claim carrying this charge was filed late, so the money
    # really is gone. The gap names the main claim because that is the
    # one on the report, and it says how late it was.
    days_late = _days_between(deadline, claim.submitted_on)
    return Gap(
        kind=GapKind.LATE_FILED,
        reason_text=(
            f"The work was done on {charge.date_of_service.isoformat()} and "
            f"{payer.plan_name} allows {payer.timely_filing_days} days to file "
            f"it, so the claim had to be in by {deadline.isoformat()}. The claim "
            f"went in on {claim.submitted_on.isoformat()}, {days_late} days late. "
            f"The payer will not pay a claim filed outside that window."
        ),
        action_text=(
            "Write the charge off and take it off the patient's bill. Nothing "
            "brings a late claim back."
        ),
        action=Action.WRITE_OFF,
        recoverability=Recoverability.UNRECOVERABLE,
    )


def _never_submitted_gap(
    charge: Charge, payer: Payer | None, policy: Policy
) -> Gap | None:
    """The charge was never put on a claim.

    This is the worst of the gaps in the way that matters most: the
    practice will never hear about this charge from the payer, because
    the payer has never seen it. It sits on the patient's statement and
    then it sits on the practice's own books until somebody goes and
    looks for it.
    """
    if payer is None:
        return Gap(
            kind=GapKind.WRONG_PAYER,
            reason_text=(
                f"The charge was booked to plan {charge.plan_id!r}, and the "
                f"practice does not know a plan by that name, so there is no "
                f"payer to bill and no claim to make."
            ),
            action_text=(
                "Find out which plan covers this patient, book the charge to "
                "that plan, and file the claim."
            ),
            action=Action.REFILE_WITH_THE_RIGHT_PAYER,
            recoverability=Recoverability.RECOVERABLE,
        )

    deadline = _filing_deadline(charge, payer)
    today = policy.as_at or date.today()

    if today > deadline:
        days_late = _days_between(deadline, today)
        return Gap(
            kind=GapKind.LATE_FILED,
            reason_text=(
                f"The work was done on {charge.date_of_service.isoformat()} and "
                f"{payer.plan_name} allows {payer.timely_filing_days} days to "
                f"file it, so the claim had to be in by {deadline.isoformat()}. "
                f"Nothing was filed at all, and it is now {days_late} days past "
                f"that date."
            ),
            action_text=(
                "Write the charge off and take it off the patient's bill. "
                "Nothing brings a late claim back."
            ),
            action=Action.WRITE_OFF,
            recoverability=Recoverability.UNRECOVERABLE,
        )

    return Gap(
        kind=GapKind.NEVER_SUBMITTED,
        reason_text=(
            f"The work was done on {charge.date_of_service.isoformat()} and was "
            f"coded and billed, but no claim has ever been made on it. "
            f"{payer.plan_name} will not know it is owed anything, and neither "
            f"will the practice, because an insurer only tells you about a "
            f"claim it has seen."
        ),
        action_text=(
            f"File the claim now. {payer.plan_name} will pay it until "
            f"{deadline.isoformat()}, after which it will not."
        ),
        action=Action.FILE_NOW,
        recoverability=Recoverability.RECOVERABLE,
    )


def _wrong_payer_gap(
    charge: Charge, payer: Payer | None, claim: Claim
) -> Gap | None:
    """The claim went to a payer that is not the one the charge is for.

    Either the charge was booked to the wrong plan, or the claim was
    sent to the wrong plan. Either way the claim is not with the payer
    that owes for this patient, so it will not be paid.

    The comparison is between the claim and the **charge**, not
    between the claim and the patient's cover on file. The charge is
    what was billed, so the charge is what the claim has to match.
    Comparing against the patient's cover instead would report a
    charge booked to the wrong plan as a claim sent to the wrong
    payer, and the two have different remedies.
    """
    if claim.plan_id == charge.plan_id:
        return None

    booked = _payer_label(charge.plan_id)
    sent_to = _payer_label(claim.plan_id)
    return Gap(
        kind=GapKind.WRONG_PAYER,
        reason_text=(
            f"The charge was booked to {booked} but the claim was sent to "
            f"{sent_to}. The claim is with a payer that does not owe for this "
            f"patient, so it will not be paid by either."
        ),
        action_text=(
            f"Take the claim off {sent_to} and send it to {booked}, or change "
            f"the charge to the payer the patient is really covered by, and "
            f"send it there."
        ),
        action=Action.REFILE_WITH_THE_RIGHT_PAYER,
        recoverability=Recoverability.RECOVERABLE,
    )


def _payer_label(plan_id: str) -> str:
    """A payer's name, as a reader would say it."""
    return plan_id


def _missing_document_gap(charge: Charge, payer: Payer) -> Gap | None:
    """The claim went in without a document this payer asks for.

    The rule only fires where the payer actually asks for the
    document. A payer that wants no documents at all does not get a
    documentation gap on every charge in the practice, and a payer that
    wants a referral but not an order does not get an order gap. The
    document that is missing has to be one this payer, on this code,
    actually names.
    """
    for kind in payer.required_documents:
        if charge.has_document(kind):
            continue
        return Gap(
            kind=GapKind.MISSING_DOCUMENT,
            reason_text=(
                f"{payer.plan_name} pays for {charge.procedure_code} only when "
                f"{kind.article} {kind.name} is on the claim, and this claim has "
                f"no {kind.name} with it. The payer will deny the claim "
                f"without it."
            ),
            action_text=(
                f"Get {kind.article} {kind.name} on the file and send it with "
                f"the claim. If the payer has already denied it, appeal with "
                f"the {kind.name} attached."
            ),
            action=Action.GET_THE_DOCUMENT,
            recoverability=Recoverability.RECOVERABLE,
        )
    return None


def _pre_authorisation_gap(charge: Charge, payer: Payer) -> Gap | None:
    """The service was done without the authorisation the payer wanted.

    A payer that wants an authorisation for a service wants one for
    that service and not for the rest of the practice's work. The rule
    only fires for the codes the payer names.
    """
    if not payer.needs_pre_authorisation(charge.procedure_code):
        return None

    if charge.authorisation_number:
        return None

    return Gap(
        kind=GapKind.NO_PRE_AUTHORISATION,
        reason_text=(
            f"{payer.plan_name} pays for {charge.procedure_code} only where it "
            f"was authorised first, and there is no authorisation number on "
            f"this claim."
        ),
        action_text=(
            f"Ask {payer.plan_name} to authorise {charge.procedure_code} "
            f"retrospectively and put the number on the claim. If they will "
            f"not, appeal the denial."
        ),
        action=Action.REQUEST_AUTHORISATION,
        recoverability=Recoverability.RECOVERABLE,
    )


def _code_contradicts_gap(charge: Charge, payer: Payer) -> Gap | None:
    """The paperwork does not support the code that was billed.

    The charge was billed under one code and the documents on the
    claim describe a different service. The payer pays for what the
    documents say, not for what was billed, so the claim comes back
    short or comes back refused.
    """
    if charge.supported_code is None:
        return None

    if charge.supported_code == charge.procedure_code:
        return None

    return Gap(
        kind=GapKind.CODE_CONTRADICTS,
        reason_text=(
            f"The charge was billed as {charge.procedure_code} but the "
            f"paperwork on the claim supports {charge.supported_code}. The "
            f"payer pays for the service the documents describe, so this will "
            f"come back short or come back refused."
        ),
        action_text=(
            f"Ask the payer to reprocess the claim on "
            f"{charge.supported_code}, and correct the charge to match so the "
            f"books agree with what was paid."
        ),
        action=Action.APPEAL,
        recoverability=Recoverability.RECOVERABLE_BY_APPEAL,
    )


def _gaps_for(
    charge: Charge,
    claim: Claim | None,
    payer: Payer | None,
    policy: Policy,
    carrying: tuple[Claim, ...] = (),
) -> list[Gap]:
    """Every way this charge will not be paid.

    The order is the order the clerk should work in, and it is the
    order the report lists them in.

    One payer governs the whole charge: the plan the charge was
    booked to. That is the plan the patient is covered by, so it is
    the plan whose timely filing limit applies and the plan whose
    paperwork rules apply -- a claim that is put right and refiled
    will land with that payer, so that is the payer whose rules the
    paperwork has to meet.
    """
    gaps: list[Gap] = []

    # 0. Has the payer already paid this charge?
    #
    # A claim the payer has paid is not a problem any more. The money
    # has arrived. There is no gap to report on it, no money at stake
    # on it, and nothing for a clerk to do about it. Reporting a paid
    # charge as a missing-document problem would put the charge's
    # full amount into the headline as money in trouble when the
    # practice has already been paid, and would send a clerk looking
    # for a document that has already served its purpose.
    #
    # Where the charge sits on more than one claim and any one of
    # them has been paid, the money has arrived and the charge is
    # clean. A paid claim settles the charge wherever else it also
    # appears.
    if any(other.status == "paid" for other in carrying):
        return gaps

    # 1. Was the charge ever filed at all?
    if claim is None:
        never = _never_submitted_gap(charge, payer, policy)
        if never is not None:
            gaps.append(never)
    else:
        # 2. Did it go to the payer that owes for this patient?
        #
        # This comes before the filing limit. A claim that went to
        # the wrong payer has not really been filed with the payer
        # that owes for it, so the window that matters is the one it
        # will be filed under once it is put right.
        wrong = _wrong_payer_gap(charge, payer, claim)
        if wrong is not None:
            gaps.append(wrong)

        # 3. Was it filed in time? Measured from the date of service.
        late = _late_filed_gap(charge, payer, claim, carrying)
        if late is not None:
            gaps.append(late)
            if late.recoverability is Recoverability.UNRECOVERABLE:
                # Nothing else can be worked round. A claim that is
                # outside the filing window is not paid whatever
                # paperwork is attached to it, so there is no point
                # telling the clerk to go and get a document.
                return gaps

    # From here on the paperwork is judged against the plan the
    # charge was booked to. Where the practice does not know that
    # plan, there is nothing to check the paperwork against.
    if payer is None:
        return gaps

    # The paperwork is only a gap on a claim that has been filed. A
    # charge that has never been submitted has no claim to be missing
    # a document from, and reporting it as one would put two
    # problems on one charge where there is only one.
    if claim is None:
        return gaps

    # 4. Is the paperwork the payer asks for attached?
    missing = _missing_document_gap(charge, payer)
    if missing is not None:
        gaps.append(missing)

    # 5. Was the service authorised first?
    unauthorised = _pre_authorisation_gap(charge, payer)
    if unauthorised is not None:
        gaps.append(unauthorised)

    # 6. Does the paperwork support the code that was billed?
    contradicts = _code_contradicts_gap(charge, payer)
    if contradicts is not None:
        gaps.append(contradicts)

    # 7. Has the payer already refused this claim?
    #
    # A denied claim has been through the payer's process and come
    # back refused. The paperwork gaps above are the reasons it came
    # back refused, but the remedy is no longer to go and get the
    # paperwork right and resubmit -- the payer has already said no.
    # The remedy is to appeal, and to appeal costs the practice money
    # and takes time.
    #
    # So where the payer has denied the claim, the gap is marked as
    # one that can be had **by appeal**, and the action becomes the
    # appeal. That is a different thing from a gap the practice can
    # simply put right, and a practice manager reading "recoverable"
    # against a denied claim would think it could just chase the
    # document, which is not what happens.
    if claim.status == "denied":
        gaps = [_as_an_appeal(gap, claim) for gap in gaps]

    return gaps


def _as_an_appeal(gap: Gap, claim: Claim) -> Gap:
    """The same gap, on a claim the payer has already refused.

    The problem has not changed and the money is still the practice's
    to chase, but the way it is chased has. The payer has said no, so
    the remedy is an appeal rather than a phone call and a
    resubmission.
    """
    if gap.recoverability is Recoverability.UNRECOVERABLE:
        # There is no appeal that brings back a claim filed outside
        # the window. Nothing about a denial changes that.
        return gap
    return Gap(
        kind=gap.kind,
        reason_text=(
            f"{gap.reason_text} The payer has already refused this claim "
            f"({claim.claim_id}), so the only way to get the money now is "
            f"to appeal."
        ),
        action_text=(
            f"Appeal the refusal on {claim.claim_id}. Put the paperwork "
            f"together again with the appeal and send it to the payer."
        ),
        action=Action.APPEAL,
        recoverability=Recoverability.RECOVERABLE_BY_APPEAL,
    )


def _severity_for(amount: float, policy: Policy) -> Severity:
    """How much a charge is worth worrying about.

    The band is cut on the **amount billed**, which is the same figure
    the row prints and the same figure the total adds up. This is
    worth being explicit about, because it looks like there is a
    better number to band on -- the money that will not come back, or
    the share of the charge that is lost -- and both of those are
    wrong.

    The unrecoverable money is a share of the amount by construction,
    so a band cut on the share would rate every charge the same way
    whatever it is worth: a five-thousand-dollar charge and a
    fifty-dollar charge that is entirely lost would come out in the
    same band. The bands would be measuring the proportion of the
    charge that is lost, which says nothing about how much money the
    practice is about to lose.

    What matters is how much money is in trouble. A ten-thousand
    dollar charge that is about to be denied is a bigger problem than
    a two-hundred dollar one, and the band has to say so.
    """
    if amount >= policy.critical_value:
        return Severity.CRITICAL
    if amount >= policy.high_value:
        return Severity.HIGH
    if amount >= policy.medium_value:
        return Severity.MEDIUM
    if amount > 0.0:
        return Severity.LOW
    return Severity.NONE


def _recovery_cost(
    charge: Charge, gaps: list[Gap], policy: Policy
) -> float:
    """What the practice would have to spend to get the money.

    Nothing at all on a clean charge, because there is nothing to do.
    Nothing at all on a charge that cannot be recovered either: a
    write-off is a bookkeeping entry, not work somebody does, and
    putting a cost on it would price something that does not happen.

    The test for "cannot be recovered" is the gap's own
    recoverability, for the same reason it is everywhere else: a late
    claim on a charge that also has a live claim is not money gone, and
    working the live one costs what working any live claim costs.
    """
    if not gaps:
        return 0.0
    if any(
        gap.recoverability is Recoverability.UNRECOVERABLE for gap in gaps
    ):
        return 0.0

    cost = 0.0
    kinds = {gap.kind for gap in gaps}
    if GapKind.NEVER_SUBMITTED in kinds:
        cost += policy.filing_cost
    if GapKind.MISSING_DOCUMENT in kinds:
        cost += policy.document_chase_cost
    if GapKind.NO_PRE_AUTHORISATION in kinds:
        cost += policy.document_chase_cost
    if GapKind.WRONG_PAYER in kinds:
        cost += policy.filing_cost
    if GapKind.CODE_CONTRADICTS in kinds:
        cost += policy.appeal_cost
    elif any(
        gap.recoverability is Recoverability.RECOVERABLE_BY_APPEAL for gap in gaps
    ):
        # A gap the practice can only get the money for by appealing
        # costs an appeal. A contradiction is already an appeal and is
        # counted once, not twice.
        cost += policy.appeal_cost
    return cost


def assess_charge(
    charge: Charge,
    claims: tuple[Claim, ...],
    payers: tuple[Payer, ...],
    policy: Policy,
) -> ChargeAssessment:
    """Work out what will happen to one charge."""

    def _payer(plan_id: str) -> Payer | None:
        for payer in payers:
            if payer.plan_id == plan_id:
                return payer
        return None

    carrying = _claims_for(charge, claims)
    payer = _payer(charge.plan_id)
    claim = _claim_for(charge, claims, payer)

    gaps = _gaps_for(charge, claim, payer, policy, carrying)

    # Whether the money is gone is read off the **gap's own
    # recoverability**, not off the kind of the gap. A late claim is
    # normally money gone -- but where the same charge also sits on a
    # claim that was filed in time, the late claim is not what decides
    # the charge's fate, because the money can still be had on the
    # live one. Reading the kind alone would call that money gone
    # when it is not.
    recoverable = all(
        gap.recoverability is not Recoverability.UNRECOVERABLE for gap in gaps
    )

    # A charge with nothing wrong with it is not money in trouble,
    # whatever it is worth. A five-thousand dollar clean charge is
    # not a critical gap: it is a charge the practice will be paid
    # for.
    severity = (
        _severity_for(charge.charge_amount, policy) if gaps else Severity.NONE
    )

    return ChargeAssessment(
        charge=charge,
        gaps=tuple(gaps),
        recoverable=recoverable,
        amount_at_stake=charge.charge_amount,
        recovery_cost=_recovery_cost(charge, gaps, policy),
        severity=severity,
        claim=claim,
    )


def assess(book: Book) -> tuple[ChargeAssessment, ...]:
    """Work out what will happen to every charge in the book."""
    return tuple(
        assess_charge(charge, book.claims, book.payers, book.policy)
        for charge in book.charges
    )


def _broken(assessments: tuple[ChargeAssessment, ...]) -> tuple[ChargeAssessment, ...]:
    """The charges with something wrong with them."""
    return tuple(assessment for assessment in assessments if assessment.gaps)


def total_at_stake(assessments: tuple[ChargeAssessment, ...]) -> float:
    """The money on the charges that will not be paid as they stand.

    This is the sum of the amounts in the rows below it. The reader
    can add up the rows and get this figure, and if they cannot, the
    report is wrong.
    """
    return sum(assessment.amount_at_stake for assessment in _broken(assessments))


def total_unrecoverable(assessments: tuple[ChargeAssessment, ...]) -> float:
    """The money the practice will never see again.

    Only the charges whose money is gone. Money behind a gap somebody
    can go and fix is not lost, it is work waiting to be done, and a
    report that calls it lost tells the practice to give up on money
    it can still have.
    """
    return sum(
        assessment.amount_at_stake
        for assessment in _broken(assessments)
        if not assessment.recoverable
    )


def total_recoverable(assessments: tuple[ChargeAssessment, ...]) -> float:
    """The money that can still be had, by doing something about it."""
    return sum(
        assessment.amount_at_stake
        for assessment in _broken(assessments)
        if assessment.recoverable
    )


def total_recovery_cost(assessments: tuple[ChargeAssessment, ...]) -> float:
    """What it costs the practice to get the money that can be had.

    This is a cost of doing the work, not money lost, and it is
    reported on its own line so that it is never added to the money
    at stake. The two are two different questions and a reader who
    added them together would be reading one number as two.
    """
    return sum(assessment.recovery_cost for assessment in _broken(assessments))


def broken_count(assessments: tuple[ChargeAssessment, ...]) -> int:
    """How many charges the money totals cover."""
    return len(_broken(assessments))


def clean_count(assessments: tuple[ChargeAssessment, ...]) -> int:
    """How many charges are clean."""
    return len(assessments) - broken_count(assessments)


def worst_severity(assessments: tuple[ChargeAssessment, ...]) -> Severity:
    """The worst severity in the book."""
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    if not assessments:
        return Severity.NONE
    return min((assessment.severity for assessment in assessments), key=order.get)


def gap_counts(assessments: tuple[ChargeAssessment, ...]) -> dict[GapKind, int]:
    """How many of each kind of gap there are on the book."""
    counts: dict[GapKind, int] = {}
    for assessment in assessments:
        for gap in assessment.gaps:
            counts[gap.kind] = counts.get(gap.kind, 0) + 1
    return counts


def _patient_rows(
    assessments: tuple[ChargeAssessment, ...],
) -> dict[str, list[ChargeAssessment]]:
    """The broken charges, grouped by the patient they belong to.

    This is the one place the grouping happens. Every per-patient
    figure is built out of these groups, so a charge belonging to one
    patient cannot be counted against another patient's total -- not
    by a missing filter, not by a running total carried over from the
    previous patient, and not because the money and the count were
    built by two different pieces of code.

    A charge belonging to one patient must never be counted against
    another patient's total, and the way to be sure of that is to make
    the grouping the only thing that produces the groups.
    """
    rows: dict[str, list[ChargeAssessment]] = {}
    for assessment in assessments:
        if not assessment.gaps:
            continue
        patient_id = assessment.charge.patient.patient_id
        rows.setdefault(patient_id, []).append(assessment)
    return rows


def patient_totals(
    assessments: tuple[ChargeAssessment, ...],
) -> dict[str, float]:
    """The money at stake for each patient, patient by patient.

    Every patient's figure covers that patient's charges and no
    others.
    """
    return {
        patient_id: sum(assessment.amount_at_stake for assessment in rows)
        for patient_id, rows in _patient_rows(assessments).items()
    }


def patient_charge_count(
    assessments: tuple[ChargeAssessment, ...],
) -> dict[str, int]:
    """How many broken charges each patient has.

    Counted the same way as the money: one patient's rows only.
    """
    return {
        patient_id: len(rows)
        for patient_id, rows in _patient_rows(assessments).items()
    }
