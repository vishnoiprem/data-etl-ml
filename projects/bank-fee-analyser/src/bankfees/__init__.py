"""Work out what a bank account really costs a business.

The package does four things:

- reads a statement into transactions, balances and turnover
- charges the bank's fees against its own terms, so what the account
  would have cost can be compared with what it did cost
- compares the account against another set of terms
- says what the balance would have to be for the account to pay for
  itself

The point of the last one is that most merchants never think about the
balance at all. They think about the monthly fee, because that is what
the bank puts on the price sheet. The fee is rarely the biggest number.
"""

from .engine import (
    DAYS_IN_YEAR,
    analyse,
    cost_on_other_terms,
    saving_from,
)
from .model import (
    AccountAnalysis,
    AccountTerms,
    Fee,
    FeeBasis,
    FeeCharge,
    StatementTransaction,
    TierBasis,
    TransactionKind,
)
from .report import (
    render_alternatives,
    render_balance,
    render_fees,
    render_summary,
)

__all__ = [
    "AccountAnalysis",
    "AccountTerms",
    "DAYS_IN_YEAR",
    "Fee",
    "FeeBasis",
    "FeeCharge",
    "StatementTransaction",
    "TierBasis",
    "TransactionKind",
    "analyse",
    "cost_on_other_terms",
    "render_alternatives",
    "render_balance",
    "render_fees",
    "render_summary",
    "saving_from",
]
