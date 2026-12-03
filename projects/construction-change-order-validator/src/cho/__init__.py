"""Construction change order validator.

A construction contract is a fixed price for a fixed piece of work.
When the owner changes what it wants, the contractor raises a change
order and the money moves. That is where money leaks: the markup is
above what the contract allows, the change repeats scope the contract
already pays for, the change was never authorised in writing, a lump
sum hides a rate well above the contract's own, or a supplier quote
below the contract rate takes the saving off the owner alone.

This package reads a set of change orders against the contract and says
which ones are safe to approve, which are not, and what each one is
worth.
"""

from cho.engine import (
    assess,
    assess_change_order,
    clean_count,
    finding_counts,
    payable_count,
    total_at_stake,
    total_contested,
    total_not_payable,
    total_overpaid,
    total_recoverable,
    worst_severity,
)
from cho.model import (
    Book,
    ChangeAssessment,
    ChangeLine,
    ChangeOrder,
    CoStatus,
    Contract,
    ContractLine,
    CostCategory,
    Finding,
    FindingKind,
    Payability,
    Payment,
    Policy,
    Severity,
    Verdict,
)
from cho.report import (
    render_book,
    render_change_order,
    render_change_orders,
    render_report,
)

__all__ = [
    "Book",
    "ChangeAssessment",
    "ChangeLine",
    "ChangeOrder",
    "CoStatus",
    "Contract",
    "ContractLine",
    "CostCategory",
    "Finding",
    "FindingKind",
    "Payability",
    "Payment",
    "Policy",
    "Severity",
    "Verdict",
    "assess",
    "assess_change_order",
    "clean_count",
    "finding_counts",
    "payable_count",
    "render_book",
    "render_change_order",
    "render_change_orders",
    "render_report",
    "total_at_stake",
    "total_contested",
    "total_not_payable",
    "total_overpaid",
    "total_recoverable",
    "worst_severity",
]
