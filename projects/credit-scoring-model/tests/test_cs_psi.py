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


class TestTheSparseBin:
    def test_five_records_in_a_bin_do_not_recalibrate_the_model(self):
        # The case that started this. A thousand borrowers in the
        # baseline. In the current population the middle band has
        # collapsed from a hundred borrowers to five.
        #
        # Those five are half a percent of the population. They are
        # not a shift in the book -- they are five files that happened
        # to arrive in the same week. But the band they landed in held
        # a tenth of the baseline, and the logarithm of that ratio is
        # large enough to dominate the answer on its own: the measure
        # reported 0.28, which is "significant, the model has to be
        # recalibrated before its scores are used again".
        #
        # Five files out of a thousand do not recalibrate a model.
        baseline = [float(i) for i in range(1000)]
        current = [float(i) for i in range(1000) if not (400 <= i < 500)]
        current.extend([450.0] * 5)

        result = population_stability_index(baseline, current)
        assert result.psi < 0.10
        assert result.is_stable

    def test_the_bin_of_five_is_below_the_minimum_share(self):
        # The rule the first test leans on: the band with five
        # records in it holds less than the policy's minimum share.
        baseline = [float(i) for i in range(1000)]
        current = [float(i) for i in range(1000) if not (400 <= i < 500)]
        current.extend([450.0] * 5)

        edges = _quantile_edges(baseline, 10)
        shares = _shares(current, edges)
        smallest = min(share for _, _, share in shares)
        assert smallest < 0.01

    def test_a_genuine_shift_is_still_caught(self):
        # The floor must not be so blunt that it hides a real move.
        # Here half the population has left the bottom bands, which is
        # a change of the kind the model has to know about.
        baseline = [float(i) for i in range(1000)]
        current = [float(i) for i in range(1000)]
        current = [v for v in current if v < 400]
        current.extend([700.0] * 500)

        result = population_stability_index(baseline, current)
        assert result.psi > 0.25
        assert result.is_significant

    def test_the_minimum_share_is_read_from_the_policy(self):
        # A policy that will measure a bin holding five records in a
        # thousand has to report the shift the merge would hide.
        baseline = [float(i) for i in range(1000)]
        current = [float(i) for i in range(1000) if not (400 <= i < 500)]
        current.extend([450.0] * 5)

        merging = population_stability_index(
            baseline, current, PsiPolicy(min_bin_share=0.01)
        )
        measuring = population_stability_index(
            baseline, current, PsiPolicy(min_bin_share=0.001)
        )
        assert merging.psi < measuring.psi
        assert measuring.psi > 0.25

    def test_a_bin_that_is_completely_empty_is_not_counted_as_a_shift(self):
        # An empty bin is a different case from a nearly empty one.
        # The measure cannot compare against nothing, so it is
        # merged away rather than measured.
        baseline = [float(i) for i in range(20)]
        current = [float(i) for i in range(20)]
        result = population_stability_index(baseline, current)
        assert result.psi == 0.0

    def test_the_minimum_share_cannot_be_zero(self):
        with pytest.raises(ValueError, match="minimum bin share"):
            PsiPolicy(min_bin_share=0.0)

    def test_the_minimum_share_cannot_be_a_whole_population(self):
        with pytest.raises(ValueError, match="minimum bin share"):
            PsiPolicy(min_bin_share=1.0)

    def test_the_thresholds_must_be_ordered(self):
        with pytest.raises(ValueError, match="significant threshold"):
            PsiPolicy(stable_below=0.30, significant_above=0.25)

    def test_the_thresholds_cannot_be_negative(self):
        with pytest.raises(ValueError, match="stable threshold"):
            PsiPolicy(stable_below=-0.1)

    def test_there_must_be_at_least_two_bins(self):
        with pytest.raises(ValueError, match="at least two bins"):
            PsiPolicy(bins=1)

    def test_the_stable_threshold_is_read_from_the_policy(self):
        # The policy's own numbers, not the built-in ones. A bank that
        # wants to be told about a shift at 0.20 has to get told about
        # it at 0.20.
        #
        # The shift below scores about 0.37, so a stable threshold at
        # 0.20 calls it a shift and one at 0.50 calls it stable. The
        # two policies disagree about the same population, which is
        # the only way to show the threshold is being read.
        baseline = [float(i) for i in range(1000)]
        current = [v for v in [float(i) for i in range(1000)] if v < 400]
        current.extend([700.0] * 500)

        strict = population_stability_index(
            baseline, current, PsiPolicy(stable_below=0.20, significant_above=0.30)
        )
        lenient = population_stability_index(
            baseline, current, PsiPolicy(stable_below=0.50, significant_above=0.90)
        )
        assert strict.band == "significant"
        assert lenient.band == "stable"

    def test_the_significant_threshold_is_read_from_the_policy(self):
        # The same shift, and two policies that disagree about how bad
        # it is.
        baseline = [float(i) for i in range(1000)]
        current = [v for v in [float(i) for i in range(1000)] if v < 400]
        current.extend([700.0] * 500)

        strict = population_stability_index(
            baseline, current, PsiPolicy(stable_below=0.05, significant_above=0.30)
        )
        lenient = population_stability_index(
            baseline, current, PsiPolicy(stable_below=0.05, significant_above=5.00)
        )
        assert strict.is_significant
        assert not lenient.is_significant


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
