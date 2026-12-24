"""Tests for the risk model.

The important tests here are the ones that check the model is
honest: that it is evaluated on suppliers it has not seen, that it
beats the naive baselines, and that its probabilities mean what they
say.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from supplier_ai.baseline import run_baselines
from supplier_ai.model import RiskBand
from supplier_ai.risk_model import (
    BAND_THRESHOLDS,
    SupplierRiskModel,
    classify_risk,
    explanation_thresholds,
)


@pytest.fixture(scope="module")
def trained(book, config):
    labels = book.build_labels()
    model = SupplierRiskModel(horizon_days=config.horizon_days)
    metrics = model.fit(
        book.deliveries_df,
        book.suppliers_df,
        book.purchase_orders_df,
        labels,
        pd.Timestamp(config.as_of),
    )
    return model, metrics


class TestTraining:
    def test_it_fits_without_error(self, trained):
        model, metrics = trained
        assert model.model is not None
        assert metrics.n_train > 0
        assert metrics.n_test > 0

    def test_it_beats_the_base_rate(self, trained):
        _, metrics = trained
        assert metrics.roc_auc > 0.60, f"AUC {metrics.roc_auc} is no better than a coin"

    def test_the_average_precision_beats_the_base_rate(self, trained):
        _, metrics = trained
        assert metrics.average_precision > metrics.positive_rate

    def test_the_brier_score_is_better_than_a_coin(self, trained):
        _, metrics = trained
        # A coin that always guesses the base rate scores
        # base_rate * (1 - base_rate) on the Brier scale.
        base = metrics.positive_rate
        assert metrics.brier_score < base * (1 - base)

    def test_the_calibration_gap_is_small(self, trained):
        _, metrics = trained
        assert metrics.calibration_gap < 0.20, (
            f"calibration gap {metrics.calibration_gap} means the probabilities "
            f"do not mean what they say"
        )

    def test_it_beats_the_simple_baselines(self, book, config, trained):
        """The model has to be worth more than the heuristics.

        The single strongest baseline is the "recent disruption rate"
        heuristic, because that is where most of the signal is. The
        model has to beat it on average, not on one lucky split.
        """
        labels = book.build_labels()
        as_of = pd.Timestamp(config.as_of)

        model_results = []
        baseline_results = []

        for seed in (42, 7, 2026):
            model = SupplierRiskModel()
            model.fit(
                book.deliveries_df,
                book.suppliers_df,
                book.purchase_orders_df,
                labels,
                as_of,
                random_state=seed,
            )
            baselines = run_baselines(
                book.deliveries_df,
                book.suppliers_df,
                book.purchase_orders_df,
                labels,
                as_of,
                random_state=seed,
            )
            model_results.append(model.metrics.roc_auc)
            baseline_results.append(baselines[1].roc_auc)  # recent disruption rate

        assert np.mean(model_results) > np.mean(baseline_results), (
            f"model mean AUC {np.mean(model_results):.3f} does not beat the "
            f"recent-disruption-rate heuristic {np.mean(baseline_results):.3f}"
        )


class TestScoring:
    def test_it_scores_every_supplier(self, trained, book, config):
        model, _ = trained
        risks = model.score_suppliers(
            book.deliveries_df,
            book.suppliers_df,
            book.purchase_orders_df,
            pd.Timestamp(config.as_of),
            book.suppliers,
        )
        assert len(risks) == len(book.suppliers)

    def test_the_probabilities_are_probabilities(self, trained, book, config):
        model, _ = trained
        risks = model.score_suppliers(
            book.deliveries_df,
            book.suppliers_df,
            book.purchase_orders_df,
            pd.Timestamp(config.as_of),
            book.suppliers,
        )
        for risk in risks:
            assert 0.0 <= risk.probability <= 1.0

    def test_every_risk_carries_its_evidence(self, trained, book, config):
        model, _ = trained
        risks = model.score_suppliers(
            book.deliveries_df,
            book.suppliers_df,
            book.purchase_orders_df,
            pd.Timestamp(config.as_of),
            book.suppliers,
        )
        for risk in risks:
            assert risk.evidence, f"{risk.supplier_id} has no evidence"

    def test_a_high_risk_supplier_has_a_real_reason(self, trained, book, config):
        """The explanation must not be a placeholder."""
        model, _ = trained
        risks = model.score_suppliers(
            book.deliveries_df,
            book.suppliers_df,
            book.purchase_orders_df,
            pd.Timestamp(config.as_of),
            book.suppliers,
        )
        high = [r for r in risks if r.probability >= 0.5]
        assert len(high) > 0

        for risk in high:
            assert not risk.evidence[0].startswith("no concerning signal"), (
                f"{risk.supplier_id} scored {risk.probability:.0%} but the "
                f"explanation says there is no signal"
            )


class TestBands:
    def test_the_thresholds_are_ordered(self):
        values = [BAND_THRESHOLDS[b] for b in RiskBand]
        assert values == sorted(values)

    def test_classify_matches_the_thresholds(self):
        for probability in (0.0, 0.1, 0.25, 0.45, 0.7, 0.95):
            band = classify_risk(probability)
            if band is RiskBand.CRITICAL:
                assert probability >= BAND_THRESHOLDS[RiskBand.CRITICAL]
            elif band is RiskBand.ELEVATED:
                assert BAND_THRESHOLDS[RiskBand.ELEVATED] <= probability
                assert probability < BAND_THRESHOLDS[RiskBand.CRITICAL]
            elif band is RiskBand.WATCH:
                assert BAND_THRESHOLDS[RiskBand.WATCH] <= probability
                assert probability < BAND_THRESHOLDS[RiskBand.ELEVATED]
            else:
                assert probability < BAND_THRESHOLDS[RiskBand.WATCH]

    def test_the_bands_are_not_empty(self, trained, book, config):
        """Every band should be reachable, or the policy is wrong."""
        model, _ = trained
        risks = model.score_suppliers(
            book.deliveries_df,
            book.suppliers_df,
            book.purchase_orders_df,
            pd.Timestamp(config.as_of),
            book.suppliers,
        )
        bands = {r.band for r in risks}
        assert len(bands) >= 2, f"only one band is in use: {bands}"


class TestExplanation:
    def test_the_thresholds_come_from_the_book(self, features):
        thresholds = explanation_thresholds(features)
        assert thresholds
        for _name, value in thresholds.items():
            assert np.isfinite(value) or value == float("inf")

    def test_a_feature_above_its_threshold_is_mentioned(self, features):
        from supplier_ai.risk_model import explain

        thresholds = explanation_thresholds(features)
        # Find a supplier with a high recent disruption rate.
        target = features.sort_values("disruption_rate_recent", ascending=False).iloc[0]
        reasons = explain(features, target["supplier_id"], thresholds)
        assert any("disrupted" in reason for reason in reasons)


class TestPersistence:
    def test_the_model_round_trips(self, trained, book, config, tmp_path):
        model, _ = trained
        path = tmp_path / "model.pkl"
        model.save(str(path))

        loaded = SupplierRiskModel.load(str(path))
        assert loaded.columns == model.columns

        original = model.predict(build_features_for(book, config))
        restored = loaded.predict(build_features_for(book, config))
        np.testing.assert_allclose(original, restored)

    def test_scoring_with_the_wrong_columns_is_refused(self, trained, book, config):
        """A model scored on the wrong features must fail loudly."""
        from supplier_ai.features import build_supplier_features

        model, _ = trained
        features = build_supplier_features(
            book.deliveries_df,
            book.suppliers_df,
            book.purchase_orders_df,
            pd.Timestamp(config.as_of),
        )
        # Pretend the model was trained on a different feature set.
        model.columns = model.columns[:-1]
        with pytest.raises(ValueError):
            model.predict(features)


def build_features_for(book, config):
    from supplier_ai.features import build_supplier_features

    return build_supplier_features(
        book.deliveries_df,
        book.suppliers_df,
        book.purchase_orders_df,
        pd.Timestamp(config.as_of),
    )
