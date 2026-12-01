"""The data model for SME credit scoring.

A bank's credit scoring model takes a set of facts about a business
and produces two numbers: how likely it is to default, and how much
money is at risk if it does.

The model here captures the inputs, the scorecard that turns them
into points, the policy that says what the points mean, and the
monitoring that watches for the model going stale.

Two ideas run through it.

**The model measures the borrower's ability to repay, not its
character.** A company with a strong balance sheet and thin trading
history is not a bad risk; it is an unfamiliar one. A profitable
trading company with three years of losses is a bad risk however
comfortable its owner looks.

**A model that has stopped working says so.** Population Stability
Index is the check. If the population the model is scoring starts to
look different from the population it was built on, the score it
produces no longer means what it meant. That has to be visible
without waiting for the losses.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Industry(str, Enum):
    """The sector the business trades in."""

    RETAIL = "retail"
    RESTAURANTS = "restaurants"
    CONSTRUCTION = "construction"
    MANUFACTURING = "manufacturing"
    WHOLESALE = "wholesale"
    TECHNOLOGY = "technology"
    HEALTHCARE = "healthcare"
    AGRICULTURE = "agriculture"
    TRANSPORT = "transport"
    REAL_ESTATE = "real_estate"
    PROFESSIONAL_SERVICES = "professional_services"


class YearsTrading(str, Enum):
    """How long the business has been trading."""

    UNDER_ONE = "under_one"
    ONE_TO_TWO = "one_to_two"
    TWO_TO_FIVE = "two_to_five"
    FIVE_TO_TEN = "five_to_ten"
    OVER_TEN = "over_ten"


class SectorRisk(str, Enum):
    """How the bank sees the sector."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

    @property
    def rank(self) -> int:
        """How risky, from 0 (lowest) to 2 (highest)."""
        return {"low": 0, "medium": 1, "high": 2}[self.value]


class RiskGrade(str, Enum):
    """The grade a borrower is put in.

    A grading scale is a communication tool as much as a risk tool.
    The letter has to mean something to the person approving the
    facility, and the numbers behind it have to be defensible to
    someone challenging the decision.
    """

    A = "a"
    B = "b"
    C = "c"
    D = "d"
    E = "e"
    F = "f"

    @property
    def rank(self) -> int:
        return {"a": 0, "b": 1, "c": 2, "d": 3, "e": 4, "f": 5}[self.value]

    @property
    def label(self) -> str:
        return {
            "a": "A",
            "b": "B",
            "c": "C",
            "d": "D",
            "e": "E",
            "f": "F",
        }[self.value]

    @property
    def description(self) -> str:
        return {
            "a": "Strong",
            "b": "Good",
            "c": "Acceptable",
            "d": "Weak",
            "e": "Poor",
            "f": "Very high risk",
        }[self.value]

    def requires_security_above(self, threshold: RiskGrade) -> bool:
        """Whether the grade needs collateral or a guarantee.

        The threshold is the grade at which security starts to be
        required, and it comes from the policy. A bank that wants
        security only on the very worst grades says E, and a bank that
        wants it on anything below good says D.

        The comparison is on the rank, so "above" means "at or worse
        than": a policy set to D requires security for D, E and F.
        """
        return self.rank >= threshold.rank

    @property
    def requires_security(self) -> bool:
        """Whether the grade needs collateral or a guarantee.

        This is the default threshold of D. The policy is what
        actually decides; use ``requires_security_above`` with the
        policy's own threshold wherever a policy is available.
        """
        return self.requires_security_above(RiskGrade.D)


class RiskBand(str, Enum):
    """The decision the score leads to."""

    ACCEPT = "accept"
    ACCEPT_WITH_CONDITIONS = "accept_with_conditions"
    REFER = "refer"
    DECLINE = "decline"


@dataclass(frozen=True)
class Financials:
    """The company's accounts, as submitted.

    `revenue` and `profit` are the last full year. `total_debt` is
    what it owes to all lenders including the bank. `interest_charged`
    is what it paid in interest last year, which is what lets the
    model work out a coverage ratio without assuming the current debt
    has been running for a full year.
    """

    revenue: float = 0.0
    profit: float = 0.0
    total_assets: float = 0.0
    total_debt: float = 0.0
    cash: float = 0.0
    interest_charged: float = 0.0
    depreciation: float = 0.0
    net_income: float = 0.0

    def __post_init__(self) -> None:
        for name in (
            "revenue",
            "total_assets",
            "total_debt",
            "cash",
            "interest_charged",
            "depreciation",
            "net_income",
        ):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} cannot be negative")
        if self.profit < 0:
            raise ValueError("profit cannot be negative")

    @property
    def gross_margin(self) -> float:
        """Profit as a share of revenue."""
        if self.revenue <= 0:
            return 0.0
        return self.profit / self.revenue

    @property
    def debt_to_assets(self) -> float:
        """How much of the business is owed to lenders."""
        if self.total_assets <= 0:
            return 0.0
        return self.total_debt / self.total_assets

    @property
    def interest_cover(self) -> float:
        """How many times the interest is covered by earnings.

        Where the interest cannot be derived from the accounts -- a
        company with no debt, or one that has just been founded -- the
        ratio is treated as unlimited rather than as zero. Zero would
        say "no cover at all", which is the opposite of the truth.
        """
        if self.interest_charged <= 0:
            return float("inf")
        earnings = self.profit + self.depreciation
        if earnings <= 0:
            return 0.0
        return earnings / self.interest_charged

    @property
    def working_capital_ratio(self) -> float:
        """Current assets over current liabilities.

        Only a rough proxy is possible from a summary balance sheet,
        so this is the share of the business that is not funded by
        short term borrowing.
        """
        if self.total_assets <= 0:
            return 0.0
        net_assets = self.total_assets - self.total_debt
        if net_assets <= 0:
            return 0.0
        return min(1.0, max(0.0, self.cash / net_assets))


@dataclass(frozen=True)
class Borrower:
    """A business applying for credit."""

    company_id: str
    trading_name: str
    industry: Industry = Industry.RETAIL
    years_trading: YearsTrading = YearsTrading.UNDER_ONE
    years_trading_numeric: float = 0.0
    is_sole_trader: bool = False
    has_audited_accounts: bool = True
    has_cash_flow_statements: bool = True
    has_trade_references: bool = True
    has_management_accounts: bool = True
    previous_defaults: bool = False
    is_related_to_existing_lender: bool = False
    country: str = "GB"
    financials: Financials = field(default_factory=Financials)

    #: What this bank is already owed by the borrower.
    #:
    #: This is not the same as the borrower's total debt. A business
    #: might owe its suppliers, its landlord and a factoring company
    #: more than it owes this bank, and none of that is the bank's
    #: exposure. The exposure policy caps what *this bank* is
    #: exposed to, so only the bank's own lending counts.
    existing_bank_exposure: float = 0.0

    requested_amount: float = 0.0
    requested_term_months: int = 60

    def __post_init__(self) -> None:
        object.__setattr__(self, "industry", Industry(self.industry))
        object.__setattr__(self, "years_trading", YearsTrading(self.years_trading))
        if self.requested_amount < 0:
            raise ValueError("the requested amount cannot be negative")
        if self.requested_term_months <= 0:
            raise ValueError("the requested term must be positive")
        if self.years_trading_numeric < 0:
            raise ValueError("the years trading cannot be negative")
        if not self.company_id.strip():
            raise ValueError("company_id cannot be empty")
        if not self.trading_name.strip():
            raise ValueError("trading_name cannot be empty")

    @property
    def total_exposure(self) -> float:
        """Everything the bank would be owed if this went ahead."""
        return self.existing_bank_exposure + self.requested_amount


@dataclass(frozen=True)
class ScorecardBand:
    """One band of a scorecard factor."""

    name: str
    low: float
    high: float
    points: int
    description: str = ""

    def __post_init__(self) -> None:
        if self.low > self.high:
            raise ValueError(f"{self.name}: the band runs backwards")
        if self.low == self.high:
            raise ValueError(f"{self.name}: the band is empty")


@dataclass(frozen=True)
class CategoryBand:
    """One band of a factor that is looked up by name rather than by
    value.

    A sector is not a ratio. "High risk sector" is worth a fixed
    number of points and there is no threshold to fall either side
    of.
    """

    key: str
    points: int
    description: str

    def __post_init__(self) -> None:
        if not self.description:
            raise ValueError(f"{self.key}: every band needs a description")


@dataclass(frozen=True)
class Scorecard:
    """The factors the model is built from.

    Each factor is a set of bands. A borrower's facts put them in one
    band per factor, and the bands' points add up to the score.

    Numeric factors are looked up by value. Category factors are
    looked up by name.
    """

    name: str = "SME lending scorecard"

    #: The numeric factors: leverage, coverage, margin, trading
    #: history and documentation.
    bands: dict[str, tuple[ScorecardBand, ...]] = field(default_factory=dict)

    #: The category factors: sector risk.
    categories: dict[str, tuple[CategoryBand, ...]] = field(default_factory=dict)

    #: The score at which the bands were calibrated to.
    calibration_score: int = 400

    def __post_init__(self) -> None:
        for name, factor in self.bands.items():
            if not factor:
                raise ValueError(f"{name}: a factor needs at least one band")
            for band in factor:
                if not band.description:
                    raise ValueError(f"{band.name}: every band needs a description")
        for name, factor in self.categories.items():
            if not factor:
                raise ValueError(f"{name}: a factor needs at least one band")
            for band in factor:
                if not band.description:
                    raise ValueError(f"{band.key}: every band needs a description")


@dataclass(frozen=True)
class Policy:
    """The bank's lending rules."""

    name: str = "Standard SME lending policy"

    #: The minimum score at which a business can be offered credit.
    minimum_score: int = 250

    #: The score below which the facility is declined outright.
    decline_score: int = 180

    #: The score below which the file goes to a credit officer.
    #:
    #: This sits inside the C grade rather than at one of its edges.
    #: A C is an acceptable business on a mediocre score, and the
    #: bottom of that grade is close enough to the D boundary that a
    #: credit officer should look at it before it is offered. Above
    #: the threshold a C is accepted as it stands.
    #:
    #: A D grade does not go to a credit officer; it gets a facility
    #: with conditions. The two thresholds have to sit in different
    #: grades, or one of the outcomes can never happen.
    refer_score: int = 360

    #: The largest fraction of revenue a facility may be.
    max_advance_rate: float = 0.25

    #: The largest fraction of turnover the annual repayments may be.
    max_repayment_ratio: float = 0.35

    #: The minimum interest cover for an unsecured facility.
    minimum_interest_cover: float = 1.5

    #: The maximum exposure as a multiple of the borrower's revenue.
    max_exposure_multiple: float = 0.5

    #: How much of the facility must be secured for a weak grade.
    security_required_above: RiskGrade = RiskGrade.D

    def __post_init__(self) -> None:
        if self.decline_score >= self.minimum_score:
            raise ValueError("the decline score must be below the minimum score")
        if self.minimum_score > self.refer_score:
            raise ValueError("the minimum score must not exceed the referral score")
        if not 0 < self.max_advance_rate <= 1:
            raise ValueError("the advance rate must be greater than 0 and at most 1")
        if not 0 < self.max_repayment_ratio <= 1:
            raise ValueError("the repayment ratio must be greater than 0 and at most 1")
        if self.max_exposure_multiple <= 0:
            raise ValueError("the exposure multiple must be positive")


@dataclass(frozen=True)
class FactorResult:
    """What one factor contributed."""

    factor: str
    band: str
    points: int
    value: float
    description: str


@dataclass(frozen=True)
class ScoreResult:
    """The model's answer for one borrower."""

    company_id: str
    score: int
    grade: RiskGrade
    band: RiskBand
    probability_of_default: float
    factors: tuple[FactorResult, ...]
    #: The largest facility the policy allows this borrower.
    max_facility: float = 0.0
    reasons: tuple[str, ...] = ()
    conditions: tuple[str, ...] = ()

    #: What the borrower asked for.
    requested_amount: float = 0.0

    @property
    def facility_shortfall(self) -> float:
        """How much of the request the policy will not cover.

        Zero when the request fits, or when there is nothing to offer
        because the application was declined.
        """
        if self.band is RiskBand.DECLINE:
            return 0.0
        return max(0.0, self.requested_amount - self.max_facility)


@dataclass(frozen=True)
class StabilityBand:
    """What a population stability index means."""

    STABLE = "stable"
    MODERATE = "moderate"
    SIGNIFICANT = "significant"


@dataclass(frozen=True)
class PsiResult:
    """The result of comparing two populations."""

    feature: str
    psi: float
    band: str
    detail: str
    baseline_bins: tuple[tuple[float, float, float], ...] = ()
    current_bins: tuple[tuple[float, float, float], ...] = ()

    @property
    def is_stable(self) -> bool:
        return self.band == StabilityBand.STABLE

    @property
    def is_significant(self) -> bool:
        return self.band == StabilityBand.SIGNIFICANT


@dataclass
class MonitoringReport:
    """The result of watching the model's inputs for drift."""

    run_date: str = ""
    features_checked: int = 0
    results: list[PsiResult] = field(default_factory=list)
    breached: list[PsiResult] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def stable(self) -> bool:
        return not self.breached
