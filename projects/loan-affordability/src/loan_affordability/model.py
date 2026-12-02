"""The data model for a loan affordability assessment."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class EmploymentType(str, Enum):
    """How the income is earned.

    The type changes how much of the income a lender should believe.
    A commission-only salesperson's last month is not a salary, and a
    contractor's income is their gross, not their net.
    """

    SALARIED = "salaried"
    SELF_EMPLOYED = "self_employed"
    CONTRACTOR = "contractor"
    RETIRED = "retired"
    INVESTMENT = "investment"


class IncomeStability(str, Enum):
    """How steady the income is month to month.

    This is the single biggest driver of how much of the income a
    lender should lend against.
    """

    VERY_STABLE = "very_stable"
    STABLE = "stable"
    VARIABLE = "variable"
    VOLATILE = "volatile"


class Verdict(str, Enum):
    """The decision.

    The verdict is never "approve" or "reject" on its own. It always
    comes with the reason, because a declined borrower has to be told
    why, and an approved one has to know what was assumed.
    """

    APPROVE = "approve"
    REFER = "refer"
    DECLINE = "decline"

    @property
    def rank(self) -> int:
        return {"approve": 0, "refer": 1, "decline": 2}[self.value]


class ProductType(str, Enum):
    """The kind of loan being assessed.

    The product sets the ceilings. A mortgage is assessed against
    much tighter ratios than an unsecured loan, because the property
    is security and because the repayments run for twenty-five years.
    """

    MORTGAGE = "mortgage"
    PERSONAL = "personal"
    AUTO = "auto"
    BUSINESS = "business"
    BRIDGE = "bridge"


@dataclass(frozen=True)
class Debt:
    """One existing obligation.

    The balance is what is still owed. The monthly payment is what
    comes out of the borrower's income each month.
    """

    name: str
    monthly_payment: float
    balance: float
    rate: float = 0.0
    months_remaining: int = -1
    is_credit_card: bool = False
    is_secured: bool = False

    def __post_init__(self) -> None:
        if self.monthly_payment < 0:
            raise ValueError(f"{self.name}: monthly payment cannot be negative")
        if self.balance < 0:
            raise ValueError(f"{self.name}: balance cannot be negative")
        if not 0 <= self.rate <= 1:
            raise ValueError(f"{self.name}: rate must be between 0 and 1, got {self.rate}")
        if self.months_remaining < -1:
            raise ValueError(
                f"{self.name}: months remaining cannot be negative "
                f"(use -1 for unknown), got {self.months_remaining}"
            )


@dataclass(frozen=True)
class Income:
    """One income stream.

    `monthly_gross` is what came in before tax. `monthly_net` is what
    landed in the account. For a salaried borrower these are close;
    for a self-employed one the difference is the whole assessment.
    """

    source: str
    monthly_gross: float
    monthly_net: float
    employment: EmploymentType = EmploymentType.SALARIED
    stability: IncomeStability = IncomeStability.STABLE
    years_in_role: float = 0.0
    is_variable_bonus: bool = False

    def __post_init__(self) -> None:
        if self.monthly_gross < 0:
            raise ValueError(f"{self.source}: gross income cannot be negative")
        if self.monthly_net < 0:
            raise ValueError(f"{self.source}: net income cannot be negative")
        if self.monthly_net > self.monthly_gross:
            raise ValueError(
                f"{self.source}: net income ({self.monthly_net}) cannot exceed "
                f"gross ({self.monthly_gross})"
            )
        if self.years_in_role < 0:
            raise ValueError(f"{self.source}: years in role cannot be negative")


@dataclass(frozen=True)
class Expense:
    """A recurring monthly cost.

    Not every expense is a debt service, but every expense is money
    that is not available to service a loan.
    """

    name: str
    monthly_amount: float
    is_essential: bool = True

    def __post_init__(self) -> None:
        if self.monthly_amount < 0:
            raise ValueError(f"{self.name}: amount cannot be negative")


@dataclass(frozen=True)
class Application:
    """The application being assessed.

    This is what the lender knows before they decide.
    """

    applicant_id: str
    incomes: tuple[Income, ...]
    debts: tuple[Debt, ...] = ()
    expenses: tuple[Expense, ...] = ()
    monthly_rent_or_mortgage: float = 0.0
    savings: float = 0.0
    dependents: int = 0
    age: int = 30
    product: ProductType = ProductType.PERSONAL
    requested_amount: float = 0.0
    term_months: int = 60
    annual_rate: float = 0.08
    country: str = "GB"
    property_value: float = 0.0
    monthly_property_costs: float = 0.0

    def __post_init__(self) -> None:
        if not self.applicant_id.strip():
            raise ValueError("applicant_id cannot be empty")
        if not self.incomes:
            raise ValueError("an application needs at least one income")
        if self.requested_amount < 0:
            raise ValueError("requested amount cannot be negative")
        if self.term_months <= 0:
            raise ValueError("term must be positive")
        if not 0 <= self.annual_rate <= 1:
            raise ValueError(
                f"annual rate must be between 0 and 1, got {self.annual_rate}"
            )
        if self.dependents < 0:
            raise ValueError("dependents cannot be negative")
        if self.savings < 0:
            raise ValueError("savings cannot be negative")
        if self.monthly_rent_or_mortgage < 0:
            raise ValueError("rent or mortgage cannot be negative")
        if self.property_value < 0:
            raise ValueError("property value cannot be negative")
        if self.monthly_property_costs < 0:
            raise ValueError("monthly property costs cannot be negative")

    @property
    def gross_annual_income(self) -> float:
        """Gross income over the year, before tax."""
        return sum(income.monthly_gross for income in self.incomes) * 12

    @property
    def net_annual_income(self) -> float:
        """Net income over the year, after tax."""
        return sum(income.monthly_net for income in self.incomes) * 12


@dataclass(frozen=True)
class Policy:
    """The lender's rules.

    These are the ceilings and the buffers. Every one of them is a
    policy decision, not a law of nature, so they live in one place
    and can be changed without touching the maths.

    `max_mortgage_dti` is the one that needs a word of explanation. A
    mortgage is normally judged to a looser debt-to-income ratio than
    an unsecured loan, because the property stands behind the debt.
    `max_dti` is the limit for everything the lender lends against
    income, and `max_mortgage_dti` is the limit for mortgages. When
    `max_mortgage_dti` is left unset, mortgages are judged to
    `max_dti` like everything else. Setting it is an explicit,
    visible decision to lend further on a mortgage.
    """

    name: str = "Standard lending policy"
    max_dti: float = 0.36
    max_mortgage_dti: float | None = None
    max_lti: float = 0.80
    min_lti: float = 0.10
    min_savings_months: float = 1.0
    max_term_months: int = 300
    rate_stress_bps: float = 200.0
    max_income_multiple: float = 8.0
    refer_dti_above: float = 0.30
    unsecured_share: float = 0.90

    def __post_init__(self) -> None:
        if not 0 < self.max_dti <= 1:
            raise ValueError(f"max DTI must be between 0 and 1, got {self.max_dti}")
        if self.max_mortgage_dti is not None and not 0 < self.max_mortgage_dti <= 1:
            raise ValueError(
                f"max mortgage DTI must be between 0 and 1, got {self.max_mortgage_dti}"
            )
        if not 0 < self.max_lti <= 1:
            raise ValueError(f"max LTI must be between 0 and 1, got {self.max_lti}")
        if not 0 <= self.min_lti < self.max_lti:
            raise ValueError("min LTI must be below max LTI")
        if self.min_savings_months < 0:
            raise ValueError("minimum savings cannot be negative")
        if self.max_term_months <= 0:
            raise ValueError("max term must be positive")
        if self.rate_stress_bps < 0:
            raise ValueError("rate stress cannot be negative")
        if self.max_income_multiple <= 0:
            raise ValueError("max income multiple must be positive")
        if not 0 < self.unsecured_share <= 1:
            raise ValueError(
                f"unsecured share must be between 0 and 1, got {self.unsecured_share}"
            )


@dataclass(frozen=True)
class Assessment:
    """One rule's finding about the application."""

    code: str
    passed: bool
    title: str
    detail: str
    severity: str = "info"

    @property
    def blocking(self) -> bool:
        """Whether a failure of this rule should stop the application."""
        return not self.passed and self.severity == "blocking"


@dataclass
class Result:
    """The outcome of an assessment."""

    verdict: Verdict
    assessments: list[Assessment] = field(default_factory=list)
    metrics: dict[str, float] = field(default_factory=dict)
    max_affordable_amount: float = 0.0
    monthly_payment: float = 0.0
    stressed_payment: float = 0.0
    issues: list[str] = field(default_factory=list)

    @property
    def blocking_failures(self) -> list[Assessment]:
        """The rules that failed and stopped it."""
        return [a for a in self.assessments if a.blocking]

    @property
    def warnings(self) -> list[Assessment]:
        """The rules that failed but did not stop it."""
        return [
            a
            for a in self.assessments
            if not a.passed and a.severity != "blocking"
        ]

    @property
    def worst_severity(self) -> str:
        """How bad the outcome is."""
        if self.verdict == Verdict.DECLINE:
            return "decline"
        if self.verdict == Verdict.REFER:
            return "refer"
        return "approve"
