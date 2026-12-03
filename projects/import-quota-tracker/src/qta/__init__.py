"""Import quota tracker.

Where a quota stands, and what it means for the business that has to
live inside it.

    >>> from datetime import date
    >>> from qta import Quota, QuotaLine, assess
    >>> quota = Quota(
    ...     quota_id="Q-1",
    ...     limit=1000.0,
    ...     used_by_all=400.0,
    ...     period_start=date(2026, 1, 1),
    ...     period_end=date(2026, 12, 31),
    ... )
    >>> line = QuotaLine(quota=quota, consumed=100.0, as_of=date(2026, 6, 30))
    >>> book = assess((line,))
    >>> book.verdicts[0].headroom
    500.0
"""

from .engine import assess
from .model import (
    Book,
    Consumption,
    Forecast,
    Measure,
    Policy,
    Quota,
    QuotaKind,
    QuotaLine,
    QuotaVerdict,
    Severity,
    Status,
)

__all__ = [
    "Book",
    "Consumption",
    "Forecast",
    "Measure",
    "Policy",
    "Quota",
    "QuotaKind",
    "QuotaLine",
    "QuotaVerdict",
    "Severity",
    "Status",
    "assess",
]
