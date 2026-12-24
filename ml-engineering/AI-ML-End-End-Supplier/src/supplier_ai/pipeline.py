"""The pipeline: everything, in order, in one call.

This is the module that turns six separate pieces of machinery into
one answer to the question a buyer actually asked.

The order matters, and it is not arbitrary:

1. **Generate or load the book.** Without data there is nothing to
   say.
2. **Build the features.** Every feature is computed from history
   before the as-of date, so nothing from the future leaks in.
3. **Train the risk model.** Calibrated, evaluated on suppliers it
   has never seen.
4. **Score every supplier.** With the evidence attached.
5. **Forecast lead times.** So the buyer knows what date to plan
   around.
6. **Detect anomalies.** So the buyer knows what has gone wrong
   lately, as opposed to what might go wrong.
7. **Match the documents.** So the buyer knows what money is in
   dispute.
8. **Decide.** Risk, forecast, anomalies and exposure into one
   recommendation per supplier.
9. **Check the model's health.** Whether any of the above should be
   believed.

The pipeline is the thing that gets tested, so that the ordering
above is a fact about the code rather than a diagram.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from .decision import build_decisions, decision_summary
from .drift import build_drift_report
from .features import build_supplier_features
from .forecast import AnomalyDetector, LeadTimeForecaster
from .generate import GeneratorConfig, SupplierBook, generate_book
from .model import (
    Anomaly,
    Decision,
    DriftReport,
    LeadTimeForecast,
    SupplierDecision,
    SupplierRisk,
)
from .risk_model import RiskModelMetrics, SupplierRiskModel
from .text_extraction import discrepancy_summary, match_book


@dataclass
class PipelineResult:
    """Everything the pipeline produced."""

    book: SupplierBook
    features: pd.DataFrame
    model: SupplierRiskModel
    metrics: RiskModelMetrics
    risks: list[SupplierRisk]
    forecasts: list[LeadTimeForecast]
    anomalies: list[Anomaly]
    decisions: list[SupplierDecision]
    drift: DriftReport | None = None
    matches: list = field(default_factory=list)

    @property
    def decision_frame(self) -> pd.DataFrame:
        return decision_summary(self.decisions)

    @property
    def discrepancy_frame(self) -> pd.DataFrame:
        return discrepancy_summary(self.matches)

    def needs_attention(self) -> list[SupplierDecision]:
        """The suppliers that need somebody to do something."""
        return [d for d in self.decisions if d.decision not in (Decision.CONTINUE, Decision.WATCH)]

    def by_decision(self, decision: Decision) -> list[SupplierDecision]:
        """The suppliers with a given decision."""
        return [d for d in self.decisions if d.decision is decision]


def run_pipeline(
    config: GeneratorConfig | None = None,
    book: SupplierBook | None = None,
    test_size: float = 0.40,
    random_state: int = 42,
) -> PipelineResult:
    """Run the whole thing and return everything it produced."""
    config = config or GeneratorConfig()
    book = book or generate_book(config)

    as_of = pd.Timestamp(config.as_of)
    labels = book.build_labels()

    # 1. Features.
    features = build_supplier_features(
        book.deliveries_df, book.suppliers_df, book.purchase_orders_df, as_of
    )

    # 2. Train the risk model.
    model = SupplierRiskModel(horizon_days=config.horizon_days)
    metrics = model.fit(
        book.deliveries_df,
        book.suppliers_df,
        book.purchase_orders_df,
        labels,
        as_of,
        test_size=test_size,
        random_state=random_state,
    )

    # 3. Score every supplier.
    risks = model.score_suppliers(
        book.deliveries_df,
        book.suppliers_df,
        book.purchase_orders_df,
        as_of,
        book.suppliers,
    )

    # 4. Forecast lead times.
    forecaster = LeadTimeForecaster(horizon_days=config.horizon_days).fit(
        book.deliveries_df, book.suppliers_df, as_of, book.purchase_orders_df
    )
    forecast_frame = forecaster.forecast_frame(book.suppliers_df, as_of)
    forecasts = [
        LeadTimeForecast(
            supplier_id=row["supplier_id"],
            forecast_date=row["forecast_date"],
            p50=row["p50"],
            p10=row["p10"],
            p90=row["p90"],
            model_version=forecaster.model_version,
        )
        for row in forecast_frame.to_dict("records")
    ]

    # 5. Detect anomalies.
    detector = AnomalyDetector().fit(book.deliveries_df)
    anomalies = detector.detect(book.deliveries_df, as_of)

    # 6. Match the documents.
    matches = match_book(book.purchase_orders, book.deliveries, book.invoices)

    # 7. Decide.
    decisions = build_decisions(risks, book.suppliers, forecasts, anomalies)

    return PipelineResult(
        book=book,
        features=features,
        model=model,
        metrics=metrics,
        risks=risks,
        forecasts=forecasts,
        anomalies=anomalies,
        decisions=decisions,
        matches=matches,
    )


def run_drift_check(
    result: PipelineResult,
    scenario: str = "stable",
    severity: float = 1.0,
) -> DriftReport:
    """Check the model against a shifted population.

    The `stable` scenario is the honest one: it asks whether the
    model still fits the book it was built on. The others are the
    failures, and they exist so that the check can be tested against
    something that has actually moved.
    """
    from .drift import simulate_drift

    reference = result.features
    current = simulate_drift(reference, scenario, severity=severity)

    reference_probabilities = result.model.predict(reference)
    current_probabilities = result.model.predict(current)

    return build_drift_report(
        reference,
        current,
        reference_probabilities=reference_probabilities,
        current_probabilities=current_probabilities,
        as_of=pd.Timestamp(result.book.config.as_of),
    )


def summarise(result: PipelineResult) -> str:
    """A one-screen summary of the whole run."""
    frame = result.decision_frame
    counts = frame["decision_label"].value_counts() if not frame.empty else {}

    lines = [
        "=" * 78,
        "  SUPPLIER AI PIPELINE -- SUMMARY",
        f"  {result.book.config.as_of.isoformat()}  "
        f"{len(result.book.suppliers)} suppliers, "
        f"{len(result.book.deliveries)} deliveries",
        "=" * 78,
        "",
        "  MODEL",
        f"    ROC AUC                   {result.metrics.roc_auc:.4f}",
        f"    Average precision         {result.metrics.average_precision:.4f}",
        f"    Brier score               {result.metrics.brier_score:.4f}",
        f"    Calibration gap           {result.metrics.calibration_gap:.4f}",
        "",
        "  DECISIONS",
    ]
    for label, count in counts.items():
        lines.append(f"    {label:<26} {count:>5}")
    lines.append("")
    lines.append(f"  NEEDS ATTENTION            {len(result.needs_attention())} suppliers")
    lines.append(
        f"  MONEY IN DISPUTE           ${result.discrepancy_frame['difference'].sum():,.0f}"
        if not result.discrepancy_frame.empty
        else "  MONEY IN DISPUTE           $0"
    )
    lines.append(
        f"  ANOMALIES FLAGGED          {len(result.anomalies)} "
        f"({sum(1 for a in result.anomalies if a.is_critical)} critical)"
    )
    lines.append("")
    return "\n".join(lines)
