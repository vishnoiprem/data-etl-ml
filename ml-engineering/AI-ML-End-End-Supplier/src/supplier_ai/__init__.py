"""End-to-end supplier risk, forecasting and document intelligence.

A buying business has a supplier book and a set of standing
questions about it:

- **Which suppliers are about to let us down?** The risk model.
- **When will the next order actually arrive?** The forecaster.
- **What has gone wrong lately, and what does it cost?** The anomaly
  detector and the three-way match.
- **What should we do about it?** The decision layer.
- **Can we still trust the answers?** The drift monitor.

This package answers all five, from one synthetic supplier book that
the project generates itself, so that the whole thing runs end to end
without a network connection or a data licence.

The entry point is `run_pipeline`, which does all of it and returns
everything it produced.

    >>> from supplier_ai import run_pipeline
    >>> result = run_pipeline()
    >>> result.decision_frame.head(3)

The pieces can also be used on their own:

    >>> from supplier_ai import generate_book, SupplierRiskModel
    >>> book = generate_book()
    >>> model = SupplierRiskModel()
"""

from .baseline import BaselineResult, compare, run_baselines
from .decision import (
    DecisionPolicy,
    build_decisions,
    compute_exposure,
    decide,
    decision_summary,
)
from .drift import (
    PSI_BREACH,
    PSI_STABLE,
    build_drift_report,
    categorical_psi,
    drift_scenarios,
    feature_psi,
    population_stability_index,
    prediction_psi,
    simulate_drift,
)
from .features import build_supplier_features, category_map, feature_matrix
from .forecast import AnomalyDetector, ForecastMetrics, LeadTimeForecaster
from .generate import (
    ARCHETYPES,
    GeneratorConfig,
    SupplierBook,
    generate_book,
    load_book,
    save_book,
)
from .model import (
    Anomaly,
    ContractType,
    Decision,
    Delivery,
    DriftReport,
    ExtractedField,
    Invoice,
    LeadTimeForecast,
    MatchDiscrepancy,
    MatchResult,
    ParsedDocument,
    PurchaseOrder,
    RiskBand,
    Supplier,
    SupplierCategory,
    SupplierDecision,
    SupplierRisk,
    SupplierStatus,
)
from .pipeline import PipelineResult, run_drift_check, run_pipeline, summarise
from .report import render_book_report, render_health_report, render_supplier_report
from .risk_model import (
    BAND_THRESHOLDS,
    MODEL_VERSION,
    RiskModelMetrics,
    SupplierRiskModel,
    classify_risk,
)
from .text_extraction import (
    DocumentParser,
    ExtractionResult,
    ModelDocumentParser,
    discrepancy_summary,
    match_book,
    match_three_way,
    parse_with_model,
    render_contract,
    render_delivery_note,
    render_invoice,
)

__version__ = "1.0.0"

__all__ = [
    # pipeline
    "run_pipeline",
    "run_drift_check",
    "summarise",
    "PipelineResult",
    # data
    "generate_book",
    "load_book",
    "save_book",
    "GeneratorConfig",
    "SupplierBook",
    "ARCHETYPES",
    # model
    "SupplierRiskModel",
    "RiskModelMetrics",
    "classify_risk",
    "MODEL_VERSION",
    "BAND_THRESHOLDS",
    # features
    "build_supplier_features",
    "feature_matrix",
    "category_map",
    # forecasting
    "LeadTimeForecaster",
    "AnomalyDetector",
    "ForecastMetrics",
    # baselines
    "run_baselines",
    "compare",
    "BaselineResult",
    # documents
    "DocumentParser",
    "ModelDocumentParser",
    "ExtractionResult",
    "parse_with_model",
    "match_book",
    "match_three_way",
    "discrepancy_summary",
    "render_invoice",
    "render_delivery_note",
    "render_contract",
    # decisions
    "build_decisions",
    "decide",
    "compute_exposure",
    "decision_summary",
    "DecisionPolicy",
    # drift
    "build_drift_report",
    "population_stability_index",
    "feature_psi",
    "categorical_psi",
    "prediction_psi",
    "simulate_drift",
    "drift_scenarios",
    "PSI_STABLE",
    "PSI_BREACH",
    # reports
    "render_supplier_report",
    "render_book_report",
    "render_health_report",
    # domain
    "Supplier",
    "PurchaseOrder",
    "Delivery",
    "Invoice",
    "SupplierCategory",
    "ContractType",
    "SupplierStatus",
    "RiskBand",
    "Decision",
    "SupplierRisk",
    "SupplierDecision",
    "LeadTimeForecast",
    "Anomaly",
    "DriftReport",
    "ParsedDocument",
    "ExtractedField",
    "MatchResult",
    "MatchDiscrepancy",
]
