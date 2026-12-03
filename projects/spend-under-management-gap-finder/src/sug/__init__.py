"""Spend under-management gap finder.

**Work out how much of the business's spending is happening without
being managed, and what bringing it under management would be worth.**

The exported names are the whole interface.
"""

from .engine import (
    analyse,
    plan,
)
from .model import (
    Benchmark,
    Category,
    CategoryVerdict,
    Gap,
    Plan,
    Policy,
    Verdict,
)
from .report import render_category, render_plan, render_report

__all__ = [
    "Benchmark",
    "Category",
    "CategoryVerdict",
    "Gap",
    "Plan",
    "Policy",
    "Verdict",
    "analyse",
    "plan",
    "render_category",
    "render_plan",
    "render_report",
]
