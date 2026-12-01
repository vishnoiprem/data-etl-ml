"""Customs declaration checker.

Whether a customs declaration is right, and what the difference is
worth.

    >>> from cdc import Declaration, Origin, Policy, TariffLine, Valuation
    >>> from cdc import ValuationBasis, analyse
    >>> line = TariffLine(code="8517.62", description="telephones", rate=0.0)
    >>> declaration = Declaration(
    ...     reference="CD-001",
    ...     description="mobile phones",
    ...     declared_line=line,
    ...     origin=Origin(country="vietnam"),
    ...     valuation=Valuation(
    ...         basis=ValuationBasis.TRANSACTION_VALUE,
    ...         customs_value=50_000.0,
    ...         correct_value=50_000.0,
    ...     ),
    ...     duty_paid=2_500.0,
    ... )
    >>> verdict = analyse(declaration, Policy())
    >>> verdict.difference
    2500.0
"""

from .engine import DeclarationVerdict, analyse, book
from .model import (
    Book,
    Declaration,
    DeclarationVerdict,
    Origin,
    Policy,
    Preference,
    TariffLine,
    Valuation,
    ValuationBasis,
    Verdict,
)

__all__ = [
    "Book",
    "Declaration",
    "DeclarationVerdict",
    "Origin",
    "Policy",
    "Preference",
    "TariffLine",
    "Valuation",
    "ValuationBasis",
    "Verdict",
    "analyse",
    "book",
]
