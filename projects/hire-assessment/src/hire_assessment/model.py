"""Candidates for a top AI role, and what they have actually done.

A role at a million dollars a year is not decided on a resume. It is
decided on three things, and they are three different things:

- **Money moved.** How much of the business's money this person has
  been trusted with, and what came of it. This is the scale question.
- **Systems shipped.** What actually went live, and who used it. This
  is the delivery question.
- **People led.** How many people worked for this person, and how far
  the team went. This is the leverage question.

A fourth thing is not on the resume at all and decides more than the
other three: **judgement**. Has this person been wrong in public, and
what did they do about it? Anyone can have a good year. What separates
a candidate for this job from a candidate for a good job is what
happened the time their judgement was tested.

The other thing that matters is that **scale and scope are different
axes**. A person who ran two hundred million dollars of budget inside a
five-thousand-person company has not done what a person who ran two
million dollars of budget and owned the entire roadmap for it has done.
The first has managed scale. The second has had the whole thing. A
candidate is strong if they have done both, and the assessment has to
say which one is missing rather than averaging them into a number that
hides it.

The pieces:

- `Evidence`: one thing a candidate did, and what it was worth
- `Candidate`: a person, their evidence, and their judgement
- `RoleProfile`: what the job actually needs
- `Assessment`: the comparison, and the gaps
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum


class EvidenceKind(Enum):
    """What kind of thing the evidence is.

    The kind matters because the three kinds are not interchangeable. A
    person who was *responsible* for a system is not the same as a person
    who *built* it, and neither is the same as a person who merely used
    it. A candidate whose evidence is all "used" has not shipped
    anything.
    """

    BUILT = "built"
    OWNED = "owned"
    USED = "used"


class Evidence:
    """One thing a candidate did, and what it was worth.

    `revenue_uplift` is money the business gained because of this work.
    `cost_removed` is money the business stopped spending. `budget_owned`
    is money the business trusted this person with. They are kept
    apart, because they answer different questions and mixing them
    produces a number that means nothing.
    """

    __slots__ = (
        "title",
        "kind",
        "revenue_uplift",
        "cost_removed",
        "budget_owned",
        "users",
        "shipped",
        "months_live",
        "team_size",
    )

    def __init__(
        self,
        title: str,
        kind: EvidenceKind = EvidenceKind.OWNED,
        revenue_uplift: Decimal = Decimal("0"),
        cost_removed: Decimal = Decimal("0"),
        budget_owned: Decimal = Decimal("0"),
        users: int = 0,
        shipped: bool = False,
        months_live: int = 0,
        team_size: int = 0,
    ) -> None:
        self.title = title
        self.kind = kind
        self.revenue_uplift = revenue_uplift
        self.cost_removed = cost_removed
        self.budget_owned = budget_owned
        self.users = users
        self.shipped = shipped
        self.months_live = months_live
        self.team_size = team_size

    @property
    def value(self) -> Decimal:
        """The money this piece of evidence is worth.

        This is the money the business gained, not the money the
        business spent. A candidate who spent a hundred million dollars
        well has not demonstrated a hundred million dollars of value,
        and adding spend to gain would let a big spender beat a big
        earner every time.
        """
        return self.revenue_uplift + self.cost_removed

    @property
    def is_real(self) -> bool:
        """Whether this is evidence of the candidate's own work.

        Something that was used, rather than built or owned, says the
        candidate was present for it. That is not nothing, but it is not
        the same thing, and counting it as though it were would let a
        bystander pass for an author.
        """
        return self.kind in (EvidenceKind.BUILT, EvidenceKind.OWNED)


@dataclass(frozen=True)
class RoleProfile:
    """What the job actually needs.

    These are the bars. A candidate is measured against them, and a
    candidate who clears one of them comfortably and misses another
    badly is a different proposition from one who clears all of them
    narrowly.
    """

    #: The role's name, as it is written in the job posting.
    title: str = "VP of AI"
    #: The money the business will trust this person with.
    budget_required: Decimal = Decimal("10000000")
    #: The value the business needs to see demonstrated.
    value_required: Decimal = Decimal("5000000")
    #: How many people have to have used what this person shipped.
    users_required: int = 1000
    #: How big the team has to be for this to be the right job.
    team_required: int = 10
    #: The number of separate things that have to have gone live.
    shipped_required: int = 2
    #: How long something has to have been running to count.
    months_live_required: int = 6

    @property
    def bars(self) -> dict[str, str]:
        """The bars, as they read in the report."""
        return {
            "money moved": f"${self.budget_required:,.0f} of budget trusted",
            "value created": f"${self.value_required:,.0f} created or saved",
            "people reached": f"{self.users_required:,} real users",
            "team led": f"{self.team_required}+ people",
            "things shipped": f"{self.shipped_required}+ shipped in production",
            "in production": f"{self.months_live_required}+ months live",
        }


@dataclass
class Candidate:
    """A person being considered for the role."""

    name: str
    current_role: str
    years_in_ai: int = 0
    evidence: list[Evidence] = field(default_factory=list)
    #: Judgement calls this person has made, and what came of them.
    judgement_calls: list["JudgementCall"] = field(default_factory=list)
    #: Whether they have led a team through a failed project.
    has_fired: bool = False
    #: Whether they have been wrong in public and said so.
    owned_a_mistake: bool = False

    @property
    def total_value(self) -> Decimal:
        """The value this candidate has demonstrated.

        Only from evidence that is their own work. Something they merely
        used is not theirs, and counting it would let them claim the
        value of somebody else's product.
        """
        return sum((e.value for e in self.evidence if e.is_real), Decimal("0"))

    @property
    def total_budget(self) -> Decimal:
        """The biggest budget this candidate has been trusted with.

        The biggest, not the sum. Two budgets of ten million are not
        twenty million of trust — they are two chances to be trusted
        with ten million.
        """
        if not self.evidence:
            return Decimal("0")
        return max(e.budget_owned for e in self.evidence)

    @property
    def total_users(self) -> int:
        """The most people any one thing of theirs reached.

        Only from evidence that is their own work. Somebody who was
        present for a product that a million people used has not reached
        a million people, and counting it would let them clear the bar
        on somebody else's achievement.
        """
        own = [e for e in self.evidence if e.is_real]
        if not own:
            return 0
        return max(e.users for e in own)

    @property
    def shipped_count(self) -> int:
        """How many separate things of theirs went live."""
        return sum(1 for e in self.evidence if e.shipped and e.is_real)

    @property
    def longest_live(self) -> int:
        """The longest any one of their things has been running."""
        if not self.evidence:
            return 0
        return max(e.months_live for e in self.evidence)

    @property
    def largest_team(self) -> int:
        """The biggest team that has worked for this candidate."""
        if not self.evidence:
            return 0
        return max(e.team_size for e in self.evidence)

    @property
    def judgement_score(self) -> float:
        """How this candidate has handled being wrong.

        Out of 100. Three things count: making a call at all, owning it
        when it was wrong, and having been through the failure of
        something they were responsible for.

        The third one is worth the most, because it is the one nobody
        volunteers. A candidate who has never had a project fail has
        not been tested, and it is not evidence that they are careful —
        it is evidence that they have not yet been in a position where
        it could show.
        """
        score = 0.0
        if self.judgement_calls:
            score += 40.0
        if self.owned_a_mistake:
            score += 30.0
        if self.has_fired:
            score += 30.0
        return score


@dataclass(frozen=True)
class JudgementCall:
    """A decision this candidate made, and how it turned out."""

    decision: str
    outcome: str
    was_wrong: bool = False
    months_to_impact: int = 0
