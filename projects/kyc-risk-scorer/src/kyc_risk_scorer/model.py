"""The data model for a KYC onboarding assessment.

Know Your Customer is the work a bank does before it opens an
account. It is not one check. It is a set of questions about who the
customer is, what they do, where they are, and whether the evidence
on file actually proves any of it.

The model here captures that: a customer, the identity evidence
supplied, the attributes that trigger enhanced due diligence, and the
policy that says how much of each matters.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class RiskTier(str, Enum):
    """How much assurance the bank has about this customer.

    The tier is not the score. It is where the score lands, and it is
    what decides what happens next: what checks to run, how often to
    review, and who signs it off.
    """

    LOW = "low"
    STANDARD = "standard"
    ELEVATED = "elevated"
    HIGH = "high"

    @property
    def rank(self) -> int:
        return {"low": 0, "standard": 1, "elevated": 2, "high": 3}[self.value]

    @property
    def review_months(self) -> int:
        """How often this tier has to be looked at again."""
        return {"low": 36, "standard": 24, "elevated": 12, "high": 6}[self.value]

    @property
    def needs_approval(self) -> bool:
        """Whether a human has to sign this off."""
        return self.rank >= RiskTier.ELEVATED.rank


class Decision(str, Enum):
    """What happens to the application."""

    ACCEPT = "accept"
    ACCEPT_WITH_MONITORING = "accept_with_monitoring"
    REFER = "refer"
    DECLINE = "decline"

    @property
    def rank(self) -> int:
        return {
            "accept": 0,
            "accept_with_monitoring": 1,
            "refer": 2,
            "decline": 3,
        }[self.value]


class DocumentType(str, Enum):
    """The kind of identity document supplied."""

    PASSPORT = "passport"
    NATIONAL_ID = "national_id"
    DRIVERS_LICENCE = "drivers_licence"
    RESIDENCE_PERMIT = "residence_permit"
    UTILITY_BILL = "utility_bill"
    BANK_STATEMENT = "bank_statement"
    CERTIFICATE_OF_REGISTRATION = "certificate_of_registration"


class VerificationStatus(str, Enum):
    """Where a document has got to.

    The difference between "verified" and "not verified" is the whole
    point of the exercise. A document that was uploaded is not a
    document that was checked.
    """

    NOT_PROVIDED = "not_provided"
    PROVIDED = "provided"
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"
    EXPIRED = "expired"


class AddressQuality(str, Enum):
    """How well the address has been corroborated.

    A customer's address is often the weakest link in the chain. A
    utility bill confirms it; a self-declared address confirms nothing.

    The four values are ordered by how much evidence they represent,
    and the order is not the order they were declared in. A policy
    says "the lowest quality I will accept" and that only means
    something if the qualities can be compared, so the comparison is
    defined here rather than inherited.
    """

    SELF_DECLARED = "self_declared"
    THIN = "thin"
    STANDARD = "standard"
    CORROBORATED = "corroborated"

    @property
    def rank(self) -> int:
        """How much evidence this quality represents.

        Zero is nothing and three is a document that proves the
        address. The number is what the policy's threshold is
        compared against.

        The ranks are contiguous on purpose. The distance between two
        qualities is the size of the shortfall, and a gap in the
        ladder would make that distance wrong: with a rank of four
        for "corroborated", a self-declared address would be four
        steps below a corroborated bar while a standard address
        would be only two steps below it, and the standard address
        would then be scored as the worse of the two.

        This cannot be left to the enum's own ordering. The members
        are strings, so Python compares them alphabetically, and
        alphabetically "corroborated" comes *before* "self_declared"
        because c comes before s. An implementation that leaned on
        the inherited ``<`` would rank the best address as the worst
        and reject every well-corroborated customer while accepting
        every self-declared one.
        """
        return {
            "self_declared": 0,
            "thin": 1,
            "standard": 2,
            "corroborated": 3,
        }[self.value]

    def is_at_least(self, threshold: AddressQuality) -> bool:
        """Whether this quality is as good as the threshold, or better.

        The threshold is a floor, so a quality equal to it passes.
        This is the comparison the policy's minimum is meant to make.
        """
        return self.rank >= threshold.rank


class SourceOfFunds(str, Enum):
    """Where the money is coming from."""

    SALARY = "salary"
    BUSINESS_INCOME = "business_income"
    SAVINGS = "savings"
    INVESTMENT = "investment"
    INHERITANCE = "inheritance"
    CRYPTO = "crypto"
    LOAN = "loan"
    CASH = "cash"
    UNKNOWN = "unknown"


class AccountType(str, Enum):
    """What the customer wants the account for."""

    PERSONAL = "personal"
    SAVINGS = "savings"
    CURRENT = "current"
    BUSINESS = "business"
    INVESTMENT = "investment"
    CRYPTO_EXCHANGE = "crypto_exchange"
    PAYROLL = "payroll"


@dataclass(frozen=True)
class Document:
    """One piece of identity evidence.

    `days_until_expiry` is negative for a document already expired.

    `name_matches_profile` and `dob_matches_profile` record what the
    verification provider found. A provider checks that a document
    is genuine and belongs to the person who presented it; it does
    not check that the name is spelled the same way on the document
    as on the application. A verified document with a name that does
    not match is a real and important case, so the model holds the
    fact and the assessment reports it.
    """

    doc_type: DocumentType
    status: VerificationStatus
    country: str = ""
    days_until_expiry: int = 365
    is_photocopy: bool = False
    shows_address: bool = False
    name_matches_profile: bool = True
    dob_matches_profile: bool = True

    def __post_init__(self) -> None:
        object.__setattr__(self, "doc_type", DocumentType(self.doc_type))
        object.__setattr__(self, "status", VerificationStatus(self.status))


@dataclass(frozen=True)
class Address:
    """Where the customer lives."""

    country: str
    postcode: str = ""
    is_residential: bool = True
    quality: AddressQuality = AddressQuality.SELF_DECLARED
    months_at_address: int = 0
    is_high_risk_country: bool = False
    is_sanctioned_country: bool = False

    def __post_init__(self) -> None:
        if not self.country.strip():
            raise ValueError("country cannot be empty")
        if self.months_at_address < 0:
            raise ValueError("months at address cannot be negative")
        object.__setattr__(self, "quality", AddressQuality(self.quality))


@dataclass(frozen=True)
class Customer:
    """The person or business being onboarded.

    `is_pep` is a self-declaration that has to be corroborated. A
    politically exposed person is not refused -- they are enhanced.
    """

    customer_id: str
    full_name: str
    date_of_birth: str = ""
    nationality: str = ""
    is_pep: bool = False
    pep_role: str = ""
    is_sanctioned: bool = False
    is_related_to_pep: bool = False
    address: Address | None = None
    documents: tuple[Document, ...] = ()
    source_of_funds: SourceOfFunds = SourceOfFunds.UNKNOWN
    source_of_funds_amount: float = 0.0
    source_of_funds_documented: bool = False
    account_type: AccountType = AccountType.PERSONAL
    expected_monthly_volume: float = 0.0
    expected_monthly_volume_documented: bool = False
    has_criminal_record: bool = False
    is_industry_exposed: bool = False
    previous_accounts_closed: bool = True
    has_a_referral: bool = False
    is_dormant_reactivation: bool = False
    sanctions_hit: str = ""

    def __post_init__(self) -> None:
        if not self.customer_id.strip():
            raise ValueError("customer_id cannot be empty")
        if not self.full_name.strip():
            raise ValueError("full_name cannot be empty")
        if self.source_of_funds_amount < 0:
            raise ValueError("source of funds amount cannot be negative")
        if self.expected_monthly_volume < 0:
            raise ValueError("expected monthly volume cannot be negative")

        # The enum fields accept their string value as well as the
        # enum member. A customer record read from JSON has strings in
        # it, and the alternative was a customer that constructed fine
        # and then blew up deep inside a check with an AttributeError
        # on a str.
        object.__setattr__(self, "account_type", AccountType(self.account_type))
        object.__setattr__(self, "source_of_funds", SourceOfFunds(self.source_of_funds))


@dataclass(frozen=True)
class Policy:
    """The bank's KYC rules.

    Everything here is a policy choice. Some of it is a rule of law
    and some of it is the bank's appetite for risk, and keeping them
    in one place makes that distinction visible.
    """

    name: str = "Standard KYC policy"

    #: Score at or below which a customer is low risk.
    low_risk_max: int = 20
    #: Score above which a customer is escalated.
    elevated_risk_min: int = 60
    #: Score above which a customer is refused.
    high_risk_min: int = 85

    #: The country lists. In a real system these come from a
    #: sanctions list and a FATF list that is refreshed daily.
    high_risk_countries: tuple[str, ...] = ("AF", "IR", "KP", "SY")
    sanctioned_countries: tuple[str, ...] = ("KP", "SY", "CU")

    #: Which document types are acceptable as proof of identity.
    acceptable_identity_documents: tuple[DocumentType, ...] = (
        DocumentType.PASSPORT,
        DocumentType.NATIONAL_ID,
        DocumentType.DRIVERS_LICENCE,
        DocumentType.RESIDENCE_PERMIT,
    )

    #: A document expiring within this many days is a warning.
    document_expiry_warning_days: int = 90

    #: Whether a PEP can be onboarded at all.
    pep_allowed: bool = True

    #: The lowest address quality that is acceptable without
    #: enhanced due diligence.
    min_standard_address_quality: AddressQuality = AddressQuality.STANDARD

    #: Monthly volume above which the source of funds must be
    #: documented, expressed as a multiple of the stated source.
    volume_documentation_multiple: float = 2.0

    def __post_init__(self) -> None:
        if not 0 <= self.low_risk_max < self.elevated_risk_min:
            raise ValueError("low risk threshold must be below the elevated threshold")
        if not self.elevated_risk_min < self.high_risk_min <= 100:
            raise ValueError("risk thresholds must be in order and the top at most 100")
        if self.document_expiry_warning_days < 0:
            raise ValueError("document expiry warning must not be negative")

        # The address threshold is an enum, and the rest of the policy
        # is read from JSON. A policy read from a file has a string
        # in this field, and the alternative was a policy that
        # constructed fine and then blew up deep inside a check.
        object.__setattr__(
            self,
            "min_standard_address_quality",
            AddressQuality(self.min_standard_address_quality),
        )


@dataclass(frozen=True)
class Finding:
    """One thing about the customer that moved the score."""

    code: str
    title: str
    detail: str
    points: int
    severity: str = "medium"
    is_disqualifying: bool = False

    @property
    def blocking(self) -> bool:
        """Whether this finding alone stops the onboarding."""
        return self.is_disqualifying


@dataclass
class Assessment:
    """The outcome of the KYC assessment."""

    decision: Decision
    tier: RiskTier
    score: int = 0
    findings: list[Finding] = field(default_factory=list)
    evidence_score: int = 0
    checks_run: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    review_months: int = 12
    required_actions: list[str] = field(default_factory=list)

    @property
    def disqualifying(self) -> list[Finding]:
        """The findings that stopped it."""
        return [f for f in self.findings if f.blocking]

    @property
    def warnings(self) -> list[Finding]:
        """The findings worth a note but not a stop."""
        return [
            f
            for f in self.findings
            if not f.blocking and f.severity in ("low", "medium")
        ]

    @property
    def elevated(self) -> list[Finding]:
        """The findings that need a human."""
        return [f for f in self.findings if not f.blocking and f.severity == "high"]
