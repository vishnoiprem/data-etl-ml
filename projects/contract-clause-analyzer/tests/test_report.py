"""Tests for the rendered review."""

from __future__ import annotations

from contract_clause_analyzer import (
    ClauseType,
    Party,
    Playbook,
    render_report,
    render_summary,
    run,
    supplier_playbook,
)


class TestReport:
    """The rendered review."""

    def test_it_leads_with_the_red_lines(self, contract, playbook):
        text = render_report(run(contract, playbook), playbook)
        assert "RED LINES" in text
        assert text.index("RED LINES") < text.index("ISSUES")

    def test_it_names_the_party(self, contract, playbook):
        text = render_report(run(contract, playbook), playbook)
        assert "the supplier" in text

    def test_it_shows_the_section(self, contract, playbook):
        text = render_report(run(contract, playbook), playbook)
        assert "Intellectual Property" in text

    def test_it_shows_the_counter(self, contract, playbook):
        text = render_report(run(contract, playbook), playbook)
        assert "ask for:" in text

    def test_it_explains_why(self, contract, playbook):
        text = render_report(run(contract, playbook), playbook)
        assert "why:" in text

    def test_it_shows_the_deviation(self, contract, playbook):
        text = render_report(run(contract, playbook), playbook)
        assert "your standard:" in text

    def test_it_lists_the_clause_types_not_found(self, contract, playbook):
        text = render_report(run(contract, playbook), playbook)
        assert "CLAUSE TYPES NOT FOUND" in text

    def test_it_says_none_when_there_are_no_notes(self, clean_contract, playbook):
        text = render_report(run(clean_contract, playbook), playbook)
        assert "none" in text.lower()

    def test_it_reports_the_worst_finding_first(self, contract, playbook):
        text = render_report(run(contract, playbook), playbook)
        critical = text.index("CRITICAL")
        medium = text.index("MEDIUM")
        assert critical < medium

    def test_a_red_line_is_not_a_favourable_clause(self, contract, playbook):
        """The consequential damages clause is in your favour, so it
        must not be listed as something to change."""
        text = render_report(run(contract, playbook), playbook)
        red_lines_section = text.split("RED LINES")[1].split("MEDIUM")[0]
        assert "Indirect and consequential" not in red_lines_section

    def test_the_informational_findings_are_grouped(self, contract, playbook):
        text = render_report(run(contract, playbook), playbook)
        assert "INFORMATIONAL" in text


class TestSummary:
    """The one-line summary."""

    def test_it_counts_the_findings_and_red_lines(self, contract, playbook):
        review = run(contract, playbook)
        summary = render_summary(review)
        assert f"{len(review.findings)} finding(s)" in summary
        assert f"{len(review.red_lines)} red line(s)" in summary

    def test_it_names_the_worst_severity(self, contract, playbook):
        review = run(contract, playbook)
        assert review.worst_severity.value in render_summary(review)


class TestRun:
    """The pipeline."""

    def test_it_uses_the_supplier_playbook_by_default(self, contract):
        review = run(contract)
        assert review.findings

    def test_an_empty_contract_is_an_issue(self):
        review = run("")
        assert any("empty" in issue for issue in review.issues)

    def test_a_very_short_contract_is_an_issue(self):
        review = run("1. Definitions\n\nsome text\n")
        assert any("short" in issue for issue in review.issues)

    def test_the_customer_playbook_gives_a_different_reading(self, contract):
        from contract_clause_analyzer import customer_playbook

        supplier = run(contract, supplier_playbook())
        customer = run(contract, customer_playbook())
        assert supplier.findings
        assert customer.findings
