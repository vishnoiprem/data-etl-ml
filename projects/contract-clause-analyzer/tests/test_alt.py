"""Tests for the alternatives mechanism on a rule."""

from __future__ import annotations

from contract_clause_analyzer import ClausePattern, ClauseType, Risk
from contract_clause_analyzer.extract import pattern_matches


class TestAlternatives:
    """A rule has to be able to say "any one of these phrasings".

    Contracts say the same thing several ways, and a rule that only
    matches one of them misses the contract it was written for.
    """

    def _pattern(self) -> ClausePattern:
        return ClausePattern(
            clause_type=ClauseType.PAYMENT_TERMS,
            name="A rule with alternatives",
            keywords=("days",),
            alternatives=("pay each invoice", "pay within"),
            risk=Risk.UNFAVOURABLE,
        )

    def test_the_first_alternative_fires(self):
        pattern = self._pattern()
        assert pattern_matches(pattern, "Customer shall pay each invoice within 60 days.")

    def test_the_second_alternative_fires(self):
        pattern = self._pattern()
        assert pattern_matches(pattern, "Customer shall pay within 60 days of the invoice date.")

    def test_an_alternative_alone_is_not_enough(self):
        """The keywords still have to be there.

        Without this, a rule with the keyword "days" fired on any
        clause that mentioned days."""
        pattern = self._pattern()
        assert not pattern_matches(pattern, "Customer shall pay each invoice.")

    def test_the_keywords_alone_are_not_enough(self):
        """The alternatives say which phrasing it is.

        Without this, the rule fired on any clause mentioning days."""
        pattern = self._pattern()
        assert not pattern_matches(pattern, "The claim is made within 60 days.")

    def test_a_rule_with_no_alternatives_needs_only_its_keywords(self):
        pattern = ClausePattern(
            clause_type=ClauseType.PAYMENT_TERMS,
            name="A rule without alternatives",
            keywords=("invoice", "days"),
            risk=Risk.UNFAVOURABLE,
        )
        assert pattern_matches(pattern, "Each invoice is payable in 60 days.")
        assert not pattern_matches(pattern, "Each claim is made in 60 days.")
