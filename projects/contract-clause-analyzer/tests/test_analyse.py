"""Tests for turning clause matches into findings."""

from __future__ import annotations

import pytest

from contract_clause_analyzer import (
    ClauseType,
    Party,
    Playbook,
    Position,
    Risk,
    Severity,
    analyse,
    customer_playbook,
    supplier_playbook,
)
from contract_clause_analyzer.analyse import (
    _amount_numbers,
    extract_numbers,
    strip_clause_numbers,
    strip_clause_references,
)


class TestNumberExtraction:
    """Reading numbers out of a clause."""

    def test_digits_are_found(self):
        assert extract_numbers("within 30 days") == {30}

    def test_words_are_found(self):
        assert extract_numbers("within thirty days") == {30}

    def test_a_number_written_both_ways_is_one_number(self):
        assert extract_numbers("twelve (12) months") == {12}

    def test_clause_references_are_not_amounts(self):
        """'clause 6' is a pointer, not six of anything."""
        assert 6 not in _amount_numbers("as set out in clause 6")

    def test_a_list_of_clause_references_is_not_amounts(self):
        assert _amount_numbers("the limitations in clauses 7.1 and 7.2") == set()

    def test_clause_numbers_are_not_amounts(self):
        """'7.1' is the label of a clause, not the numbers 7 and 1."""
        assert _amount_numbers("7.1 Each party shall not exceed") == set()

    def test_a_real_amount_survives_the_stripping(self):
        numbers = _amount_numbers(
            "7.1 aggregate liability shall not exceed the fees paid in the "
            "twelve (12) months preceding the claim"
        )
        assert numbers == {12}

    def test_the_stripping_is_separable(self):
        assert "clause" not in strip_clause_references("see clause 6")
        assert "7." not in strip_clause_numbers("7.1 body text")


class TestRisk:
    """The risk reading."""

    def test_the_same_clause_reads_differently_from_each_side(self, contract):
        """An uncapped indemnity is a crisis for the supplier and
        exactly what the customer asked for."""
        supplier = analyse(contract, supplier_playbook())
        customer = analyse(contract, customer_playbook())

        supplier_indemnity = [
            f for f in supplier.findings if f.name == "Uncapped indemnity"
        ]
        customer_indemnity = [
            f for f in customer.findings if f.name == "Uncapped indemnity"
        ]

        assert supplier_indemnity
        assert customer_indemnity
        assert supplier_indemnity[0].risk == Risk.OUTRIGHT_DANGEROUS
        assert customer_indemnity[0].risk == Risk.FAVOURABLE

    def test_a_favourable_clause_is_informational(self, contract):
        review = analyse(contract, supplier_playbook())
        consequential = [
            f for f in review.findings
            if f.name == "Indirect and consequential damages excluded"
        ]
        assert consequential
        assert consequential[0].severity == Severity.INFORMATIONAL
        assert consequential[0].risk == Risk.FAVOURABLE

    def test_a_favourable_clause_is_not_a_red_line(self, contract):
        review = analyse(contract, supplier_playbook())
        assert not any(
            f.name == "Indirect and consequential damages excluded"
            for f in review.red_lines
        )


class TestSeverity:
    """The severity reading."""

    def test_the_worst_finding_comes_first(self, contract):
        review = analyse(contract, supplier_playbook())
        scores = [f.severity_score for f in review.findings]
        assert scores == sorted(scores, reverse=True)

    def test_an_uncapped_liability_cap_is_critical(self, contract):
        review = analyse(contract, supplier_playbook())
        uncapped = [f for f in review.findings if f.name == "Uncapped liability"]
        assert uncapped
        assert uncapped[0].severity == Severity.CRITICAL

    def test_the_cap_is_read_off_the_number_in_it(self, contract):
        """Section 7 caps at twelve months of fees, and that is what
        the report says."""
        review = analyse(contract, supplier_playbook())
        cap = [
            f for f in review.findings
            if f.clause_type == ClauseType.LIMITATION_OF_LIABILITY
            and "months of fees" in f.explanation
        ]
        assert cap
        assert "12 months of fees" in cap[0].explanation

    def test_a_twelve_month_cap_is_the_standard_and_not_a_problem(self, contract):
        review = analyse(contract, supplier_playbook())
        rolling = [
            f for f in review.findings
            if f.name == "Liability cap on a rolling period"
        ]
        assert rolling
        assert rolling[0].severity == Severity.LOW
        assert not rolling[0].red_line

    def test_a_longer_rolling_cap_is_a_problem(self):
        text = """
7. Limitation of Liability

7.1 Each party's aggregate liability shall not exceed the total fees paid
by Customer in the thirty-six (36) months preceding the event giving rise
to the claim.
"""
        review = analyse(text, supplier_playbook())
        rolling = [
            f for f in review.findings
            if f.name == "Liability cap on a rolling period"
        ]
        assert rolling
        assert rolling[0].severity == Severity.MEDIUM
        assert "36 months of fees" in rolling[0].explanation

    def test_a_clause_reference_is_not_read_as_a_cap(self, contract):
        """'clause 6' and 'clause 7.1' are pointers. Reading them as
        amounts produced '7 times the fees'."""
        review = analyse(contract, supplier_playbook())
        for finding in review.findings:
            assert "7 times the fees" not in finding.explanation

    def test_a_carve_out_keeps_its_own_severity(self, contract):
        """A carve-out is not itself a cap, so it does not get its
        severity read off a number."""
        review = analyse(contract, supplier_playbook())
        carve_outs = [
            f for f in review.findings if f.name == "Cap excludes data protection claims"
        ]
        assert carve_outs
        for finding in carve_outs:
            assert finding.severity == Severity.CRITICAL

    def test_the_worst_severity_is_reported(self, contract):
        review = analyse(contract, supplier_playbook())
        assert review.worst_severity == Severity.CRITICAL

    def test_a_clean_contract_has_nothing_worse_than_low(self, clean_contract):
        review = analyse(clean_contract, supplier_playbook())
        assert review.worst_severity.rank <= Severity.LOW.rank


class TestAbsence:
    """Clauses that are not there."""

    def test_a_missing_liability_clause_is_critical(self):
        """A contract with no cap has unlimited liability, and that
        should not be silent."""
        review = analyse("1. Definitions\n\nsome text\n", supplier_playbook())
        missing = [
            f for f in review.findings
            if f.clause_type == ClauseType.LIMITATION_OF_LIABILITY
        ]
        assert missing
        assert missing[0].severity == Severity.CRITICAL
        assert missing[0].red_line

    def test_a_missing_minor_clause_is_not_a_finding(self):
        """A contract with no non-solicit clause is not a problem."""
        review = analyse("1. Definitions\n\nsome text\n", supplier_playbook())
        assert not any(
            f.clause_type == ClauseType.NON_SOLICIT for f in review.findings
        )

    def test_the_clause_types_not_found_are_recorded(self):
        review = analyse("1. Definitions\n\nsome text\n", supplier_playbook())
        assert ClauseType.LIMITATION_OF_LIABILITY in review.clauses_missing


class TestDeviation:
    """Departures from your standard position."""

    def test_a_clause_that_matches_your_standard_is_not_a_deviation(self):
        text = """
7. Limitation of Liability

7.1 Each party's aggregate liability shall not exceed the total fees paid
by Customer in the twelve (12) months preceding the event giving rise to
the claim.
"""
        positions = {
            ClauseType.LIMITATION_OF_LIABILITY: Position(
                clause_type=ClauseType.LIMITATION_OF_LIABILITY,
                text="Aggregate liability capped at the fees paid in the preceding twelve months.",
            )
        }
        review = analyse(text, supplier_playbook(), positions)
        caps = [
            f for f in review.findings if f.clause_type == ClauseType.LIMITATION_OF_LIABILITY
        ]
        assert caps
        assert not caps[0].is_deviation

    def test_a_different_cap_is_a_deviation(self):
        text = """
7. Limitation of Liability

7.1 Each party's aggregate liability shall not exceed the total fees paid
by Customer in the thirty-six (36) months preceding the event giving rise
to the claim.
"""
        positions = {
            ClauseType.LIMITATION_OF_LIABILITY: Position(
                clause_type=ClauseType.LIMITATION_OF_LIABILITY,
                text="Aggregate liability capped at the fees paid in the preceding twelve months.",
            )
        }
        review = analyse(text, supplier_playbook(), positions)
        caps = [
            f for f in review.findings if f.clause_type == ClauseType.LIMITATION_OF_LIABILITY
        ]
        assert caps
        assert caps[0].is_deviation
        assert "twelve months" in caps[0].standard

    def test_a_favourable_clause_is_never_a_deviation(self, contract):
        """The consequential damages clause is better than the
        liability cap position, so it is not a departure from it."""
        review = analyse(contract, supplier_playbook())
        consequential = [
            f for f in review.findings
            if f.name == "Indirect and consequential damages excluded"
        ]
        assert consequential
        assert not consequential[0].is_deviation

    def test_a_vaguer_clause_is_a_deviation(self):
        """Vaguer is not safer."""
        text = """
7. Limitation of Liability

7.1 Each party's aggregate liability shall not exceed the total fees paid
by Customer in the preceding period.
"""
        positions = {
            ClauseType.LIMITATION_OF_LIABILITY: Position(
                clause_type=ClauseType.LIMITATION_OF_LIABILITY,
                text="Aggregate liability capped at the fees paid in the preceding twelve months.",
            )
        }
        review = analyse(text, supplier_playbook(), positions)
        caps = [
            f for f in review.findings if f.clause_type == ClauseType.LIMITATION_OF_LIABILITY
        ]
        assert caps
        assert caps[0].is_deviation


class TestCurePeriod:
    """The cure period rule."""

    def test_a_clause_with_no_cure_period_is_reported(self):
        text = """
2. Term and Termination

2.1 Either party may terminate immediately on written notice if the other
party commits a material breach of this Agreement.
"""
        review = analyse(text, supplier_playbook())
        names = [f.name for f in review.findings]
        assert "Termination for breach with no cure period" in names

    def test_a_clause_with_a_cure_period_is_not_reported(self, contract):
        """The contract does give a thirty-day cure period, so
        reporting it as missing was backwards."""
        review = analyse(contract, supplier_playbook())
        names = [f.name for f in review.findings]
        assert "Termination for breach with no cure period" not in names


class TestReview:
    """The review as a whole."""

    def test_the_findings_are_sorted_worst_first(self, contract):
        review = analyse(contract, supplier_playbook())
        scores = [f.severity_score for f in review.findings]
        assert scores == sorted(scores, reverse=True)

    def test_the_red_lines_are_the_findings_marked_red(self, contract):
        review = analyse(contract, supplier_playbook())
        assert review.red_lines
        for finding in review.red_lines:
            assert finding.red_line

    def test_a_red_line_is_only_red_when_it_is_against_you(self, contract):
        review = analyse(contract, supplier_playbook())
        for finding in review.red_lines:
            assert finding.risk in {Risk.UNFAVOURABLE, Risk.OUTRIGHT_DANGEROUS}

    def test_the_clause_types_seen_are_recorded(self, contract):
        review = analyse(contract, supplier_playbook())
        assert ClauseType.IP_OWNERSHIP in review.clauses_seen

    def test_a_contract_with_no_matches_is_an_issue(self):
        review = analyse("nothing that matches anything at all", supplier_playbook())
        assert any("no clauses matched" in issue for issue in review.issues)

    def test_the_finding_is_json_friendly(self, contract):
        review = analyse(contract, supplier_playbook())
        payload = review.findings[0].as_dict()
        assert "clause_type" in payload
        assert "severity" in payload
        assert isinstance(payload["notes"], list) if "notes" in payload else True
