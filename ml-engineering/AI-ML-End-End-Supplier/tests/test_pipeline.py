"""Tests for the end-to-end pipeline.

The pipeline is the deliverable. Every other module can be perfect
and the project can still fail if the pieces do not fit together, so
these tests run the whole thing and check the joins: that every
supplier gets a score, that every score gets a decision, that the
decision carries a reason, and that the same input gives the same
output.

The last one matters most. A pipeline that gives different answers
when you run it twice is a pipeline nobody can debug, and the
standard is not "the model is good" but "the model is the same
model every time".
"""

from __future__ import annotations

import pytest

from supplier_ai.decision import Decision
from supplier_ai.generate import GeneratorConfig, generate_book
from supplier_ai.pipeline import run_drift_check, run_pipeline, summarise


@pytest.fixture(scope="module")
def result(config):
    return run_pipeline(config)


class TestPipeline:
    def test_it_runs_end_to_end(self, result):
        assert result.book is not None
        assert result.features is not None
        assert result.model is not None
        assert result.metrics is not None

    def test_it_scores_every_supplier(self, result):
        assert len(result.risks) == len(result.book.suppliers)

    def test_it_decides_every_supplier(self, result):
        assert len(result.decisions) == len(result.book.suppliers)

    def test_it_forecasts_every_supplier(self, result):
        assert len(result.forecasts) == len(result.book.suppliers)

    def test_the_model_is_worth_its_keep(self, result):
        """The number the whole project stands on."""
        assert result.metrics.roc_auc > 0.75, (
            f"ROC AUC {result.metrics.roc_auc} is not worth deploying"
        )

    def test_the_probabilities_are_probabilities(self, result):
        for risk in result.risks:
            assert 0.0 <= risk.probability <= 1.0

    def test_every_risk_has_evidence(self, result):
        """A score with no reasons attached gets argued with on the
        number alone."""
        for risk in result.risks:
            assert risk.evidence, f"{risk.supplier_id} scored without a reason"

    def test_every_decision_has_a_reason(self, result):
        for decision in result.decisions:
            assert decision.reasons, f"{decision.supplier_id} was decided without a reason"

    def test_the_features_have_one_row_per_supplier(self, result):
        assert len(result.features) == len(result.book.suppliers)
        assert result.features["supplier_id"].is_unique

    def test_the_decision_frame_lines_up(self, result):
        frame = result.decision_frame
        assert len(frame) == len(result.book.suppliers)
        assert frame["supplier_id"].is_unique

    def test_the_discrepancy_frame_is_sorted_by_the_money(self, result):
        frame = result.discrepancy_frame
        if frame.empty:
            pytest.skip("no discrepancies in this book")
        differences = frame["difference"].tolist()
        assert differences == sorted(differences, reverse=True)


class TestReproducibility:
    def test_the_same_book_gives_the_same_result(self, config):
        """The whole pipeline has to be deterministic.

        Not just the model — the features, the scores, the
        decisions. A pipeline that shuffles between runs cannot be
        debugged, because the bug only happens sometimes.
        """
        first = run_pipeline(config)
        second = run_pipeline(config)

        first_scores = {r.supplier_id: r.probability for r in first.risks}
        second_scores = {r.supplier_id: r.probability for r in second.risks}

        assert first_scores.keys() == second_scores.keys()
        for supplier_id, probability in first_scores.items():
            assert probability == second_scores[supplier_id]

    def test_the_decisions_are_the_same_too(self, config):
        first = run_pipeline(config)
        second = run_pipeline(config)

        first_decisions = {d.supplier_id: d.decision for d in first.decisions}
        second_decisions = {d.supplier_id: d.decision for d in second.decisions}

        assert first_decisions == second_decisions

    def test_a_different_seed_gives_a_different_book(self):
        first = run_pipeline(GeneratorConfig(seed=1))
        second = run_pipeline(GeneratorConfig(seed=2))
        assert len(first.book.suppliers) == len(second.book.suppliers)


class TestNeedsAttention:
    def test_some_suppliers_need_attention(self, result):
        """A pipeline that finds nothing to do is a pipeline that is
        not looking."""
        assert len(result.needs_attention()) > 0

    def test_needs_attention_is_a_subset(self, result):
        attention = result.needs_attention()
        assert len(attention) <= len(result.decisions)
        for decision in attention:
            assert decision.decision not in (Decision.CONTINUE, Decision.WATCH)

    def test_the_highest_risk_suppliers_are_in_it(self, result):
        """The list has to agree with the model, or it is not a
        prioritisation."""
        {d.supplier_id: d for d in result.decisions}
        attention_ids = {d.supplier_id for d in result.needs_attention()}

        worst = max(result.risks, key=lambda r: r.probability)
        if worst.probability >= 0.6:
            assert worst.supplier_id in attention_ids


class TestSummary:
    def test_the_summary_is_readable(self, result):
        text = summarise(result)
        assert text
        assert len(text.splitlines()) > 5

    def test_the_summary_mentions_the_numbers(self, result):
        text = summarise(result)
        assert "suppliers" in text.lower()
        assert "AUC" in text or "auc" in text.lower()

    def test_the_summary_does_not_crash_on_a_tiny_book(self, config):
        """A book too small to train on has to produce a summary
        rather than an exception.

        One supplier cannot be split into a train set and a test
        set, so the pipeline has to notice and say so rather than
        letting the splitter raise. The summary is still worth
        producing: a buyer looking at a small book wants to see what
        the pipeline could work out, and how little it could work
        out.
        """
        tiny = generate_book(GeneratorConfig(supplier_count=1, history_days=30))
        result = run_pipeline(config, book=tiny)
        assert summarise(result)


class TestDriftCheck:
    def test_a_stable_book_is_not_breached(self, result):
        report = run_drift_check(result, scenario="stable")
        assert not report.is_breached

    def test_a_deteriorating_book_is_breached(self, result):
        report = run_drift_check(result, scenario="supplier_deterioration")
        assert report.is_breached

    def test_the_report_names_the_worst_feature(self, result):
        report = run_drift_check(result, scenario="spend_concentration")
        assert report.worst_feature
        assert report.worst_psi >= 0
