"""The reports: what the buyer reads, and what the model owner reads.

Two audiences, two documents.

**The buyer** wants to know what to do about one supplier. The
supplier report gives the score, the band, the forecast, the
anomalies, the money at risk and the recommendation, with the reasons
written out. It is written to be read by somebody with a job to do
and a supplier on the phone, so it leads with the decision.

**The model owner** wants to know whether the model can still be
trusted. The health report gives the drift numbers, the calibration,
and the performance. It is written to be read at the start of a
quarter, when the question is whether the scores from last quarter
can be used at all.
"""

from __future__ import annotations

from .model import (
    Anomaly,
    Decision,
    DriftReport,
    LeadTimeForecast,
    SupplierDecision,
    SupplierRisk,
)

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


def render_supplier_report(
    decision: SupplierDecision,
    risk: SupplierRisk | None = None,
    forecast: LeadTimeForecast | None = None,
    anomalies: list[Anomaly] | None = None,
) -> str:
    """The report for one supplier."""
    anomalies = anomalies or []
    lines = _header(
        "SUPPLIER RISK REPORT",
        f"{decision.supplier_name} ({decision.supplier_id}) -- {decision.decision.label}",
    )

    lines += _section("THE DECISION")
    lines.append(f"  Decision                    {decision.decision.label}")
    lines.append(f"  Risk probability            {decision.risk_probability:.1%}")
    lines.append(
        f"  Risk band                   {decision.band.label} -- {decision.band.description}"
    )
    lines.append(f"  Exposure                    {decision.exposure:,.0f}")
    lines.append(f"  Confidence                  {decision.confidence}")
    lines.append(f"  Model version               {decision.model_version}")
    lines.append("")

    if forecast is not None:
        lines += _section("THE FORECAST")
        lines.append(f"  Typical lead time           {forecast.p50:.0f} days (median)")
        lines.append(f"  Planning window             {forecast.p10:.0f} to {forecast.p90:.0f} days")
        lines.append(f"  Uncertainty                 {forecast.interval_width:.0f} days")
        if forecast.coefficient_of_variation > 0.5:
            lines.append("  The lead time is unpredictable. Plan on the upper bound.")
        lines.append("")

    supplier_anomalies = [a for a in anomalies if a.supplier_id == decision.supplier_id]
    if supplier_anomalies:
        lines += _section("WHAT WENT WRONG")
        for anomaly in supplier_anomalies[:6]:
            lines.append(f"  [{anomaly.severity.upper():8s}] {anomaly.describe()}")
        lines.append("")

    lines += _section("WHY")
    for reason in decision.reasons:
        lines.append(f"  {reason}")
    if not decision.reasons:
        lines.append("  No findings.")
    lines.append("")

    if decision.decision is Decision.REPLACE:
        lines += _section("BEFORE YOU DO THIS")
        lines.append("  Replacing a supplier is not reversible in a week. Check that an")
        lines.append("  alternative is qualified and priced before the first order moves.")
        lines.append("")
    elif decision.decision is Decision.DUAL_SOURCE:
        lines += _section("WHAT TO DO")
        lines.append("  Start qualifying an alternative. Dual sourcing reduces the risk")
        lines.append("  without ending the relationship, and it takes months to put in")
        lines.append("  place, so the clock starts now.")
        lines.append("")

    return "\n".join(lines)


def render_book_report(
    decisions: list[SupplierDecision],
    risks: list[SupplierRisk] | None = None,
    forecasts: list[LeadTimeForecast] | None = None,
    anomalies: list[Anomaly] | None = None,
    top_n: int = 10,
) -> str:
    """The report for the whole book, most urgent first."""
    risks = risks or []
    forecasts = forecasts or []
    anomalies = anomalies or []

    lines = _header(
        "SUPPLIER RISK BOOK",
        f"{len(decisions)} suppliers scored",
    )

    # --- the counts ------------------------------------------------
    lines += _section("WHAT THE BOOK SAYS")
    counts: dict[str, int] = {}
    for decision in decisions:
        counts[decision.decision.label] = counts.get(decision.decision.label, 0) + 1
    for label, count in sorted(counts.items(), key=lambda item: -item[1]):
        lines.append(f"  {label:<28} {count:>4}")
    lines.append("")

    total_exposure = sum(d.exposure for d in decisions)
    lines.append(f"  Total exposure              {total_exposure:>12,.0f}")
    lines.append("")

    # --- the ones that need attention --------------------------------
    needs_action = [
        d
        for d in decisions
        if d.decision is not Decision.CONTINUE and d.decision is not Decision.WATCH
    ]
    needs_action.sort(key=lambda d: -d.exposure)

    lines += _section("THE ONES THAT NEED ATTENTION")
    if not needs_action:
        lines.append("  Nothing. Every supplier is performing.")
    else:
        lines.append(f"  {'SUPPLIER':<28} {'DECISION':<13} {'RISK':>7} {'EXPOSURE':>13}")
        for decision in needs_action[:top_n]:
            lines.append(
                f"  {decision.supplier_name[:27]:<28} "
                f"{decision.decision.label:<13} "
                f"{decision.risk_probability:>6.0%} "
                f"{decision.exposure:>13,.0f}"
            )
    lines.append("")

    # --- the reasons for the top one ---------------------------------
    if needs_action:
        top = needs_action[0]
        lines += _section(f"WHY {top.supplier_name.upper()} IS FIRST")
        for reason in top.reasons:
            lines.append(f"  {reason}")
        lines.append("")

    return "\n".join(lines)


def render_health_report(
    drift: DriftReport,
    metrics: dict | None = None,
    calibration: list[tuple[float, float, int]] | None = None,
) -> str:
    """The model owner's report."""
    lines = _header(
        "MODEL HEALTH",
        f"as of {drift.as_of.isoformat()} -- {drift.status.upper()}",
    )

    lines += _section("THE VERDICT")
    lines.append(f"  Status                      {drift.status.upper()}")
    if drift.status == "stable":
        lines.append("  The population has not moved. The model can be trusted.")
    elif drift.status == "watch":
        lines.append("  The population has moved enough to watch. Check the worst feature")
        lines.append("  before the next scoring run.")
    else:
        lines.append("  The population has moved materially. The model should not be")
        lines.append("  trusted without refitting.")
    lines.append("")

    if metrics:
        lines += _section("HOW THE MODEL DID")
        lines.append(f"  ROC AUC                     {metrics.get('roc_auc', float('nan')):.4f}")
        lines.append(
            f"  Average precision           {metrics.get('average_precision', float('nan')):.4f}"
        )
        lines.append(
            f"  Brier score                 {metrics.get('brier_score', float('nan')):.4f}"
        )
        lines.append(
            f"  Calibration gap             {metrics.get('calibration_gap', float('nan')):.4f}"
        )
        lines.append(f"  Suppliers in test set       {metrics.get('n_test', 0)}")
        lines.append("")

    lines += _section("THE DRIFT")
    lines.append(f"  Worst feature               {drift.worst_feature}")
    lines.append(f"  Worst PSI                   {drift.worst_psi:.4f}")
    if not np_isnan(drift.prediction_psi):
        lines.append(f"  Prediction PSI              {drift.prediction_psi:.4f}")
    lines.append("")
    for item in drift.detail[:8]:
        lines.append(f"  {item}")
    lines.append("")

    if calibration:
        lines += _section("CALIBRATION")
        lines.append("  Predicted   Actual    Suppliers")
        for predicted, actual, count in calibration:
            lines.append(f"  {predicted:>8.2f}   {actual:>6.2f}   {count:>8}")
        lines.append("")

    return "\n".join(lines)


def np_isnan(value: float) -> bool:
    """Whether a float is NaN, without importing numpy at the top."""
    try:
        return value != value
    except TypeError:
        return True
