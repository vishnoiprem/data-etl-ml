"""Tests for the decision layer.

A score is not a decision. The model says "this supplier is 70% likely
to disrupt"; somebody still has to decide what to do about it, and
that decision is a business policy rather than a model output.

The tests here check the parts of the policy that matter:

- A high score on a low-value supplier is not worth a sourcing
  project. Exposure is what makes a risk worth money.
- A sole-source supplier cannot simply be replaced. There is nothing
  to replace them with, and a policy that says otherwise is a policy
  nobody can execute.
- Every decision carries its reasons. A decision nobody can explain
  is a decision nobody will carry out.
"""

from __future__ import annotations

from datetime import date

from supplier_ai.decision import (
    Decision,
    DecisionPolicy,
    build_decisions,
    compute_exposure,
    decide,
    decision_summary,
)
from supplier_ai.model import (
    ContractType,
    RiskBand,
    Supplier,
    SupplierCategory,
    SupplierRisk,
    SupplierStatus,
)


def make_supplier(
    supplier_id: str = "SUP-0001",
    annual_spend: float = 500_000.0,
    sole_source: bool = False,
    category: SupplierCategory = SupplierCategory.RAW_MATERIALS,
) -> Supplier:
    return Supplier(
        supplier_id=supplier_id,
        name=f"Supplier {supplier_id}",
        category=category,
        contract_type=ContractType.ANNUAL,
        status=SupplierStatus.ACTIVE,
        country="DE",
        annual_spend=annual_spend,
        contract_start=date(2024, 1, 1),
        contract_end=date(2027, 12, 31),
        payment_terms_days=30,
        annual_order_volume=40.0,
        sole_source=sole_source,
    )


def make_risk(
    supplier_id: str = "SUP-0001",
    probability: float = 0.7,
    band: RiskBand = RiskBand.CRITICAL,
    evidence: tuple[str, ...] = ("recent deliveries have been disrupted (45%)",),
) -> SupplierRisk:
    return SupplierRisk(
        supplier_id=supplier_id,
        supplier_name=f"Supplier {supplier_id}",
        as_of=date(2026, 9, 30),
        probability=probability,
        band=band,
        horizon_days=90,
        evidence=evidence,
        feature_values={},
    )


class TestExposure:
    def test_exposure_grows_with_probability(self):
        supplier = make_supplier()
        low = compute_exposure(supplier, 0.1)
        high = compute_exposure(supplier, 0.9)
        assert high > low

    def test_exposure_grows_with_spend(self):
        small = compute_exposure(make_supplier(annual_spend=10_000.0), 0.5)
        large = compute_exposure(make_supplier(annual_spend=1_000_000.0), 0.5)
        assert large > small

    def test_exposure_is_zero_for_no_risk(self):
        assert compute_exposure(make_supplier(), 0.0) == 0.0

    def test_a_sole_source_supplier_carries_more_exposure(self):
        """The same risk is worth more when there is nowhere to go."""
        normal = compute_exposure(make_supplier(sole_source=False), 0.6)
        sole = compute_exposure(make_supplier(sole_source=True), 0.6)
        assert sole > normal

    def test_anomalies_add_to_the_exposure(self):
        supplier = make_supplier()
        clean = compute_exposure(supplier, 0.6, anomaly_count=0)
        messy = compute_exposure(supplier, 0.6, anomaly_count=3)
        assert messy > clean

    def test_the_exposure_is_not_infinite(self):
        """The anomaly multiplier is capped, or one bad supplier
        swamps the whole book."""
        exposure = compute_exposure(make_supplier(), 1.0, anomaly_count=100)
        assert exposure < 1e9


class TestDecide:
    def test_a_low_risk_supplier_is_left_alone(self):
        supplier = make_supplier()
        risk = make_risk(probability=0.05, band=RiskBand.HEALTHY)
        decision, reasons, _ = decide(risk, supplier)
        assert decision in (Decision.CONTINUE, Decision.WATCH)

    def test_a_moderate_risk_supplier_is_engaged(self):
        supplier = make_supplier()
        risk = make_risk(probability=0.5, band=RiskBand.ELEVATED)
        decision, reasons, _ = decide(risk, supplier)
        assert decision in (Decision.ENGAGE, Decision.DUAL_SOURCE, Decision.ESCALATE)
        assert reasons

    def test_a_very_high_risk_supplier_is_escalated(self):
        supplier = make_supplier()
        risk = make_risk(probability=0.95, band=RiskBand.CRITICAL)
        decision, reasons, _ = decide(risk, supplier)
        assert decision in (
            Decision.REPLACE,
            Decision.DUAL_SOURCE,
            Decision.ESCALATE,
        )

    def test_a_sole_source_supplier_is_not_simply_replaced(self):
        """There is nowhere to replace them with.

        A policy that says "replace" for a sole-source supplier is a
        policy that produces a decision nobody can execute, and the
        cost of that is worse than the cost of the disruption.
        """
        supplier = make_supplier(sole_source=True, annual_spend=900_000.0)
        risk = make_risk(probability=0.95)
        decision, reasons, _ = decide(risk, supplier)
        assert decision != Decision.REPLACE

    def test_a_non_sole_source_supplier_can_be_replaced(self):
        supplier = make_supplier(sole_source=False, annual_spend=900_000.0)
        risk = make_risk(probability=0.95)
        decision, _, _ = decide(risk, supplier)
        assert decision in (
            Decision.REPLACE,
            Decision.DUAL_SOURCE,
            Decision.ESCALATE,
        )

    def test_every_decision_carries_its_reasons(self):
        supplier = make_supplier()
        for probability in (0.05, 0.3, 0.5, 0.7, 0.95):
            risk = make_risk(probability=probability)
            decision, reasons, _ = decide(risk, supplier)
            assert reasons, f"a {probability:.0%} risk produced no reasons"

    def test_the_sole_source_dependency_is_spelled_out(self):
        supplier = make_supplier(sole_source=True, annual_spend=900_000.0)
        risk = make_risk(probability=0.9)
        _, reasons, _ = decide(risk, supplier)
        assert any("sole source" in reason.lower() for reason in reasons)

    def test_the_exposure_is_returned(self):
        supplier = make_supplier()
        risk = make_risk(probability=0.6)
        _, _, exposure = decide(risk, supplier)
        assert exposure > 0

    def test_the_policy_can_be_stricter(self):
        """A buyer who wants to be more cautious has to be able to
        say so, without editing the code."""
        lenient = DecisionPolicy(engage_probability=0.80, escalate_probability=0.90)
        strict = DecisionPolicy(engage_probability=0.10, escalate_probability=0.20)
        supplier = make_supplier()
        risk = make_risk(probability=0.3)

        lenient_decision, _, _ = decide(risk, supplier, policy=lenient)
        strict_decision, _, _ = decide(risk, supplier, policy=strict)

        assert strict_decision != lenient_decision
        assert strict_decision != Decision.CONTINUE


class TestBuildDecisions:
    def test_it_decides_every_supplier(self, book):
        risks = [
            make_risk(
                supplier_id=supplier.supplier_id,
                probability=0.5,
                band=RiskBand.ELEVATED,
            )
            for supplier in book.suppliers
        ]
        decisions = build_decisions(risks, book.suppliers)
        assert len(decisions) == len(book.suppliers)

    def test_every_decision_names_its_supplier(self, book):
        risks = [
            make_risk(supplier_id=supplier.supplier_id, probability=0.5)
            for supplier in book.suppliers
        ]
        decisions = build_decisions(risks, book.suppliers)
        for decision in decisions:
            assert decision.supplier_id
            assert decision.decision in set(Decision)

    def test_the_summary_counts_the_decisions(self, book):
        risks = [
            make_risk(supplier_id=supplier.supplier_id, probability=0.5)
            for supplier in book.suppliers
        ]
        decisions = build_decisions(risks, book.suppliers)
        summary = decision_summary(decisions)

        assert len(summary) == len(decisions)
        assert summary["supplier_id"].is_unique


class TestPolicy:
    def test_the_default_policy_is_ordered(self):
        """The thresholds have to increase, or the policy contradicts
        itself."""
        policy = DecisionPolicy()
        assert policy.engage_probability < policy.escalate_probability <= policy.replace_probability

    def test_the_terminal_threshold_is_not_below_the_engage_threshold(self):
        policy = DecisionPolicy()
        assert policy.terminal_decision_probability >= policy.engage_probability
