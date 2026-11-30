"""
model.py -- the clauses, the playbook, and the findings.

The idea that drives the whole thing: a contract is read by
highlighting. Every reviewer has a list of clause types they care
about -- liability, termination, payment terms, IP -- and the job is
to find those clauses in the text and say what they are worth.

Two things make this more than a regex:

1. **The match has to be anchored to a clause type.** "The Supplier
   shall indemnify" is a liability clause. The same words inside a
   list of definitions are not. A finding without a clause type is
   just a highlighted sentence.
2. **A finding has to be compared against a playbook.** The same
   clause is a different thing depending on whether it matches the
   position you would normally take. A liability cap at 12 months of
   fees is your standard position. A cap at 100 times the fees is
   not, and nobody should have to read both to tell the difference.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from enum import Enum


class ClauseType(str, Enum):
    """What kind of clause this is.

    Attributes:
        LIMITATION_OF_LIABILITY: Caps on what you can be made to pay.
        INDEMNITY: Obligations to cover the other side's losses.
        TERMINATION: Rights to end the contract.
        PAYMENT_TERMS: When and how much gets paid.
        IP_OWNERSHIP: Who owns the work.
        CONFIDENTIALITY: Handling of confidential information.
        DATA_PROTECTION: Personal data and privacy obligations.
        SERVICE_LEVELS: Performance commitments and credits.
        GOVERNING_LAW: Which law and courts apply.
        RENEWAL: Auto-renewal and notice periods.
        NON_SOLICIT: Restrictions on hiring each other's staff.
        ASSIGNMENT: Rights to transfer the contract.
        FORCE_MAJEURE: Relief when things go wrong outside control.
        AUDIT: Rights to inspect each other's records.
        INSURANCE: Required cover.
    """

    LIMITATION_OF_LIABILITY = "limitation_of_liability"
    INDEMNITY = "indemnity"
    TERMINATION = "termination"
    PAYMENT_TERMS = "payment_terms"
    IP_OWNERSHIP = "ip_ownership"
    CONFIDENTIALITY = "confidentiality"
    DATA_PROTECTION = "data_protection"
    SERVICE_LEVELS = "service_levels"
    GOVERNING_LAW = "governing_law"
    RENEWAL = "renewal"
    NON_SOLICIT = "non_solicit"
    ASSIGNMENT = "assignment"
    FORCE_MAJEURE = "force_majeure"
    AUDIT = "audit"
    INSURANCE = "insurance"


class Severity(str, Enum):
    """How much a clause should worry you.

    The scale is deliberately about *consequence*, not about how
    unusual the language is. A rare clause that puts your entire
    liability at stake is critical; a common clause that sets a
    30-day payment term is informational.
    """

    INFORMATIONAL = "informational"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

    @property
    def rank(self) -> int:
        """A number to sort on, biggest first."""
        return {
            Severity.INFORMATIONAL: 0,
            Severity.LOW: 1,
            Severity.MEDIUM: 2,
            Severity.HIGH: 3,
            Severity.CRITICAL: 4,
        }[self]


class Risk(str, Enum):
    """Whether a clause works for you or against you.

    The distinction that matters most in the whole tool. A clause is
    not "risky" in the abstract -- it is risky *for the party you
    are*. An uncapped liability clause is a critical risk when you
    are the supplier and merely informational when you are the
    customer, because the customer wants the supplier to carry it.
    """

    FAVOURABLE = "favourable"
    NEUTRAL = "neutral"
    UNFAVOURABLE = "unfavourable"
    OUTRIGHT_DANGEROUS = "outright_dangerous"


class Party(str, Enum):
    """Which side of the contract you are on.

    Everything in the analysis depends on this. The same clause gets
    the opposite reading from each side.
    """

    CUSTOMER = "customer"
    SUPPLIER = "supplier"


@dataclass(frozen=True)
class ClausePattern:
    """One rule in the playbook.

    Attributes:
        clause_type: What kind of clause this pattern finds.
        name: What to call the rule.
        keywords: Words that must appear for the pattern to fire.
            All of them, not any of them -- a rule that fires on a
            single common word finds everything.
        alternatives: Alternative ways of saying the same thing.
            Any one of these satisfies the requirement, on its own.
            This is how a rule covers the several ways a clause gets
            written without loosening the rule so far that it fires
            on everything.
        risk: How bad it is when it fires.
        severity: How much to worry.
        explanation: Why it matters, in plain words.
        red_line: Whether this is one you would refuse to sign.
        counter: What to ask for instead.
        flips_with_party: Whether the rule reads the opposite way
            from the other side of the contract. Some clauses are
            good for both sides -- excluding indirect damages, for
            one -- and flipping those would be wrong. Some are good
            for one side and bad for the other -- an uncapped
            liability is bad for the supplier and good for the
            customer -- and those have to flip.
    """

    clause_type: ClauseType
    name: str
    keywords: tuple[str, ...]
    alternatives: tuple[str, ...] = ()
    risk: Risk = Risk.UNFAVOURABLE
    severity: Severity = Severity.MEDIUM
    explanation: str = ""
    red_line: bool = False
    counter: str = ""
    flips_with_party: bool = True

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("name cannot be empty")
        if not self.keywords:
            raise ValueError(f"{self.name}: keywords cannot be empty")
        for keyword in self.keywords + self.alternatives:
            if not keyword.strip():
                raise ValueError(f"{self.name}: keyword cannot be empty")
            if len(keyword.split()) > 4:
                # A long keyword almost always means the author meant
                # a list of separate keywords and wrote one long
                # string instead. The pattern would then almost never
                # fire, and it would fail silently.
                raise ValueError(
                    f"{self.name}: keyword {keyword!r} is too long to be a "
                    "single phrase -- split it into separate keywords"
                )


@dataclass(frozen=True)
class Playbook:
    """The set of rules to check a contract against.

    Attributes:
        name: What the playbook is called.
        patterns: The rules.
        party: Which side you are on. Every risk reading depends
            on this, so it lives here rather than being passed
            around to every function.
    """

    name: str
    patterns: tuple[ClausePattern, ...] = ()
    party: Party = Party.SUPPLIER

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("name cannot be empty")
        seen: set[str] = set()
        for pattern in self.patterns:
            if pattern.name in seen:
                raise ValueError(f"duplicate pattern name: {pattern.name}")
            seen.add(pattern.name)

    def for_type(self, clause_type: ClauseType) -> list[ClausePattern]:
        """The patterns that look for a given clause type."""
        return [p for p in self.patterns if p.clause_type == clause_type]


@dataclass(frozen=True)
class Match:
    """One clause found in the text.

    Attributes:
        clause_type: What kind of clause it is.
        pattern: The rule that fired.
        text: The clause text.
        start: Where it starts in the source.
        end: Where it ends.
        section: The heading it was found under.
    """

    clause_type: ClauseType
    pattern: ClausePattern
    text: str
    start: int = 0
    end: int = 0
    section: str = ""


@dataclass(frozen=True)
class Finding:
    """One thing worth knowing about the contract.

    Attributes:
        clause_type: What kind of clause it is.
        name: The rule that fired.
        risk: Whether it works for you or against you.
        severity: How much to worry.
        severity_score: A number to sort on.
        quote: The clause text.
        section: The heading it was found under.
        explanation: Why it matters.
        counter: What to ask for instead.
        red_line: Whether this is one you would refuse to sign.
        is_deviation: Whether it differs from your standard
            position.
        standard: Your standard position on this clause type.
    """

    clause_type: ClauseType
    name: str
    risk: Risk
    severity: Severity
    severity_score: int
    quote: str = ""
    section: str = ""
    explanation: str = ""
    counter: str = ""
    red_line: bool = False
    is_deviation: bool = False
    standard: str = ""

    def as_dict(self) -> dict:
        """A JSON-friendly representation."""
        return {
            "clause_type": self.clause_type.value,
            "name": self.name,
            "risk": self.risk.value,
            "severity": self.severity.value,
            "severity_score": self.severity_score,
            "quote": self.quote,
            "section": self.section,
            "explanation": self.explanation,
            "counter": self.counter,
            "red_line": self.red_line,
            "is_deviation": self.is_deviation,
            "standard": self.standard,
        }


@dataclass(frozen=True)
class Position:
    """Your standard position on a clause type.

    This is what makes a deviation detectable. Without it, every
    liability cap looks the same and the reviewer has to remember
    what they normally agree to.

    Attributes:
        clause_type: The clause type.
        text: What your standard position says.
        preferred: Whether your standard position is the one you
            would rather have.
    """

    clause_type: ClauseType
    text: str
    preferred: bool = True

    def __post_init__(self) -> None:
        if not self.text.strip():
            raise ValueError("text cannot be empty")


@dataclass
class ContractReview:
    """The whole review.

    Attributes:
        findings: Everything found, worst first.
        matches: The raw clause matches.
        clauses_seen: The clause types that were found at all.
        clauses_missing: The clause types that were searched for
            and not found. A missing liability clause is itself a
            finding.
        issues: Things worth flagging about the review itself.
        red_lines: The findings that are red lines.
    """

    findings: list[Finding] = field(default_factory=list)
    matches: list[Match] = field(default_factory=list)
    clauses_seen: set[ClauseType] = field(default_factory=set)
    clauses_missing: set[ClauseType] = field(default_factory=set)
    issues: list[str] = field(default_factory=list)
    red_lines: list[Finding] = field(default_factory=list)

    @property
    def worst_severity(self) -> Severity:
        """The severity of the worst finding."""
        if not self.findings:
            return Severity.INFORMATIONAL
        return max((f.severity for f in self.findings), key=lambda s: s.rank)
