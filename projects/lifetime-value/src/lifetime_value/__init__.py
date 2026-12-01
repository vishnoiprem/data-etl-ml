"""Lifetime value: what a customer is really worth, and whether the
money spent getting them was justified."""

from .engine import (
    AcquisitionVerdict,
    CohortValue,
    CustomerValue,
    cohort_value,
    compare_cohorts,
    customer_value,
    judge_acquisition,
)
from .model import (
    AcquisitionSpend,
    Cohort,
    Customer,
    Discount,
    Payment,
    Plan,
    Status,
)

__all__ = [
    "AcquisitionSpend",
    "AcquisitionVerdict",
    "Cohort",
    "CohortValue",
    "Customer",
    "CustomerValue",
    "Discount",
    "Payment",
    "Plan",
    "Status",
    "cohort_value",
    "compare_cohorts",
    "customer_value",
    "judge_acquisition",
]
