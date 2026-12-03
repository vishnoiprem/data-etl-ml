"""Tests for reading a contract from each side of it."""

from __future__ import annotations

from contract_clause_analyzer import (
    ClauseType,
    Risk,
    Severity,
    analyse,
    customer_playbook,
    supplier_playbook,
)
from contract_clause_analyzer.model import ClausePattern


class TestReadingFromEachSide:
    """The same contract, read from each side.

    The whole point of the tool is that a clause is only risky
    relative to who you are. A rule that fires from both sides with
    the same reading is wrong for one of them.
    """

    def test_an_uncapped_liability_is_against_the_supplier(self, contract):
        review = analyse(contract, supplier_playbook())
        finding = next(f for f in review.findings if f.name == "Uncapped liability")
        assert finding.risk == Risk.OUTRIGHT_DANGEROUS
        assert finding.severity == Severity.CRITICAL

    def test_an_uncapped_liability_is_good_for_the_customer(self, contract):
        """The customer is the one who wants the supplier to carry it.

        Reading it as a critical risk for the customer was telling
        them to push back on the thing they asked for.
        """
        review = analyse(contract, customer_playbook())
        finding = next(f for f in review.findings if f.name == "Uncapped liability")
        assert finding.risk == Risk.FAVOURABLE

    def test_the_severity_never_contradicts_the_risk(self, contract):
        """Severity is derived from the risk, so the two cannot
        disagree. A finding that read "critical" next to
        "favourable" was nonsense."""
        for playbook in (supplier_playbook(), customer_playbook()):
            review = analyse(contract, playbook)
            for finding in review.findings:
                if finding.risk == Risk.FAVOURABLE:
                    assert finding.severity != Severity.CRITICAL
                if finding.risk == Risk.OUTRIGHT_DANGEROUS:
                    assert finding.severity == Severity.CRITICAL

    def test_the_customer_has_no_red_lines_in_this_contract(self, contract):
        """Every red line in this contract is a supplier-side problem.

        A customer reading it should find nothing they would refuse
        to sign."""
        review = analyse(contract, customer_playbook())
        assert review.red_lines == []

    def test_mutual_confidentiality_reads_the_same_from_both_sides(self, contract):
        """It protects both sides, so it must not flip."""
        for playbook in (supplier_playbook(), customer_playbook()):
            review = analyse(contract, playbook)
            finding = next(
                f for f in review.findings if f.name == "Confidentiality obligations stated"
            )
            assert finding.risk == Risk.FAVOURABLE

    def test_excluding_indirect_damages_reads_the_same_from_both_sides(self, contract):
        """Good for both sides. Flipping it made the customer see a
        clause they wanted as something to fight."""
        for playbook in (supplier_playbook(), customer_playbook()):
            review = analyse(contract, playbook)
            finding = next(
                f for f in review.findings
                if f.name == "Indirect and consequential damages excluded"
            )
            assert finding.risk == Risk.FAVOURABLE

    def test_ip_vesting_flips_for_the_customer(self, contract):
        """The customer wants the work, and wants to own it."""
        review = analyse(contract, customer_playbook())
        finding = next(f for f in review.findings if f.name == "Work made for hire")
        assert finding.risk == Risk.FAVOURABLE

    def test_a_rule_can_be_marked_as_not_flipping(self):
        """The flip is per rule, not per clause type.

        Two liability rules sit in the same clause type and one of
        them flips and the other does not."""
        pattern = ClausePattern(
            clause_type=ClauseType.LIMITATION_OF_LIABILITY,
            name="A rule that reads the same from both sides",
            keywords=("liability", "unlimited"),
            risk=Risk.UNFAVOURABLE,
            flips_with_party=False,
        )
        assert pattern.flips_with_party is False
