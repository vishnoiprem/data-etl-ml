"""The judgement.

What the tool decides, and why. Every decision here is a thing the
authority checks, and every gap it reports is a thing the business can
fix before it files.
"""

from __future__ import annotations

from datetime import date, timedelta

from edg.model import (
    Gap,
    GapKind,
    Policy,
    Severity,
    Shipment,
    ShipmentAssessment,
    DocumentKind,
    DocumentStatus,
)

#: The gaps that cannot be fixed.
#
#: Every other gap is a piece of paperwork somebody can go and get or
#: get amended. This one is not: the window for claiming has closed,
#: and no document obtained today brings it back. Money behind this
#: gap is money the business will never see again, and it has to be
#: reported separately from the money that is merely not yet claimed.
UNFIXABLE_GAPS = (
    GapKind.OUTSIDE_CLAIM_WINDOW,
)

#: The gaps that would get the whole claim refused.
#
#: These are not the gaps that slow a claim down. These are the ones
#: the authority refuses the claim for. They can all be fixed, but
#: only *before* the claim is filed -- a claim filed on a file with
#: one of these in it is refused in full, not reduced.
REFUSAL_GAPS = (
    GapKind.NO_EXPORT_ENTRY,
    GapKind.NO_EXPORT_ENTRY_NUMBER,
    GapKind.NO_IMPORT_LINKAGE,
    GapKind.WRONG_IMPORT_LINKAGE,
    GapKind.DESCRIPTION_MISMATCH,
    GapKind.QUANTITY_EXCEEDS_IMPORT,
    GapKind.EXPORT_BEFORE_IMPORT,
    GapKind.OUTSIDE_CLAIM_WINDOW,
)


def _claim_deadline(shipment: Shipment, policy: Policy) -> date | None:
    """The last day the claim may be made.

    The window runs from the day the goods left, because that is the
    event the authority dates the claim from.
    """
    if policy.claim_window_days <= 0:
        return None
    return shipment.exported_on + timedelta(days=policy.claim_window_days)


def _held(shipment: Shipment, kind: DocumentKind) -> bool:
    """Whether the shipment holds the given document.

    A document that has been asked for but has not arrived is not
    held. It is a gap, but a different kind of gap: the file is
    incomplete rather than wrong.
    """
    document = shipment.document(kind)
    return document is not None and document.status is DocumentStatus.HELD


def _description_matches(shipment: Shipment) -> bool:
    """Whether the goods described are the same goods.

    The comparison is on the words, lowercased and with the spaces
    squeezed out, so that "Cotton Fabric" and "cotton  fabric" are
    the same goods. It is not a judgement about whether the
    descriptions are *adequate* -- that is the authority's call, not
    this tool's -- but about whether they are plainly the same thing
    written two ways.
    """
    source = shipment.source_import
    if source is None:
        return True
    left = "".join(source.description.lower().split())
    right = "".join(shipment.description.lower().split())
    return left == right


def _destination_matches(shipment: Shipment) -> bool:
    """Whether the export entry's destination is where the goods went.

    The transport document carries the destination the goods actually
    went. If the export entry names somewhere else, the two documents
    tell different stories and the authority will ask which one is
    right.
    """
    document = shipment.document(DocumentKind.TRANSPORT_DOCUMENT)
    if document is None or document.status is not DocumentStatus.HELD:
        return True
    if document.note is None:
        return True
    return "".join(document.note.lower().split()) == "".join(
        shipment.destination.lower().split()
    )


def _gaps_for(shipment: Shipment, policy: Policy, today: date) -> list[Gap]:
    """Every way this shipment's file falls short.

    The order of the checks is the order the authority works in, and
    it matters: a shipment with no export entry is not also asking
    about its exit confirmation, because there is no export to
    confirm.
    """
    source = shipment.source_import
    if source is None:
        return []

    gaps: list[Gap] = []

    # 1. Is there an export entry at all?
    if shipment.document(DocumentKind.EXPORT_ENTRY) is None:
        gaps.append(
            Gap(
                kind=GapKind.NO_EXPORT_ENTRY,
                shipment_id=shipment.shipment_id,
                severity=Severity.NONE,
                reason_text=(
                    "There is no export entry, so the export was never declared."
                ),
                action_text=(
                    "File the export entry. Nothing can be claimed on an export "
                    "that was never declared."
                ),
            )
        )
        return gaps

    # 2. Does the export entry have a number?
    if not shipment.export_entry_number:
        gaps.append(
            Gap(
                kind=GapKind.NO_EXPORT_ENTRY_NUMBER,
                shipment_id=shipment.shipment_id,
                severity=Severity.NONE,
                reason_text=(
                    "The export entry has no number, so it cannot be referred to."
                ),
                action_text=(
                    "Get the export entry number from the broker. A claim that "
                    "cannot name the entry it is made on will be refused."
                ),
            )
        )

    # 3. Does the export entry point at the import being claimed?
    if not shipment.linked_import_number:
        gaps.append(
            Gap(
                kind=GapKind.NO_IMPORT_LINKAGE,
                shipment_id=shipment.shipment_id,
                severity=Severity.NONE,
                reason_text=(
                    "The export entry does not reference the import entry "
                    f"{source.entry_number}, so the authority cannot tell which "
                    "import the claim is against."
                ),
                action_text=(
                    "Get the export entry amended to reference the import entry "
                    f"{source.entry_number}. This is the most common reason a "
                    "claim is refused."
                ),
            )
        )
    elif shipment.linked_import_number != source.entry_number:
        gaps.append(
            Gap(
                kind=GapKind.WRONG_IMPORT_LINKAGE,
                shipment_id=shipment.shipment_id,
                severity=Severity.NONE,
                reason_text=(
                    f"The export entry references import entry "
                    f"{shipment.linked_import_number}, not "
                    f"{source.entry_number}."
                ),
                action_text=(
                    "Check which import the goods really came in on. The export "
                    "entry and the claim have to name the same import."
                ),
            )
        )

    # 4. Is the exit confirmation held?
    if not _held(shipment, DocumentKind.EXIT_CONFIRMATION):
        document = shipment.document(DocumentKind.EXIT_CONFIRMATION)
        if document is not None and document.status is DocumentStatus.REQUESTED:
            reason = "The exit confirmation has been asked for but has not arrived."
            action = (
                "Chase the exit confirmation. Without it the export entry is a "
                "declaration, not evidence that the goods left."
            )
        else:
            reason = "There is no exit confirmation, so there is no evidence the goods left."
            action = (
                "Get the exit confirmation from the carrier. Without it the "
                "export entry is a declaration, not evidence that the goods left."
            )
        gaps.append(
            Gap(
                kind=GapKind.NO_EXIT_CONFIRMATION,
                shipment_id=shipment.shipment_id,
                severity=Severity.NONE,
                reason_text=reason,
                action_text=action,
            )
        )

    # 5. Is the transport document held?
    if not _held(shipment, DocumentKind.TRANSPORT_DOCUMENT):
        document = shipment.document(DocumentKind.TRANSPORT_DOCUMENT)
        if document is not None and document.status is DocumentStatus.REQUESTED:
            reason = "The transport document has been asked for but has not arrived."
            action = "Chase the transport document from the carrier."
        else:
            reason = "There is no transport document, so there is no evidence of carriage."
            action = "Get the bill of lading or airway bill from the carrier."
        gaps.append(
            Gap(
                kind=GapKind.NO_TRANSPORT_DOCUMENT,
                shipment_id=shipment.shipment_id,
                severity=Severity.NONE,
                reason_text=reason,
                action_text=action,
            )
        )

    # 6. Do the descriptions match?
    if not _description_matches(shipment):
        gaps.append(
            Gap(
                kind=GapKind.DESCRIPTION_MISMATCH,
                shipment_id=shipment.shipment_id,
                severity=Severity.NONE,
                reason_text=(
                    f"The export entry describes the goods as "
                    f"'{shipment.description}' but the import entry describes "
                    f"them as '{source.description}', so it is not clear they are "
                    "the same goods."
                ),
                action_text=(
                    "Get the export entry's description amended to match the "
                    "import entry. The authority has to be able to tell the "
                    "goods are the same ones."
                ),
            )
        )

    # 7. Is the quantity within the import?
    if shipment.quantity > source.quantity:
        gaps.append(
            Gap(
                kind=GapKind.QUANTITY_EXCEEDS_IMPORT,
                shipment_id=shipment.shipment_id,
                severity=Severity.NONE,
                reason_text=(
                    f"{shipment.quantity:,.2f} was exported but only "
                    f"{source.quantity:,.2f} was imported, so more left than "
                    "came in."
                ),
                action_text=(
                    "Check the quantities on the two entries. More cannot have "
                    "gone out than came in, and a claim that says otherwise "
                    "will be refused."
                ),
            )
        )

    # 8. Did the export happen after the import?
    if shipment.exported_on < source.imported_on:
        gaps.append(
            Gap(
                kind=GapKind.EXPORT_BEFORE_IMPORT,
                shipment_id=shipment.shipment_id,
                severity=Severity.NONE,
                reason_text=(
                    f"The export is dated {shipment.exported_on.isoformat()} but "
                    f"the import is dated {source.imported_on.isoformat()}, so "
                    "the goods were exported before they arrived."
                ),
                action_text=(
                    "Check the dates on the two entries. A claim built on an "
                    "export that precedes its import cannot stand."
                ),
            )
        )

    # 9. Is the export inside the claim window?
    deadline = _claim_deadline(shipment, policy)
    if deadline is not None and today > deadline:
        gaps.append(
            Gap(
                kind=GapKind.OUTSIDE_CLAIM_WINDOW,
                shipment_id=shipment.shipment_id,
                severity=Severity.NONE,
                reason_text=(
                    f"The window for claiming closed on {deadline.isoformat()} "
                    "and no claim was made, so the duty cannot be drawn back."
                ),
                action_text=(
                    "Nothing to do. The window has closed and the duty cannot "
                    "be claimed back."
                ),
            )
        )

    # 10. Is the certificate of origin held where the scheme needs one?
    if shipment.needs_certificate_of_origin and not _held(
        shipment, DocumentKind.CERTIFICATE_OF_ORIGIN
    ):
        document = shipment.document(DocumentKind.CERTIFICATE_OF_ORIGIN)
        if document is not None and document.status is DocumentStatus.REQUESTED:
            reason = "The certificate of origin has been asked for but has not arrived."
        else:
            reason = "There is no certificate of origin, and the scheme needs one."
        gaps.append(
            Gap(
                kind=GapKind.MISSING_CERTIFICATE_OF_ORIGIN,
                shipment_id=shipment.shipment_id,
                severity=Severity.NONE,
                reason_text=reason,
                action_text=(
                    "Get the certificate of origin from the supplier. The claim "
                    "cannot be made without it."
                ),
            )
        )

    # 11. Do the two documents tell the same story about where the
    #     goods went?
    if not _destination_matches(shipment):
        gaps.append(
            Gap(
                kind=GapKind.DESTINATION_MISMATCH,
                shipment_id=shipment.shipment_id,
                severity=Severity.NONE,
                reason_text=(
                    f"The export entry says the goods went to "
                    f"'{shipment.destination}' but the transport document says "
                    "they went somewhere else."
                ),
                action_text=(
                    "Check the destination on the export entry against the "
                    "transport document. The two have to agree."
                ),
            )
        )

    return gaps


def _severity_for(
    gaps: list[Gap],
    shipment: Shipment,
    duty_at_stake: float,
    policy: Policy,
) -> Severity:
    """How much the gaps on this shipment matter.

    The severity is about the money at stake, not about how many gaps
    there are. A file with one gap on a shipment worth forty thousand
    matters more than a file with four gaps on one worth six hundred,
    and the reader has to be able to work out where to spend the
    morning.

    There is one thing that outranks the money. A gap that cannot be
    fixed means the money is gone, and no work brings it back. That is
    worse than a fixable gap on a shipment ten times the size, so it
    is never rated below high however little is at stake.
    """
    if not gaps:
        return Severity.NONE

    if duty_at_stake >= policy.critical_file_value:
        return Severity.CRITICAL
    if duty_at_stake >= policy.high_file_value:
        return Severity.HIGH
    if duty_at_stake >= policy.medium_file_value:
        return Severity.MEDIUM

    if any(gap.kind in UNFIXABLE_GAPS for gap in gaps):
        # The money is gone and nothing brings it back. That is worth
        # knowing even when the sum is small.
        return Severity.HIGH
    return Severity.LOW


def _net_recovery_for(duty_at_stake: float, gaps: list[Gap], policy: Policy) -> float:
    """What comes back once the gaps are closed.

    The duty at stake is money only if a claim can be made on the
    file. Every gap but one can be fixed by getting a document or
    getting an entry amended, so the money is still there behind a
    fixable gap -- it just has to be worked for first. The one that
    cannot be fixed is a closed claim window, and money behind that
    is money the business will never see again.
    """
    if any(gap.kind in UNFIXABLE_GAPS for gap in gaps):
        return 0.0
    net = (duty_at_stake - policy.recovery_cost) * policy.recovery_rate
    return max(0.0, net)


def _worth_acting(duty_at_stake: float, net_recovery: float, policy: Policy) -> bool:
    """Whether the work is worth doing.

    The business's own threshold decides this, and only this. A file
    that is too small to be worth chasing is still a gap, and it is
    still reported -- it is just not worth the morning.
    """
    if net_recovery <= 0.0:
        return False
    return duty_at_stake >= policy.minimum_file_value


def assess(
    shipments: tuple[Shipment, ...],
    policy: Policy,
    duty_by_shipment: dict[str, float] | None = None,
) -> tuple[ShipmentAssessment, ...]:
    """Work out where every shipment's file stands.

    The duty at stake is told to the tool rather than worked out from
    the shipments, because what is behind an export is a fact about the
    business's books, not something derivable from a file of
    documents. A shipment with no duty told against it has nothing at
    stake.
    """
    duty_by_shipment = duty_by_shipment or {}
    today = policy.as_at or date.today()

    assessments: list[ShipmentAssessment] = []

    for shipment in shipments:
        duty_at_stake = max(0.0, duty_by_shipment.get(shipment.shipment_id, 0.0))
        gaps = _gaps_for(shipment, policy, today)
        severity = _severity_for(gaps, shipment, duty_at_stake, policy)
        net_recovery = _net_recovery_for(duty_at_stake, gaps, policy)

        # The severity of each gap follows the severity of the shipment
        # it sits on, so the reader can sort the gaps by either.
        gaps = [
            Gap(
                kind=gap.kind,
                shipment_id=gap.shipment_id,
                severity=severity,
                reason_text=gap.reason_text,
                action_text=gap.action_text,
            )
            for gap in gaps
        ]

        assessments.append(
            ShipmentAssessment(
                shipment=shipment,
                gaps=tuple(gaps),
                file_complete=_file_is_complete(gaps),
                duty_at_stake=duty_at_stake,
                net_recovery=net_recovery,
                worth_acting=_worth_acting(duty_at_stake, net_recovery, policy),
                claim_deadline=_claim_deadline(shipment, policy),
            )
        )

    return tuple(assessments)


def _file_is_complete(gaps: list[Gap]) -> bool:
    """Whether the paperwork itself is complete.

    The paperwork and the claim are two different things. A file can
    be perfectly complete and still be too late to claim on, because
    the paperwork was right and the business was slow. Calling that
    file incomplete says the paperwork was wrong, which is a different
    fault and points at a different remedy.

    So the timing gap on its own does not make the file incomplete. Any
    other gap does, however fixable it is: a missing document is a
    missing document until somebody gets it.
    """
    return all(gap.kind in UNFIXABLE_GAPS for gap in gaps)


def total_at_stake(assessments: tuple[ShipmentAssessment, ...]) -> float:
    """The duty behind every shipment in the book."""
    return sum(assessment.duty_at_stake for assessment in assessments)


def total_recoverable(assessments: tuple[ShipmentAssessment, ...]) -> float:
    """The money the business can bank across the book.

    Only the money that is still to be won. A file with a gap in it
    still counts, because the gap can be closed and the money is
    behind it -- what is left out is the money behind a file whose
    claim can no longer be made at all.
    """
    return sum(
        assessment.net_recovery
        for assessment in assessments
        if assessment.worth_acting
    )


def total_blocked(assessments: tuple[ShipmentAssessment, ...]) -> float:
    """The duty the business will never get back.

    Only the money behind a gap that cannot be fixed -- a claim window
    that has closed. Money behind a gap somebody can go and fix is
    not blocked, it is work waiting to be done, and a report that
    calls it blocked tells the business to give up on money it can
    still have.
    """
    return sum(
        assessment.duty_at_stake
        for assessment in assessments
        if any(gap.kind in UNFIXABLE_GAPS for gap in assessment.gaps)
    )


def total_awaiting_work(assessments: tuple[ShipmentAssessment, ...]) -> float:
    """The duty behind files that need work before they can be filed.

    This is money that is recoverable but not yet recoverable. It is
    reported on its own line, because it is a different instruction
    from the money that is simply waiting to be claimed.
    """
    return sum(
        assessment.duty_at_stake
        for assessment in assessments
        if assessment.gaps
        and not any(gap.kind in UNFIXABLE_GAPS for gap in assessment.gaps)
    )


def worst_severity(assessments: tuple[ShipmentAssessment, ...]) -> Severity:
    """The worst gap in the book."""
    from edg.model import SEVERITY_ORDER

    for severity in SEVERITY_ORDER:
        for assessment in assessments:
            if any(gap.severity is severity for gap in assessment.gaps):
                return severity
    return Severity.NONE


def gap_counts(assessments: tuple[ShipmentAssessment, ...]) -> dict[GapKind, int]:
    """How many shipments each kind of gap was found on."""
    counts: dict[GapKind, int] = {}
    for assessment in assessments:
        for gap in assessment.gaps:
            counts[gap.kind] = counts.get(gap.kind, 0) + 1
    return counts
