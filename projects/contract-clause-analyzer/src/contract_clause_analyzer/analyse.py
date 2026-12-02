"""
analyse.py -- turn clause matches into findings worth acting on.

Two judgements happen here, and they are the ones that make the tool
worth more than a highlighter.

**The risk.** A clause is not risky in the abstract; it is risky *for
the party you are*. "The Supplier shall indemnify the Customer
against all losses" is a critical risk if you are the supplier and
merely informational if you are the customer -- the customer wants
exactly that. Every pattern therefore carries a risk, and the party
decides which way it lands.

**The deviation.** Your standard position on a clause type is not
automatically the risk. A liability cap at twelve months of fees might
be exactly what you normally sign. What matters is whether the
contract matches your standard position or departs from it, and the
tool says so explicitly rather than making you remember.
"""

from __future__ import annotations

import re

from .extract import find_matches, _quote
from .model import (
    ClauseType,
    ContractReview,
    Finding,
    Match,
    Party,
    Playbook,
    Position,
    Risk,
    Severity,
)

#: Numbers written with words. "twelve (12) months" has to be found
#: as well as "12 months", because contracts use both and the
#: liability cap is the clause people write in words to soften.
WORD_NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
    "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    "ninety-nine point nine": 99.9,
    "twenty-four": 24, "twenty four": 24,
    "thirty-six": 36, "thirty six": 36,
    "forty-eight": 48, "forty eight": 48,
    "sixty-day": 60, "ninety-day": 90,
}

NUMBER_RE = re.compile(r"\b(\d+)\b")

#: A reference to another clause: "clause 6", "section 5.2", "Clause
#: 12". These are pointers, not amounts. Reading "7 times the fees"
#: out of "clause 7 (data protection)" is exactly the mistake this
#: excludes.
CLAUSE_REFERENCE_RE = re.compile(
    r"\b(?:clause|section|article|paragraph|sub-?clause)s?\s+"
    r"[\dIVX]+(?:\.\d+)*\b",
    re.IGNORECASE,
)

#: A list of clause references: "clauses 7.1 and 7.2", "sections 3
#: and 4". The word only appears once, so the reference regex above
#: catches the first number and leaves the rest.
CLAUSE_LIST_RE = re.compile(
    r"\b(?:clause|section|article|paragraph|sub-?clause)s?\s+"
    r"[\dIVX]+(?:\.\d+)*"
    r"(?:\s*(?:,|and|or|to)\s*[\dIVX]+(?:\.\d+)*)+",
    re.IGNORECASE,
)

#: The number a clause starts with: "7.1", "7.", "12". This is
#: labelling, not an amount. Reading "7.1" as the numbers 7 and 1
#: is what made the liability cap come out as "7 times the fees".
CLAUSE_NUMBER_RE = re.compile(r"^\s*\d+(?:\.\d+)*\.?\s+", re.MULTILINE)


def strip_clause_references(text: str) -> str:
    """Remove references to other clauses, so their numbers are not
    read as amounts.

    The list form is handled first, because "clauses 7.1 and 7.2"
    only mentions the word once and the single-reference pattern
    would leave the second number behind.
    """
    text = CLAUSE_LIST_RE.sub(" ", text)
    return CLAUSE_REFERENCE_RE.sub(" ", text)


def strip_clause_numbers(text: str) -> str:
    """Remove the number each clause is labelled with."""
    return CLAUSE_NUMBER_RE.sub("", text)


def extract_numbers(text: str) -> set[int]:
    """Every number in a clause, digits or words.

    "twelve (12) months" yields 12 once, not twice -- the number is
    what matters, not how many times it was written.
    """
    found: set[int] = set()
    lowered = text.lower()

    # A hyphenated compound is one number. "thirty-six" is 36, not
    # 30 and 6. The parts are matched first and removed, so the
    # compound is then matched whole.
    compounds = {
        word: value
        for word, value in WORD_NUMBERS.items()
        if "-" in word
    }

    for word, value in compounds.items():
        if re.search(rf"\b{re.escape(word)}\b", lowered):
            found.add(value)
            # Remove the compound so its parts cannot match.
            lowered = re.sub(rf"\b{re.escape(word)}\b", " ", lowered)

    for word, value in WORD_NUMBERS.items():
        if "-" in word:
            continue
        if re.search(rf"\b{re.escape(word)}\b", lowered):
            found.add(value)

    for digits in NUMBER_RE.findall(lowered):
        found.add(int(digits))

    return found


def _amount_numbers(text: str) -> set[int]:
    """The numbers in a clause that could be amounts.

    Clause references and clause numbers are labels and pointers, not
    amounts, so they are removed first.
    """
    return extract_numbers(strip_clause_numbers(strip_clause_references(text)))


def _numbers_in_quotes(text: str) -> set[int]:
    """Numbers inside quoted phrases.

    A quoted phrase is an example -- "such as 'thirty days'" -- and
    should not drive a judgement about a cap.
    """
    quoted = re.findall(r"[\"']([^\"']*)[\"']", text)
    if not quoted:
        return set()
    outside = re.sub(r"[\"'][^\"']*[\"']", " ", text)
    found = extract_numbers(outside)
    for phrase in quoted:
        found -= extract_numbers(phrase)
    return found


#: Multiples of fees that are outright dangerous as a liability cap.
DANGEROUS_CAP_MULTIPLES = {10, 20, 50, 100}
#: Multiples that are high but survivable.
HIGH_CAP_MULTIPLES = {3, 4, 5, 6, 7, 8, 9}

#: The patterns that are *about* a cap, rather than about something
#: carved out of one. Only these get their severity read off the
#: number in the cap.
CAP_PATTERNS = frozenset(
    {
        "Uncapped liability",
        "Liability cap on the whole contract",
    }
)

#: The patterns that are suppressed when another one applies to the
#: same clause. A cap that runs over a rolling period is the market
#: standard, so the rule about a cap on the whole contract does not
#: apply to it.
SUPPRESSED_BY: dict[str, str] = {
    "Liability cap on the whole contract": "Liability cap on a rolling period",
}

#: The phrase that makes a rolling period a rolling period.
ROLLING_PERIOD_MARKERS = ("months preceding", "months prior", "months before")


#: The patterns that only apply when a particular thing is *absent*.
#: These are checked against the clause text, so "no cure period" is
#: only reported when the contract genuinely does not give you one.
ABSENT_PATTERNS: dict[str, tuple[str, ...]] = {
    "Termination for breach with no cure period": (
        "cure period",
        "remedy that breach",
        "fails to remedy",
    ),
}

#: The phrase each pattern is looking for, to say what is missing.
ABSENT_WHAT: dict[str, str] = {
    "Termination for breach with no cure period": "a cure period",
}


def _is_suppressed(match: Match, matched_names: list[tuple[str, str]]) -> bool:
    """Whether another rule covers this clause better.

    A cap over a rolling period is the market standard, so the rule
    about a cap on the whole contract must not fire on it. Without
    this the good clause was reported as a red line.
    """
    suppressor = SUPPRESSED_BY.get(match.pattern.name)
    if suppressor is None:
        return False
    for name, text in matched_names:
        if name != suppressor:
            continue
        if any(marker in text for marker in ROLLING_PERIOD_MARKERS):
            return True
    return False


def _is_absent_finding(match: Match) -> bool:
    """Whether an "absence" pattern really is absent.

    A rule that says "this contract gives you no cure period" is
    only true if the clause really does not mention one. Firing on
    every termination-for-breach clause reported the generous
    thirty-day cure period as a missing one, which is backwards.
    """
    absent = ABSENT_PATTERNS.get(match.pattern.name)
    if absent is None:
        return True
    text = match.text.lower()
    return not any(phrase in text for phrase in absent)


def _cap_severity(match: Match) -> tuple[Severity, str]:
    """Read the liability cap out of a clause.

    Returns the severity and a note saying what the cap is, so the
    report can say "capped at 12 months of fees" rather than just
    "liability is capped".

    This only applies to a clause that actually sets a cap. A clause
    that carves a category *out* of a cap has its own severity in
    the playbook, and reading a number out of it would replace that
    judgement with a made-up one.
    """
    text = match.text.lower()

    if "unlimited" in text or "without limit" in text or "no limit" in text:
        return Severity.CRITICAL, "uncapped"

    numbers = _amount_numbers(match.text)

    if "shall not exceed" in text or "not exceed" in text:
        multiples = {n for n in numbers if n in DANGEROUS_CAP_MULTIPLES}
        if multiples:
            worst = max(multiples)
            return Severity.HIGH, f"{worst} times the fees"

        high = {n for n in numbers if n in HIGH_CAP_MULTIPLES}
        if high:
            worst = max(high)
            return Severity.MEDIUM, f"{worst} times the fees"

        if "month" in text and numbers:
            worst = max(numbers)
            if worst >= 24:
                return Severity.HIGH, f"{worst} months of fees"
            if worst > 12:
                return Severity.MEDIUM, f"{worst} months of fees"
            # Twelve months is the market standard. It is not a
            # problem to push back on.
            return Severity.LOW, f"{worst} months of fees"

        if "fees paid" in text:
            return Severity.LOW, "limited to the fees paid"

        if "total fees" in text:
            return Severity.MEDIUM, "capped at the total fees"

    return Severity.MEDIUM, "cap not quantified"


def _sets_a_cap(match: Match) -> bool:
    """Whether this clause actually sets a liability cap.

    A clause that carves a category *out* of a cap is not itself a
    cap. Reading a number out of it and reporting "7 times the fees"
    is worse than saying nothing.
    """
    if match.pattern.name not in CAP_PATTERNS:
        return False
    text = match.text.lower()
    if "unlimited" in text or "without limit" in text:
        return True
    return "shall not exceed" in text or "not exceed" in text


#: The rolling period that is the market standard. Anything longer is
#: a cap worth challenging.
STANDARD_ROLLING_MONTHS = 12


def _rolling_months(match: Match) -> int:
    """How many months the rolling cap rolls over, or zero."""
    if "months preceding" not in match.text.lower():
        if "months prior" not in match.text.lower():
            return 0
    numbers = _amount_numbers(match.text)
    months = [n for n in numbers if 1 <= n <= 120]
    return max(months) if months else 0


# The severity that goes with each risk. Severity is not a separate
# judgement from risk -- it is how much to worry about a risk of
# this kind. Deriving it keeps the two from disagreeing.
_SEVERITY_FOR_RISK: dict[Risk, Severity] = {
    Risk.OUTRIGHT_DANGEROUS: Severity.CRITICAL,
    Risk.UNFAVOURABLE: Severity.HIGH,
    Risk.NEUTRAL: Severity.MEDIUM,
    Risk.FAVOURABLE: Severity.INFORMATIONAL,
}


def _severity_for(match: Match, party: Party) -> tuple[Severity, str]:
    """The severity of a match, from the party you are.

    The pattern's own severity is the default. A clause that sets a
    liability cap is special-cased because the *number* in the cap
    matters more than the fact that there is a cap.
    """
    if match.clause_type == ClauseType.LIMITATION_OF_LIABILITY:
        if party == Party.SUPPLIER and _sets_a_cap(match):
            return _cap_severity(match)

    if match.pattern.name == "Liability cap on a rolling period":
        months = _rolling_months(match)
        if months and months > STANDARD_ROLLING_MONTHS:
            return Severity.MEDIUM, f"{months} months of fees"
        if months:
            return Severity.LOW, f"{months} months of fees"

    # Severity and risk have to agree. The risk is flipped for the
    # clause types where the two sides want opposite things, and a
    # finding that reads "critical" next to "favourable" is
    # nonsense. Where the risk has flipped against the party you
    # are, the severity follows it.
    # Severity follows the risk, because severity is the risk made
    # concrete. When the reading flips for the other side of the
    # contract the severity has to flip with it, or the finding
    # reads "critical -- favourable".
    risk = _risk_for(match, party)
    if risk != match.pattern.risk:
        return _SEVERITY_FOR_RISK[risk], match.pattern.name

    return match.pattern.severity, match.pattern.name


def _risk_for(match: Match, party: Party) -> Risk:
    """How the clause lands for the party you are.

    The pattern's risk is written from the supplier's side, because
    that is the side most of these contracts are read from. From the
    customer's side the reading flips for the clause types where the
    two sides want opposite things.

    The rolling cap is special: a twelve-month rolling cap is the
    standard position and is not against you, but a longer one is
    worse than the standard and has to be treated as such.
    """
    if match.pattern.name == "Liability cap on a rolling period":
        months = _rolling_months(match)
        if months and months > STANDARD_ROLLING_MONTHS:
            return Risk.UNFAVOURABLE
        if months:
            return Risk.NEUTRAL

    if party == Party.SUPPLIER:
        return match.pattern.risk

    # From the customer's side, the clauses that protect the
    # customer are the ones they want, and the clauses that protect
    # the supplier are the ones they want challenged.
    if match.pattern.flips_with_party:
        if match.pattern.risk == Risk.OUTRIGHT_DANGEROUS:
            # The clause that is dangerous for the supplier is the
            # one the customer wanted. From the customer's side it
            # is simply in their favour.
            return Risk.FAVOURABLE
        if match.pattern.risk == Risk.UNFAVOURABLE:
            return Risk.FAVOURABLE
        if match.pattern.risk == Risk.FAVOURABLE:
            return Risk.UNFAVOURABLE
    return match.pattern.risk


def _is_deviation(
    match: Match,
    positions: dict[ClauseType, Position],
    party: Party,
) -> tuple[bool, str]:
    """Whether the clause departs from your standard position.

    The comparison is on the *numbers*, because that is where
    contracts actually differ from each other. "Twelve months of fees"
    against a standard of "fees paid" is a deviation. Two clauses
    that both say "fees paid" are not, whatever else differs.

    A clause that works in your favour is never a deviation. Your
    standard position is the position you normally take, and a clause
    that is better than your standard is not a departure from it.
    """
    position = positions.get(match.clause_type)
    if position is None:
        return False, ""

    risk = _risk_for(match, party)
    if risk in {Risk.FAVOURABLE, Risk.NEUTRAL}:
        return False, position.text

    standard_numbers = _amount_numbers(position.text)
    clause_numbers = _amount_numbers(match.text)

    if standard_numbers or clause_numbers:
        if clause_numbers and standard_numbers and clause_numbers != standard_numbers:
            return True, position.text
        if clause_numbers and not standard_numbers:
            return True, position.text
        if standard_numbers and not clause_numbers:
            # The contract is vaguer than your standard. That is
            # still a deviation -- vaguer is not safer.
            return True, position.text

    return False, position.text


def analyse(
    text: str,
    playbook: Playbook,
    positions: dict[ClauseType, Position] | None = None,
) -> ContractReview:
    """Review a contract against a playbook.

    Args:
        text: The contract.
        playbook: The rules to check it against.
        positions: Your standard position on each clause type.

    Returns:
        The review, with the findings sorted worst first.
    """
    positions = positions or {}
    matches = find_matches(text, playbook)

    findings: list[Finding] = []
    seen: set[ClauseType] = set()

    matched_names: list[tuple[str, str]] = []
    for match in matches:
        matched_names.append((match.pattern.name, match.text.lower()))

    for match in matches:
        # The clause type is seen whether or not the finding
        # survives. A suppressed finding means "this rule does not
        # apply", not "this clause is not in the contract".
        seen.add(match.clause_type)
        if not _is_absent_finding(match):
            continue
        if _is_suppressed(match, matched_names):
            continue
        severity, detail = _severity_for(match, playbook.party)
        risk = _risk_for(match, playbook.party)
        deviation, standard = _is_deviation(match, positions, playbook.party)

        explanation = match.pattern.explanation
        if detail and detail != match.pattern.name:
            explanation = f"{explanation} ({detail})" if explanation else detail

        finding = Finding(
            clause_type=match.clause_type,
            name=match.pattern.name,
            risk=risk,
            severity=severity,
            severity_score=severity.rank,
            quote=_quote(match.text),
            section=match.section,
            explanation=explanation,
            counter=match.pattern.counter,
            red_line=match.pattern.red_line and risk in {
                Risk.UNFAVOURABLE, Risk.OUTRIGHT_DANGEROUS
            },
            is_deviation=deviation,
            standard=standard,
        )
        findings.append(finding)

    # A clause type you searched for and did not find is itself a
    # finding. A contract with no limitation of liability clause has
    # unlimited liability, and that should not be silent.
    missing: set[ClauseType] = set()
    for pattern in playbook.patterns:
        if pattern.clause_type in seen:
            continue
        if pattern.clause_type in missing:
            continue
        missing.add(pattern.clause_type)

    for clause_type in sorted(missing, key=lambda c: c.value):
        # Only flag the absence for the clause types where absence is
        # genuinely dangerous. A contract with no non-solicit clause
        # is not a problem.
        if clause_type not in {
            ClauseType.LIMITATION_OF_LIABILITY,
            ClauseType.DATA_PROTECTION,
            ClauseType.CONFIDENTIALITY,
            ClauseType.TERMINATION,
        }:
            continue
        severity = {
            ClauseType.LIMITATION_OF_LIABILITY: Severity.CRITICAL,
            ClauseType.DATA_PROTECTION: Severity.HIGH,
            ClauseType.CONFIDENTIALITY: Severity.HIGH,
            ClauseType.TERMINATION: Severity.HIGH,
        }[clause_type]
        findings.append(
            Finding(
                clause_type=clause_type,
                name=f"No {clause_type.value.replace('_', ' ')} clause found",
                risk=Risk.UNFAVOURABLE,
                severity=severity,
                severity_score=severity.rank,
                quote="",
                explanation=(
                    "No clause of this type appears in the contract. "
                    "Its absence is not neutral -- it means the default "
                    "legal position applies, which is rarely the one "
                    "you want."
                ),
                counter="Ask for a clause of this type to be added.",
                red_line=clause_type == ClauseType.LIMITATION_OF_LIABILITY,
                is_deviation=True,
            )
        )

    findings.sort(key=lambda f: (-f.severity_score, f.clause_type.value, f.name))

    red_lines = [f for f in findings if f.red_line]

    issues: list[str] = []
    if not matches:
        issues.append(
            "no clauses matched any pattern in the playbook -- check that "
            "the text is the contract and not a summary of it"
        )
    if len(red_lines) > 0:
        issues.append(
            f"{len(red_lines)} red line(s) that would need to change before signing"
        )

    return ContractReview(
        findings=findings,
        matches=matches,
        clauses_seen=seen,
        clauses_missing=missing,
        issues=issues,
        red_lines=red_lines,
    )
