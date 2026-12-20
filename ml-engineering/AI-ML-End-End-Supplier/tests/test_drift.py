"""Tests for the drift monitoring.

Drift monitoring is the part of an ML project that fails silently.
A model that has stopped working does not raise an exception; it
keeps returning numbers. The only way to know is to measure the
distance between the data the model was built on and the data it is
now being asked about, and to look at that distance every day.

So the tests here check three things:

- PSI says zero when nothing has changed, and says something big when
  something has.
- The scenarios the project ships actually produce the drift they
  claim to produce.
- The report says "breached" when it should, and does not cry wolf.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from supplier_ai.drift import (
    PSI_BREACH,
    build_drift_report,
    calibration_curve,
    categorical_psi,
    drift_scenarios,
    expected_calibration_error,
    feature_psi,
    population_stability_index,
    prediction_psi,
    simulate_drift,
)


class TestPopulationStabilityIndex:
    def test_identical_distributions_are_stable(self):
        rng = np.random.default_rng(42)
        sample = rng.normal(0, 1, 5000)

        psi = population_stability_index(sample, sample)

        assert psi < 0.01, f"PSI {psi} for an identical sample is not stable"

    def test_a_shifted_distribution_is_detected(self):
        rng = np.random.default_rng(42)
        reference = rng.normal(0, 1, 5000)
        current = rng.normal(2.5, 1, 5000)

        psi = population_stability_index(reference, current)

        assert psi > PSI_BREACH, f"PSI {psi} did not catch a shift of 2.5 sigma"

    def test_a_scaled_distribution_is_detected(self):
        rng = np.random.default_rng(42)
        reference = rng.normal(0, 1, 5000)
        current = rng.normal(0, 3, 5000)

        psi = population_stability_index(reference, current)

        assert psi > PSI_BREACH

    def test_the_psi_is_not_negative(self):
        rng = np.random.default_rng(42)
        psi = population_stability_index(rng.normal(0, 1, 500), rng.normal(0, 1, 500))
        assert psi >= 0

    def test_the_psi_is_finite(self):
        rng = np.random.default_rng(42)
        psi = population_stability_index(rng.normal(0, 1, 500), rng.normal(0, 1, 500))
        assert np.isfinite(psi)

    def test_an_empty_actual_is_handled(self):
        """A week with no data is not a catastrophe, and it must not
        divide by zero."""
        rng = np.random.default_rng(42)
        psi = population_stability_index(rng.normal(0, 1, 100), np.array([]))
        assert np.isfinite(psi)

    def test_a_constant_column_does_not_explode(self):
        """A feature where every supplier has the same value has no
        spread, and the PSI must not be a division by zero wearing
        a hat."""
        reference = np.full(500, 3.0)
        current = np.full(500, 3.0)
        psi = population_stability_index(reference, current)
        assert np.isfinite(psi)
        assert psi < 0.01


class TestCategoricalPsi:
    def test_the_same_shares_are_stable(self):
        reference = pd.Series(["a"] * 70 + ["b"] * 30)
        psi = categorical_psi(reference, reference)
        assert psi < 0.01

    def test_a_new_category_is_caught(self):
        """A category that never appeared before is invisible to a
        numeric PSI, and it is exactly the thing that matters."""
        reference = pd.Series(["a"] * 90 + ["b"] * 10)
        current = pd.Series(["a"] * 50 + ["b"] * 10 + ["c"] * 40)
        psi = categorical_psi(reference, current)
        assert psi > PSI_BREACH

    def test_a_moved_share_is_caught(self):
        reference = pd.Series(["a"] * 90 + ["b"] * 10)
        current = pd.Series(["a"] * 40 + ["b"] * 60)
        psi = categorical_psi(reference, current)
        assert psi > PSI_BREACH


class TestFeaturePsi:
    def test_it_reports_per_feature(self, features):
        current = features.copy()
        psi = feature_psi(features, current)

        assert psi
        for value in psi.values():
            assert np.isfinite(value)
            assert value >= 0

    def test_it_finds_the_feature_that_moved(self, features):
        current = simulate_drift(features, "supplier_deterioration")
        psi = feature_psi(features, current)

        assert max(psi.values()) > PSI_BREACH
        worst = max(psi, key=psi.get)
        assert worst in psi


class TestPredictionPsi:
    def test_identical_predictions_are_stable(self):
        rng = np.random.default_rng(42)
        probabilities = rng.random(2000)
        assert prediction_psi(probabilities, probabilities) < 0.01

    def test_a_moved_prediction_distribution_is_caught(self):
        rng = np.random.default_rng(42)
        reference = rng.random(2000)
        current = np.clip(rng.normal(0.6, 0.2, 2000), 0, 1)

        psi = prediction_psi(reference, current)

        assert psi > PSI_BREACH


class TestScenarios:
    """The scenarios are what the project uses to prove the detector
    works. If they stop producing the drift they claim to, the
    detector's green light means nothing."""

    def test_there_are_scenarios_to_run(self):
        scenarios = drift_scenarios()
        assert scenarios
        for scenario in scenarios:
            assert scenario.name
            assert scenario.description

    def test_the_stable_scenario_changes_nothing(self, features):
        drifted = simulate_drift(features, "stable")
        psi = feature_psi(features, drifted)
        assert max(psi.values()) < PSI_BREACH

    def test_the_deterioration_scenario_moves_something(self, features):
        drifted = simulate_drift(features, "supplier_deterioration")
        psi = feature_psi(features, drifted)
        assert max(psi.values()) > PSI_BREACH

    def test_the_spend_concentration_scenario_moves_something(self, features):
        drifted = simulate_drift(features, "spend_concentration")
        psi = feature_psi(features, drifted)
        assert max(psi.values()) > PSI_BREACH

    def test_the_new_category_scenario_moves_something(self, features):
        drifted = simulate_drift(features, "new_category")
        psi = feature_psi(features, drifted)
        assert max(psi.values()) > PSI_BREACH

    def test_the_scenarios_keep_the_shape(self, features):
        for scenario in drift_scenarios():
            drifted = simulate_drift(features, scenario.name)
            assert len(drifted) == len(features)
            assert set(drifted["supplier_id"]) == set(features["supplier_id"])


class TestDriftReport:
    def test_a_stable_book_is_not_breached(self, features):
        report = build_drift_report(features, features.copy())

        assert report.status == "stable"
        assert not report.is_breached
        assert report.worst_psi < PSI_BREACH

    def test_a_drifted_book_is_breached(self, features):
        drifted = simulate_drift(features, "supplier_deterioration")
        report = build_drift_report(features, drifted)

        assert report.is_breached
        assert report.status != "stable"

    def test_the_report_names_the_worst_feature(self, features):
        drifted = simulate_drift(features, "supplier_deterioration")
        report = build_drift_report(features, drifted)

        assert report.worst_feature in report.feature_psi
        assert report.feature_psi[report.worst_feature] == report.worst_psi

    def test_the_report_carries_a_detail_line(self, features):
        drifted = simulate_drift(features, "supplier_deterioration")
        report = build_drift_report(features, drifted)
        assert report.detail

    def test_the_report_survives_a_row(self):
        report = build_drift_report(
            pd.DataFrame({"x": [1.0, 2.0, 3.0]}), pd.DataFrame({"x": [1.0, 2.0, 3.0]})
        )
        assert report.status == "stable"


class TestCalibration:
    def test_a_perfect_calibration_has_no_error(self):
        """If the model says 20%, and 20% of those are disrupted, the
        calibration is perfect."""
        rng = np.random.default_rng(42)
        probabilities = rng.random(20000)
        y_true = (rng.random(20000) < probabilities).astype(int)

        ece = expected_calibration_error(y_true, probabilities)

        assert ece < 0.03

    def test_a_confident_wrong_model_has_a_large_error(self):
        """A model that says 90% and is right 10% of the time is
        badly calibrated, and it has to be caught."""
        probabilities = np.full(2000, 0.9)
        y_true = np.zeros(2000, dtype=int)

        ece = expected_calibration_error(y_true, probabilities)

        assert ece > 0.5

    def test_the_curve_has_the_right_shape(self):
        rng = np.random.default_rng(42)
        probabilities = rng.random(2000)
        y_true = (rng.random(2000) < probabilities).astype(int)

        curve = calibration_curve(y_true, probabilities)

        assert curve
        for predicted, actual, count in curve:
            assert 0.0 <= predicted <= 1.0
            assert 0.0 <= actual <= 1.0
            assert count > 0
