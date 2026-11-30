"""Population stability monitoring."""

from __future__ import annotations

import pytest

from credit_scoring_model import (
    Borrower,
    Financials,
    Industry,
    PsiPolicy,
    monitor_population,
    population_stability_index,
)
from credit_scoring_model.psi import _quantile_edges, _shares


class TestPsi:
    def test_an_identical_population_has_no_shift(self):
        population = [float(i) for i in range(20)]
        assert population_stability_index(population, population).psi == 0.0

    def test_a_shift_is_detected(self):
        baseline = [float(i) for i in range(20)]
        current = [float(i) + 10 for i in range(20)]
        assert population_stability_index(baseline, current).psi > 0.25

    def test_the_psi_is_non_negative(self):
        baseline = [float(i) for i in range(20)]
        current = [float(i) + 3 for i in range(20)]
        assert population_stability_index(baseline, current).psi >= 0.0

    def test_the_measure_is_symmetric_in_magnitude(self):
        # Which population is called the baseline does not change how
        # far apart they are.
        baseline = [float(i) for i in range(20)]
        current = [float(i) + 3 for i in range(20)]
        assert population_stability_index(baseline, current).psi == pytest.approx(
            population_stability_index(current, baseline).psi
        )

    def test_an_empty_population_is_handled(self):
        result = population_stability_index([], [1.0, 2.0])
        assert result.psi == 0.0
        assert "No population" in result.detail

    def test_a_single_value_population_does_not_crash(self):
        result = population_stability_index([1.0], [1.0, 2.0])
        assert result.psi >= 0.0

    def test_the_band_follows_the_thresholds(self):
        policy = PsiPolicy(stable_below=0.10, significant_above=0.25)
        baseline = [float(i) for i in range(20)]
        current = [float(i) + 10 for i in range(20)]
        result = population_stability_index(baseline, current, policy)
        assert result.band == "significant"
        assert result.is_significant

    def test_the_detail_says_what_to_do_about_a_significant_shift(self):
        baseline = [float(i) for i in range(20)]
        current = [float(i) + 10 for i in range(20)]
        result = population_stability_index(baseline, current)
        assert "recalibrated" in result.detail

    def test_the_bins_line_up_between_the_two_populations(self):
        # The baseline and the current population are binned against the
        # same edges, so they must have the same shape.
        baseline = [8.0, 7.2, 6.4, 5.5, 4.8, 4.1, 3.4, 2.8, 2.2, 1.8]
        current = [6.0, 5.2, 4.4, 3.6, 3.0, 2.4, 1.9, 1.5, 1.2, 0.8]
        edges = _quantile_edges(baseline, 10)
        assert len(_shares(baseline, edges)) == len(_shares(current, edges))

    def test_the_shares_add_up_to_one(self):
        baseline = [8.0, 7.2, 6.4, 5.5, 4.8, 4.1, 3.4, 2.8, 2.2, 1.8]
        current = [6.0, 5.2, 4.4, 3.6, 3.0, 2.4, 1.9, 1.5, 1.2, 0.8]
        edges = _quantile_edges(baseline, 10)
        assert sum(s for _, _, s in _shares(baseline, edges)) == pytest.approx(1.0)
        assert sum(s for _, _, s in _shares(current, edges)) == pytest.approx(1.0)

    def test_the_edges_come_from_the_baseline(self):
        baseline = [1.0, 2.0, 3.0, 4.0]
        edges = _quantile_edges(baseline, 4)
        assert min(edges) >= min(baseline)
        assert max(edges) <= max(baseline)


class TestMonitorPopulation:
    def test_a_stable_population_is_reported_as_stable(self):
        population = {"leverage": [float(i) for i in range(20)]}
        report = monitor_population(population, population)
        assert report.stable
        assert report.features_checked == 1
        assert not report.breached

    def test_a_moved_population_is_reported(self):
        baseline = {"leverage": [float(i) for i in range(20)]}
        current = {"leverage": [float(i) + 10 for i in range(20)]}
        report = monitor_population(baseline, current)
        assert not report.stable
        assert len(report.breached) == 1

    def test_a_feature_that_has_stopped_being_collected_is_noted(self):
        baseline = {"leverage": [1.0, 2.0], "margin": [0.1, 0.2]}
        current = {"leverage": [1.0, 2.0]}
        report = monitor_population(baseline, current)
        assert any("no longer being collected" in note for note in report.notes)

    def test_the_notes_say_whether_the_model_still_works(self):
        population = {"leverage": [float(i) for i in range(20)]}
        report = monitor_population(population, population)
        assert any("still calibrated" in note for note in report.notes)

    def test_the_run_date_is_carried(self):
        population = {"leverage": [1.0, 2.0]}
        report = monitor_population(population, population, run_date="2026-11-30")
        assert report.run_date == "2026-11-30"

    def test_the_features_can_be_restricted(self):
        baseline = {"leverage": [1.0, 2.0], "margin": [0.1, 0.2]}
        current = {"leverage": [1.0, 2.0], "margin": [0.9, 0.8]}
        report = monitor_population(baseline, current, features=["leverage"])
        assert report.features_checked == 1
