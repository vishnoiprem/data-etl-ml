"""Turning a decision into something a human can read.

The report is the deliverable. A lender needs to see the decision and
the reasoning side by side, and a borrower needs to see what would
have to change.
"""

from __future__ import annotations

from .calculate import (
    credit_card_payments,
    essential_expenses,
    total_debt_service,
)
from .model import Application, Assessment, Policy, Result, Verdict
from .pipeline import income_breakdown, products_available, what_would_change_the_answer


def _money(value: float) -> str:
    return f"{value:,.0f}"


def _pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def _verdict_label(verdict: Verdict) -> str:
    return {
        Verdict.APPROVE: "APPROVED",
        Verdict.REFER: "REFERRED TO CREDIT",
        Verdict.DECLINE: "DECLINED",
    }[verdict]


def _marker(assessment: Assessment) -> str:
    if assessment.passed:
        return "PASS"
    if assessment.severity == "blocking":
        return "FAIL"
    return "WARN"


def render_assessment(assessment: Assessment) -> str:
    """One rule, one block of text."""
    marker = _marker(assessment)
    lines = [f"  [{marker}] {assessment.title}"]
    lines.append(f"         {assessment.detail}")
    return "\n".join(lines)


def render(result: Result, application: Application, policy: Policy | None = None) -> str:
    """The full report."""
    if policy is None:
        policy = Policy()

    out: list[str] = []
    out.append("=" * 74)
    out.append(f"  LOAN AFFORDABILITY ASSESSMENT -- {application.applicant_id}")
    out.append("=" * 74)
    out.append("")
    out.append(f"  Product        : {application.product.value}")
    out.append(f"  Requested      : {_money(application.requested_amount)}")
    out.append(f"  Term           : {application.term_months} months")
    out.append(f"  Rate           : {application.annual_rate * 100:.2f}%")
    out.append(f"  Policy         : {policy.name}")
    out.append("")

    out.append("-" * 74)
    out.append("  THE NUMBERS")
    out.append("-" * 74)
    out.append(f"  Gross annual income        {_money(result.metrics['gross_annual_income']):>14}")
    out.append(f"  Net annual income          {_money(result.metrics['net_annual_income']):>14}")
    out.append(f"  Credited income (monthly)  {_money(result.metrics['credited_income']):>14}")
    out.append(f"  Existing debt service      {_money(result.metrics['total_debt_service']):>14}")
    out.append(f"  Disposable income          {_money(result.metrics['disposable_income']):>14}")
    out.append(f"  New monthly payment        {_money(result.monthly_payment):>14}")
    out.append(f"  Payment if rates +{policy.rate_stress_bps / 100:.1f}pp      "
               f"{_money(result.stressed_payment):>14}")
    out.append("")
    out.append(f"  Debt to income             {_pct(result.metrics['dti']):>14}")
    out.append(f"  Total debt to income       {_pct(result.metrics['total_dti']):>14}")
    out.append(f"  Loan to income             {result.metrics['lti']:>14.2f}")
    out.append(f"  Repayment to income        {_pct(result.metrics['repayment_to_income']):>14}")
    out.append(f"  Savings cover              {result.metrics['savings_months']:>14.1f} months")
    out.append("")

    breakdown = income_breakdown(application, policy)
    if breakdown:
        out.append("-" * 74)
        out.append("  HOW THE INCOME WAS COUNTED")
        out.append("-" * 74)
        for row in breakdown:
            out.append(
                f"  {row['source']:<24} net {_money(row['monthly_net']):>9}"
                f"  x {row['share']:.2f}"
                f"  = {_money(row['credited']):>9} credited"
            )
            out.append(
                f"  {'':<24} {row['employment']}, {row['stability']},"
                f" {row['years_in_role']:.1f} yrs in role"
            )
        out.append("")

    out.append("-" * 74)
    out.append("  THE RULES")
    out.append("-" * 74)
    for assessment in result.assessments:
        out.append(render_assessment(assessment))
    out.append("")

    out.append("-" * 74)
    out.append(f"  DECISION: {_verdict_label(result.verdict)}")
    out.append("-" * 74)
    out.append(
        f"  Maximum affordable amount: {_money(result.max_affordable_amount)}"
    )
    if result.max_affordable_amount < application.requested_amount:
        shortfall = application.requested_amount - result.max_affordable_amount
        out.append(
            f"  Shortfall against the request: {_money(shortfall)}"
        )
    out.append("")

    steps = what_would_change_the_answer(application, policy)
    if steps:
        out.append("-" * 74)
        out.append("  WHAT WOULD CHANGE THE ANSWER")
        out.append("-" * 74)
        for step in steps:
            out.append(f"  - {step}")
        out.append("")

    available = products_available(application, policy)
    if available:
        out.append("-" * 74)
        out.append("  WHAT COULD BE OFFERED")
        out.append("-" * 74)
        for item in available:
            out.append(f"  - {item}")
        out.append("")

    out.append("=" * 74)
    return "\n".join(out)


def render_summary(result: Result) -> str:
    """One line, for a batch of applications."""
    marker = {"approve": "OK", "refer": "REFER", "decline": "DECLINE"}[result.verdict.value]
    failures = len(result.blocking_failures)
    warnings = len(result.warnings)
    parts = [f"[{marker}]"]
    if failures:
        parts.append(f"{failures} blocking")
    if warnings:
        parts.append(f"{warnings} warning")
    if not failures and not warnings:
        parts.append("clean")
    return " ".join(parts)
