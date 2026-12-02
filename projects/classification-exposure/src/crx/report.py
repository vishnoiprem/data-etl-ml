"""What the reader sees.

A report that says what the tool found and does not say two
contradictory things at once. A reader has to be able to check the
figures against the business's own books.
"""

from __future__ import annotations

from crx.engine import (
    total_exposure,
    total_overpaid,
    total_ruling_saving,
    total_underpaid,
    worst_severity,
)
from crx.model import ProductAssessment, Policy, RiskKind, Severity


def _money(value: float) -> str:
    """A figure, to the cent."""
    return f"{value:,.2f}"


def _by_severity(
    assessments: tuple[ProductAssessment, ...],
) -> list[ProductAssessment]:
    """The products, worst first.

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
            order[
                assessment.risks[0].severity if assessment.risks else Severity.NONE
            ],
            -assessment.exposure,
            assessment.product.name,
        ),
    )


def render_book(assessments: tuple[ProductAssessment, ...]) -> str:
    """The book at the top of the page."""
    lines: list[str] = ["CLASSIFICATION EXPOSURE"]

    product_count = len(assessments)
    at_risk = sum(1 for assessment in assessments if assessment.risks)
    lines.append("")
    lines.append(f"  {product_count} products in the book")
    lines.append(f"  {at_risk} of them with a classification worth questioning")
    lines.append(f"  the worst of them is {worst_severity(assessments).value}")
    lines.append(
        f"  {_money(total_underpaid(assessments))} of duty was paid below what was owed"
    )
    lines.append(
        f"  {_money(total_exposure(assessments))} of that is at risk if the "
        f"authority finds the classifications wrong"
    )
    lines.append(
        f"  {_money(total_overpaid(assessments))} of duty was paid above what was owed"
    )
    lines.append(
        f"  {_money(total_ruling_saving(assessments))} is what the rulings worth "
        f"getting would save"
    )

    lines.append("")
    # A heading with nothing under it is a heading that says there is
    # work to do when there is not. So the two work sections only
    # appear when there is work.
    with_work = [
        assessment for assessment in _by_severity(assessments) if assessment.risks
    ]

    if with_work:
        lines.append("WHAT NEEDS ATTENTION")
        for assessment in with_work:
            kinds = ", ".join(risk.kind.value for risk in assessment.risks)
            severity = assessment.risks[0].severity.value
            value = _money(assessment.annual_value)
            lines.append(f"  {assessment.product.name}  {value}  {severity}  {kinds}")

        lines.append("")
        lines.append("WHAT TO DO")
        for assessment in with_work:
            lines.append(f"  {assessment.product.name}")
            for risk in assessment.risks:
                lines.append(f"    {risk.action_text}")
            # A product whose own risks already say to get a ruling
            # does not need to be told twice.
            already_asked = any(
                risk.kind is RiskKind.NO_BINDING_RULING for risk in assessment.risks
            )
            if assessment.ruling_worth_getting and not already_asked:
                lines.append("    Get a binding ruling on this product.")

    lines.append("")
    lines.append("WHAT THE RISKS MEAN")
    for kind in RiskKind:
        lines.append(f"  {kind.value:<28} {_RISK_MEANINGS[kind]}")

    lines.append("")
    lines.append("WHAT THE SEVERITIES MEAN")
    lines.append("  critical     a lot of duty is behind this classification")
    lines.append("  high         a meaningful amount is behind this classification")
    lines.append("  medium       worth working towards")
    lines.append("  low          worth knowing, not worth the work")
    lines.append("  none         nothing here is wrong")

    return "\n".join(lines)


def render_product(assessment: ProductAssessment, policy: Policy) -> list[str]:
    """One product's block."""
    product = assessment.product
    lines: list[str] = [f"  {product.name}"]
    lines.append(f"    classification      {product.classification}")
    lines.append(f"    described as        {product.description}")
    lines.append(f"    classified on       {product.classified_on.isoformat()}")
    lines.append(f"    annual value        {_money(assessment.annual_value)}")
    lines.append(f"    duty paid           {_money(assessment.duty_paid)}")
    if assessment.duty_at_correct_rate != assessment.duty_paid:
        lines.append(
            f"    duty at the right rate {_money(assessment.duty_at_correct_rate)}"
        )
    shortfall = assessment.duty_at_correct_rate - assessment.duty_paid
    if shortfall > 0.0:
        lines.append(f"    underpaid by        {_money(shortfall)}")
        lines.append(f"    at risk             {_money(assessment.exposure)}")
    excess = assessment.duty_paid - assessment.duty_at_correct_rate
    if excess > 0.0:
        lines.append(f"    overpaid by         {_money(excess)}")
    if assessment.ruling_worth_getting:
        lines.append(
            f"    a ruling is worth it {_money(assessment.ruling_saving)} net of its cost"
        )

    if assessment.risks:
        for risk in assessment.risks:
            lines.append(f"    risk                {risk.kind.value}")
            lines.append(f"      {risk.reason_text}")
            lines.append(f"      WHAT TO DO        {risk.action_text}")
    else:
        lines.append("    risk                none")

    return lines


def render_products(
    assessments: tuple[ProductAssessment, ...],
    policy: Policy,
) -> str:
    """Every product's block."""
    lines: list[str] = ["THE PRODUCTS"]
    for assessment in _by_severity(assessments):
        lines.append("")
        lines.extend(render_product(assessment, policy))
    return "\n".join(lines)


def render_report(
    assessments: tuple[ProductAssessment, ...],
    policy: Policy,
) -> str:
    """The whole page."""
    parts = [render_book(assessments), render_products(assessments, policy)]
    return "\n\n".join(parts)


#: What each kind of risk means.
_RISK_MEANINGS = {
    RiskKind.PRODUCT_CHANGED: "the goods have changed since the code was chosen",
    RiskKind.CONTRADICTED_BY_RULING: "a ruling says it belongs somewhere else",
    RiskKind.STALE_CLASSIFICATION: "the code is older than the business settles for",
    RiskKind.MULTIPLE_USE: "the code covers one use and not the others",
    RiskKind.NO_BINDING_RULING: "no ruling of the business's own on the product",
    RiskKind.DESCRIPTION_DRIFT: "the filing no longer matches the code",
    RiskKind.OVERPAID_DUTY: "duty was paid above what was owed and must be claimed",
}
