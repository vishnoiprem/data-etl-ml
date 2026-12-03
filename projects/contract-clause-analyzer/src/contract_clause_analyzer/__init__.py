"""
contract_clause_analyzer -- find the clauses that matter, and say
what to do about them.

The pipeline:

    contract text + playbook + your positions -> findings

A clause is only a finding once it has been compared against a
playbook, and a finding only tells you something once you know which
side of the contract you are on.
"""

from .analyse import analyse, extract_numbers
from .extract import find_matches, pattern_matches, split_clauses
from .model import (
    ClausePattern,
    ClauseType,
    ContractReview,
    Finding,
    Match,
    Party,
    Playbook,
    Position,
    Risk,
    Severity,
)
from .pipeline import run
from .playbook import (
    PATTERNS,
    SUPPLIER_POSITIONS,
    customer_playbook,
    supplier_playbook,
    supplier_positions,
)
from .report import render_report, render_summary

__version__ = "0.1.0"

__all__ = [
    "ClausePattern",
    "ClauseType",
    "ContractReview",
    "Finding",
    "Match",
    "PATTERNS",
    "Party",
    "Playbook",
    "Position",
    "Risk",
    "Severity",
    "SUPPLIER_POSITIONS",
    "analyse",
    "customer_playbook",
    "extract_numbers",
    "find_matches",
    "pattern_matches",
    "render_report",
    "render_summary",
    "run",
    "split_clauses",
    "supplier_playbook",
    "supplier_positions",
]
