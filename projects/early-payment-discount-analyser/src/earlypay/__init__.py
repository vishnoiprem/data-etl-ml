"""Is the early payment discount worth taking?

A supplier offers "2/10 net 30": two percent off if the invoice is
paid within ten days, otherwise the full amount is due in thirty. The
discount looks free. It is not, because taking it means having the
cash earlier than you would otherwise, and what that cash would have
done in the meantime is what decides the question.

The model holds what the business knows. The engine decides, and the
reports say so in words.
"""

from __future__ import annotations

from .engine import (
    annualised_cost_of_waiting,
    days_until,
    deadline_for,
    decide,
    effective_cost_of_terms,
    effective_return_of_discount,
    plan_batch,
    summarise,
)
from .model import (
    Choice,
    Decision,
    Funding,
    Invoice,
    Outcome,
    PaymentTerms,
)
from .report import (
    render_batch,
    render_decision,
    render_invoice_list,
    render_summary,
)

__all__ = [
    "Choice",
    "Decision",
    "Funding",
    "Invoice",
    "Outcome",
    "PaymentTerms",
    "annualised_cost_of_waiting",
    "days_until",
    "deadline_for",
    "decide",
    "effective_cost_of_terms",
    "effective_return_of_discount",
    "plan_batch",
    "render_batch",
    "render_decision",
    "render_invoice_list",
    "render_summary",
    "summarise",
]
