"""Loan affordability assessment.

Decide whether a borrower can service a loan, and explain the
decision.
"""

from .calculate import (
    CREDIT_FACTORS,
    PRODUCT_MAX_TERMS,
    credited_income,
    credit_card_payments,
    debt_to_income,
    disposable_income,
    dti_ceiling_for,
    essential_expenses,
    loan_to_income,
    maximum_affordable_amount,
    monthly_payment,
    product_max_term,
    repayment_to_income,
    savings_in_months,
    security_band_for,
    stressed_payment,
    total_credited_income,
    total_debt_to_income,
    total_debt_service,
    total_interest,
    unsecured_or_secured,
)
from .model import (
    Application,
    Assessment,
    Debt,
    EmploymentType,
    Expense,
    Income,
    IncomeStability,
    Policy,
    ProductType,
    Result,
    Verdict,
)
from .pipeline import (
    assess,
    income_breakdown,
    products_available,
    what_would_change_the_answer,
)
from .report import render, render_assessment, render_summary

__all__ = [
    "Application",
    "Assessment",
    "CREDIT_FACTORS",
    "Debt",
    "EmploymentType",
    "Expense",
    "Income",
    "IncomeStability",
    "PRODUCT_MAX_TERMS",
    "Policy",
    "ProductType",
    "Result",
    "Verdict",
    "assess",
    "credited_income",
    "credit_card_payments",
    "debt_to_income",
    "disposable_income",
    "dti_ceiling_for",
    "essential_expenses",
    "income_breakdown",
    "loan_to_income",
    "maximum_affordable_amount",
    "monthly_payment",
    "product_max_term",
    "products_available",
    "render",
    "render_assessment",
    "render_summary",
    "repayment_to_income",
    "savings_in_months",
    "security_band_for",
    "stressed_payment",
    "total_credited_income",
    "total_debt_to_income",
    "total_debt_service",
    "total_interest",
    "unsecured_or_secured",
    "what_would_change_the_answer",
]

__version__ = "0.1.0"
