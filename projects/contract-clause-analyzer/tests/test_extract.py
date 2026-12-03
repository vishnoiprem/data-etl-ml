"""Tests for finding the clauses in a contract."""

from __future__ import annotations

from contract_clause_analyzer import (
    ClausePattern,
    ClauseType,
    Playbook,
    Risk,
    find_matches,
    pattern_matches,
    split_clauses,
)


class TestSplitClauses:
    """Splitting a contract into clauses."""

    def test_a_numbered_heading_starts_a_clause(self):
        clauses = split_clauses("1. First\n\nbody one\n\n2. Second\n\nbody two\n")
        assert len(clauses) == 2
        assert clauses[0][0].startswith("1. First")
        assert clauses[1][0].startswith("2. Second")

    def test_a_sub_heading_stays_inside_its_section(self):
        """A sub-heading is part of the clause above it."""
        clauses = split_clauses("1. First\n\n1.1 sub\n\n2. Second\n\nbody\n")
        assert len(clauses) == 2
        assert "1.1 sub" in clauses[0][0]

    def test_text_before_the_first_heading_is_kept(self):
        clauses = split_clauses("PREAMBLE\n\n1. First\n\nbody\n")
        assert clauses[0][0].startswith("PREAMBLE")

    def test_a_contract_with_no_headings_is_one_clause(self):
        clauses = split_clauses("just some words\nwith no headings\n")
        assert len(clauses) == 1

    def test_an_empty_contract_has_no_clauses(self):
        assert split_clauses("") == []

    def test_the_offsets_cover_the_text(self):
        text = "1. First\n\nbody\n\n2. Second\n\nbody two\n"
        clauses = split_clauses(text)
        for _, start, end in clauses:
            assert 0 <= start < end <= len(text)

    def test_a_numbered_paragraph_is_not_a_heading(self):
        """7. The Supplier shall not do the thing is a paragraph, not
        a heading. Treating it as one splits the contract in the
        wrong place."""
        clauses = split_clauses(
            "1. First\n\n7. The Supplier shall not do the thing.\n\n2. Second\n\nbody\n"
        )
        assert len(clauses) == 2


class TestPatternMatches:
    """Whether a pattern fires."""

    def _pattern(self, *keywords: str) -> ClausePattern:
        return ClausePattern(
            clause_type=ClauseType.TERMINATION,
            name="Test",
            keywords=keywords,
        )

    def test_every_keyword_must_be_present(self):
        pattern = self._pattern("terminate", "breach")
        assert pattern_matches(pattern, "Either party may terminate on breach")
        assert not pattern_matches(pattern, "Either party may terminate for convenience")

    def test_one_keyword_is_not_enough(self):
        """A rule that fires on a single common word finds the
        definitions section."""
        pattern = self._pattern("liability", "uncapped")
        assert not pattern_matches(pattern, "The definition of Liability is set out below")
        assert pattern_matches(pattern, "Liability shall be uncapped")

    def test_matching_ignores_case_and_extra_whitespace(self):
        pattern = self._pattern("terminate", "breach")
        assert pattern_matches(pattern, "Either party may   TERMINATE on breach")

    def test_a_quoted_example_does_not_count_as_a_keyword(self):
        """The example is quoted, so it is not an operative term."""
        pattern = self._pattern("terminate")
        assert not pattern_matches(pattern, 'The word "terminate" is defined below')


class TestFindMatches:
    """Matching clauses against a playbook."""

    def _playbook(self, *patterns: ClausePattern) -> Playbook:
        return Playbook(name="Test", patterns=patterns)

    def test_a_matching_clause_produces_a_match(self, contract):
        pattern = ClausePattern(
            clause_type=ClauseType.IP_OWNERSHIP,
            name="Work made for hire",
            keywords=("work made for hire",),
        )
        matches = find_matches(contract, self._playbook(pattern))
        assert len(matches) == 1
        assert matches[0].clause_type == ClauseType.IP_OWNERSHIP

    def test_the_match_carries_the_section(self, contract):
        pattern = ClausePattern(
            clause_type=ClauseType.IP_OWNERSHIP,
            name="Work made for hire",
            keywords=("work made for hire",),
        )
        matches = find_matches(contract, self._playbook(pattern))
        assert "Intellectual Property" in matches[0].section

    def test_two_patterns_on_one_clause_produce_two_matches(self, contract):
        first = ClausePattern(
            clause_type=ClauseType.INDEMNITY,
            name="All losses",
            keywords=("indemnify", "all losses"),
        )
        second = ClausePattern(
            clause_type=ClauseType.INDEMNITY,
            name="Negligence",
            keywords=("indemnify", "negligence"),
        )
        matches = find_matches(contract, self._playbook(first, second))
        assert len(matches) == 2

    def test_a_contract_with_nothing_matching_produces_nothing(self, clean_contract):
        pattern = ClausePattern(
            clause_type=ClauseType.ASSIGNMENT,
            name="Assignment",
            keywords=("assign", "contract"),
        )
        assert find_matches(clean_contract, self._playbook(pattern)) == []

    def test_the_match_is_against_the_sub_clause_not_the_whole_section(self, contract):
        """Section 2 has a convenience termination and a breach
        termination. A rule about one of them must not see the
        other's wording."""
        pattern = ClausePattern(
            clause_type=ClauseType.TERMINATION,
            name="Convenience",
            keywords=("terminate", "convenience"),
        )
        breach = ClausePattern(
            clause_type=ClauseType.TERMINATION,
            name="Breach",
            keywords=("terminate", "breach"),
        )
        matches = find_matches(contract, self._playbook(pattern, breach))
        by_name = {m.pattern.name: m.text for m in matches}
        assert "convenience" in by_name["Convenience"].lower()
        assert "convenience" not in by_name["Breach"].lower()
