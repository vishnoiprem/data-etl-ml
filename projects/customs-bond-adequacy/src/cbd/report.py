"""What the reader sees.

A report that says which facilities are covered and which are not, what
it costs to put right the ones that are not, and what the business is
paying for bond it does not need.
"""

from __future__ import annotations

from cbd.engine import (
    duty_at_stake_in_action,
    facilities_needing_action,
    over_bonded_facilities,
    total_cover_shortfall,
    total_duty_at_stake,
    total_remedy_cost,
    total_shortfall,
    total_unbonded_duty,
    total_wasted_bond_cost,
    worst_severity,
)
from cbd.model import (
    FacilityAssessment,
    Policy,
    Resolution,
    Severity,
)


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _by_severity(
    assessments: tuple[FacilityAssessment, ...],
) -> list[FacilityAssessment]:
    """The facilities, worst first.

    Within one severity the biggest amount at risk comes first, because
    that is the one the reader should open.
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
            -assessment.risk_amount,
            assessment.facility.facility_id,
        ),
    )


def _resolution_text(assessment: FacilityAssessment) -> str:
    """What the business should do, in a few words."""
    if assessment.resolution is Resolution.COVERED:
        return "covered"
    if assessment.resolution is Resolution.INCREASE_THE_BOND:
        return "increase the bond"
    if assessment.resolution is Resolution.TOP_UP_THE_BOND:
        return "top up the bond"
    if assessment.resolution is Resolution.PAY_THE_DUTY:
        return "pay the duty"
    return "renew the bond"


def _action_text(assessment: FacilityAssessment) -> str:
    """What the business has to do about this facility, in words."""
    facility = assessment.facility
    kind = facility.kind.name

    if assessment.resolution is Resolution.COVERED:
        return (
            f"The bond on {facility.name} stands behind the duty on the "
            f"stock on hand, with the margin on top. Nothing to do."
        )

    if assessment.resolution is Resolution.RENEW_THE_BOND:
        if assessment.over_bonded:
            return (
                f"The bond on {facility.name} expires on "
                f"{assessment.renewal_date.isoformat()}, which is inside the "
                f"renewal notice period. Get the renewal under way before the "
                f"bond runs out, and write it at "
                f"{_money(assessment.required_bond_value)} rather than "
                f"{_money(assessment.bond_face_value)}: the goods on hand "
                f"only need the smaller bond, and renewing the larger one "
                f"pays the surety's charge on cover that does nothing."
            )
        return (
            f"The bond on {facility.name} expires on "
            f"{assessment.renewal_date.isoformat()}, which is inside the "
            f"renewal notice period. Get the renewal under way before the "
            f"bond runs out, or the deferral has nothing behind it."
        )

    if assessment.resolution is Resolution.PAY_THE_DUTY:
        if facility.bond is None:
            return (
                f"There is no bond in force on {facility.name}, so there "
                f"is nothing behind the deferral. Pay the duty on the "
                f"stock on hand and take the goods out of the {kind}, or "
                f"get a bond in place."
            )
        return (
            f"The bond on {facility.name} expired on "
            f"{facility.bond.expires_on.isoformat()}, so there is nothing "
            f"behind the deferral. Pay the duty on the stock on hand and "
            f"take the goods out of the {kind}, or get a bond in place."
        )

    if assessment.resolution is Resolution.TOP_UP_THE_BOND:
        text = (
            f"The bond on {facility.name} stands behind the whole duty on "
            f"the stock, so nothing is at risk. It is "
            f"{_money(assessment.cover_shortfall)} short of the face it "
            f"has to stand at, which is the margin the business keeps on "
            f"top for the goods that arrive before the next review. Ask "
            f"the surety for the difference."
        )
        if assessment.renewal_due:
            text += (
                f" The bond also expires on "
                f"{assessment.renewal_date.isoformat()}, inside the "
                f"renewal notice period, so get the renewal under way at "
                f"the same time."
            )
        return text

    if assessment.renewal_due:
        return (
            f"The bond on {facility.name} is short by "
            f"{_money(assessment.shortfall)}, and it expires on "
            f"{assessment.renewal_date.isoformat()}, which is inside the "
            f"renewal notice period. Ask the surety for more and get the "
            f"renewal under way at the same time: renewing the bond as "
            f"it stands would leave the stock just as uncovered."
        )

    return (
        f"The bond on {facility.name} stands at "
        f"{_money(assessment.bond_face_value)} against a duty of "
        f"{_money(assessment.duty_amount)}, so it does not stand behind "
        f"the whole duty on the stock. A bond is one promise about the "
        f"whole facility: any of the duty standing uncovered puts the "
        f"whole deferral in question. Ask the surety for "
        f"{_money(assessment.cover_shortfall)} more."
    )


def _over_bonded_text(assessment: FacilityAssessment) -> str:
    """What the business is paying for bond it does not need."""
    facility = assessment.facility
    text = (
        f"The bond on {facility.name} stands at "
        f"{_money(assessment.bond_face_value)} against a duty of "
        f"{_money(assessment.duty_amount)}. It only has to stand at "
        f"{_money(assessment.required_bond_value)}. The difference is "
        f"paying the surety's charge on {_money(assessment.excess_bond)} of "
        f"cover that is not needed: {_money(assessment.wasted_bond_cost)} "
        f"a year for nothing."
    )
    if assessment.renewal_due:
        text += (
            f" The bond is up for renewal on "
            f"{assessment.renewal_date.isoformat()}, so write the renewal "
            f"at {_money(assessment.required_bond_value)} and the "
            f"{_money(assessment.wasted_bond_cost)} a year stops."
        )
    elif not assessment.over_bonded:
        text += (
            f" The excess is small, so it is worth knowing about rather "
            f"than worth chasing the surety over: the bond is not far "
            f"above what it has to be, and the stock moves."
        )
    return text


def render_book(assessments: tuple[FacilityAssessment, ...]) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["CUSTOMS BOND ADEQUACY"]

    facility_count = len(assessments)
    action = facilities_needing_action(assessments)
    covered = facility_count - len(action)
    over = over_bonded_facilities(assessments)
    lines.append("")
    lines.append(f"  {facility_count} bonded facilities")
    lines.append(f"  {covered} of them are covered by their bond")
    lines.append(f"  {len(action)} of them need something done about them")
    lines.append(f"  the worst of them is {worst_severity(assessments).value}")
    lines.append(
        f"  {_money(total_duty_at_stake(assessments))} of duty is deferred "
        f"across the book"
    )
    lines.append(
        f"  {_money(duty_at_stake_in_action(assessments))} of that duty is "
        f"behind the {len(action)} facilities that need something done"
    )
    lines.append(
        f"  {_money(total_shortfall(assessments))} of duty is standing "
        f"uncovered by a bond that has fallen short or run out"
    )
    lines.append(
        f"  {_money(total_unbonded_duty(assessments))} of duty is on "
        f"facilities with no bond behind it at all"
    )
    lines.append(
        f"  {_money(total_cover_shortfall(assessments))} is what the bonds "
        f"fall short of the face they have to stand at"
    )
    lines.append(
        f"  {_money(total_remedy_cost(assessments))} is what it costs to put "
        f"the {len(action)} facilities right"
    )
    lines.append(
        f"  {_money(total_wasted_bond_cost(assessments))} a year is what the "
        f"book pays for cover it does not need, on {len(over)} of the "
        f"{facility_count} facilities"
    )

    lines.append("")
    lines.append("WHAT NEEDS ATTENTION")
    lines.append("  the figures are the money at risk on each facility")
    for assessment in _by_severity(assessments):
        if assessment.resolution is Resolution.COVERED:
            continue
        lines.append(
            f"  {assessment.facility.facility_id}  "
            f"{_money(assessment.risk_amount)}  "
            f"{assessment.severity.value}  "
            f"{_resolution_text(assessment)}  "
            f"{assessment.facility.kind.value}"
        )

    lines.append("")
    lines.append("WHAT TO DO")
    for assessment in _by_severity(assessments):
        if assessment.resolution is Resolution.COVERED:
            continue
        facility = assessment.facility
        lines.append(f"  {facility.facility_id}")
        lines.append(f"    {_action_text(assessment)}")

    lines.append("")
    lines.append("WHAT IS BEING OVERPAID FOR")
    for assessment in _by_severity(over):
        lines.append(f"  {assessment.facility.facility_id}")
        lines.append(f"    {_over_bonded_text(assessment)}")

    lines.append("")
    lines.append("WHAT THE RESOLUTIONS MEAN")
    for resolution in Resolution:
        lines.append(f"  {resolution.value:<22} {_RESOLUTION_MEANINGS[resolution]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of duty is behind this facility")
    lines.append("  high         a meaningful amount of duty is behind it")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing here is wrong")

    return "\n".join(lines)


def render_facility(
    assessment: FacilityAssessment,
    policy: Policy,
) -> list[str]:
    """One facility's block."""
    facility = assessment.facility
    lines: list[str] = [f"  {facility.facility_id}"]
    lines.append(f"    name            {facility.name}")
    lines.append(f"    scheme          {facility.kind.name}")
    lines.append(f"    stock value     {_money(facility.duty_value)}")
    lines.append(f"    duty on hand    {_money(assessment.duty_amount)}")
    lines.append(f"    units on hand   {facility.quantity}")
    if facility.bond is not None:
        lines.append(f"    bond            {_money(assessment.bond_face_value)}")
        lines.append(f"    bond expires    {facility.bond.expires_on.isoformat()}")
        lines.append(f"    bond type       {facility.bond.bond_type.name}")
    else:
        lines.append("    bond            none")
    lines.append(f"    bond required   {_money(assessment.required_bond_value)}")
    lines.append(f"    duty uncovered  {_money(assessment.shortfall)}")
    lines.append(f"    cover shortfall {_money(assessment.cover_shortfall)}")
    lines.append(f"    excess bond     {_money(assessment.excess_bond)}")
    lines.append(f"    duty at stake   {_money(assessment.duty_at_stake)}")
    lines.append(f"    bond cost       {_money(assessment.bond_cost)}")
    lines.append(f"    wasted cost     {_money(assessment.wasted_bond_cost)}")
    lines.append(f"    to put it right {_money(assessment.remedy_cost)}")
    lines.append(f"    verdict         {_resolution_text(assessment)}")
    return lines


def render_facilities(
    assessments: tuple[FacilityAssessment, ...],
    policy: Policy,
) -> str:
    """Every facility's block."""
    lines: list[str] = ["THE FACILITIES"]
    for assessment in _by_severity(assessments):
        lines.append("")
        lines.extend(render_facility(assessment, policy))
    return "\n".join(lines)


def render_report(
    assessments: tuple[FacilityAssessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [render_book(assessments), render_facilities(assessments, policy)]
    return "\n\n".join(parts)


#: What each resolution means.
_RESOLUTION_MEANINGS = {
    Resolution.COVERED: "the bond stands behind the duty on the stock",
    Resolution.INCREASE_THE_BOND: "the bond does not stand behind the duty",
    Resolution.TOP_UP_THE_BOND: "the bond stands behind the duty, but not the margin",
    Resolution.PAY_THE_DUTY: "there is no bond behind the deferral",
    Resolution.RENEW_THE_BOND: "the bond expires inside the renewal notice",
}
