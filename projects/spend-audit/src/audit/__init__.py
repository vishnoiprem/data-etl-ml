"""Supplier invoice and payment audit.

Works out what the merchant bought, what they paid for it, and where
the two do not line up. The money a merchant sends out is money that
is gone, so a duplicate payment is a loss and not a rounding error.
"""

from .engine import audit, early_payment_opportunities, find_duplicates
from .model import (
    AuditPolicy,
    AuditResult,
    ClosedOffer,
    EarlyPaymentDecision,
    EarlyPaymentResult,
    Finding,
    Match,
    MatchStatus,
    Payment,
    PaymentMethod,
    Supplier,
    SupplierInvoice,
)
from .report import (
    render_breaks,
    render_early_payment,
    render_findings,
    render_summary,
    render_unpaid,
)

__all__ = [
    "AuditPolicy",
    "AuditResult",
    "ClosedOffer",
    "EarlyPaymentDecision",
    "EarlyPaymentResult",
    "Finding",
    "Match",
    "MatchStatus",
    "Payment",
    "PaymentMethod",
    "Supplier",
    "SupplierInvoice",
    "audit",
    "early_payment_opportunities",
    "find_duplicates",
    "render_breaks",
    "render_early_payment",
    "render_findings",
    "render_summary",
    "render_unpaid",
]
