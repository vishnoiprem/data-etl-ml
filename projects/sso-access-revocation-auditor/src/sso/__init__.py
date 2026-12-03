"""SSO access revocation audit.

When somebody leaves a company their access has to be turned off, and
it very often is not. This package reads the HR leaver list and the
identity provider's access records, and works out exactly who still
has access they should not have, what it is worth, and what to do
about it.

The judgement it makes: which accounts should have been closed and
were not, which of those were actually used after the last working day,
and what each one costs. The two clocks matter -- the revocation
service level starts on the last working day, and the payroll cutoff
is a separate and later deadline that applies only to finance roles.
"""

from sso.engine import (
    assess,
    assess_leaver,
    assess_shared_accounts,
    finding_counts,
    flagged_row_count,
    incident_row_count,
    total_cost,
    total_exposure,
    total_incident_cost,
    total_personal_route_cost,
    worst_severity,
)
from sso.model import (
    AccessEvent,
    AccessEventKind,
    Account,
    Assessment,
    Book,
    DeviceType,
    Employee,
    Finding,
    FindingKind,
    Leaver,
    Policy,
    PrivilegeLevel,
    Severity,
    SystemRole,
    TerminationType,
    Verdict,
)
from sso.report import (
    render_book,
    render_report,
    render_row,
    render_rows,
)

__all__ = [
    "AccessEvent",
    "AccessEventKind",
    "Account",
    "Assessment",
    "Book",
    "DeviceType",
    "Employee",
    "Finding",
    "FindingKind",
    "Leaver",
    "Policy",
    "PrivilegeLevel",
    "Severity",
    "SystemRole",
    "TerminationType",
    "Verdict",
    "assess",
    "assess_leaver",
    "assess_shared_accounts",
    "finding_counts",
    "flagged_row_count",
    "incident_row_count",
    "render_book",
    "render_report",
    "render_row",
    "render_rows",
    "total_cost",
    "total_exposure",
    "total_incident_cost",
    "total_personal_route_cost",
    "worst_severity",
]
