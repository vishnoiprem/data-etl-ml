"""The reports: what the hiring manager reads, and what it has to say."""

from __future__ import annotations

from decimal import Decimal

from .engine import Assessment, evidence_summary, first_ninety_days
from .model import Candidate, RoleProfile

WIDTH = 78


def _money(amount: Decimal) -> str:
    """Money, with the sign on it."""
    return f"${amount:,.0f}"


def _cell(text: str, width: int) -> str:
    """A value in a column of a fixed width."""
    text = text or "-"
    if len(text) <= width:
        return text.ljust(width)
    return text[: width - 1] + "…"


def _wrapped(text: str, indent: str, width: int) -> list[str]:
    """A sentence broken across lines to fit the width of the page."""
    words = text.split()
    lines: list[str] = []
    current = indent

    for word in words:
        candidate = f"{current} {word}" if current.strip() else f"{current}{word}"
        if len(candidate) > width and current.strip():
            lines.append(current.rstrip())
            current = f"{indent}{word}"
        else:
            current = candidate

    if current.strip():
        lines.append(current.rstrip())

    return lines


def render_summary(a: Assessment) -> str:
    """The headline, and the verdict."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append(f"  {a.role.title.upper()}  -  {a.candidate.name}")
    lines.append("=" * WIDTH)
    lines.append("")

    lines.append("  THE VERDICT")
    lines.append("-" * (WIDTH - 2))
    lines.extend(_wrapped(_verdict(a), indent="    ", width=WIDTH))
    lines.append("")

    lines.append("  THE BARS")
    lines.append("-" * (WIDTH - 2))
    for bar in a.bars:
        mark = "ok  " if bar.met else "MISS"
        lines.append(
            f"    {mark}  {_cell(bar.name, 16)}{_cell(bar.actual, 22)}"
            f"{_cell(bar.label, 14)}"
        )
    lines.append("")

    lines.append("  THE NUMBERS")
    lines.append("-" * (WIDTH - 2))
    lines.append(f"  {'Bars cleared':<38}{f'{len(a.met)} of {len(a.bars)}':>14}")
    lines.append(
        f"  {'Value created':<38}{_money(a.candidate.total_value):>14}"
    )
    lines.append(
        f"  {'Largest budget trusted':<38}{_money(a.candidate.total_budget):>14}"
    )
    lines.append(
        f"  {'Judgement under pressure':<38}{a.candidate.judgement_score:>11.0f}/100"
    )
    lines.append("")

    return "\n".join(line.rstrip() for line in lines) + "\n"


def _verdict(a: Assessment) -> str:
    """What the assessment says, in a paragraph."""
    if a.verdict == "not ready":
        worst = a.weakest
        return (
            f"Not ready for this role. {a.candidate.name} clears "
            f"{len(a.met)} of the {len(a.bars)} bars, and the one that "
            f"falls furthest short is {worst.name} - {worst.actual} "
            f"against a bar of {worst.required}. "
            f"{_closable(a)}"
        )

    if a.verdict == "strong hire":
        return (
            f"Strong hire. {a.candidate.name} clears every bar with room "
            f"to spare, and the strongest is {a.strongest}. "
            f"The evidence here is theirs - things they built and owned, "
            f"running in production, reaching real users."
        )

    return (
        f"Ready. {a.candidate.name} clears every bar, though not by much. "
        f"The strongest is {a.strongest}. "
        f"This is somebody who can do the job and will be learning in it."
    )


def _closable(a: Assessment) -> str:
    """Whether the gap could be closed, said plainly."""
    if a.could_close:
        return (
            "The gap is in something they have done at a scale close to "
            "this, so it is the kind of gap that closes with the right "
            "remit."
        )
    return (
        "The gap is in something they have done only at a much smaller "
        "scale, and no good first six months turns that into this."
    )


def render_evidence(candidate: Candidate) -> str:
    """What the candidate has actually done."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append(f"  WHAT THEY HAVE DONE  -  {candidate.name}")
    lines.append("=" * WIDTH)
    lines.append("")
    lines.append(f"  {candidate.current_role}, {candidate.years_in_ai} years in AI")
    lines.append("")

    for line in evidence_summary(candidate):
        lines.extend(_wrapped(f"- {line}", indent="    ", width=WIDTH))
    lines.append("")

    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_gaps(a: Assessment) -> str:
    """What is missing."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append(f"  THE GAPS  -  {a.candidate.name}")
    lines.append("=" * WIDTH)
    lines.append("")

    if not a.gaps:
        lines.append("  Nothing. Every bar is cleared.")
        lines.append("")
        return "\n".join(line.rstrip() for line in lines) + "\n"

    lines.append("  MISSED")
    for gap in a.gaps:
        lines.extend(_wrapped(f"- {gap}", indent="    ", width=WIDTH))
    lines.append("")

    lines.append("  CAN IT CLOSE?")
    lines.extend(_wrapped(f"- {_closable(a)}", indent="    ", width=WIDTH))
    lines.append("")

    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_plan(a: Assessment) -> str:
    """The first ninety days.

    For a candidate who is not ready this is not a plan for the job,
    it is what would have to happen first if the role were to be given
    to them anyway. Saying so is the point of the heading — a hiring
    manager should not read it as a recommendation.
    """
    lines: list[str] = []
    lines.append("=" * WIDTH)

    if a.verdict == "not ready":
        lines.append(f"  WHAT WOULD HAVE TO HAPPEN FIRST  -  {a.candidate.name}")
    else:
        lines.append(f"  THE FIRST NINETY DAYS  -  {a.candidate.name}")

    lines.append("=" * WIDTH)
    lines.append("")

    if a.verdict == "not ready":
        lines.append(
            "  This is not a plan for the job. It is what would have to be"
        )
        lines.append(
            "  true first if the role were to be given to them anyway."
        )
        lines.append("")

    for when, what in first_ninety_days(a.candidate, a.role):
        lines.append(f"  {when}")
        lines.extend(_wrapped(what, indent="    ", width=WIDTH))
        lines.append("")

    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_reasons(a: Assessment) -> str:
    """Why the assessment says what it says."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append(f"  WHY  -  {a.candidate.name}")
    lines.append("=" * WIDTH)
    lines.append("")

    for reason in a.reasons:
        lines.extend(_wrapped(f"- {reason}", indent="    ", width=WIDTH))
    lines.append("")

    return "\n".join(line.rstrip() for line in lines) + "\n"


def render_role(role: RoleProfile) -> str:
    """What the job needs."""
    lines: list[str] = []
    lines.append("=" * WIDTH)
    lines.append(f"  THE ROLE  -  {role.title}")
    lines.append("=" * WIDTH)
    lines.append("")

    lines.append("  THE BARS")
    lines.append("-" * (WIDTH - 2))
    for name, bar in role.bars.items():
        lines.append(f"    {_cell(name, 20)}{bar}")
    lines.append("")

    return "\n".join(line.rstrip() for line in lines) + "\n"
