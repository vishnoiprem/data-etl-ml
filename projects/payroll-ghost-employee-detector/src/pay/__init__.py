"""Payroll ghost employee detector.

Payroll is where a fraud that has been running for years hides, because
payroll data is trusted and every payment looks authorised. The
patterns are regular though: a leaver still on the run, a duplicate
account, a payment to somebody else's account, hours with nothing
behind them, and a salary above the band for the role.

This package works out which of those are real, what each one is
worth, and what the business should do about them.
"""

from pay.engine import (
    assess,
    assess_employee,
    clean_count,
    finding_counts,
    query_count,
    recoverable_count,
    total_query,
    total_recoverable,
    worst_severity,
)
from pay.model import (
    Action,
    BankAccount,
    Book,
    Employee,
    EmployeeAssessment,
    EmployeeStatus,
    Finding,
    FindingKind,
    MoneyTreatment,
    Payment,
    PaymentType,
    PayrollRun,
    Policy,
    RoleBand,
    Severity,
    Timesheet,
)
from pay.report import (
    render_book,
    render_employee,
    render_employees,
    render_report,
)

__all__ = [
    "Action",
    "BankAccount",
    "Book",
    "Employee",
    "EmployeeAssessment",
    "EmployeeStatus",
    "Finding",
    "FindingKind",
    "MoneyTreatment",
    "Payment",
    "PaymentType",
    "PayrollRun",
    "Policy",
    "RoleBand",
    "Severity",
    "Timesheet",
    "assess",
    "assess_employee",
    "clean_count",
    "finding_counts",
    "query_count",
    "recoverable_count",
    "render_book",
    "render_employee",
    "render_employees",
    "render_report",
    "total_query",
    "total_recoverable",
    "worst_severity",
]
