"""Assessing a candidate against the job.

The assessment works in three steps.

1. **Each bar is cleared or not.** Six bars: money moved, value
   created, people reached, team led, things shipped, and time in
   production. Each is judged on its own, and each is either met or
   missed. Nothing is averaged, because the average of six things hides
   the one that is missing, and the one that is missing is the reason
   the hire is risky.

2. **Scale and scope are kept apart.** Budget owned and things built
   answer different questions, and a candidate who is strong on one
   and weak on the other is a real and common shape.

3. **The verdict is decided by the weakest bar, not by the average.**
   The same rule the supplier scorecard uses, and for the same reason:
   a candidate who clears five of six bars comfortably has a problem,
   and an average would say they are fine.

Then the **gaps** are worked out — what is missing, and what it would
take to close it, which is the part that decides whether this is a hire
or a development.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from .model import Candidate, Evidence, EvidenceKind, RoleProfile

#: How far past a bar a candidate has to be for it to count as "well
#: clear", by the kind of bar it is.
#:
#: This is not one number, because the bars are not the same shape.
#: Two and a half times the money bar is a great deal of room. Two and a
#: half times the "things shipped" bar would be five things when two
#: are needed, which is not room to spare, it is a different job. A
#: candidate who shipped three things when the bar was two has done the
#: job, and calling that thin would be wrong.
MARGINS = {
    "money moved": 2.5,
    "value created": 2.5,
    "people reached": 3.0,
    "team led": 1.5,
    "things shipped": 1.5,
    "in production": 2.0,
}

#: The default for a bar nobody has thought about.
DEFAULT_MARGIN = 2.0


@dataclass
class Bar:
    """One of the things the job needs, and where the candidate is."""

    name: str
    required: str
    actual: str
    met: bool
    #: How far past the bar the candidate is, as a multiple. Below 1.0
    #: is a shortfall.
    multiple: float = 0.0

    @property
    def is_short(self) -> bool:
        return not self.met

    @property
    def margin(self) -> float:
        """How far past this bar counts as well clear."""
        return MARGINS.get(self.name, DEFAULT_MARGIN)

    @property
    def is_clear(self) -> bool:
        """Whether the bar was cleared with room to spare."""
        return self.met and self.multiple >= self.margin

    @property
    def label(self) -> str:
        """How this bar reads in the report."""
        if self.is_clear:
            return "well clear"
        if self.met:
            return "cleared"
        return "MISSED"


@dataclass
class Assessment:
    """The whole comparison, and what it says."""

    candidate: Candidate
    role: RoleProfile
    bars: list[Bar] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    verdict: str = "not ready"
    #: The strongest thing about this candidate, in a sentence.
    strongest: str = ""
    #: What would have to be true to close the gap.
    could_close: bool = False
    reasons: list[str] = field(default_factory=list)

    @property
    def missed(self) -> list[Bar]:
        """The bars that were not cleared."""
        return [b for b in self.bars if b.is_short]

    @property
    def met(self) -> list[Bar]:
        """The bars that were cleared."""
        return [b for b in self.bars if b.met]

    @property
    def clearance(self) -> float:
        """How many of the bars were cleared, as a share."""
        if not self.bars:
            return 0.0
        return len(self.met) / len(self.bars)

    @property
    def weakest(self) -> Bar:
        """The bar that fell furthest short.

        The one that is furthest below the line, not the first one in
        the list. A candidate who missed one bar badly is a different
        proposition from one who missed three slightly, and the first
        one in the list would not tell them apart.
        """
        if not self.bars:
            raise ValueError("there are no bars to compare")
        return min(self.bars, key=lambda b: b.multiple)


def _bar(name: str, required: str, actual: str, have: float, need: float) -> Bar:
    """One bar, and whether it was cleared."""
    multiple = have / need if need else 0.0
    return Bar(
        name=name,
        required=required,
        actual=actual,
        met=have >= need,
        multiple=multiple,
    )


def assess(candidate: Candidate, role: RoleProfile | None = None) -> Assessment:
    """Assess one candidate against the role."""
    role = role or RoleProfile()

    bars = [
        _bar(
            "money moved",
            f"${role.budget_required:,.0f} of budget trusted",
            f"${candidate.total_budget:,.0f}",
            float(candidate.total_budget),
            float(role.budget_required),
        ),
        _bar(
            "value created",
            f"${role.value_required:,.0f} created or saved",
            f"${candidate.total_value:,.0f}",
            float(candidate.total_value),
            float(role.value_required),
        ),
        _bar(
            "people reached",
            f"{role.users_required:,} real users",
            f"{candidate.total_users:,}",
            float(candidate.total_users),
            float(role.users_required),
        ),
        _bar(
            "team led",
            f"{role.team_required}+ people",
            f"{candidate.largest_team}",
            float(candidate.largest_team),
            float(role.team_required),
        ),
        _bar(
            "things shipped",
            f"{role.shipped_required}+ shipped in production",
            f"{candidate.shipped_count}",
            float(candidate.shipped_count),
            float(role.shipped_required),
        ),
        _bar(
            "in production",
            f"{role.months_live_required}+ months live",
            f"{candidate.longest_live} months",
            float(candidate.longest_live),
            float(role.months_live_required),
        ),
    ]

    result = Assessment(candidate=candidate, role=role, bars=bars)
    result.gaps = _gaps(candidate, role, bars)
    result.verdict = _verdict(result)
    result.strongest = _strongest(candidate, bars)
    result.could_close = _could_close(candidate, role, bars)
    result.reasons = _reasons(candidate, role, bars, result)

    return result


def _gaps(candidate: Candidate, role: RoleProfile, bars: list[Bar]) -> list[str]:
    """What is missing, and how far off it is."""
    gaps: list[str] = []

    for bar in bars:
        if bar.met:
            continue
        gaps.append(
            f"{bar.name}: {bar.actual} against a bar of {bar.required}"
        )

    return gaps


def _verdict(result: Assessment) -> str:
    """What to do about this candidate.

    The order matters, the way it does in the supplier scorecard.

    - **Not ready** when a bar was missed. This is the case the whole
      assessment exists for, and it is not a soft answer: a million
      dollars a year is not a job for somebody who has not done the
      job.
    - **Strong hire** when every bar is cleared with room to spare.
      Somebody who beats every bar by a wide margin.
    - **Ready** when every bar is cleared, but not by much. They can do
      the job, and they will be learning in it.

    The average is deliberately not consulted. Six bars cleared and one
    missed has the same average as six cleared and one barely made, and
    they are not the same candidate.
    """
    if result.missed:
        return "not ready"

    if all(b.is_clear for b in result.bars):
        return "strong hire"

    return "ready"


def _strongest(candidate: Candidate, bars: list[Bar]) -> str:
    """The strongest thing about this candidate.

    The bar they cleared by the largest multiple. It is the thing to
    lead with, and it is the thing a candidate who has one overwhelming
    strength and several gaps should be told about first — because that
    is the thing worth betting on.

    The number of times over is what makes it readable. "410,000
    against a bar of 1,000" says nothing to anybody; "410 times the
    bar" does.
    """
    if not bars:
        return "nothing to go on yet"

    best = max(bars, key=lambda b: b.multiple)
    if not best.met:
        return "nothing is cleared yet"

    return f"{best.name}, at {best.multiple:.0f} times the bar ({best.actual})"


def _could_close(candidate: Candidate, role: RoleProfile, bars: list[Bar]) -> bool:
    """Whether this gap is realistically closeable.

    A gap is closeable when the candidate has done that thing at a
    scale **within one step** of the bar. Somebody who has led nine
    people is a plausible lead of twelve. Somebody who has led four is
    not, and no first six months turns four into twelve.

    A gap is not closeable when the candidate has never done that kind
    of thing at all, either. Somebody who has never shipped anything
    of their own has not done the "things shipped" job at any scale.

    The step is the same fraction as the margin for that bar. It is
    the difference between "a bit short of this" and "an order of
    magnitude away from this", and a hiring manager needs to be told
    which one they are looking at.
    """
    if not bars:
        return False

    for bar in bars:
        if bar.met:
            continue
        if not _one_step_away(candidate, bar, role):
            return False

    return True


def _one_step_away(candidate: Candidate, bar: Bar, role: RoleProfile) -> bool:
    """Whether the candidate has done this within one step of the bar.

    One step means they have reached at least half the bar. Below that
    it is a different job, and a good first six months is not going to
    turn it into this one.
    """
    own = [e for e in candidate.evidence if e.is_real]

    if bar.name == "money moved":
        return any(e.budget_owned >= role.budget_required / 2 for e in own)
    if bar.name == "value created":
        return any(e.value >= role.value_required / 2 for e in own)
    if bar.name == "people reached":
        return any(e.users >= role.users_required / 2 for e in own)
    if bar.name == "team led":
        return any(e.team_size >= role.team_required / 2 for e in own)
    if bar.name == "things shipped":
        return any(e.shipped for e in own)
    if bar.name == "in production":
        return any(e.months_live >= role.months_live_required / 2 for e in own)
    return False


def _reasons(
    candidate: Candidate, role: RoleProfile, bars: list[Bar], result: Assessment
) -> list[str]:
    """Why this assessment says what it says."""
    reasons: list[str] = []

    for bar in bars:
        if bar.is_clear:
            reasons.append(
                f"{bar.name} is well clear: {bar.actual} against {bar.required}"
            )

    for bar in bars:
        if bar.met:
            continue
        reasons.append(
            f"{bar.name} falls short: {bar.actual} against a bar of {bar.required}"
        )

    if candidate.judgement_score < 60:
        reasons.append(
            "there is not much evidence of judgement under pressure, which "
            "is what this job is mostly made of"
        )
    elif candidate.judgement_score >= 100:
        reasons.append(
            "judgement under pressure has been tested and they came through it"
        )

    # Evidence somebody merely used is not evidence they did anything.
    bystander = [e for e in candidate.evidence if e.kind is EvidenceKind.USED]
    if bystander:
        titles = ", ".join(e.title for e in bystander)
        reasons.append(
            f"not counted as their own work: {titles}"
        )

    if not reasons:
        reasons.append("nothing to raise")

    return reasons


def evidence_summary(candidate: Candidate) -> list[str]:
    """Each piece of the candidate's evidence, in a line."""
    lines: list[str] = []
    for e in candidate.evidence:
        bits = [f"{e.kind.value} {e.title}"]
        if e.value > 0:
            bits.append(f"${e.value:,.0f} of value")
        if e.budget_owned > 0:
            bits.append(f"${e.budget_owned:,.0f} of budget")
        if e.users > 0:
            bits.append(f"{e.users:,} users")
        if e.team_size > 0:
            bits.append(f"{e.team_size} people")
        if e.months_live > 0:
            bits.append(f"{e.months_live} months live")
        if not e.shipped:
            bits.append("not shipped")
        lines.append(", ".join(bits))
    return lines


def first_ninety_days(candidate: Candidate, role: RoleProfile) -> list[tuple[str, str]]:
    """What this candidate would do in their first ninety days.

    Built from what the assessment found, not from a template. A
    candidate who is strong on delivery and weak on the money gets a
    different first ninety days from one who is the other way round,
    because the gaps are what the ninety days have to be spent on.

    The plan has three phases and each phase has its own heading, so
    it reads as a plan rather than a list of good intentions. What goes
    in each phase is decided by the gap, because the things that must
    happen first are the things everything else depends on.

    A phase carries **everything** that belongs in it, not just the
    first thing. A candidate who is short on money, on value and on
    people has three gaps, and a plan that quietly dropped two of them
    would be telling a hiring manager that two of the three do not
    matter.
    """
    assessment = assess(candidate, role)
    missed = {b.name for b in assessment.missed}

    # What has to happen first, because the rest depends on it.
    first: list[str] = []
    # What happens once the groundwork is laid.
    second: list[str] = []
    # What proves it works.
    third: list[str] = []

    if "money moved" in missed:
        first.append(
            "get the budget and the mandate in writing, because nothing "
            "else can start without them"
        )
    if "value created" in missed:
        first.append(
            "find the two places where the money is, and prove the size "
            "of each before proposing anything"
        )
    if "team led" in missed:
        first.append(
            "meet every person who would report to this role, one to one, "
            "before making any promises to any of them"
        )
    if "things shipped" in missed:
        second.append(
            "get one thing in front of real users, however small, because "
            "nothing else is proof"
        )
    if "in production" in missed:
        second.append(
            "leave the current thing running and put a number on it, "
            "because a thing that works for a month is worth more than a "
            "thing that was launched"
        )
    if "people reached" in missed:
        third.append(
            "go and find the users who are not being served yet, because "
            "reach is a choice and not an accident"
        )

    if not missed:
        first.append(
            "meet the teams that will be affected, and read the systems "
            "before changing any of them"
        )
        second.append(
            "put a plan in front of the board with numbers in it, and say "
            "what it will cost"
        )
        third.append(
            "start the one thing that shows it works, and get it in front "
            "of real users"
        )

    if not first:
        first.append(
            "read the systems and meet the teams before proposing anything"
        )
    if not second:
        second.append(
            "agree what success looks like, in numbers, with the people "
            "who will be judged on it"
        )
    if not third:
        third.append(
            "put one number on the board that this role is responsible "
            "for, and show whether it is moving"
        )

    return [
        ("Days 1-30", _phase(first)),
        ("Days 31-60", _phase(second)),
        ("Days 61-90", _phase(third)),
    ]


def _phase(items: list[str]) -> str:
    """One phase of the plan, as a single piece of text.

    The items in a phase are joined rather than kept apart, because a
    phase of the plan is one thing to do, not a list of tasks the reader
    has to reassemble. Nothing is dropped: every gap that belongs in
    this phase is in here.

    Semicolons separate the items, because each one is a whole
    sentence with commas already inside it. Joining them with commas
    makes a paragraph of the same sentence.
    """
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    return "; ".join(items)
