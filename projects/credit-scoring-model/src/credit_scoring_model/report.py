"""The credit committee's view of one borrower, and of the model's health.

Two reports. The first is what the credit officer reads: the score,
the grade, the probability, the decision, the reason it came out that
way, and what has to be true of the facility. The second is what the
model owner reads: whether the population the model is scoring has
moved enough that the score can no longer be trusted.
"""

from __future__ import annotations

from .model import MonitoringReport, RiskBand, RiskGrade, ScoreResult

WIDTH = 78


def _rule(char: str = "-") -> str:
    return char * WIDTH


def _header(title: str, subtitle: str = "") -> list[str]:
    lines = ["=" * WIDTH, f"  {title}"]
    if subtitle:
        lines.append(f"  {subtitle}")
    lines.append("=" * WIDTH)
    return lines


def _section(title: str) -> list[str]:
    return ["", _rule(), f"  {title}", _rule()]


def _decision_text(band: RiskBand) -> str:
    return {
        RiskBand.ACCEPT: "ACCEPT",
        RiskBand.ACCEPT_WITH_CONDITIONS: "ACCEPT WITH CONDITIONS",
        RiskBand.REFER: "REFER TO A CREDIT OFFICER",
        RiskBand.DECLINE: "DECLINE",
    }[band]


def render_result(result: ScoreResult) -> str:
    """The credit officer's report."""
    lines = _header(
        "CREDIT SCORING RESULT",
        f"{result.company_id} -- score {result.score}, grade {result.grade.label}",
    )

    lines += _section("THE RESULT")
    lines.append(f"  Score                       {result.score}")
    lines.append(f"  Grade                       {result.grade.label} ({result.grade.description})")
    lines.append(
        f"  Probability of default      {result.probability_of_default:.2%}"
    )
    lines.append(f"  Decision                    {_decision_text(result.band)}")
    lines.append(f"  Requested                   {result.requested_amount:,.0f}")
    lines.append(f"  Maximum facility            {result.max_facility:,.0f}")
    if result.facility_shortfall > 0:
        lines.append(
            f"  Shortfall                   {result.facility_shortfall:,.0f}"
        )
    lines.append("")

    lines += _section("HOW THE SCORE WAS BUILT")
    for factor in result.factors:
        lines.append(f"  {factor.factor:<18} {factor.points:>4} points   {factor.description}")
    lines.append("")
    lines.append(f"  {'':.<18} {result.score:>4} points")

    if result.facility_shortfall > 0:
        lines += _section("THE FACILITY IS SHORTER THAN THE REQUEST")
        lines.append(
            f"  The policy supports {result.max_facility:,.0f} against a request "
            f"of {result.requested_amount:,.0f}, so there is "
            f"{result.facility_shortfall:,.0f} to find or to decline."
        )
        lines.append("")

    lines += _section("WHY IT SCORED THAT WAY")
    if result.reasons:
        for reason in result.reasons:
            lines.append(f"  - {reason}")
    else:
        lines.append("  No weak factors. The borrower scored well on every factor.")

    heading = (
        "WHAT WOULD HAVE TO CHANGE"
        if result.band is RiskBand.DECLINE
        else "WHAT HAS TO BE TRUE OF THE FACILITY"
    )
    lines += _section(heading)
    if result.conditions:
        for index, condition in enumerate(result.conditions, start=1):
            lines.append(f"  {index}. {condition}")
    else:
        lines.append("  No conditions. The facility can be offered as it stands.")

    lines.append("")
    lines.append(_rule("="))
    lines.append("")
    return "\n".join(lines)


def render_monitoring(report: MonitoringReport) -> str:
    """The model owner's report."""
    lines = _header(
        "POPULATION STABILITY MONITORING",
        f"{report.run_date} -- {report.features_checked} features checked"
        if report.run_date
        else f"{report.features_checked} features checked",
    )

    lines += _section("THE RESULT")
    lines.append(f"  Features checked             {report.features_checked}")
    lines.append(f"  Features that have moved      {len(report.breached)}")
    lines.append(
        f"  Model status                  "
        f"{'STILL CALIBRATED' if report.stable else 'NEEDS ATTENTION'}"
    )
    lines.append("")

    lines += _section("THE FEATURES")
    for result in report.results:
        lines.append(f"  {result.feature:<20} PSI {result.psi:>7.3f}   {result.band.upper()}")
        lines.append(f"      {result.detail}")

    lines += _section("NOTES")
    for note in report.notes:
        lines.append(f"  - {note}")

    lines.append("")
    lines.append(_rule("="))
    lines.append("")
    return "\n".join(lines)


def render_queue(results: list[ScoreResult]) -> str:
    """The book, ordered by how much it needs attention."""
    order = {
        RiskBand.DECLINE: 0,
        RiskBand.REFER: 1,
        RiskBand.ACCEPT_WITH_CONDITIONS: 2,
        RiskBand.ACCEPT: 3,
    }
    ordered = sorted(results, key=lambda r: (order[r.band], r.score))

    lines = _header("CREDIT BOOK", f"{len(ordered)} borrowers")
    lines.append(f"  {'ID':<12} {'SCORE':>6} {'GRADE':>6}  {'DECISION':<26} {'MAX FACILITY':>14}")
    lines.append(f"  {_rule()[:72]}")
    for result in ordered:
        lines.append(
            f"  {result.company_id:<12} {result.score:>6} {result.grade.label:>6}  "
            f"{_decision_text(result.band):<26} {result.max_facility:>14,.0f}"
        )
    lines.append("")
    lines.append(_rule("="))
    lines.append("")
    return "\n".join(lines)
