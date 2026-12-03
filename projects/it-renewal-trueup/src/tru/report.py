"""What the reader sees.

A report that says what is wrong, what it costs, and what to do, and
that never prints a figure where there is nothing to price.
"""

from __future__ import annotations

from datetime import date

from tru.engine import (
    decision_license_count,
    finding_counts,
    total_saving,
    total_term_cost,
    verdict_counts,
    worst_severity,
)
from tru.model import (
    BillingBasis,
    FindingKind,
    LicenseAssessment,
    Policy,
    Severity,
    Verdict,
)


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _by_severity(
    assessments: tuple[LicenseAssessment, ...],
) -> list[LicenseAssessment]:
    """The licences, worst first.

    Within one severity the biggest saving comes first, because that is
    the one the reader should open.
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
            -assessment.amount_at_stake,
            assessment.license.license_id,
        ),
    )


def _verdict_text(assessment: LicenseAssessment) -> str:
    """What the business should do, in a few words."""
    if assessment.verdict is Verdict.RENEW:
        return "renew it as it is"
    if assessment.verdict is Verdict.CUT:
        return "cut it"
    if assessment.verdict is Verdict.RAMP:
        return "ramp it down"
    if assessment.verdict is Verdict.RENEGOTIATE:
        return "renegotiate it"
    return "not a decision yet"


def _deadline_line(
    assessments: tuple[LicenseAssessment, ...],
    policy: Policy,
) -> str:
    """The line about when the business has to decide.

    Missing the notice deadline is what turns a decision into another
    year of paying for it, so the date is on the front page rather than
    buried in a block. Where no licence has a deadline there is
    nothing to say, so the line is not printed at all.

    A deadline that has already gone by is called out first, because it
    is the worst thing on the page. A deadline that is still a long way
    off is not worth a line on the front page: the business has time.
    """
    dated = [
        assessment
        for assessment in assessments
        if assessment.up_for_renewal and assessment.notice_deadline is not None
    ]
    if not dated:
        return ""

    missed = [
        assessment
        for assessment in dated
        if (assessment.days_to_deadline or 0) < 0
    ]
    if missed:
        worst = min(missed, key=lambda a: a.days_to_deadline or 0)
        days = -(worst.days_to_deadline or 0)
        return (
            f"  the notice deadline on {worst.license.license_id} has "
            f"already gone by {days} days ago"
        )

    soon = [
        assessment
        for assessment in dated
        if (assessment.days_to_deadline or 0) <= policy.notice_window_days
    ]
    if soon:
        nearest = min(soon, key=lambda a: a.days_to_deadline or 0)
        days = nearest.days_to_deadline or 0
        if days == 0:
            return (
                f"  the notice deadline on {nearest.license.license_id} is today"
            )
        return (
            f"  the notice deadline on {nearest.license.license_id} is in "
            f"{days} days, on {nearest.notice_deadline.isoformat()}"
        )
    return ""


def render_book(
    assessments: tuple[LicenseAssessment, ...],
    policy: Policy,
) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["IT RENEWAL TRUE-UP"]

    license_count = len(assessments)
    decisions = decision_license_count(assessments)
    counts = verdict_counts(assessments)
    lines.append("")
    lines.append(f"  {license_count} licences on the book")
    lines.append(f"  {decisions} of them are up for renewal now")
    lines.append(
        f"  {counts.get(Verdict.CUT, 0)} of them should be cut, "
        f"{counts.get(Verdict.RAMP, 0)} ramped down, "
        f"{counts.get(Verdict.RENEGOTIATE, 0)} renegotiated and "
        f"{counts.get(Verdict.RENEW, 0)} renewed as they are"
    )
    lines.append(f"  {counts.get(Verdict.NOT_YET, 0)} of them are not a decision yet")
    lines.append(f"  the worst of them is {worst_severity(assessments).value}")
    lines.append(
        f"  {_money(total_saving(assessments))} is what the business "
        f"would save by acting on the {decisions} licences up for renewal"
    )
    lines.append(
        f"  {_money(total_term_cost(assessments))} is what all "
        f"{license_count} licences cost for the current term"
    )

    # Licences billed on usage and licences billed on seats have to be
    # told apart, because the money means something different on each.
    # A reader who added up the term costs of both without knowing
    # would be comparing what the business pays for the seats it holds
    # with what it pays for the seats it uses.
    on_usage = sum(
        1 for assessment in assessments if assessment.billed_on is BillingBasis.USAGE
    )
    if on_usage:
        lines.append(
            f"  {on_usage} of them are billed on what they use, not on "
            f"the seats they hold, so no money can be saved by giving "
            f"up an unused seat on those"
        )

    found = finding_counts(assessments)
    breakdown = ", ".join(
        f"{count} {kind.value}" for kind, count in found.items() if count > 0
    )
    if breakdown:
        lines.append(f"  what was found on them is: {breakdown}")

    deadline_line = _deadline_line(assessments, policy)
    if deadline_line:
        lines.append(deadline_line)
    lines.append("")
    lines.append("WHAT NEEDS ATTENTION")
    for assessment in _by_severity(assessments):
        if not assessment.findings:
            continue
        kinds = ", ".join(
            sorted({finding.kind.value for finding in assessment.findings})
        )
        lines.append(
            f"  {assessment.license.license_id}  "
            f"{_money(assessment.amount_at_stake)}  "
            f"{assessment.severity.value}  "
            f"{_verdict_text(assessment)}  {kinds}"
        )

    lines.append("")
    lines.append("WHAT TO DO")
    for assessment in _by_severity(assessments):
        if not assessment.findings:
            continue
        lines.append(f"  {assessment.license.license_id}")
        lines.append(f"    {_verdict_text(assessment).capitalize()}.")
        for finding in assessment.findings:
            lines.append(f"      {finding.reason_text}")
            lines.append(f"      WHAT TO DO        {finding.action_text}")

    lines.append("")
    lines.append("WHAT THE FINDINGS MEAN")
    for kind in FindingKind:
        lines.append(f"  {kind.value:<28} {_FINDING_MEANINGS[kind]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of money is behind this licence")
    lines.append("  high         a meaningful amount is behind this licence")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing here is wrong")

    return "\n".join(lines)


def _basis_text(assessment: LicenseAssessment) -> str:
    """What the vendor bills this licence on, in a phrase.

    A reader has to be able to tell a licence billed for the seats it
    holds from one billed for the seats it uses, because the money
    beside each means something different. On a licence billed on seats
    the term cost is what the business pays whether or not anybody
    opens the product. On a licence billed on usage the term cost is
    only what the seats in use cost, and an idle seat is money that
    was never spent and so cannot be saved.
    """
    if assessment.billed_on is BillingBasis.USAGE:
        return "usage, the vendor bills for the seats actually used"
    return "seats, the vendor bills for every seat the business holds"


def render_license(assessment: LicenseAssessment, policy: Policy) -> list[str]:
    """One licence's block."""
    license = assessment.license
    lines: list[str] = [f"  {license.license_id}"]
    lines.append(f"    product          {license.product}")
    lines.append(f"    vendor           {license.vendor}")
    lines.append(f"    billed on        {_basis_text(assessment)}")
    lines.append(f"    seats licensed   {license.licensed_seats}")
    lines.append(f"    seats in use     {assessment.active_seats}")
    lines.append(f"    held by leavers  {assessment.held_by_leavers}")
    lines.append(f"    term ends        {license.term_end.isoformat()}")
    lines.append(f"    term cost        {_money(assessment.term_cost)}")
    if assessment.up_for_renewal:
        lines.append(f"    saving if cut    {_money(assessment.saving_from_cut)}")
        if assessment.saving_from_ramp is not None:
            lines.append(
                f"    saving if ramped {_money(assessment.saving_from_ramp)}"
            )
        else:
            lines.append(
                "    saving if ramped not available, "
                "the vendor does not offer a ramp"
            )
        if assessment.saving_from_discount is not None:
            lines.append(
                f"    saving if committed early "
                f"{_money(assessment.saving_from_discount)}"
            )
        else:
            lines.append(
                "    saving if committed early not available, "
                "the contract offers no discount"
            )
    else:
        lines.append("    saving if cut    not a decision yet")
        lines.append("    saving if ramped not a decision yet")
        lines.append("    saving if committed early not a decision yet")
    if assessment.notice_deadline is not None:
        days = assessment.days_to_deadline
        if days is not None and days < 0:
            lines.append(
                f"    decide by        {assessment.notice_deadline.isoformat()} "
                f"({-days} days ago, already missed)"
            )
        elif days is not None:
            lines.append(
                f"    decide by        {assessment.notice_deadline.isoformat()} "
                f"({days} days from now)"
            )
        else:
            lines.append(
                f"    decide by        {assessment.notice_deadline.isoformat()}"
            )
    else:
        lines.append("    decide by        no notice period on this contract")
    lines.append(f"    verdict          {_verdict_text(assessment)}")

    if assessment.findings:
        for finding in assessment.findings:
            lines.append(f"    finding             {finding.kind.value}")
            lines.append(f"      {finding.reason_text}")
            lines.append(f"      WHAT TO DO        {finding.action_text}")
    else:
        lines.append("    finding             none")

    return lines


def render_licenses(
    assessments: tuple[LicenseAssessment, ...],
    policy: Policy,
) -> str:
    """Every licence's block."""
    lines: list[str] = ["THE LICENCES"]
    for assessment in _by_severity(assessments):
        lines.append("")
        lines.extend(render_license(assessment, policy))
    return "\n".join(lines)


def render_report(
    assessments: tuple[LicenseAssessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [render_book(assessments, policy), render_licenses(assessments, policy)]
    return "\n\n".join(parts)


#: What each kind of finding means.
_FINDING_MEANINGS = {
    FindingKind.SEAT_HELD_BY_LEAVER: "a seat is assigned to somebody who has left",
    FindingKind.SEAT_ASSIGNED_BUT_UNUSED: "a seat is assigned but nobody used the product",
    FindingKind.NO_ACTIVE_USERS: "nobody used the product at all",
    FindingKind.POSSIBLE_DUPLICATE: "two licences do the same job and both are in use",
    FindingKind.PEAK_BILLED: "the licence may be billed on a peak rather than a normal month",
}
