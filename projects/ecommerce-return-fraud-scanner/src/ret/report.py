"""What the reader sees.

A report that says what the tool found and does not say two
contradictory things at once.
"""

from __future__ import annotations

from ret.engine import (
    blocked_count,
    flag_counts,
    repeat_offender_count,
    severity_for,
    suspicious_count,
    total_customer_cost,
    total_net_cost,
    worst_severity,
)
from ret.model import (
    Action,
    CustomerAssessment,
    Flag,
    Policy,
    ReturnAssessment,
    Severity,
)


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _by_severity(
    assessments: tuple[ReturnAssessment, ...], policy: Policy
) -> list[ReturnAssessment]:
    """The returns, worst first.

    Within one severity the biggest amount at stake comes first,
    because that is the one the reader should open.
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
            order[severity_for(assessment, policy)],
            -assessment.amount_at_stake,
            assessment.ret.return_id,
        ),
    )


def _action_text(action: Action) -> str:
    """What the business should do, in a few words."""
    return action.value


def render_book(
    assessments: tuple[ReturnAssessment, ...],
    customer_assessments: tuple[CustomerAssessment, ...],
    policy: Policy,
) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["ECOMMERCE RETURN FRAUD SCANNER"]

    return_count = len(assessments)
    suspicious = suspicious_count(assessments)
    clean = return_count - suspicious
    offenders = repeat_offender_count(customer_assessments)
    blocked = blocked_count(customer_assessments)

    lines.append("")
    lines.append(f"  {return_count} returns on the book")
    lines.append(f"  {suspicious} of them carry a finding")
    lines.append(f"  {clean} of them look ordinary")
    lines.append(f"  {offenders} of the customers are repeat offenders")
    lines.append(f"  {blocked} of the customers are already on the block list")
    lines.append(f"  the worst of them is {worst_severity(assessments, policy).value}")
    lines.append(
        f"  {_money(total_net_cost(assessments))} is what the {suspicious} "
        f"flagged returns have cost the business"
    )
    lines.append(
        f"  {_money(total_customer_cost(customer_assessments))} is what the "
        f"{len(customer_assessments)} customers on the book cost in total"
    )

    counts = flag_counts(assessments)
    found = ", ".join(
        f"{count} {kind.value}" for kind, count in counts.items() if count > 0
    )
    if found:
        lines.append(f"  the findings on the book are: {found}")
    lines.append("")
    lines.append("WHAT NEEDS ATTENTION")
    for assessment in _by_severity(assessments, policy):
        if not assessment.is_suspicious:
            continue
        kinds = ", ".join(sorted({f.kind.value for f in assessment.findings}))
        lines.append(
            f"  {assessment.ret.return_id}  "
            f"{_money(assessment.amount_at_stake)}  "
            f"{severity_for(assessment, policy).value}  "
            f"{_action_text(assessment.action)}  {kinds}"
        )

    lines.append("")
    lines.append("WHAT TO DO")
    for assessment in _by_severity(assessments, policy):
        if not assessment.is_suspicious:
            continue
        lines.append(f"  {assessment.ret.return_id}")
        lines.append(f"    {_action_text(assessment.action).capitalize()}.")
        for finding in assessment.findings:
            lines.append(f"      {finding.reason_text}")
            lines.append(f"      WHAT TO DO        {finding.action_text}")

    lines.append("")
    lines.append("WHAT THE FINDINGS MEAN")
    for kind in Flag:
        lines.append(f"  {kind.value:<24} {_FLAG_MEANINGS[kind]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of money is out of pocket on this return")
    lines.append("  high         a meaningful amount is out of pocket")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing here is wrong")

    return "\n".join(lines)


def render_return(
    assessment: ReturnAssessment, policy: Policy
) -> list[str]:
    """One return's block."""
    ret = assessment.ret
    lines: list[str] = [f"  {ret.return_id}"]
    lines.append(f"    customer         {ret.customer_id}")
    lines.append(f"    order            {ret.order_id}")
    if assessment.order is not None:
        lines.append(f"    order date       {assessment.order.order_date.isoformat()}")
    lines.append(f"    returned on      {ret.return_date.isoformat()}")
    lines.append(f"    reason           {ret.reason.value}")
    lines.append(f"    findings         {len(assessment.findings)}")
    lines.append(f"    goods lost       {_money(assessment.goods_loss)}")
    lines.append(
        f"    profit forgone   {_money(assessment.margin_never_earned)}"
    )
    lines.append(f"    handling         {_money(assessment.handling_cost)}")
    lines.append(f"    shipping         {_money(assessment.shipping_loss)}")
    lines.append(
        f"    fee not taken    {_money(assessment.restocking_fee_owed)}"
    )
    lines.append(f"    recovered        {_money(assessment.recovered)}")
    lines.append(f"    net cost         {_money(assessment.net_cost)}")
    lines.append(f"    verdict          {_action_text(assessment.action)}")

    if assessment.findings:
        for finding in assessment.findings:
            lines.append(f"    finding            {finding.kind.value}")
            lines.append(f"      {finding.reason_text}")
            lines.append(f"      WHAT TO DO        {finding.action_text}")
    else:
        lines.append("    finding            none")

    return lines


def render_returns(
    assessments: tuple[ReturnAssessment, ...], policy: Policy
) -> str:
    """Every return's block."""
    lines: list[str] = ["THE RETURNS"]
    for assessment in _by_severity(assessments, policy):
        lines.append("")
        lines.extend(render_return(assessment, policy))
    return "\n".join(lines)


def render_customers(
    customer_assessments: tuple[CustomerAssessment, ...],
) -> str:
    """The block per customer."""
    lines: list[str] = ["THE CUSTOMERS"]
    for customer in sorted(
        customer_assessments, key=lambda c: (-c.total_cost, c.customer.customer_id)
    ):
        lines.append("")
        lines.append(f"  {customer.customer.customer_id}")
        lines.append(f"    returns          {customer.return_count}")
        lines.append(f"    flagged          {customer.suspicious_return_count}")
        if customer.return_rate is None:
            lines.append(
                f"    return rate      not enough orders for the rate to mean "
                f"anything"
            )
        else:
            lines.append(f"    return rate      {customer.return_rate:.0%}")
        lines.append(
            "    repeat offender  "
            + ("yes" if customer.is_repeat_offender else "no")
        )
        lines.append(
            "    on the block list " + ("yes" if customer.is_blocked else "no")
        )
        lines.append(f"    cost             {_money(customer.total_cost)}")
        lines.append(f"    verdict          {_action_text(customer.action)}")
    return "\n".join(lines)


def render_report(
    assessments: tuple[ReturnAssessment, ...],
    customer_assessments: tuple[CustomerAssessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [
        render_book(assessments, customer_assessments, policy),
        render_returns(assessments, policy),
        render_customers(customer_assessments),
    ]
    return "\n\n".join(parts)


#: What each kind of finding means.
_FLAG_MEANINGS = {
    Flag.EMPTY_RETURN: "the box came back with no goods in it",
    Flag.WRONG_ITEM: "what came back is not what went out",
    Flag.DUPLICATE_RETURN: "the same goods have already been refunded",
    Flag.SUSPECT_REASON: "the reason does not match the condition",
    Flag.OUTSIDE_WINDOW: "the return came back after the window closed",
    Flag.RETURN_ON_REPLACEMENT: "the return is against a replacement order",
    Flag.CARD_MISMATCH: "the refund is going to a different card",
    Flag.GOODS_NOT_RECEIVED: "the goods never came back at all",
    Flag.RESTOCKING_FEE_NOT_TAKEN: "a restocking fee should have been charged",
    Flag.RETURN_DATE_IN_FUTURE: "the return is dated after the review date",
}
