"""Reconcile a card scheme's settlement file against the merchant's ledger.

The package does four things:

- matches the two files on the merchant's own reference, then on
  amount and date for whatever is left
- classifies what does not match, with a reason for each break
- decides what should be done about each break, from the policy
- reports the breaks by what needs doing and by how old they are

The point of the age is that most breaks are timing. The scheme
settles on the day of the transaction and the merchant's ledger posts
it later, so a transaction on the last day of the month is a break
that resolves itself. A reconciliation that reports those as errors is
one nobody reads.
"""

from .engine import (
    DATE_MISMATCH_DAYS,
    ageing,
    ageing_labels,
    classify_breaks,
    ledger_totals,
    reconcile,
    recoverability,
    scheme_totals,
)
from .model import (
    Break,
    BreakReason,
    LedgerEntry,
    Match,
    ReconciliationPolicy,
    ReconciliationResult,
    Resolution,
    SchemeRecord,
    TransactionType,
)
from .report import (
    render_ageing,
    render_breaks,
    render_reasons,
    render_summary,
)

__all__ = [
    "Break",
    "BreakReason",
    "DATE_MISMATCH_DAYS",
    "LedgerEntry",
    "Match",
    "ReconciliationPolicy",
    "ReconciliationResult",
    "Resolution",
    "SchemeRecord",
    "TransactionType",
    "ageing",
    "ageing_labels",
    "classify_breaks",
    "ledger_totals",
    "reconcile",
    "recoverability",
    "render_ageing",
    "render_breaks",
    "render_reasons",
    "render_summary",
    "scheme_totals",
]
