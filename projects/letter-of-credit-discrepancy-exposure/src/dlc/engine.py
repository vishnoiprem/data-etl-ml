"""The judgement.

What the bank will notice about a presentation, what it can be asked to
wave through, and what the business should do about each of them.
"""

from __future__ import annotations

from datetime import date, timedelta

from dlc.model import (
    Book,
    CreditAssessment,
    Credit,
    Discrepancy,
    DiscrepancyKind,
    DocumentKind,
    Policy,
    Presentation,
    Resolution,
    Severity,
    Waivable,
)

#: The documents whose wording the bank checks against the credit.
_WORDING_CHECKED = (
    DocumentKind.INVOICE,
    DocumentKind.BILL_OF_LADING,
    DocumentKind.CERTIFICATE_OF_ORIGIN,
)


def _days_between(start: date, end: date) -> int:
    """The number of days from one date to another."""
    return (end - start).days


def _financing_cost(amount: float, days: int, policy: Policy) -> float:
    """What the money costs the business while it is pulled forward.

    This is the cost of the business's own money: the business earns
    this rate on whatever money it is holding, so money that has been
    pulled forward from a later date has cost the business the use of
    it for the days it was pulled forward by.
    """
    if days <= 0:
        return 0.0
    return amount * policy.financing_rate * days / 365.0


def _missing_documents(presentation: Presentation) -> list[Discrepancy]:
    """The documents the credit calls for and the folder does not have."""
    found: list[Discrepancy] = []
    for kind in presentation.credit.required_documents:
        if presentation.document_for(kind) is None:
            found.append(
                Discrepancy(
                    kind=DiscrepancyKind.MISSING_DOCUMENT,
                    document=kind,
                    waivable=Waivable.WAIVABLE,
                    reason_text=(
                        f"The credit calls for {kind.article} {kind.name} "
                        f"and no {kind.name} was presented. "
                        f"The bank will not pay a presentation that is missing "
                        f"a document the credit names."
                    ),
                    action_text=(
                        f"Get {kind.article} {kind.name} on the file and "
                        f"present it with the rest, or ask the bank to waive "
                        f"the omission."
                    ),
                    days_pulled_forward=0,
                    waiver_deadline=presentation.credit.expiry,
                )
            )
    return found


def _mismatched_documents(presentation: Presentation) -> list[Discrepancy]:
    """The documents that say something other than what the credit says."""
    credit = presentation.credit
    found: list[Discrepancy] = []

    for kind, required in credit.required_wording.items():
        document = presentation.document_for(kind)
        if document is None:
            # The document is missing, and that is its own discrepancy.
            continue
        if document.wording != required:
            found.append(
                Discrepancy(
                    kind=DiscrepancyKind.MISMATCH,
                    document=kind,
                    waivable=Waivable.WAIVABLE,
                    reason_text=(
                        f"The {kind.name} carries the "
                        f"wording {document.wording!r} and the credit calls "
                        f"for {required!r}. The bank compares the two and "
                        f"will not pay a document that says something else."
                    ),
                    action_text=(
                        f"Have the {kind.name} reissued "
                        f"with the wording {required!r}, or ask the bank to "
                        f"waive the difference."
                    ),
                    days_pulled_forward=0,
                    waiver_deadline=credit.expiry,
                )
            )

    if credit.required_port is not None:
        document = presentation.document_for(DocumentKind.BILL_OF_LADING)
        if document is not None and document.port is not None:
            if document.port != credit.required_port:
                found.append(
                    Discrepancy(
                        kind=DiscrepancyKind.MISMATCH,
                        document=DocumentKind.BILL_OF_LADING,
                        waivable=Waivable.WAIVABLE,
                        reason_text=(
                            f"The bill of lading says the goods shipped from "
                            f"{document.port} and the credit calls for "
                            f"{credit.required_port}. The bank checks the port "
                            f"against the credit."
                        ),
                        action_text=(
                            f"Have the bill of lading reissued showing "
                            f"{credit.required_port}, or ask the bank to "
                            f"waive the difference."
                        ),
                        days_pulled_forward=0,
                        waiver_deadline=credit.expiry,
                    )
                )

    document = presentation.document_for(DocumentKind.INVOICE)
    if document is not None and document.amount is not None:
        if document.amount != credit.amount:
            found.append(
                Discrepancy(
                    kind=DiscrepancyKind.MISMATCH,
                    document=DocumentKind.INVOICE,
                    waivable=Waivable.WAIVABLE,
                    reason_text=(
                        f"The invoice is for {document.amount:,.2f} and the "
                        f"credit is for {credit.amount:,.2f}. The bank pays "
                        f"against the face of the credit, so a difference "
                        f"here is a difference the bank will notice."
                    ),
                    action_text=(
                        f"Have the invoice corrected to {credit.amount:,.2f}, "
                        f"or ask the bank to waive the difference."
                    ),
                    days_pulled_forward=0,
                    waiver_deadline=credit.expiry,
                )
            )

    return found


def _expiry_discrepancy(presentation: Presentation) -> list[Discrepancy]:
    """The presentation is after the credit has expired.

    This one is not a document discrepancy at all. It is the credit
    itself running out, and nothing can be done about it by waving a
    document through, because there is no longer any obligation to pay
    under the credit.
    """
    credit = presentation.credit
    if presentation.presented_on <= credit.expiry:
        return []
    days_late = _days_between(credit.expiry, presentation.presented_on)
    return [
        Discrepancy(
            kind=DiscrepancyKind.EXPIRED,
            document=None,
            waivable=Waivable.NOT_WAIVABLE,
            reason_text=(
                f"The credit expired on {credit.expiry.isoformat()} and the "
                f"documents were presented on "
                f"{presentation.presented_on.isoformat()}, "
                f"{days_late} days after it. The bank's obligation to pay "
                f"under the credit ends when the credit expires, so there "
                f"is nothing left to waive this against."
            ),
            action_text=(
                f"Do not present against this credit. Settle the goods "
                f"another way and tell the bank the credit will not be "
                f"used."
            ),
            days_pulled_forward=0,
            waiver_deadline=None,
        )
    ]


def _late_shipment_discrepancy(presentation: Presentation) -> list[Discrepancy]:
    """The goods shipped after the latest date the credit allows.

    A late shipment can usually be waived, but only within a fixed
    number of days of the latest shipment date. Past that the bank
    must refuse the presentation whatever the applicant says, so the
    window is a deadline and not a formality.
    """
    credit = presentation.credit
    if presentation.shipped_on is None:
        return []
    if presentation.shipped_on <= credit.latest_shipment:
        return []

    days_late = _days_between(credit.latest_shipment, presentation.shipped_on)
    window_ends = credit.latest_shipment + timedelta(
        days=credit.late_shipment_window_days
    )
    if presentation.shipped_on <= window_ends:
        return [
            Discrepancy(
                kind=DiscrepancyKind.LATE_SHIPMENT,
                document=None,
                waivable=Waivable.WAIVABLE_WITHIN_LATE_WINDOW,
                reason_text=(
                    f"The goods shipped on "
                    f"{presentation.shipped_on.isoformat()}, "
                    f"{days_late} days after the latest shipment date of "
                    f"{credit.latest_shipment.isoformat()}. A late shipment "
                    f"can still be waived up to "
                    f"{credit.late_shipment_window_days} days after that "
                    f"date, which is {window_ends.isoformat()}, and this "
                    f"one is inside that window."
                ),
                action_text=(
                    f"Ask the bank to waive the late shipment, and do it "
                    f"before {window_ends.isoformat()}."
                ),
                days_pulled_forward=0,
                waiver_deadline=window_ends,
            )
        ]

    return [
        Discrepancy(
            kind=DiscrepancyKind.LATE_SHIPMENT,
            document=None,
            waivable=Waivable.NOT_WAIVABLE,
            reason_text=(
                f"The goods shipped on "
                f"{presentation.shipped_on.isoformat()}, "
                f"{days_late} days after the latest shipment date of "
                f"{credit.latest_shipment.isoformat()}. A late shipment "
                f"can only be waived up to "
                f"{credit.late_shipment_window_days} days after that date, "
                f"which is {window_ends.isoformat()}. This one is outside "
                f"the window, so the bank must refuse it."
            ),
            action_text=(
                f"Do not present against this credit. The late shipment "
                f"cannot be waived and the bank will refuse the "
                f"presentation."
            ),
            days_pulled_forward=0,
            waiver_deadline=None,
        )
    ]


def _invoice_date_discrepancy(presentation: Presentation) -> list[Discrepancy]:
    """The invoice is dated after the credit has expired.

    The invoice has to be dated no later than the expiry date. A
    document dated after the credit has run out is a discrepancy even
    where the credit has not yet expired when the papers are handed in.
    """
    credit = presentation.credit
    document = presentation.document_for(DocumentKind.INVOICE)
    if document is None or document.dated_on is None:
        return []
    if document.dated_on <= credit.expiry:
        return []
    return [
        Discrepancy(
            kind=DiscrepancyKind.MISMATCH,
            document=DocumentKind.INVOICE,
            waivable=Waivable.WAIVABLE,
            reason_text=(
                f"The invoice is dated "
                f"{document.dated_on.isoformat()} and the credit expires "
                f"on {credit.expiry.isoformat()}. The invoice has to be "
                f"dated no later than the expiry date."
            ),
            action_text=(
                f"Have the invoice reissued with a date no later than "
                f"{credit.expiry.isoformat()}, or ask the bank to waive it."
            ),
            days_pulled_forward=0,
            waiver_deadline=credit.expiry,
        )
    ]


def _discrepancies_for(presentation: Presentation) -> list[Discrepancy]:
    """Everything wrong with a presentation."""
    found: list[Discrepancy] = []
    found.extend(_expiry_discrepancy(presentation))
    found.extend(_late_shipment_discrepancy(presentation))
    found.extend(_missing_documents(presentation))
    found.extend(_mismatched_documents(presentation))
    found.extend(_invoice_date_discrepancy(presentation))
    return found


def _severity_for(amount: float, policy: Policy) -> Severity:
    """How much a credit is worth worrying about.

    The band is cut on the **face value of the credit**, not on the cost
    of paying it early. This is worth being explicit about, because the
    cost looks like the more obvious thing to band on and it is the
    wrong one.

    The cost of paying early is the financing rate applied to the
    credit for the payment period, so it is a small percentage of the
    credit's value by construction: eight percent of ninety days is
    about two percent of the credit. Band on that and a credit would
    have to be worth millions before it could be called critical, and
    every real credit would come out "low". The bands would then be
    measuring the business's financing rate rather than the size of
    the problem.

    What matters is how much money is in trouble. A discrepancy on a
    half-million-dollar credit is a bigger problem than the same
    discrepancy on a fifteen-thousand-dollar one, even where the cost
    of paying early is nearly the same on both, and the band has to
    say so.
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


def assess_presentation(
    presentation: Presentation,
    policy: Policy,
) -> CreditAssessment:
    """Work out what is wrong with a presentation and what to do."""
    credit = presentation.credit
    discrepancies = _discrepancies_for(presentation)

    # The days the money is pulled forward if the business pays now.
    # The credit is meant to pay payment_days after the presentation,
    # so paying on the presentation pulls the money forward by that
    # whole period.
    #
    # A credit with nothing wrong with it is paid on the terms the
    # credit says, so no money is pulled forward and there is nothing at
    # stake on it. Charging a clean presentation the cost of money that
    # was never pulled forward puts a figure on the book that is not a
    # cost the business can incur.
    pay_now_days = policy.payment_days if discrepancies else 0

    # The days the money is pulled forward if the business gets the
    # discrepancies waived. The waiver has to be asked for, and the bank
    # takes time over each discrepancy on the presentation.
    waived_count = sum(
        1
        for discrepancy in discrepancies
        if discrepancy.waivable is not Waivable.NOT_WAIVABLE
    )

    discrepancy_fees = policy.discrepancy_fee * len(discrepancies)

    # A credit with nothing wrong with it is not waived at all: there
    # is nothing to ask the bank to overlook, so the bank does not
    # charge for the request and the money is not delayed while the
    # bank considers it.
    if waived_count:
        waiver_days = policy.waiver_delay_days * waived_count
        waiver_fees = policy.waiver_fee * waived_count
    else:
        waiver_days = 0
        waiver_fees = 0.0

    pay_now_cost = (
        _financing_cost(credit.amount, pay_now_days, policy) + discrepancy_fees
    )
    waiver_cost = (
        _financing_cost(credit.amount, waiver_days, policy)
        + discrepancy_fees
        + waiver_fees
    )

    # A credit that has expired, or one whose late shipment is outside
    # the window, cannot be presented at all: the bank must refuse.
    presentable = not any(
        discrepancy.waivable is Waivable.NOT_WAIVABLE
        for discrepancy in discrepancies
    )

    # A waiver has to be in the bank's hands before the credit expires.
    # If it cannot be asked for in time, there is no point asking.
    waiver_deadline = min(
        (d.waiver_deadline for d in discrepancies if d.waiver_deadline is not None),
        default=None,
    )
    if waiver_deadline is not None:
        days_to_deadline = _days_between(
            presentation.presented_on, waiver_deadline
        )
        if days_to_deadline < waiver_days:
            presentable = False

    if not presentable:
        resolution = Resolution.DO_NOT_PRESENT
    elif not discrepancies:
        resolution = Resolution.PROCEED
    elif waiver_cost < pay_now_cost:
        resolution = Resolution.WAIVE
    else:
        resolution = Resolution.PAY_NOW

    return CreditAssessment(
        presentation=presentation,
        discrepancies=tuple(discrepancies),
        resolution=resolution,
        pay_now_cost=pay_now_cost,
        waiver_cost=waiver_cost,
        severity=_severity_for(credit.amount, policy),
        presentable=presentable,
    )


def assess(book: Book) -> tuple[CreditAssessment, ...]:
    """Work out what is wrong with every presentation in the book."""
    return tuple(
        assess_presentation(presentation, book.policy)
        for presentation in book.presentations
    )


def _open_credits(
    assessments: tuple[CreditAssessment, ...],
) -> tuple[CreditAssessment, ...]:
    """The credits where the choice between paying and waiving is open.

    A clean credit has no choice to make, and a credit that cannot be
    presented at all has no choice to make either: there is nothing to
    waive and nothing to pay. What is left are the credits where the
    business has a genuine decision in front of it, and those are the
    credits the two totals are about.
    """
    return tuple(
        assessment
        for assessment in assessments
        if assessment.presentable and assessment.discrepancies
    )


def total_exposure(assessments: tuple[CreditAssessment, ...]) -> float:
    """What the book loses if every discrepant credit is paid now.

    This is never added to the cost of getting the discrepancies
    waived. The two are two ways of answering the same question, and
    they are answered about the same credits, so that a reader can
    compare them.
    """
    return sum(assessment.exposure for assessment in _open_credits(assessments))


def total_waiver_cost(assessments: tuple[CreditAssessment, ...]) -> float:
    """What it costs to get every discrepancy waived.

    This covers the same credits as :func:`total_exposure`, and the
    two are two ways of answering one question: what does it cost to
    deal with the discrepant credits on this book. A reader who
    compared two totals computed over different credits would be
    comparing two different books.
    """
    return sum(assessment.waiver_cost for assessment in _open_credits(assessments))


def worst_severity(assessments: tuple[CreditAssessment, ...]) -> Severity:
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


def discrepancy_counts(
    assessments: tuple[CreditAssessment, ...],
) -> dict[DiscrepancyKind, int]:
    """How many of each kind of discrepancy there are on the book."""
    counts: dict[DiscrepancyKind, int] = {}
    for assessment in assessments:
        for discrepancy in assessment.discrepancies:
            counts[discrepancy.kind] = counts.get(discrepancy.kind, 0) + 1
    return counts


def open_credit_count(assessments: tuple[CreditAssessment, ...]) -> int:
    """How many credits the two totals are about.

    The report needs this number so that it can say what the totals
    cover. A total without a population is a number the reader has to
    guess at.
    """
    return len(_open_credits(assessments))
