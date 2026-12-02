"""What the reader sees.

A report that says what the tool found and does not say two
contradictory things at once.
"""

from __future__ import annotations

from scr.engine import (
    risk_counts,
    total_clearance_cost,
    total_exposure,
    total_remediation_cost,
    worst_severity,
)
from scr.model import Policy, RiskKind, Severity, ShipmentAssessment


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _by_severity(
    assessments: tuple[ShipmentAssessment, ...],
) -> list[ShipmentAssessment]:
    """The shipments, worst first.

    Within one severity the biggest exposure comes first, because that
    is the one the reader should open.
    """
    order = {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.NONE: 4,
    }
    return sorted(
        assessments,
        key=lambda assessment: (
            order[assessment.severity],
            -assessment.exposure,
            assessment.shipment.shipment_number,
        ),
    )


def render_book(assessments: tuple[ShipmentAssessment, ...]) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["SANCTIONS SCREENING EXPOSURE"]

    shipment_count = len(assessments)
    held = sum(1 for assessment in assessments if not assessment.clear_to_ship)
    # The count and the rows have to be made on the same rule, or the
    # headline says one number and the list underneath it says another.
    look_into = sum(1 for assessment in assessments if assessment.needs_checking)
    lines.append("")
    lines.append(f"  {shipment_count} shipments screened")
    lines.append(f"  {held} of them cannot be shipped as they stand")
    if look_into == 1:
        lines.append("  1 of them has to be checked before it moves")
    else:
        lines.append(f"  {look_into} of them have to be checked before they move")
    lines.append(f"  the worst of them is {worst_severity(assessments).value}")
    lines.append(
        f"  {_money(total_exposure(assessments))} is at risk if the shipments "
        f"move and the authority stops them"
    )
    lines.append(
        f"  {_money(total_clearance_cost(assessments))} is what it would cost "
        f"to clear the shipments that have to be held"
    )
    remediation = total_remediation_cost(assessments)
    if remediation > 0.0:
        lines.append(
            f"  {_money(remediation)} is what it would cost to put right the "
            f"shipments that can move once a party has been changed"
        )

    counts = risk_counts(assessments)
    found = ", ".join(
        f"{count} {kind.value}" for kind, count in counts.items() if count > 0
    )
    if found:
        lines.append(f"  the risks on the book are: {found}")
    lines.append("")
    lines.append("WHAT NEEDS ATTENTION")
    for assessment in _by_severity(assessments):
        if not assessment.risks:
            continue
        kinds = ", ".join(risk.kind.value for risk in assessment.risks)
        # The figure on this row is the money at stake, because that is
        # what the severity follows. A shipment that is not going to be
        # stopped has no exposure to show, so it shows what it costs
        # to put right instead -- putting the value of the goods there
        # would tell the reader the shipment is about to be seized.
        if assessment.exposure > 0.0:
            at_stake = _money(assessment.exposure)
        else:
            at_stake = _money(assessment.remediation_cost)
        lines.append(
            f"  {assessment.shipment.shipment_number}  {at_stake}  "
            f"{assessment.severity.value}  {assessment.verdict}  {kinds}"
        )

    lines.append("")
    lines.append("WHAT TO DO")
    for assessment in _by_severity(assessments):
        if not assessment.risks:
            continue
        lines.append(f"  {assessment.shipment.shipment_number}")
        for risk in assessment.risks:
            lines.append(f"    {risk.action_text}")

    lines.append("")
    lines.append("WHAT THE RISKS MEAN")
    for kind in RiskKind:
        lines.append(f"  {kind.value:<28} {_RISK_MEANINGS[kind]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of value is behind this shipment")
    lines.append("  high         a meaningful amount is behind this shipment")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing here is wrong")

    return "\n".join(lines)


def render_shipment(assessment: ShipmentAssessment, policy: Policy) -> list[str]:
    """One shipment's block."""
    shipment = assessment.shipment
    lines: list[str] = [f"  {shipment.shipment_number}"]
    lines.append(f"    value            {_money(shipment.value)}")
    if shipment.shipping_on is not None:
        lines.append(f"    ships on         {shipment.shipping_on.isoformat()}")
    lines.append(f"    match            {assessment.match_strength.value}")
    if assessment.matched_party is not None:
        lines.append(f"    matched party    {assessment.matched_party.name}")
        lines.append(f"    party role       {assessment.matched_party.role.value}")
    if assessment.matched_listed is not None:
        lines.append(f"    listed as        {assessment.matched_listed.name}")
    if assessment.exposure > 0.0:
        lines.append(f"    at risk          {_money(assessment.exposure)}")
    else:
        lines.append("    at risk          0.00")
    if assessment.clearance_cost > 0.0 and not assessment.clear_to_ship:
        # The cost of clearing is only charged on the shipments that
        # are being held. A shipment that was let go is not being
        # stored, so there is nothing being cleared and nothing to
        # charge.
        lines.append(f"    to clear it      {_money(assessment.clearance_cost)}")
    if assessment.remediation_cost > 0.0:
        lines.append(
            f"    to put it right  {_money(assessment.remediation_cost)}"
        )
    lines.append(f"    verdict          {assessment.verdict}")

    if assessment.risks:
        for risk in assessment.risks:
            lines.append(f"    risk                {risk.kind.value}")
            lines.append(f"      {risk.reason_text}")
            lines.append(f"      WHAT TO DO        {risk.action_text}")
    else:
        lines.append("    risk                none")

    return lines


def render_shipments(
    assessments: tuple[ShipmentAssessment, ...],
    policy: Policy,
) -> str:
    """Every shipment's block."""
    lines: list[str] = ["THE SHIPMENTS"]
    for assessment in _by_severity(assessments):
        lines.append("")
        lines.extend(render_shipment(assessment, policy))
    return "\n".join(lines)


def render_report(
    assessments: tuple[ShipmentAssessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [render_book(assessments), render_shipments(assessments, policy)]
    return "\n\n".join(parts)


#: What each kind of risk means.
_RISK_MEANINGS = {
    RiskKind.EXACT_MATCH: "a listed party was matched on the shipment",
    RiskKind.STRONG_MATCH: "a party on the shipment is very close to a listed name",
    RiskKind.POSSIBLE_MATCH: "a party may be a listed party but the evidence is not in",
    RiskKind.STATE_OWNED: "a party on the shipment is state-owned",
    RiskKind.LOW_IMPACT_ROLE: "the match is on a party that can be replaced",
}
